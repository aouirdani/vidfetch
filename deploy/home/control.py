#!/usr/bin/env python3
"""Install, verify and roll back the dedicated VidFetch home services."""

import argparse
import json
import os
import platform
import pwd
import re
import shutil
import stat
import sys
import time
from pathlib import Path

import isolation
import migrate
import services
from common import (
    ACCOUNTS, BASE, CADDY, CONF, GATEWAY, HOST_GUARD, KIT, NETNS_UNIT, RELAY, RUN, STATE,
    TIMER, TUNNEL, UNITS, VERIFY_UNIT, WEB, WORKER, KitError, atomic, command, load, lock,
    output, require, save, unit,
)
from release import activate, unpack_release

OLD = ("vidfetch-worker.service", "vidfetch-gateway.service", "vidfetch-egress.service", "vidfetch-watchdog.service")
BASE_UNITS = (HOST_GUARD, WEB, GATEWAY, CADDY)
BOOT_CHECK = "vidfetch-home-observe-boot.service"
NETWORK_UNITS = (TIMER, BOOT_CHECK, WORKER, RELAY + ".socket", RELAY + ".service", VERIFY_UNIT, NETNS_UNIT)
TOOL_NAMES = ("node", "yt-dlp", "ffmpeg", "caddy", "cloudflared")
PLANS = {
    "phase2": "Sauvegarder et retirer les unités inactives. Installer la release, le garde, Next, la passerelle et Caddy.",
    "phase3": "Enregistrer l’IP hors DHCP, filtrer le namespace, vérifier l’isolation puis activer le relais et le moteur.",
    "phase4": "Recevoir l’export privé, sauvegarder la configuration et la base locale, puis vérifier leur remplacement.",
    "phase6": "Sauvegarder les origines et configurer le seul tunnel VidFetch pour la recette.",
    "phase7": "Configurer les origines de production du seul VidFetch. Le DNS est géré dans le tableau de bord.",
}


def backups(stage):
    return STATE / "rollback" / stage


def completed(stage):
    return (backups(stage) / "complete").is_file()


def begin(stage):
    destination = backups(stage)
    require(not destination.exists(), f"Sauvegarde {stage} déjà présente. Vérifier ou annuler cette tentative.")
    destination.mkdir(parents=True, mode=0o700)
    return destination


def finish(stage):
    atomic(backups(stage) / "complete", "1\n")


def clear_transaction(stage):
    directory = backups(stage)
    if directory.exists():
        target = directory.with_name(f"{stage}-retour-{time.time_ns()}")
        directory.rename(target)


def tool_paths(args):
    chosen = {}
    for name in TOOL_NAMES:
        path = getattr(args, name.replace("-", "_")) or shutil.which(name)
        require(bool(path), f"Binaire manquant : {name}")
        path = Path(path).resolve(strict=True)
        for parent in (path, *path.parents):
            info = parent.stat()
            require(info.st_uid == 0 and not info.st_mode & 0o022, f"Chemin de {name} modifiable par un autre utilisateur")
        require(path.is_file() and os.access(path, os.X_OK), f"Binaire {name} invalide")
        chosen[name] = path
    require(output(chosen["node"], "--version").startswith("v22."), "Node 22 est requis")
    require("--token-file" in output(chosen["cloudflared"], "tunnel", "run", "--help"), "Le binaire du tunnel ne gère pas les fichiers de jetons")
    return chosen


def legacy_units():
    for name in OLD:
        for path in (UNITS / name, UNITS / f"{name}.d"):
            if path.exists() or path.is_symlink():
                yield path
        for path in UNITS.glob(f"*.wants/{name}"):
            if path.is_symlink():
                yield path
        for path in UNITS.glob(f"*.requires/{name}"):
            if path.is_symlink():
                yield path


