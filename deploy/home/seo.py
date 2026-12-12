#!/usr/bin/env python3
"""Compare the public VidFetch SEO contract to the dedicated Caddy origin."""

import argparse
import concurrent.futures
import http.client
import importlib.util
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

from common import ACCOUNTS, KIT, KitError, load, require, save

SITE = "vidfetch.app"
ROUTES = ("/robots.txt", "/sitemap.xml", "/ads.txt")
FIELDS = ("title", "h1", "description", "canonical", "hreflang", "robots", "adsense")
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def contract_spec():
    path = KIT / "public_contract.py"
    if not path.exists():
        path = KIT.parents[1] / "scripts/release/public_contract.py"
    spec = importlib.util.spec_from_file_location("public_contract", path)
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    return contract


def read_response(host, path, local):
    require(host in (SITE, "www." + SITE), "Hôte SEO inattendu")
    if not local:
        connection = http.client.HTTPSConnection(host, timeout=12)
        try:
            connection.request("GET", path, headers={"User-Agent": "VidFetch-release-check/1.0"})
            response = connection.getresponse()
            body = response.read(2 * 1024**2 + 1)
            require(len(body) <= 2 * 1024**2, f"Réponse SEO trop grande : {path}")
            headers = {}
            for name in ("location", "x-robots-tag"):
                if values := response.headers.get_all(name):
                    headers[name] = values
            return response.status, headers, body
        except (OSError, http.client.HTTPException):
            raise KitError(f"Réponse SEO indisponible : {path}") from None
        finally:
            connection.close()
    prefix = ["runuser", "-u", ACCOUNTS["tunnel"], "--"]
    args = ["curl", "--silent", "--noproxy", "*", "--http1.1", "--max-time", "12", "--max-filesize", str(2 * 1024**2),
            "--include", "--user-agent", "VidFetch-release-check/1.0"]
    args += ["--resolve", f"{host}:8080:127.0.0.1", "--header", f"Host: {host}",
             "--header", "CF-Connecting-IP: 203.0.113.12", f"http://{host}:8080{path}"]
    result = subprocess.run(prefix + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=14, check=False)
    require(result.returncode == 0, f"Réponse SEO indisponible : {path}")
    headers, separator, body = result.stdout.partition(b"\r\n\r\n")
    require(bool(separator), f"Réponse SEO incomplète : {path}")
    status, *lines = headers.decode("iso-8859-1").splitlines()
    values = {}
    for line in lines:
        key, _, value = line.partition(":")
        if key.lower() in ("location", "x-robots-tag"):
            values.setdefault(key.lower(), []).append(value.strip())
    return int(status.split()[1]), values, body


def parse_paths(xml):
    paths = []
    for element in ET.fromstring(xml).findall(SITEMAP_NS + "url"):
        location = urlsplit(element.findtext(SITEMAP_NS + "loc", default=""))
        require(location.scheme == "https" and location.netloc == SITE and bool(location.path)
                and not (location.query or location.fragment), "URL inattendue dans le sitemap")
        paths.append(location.path)
    require(len(paths) == len(set(paths)) == 154, "Le sitemap doit contenir exactement 154 URL distinctes")
    return sorted(paths)


def redirects(local):
    results = {}
    for host, path in (("www." + SITE, "/"), ("www." + SITE, "/fr/"), (SITE, "/fr/"), (SITE, "/en")):
        status, headers, _ = read_response(host, path, local)
        results[host + path] = [status, headers.get("location", [])]
    return results


def collect(local):
    from hashlib import sha256
    parser = contract_spec()
    assets = {}
    for path in ROUTES:
        status, headers, body = read_response(SITE, path, local)
        require(status == 200 and not headers.get("location"), f"Ressource SEO inattendue : {path}")
        assets[path] = sha256(body).hexdigest()
        if path == "/sitemap.xml":
            paths = parse_paths(body)

    def visit(path):
        status, headers, body = read_response(SITE, path, local)
        require(status == 200 and not headers.get("location"), f"URL du sitemap non accessible directement : {path}")
        parsed = parser.Page(path)
        parsed.feed(body.decode())
        return path, {"status": status, "headers": headers, "ad_scripts": parsed.ad_scripts,
                      **{field: parsed.data[field] for field in FIELDS}}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        pages = dict(pool.map(visit, paths))
    fixture = KIT / "adsense-reference.json"
    if not fixture.exists():
        fixture = KIT.parents[1] / "tests/fixtures/adsense-production-20261117.json"
    reference = load(fixture)
    present = {path for path, data in pages.items() if data["adsense"]}
    absent = set(pages) - present
    require(len(present) == 114 and present == set(reference["present"])
            and len(absent) == 40 and absent == set(reference["absent"]), "Périmètre AdSense 114/40 modifié")
    return {"assets": assets, "pages": pages, "redirects": redirects(local)}


def check(reference, candidate):
    for path in ROUTES:
        require(reference["assets"][path] == candidate["assets"][path], f"Contenu différent octet pour octet : {path}")
    require(reference["pages"].keys() == candidate["pages"].keys(), "Liste des pages SEO différente")
    for path, fields in reference["pages"].items():
        for key, value in fields.items():
            require(candidate["pages"][path].get(key) == value, f"Écart SEO sur {path} ({key})")
    require(reference["redirects"] == candidate["redirects"], "Redirections publiques différentes")
    print("SEO conforme : 154 URL, AdSense 114/40 et robots.txt, ads.txt, sitemap.xml identiques")


def compare(reference=None, public=False):
    check(reference if reference is not None else collect(False), collect(not public))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save-public", type=Path)
    mode.add_argument("--public-against", type=Path)
    mode.add_argument("--local-against", type=Path)
    mode.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    try:
        if args.dry_run:
            print("Audit SEO de la configuration VidFetch")
        elif args.save_public:
            save(args.save_public, collect(False))
        elif args.public_against:
            compare(load(args.public_against), public=True)
        else:
            compare(load(args.local_against))
    except (KitError, OSError, ValueError) as error:
        print(str(error) if isinstance(error, KitError) else f"Audit interrompu : {type(error).__name__}")
        raise SystemExit(1) from None
