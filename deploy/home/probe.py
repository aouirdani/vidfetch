"""A denied egress probe. The caller also checks the relevant rule counter."""

import ipaddress
import os
import socket
import sys


def dns_query():
    # One recursive question for the IPv4 address of www.tiktok.com.
    transaction = os.urandom(2)
    header = b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    question = b"\x03www\x06tiktok\x03com\x00\x00\x01\x00\x01"
    return transaction + header + question


def denied(protocol, host, port):
    family = socket.AF_INET6 if ipaddress.ip_address(host).version == 6 else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM if protocol == "tcp" else socket.SOCK_DGRAM) as probe:
        probe.settimeout(0.7)
        try:
            probe.connect((host, int(port)))
            if protocol != "tcp":
                probe.send(dns_query() if protocol == "dns-udp" else b"x")
                probe.recv(512)
        except OSError:
            return True
    return False


if __name__ == "__main__":
    raise SystemExit(0 if denied(*sys.argv[1:]) else 1)
