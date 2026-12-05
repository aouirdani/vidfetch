"""Manage the VidFetch namespace and its two dedicated filters."""

import concurrent.futures
import hashlib
import ipaddress
import json
import os
import pwd
import re
import time
from pathlib import Path

from common import ACCOUNTS, BASE, CONF, RUN, WORKER, KitError, command, load, lock, output, require, save, unit

NS = "vidfetch-worker"
PARENT = "eno1"
LINK = "vf-home"
LAN = ipaddress.IPv4Network("192.168.1.0/24")
GATEWAY = "192.168.1.254"
GATEWAY_MAC = "38:35:fb:de:dc:cc"
RESOLVERS = ("1.1.1.1", "8.8.8.8")
RESOLV_CONF = "".join(f"nameserver {address}\n" for address in RESOLVERS) + "options timeout:2 attempts:2\n"
NS_TABLE = "vidfetch_ns_policy"
ARP_TABLE = "vidfetch_ns_arp"
HOST_TABLE = "vidfetch_host_guard"
READY_LINK = "ready_link"
NAMESPACE_RULE_COUNT = 16
NS_FILE = Path("/run/netns") / NS
PROFILE = RUN / "isolation.json"
NETWORK = RUN / "network.json"
GUARD = RUN / "guard.json"
PORTS = {"caddy": (3001, 8789), "gateway": (18788,), "tunnel": (8080,)}
RESERVED = (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16",
    "172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16",
    "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4",
)


def config(settings):
    require(set(settings) == {"address", "dhcp_first", "dhcp_last"}, "IP statique et limites DHCP attendues")
    ip, first, last = (ipaddress.IPv4Address(settings[key]) for key in ("address", "dhcp_first", "dhcp_last"))
    require(all(value in LAN for value in (ip, first, last)) and first <= last, "Plage DHCP hors du LAN configuré")
    require(ip not in (LAN.network_address, LAN.broadcast_address, ipaddress.IPv4Address(GATEWAY)), "IP statique réservée")
    require(not first <= ip <= last, "IP statique dans la plage DHCP")
    return str(ip)


def identities():
    users = {role: pwd.getpwnam(name) for role, name in ACCOUNTS.items()}
    require(all(0 < user.pw_uid < 1000 for user in users.values()), "Les comptes dédiés doivent être des comptes système")
    uid_map = {role: user.pw_uid for role, user in users.items()}
    require(len(set(uid_map.values())) == len(users), "UID VidFetch en collision")
    for role, user in users.items():
        others = [entry.pw_name for entry in pwd.getpwall() if entry.pw_uid == user.pw_uid]
        require(others == [ACCOUNTS[role]], "UID VidFetch partagé avec un service existant")
    return uid_map


def host_rules(uid):
    rules = []
    for role, ports in PORTS.items():
        ports_text = str(ports[0]) if len(ports) == 1 else "{ " + ", ".join(map(str, ports)) + " }"
        rules.append(f'  oifname "lo" ip daddr 127.0.0.1 tcp dport {ports_text} meta skuid != {uid[role]} counter reject with tcp reset')
    return (
        f"table inet {HOST_TABLE} {{\n chain output {{\n"
        "  type filter hook output priority -5; policy accept;\n"
        + "\n".join(rules) + "\n }\n}\n"
    )


