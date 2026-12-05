"""Probe the recipe hostname through the dedicated Caddy listener."""

import json
import subprocess
import time

from common import ACCOUNTS, KitError, require

RECIPE = "recette.vidfetch.app"
PRODUCTION = "vidfetch.app"
MEDIA = "dl.vidfetch.app"


def request(host, path, *, origin=None, method="GET"):
    args = ["runuser", "-u", ACCOUNTS["tunnel"], "--", "curl", "--silent", "--noproxy", "*", "--include",
            "--max-time", "8", "--max-filesize", str(2 * 1024**2), "--resolve", f"{host}:8080:127.0.0.1",
            "--header", f"Host: {host}", "--header", "CF-Connecting-IP: 203.0.113.76", "--request", method]
    if origin:
        args += ["--header", f"Origin: https://{origin}", "--header", "Sec-Fetch-Site: same-origin"]
    result = subprocess.run([*args, f"http://{host}:8080{path}"], stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, check=False, timeout=10)
    raw_headers, separator, body = result.stdout.partition(b"\r\n\r\n")
    require(result.returncode == 0 and bool(separator), f"Sonde Caddy indisponible sur {host}{path}")
    status, *lines = raw_headers.decode("iso-8859-1").splitlines()
    headers = {}
    for line in lines:
        name, _, value = line.partition(":")
        headers.setdefault(name.lower(), []).append(value.strip())
    return int(status.split()[1]), headers, body


def check():
    for path in ("/", "/robots.txt"):
        status, headers, body = request(RECIPE, path)
        require(status == 200 and headers.get("x-robots-tag") == ["noindex, nofollow"],
                f"En-tête noindex recette inattendu sur {path}")
        if path == "/robots.txt":
            require(body.splitlines() == [b"User-agent: *", b"Disallow: /"], "robots.txt de recette inattendu")
    for host, expected in ((PRODUCTION, MEDIA), (RECIPE, RECIPE)):
        status, _, body = request(host, "/api/download-access")
        data = json.loads(body)
        require(status == 200 and data.get("available") is True and data.get("gatewayOrigin") == f"https://{expected}",
                f"Origine de téléchargement incorrecte pour {host}")
        status, _, body = request(host, "/api/health")
        require(status == 200 and json.loads(body).get("downloads", {}).get("available") is True,
                f"Téléchargements indisponibles pour {host}")
    for path in ("/api/transfer/download", "/api/download"):
        status, headers, _ = request(RECIPE, path, origin=RECIPE, method="OPTIONS")
        require(status == 204 and headers.get("access-control-allow-origin") == [f"https://{RECIPE}"],
                f"Origine recette refusée pour {path}")
        status, _, body = request(RECIPE, path, origin=PRODUCTION, method="OPTIONS")
        require(status == 403 and json.loads(body).get("code") == "FORBIDDEN_ORIGIN", f"Origine inattendue pour {path}")
    for host, path in ((PRODUCTION, "/api/transfer/download"), (MEDIA, "/api/download")):
        status, _, body = request(host, path, origin=RECIPE, method="OPTIONS")
        require(status == 403 and json.loads(body).get("code") == "FORBIDDEN_ORIGIN", f"Origine recette acceptée sur {host}")
    status, _, body = request(RECIPE, "/download-helper?lang=fr")
    require(status == 200 and b'const allowed=["https://recette.vidfetch.app"]' in body, "Popup recette hors périmètre")
    print("Recette locale : noindex, robots.txt fermé, origines direct et popup distinctes de la production")


def await_tunnel():
    for _ in range(25):
        result = subprocess.run(["curl", "--silent", "--fail", "--noproxy", "*", "--max-time", "2",
                                 "--output", "/dev/null", "http://127.0.0.1:21970/ready"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if result.returncode == 0:
            print("Tunnel dédié connecté à Cloudflare")
            return
        time.sleep(1)
    raise KitError("Le tunnel VidFetch ne signale pas de connexion Cloudflare")
