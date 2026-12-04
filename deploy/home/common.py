"""Paths and process helpers shared by the VidFetch home kit."""

import contextlib
import fcntl
import json
import os
import subprocess
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
BASE = Path("/opt/vidfetch-home")
CONF = Path("/etc/vidfetch-home")
RUN = Path("/run/vidfetch-home")
STATE = Path("/var/lib/vidfetch-home")
UNITS = Path("/etc/systemd/system")
ACCOUNTS = {role: f"vidfetch-home-{role}" for role in ("web", "gateway", "relay", "worker", "caddy", "tunnel")}
HOST_GUARD = "vidfetch-home-host-guard.service"
NETNS_UNIT = "vidfetch-home-netns.service"
VERIFY_UNIT = "vidfetch-home-verify.service"
WORKER = "vidfetch-home-worker.service"
RELAY = "vidfetch-home-relay"
TIMER = "vidfetch-home-verify.timer"
TUNNEL = "cloudflared-vidfetch.service"
WEB = "vidfetch-home-web.service"
GATEWAY = "vidfetch-home-gateway.service"
CADDY = "vidfetch-home-caddy.service"


class KitError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise KitError(message)


def command(*args, check=True, timeout=30, input=None, env=None):
    args = [str(arg) for arg in args]
    try:
        result = subprocess.run(
            args, input=input, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=timeout, env=env, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise KitError(f"{Path(args[0]).name}: {type(error).__name__}") from None
    if check and result.returncode:
        raise KitError(f"{Path(args[0]).name} a échoué (code {result.returncode})")
    return result


def output(*args, **kwargs):
    return command(*args, **kwargs).stdout


def atomic(path, data, mode=0o600):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data if isinstance(data, bytes) else data.encode())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def save(path, data, mode=0o600):
    atomic(path, json.dumps(data, sort_keys=True, indent=2) + "\n", mode)


def load(path):
    return json.loads(Path(path).read_text())


@contextlib.contextmanager
def lock(path):
    with open(path, "a", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def unit(action, *names, **kwargs):
    return command("systemctl", action, *names, timeout=105, **kwargs)