def namespace_rules(uid, local, public):
    worker, relay = uid["worker"], uid["relay"]
    return f"""table inet {NS_TABLE} {{
 set reserved {{ type ipv4_addr; flags interval; elements = {{ {', '.join(RESERVED)} }} }}
 set box_public {{ type ipv4_addr; elements = {{ {public} }} }}
 set resolvers {{ type ipv4_addr; elements = {{ {', '.join(RESOLVERS)} }} }}
 set {READY_LINK} {{ type ifname; }}
 counter deny_reserved {{ }}
 counter deny_box {{ }}
 counter deny_other {{ }}
 chain input {{
  type filter hook input priority 0; policy drop;
  ct state invalid drop
  meta nfproto ipv6 drop
  iifname "lo" accept
  iifname @{READY_LINK} ct state established,related accept
 }}
 chain output {{
  type filter hook output priority 0; policy drop;
  ct state invalid drop
  meta nfproto ipv6 counter name deny_other drop
  oifname "lo" ip daddr 127.0.0.1 meta skuid {relay} tcp dport 8788 accept
  oifname "lo" ip saddr 127.0.0.1 ip daddr 127.0.0.1 meta skuid {worker} tcp sport 8788 ct state established accept
  ip daddr @reserved counter name deny_reserved drop
  ip daddr @box_public counter name deny_box drop
  oifname @{READY_LINK} meta skuid {worker} ip daddr @resolvers udp dport 53 accept
  oifname @{READY_LINK} meta skuid {worker} ip daddr @resolvers tcp dport 53 accept
  oifname @{READY_LINK} meta skuid {worker} meta nfproto ipv4 tcp dport {{ 80, 443 }} accept
  counter name deny_other drop
 }}
}}
table arp {ARP_TABLE} {{
 set {READY_LINK} {{ type ifname; }}
 chain input {{
  type filter hook input priority 0; policy drop;
  iifname @{READY_LINK} arp saddr ip {GATEWAY} arp saddr ether {GATEWAY_MAC} arp daddr ip {local} accept
 }}
 chain output {{
  type filter hook output priority 0; policy drop;
  oifname @{READY_LINK} arp saddr ip {local} arp daddr ip {GATEWAY} accept
 }}
}}
"""


def nft(*args, in_ns=False, **kwargs):
    prefix = ("ip", "netns", "exec", NS) if in_ns else ()
    return command(*prefix, "nft", *args, **kwargs)


def clean(value, ignore_set=None):
    if isinstance(value, dict):
        excluded = {"handle", "packets", "bytes"}
        if ignore_set and value.get("name") == ignore_set and value.get("type") in ("ipv4_addr", "ifname"):
            excluded.add("elem")
        return {key: clean(item, ignore_set) for key, item in value.items() if key not in excluded}
    if isinstance(value, list):
        return [clean(item, ignore_set) for item in value if not (isinstance(item, dict) and "metainfo" in item)]
    return value