def legacy_preflight():
    require(not isolation.NS_FILE.exists(), "Le namespace absent en phase 0 est réapparu. Refaire son inventaire.")
    tables = output("nft", "list", "tables")
    require(not any(re.search(rf"\b{name}\b", tables) for name in ("vidfetch_ns_guard", isolation.HOST_TABLE)),
            "Table VidFetch déjà présente. Refaire son inventaire.")
    for name in OLD:
        require(command("systemctl", "is-active", "--quiet", name, check=False).returncode != 0,
                f"Ancienne unité active : {name}")
    claimed = [row.split()[3].rpartition(":")[2] for row in output("ss", "-H", "-ltn").splitlines()]
    require(not {"3001", "8080", "8789", "18788"}.intersection(claimed), "Un port VidFetch est occupé")
    for account in ACCOUNTS.values():
        require(command("getent", "passwd", account, check=False).returncode == 2, "Compte dédié déjà présent")
        require(command("getent", "group", account, check=False).returncode == 2, "Groupe dédié déjà présent")


def inactive(names):
    for name in names:
        state = output("systemctl", "show", "--property=ActiveState", "--value", name, check=False).strip()
        require(state in ("", "inactive", "failed"), f"Unité encore active : {name}")


def local_status(path="/api/health", host="vidfetch.app"):
    return output("runuser", "-u", ACCOUNTS["tunnel"], "--", "curl", "--silent", "--noproxy", "*",
                  "--max-time", "8", "--resolve", f"{host}:8080:127.0.0.1", "--header", f"Host: {host}",
                  "--header", "CF-Connecting-IP: 203.0.113.12",
                  "--write-out", "\n%{http_code}", f"http://{host}:8080{path}", timeout=10)


def await_frontend(expected, require_downloads=False):
    for _ in range(20):
        try:
            body, status = local_status().rsplit("\n", 1)
            health = json.loads(body)
            if (status == "200" and health["release"] == expected and health["frontend"]["ready"]
                    and (not require_downloads or health["downloads"]["available"])):
                return
        except (KitError, ValueError, KeyError):
            pass
        time.sleep(0.5)
    raise KitError("Le frontend ou ses dépendances ne sont pas prêts")


def install(args, protected):
    if completed("phase2"):
        require((BASE / "current").is_symlink(), "Lien de release manquant")
        isolation.host_check()
        print("Phase 2 déjà installée")
        return
    require(args.release and args.sha256, "Archive et somme SHA-256 requises")
    require(platform.machine() == "x86_64", "Release destinée à Linux x86_64")
    require(not BASE.exists() and not CONF.exists(), "Un répertoire cible existe déjà")
    tool_files = tool_paths(args)
    legacy_preflight()
    saved = begin("phase2")
    old_paths = list(legacy_units())
    save(saved / "legacy.json", [path.relative_to(UNITS).as_posix() for path in old_paths])
    for path in old_paths:
        target = saved / "legacy" / path.relative_to(UNITS)
        target.parent.mkdir(parents=True, exist_ok=True)
        command("cp", "-a", "--", path, target)
    atomic(saved / "saved", "1\n")
    try:
        for path in old_paths:
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
        for folder in (BASE, BASE / "releases", BASE / "kit", BASE / "tools", CONF, RUN):
            folder.mkdir(mode=0o755, exist_ok=True)
            folder.chmod(0o755)
        release = unpack_release(args.release, args.sha256, BASE / "releases")
        activate(release)
        for path in (*KIT.glob("*.py"), KIT / "host-services.json", KIT / "production-reference.json"):
            if path.name == "pull.py":
                continue
            atomic(BASE / "kit" / path.name, path.read_bytes(), 0o644)
        repo = KIT.parents[1]
        atomic(BASE / "kit" / "public_contract.py", (repo / "scripts/release/public_contract.py").read_bytes(), 0o644)
        atomic(BASE / "kit" / "adsense-reference.json",
               (repo / "tests/fixtures/adsense-production-20261117.json").read_bytes(), 0o644)
        for name, path in tool_files.items():
            command("install", "-m", "0755", "--", path, BASE / "tools" / name)
        for account in ACCOUNTS.values():
            command("useradd", "--system", "--user-group", "--no-create-home", "--shell", "/usr/sbin/nologin", account)
            with (saved / "accounts").open("a") as file:
                file.write(account + "\n")
        isolation.identities()
        atomic(CONF / "Caddyfile", (KIT / "Caddyfile").read_bytes(), 0o644)
        atomic(CONF / "resolv.conf", isolation.RESOLV_CONF, 0o644)
        migrate.initial_configuration()
        command(BASE / "tools/caddy", "validate", "--config", CONF / "Caddyfile", "--adapter", "caddyfile")
        for path in (KIT / "systemd").iterdir():
            if path.name.startswith("vidfetch-home-pull"):
                continue
            require(not (UNITS / path.name).exists(), "Unité VidFetch dédiée déjà présente")
            atomic(UNITS / path.name, path.read_bytes(), 0o644)
            with (saved / "units").open("a") as file:
                file.write(path.name + "\n")
        unit("daemon-reload")
        unit("enable", "--now", *BASE_UNITS)
        await_frontend(release.name)
        require(not isolation.NS_FILE.exists() and command("systemctl", "is-active", "--quiet", WORKER, check=False).returncode != 0,
                "Moteur ou namespace démarré prématurément")
        services.intact(protected)
        finish("phase2")
    except BaseException:
        rollback_install()
        raise


