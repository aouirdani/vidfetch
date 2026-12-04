"""Preserve only the activation descriptors when starting the relay."""

import os

binary = "/usr/lib/systemd/systemd-socket-proxyd"
if os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
    raise SystemExit("VidFetch relay requires its systemd socket")
os.set_inheritable(3, True)
os.execve(binary, [binary, "--exit-idle-time=60s", "127.0.0.1:8788"], {
    "LISTEN_PID": str(os.getpid()),
    "LISTEN_FDS": "1",
})