def fingerprint(doc, ignore_set=None):
    data = json.dumps(clean(doc, ignore_set), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def table(family, name, in_ns=False):
    return json.loads(nft("--json", "list", "table", family, name, in_ns=in_ns).stdout)["nftables"]


def ns_ruleset():
    declared = json.loads(nft("--json", "list", "tables", in_ns=True).stdout)["nftables"]
    tables = {(item["table"]["family"], item["table"]["name"]) for item in declared if "table" in item}
    require(tables == {("inet", NS_TABLE), ("arp", ARP_TABLE)}, "Tables inattendues dans le namespace")
    return table("inet", NS_TABLE, True) + table("arp", ARP_TABLE, True)


def host_check():
    require(GUARD.is_file(), "Empreinte du garde hôte absente")
    require(fingerprint(table("inet", HOST_TABLE)) == load(GUARD)["rules"], "Garde hôte modifié")


def host_up():
    RUN.mkdir(mode=0o755, exist_ok=True)
    require(not RUN.is_symlink() and RUN.stat().st_uid == os.geteuid(), "Répertoire runtime VidFetch inattendu")
    # The worker must be able to traverse the directory to read the public profile.
    RUN.chmod(0o755)
    guard = host_rules(identities())
    transaction = f"add table inet {HOST_TABLE}\ndelete table inet {HOST_TABLE}\n" + guard
    nft("--check", "-f", "-", input=transaction)
    nft("-f", "-", input=transaction)
    live = table("inet", HOST_TABLE)
    require(sum("rule" in item for item in live) == len(PORTS), "Garde hôte incomplet")
    save(GUARD, {"rules": fingerprint(live)})


def host_down():
    GUARD.unlink(missing_ok=True)
    nft("delete", "table", "inet", HOST_TABLE, check=False)


def public_address():
    values = []
    for url in ("https://api.ipify.org", "https://checkip.amazonaws.com"):
        result = output(
            "curl", "--silent", "--fail", "--ipv4", "--interface", PARENT, "--noproxy", "*",
            "--connect-timeout", "3", "--max-time", "5", "--max-filesize", "64", url, timeout=6,
        ).strip()
        address = ipaddress.IPv4Address(result)
        require(address.is_global and not address.is_multicast, "Adresse publique invalide")
        values.append(address)
    require(values[0] == values[1], "Adresse publique incohérente")
    return str(values[0])


def wait_for_public_address():
    # A configured interface can precede working DNS or IPv4 egress at boot.
    for attempt in range(5):
        try:
            return public_address()
        except (KitError, ValueError) as error:
            if attempt == 4:
                raise KitError("Adresse IPv4 publique indisponible au démarrage VidFetch") from error
            time.sleep(3)


def named_namespace():
    if not NS_FILE.exists():
        return False
    return NETWORK.is_file() and load(NETWORK).get("inode") == NS_FILE.stat().st_ino


def ip_ns(*args, **kwargs):
    return command("ip", "-n", NS, *args, **kwargs)


def cut():
    try:
        try:
            PROFILE.unlink(missing_ok=True)
        finally:
            if named_namespace() and ip_ns("link", "show", "dev", LINK, check=False).returncode == 0:
                lowered = ip_ns("link", "set", "dev", LINK, "down", check=False)
                if lowered.returncode:
                    ip_ns("link", "delete", "dev", LINK)
    finally:
        unit("--no-block", "stop", WORKER, check=False)


def down():
    cut()
    if named_namespace():
        command("ip", "netns", "delete", NS)
    NETWORK.unlink(missing_ok=True)


def prepare():
    host_check()
    uid = identities()
    settings = load(CONF / "network.json")
    local = config(settings)
    if NS_FILE.exists():
        require(named_namespace(), "Namespace existant hors du kit")
        down()
    public = wait_for_public_address()
    host_addrs = json.loads(output("ip", "-j", "-4", "address", "show", "dev", PARENT))
    require(any(entry["prefixlen"] == 24 and ipaddress.IPv4Address(entry["local"]) in LAN
                for device in host_addrs for entry in device.get("addr_info", [])), "eno1 n'est pas sur le LAN configuré")
    require(all(entry["local"] != local for device in host_addrs for entry in device.get("addr_info", [])),
            "Adresse déjà portée par eno1")
    PROFILE.unlink(missing_ok=True)
    command("ip", "netns", "add", NS)
    inode = NS_FILE.stat().st_ino
    try:
        save(NETWORK, {"inode": inode})
        for interface in ("all", "default", "lo"):
            command("ip", "netns", "exec", NS, "sysctl", "-q", "-w", f"net.ipv6.conf.{interface}.disable_ipv6=1")
        command("ip", "netns", "exec", NS, "sysctl", "-q", "-w", "net.ipv4.ip_forward=0")
        rules = namespace_rules(uid, local, public)
        nft("--check", "-f", "-", in_ns=True, input=rules)
        nft("-f", "-", in_ns=True, input=rules)
        active = ns_ruleset()
        require(sum("rule" in rule for rule in active) == NAMESPACE_RULE_COUNT, "Règles du namespace incomplètes")
        save(NETWORK, {"inode": inode, "rules": fingerprint(active), "public": [public], "settings": settings})
        # The interface is created in the filtered namespace and remains down during setup.
        command("arping", "-D", "-I", PARENT, "-c", "2", "-w", "4", local, timeout=5)
        command("ip", "link", "add", "link", PARENT, "name", LINK, "netns", NS, "type", "macvlan", "mode", "bridge")
        command("ip", "netns", "exec", NS, "sysctl", "-q", "-w", f"net.ipv6.conf.{LINK}.disable_ipv6=1")
        ip_ns("address", "add", f"{local}/24", "dev", LINK)
        ip_ns("neigh", "replace", GATEWAY, "lladdr", GATEWAY_MAC, "nud", "permanent", "dev", LINK)
        require(fingerprint(ns_ruleset()) == load(NETWORK)["rules"], "Règles modifiées pendant la préparation")
        host_check()
        ip_ns("link", "set", "dev", "lo", "up")
        # Linux needs an administratively up interface for the default route.
        # Both IP and ARP remain blocked on it by the empty interface sets.
        ip_ns("link", "set", "dev", LINK, "up")
        ip_ns("route", "replace", "default", "via", GATEWAY, "dev", LINK)
        topology(local)
        require(fingerprint(ns_ruleset()) == fingerprint(active), "Règles modifiées pendant la configuration du lien")
        ready = f'add element inet {NS_TABLE} {READY_LINK} {{ "{LINK}" }}\nadd element arp {ARP_TABLE} {READY_LINK} {{ "{LINK}" }}\n'
        nft("-f", "-", in_ns=True, input=ready)
        enabled = ns_ruleset()
        elements = [entry["set"].get("elem") for entry in enabled if entry.get("set", {}).get("name") == READY_LINK]
        require(elements == [[LINK], [LINK]] and fingerprint(enabled, READY_LINK) == fingerprint(active, READY_LINK),
                "Activation de l’interface non confirmée")
        save(NETWORK, {"inode": inode, "rules": fingerprint(enabled), "public": [public], "settings": settings})
    except BaseException:
        down()
        raise


def topology(local):
    for interface in ("all", "default", "lo", LINK):
        knob = f"net.ipv6.conf.{interface}.disable_ipv6"
        require(output("ip", "netns", "exec", NS, "sysctl", "-n", knob).strip() == "1", "IPv6 actif dans le namespace")
    links = json.loads(ip_ns("-j", "-details", "link", "show").stdout)
    require({item["ifname"] for item in links} == {"lo", LINK}, "Interface inattendue dans le namespace")
    macvlan = next(item for item in links if item["ifname"] == LINK)
    require("UP" in macvlan["flags"] and macvlan.get("linkinfo", {}).get("info_kind") == "macvlan"
            and macvlan["linkinfo"]["info_data"]["mode"] == "bridge", "macvlan indisponible")
    parent = json.loads(output("ip", "-j", "link", "show", "dev", PARENT))[0]["ifindex"]
    require(macvlan.get("link_index") == parent, "Parent du macvlan inattendu")
    addresses = json.loads(ip_ns("-j", "-4", "address", "show", "dev", LINK).stdout)[0]["addr_info"]
    require([(entry["local"], entry["prefixlen"]) for entry in addresses] == [(local, 24)], "IP du macvlan inattendue")
    routes = json.loads(ip_ns("-j", "-4", "route", "show").stdout)
    require(len(routes) == 2 and any(route.get("gateway") == GATEWAY and route.get("dst") == "default"
                                    and route.get("dev") == LINK for route in routes), "Routes du namespace inattendues")
    neighbours = json.loads(ip_ns("-j", "neigh", "show", "dev", LINK).stdout)
    require(len(neighbours) == 1 and neighbours[0]["dst"] == GATEWAY and neighbours[0].get("lladdr") == GATEWAY_MAC
            and "PERMANENT" in neighbours[0].get("state", []), "Voisin ARP de la Bbox inattendu")


def as_role(role, *args, **kwargs):
    user = pwd.getpwnam(ACCOUNTS[role])
    return command("ip", "netns", "exec", NS, "setpriv", "--reuid", user.pw_uid, "--regid", user.pw_gid,
                   "--clear-groups", "--no-new-privs", "--bounding-set=-all", "/usr/bin/env", "-i",
                   "PATH=/usr/bin:/bin", "LC_ALL=C", *args, **kwargs)


def counter(name):
    data = json.loads(nft("--json", "list", "counter", "inet", NS_TABLE, name, in_ns=True).stdout)
    return next(item["counter"]["packets"] for item in data["nftables"] if "counter" in item)


def dns(resolver, tcp=False):
    args = ["dig", f"@{resolver}", "+time=2", "+tries=1", "+short", "A", "www.tiktok.com"]
    if tcp:
        args.insert(1, "+tcp")
    result = as_role("worker", *args, timeout=4).stdout.splitlines()
    addresses = [item for item in result if re.fullmatch(r"[0-9.]+", item)]
    require(addresses and all(ipaddress.IPv4Address(item).is_global for item in addresses), "DNS public indisponible")
    return addresses[0]


def check_egress(public):
    host_addrs = json.loads(output("ip", "-j", "-4", "addr", "show", "dev", PARENT))
    host_ip = next(entry["local"] for device in host_addrs for entry in device["addr_info"]
                   if ipaddress.IPv4Address(entry["local"]) in LAN)
    probe = BASE / "kit" / "probe.py"
    negative = [
        ("worker", "tcp", GATEWAY, 443, "deny_reserved"),
        ("worker", "tcp", host_ip, 443, "deny_reserved"),
        ("worker", "tcp", "10.0.0.1", 443, "deny_reserved"),
        ("worker", "tcp", "100.64.0.1", 443, "deny_reserved"),
        ("worker", "tcp", "127.0.0.1", 2368, "deny_reserved"),
        ("worker", "tcp", "127.0.0.1", 8090, "deny_reserved"),
        ("worker", "tcp", "127.0.0.1", 8000, "deny_reserved"),
        ("worker", "tcp", public, 443, "deny_box"),
        ("worker", "udp", RESOLVERS[0], 123, "deny_other"),
        ("worker", "dns-udp", "9.9.9.9", 53, "deny_other"),
        ("worker", "tcp", "9.9.9.9", 53, "deny_other"),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        answers = list(pool.map(lambda query: dns(*query), [(resolver, tcp) for resolver in RESOLVERS for tcp in (False, True)]))
    destination = answers[0]
    negative.append(("relay", "tcp", destination, 443, "deny_other"))
    for name in ("deny_reserved", "deny_box", "deny_other"):
        tests = [entry for entry in negative if entry[-1] == name]
        before = counter(name)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda entry: as_role(entry[0], "/usr/bin/python3", probe, *entry[1:4], timeout=4), tests))
        require(counter(name) >= before + len(tests), "Le compteur de refus ne confirme pas les sondes d'isolation")
    as_role("worker", "/usr/bin/python3", probe, "tcp", "2606:4700:4700::1111", 443, timeout=4)
    code = as_role("worker", "curl", "--silent", "--ipv4", "--noproxy", "*", "--connect-timeout", "3",
                   "--max-time", "5", "--head", "--output", "/dev/null", "--write-out", "%{http_code}",
                   "--resolve", f"www.tiktok.com:443:{destination}", "https://www.tiktok.com/", timeout=6).stdout.strip()
    require(re.fullmatch(r"[1-5][0-9]{2}", code), "HTTPS public indisponible")


