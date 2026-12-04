"""Import the known environment keys and the matching quota/proof database."""

import base64
import os
import pwd
import re
import secrets
import shutil
import sqlite3
import subprocess
import tarfile
from pathlib import Path

from common import ACCOUNTS, CONF, KIT, GATEWAY, WEB, KitError, atomic, require, unit

DATABASE = Path("/var/lib/vidfetch-home-gateway/quotas.sqlite")
FILES = {"web.env", "gateway.env", "worker.env", "quotas.sqlite"}
KEY = "VIDFETCH_ACCESS_SIGNING_KEY"


def read_env(path):
    values = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key = key.strip()
        require(bool(separator and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)), "Fichier d'environnement non reconnu")
        value = value.strip()
        if value[:1] in ('"', "'"):
            require(len(value) >= 2 and value[-1] == value[0], "Valeur d'environnement multiligne non prise en charge")
            value = value[1:-1]
        require(key not in values, "Clé d'environnement en double")
        values[key] = value
    return values


def emit(path, values):
    require(all(re.fullmatch(r"[A-Za-z0-9_:/.,+-]+", value) for value in values.values()),
            "Valeur d'environnement refusée")
    atomic(path, "".join(f"{key}={value}\n" for key, value in values.items()))


def configuration(key, *, site="vidfetch.app", media="dl.vidfetch.app", imported=None):
    require(re.fullmatch(r"[A-Za-z0-9_-]{43}", key)
            and base64.urlsafe_b64encode(base64.urlsafe_b64decode(key + "=")).decode().rstrip("=") == key,
            "Clé de signature incorrecte")
    require(site in {"vidfetch.app", "recette.vidfetch.app"} and media in {"dl.vidfetch.app", "recette.vidfetch.app"},
            "Nom d'hôte VidFetch inattendu")
    site_origin, gateway_origin = f"https://{site}", f"https://{media}"
    web = {
        "VIDFETCH_TARGET": "ovh",
        "VIDFETCH_CONNECTION_READY": "1" if imported else "0",
        "NEXT_PUBLIC_SITE_URL": site_origin,
        "VIDFETCH_MEDIA_ORIGIN": gateway_origin,
        KEY: key,
    }
    gateway = {
        "VIDFETCH_GATEWAY_ENABLED": "1", "VIDFETCH_GATEWAY_ORIGIN": gateway_origin,
        "VIDFETCH_SITE_ORIGINS": f"https://vidfetch.app,{site_origin}" if site != "vidfetch.app" else site_origin,
        "VIDFETCH_PRIVATE_BACKEND": "http://127.0.0.1:18788",
        "VIDFETCH_PROXY": "reverse-proxy", "VIDFETCH_ISOLATION_MODE": "netns",
        "VIDFETCH_QUOTA_DB": str(DATABASE), "VIDFETCH_PUBLIC_MAX_MIB": "256",
        "VIDFETCH_QUEUE_ENABLED": "1", "VIDFETCH_QUEUE_MAX": "2",
        "VIDFETCH_QUEUE_WAIT_SECONDS": "180", "VIDFETCH_QUEUE_ESTIMATE_SECONDS": "90",
        "VIDFETCH_STREAM_KIBPS": "2048", KEY: key,
    }
    if imported:
        source_web, source_gateway = imported
        require(source_web.get(KEY) == source_gateway.get(KEY) == key, "Clés frontend/passerelle différentes")
        for variable in ("TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY"):
            require(bool(source_web.get(variable)), "Configuration Turnstile incomplète")
            web[variable] = source_web[variable]
        for variable, default in tuple(gateway.items()):
            if variable.startswith("VIDFETCH_QUEUE_") or variable == "VIDFETCH_STREAM_KIBPS":
                candidate = source_gateway.get(variable, default)
                require(candidate.isdecimal() and len(candidate) <= 5, "Paramètres de quota/de file inattendus")
                gateway[variable] = candidate
    return web, gateway


