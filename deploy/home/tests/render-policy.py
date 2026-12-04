"""Render sample rules on stdout for the local kernel check."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from isolation import host_rules, namespace_rules

UIDS = {"caddy": 991, "gateway": 992, "tunnel": 993, "worker": 994, "relay": 995}
print(host_rules(UIDS) + namespace_rules(UIDS, "192.168.1.50", "8.8.4.4"), end="")