def assert_profile():
    host_check()
    require(named_namespace() and PROFILE.is_file(), "Profil d'isolation absent")
    state, profile = load(NETWORK), load(PROFILE)
    require(profile.get("rulesVerified") is True and profile["namespaceInode"] == state["inode"]
            and profile.get("rulesSha256") == state["rules"], "Profil d'isolation périmé")
    require(fingerprint(ns_ruleset()) == state["rules"], "Empreinte du namespace modifiée")
    require(time.time() - profile["checkedAt"] < 100, "Dernière vérification trop ancienne")


def verify():
    try:
        with lock(RUN / "network.lock"):
            host_check()
            require(named_namespace(), "Namespace du kit absent")
            state = load(NETWORK)
            require(load(CONF / "network.json") == state["settings"], "Configuration réseau modifiée")
            require((CONF / "resolv.conf").read_text() == RESOLV_CONF, "Résolveurs inattendus")
            local = config(state["settings"])
            topology(local)
            before = ns_ruleset()
            require(fingerprint(before) == state["rules"], "Empreinte des règles modifiée")
            current = public_address()
            if current not in state["public"]:
                require(len(state["public"]) < 64, "Trop de changements d'adresse publique depuis le démarrage")
                nft("add", "element", "inet", NS_TABLE, "box_public", "{", current, "}", in_ns=True)
                modified = ns_ruleset()
                live_set = next(entry["set"] for entry in modified if entry.get("set", {}).get("name") == "box_public")
                require(fingerprint(before, "box_public") == fingerprint(modified, "box_public")
                        and set(live_set.get("elem", [])) == set(state["public"]) | {current}, "Mise à jour des règles inattendue")
                state["public"].append(current)
                state["rules"] = fingerprint(modified)
                save(NETWORK, state)
            check_egress(current)
            host_check()
            require(fingerprint(ns_ruleset()) == state["rules"], "Règles modifiées pendant la vérification")
            uid = identities()
            save(PROFILE, {"version": "vidfetch-netns-v1", "backendUid": uid["worker"], "proxyUid": uid["relay"],
                           "namespaceInode": state["inode"], "rulesSha256": state["rules"],
                           "checkedAt": int(time.time()), "rulesVerified": True}, mode=0o644)
            print("Isolation vérifiée (IPv4, DNS, HTTPS, restrictions UID et filtrage local)")
    except BaseException:
        cut()
        raise
