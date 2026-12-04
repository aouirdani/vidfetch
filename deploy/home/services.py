"""Read the protected services without printing logs or credentials."""

import http.client
import json
import re
import socket
from pathlib import Path
from urllib.parse import urlsplit

from common import KIT, KitError, load, output, require

SETTINGS = load(KIT / "host-services.json")


class LocalAPI(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SETTINGS["engineSocket"])


def engine_get(path):
    client = LocalAPI("localhost", timeout=5)
    try:
        client.request("GET", path)
        response = client.getresponse()
        require(response.status == 200, "Inventaire des conteneurs indisponible")
        return json.load(response)
    finally:
        client.close()


def route_target(service):
    address = urlsplit(service)
    if address.scheme not in ("http", "https") or not address.hostname:
        return None
    if address.username or address.password or address.query or address.fragment:
        return None
    return [address.scheme, address.hostname, address.port, address.path]


def parse_ingress(message):
    marker = re.search(r"\bconfig=", message)
    if not marker:
        return []
    try:
        data, _ = json.JSONDecoder().raw_decode(message[marker.end():])
        return (json.loads(data) if isinstance(data, str) else data).get("ingress", [])
    except (ValueError, AttributeError):
        return []


def kitchen_route():
    host = SETTINGS["ghostHostname"]
    service = SETTINGS["tunnelUnit"]
    pid = int(output("systemctl", "show", service, "--property=MainPID", "--value").strip())
    require(pid > 1, "Tunnel Kitchen by Lola indisponible")
    journal = output("journalctl", "--no-pager", "-q", "-u", service, "-n", "30",
                     "-o", "json", "--grep=Updated to new configuration", f"_PID={pid}", check=False)
    for line in reversed(journal.splitlines()):
        try:
            routes = parse_ingress(json.loads(line).get("MESSAGE", ""))
        except (ValueError, TypeError):
            continue
        if not routes:
            continue
        match = [route_target(route.get("service", "")) for route in routes
                 if route.get("hostname") in (host, "www." + host)]
        require(match and all(match), "Route Kitchen by Lola absente de la configuration du tunnel")
        return sorted(match, key=repr)
    args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().rstrip("\0").split("\0")
    configured = next((arg.split("=", 1)[1] for arg in args if arg.startswith("--config=")), None)
    if "--config" in args:
        configured = args[args.index("--config") + 1]
    paths = [configured] if configured else ["/etc/cloudflared/config.yml", "/etc/cloudflared/config.yaml"]
    for path in paths:
        if path and Path(path).is_file():
            binary = Path(f"/proc/{pid}/exe").resolve()
            rule = output(binary, "tunnel", "--config", path, "ingress", "rule", f"https://{host}/")
            match = re.search(r"(?m)^\s*service:\s*(\S+)", rule)
            require(match and route_target(match.group(1)), "Route Kitchen by Lola illisible")
            return [route_target(match.group(1))]
    raise KitError("Route du tunnel Kitchen by Lola introuvable dans la configuration et le journal")


def wildcard_ports():
    found = set()
    for family, wildcard in (("-4", {"0.0.0.0", "*"}), ("-6", {"[::]", "::", "*"})):
        for row in output("ss", "-H", family, "-ltn", "( sport = :80 or sport = :443 )").splitlines():
            local = row.split()[3]
            address, _, port = local.rpartition(":")
            if address in wildcard:
                found.add(f"{'IPv4' if family == '-4' else 'IPv6'}:{port}")
    return sorted(found)


def reboot_observation():
    listens = wildcard_ports()
    try:
        containers = engine_get("/containers/json?all=1")
        state = next((entry["State"] for entry in containers if "/" + SETTINGS["traefik"] in entry["Names"]), "absent")
    except (KitError, OSError):
        state = "indisponible"
    print(f"Traefik après redémarrage : {state}. Écoutes génériques 80/443 : {', '.join(listens) or 'aucune'}.")
    if state != "exited" or listens:
        print("Écart à examiner avec l’éditeur.")


def container_state(entries):
    return {"/".join(sorted(item["Names"])): [item["Id"], item["State"],
                                             sorted(item["Ports"], key=lambda port: json.dumps(port, sort_keys=True))]
            for item in entries}


def http_status(origin, *options):
    return output("curl", "--silent", "--noproxy", "*", "--max-time", "5", "--output", "/dev/null",
                  "--write-out", "%{http_code}", *options, origin + "/", check=False).strip()


def snapshot():
    protected = {unit: output("systemctl", "show", unit, "--property=ActiveState,MainPID", "--value").splitlines()
                 for unit in SETTINGS["units"]}
    containers = container_state(engine_get("/containers/json?all=1"))
    route = kitchen_route()
    ghost = http_status(SETTINGS["ghostOrigin"], "--header", "Host: " + SETTINGS["ghostHostname"],
                        "--header", "X-Forwarded-Proto: https")
    require(bool(re.fullmatch(r"[23][0-9][0-9]", ghost)), "Ghost local ne répond pas avec un statut 2xx/3xx")
    return {"units": protected, "containers": containers, "kitchen_route": route, "ghost_http": ghost,
            "coolify_http": http_status(SETTINGS["coolifyOrigin"]), "beszel_http": http_status(SETTINGS["beszelOrigin"])}


def intact(before):
    after = snapshot()
    changed = [key for key, value in before.items() if after[key] != value]
    require(not changed, "État des services protégé modifié : " + ", ".join(changed))
    print("Services intacts, route Kitchen by Lola vérifiée, Ghost local HTTP " + after["ghost_http"])