def rollback_install():
    saved = backups("phase2")
    if not saved.exists():
        return
    require(not any(backups(phase).exists() for phase in ("phase3", "phase4", "phase6", "phase7")),
            "Annuler les phases suivantes d’abord")
    if (saved / "saved").is_file():
        if (saved / "units").is_file():
            names = (saved / "units").read_text().splitlines()
            unit("stop", *reversed(names), check=False)
            inactive(names)
            unit("disable", *names, check=False)
            for name in names:
                (UNITS / name).unlink(missing_ok=True)
        for relative in load(saved / "legacy.json"):
            path = UNITS / relative
            if not (path.exists() or path.is_symlink()):
                path.parent.mkdir(parents=True, exist_ok=True)
                command("cp", "-a", "--", saved / "legacy" / relative, path)
        unit("daemon-reload")
        if (saved / "accounts").is_file():
            for account in reversed((saved / "accounts").read_text().splitlines()):
                data = Path("/var/lib") / account
                if data.is_dir():
                    shutil.rmtree(data)
                cache = Path("/var/cache") / account
                if cache.is_dir():
                    shutil.rmtree(cache)
                if command("getent", "passwd", account, check=False).returncode == 0:
                    command("userdel", account)
                if command("getent", "group", account, check=False).returncode == 0:
                    command("groupdel", account)
        for path in (BASE, CONF):
            if path.is_dir():
                shutil.rmtree(path)
    clear_transaction("phase2")


def engine_health():
    last = None
    for _ in range(15):
        try:
            data = json.loads(output("runuser", "-u", ACCOUNTS["gateway"], "--", "curl", "--silent",
                                     "--fail", "--noproxy", "*", "--max-time", "2",
                                     "http://127.0.0.1:18788/api/health", timeout=3))
            if data.get("ok") and data.get("engine", {}).get("isolationProfile") == "vidfetch-netns-v1":
                isolation.assert_profile()
                print("Moteur HTTP 200, profil vidfetch-netns-v1")
                return
        except (KitError, ValueError) as error:
            last = error
        time.sleep(0.5)
    raise KitError("Santé du moteur non confirmée") from last


def activate_network(args):
    require(completed("phase2"), "Phase 2 requise")
    if completed("phase3"):
        unit("start", VERIFY_UNIT)
        engine_health()
        return
    require(args.bbox_reviewed, "La plage DHCP, les redirections, l’UPnP et l’accès à distance doivent être vérifiés")
    settings = {"address": args.address, "dhcp_first": args.dhcp_first, "dhcp_last": args.dhcp_last}
    isolation.config(settings)
    saved = begin("phase3")
    save(saved / "protected.json", services.snapshot())
    try:
        save(CONF / "network.json", settings)
        unit("start", NETNS_UNIT)
        unit("start", VERIFY_UNIT)
        unit("start", RELAY + ".socket", WORKER)
        engine_health()
        unit("enable", NETNS_UNIT, RELAY + ".socket", WORKER, TIMER, BOOT_CHECK)
        unit("start", TIMER)
        finish("phase3")
    except BaseException:
        rollback_network()
        raise


def rollback_network():
    if not backups("phase3").exists():
        return
    require(not backups("phase4").exists(), "Annuler la phase 4 d’abord")
    isolation.cut()
    unit("stop", *NETWORK_UNITS, check=False)
    inactive(NETWORK_UNITS)
    unit("disable", NETNS_UNIT, RELAY + ".socket", WORKER, TIMER, BOOT_CHECK)
    if isolation.named_namespace():
        isolation.down()
    (CONF / "network.json").unlink(missing_ok=True)
    clear_transaction("phase3")