def initial_configuration():
    web, gateway = configuration(secrets.token_urlsafe(32))
    emit(CONF / "web.env", web)
    emit(CONF / "gateway.env", gateway)


def extract(source, directory):
    members = set()
    with tarfile.open(fileobj=source, mode="r|*") as archive:
        for member in archive:
            require(member.name in FILES and member.name not in members and member.isfile()
                    and member.size <= (128 * 1024**2 if member.name.endswith(".sqlite") else 64 * 1024),
                    "Export OVH inattendu")
            members.add(member.name)
            with archive.extractfile(member) as content, (directory / member.name).open("xb") as target:
                shutil.copyfileobj(content, target)
    require(members == FILES, "Export OVH incomplet")


def receive(directory, archive, identity):
    if archive:
        require(not archive.is_symlink() and archive.stat().st_mode & 0o077 == 0,
                "L'archive entrante doit être privée")
        with archive.open("rb") as stream:
            extract(stream, directory)
        return
    require(identity is not None, "Identité SSH requise pour le transfert direct")
    with (KIT / "ovh-export.py").open("rb") as script:
        with subprocess.Popen(
            ["timeout", "90s", "ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes",
             "-o", "ConnectTimeout=10", "-i", str(identity), "debian@15.235.127.165", "sudo", "-n", "/usr/bin/python3", "-"],
            stdin=script, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ) as process:
            try:
                extract(process.stdout, directory)
                status = process.wait(timeout=45)
            except (tarfile.TarError, KitError):
                if process.poll() is None:
                    process.terminate()
                status = process.wait(timeout=10)
                if b"password is required" in process.stderr.read(4096):
                    raise KitError("OVH : sudo exige un mot de passe, transfert arrêté") from None
                raise KitError(f"Export OVH interrompu (code {status})") from None
            require(status == 0, "Export OVH interrompu")


def database_paths():
    return [DATABASE, *(Path(str(DATABASE) + suffix) for suffix in ("-wal", "-shm", "-journal"))]


def save_current(directory):
    for path in (CONF / "web.env", CONF / "gateway.env", *database_paths()):
        if path.is_file():
            shutil.copy2(path, directory / path.name)


def replace_database(path):
    for live in database_paths():
        live.unlink(missing_ok=True)
    if path:
        shutil.copy2(path, DATABASE)
        account = pwd.getpwnam(ACCOUNTS["gateway"])
        os.chown(DATABASE, account.pw_uid, account.pw_gid)
        DATABASE.chmod(0o600)


def restore(directory):
    unit("stop", WEB, GATEWAY)
    replace_database(directory / DATABASE.name if (directory / DATABASE.name).exists() else None)
    if DATABASE.exists():
        info = DATABASE.stat()
        for live in database_paths()[1:]:
            saved = directory / live.name
            if saved.exists():
                shutil.copy2(saved, live)
                os.chown(live, info.st_uid, info.st_gid)
                live.chmod(0o600)
    for name in ("web.env", "gateway.env"):
        atomic(CONF / name, (directory / name).read_bytes())
    unit("start", GATEWAY, WEB)


def apply(directory, incoming):
    web = read_env(incoming / "web.env")
    gateway = read_env(incoming / "gateway.env")
    web_env, gateway_env = configuration(web.get(KEY, ""), imported=(web, gateway))
    db = (incoming / DATABASE.name).absolute()
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as connection:
        integrity = connection.execute("PRAGMA quick_check").fetchall()
        tables = {name for name, in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        require(integrity == [("ok",)] and {"proofs", "counters"} <= tables, "Base quotas/preuves invalide")
    try:
        unit("stop", WEB, GATEWAY)
        save_current(directory)
        atomic(directory / "saved", "1\n")
    except BaseException:
        unit("start", GATEWAY, WEB)
        raise
    emit(CONF / "web.env", web_env)
    emit(CONF / "gateway.env", gateway_env)
    replace_database(db)
    unit("start", GATEWAY, WEB)
