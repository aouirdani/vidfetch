#!/usr/bin/env python3
"""Build a release SEO manifest and audit it using the installed VidFetch kit."""

import argparse
import base64
import hashlib
import json
import re
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import seo
from common import KIT, KitError, load, require, save

BASELINE = "4497d1f3407cde67d2e0d58db290c34390a5956d"
HOME_PAGES = {"/", "/fr", "/ar", "/de", "/es", "/id", "/it", "/pt"}
LOT1_NOINDEX = {
    "/ar/%D8%A3%D8%AF%D9%84%D8%A9", "/de/ratgeber", "/es/guias", "/fr/guides",
    "/id/panduan", "/it/guide", "/pt/guias",
}
PUBLISHER = ["ca-pub-7903460199253248"]
ROBOTS = {True: ["index, follow"], False: ["noindex, follow"]}
FIELDS = seo.FIELDS
INVARIANT_ASSETS = ("/ads.txt", "/robots.txt")
BLOCKED = re.compile(r"noindex|\bnofollow\b|\bnone\b", re.I)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def schema_digest(page):
    return digest(json.dumps(page["json"], sort_keys=True, ensure_ascii=False).encode())


def from_snapshot(snapshot):
    noindex = set(snapshot["noindex"])
    return {
        "schema": 1,
        "release": snapshot["release"],
        "assets": {path: digest(base64.b64decode(snapshot["assets"][path], validate=True)) for path in seo.ROUTES},
        "pages": {
            path: {"sitemap": path not in noindex, "status": 200, "jsonSha256": schema_digest(page),
                   **{key: page[key] for key in FIELDS}}
            for path, page in snapshot["pages"].items()
        },
    }


def validate(manifest, release):
    require(manifest["schema"] == 1 and manifest["release"] == release
            and re.fullmatch(r"[a-f0-9]{40}", release), "Manifeste SEO de release incompatible")
    assets, pages = manifest["assets"], manifest["pages"]
    require(set(assets) == set(seo.ROUTES) and all(re.fullmatch(r"[a-f0-9]{64}", sha) for sha in assets.values()),
            "Empreintes SEO invalides")
    require(HOME_PAGES <= pages.keys() and all(pages[path]["adsense"] == PUBLISHER and pages[path]["sitemap"] is True
                                             for path in HOME_PAGES), "Meta AdSense ou indexation absente à l’accueil")
    for path, page in pages.items():
        url = urlsplit(path)
        require(re.fullmatch(r"/[A-Za-z0-9%/_-]*", path) and not url.netloc and url.path == path
                and type(page["sitemap"]) is bool and page["status"] == 200
                and page["canonical"] == ["https://" + seo.SITE + path], "URL ou état invalide dans le manifeste SEO")
        require(page["robots"] == ROBOTS[page["sitemap"]] and page["adsense"] in ([], PUBLISHER)
                and (page["sitemap"] or (not page["hreflang"] and not page["adsense"])),
                f"Directives SEO incohérentes : {path}")
        for target in page["hreflang"].values():
            loc = urlsplit(target)
            require(loc.scheme == "https" and loc.netloc == seo.SITE and not (loc.query or loc.fragment)
                    and pages.get(loc.path, {}).get("sitemap") is True
                    and "https://" + seo.SITE + path in pages[loc.path]["hreflang"].values(),
                    f"Hreflang non réciproque : {path}")
    return manifest


def from_release(path):
    if path.name == BASELINE:
        return validate(load(KIT / "seo-4497d1f.json"), path.name)
    manifest = load(path / "manifest.json")
    return validate(manifest["seo"], path.name)


def check_transition(previous, candidate):
    for path in INVARIANT_ASSETS:
        require(previous["assets"][path] == candidate["assets"][path], f"{path} doit rester identique octet pour octet")
    require(previous["pages"].keys() <= candidate["pages"].keys(), "Une URL précédemment en HTTP 200 manque au manifeste")
    if previous["release"] == BASELINE:
        removed = {path for path, page in candidate["pages"].items() if not page["sitemap"]}
        require(previous["pages"].keys() == candidate["pages"].keys() and len(previous["pages"]) == 154
                and all(page["sitemap"] for page in previous["pages"].values())
                and removed == LOT1_NOINDEX, "La transition 4497d1f doit retirer exactement les sept index approuvés")


def sitemap(body):
    root = ET.fromstring(body)
    require(root.tag == seo.SITEMAP_NS + "urlset", "Sitemap XML invalide")
    paths = {}
    for element in root.findall(seo.SITEMAP_NS + "url"):
        loc = urlsplit(element.findtext(seo.SITEMAP_NS + "loc", default=""))
        require(loc.scheme == "https" and loc.netloc == seo.SITE and loc.path and not (loc.query or loc.fragment)
                and loc.path not in paths, "URL invalide ou dupliquée dans le sitemap")
        links = {}
        for link in element.findall("{http://www.w3.org/1999/xhtml}link"):
            language = link.attrib["hreflang"]
            require(language not in links, f"Hreflang dupliqué dans le sitemap : {loc.path}")
            links[language] = link.attrib["href"]
        paths[loc.path] = links
    return paths