def receive_state(args):
    require(completed("phase3"), "Isolation vérifiée requise avant d’importer les données")
    if completed("phase4"):
        await_frontend((BASE / "current").resolve().name, require_downloads=True)
        return
    saved = begin("phase4")
    incoming = saved / "ovh-export"
    incoming.mkdir(mode=0o700)
    try:
        migrate.receive(incoming, args.archive, args.ovh_identity)
        migrate.apply(saved, incoming)
        await_frontend((BASE / "current").resolve().name, require_downloads=True)
        from seo import compare
        compare()
        finish("phase4")
    except BaseException:
        rollback_state()
        raise


def rollback_state():
    saved = backups("phase4")
    if saved.is_dir():
        require(not backups("phase6").exists() and not backups("phase7").exists(), "Annuler les origines suivantes d’abord")
        if (saved / "saved").is_file():
            migrate.restore(saved)
        clear_transaction("phase4")


def recipe_token(path):
    require(path == CONF / "tunnel-token" and path.exists(), "Fichier /etc/vidfetch-home/tunnel-token requis")
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == info.st_gid == 0 and stat.S_IMODE(info.st_mode) == 0o600,
            "Le fichier du tunnel doit appartenir à root:root, mode 0600")
    print("Fichier de jeton présent, root:root 0600")


def recipe_change(args):
    stage = "phase6"
    require(completed("phase4"), "La phase 4 doit être validée")
    if not args.prepare_only:
        recipe_token(args.token_file)
    if completed(stage):
        return
    saved = backups(stage)
    try:
        if not (saved / "prepared").is_file():
            require(not saved.exists(), "Sauvegarde de recette incomplète. Appliquer le retour arrière.")
            begin(stage)
            for name in ("web.env", "gateway.env", "Caddyfile"):
                shutil.copy2(CONF / name, saved / name)
            settings = (KIT / "Caddyfile").read_bytes()
            command(BASE / "tools/caddy", "validate", "--config", KIT / "Caddyfile", "--adapter", "caddyfile")
            for name in ("web.env", "gateway.env"):
                variables = migrate.read_env(saved / name)
                variables["VIDFETCH_HOME_RECIPE_ENABLED"] = "1"
                migrate.emit(CONF / name, variables)
            atomic(CONF / "Caddyfile", settings, 0o644)
            unit("restart", CADDY, WEB, GATEWAY)
            await_frontend((BASE / "current").resolve().name, require_downloads=True)
            from recipe import check
            check()
            from seo import compare
            compare()
            atomic(saved / "prepared", "1\n")
        if args.prepare_only:
            return
        unit("enable", "--now", TUNNEL)
        from recipe import await_tunnel
        await_tunnel()
        finish(stage)
    except BaseException:
        rollback_origin(stage)
        raise


def origin_change(args):
    stage = "phase7"
    require(completed("phase6"), "Recette requise")
    if completed(stage):
        return
    saved = begin(stage)
    try:
        for name in ("web.env", "gateway.env"):
            shutil.copy2(CONF / name, saved / name)
        source_web, source_gateway = (migrate.read_env(saved / name) for name in ("web.env", "gateway.env"))
        web, gateway = migrate.configuration(source_web[migrate.KEY], imported=(source_web, source_gateway))
        migrate.emit(CONF / "web.env", web)
        migrate.emit(CONF / "gateway.env", gateway)
        unit("restart", WEB, GATEWAY)
        await_frontend((BASE / "current").resolve().name, require_downloads=True)
        finish(stage)
    except BaseException:
        rollback_origin(stage)
        raise


def rollback_origin(stage):
    saved = backups(stage)
    if not saved.exists():
        return
    if stage == "phase6":
        require(not backups("phase7").exists(), "Annuler la phase 7 d’abord")
        unit("disable", "--now", TUNNEL, check=False)
        if (saved / "Caddyfile").is_file():
            atomic(CONF / "Caddyfile", (saved / "Caddyfile").read_bytes(), 0o644)
            unit("restart", CADDY)
    for name in ("web.env", "gateway.env"):
        if (saved / name).is_file():
            atomic(CONF / name, (saved / name).read_bytes())
    unit("restart", WEB, GATEWAY)
    clear_transaction(stage)


