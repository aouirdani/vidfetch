#!/usr/bin/env python3
"""Read-only VidFetch comparison between live production and the tunnel origin."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import hashlib
import http.client
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote, urlsplit
import xml.etree.ElementTree as ET

APEX = "vidfetch.app"
WWW = "www." + APEX
MEDIA = "dl." + APEX
RECIPE = "recette." + APEX
USER_AGENT = "VidFetch-seo-parity/1.0"
LOCAL_IP = "203.0.113.42"
ASSETS = ("/robots.txt", "/ads.txt", "/sitemap.xml", "/favicon.ico")
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
MAX_BODY = 2 * 1024**2
SEO_FIELDS = ("status", "x-robots-tag", "robots", "googlebot", "adsense", "adsense-script", "canonical",
              "hreflang", "title", "description", "h1", "json-ld", "lang", "dir", "main")
CORS = ("access-control-allow-origin", "access-control-allow-methods", "access-control-allow-headers",
        "access-control-allow-credentials", "access-control-expose-headers")
MEDIA_HEADERS = ("cache-control", "content-disposition", *CORS, "vary")
SAME_SITE = {"Origin": "https://vidfetch.app"}
PREFLIGHT = {**SAME_SITE, "Access-Control-Request-Method": "POST",
             "Access-Control-Request-Headers": "authorization, content-type, x-vidfetch-proof"}
MEDIA_PROBES = (
    ("GET", "/download-helper", {}), ("GET", "/api/health", SAME_SITE),
    ("GET", "/api/fetch-info", SAME_SITE), ("GET", "/api/download", SAME_SITE),
    ("GET", "/api/download?ticket=" + "A" * 43, {"Sec-Fetch-Site": "same-origin"}),
    ("GET", "/api/queue", SAME_SITE), ("GET", "/auth/transfer", SAME_SITE),
    ("OPTIONS", "/api/fetch-info", PREFLIGHT), ("OPTIONS", "/api/download", PREFLIGHT),
    ("OPTIONS", "/api/download", {**PREFLIGHT, "Origin": "https://example.invalid"}),
)
ROUTES = (("https", APEX, "/index"), ("https", APEX, "/index/"), ("https", APEX, "/fr/"),
          ("https", WWW, "/"), ("https", WWW, "/fr/"), ("https", WWW, "/index?probe=1"),
          ("http", APEX, "/"), ("http", APEX, "/fr/?probe=1"), ("http", APEX, "/index/"),
          ("http", WWW, "/"), ("http", WWW, "/fr/?probe=1"), ("http", MEDIA, "/download-helper"))
NOT_FOUND = "/__vidfetch_seo_parity_missing__"
ADS = re.compile(r"adsbygoogle|google_ad_client|googlesyndication\.com|doubleclick\.net|googleadservices\.com", re.I)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def normal(parts):
    return " ".join("".join(parts).split())


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.values = {name: [] for name in SEO_FIELDS[2:]}
        self.main_depth = 0
        self.main_text = []
        self.hidden = []
        self.text_tag = None
        self.parts = []
        self.script = None

    def handle_starttag(self, tag, attrs):
        attrs = {key: value or "" for key, value in attrs}
        if tag in ("main", "script", "style", "template"):
            if tag == "main":
                self.main_depth += 1
            else:
                self.hidden.append(tag)
        if tag == "html":
            for name in ("lang", "dir"):
                self.values[name].append(attrs.get(name, ""))
        if tag == "meta":
            field = {"google-adsense-account": "adsense", "robots": "robots", "googlebot": "googlebot",
                     "description": "description"}.get(attrs.get("name", "").lower())
            if field:
                self.values[field].append(attrs.get("content", ""))
        if tag == "link":
            rel = attrs.get("rel", "").lower().split()
            if "canonical" in rel:
                self.values["canonical"].append(attrs.get("href", ""))
            if "alternate" in rel and "hreflang" in attrs:
                self.values["hreflang"].append([attrs["hreflang"], attrs.get("href", "")])
        if tag in ("title", "h1"):
            self.text_tag, self.parts = tag, []
        if tag == "script":
            self.script = (attrs.get("type", "").lower().strip(), attrs.get("src", ""), [])

    def handle_endtag(self, tag):
        if tag == self.text_tag:
            self.values[tag].append(normal(self.parts))
            self.text_tag = None
        if tag == "script" and self.script is not None:
            kind, src, parts = self.script
            body = "".join(parts)
            if kind == "application/ld+json":
                self.values["json-ld"].append(json.loads(body))
            if ADS.search(src) or (kind != "application/ld+json" and ADS.search(body)):
                self.values["adsense-script"].append([src, sha(body.encode()) if not src else ""])
            self.script = None
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        if tag == "main" and self.main_depth:
            self.main_depth -= 1

    def handle_data(self, data):
        if self.script is not None:
            self.script[2].append(data)
        if self.text_tag and not self.hidden:
            self.parts.append(data)
        if self.main_depth and not self.hidden:
            self.main_text.append(data)


def response(host, path, *, local=False, scheme="https", method="GET", extra=None):
    headers = {"Host": host, "User-Agent": USER_AGENT, "Accept-Encoding": "identity", **(extra or {})}
    if local:
        connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=12)
        headers.update({"CF-Connecting-IP": LOCAL_IP, "X-Forwarded-Proto": scheme,
                        "CF-Visitor": json.dumps({"scheme": scheme}, separators=(",", ":"))})
    else:
        kind = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
        connection = kind(host, timeout=12)
    try:
        connection.request(method, quote(path, safe="/:@?&=+;,$!~*'()%-._[]"), headers=headers)
        result = connection.getresponse()
        body = result.read(MAX_BODY + 1)
        if len(body) > MAX_BODY:
            raise ValueError("taille")
        return result.status, result.headers, body
    finally:
        connection.close()


def fetch(host, path, **kwargs):
    for attempt in range(2):
        try:
            return response(host, path, **kwargs)
        except (OSError, http.client.HTTPException, ValueError) as error:
            if attempt:
                raise RuntimeError(f"{host}{path.split('?')[0]} ({type(error).__name__})") from None


def fields(headers, names):
    return {name: headers.get_all(name, []) for name in names}


def location_summary(values):
    result = []
    for value in values:
        target = urlsplit(value)
        if target.hostname not in (None, APEX, WWW, MEDIA) or target.username or target.password:
            result.append("<destination hors périmètre>")
            continue
        path = target.path if target.path in ("", "/", "/fr", "/fr/", "/index", "/index/", "/download-helper") else "<chemin masqué>"
        base = f"{target.scheme}://{target.hostname}" if target.hostname else ""
        query = "?probe=1" if target.query == "probe=1" else "?<masqué>" if target.query else ""
        result.append(base + path + query + ("#<masqué>" if target.fragment else ""))
    return result


def page(body):
    parser = Page()
    parser.feed(body.decode("utf-8"))
    parser.close()
    data = parser.values
    data["hreflang"].sort()
    data["main"] = sha(normal(parser.main_text).encode())
    return data


def sitemap_paths(body, expected_count=154):
    urls = (block.findtext(SITEMAP + "loc", "") for block in ET.fromstring(body).findall(SITEMAP + "url"))
    paths = []
    for url in urls:
        target = urlsplit(url)
        if target.scheme != "https" or target.netloc != APEX or not target.path.startswith("/") or target.query or target.fragment:
            raise ValueError("URL inattendue dans le sitemap")
        paths.append(target.path)
    if len(paths) != expected_count or len(set(paths)) != expected_count:
        raise ValueError(f"{expected_count} URL distinctes attendues, {len(paths)} relevées")
    return sorted(paths)


def collect(local=False, paths=None, *, expected_count=154):
    raw_assets = {}
    assets = {}
    for path in ASSETS:
        status, headers, body = fetch(APEX, path, local=local)
        raw_assets[path] = body
        assets[path] = {"status": status, **fields(headers, ("x-robots-tag",)), "bytes": len(body), "sha256": sha(body)}
    listed = sitemap_paths(raw_assets["/sitemap.xml"], expected_count)

    def visit(path):
        status, headers, body = fetch(APEX, path, local=local)
        try:
            content = page(body) if status == 200 else {}
        except (ValueError, UnicodeError) as error:
            raise RuntimeError(f"HTML/JSON-LD illisible sur {path} ({type(error).__name__})") from None
        return path, {"status": status, **fields(headers, ("x-robots-tag",)), **content}

    with ThreadPoolExecutor(max_workers=8) as pool:
        pages = dict(pool.map(visit, listed if paths is None else paths))
    routes = {}
    for scheme, host, path in ROUTES:
        status, headers, _ = fetch(host, path, local=local, scheme=scheme)
        routes[f"{scheme}://{host}{path}"] = {"status": status, **fields(headers, ("location",))}
    for path in (NOT_FOUND, "/download-helper"):
        status, headers, _ = fetch(APEX, path, local=local)
        routes[f"https://{APEX}{path}"] = {"status": status, **fields(headers, ("content-type", "x-robots-tag"))}
    media = {}
    for index, (method, path, extra) in enumerate(MEDIA_PROBES, 1):
        status, headers, _ = fetch(MEDIA, path, local=local, method=method, extra=extra)
        label = f"{index:02} {method} {path.split('?')[0]}" + (" (ticket absent de la passerelle)" if "?" in path else "")
        cache = headers.get("cf-cache-status", "").upper()
        media[label] = {"status": status, **fields(headers, MEDIA_HEADERS), "cache-cloudflare": cache not in ("", "BYPASS", "DYNAMIC")}
    return {"schema": 1, "assets": assets, "listed": listed, "pages": pages, "routes": routes, "media": media}, raw_assets


class Report:
    def __init__(self):
        self.errors = 0

    def check(self, condition, message):
        print(f"{'OK' if condition else 'ÉCART'}  {message}", flush=True)
        if not condition:
            self.errors += 1


def invariants(report, data, name, robots):
    pages = data["pages"]
    report.check(len(pages) == 154 and all(item["status"] == 200 for item in pages.values()), f"{name} : 154 URL en HTTP 200")
    report.check(all(not item["x-robots-tag"] for item in pages.values()), f"{name} : aucun X-Robots-Tag sur les 154 URL")
    report.check(all(item.get("robots") == ["index, follow"]
                     and not any(re.search(r"noindex|\bnone\b", entry, re.I) for entry in item.get("googlebot", []))
                     for item in pages.values()), f"{name} : directives robots compatibles avec l’indexation")
    report.check(all(len(item.get("canonical", [])) == 1 and urlsplit(item["canonical"][0]).netloc == APEX
                     and urlsplit(item["canonical"][0]).scheme == "https" for item in pages.values()),
                 f"{name} : 154 canonicals HTTPS sur l’apex")
    count = sum(bool(item.get("adsense")) for item in pages.values())
    report.check(count == 114 and len(pages) - count == 40, f"{name} : meta AdSense présente {count}, absente {len(pages) - count}")
    report.check(all(asset["status"] == 200 and not asset["x-robots-tag"] for asset in data["assets"].values())
                 and not re.search(rb"(?mi)^\s*Disallow:\s*/\s*$", robots), f"{name} : ressources HTTP 200, robots.txt ouvert")
    report.check(data["routes"]["https://" + APEX + NOT_FOUND]["status"] == 404, f"{name} : page inexistante HTTP 404")
    helper = data["routes"]["https://" + APEX + "/download-helper"]
    report.check(helper["status"] == 503 and any("application/json" in v for v in helper["content-type"])
                 and helper["x-robots-tag"] == ["noindex, nofollow"], f"{name} : /download-helper 503 JSON et noindex")
    report.check(all(not item["cache-cloudflare"] for item in data["media"].values()),
                 f"{name} : sondes de téléchargement hors cache Cloudflare")


def compare(report, expected, actual, public_body=None, local_body=None):
    report.check(expected["listed"] == actual["listed"], "Même liste de 154 URL dans le sitemap")
    counts = dict.fromkeys(SEO_FIELDS, 0)
    identical = 0
    for path, origin in expected["pages"].items():
        observed = actual["pages"].get(path, {})
        different = []
        for key in SEO_FIELDS:
            if key in origin and key in observed and origin[key] == observed[key]:
                counts[key] += 1
            else:
                different.append(key)
        if different:
            report.check(False, f"{path} : {', '.join(different)}")
        else:
            identical += 1
    for key, count in counts.items():
        report.check(count == 154, f"{key} : {count}/154")
    report.check(identical == 154, f"Parité complète des pages : {identical}/154")
    for path in ASSETS:
        baseline, candidate = expected["assets"][path], actual["assets"][path]
        same = baseline == candidate
        if public_body is not None and local_body is not None:
            same = same and public_body[path] == local_body[path]
        report.check(same, f"{path} : {candidate['bytes']} octets, SHA-256 {candidate['sha256'][:12]}"
                           + ("" if same else f" (référence {baseline['bytes']} octets, {baseline['sha256'][:12]})"))
    compare_routes(report, expected, actual)


def compare_routes(report, expected, actual):
    for section in ("routes", "media"):
        for label, baseline in expected[section].items():
            candidate = actual[section].get(label, {})
            different = [key for key, value in baseline.items() if candidate.get(key) != value]
            summary = "" if not different else f" (référence HTTP {baseline['status']}; écarts {', '.join(different)})"
            if candidate.get("location") or baseline.get("location"):
                location = candidate.get("location", [])
                reference = baseline.get("location", [])
                summary += f" ; Location {location_summary(location)}" + (f" au lieu de {location_summary(reference)}" if location != reference else "")
            report.check(not different, f"{label} : HTTP {candidate.get('status')}{summary}")


def check_recipe(report, paths):
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda path: fetch(RECIPE, path, local=True), paths))
    count = sum(status == 200 and headers.get_all("x-robots-tag") == ["noindex, nofollow"]
                for status, headers, _ in responses)
    report.check(count == 154, f"Recette : HTTP 200 et noindex, nofollow sur {count}/154 URL")
    status, headers, body = fetch(RECIPE, "/robots.txt", local=True)
    report.check(status == 200 and headers.get_all("x-robots-tag") == ["noindex, nofollow"]
                 and body.splitlines() == [b"User-agent: *", b"Disallow: /"], f"Recette : robots.txt fermé, {len(body)} octets")
    status, headers, _ = fetch(RECIPE, "/download-helper", local=True)
    report.check(status == 200 and headers.get_all("x-robots-tag") == ["noindex, nofollow"]
                 and "text/html" in headers.get("content-type", ""), "Recette : /download-helper HTTP 200 HTML et noindex")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--capture", action="store_true", help="Print the live production reference as JSON")
    modes.add_argument("--public-against", type=Path, help="Compare live public production to a saved reference")
    args = cli.parse_args()
    report = Report()
    if args.public_against:
        expected = json.loads(args.public_against.read_text())
        if expected["schema"] != 1:
            raise ValueError("Format de référence inconnu")
        from common import BASE, STATE, lock
        import seo_manifest

        link = BASE / "current"
        with lock(STATE / "change.lock") if link.is_symlink() else nullcontext():
            if not link.is_symlink() or link.resolve().name == seo_manifest.BASELINE:
                current, body = collect(paths=expected["listed"])
                invariants(report, current, "Public", body["/robots.txt"])
                compare(report, expected, current)
            else:
                manifest = seo_manifest.from_release(link.resolve(strict=True))
                seo_manifest.audit(manifest)
                expected_count = sum(item["sitemap"] for item in manifest["pages"].values())
                current, _ = collect(paths=[], expected_count=expected_count)
                report.check(expected["assets"]["/favicon.ico"] == current["assets"]["/favicon.ico"], "/favicon.ico identique")
                compare_routes(report, expected, current)
    else:
        public, body = collect()
        if args.capture:
            # Keep JSON stdout suitable for an atomic, operator-managed snapshot.
            from contextlib import redirect_stdout
            with redirect_stdout(sys.stderr):
                invariants(report, public, "OVH public", body["/robots.txt"])
            if not report.errors:
                print(json.dumps(public, sort_keys=True, ensure_ascii=False))
            return bool(report.errors)
        invariants(report, public, "OVH public", body["/robots.txt"])
        local, candidate = collect(local=True, paths=public["listed"])
        invariants(report, local, "ThinkCentre", candidate["/robots.txt"])
        compare(report, public, local, body, candidate)
        check_recipe(report, public["listed"])
    print(f"RÉSULTAT {'ÉCART' if report.errors else 'OK'} — code {int(bool(report.errors))}, {report.errors} contrôle(s) en écart")
    return bool(report.errors)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, KeyError, ET.ParseError) as error:
        detail = str(error) if isinstance(error, RuntimeError) or type(error) is ValueError else type(error).__name__
        print(f"ÉCART  audit interrompu : {detail}", file=sys.stderr)
        raise SystemExit(1) from None
