"""A denied egress probe. The caller also checks the relevant rule counter."""

import ipaddress
import socket
import sys


def denied(protocol, host, port):
    family = socket.AF_INET6 if ipaddress.ip_address(host).version == 6 else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM if protocol == "tcp" else socket.SOCK_DGRAM) as probe:
        probe.settimeout(0.7)
        try:
            probe.connect((host, int(port)))
            if protocol == "udp":
                probe.send(b"x")
                probe.recv(1)
        except OSError:
            return True
    return False


if __name__ == "__main__":
    raise SystemExit(0 if denied(*sys.argv[1:]) else 1)