def observe_boot():
    before = load(backups("phase3") / "protected.json")
    for _ in range(15):
        try:
            current = services.snapshot()
            require(current["ghost_http"] == before["ghost_http"]
                    and current["kitchen_route"] == before["kitchen_route"], "Route Kitchen by Lola ou statut Ghost modifié")
            print("Route Kitchen by Lola vérifiée, Ghost local HTTP " + current["ghost_http"])
            break
        except (KitError, OSError):
            time.sleep(3)
    else:
        services.reboot_observation()
        raise KitError("Vérification des services après redémarrage incomplète")
    services.reboot_observation()
    engine_health()


def parse():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="operation", required=True)
    for name in (*PLANS, "rollback-all", "boot-observe", "services", "seo"):
        mode = modes.add_parser(name)
        mode.add_argument("--dry-run", action="store_true")
        if name in PLANS:
            mode.add_argument("--rollback", action="store_true")
        if name == "phase2":
            mode.add_argument("--release", type=Path)
            mode.add_argument("--sha256")
            for tool in TOOL_NAMES:
                mode.add_argument("--" + tool)
        if name == "phase3":
            for value in ("address", "dhcp-first", "dhcp-last"):
                mode.add_argument("--" + value)
            mode.add_argument("--bbox-reviewed", action="store_true")
        if name == "phase4":
            source = mode.add_mutually_exclusive_group()
            source.add_argument("--archive", type=Path)
            source.add_argument("--ovh-identity", type=Path)
        if name == "phase6":
            source = mode.add_mutually_exclusive_group()
            source.add_argument("--token-file", type=Path, default=CONF / "tunnel-token")
            source.add_argument("--prepare-only", action="store_true")
        if name == "services":
            source = mode.add_mutually_exclusive_group()
            source.add_argument("--save", type=Path)
            source.add_argument("--compare", type=Path)
    net = modes.add_parser("net")
    net.add_argument("action", choices=("host-up", "host-down", "prepare", "down", "cut", "verify", "assert"))
    net.add_argument("--dry-run", action="store_true")
    return cli.parse_args()


def main():
    args = parse()
    operation = args.operation
    if args.dry_run:
        description = PLANS.get(operation, "Contrôle VidFetch local.")
        print(f"{operation}: retour arrière préparé" if getattr(args, "rollback", False) else f"{operation}: {description}")
        return
    require(os.geteuid() == 0, "Exécuter en root (sudo non interactif)")
    os.umask(0o077)
    if operation == "net":
        actions = {"host-up": isolation.host_up, "host-down": isolation.host_down, "prepare": isolation.prepare,
                   "down": isolation.down, "cut": isolation.cut, "verify": isolation.verify, "assert": isolation.assert_profile}
        actions[args.action]()
        return
    if operation == "services":
        if args.compare:
            services.intact(load(args.compare))
        else:
            snapshot = services.snapshot()
            if args.save:
                save(args.save, snapshot)
            print("Route Kitchen by Lola vérifiée, Ghost local HTTP " + snapshot["ghost_http"])
        return
    if operation == "boot-observe":
        observe_boot()
        return
    if operation == "seo":
        from seo import compare
        compare()
        return
    STATE.mkdir(mode=0o700, exist_ok=True)
    actions = {"phase3": activate_network, "phase4": receive_state,
               "phase6": recipe_change, "phase7": origin_change}
    rollbacks = {"phase2": rollback_install, "phase3": rollback_network, "phase4": rollback_state,
                 "phase6": lambda: rollback_origin("phase6"), "phase7": lambda: rollback_origin("phase7")}
    with lock(STATE / "change.lock"):
        before = services.snapshot()
        try:
            if operation == "rollback-all":
                for stage in reversed(PLANS):
                    rollbacks[stage]()
            elif args.rollback:
                rollbacks[operation]()
            elif operation == "phase2":
                install(args, before)
            else:
                actions[operation](args)
        finally:
            services.intact(before)


if __name__ == "__main__":
    try:
        main()
    except (KitError, OSError, ValueError, KeyError) as error:
        print(str(error) if isinstance(error, KitError) else f"Échec VidFetch : {type(error).__name__}", file=sys.stderr)
        raise SystemExit(1) from None
