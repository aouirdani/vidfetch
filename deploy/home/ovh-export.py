#!/usr/bin/env python3
"""Stream a private, consistent export to a server-side receiver over SSH."""

import os
import sqlite3
import sys
import tarfile
import tempfile
from pathlib import Path

os.umask(0o077)
if os.geteuid() != 0 or sys.stdout.isatty():
    raise SystemExit(64)

try:
    with tempfile.TemporaryDirectory(prefix="vidfetch-export-") as directory:
        snapshot = Path(directory) / "quotas.sqlite"
        with sqlite3.connect("file:/var/lib/vidfetch-gateway/quotas.sqlite?mode=ro", uri=True, timeout=5) as source:
            with sqlite3.connect(snapshot) as destination:
                source.backup(destination, pages=128)
                if destination.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise ValueError("sqlite")
        files = {name: Path("/etc/vidfetch") / name for name in ("web.env", "gateway.env", "worker.env")}
        files["quotas.sqlite"] = snapshot
        for path in files.values():
            if not path.is_file() or path.is_symlink() or path.stat().st_uid != 0:
                raise ValueError("input file")
        with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
            for name, path in files.items():
                archive.add(path, arcname=name, recursive=False)
except Exception:
    print("OVH : export VidFetch impossible", file=sys.stderr)
    raise SystemExit(1) from None
