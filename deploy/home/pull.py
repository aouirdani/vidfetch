#!/usr/bin/env python3
"""Pull and promote the attested main release using only the installed kit."""

import argparse
import os
import re
import signal
import sys
import tarfile
import tempfile
from pathlib import Path

import control
import isolation
import release
import seo
import services
from common import BASE, STATE, WEB, GATEWAY, WORKER, KitError, command, load, lock, require, save, unit

REPO = "aouirdani/vidfetch"
REF = "refs/heads/main"
ORIGIN = f"https://github.com/{REPO}"
WORKFLOW = f"{REPO}/.github/workflows/deploy.yml"
GH = BASE / "tools" / "gh"
RELEASES = BASE / "releases"
PULL = STATE / "pull"
PENDING = PULL / "pending.json"


def network_environment():
    return {"HOME": str(PULL), "PATH": "/usr/bin:/bin", "LC_ALL": "C", "GH_PROMPT_DISABLED": "1",
            "GH_NO_UPDATE_NOTIFIER": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_TERMINAL_PROMPT": "0"}


def main_commit():
    result = command("/usr/bin/git", "ls-remote", "--exit-code", ORIGIN + ".git", REF,
                     env=network_environment(), timeout=12)
    match = re.fullmatch(r"([0-9a-f]{40})\trefs/heads/main\n", result.stdout)
    require(match is not None, "Référence main GitHub inattendue")
    return match[1]


def fetch(commit, name, destination, limit, *, pending_ok=False):
    result = command("/usr/bin/curl", "-q", "--silent", "--noproxy", "*", "--location", "--max-redirs", "3",
                     "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "8", "--max-time", "65",
                     "--max-filesize", str(limit), "--output", destination, "--write-out", "%{http_code}",
                     f"{ORIGIN}/releases/download/home-{commit}/{name}", env=network_environment(),
                     timeout=68, check=False)
    if pending_ok and result.returncode == 0 and result.stdout == "404":
        return False
    require(result.returncode == 0 and result.stdout == "200" and 0 < destination.stat().st_size <= limit,
            f"Fichier de release indisponible (HTTP {result.stdout if result.stdout.isdecimal() else '000'})")
    return True


def verify(archive, checksums, bundle, commit):
    text = checksums.read_text(encoding="ascii")
    match = re.fullmatch(r"([0-9a-f]{64})  " + re.escape(archive.name) + r"\n", text)
    require(match is not None and release.sha256(archive) == match[1], "Somme SHA-256 de la release refusée")
    result = command(GH, "attestation", "verify", archive, "--bundle", bundle, "--repo", REPO,
                     "--signer-workflow", WORKFLOW, "--source-ref", REF, "--source-digest", commit,
                     "--deny-self-hosted-runners", env=network_environment(), timeout=34, check=False)
    require(result.returncode == 0, "Attestation de provenance refusée")
    print(f"SHA-256 et provenance main vérifiés pour {commit}", flush=True)
    return match[1]


def current_release():
    current = BASE / "current"
    require(current.is_symlink(), "Lien courant introuvable")
    path = current.resolve(strict=True)
    require(path.parent == RELEASES and path.is_dir() and re.fullmatch(r"[a-f0-9]{40}", path.name),
            "Lien courant de release inattendu")
    return path


def restart(expected):
    isolation.assert_profile()
    unit("restart", WORKER, GATEWAY, WEB)
    control.engine_health()
    control.await_frontend(expected, require_downloads=True)


def recover(*, at_boot=False):
    if not PENDING.is_file():
        return
    data = load(PENDING)
    previous = data.get("previous", "")
    require(re.fullmatch(r"[a-f0-9]{40}", previous) and (RELEASES / previous).is_dir(),
            "Release précédente de la transaction introuvable")
    release.activate(RELEASES / previous)
    if not at_boot:
        # Switching the link back is safe even if a later isolation check failed.
        # Leave the worker stopped until its own verified startup can succeed.
        try:
            isolation.assert_profile()
        except KitError:
            unit("stop", WORKER)
            unit("restart", GATEWAY, WEB)
        else:
            restart(previous)
    PENDING.unlink()
    print(f"<4>Retour VidFetch à {previous}", flush=True)


def promote(target, previous, reference):
    before = services.snapshot()
    save(PENDING, {"previous": previous.name, "candidate": target.name})
    try:
        release.activate(target)
        restart(target.name)
        seo.compare(reference=reference)
        services.intact(before)
    except BaseException:
        # Keep the rejected commit from restarting the live services every minute.
        recover()
        save(PULL / "rejected.json", {"release": target.name})
        services.intact(before)
        raise
    PENDING.unlink()
    print(f"Promotion VidFetch validée {target.name} (précédente {previous.name})", flush=True)


def pull():
    if PENDING.is_file():
        recover()
        return
    isolation.assert_profile()
    control.engine_health()
    previous = current_release()
    commit = main_commit()
    rejected = PULL / "rejected.json"
    if commit == previous.name or (rejected.is_file() and load(rejected).get("release") == commit):
        return
    with tempfile.TemporaryDirectory(prefix="download-", dir=PULL) as folder:
        archive = Path(folder) / f"vidfetch-home-{commit}.tgz"
        checksums = archive.with_suffix(".tgz.sha256")
        bundle = archive.with_suffix(".tgz.sigstore.jsonl")
        if not fetch(commit, checksums.name, checksums, 4096, pending_ok=True):
            return
        fetch(commit, bundle.name, bundle, 1024**2)
        fetch(commit, archive.name, archive, 256 * 1024**2)
        digest = verify(archive, checksums, bundle, commit)
        if main_commit() != commit:
            return
        reference = seo.collect(False)
        target = release.unpack_release(archive, digest, RELEASES, expected_release=commit)
        promote(target, previous, reference)


def interrupted(_number, _frame):
    raise KitError("Promotion interrompue")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--eligible", action="store_true")
    mode.add_argument("--recover-at-boot", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    if args.dry_run:
        print(f"Vérifier et promouvoir les releases {WORKFLOW} sur {REF}")
        return 0
    require(os.geteuid() == 0, "Le pull VidFetch exige root")
    if args.eligible:
        try:
            isolation.assert_profile()
        except (KitError, OSError, ValueError, KeyError):
            return 1
        return 0
    signal.signal(signal.SIGTERM, interrupted)
    PULL.mkdir(mode=0o700, exist_ok=True)
    with lock(STATE / "change.lock"):
        if args.recover_at_boot:
            recover(at_boot=True)
        else:
            pull()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KitError, OSError, ValueError, KeyError, tarfile.TarError) as error:
        message = str(error) if isinstance(error, KitError) else type(error).__name__
        print(f"<3>ALERTE VidFetch pull : {message}", file=sys.stderr, flush=True)
        raise SystemExit(1) from None
