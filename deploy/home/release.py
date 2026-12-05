"""Verify and install an immutable home release."""

import hashlib
import re
import shutil
import stat
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from common import BASE, load, require

REQUIRED = {"app/server.js", "backend/vidfetch-gateway.cjs", "backend/vidfetch-public-worker.cjs"}


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def release_manifest(root):
    manifest = load(root / "manifest.json")
    require(manifest.get("schema") == 1 and manifest["platform"] == "linux-x64"
            and re.fullmatch(r"[a-f0-9]{40}", manifest["release"]) and manifest["node"].startswith("v22."),
            "Manifeste de release incompatible")
    hashes = manifest["files"]
    require(REQUIRED <= hashes.keys(), "La release ne contient pas les composants attendus")
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*")
              if path.is_file() and path != root / "manifest.json"}
    require(actual == hashes.keys(), "Fichiers de release inattendus ou manquants")
    for relative, expected in hashes.items():
        path = root / relative
        require(not path.is_symlink() and sha256(path) == expected, "Empreinte de release incorrecte")
    return manifest


def unpack_release(archive, expected_sha, releases, *, expected_release=None):
    require(re.fullmatch(r"[a-f0-9]{64}", expected_sha) and sha256(archive) == expected_sha, "Somme de l'archive incorrecte")
    directory = Path(tempfile.mkdtemp(prefix=".incoming-", dir=releases))
    try:
        with tarfile.open(archive, "r:gz") as source:
            names = set()
            total = 0
            for member in source:
                name = PurePosixPath(member.name)
                require(not name.is_absolute() and ".." not in name.parts and name not in names,
                        "Chemin d'archive invalide")
                if expected_release is not None:
                    require((not name.parts and member.isdir()) or name.parts[:1] == ("app",)
                            or (name.parts == ("backend",) and member.isdir()) or str(name) in REQUIRED | {"manifest.json"},
                            "L’archive contient des fichiers hors application")
                require(all(not part.startswith(".env") and not part.endswith((".key", ".pem")) for part in name.parts),
                        "Fichier de configuration sensible dans la release")
                require(member.isdir() or member.isfile(), "Type de membre d'archive refusé")
                names.add(name)
                path = directory.joinpath(*name.parts)
                if member.isdir():
                    path.mkdir(parents=True, exist_ok=True)
                    path.chmod(0o755)
                else:
                    total += member.size
                    require(total <= 2 * 1024**3, "Archive de release trop grande")
                    path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                    with source.extractfile(member) as content, path.open("xb") as target:
                        shutil.copyfileobj(content, target)
                    path.chmod(0o755 if member.mode & stat.S_IXUSR else 0o644)
        manifest = release_manifest(directory)
        require(expected_release is None or manifest["release"] == expected_release,
                "Commit du manifeste différent du commit attesté")
        target = releases / manifest["release"]
        if target.exists():
            require(release_manifest(target) == manifest, "Release déjà présente avec un contenu différent")
        else:
            (directory / "app" / ".next" / "cache").mkdir(parents=True, exist_ok=True)
            directory.chmod(0o755)
            directory.rename(target)
        return target
    finally:
        if directory.exists():
            shutil.rmtree(directory)


def activate(target):
    temporary = BASE / ".current-new"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    temporary.replace(BASE / "current")