def ready(expected, local, timeout):
    deadline = time.monotonic() + timeout
    while True:
        try:
            status, _, body = seo.read_response(seo.SITE, "/api/health", local)
            info = json.loads(body) if status == 200 else {}
        except (KitError, ValueError):
            if time.monotonic() >= deadline:
                raise
            info = {}
        if info.get("release") == expected and info.get("ok") and info.get("frontend", {}).get("ready"):
            return
        require(time.monotonic() < deadline, "La version attendue n’est pas en service")
        time.sleep(1)


def audit(manifest, *, local=False, wait=0):
    release = manifest["release"]
    validate(manifest, release)
    ready(release, local, wait)
    for path, checksum in manifest["assets"].items():
        status, headers, body = seo.read_response(seo.SITE, path, local)
        require(status == 200 and not headers.get("location") and not headers.get("x-robots-tag")
                and digest(body) == checksum, f"Ressource différente du manifeste : {path}")
        if path == "/sitemap.xml":
            listed = sitemap(body)
    expected_pages = manifest["pages"]
    require(listed == {path: page["hreflang"] for path, page in expected_pages.items() if page["sitemap"]},
            "Le sitemap diffère de la liste et des hreflang déclarés")
    parser = seo.contract_spec()

    def visit(path):
        status, headers, body = seo.read_response(seo.SITE, path, local)
        require(status == 200 and not headers.get("location"), f"HTTP {status} sur {path} (200 attendu)")
        require(not headers.get("x-robots-tag"), f"X-Robots-Tag inattendu sur {path}")
        parsed = parser.Page(path)
        parsed.feed(body.decode())
        require(not parsed.ad_scripts, f"Chargement publicitaire inattendu : {path}")
        if path in listed:
            require(not any(BLOCKED.search(value) for value in parsed.data["googlebot"]), f"Directive Googlebot bloquante : {path}")
        for field in FIELDS:
            require(parsed.data[field] == expected_pages[path][field], f"Écart du manifeste sur {path} ({field})")
        require(schema_digest(parsed.data) == expected_pages[path]["jsonSha256"], f"Écart JSON-LD sur {path}")

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(visit, expected_pages))
    status, _, body = seo.read_response(seo.SITE, "/release-check-missing-35e7a", local)
    not_found = parser.Page()
    not_found.feed(body.decode())
    require(status == 404 and not not_found.data["adsense"] and not not_found.ad_scripts, "Page 404 inattendue")
    ready(release, local, 0)
    ads = sum(bool(page["adsense"]) for page in expected_pages.values())
    print(f"SEO MANIFEST OK {'origine' if local else 'public'} {release}: {len(expected_pages)} HTTP 200, "
          f"sitemap {len(listed)}, AdSense {ads}/{len(expected_pages)-ads}, ads.txt et robots.txt identiques", flush=True)


def from_archive(path, release):
    with tarfile.open(path, "r:gz") as archive:
        member = archive.getmember("./manifest.json")
        require(member.isfile() and member.size <= 2 * 1024**2, "Manifeste SEO d’archive invalide")
        with archive.extractfile(member) as stream:
            outer = json.load(stream)
    require(outer["release"] == release, "Manifeste d’archive pour un autre commit")
    return validate(outer["seo"], release)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--embed", type=Path, help="Manifest of the home build before packaging")
    modes.add_argument("--archive", type=Path, help="Audit against an already verified home archive")
    modes.add_argument("--current", type=Path, help="Audit against an already installed home release")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--release")
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--wait", type=int, default=0)
    args = parser.parse_args()
    if args.embed:
        manifest = load(args.embed)
        manifest["seo"] = validate(from_snapshot(load(args.snapshot)), args.release)
        require(manifest["release"] == args.release, "Commit du build différent du manifeste SEO")
        save(args.embed, manifest, mode=0o644)
    else:
        expected = from_archive(args.archive, args.release) if args.archive else from_release(args.current.resolve())
        audit(expected, local=args.local, wait=args.wait)


if __name__ == "__main__":
    try:
        main()
    except (KitError, OSError, ValueError, KeyError, TypeError, ET.ParseError, tarfile.TarError) as error:
        detail = str(error) if isinstance(error, KitError) else type(error).__name__
        print(f"SEO MANIFEST ÉCART : {detail}", file=sys.stderr)
        raise SystemExit(1) from None
