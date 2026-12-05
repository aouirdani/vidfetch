import io
import json
import os
import socket
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HOME_KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME_KIT))

import isolation
import control
import migrate
import probe
import services
from common import KitError
from release import unpack_release, sha256

UIDS = {"caddy": 991, "gateway": 992, "tunnel": 993, "worker": 994, "relay": 995}
NETWORK = {"address": "192.168.1.50", "dhcp_first": "192.168.1.100", "dhcp_last": "192.168.1.200"}


class KitTests(unittest.TestCase):
    def test_recipe_token_checks_metadata_without_reading_the_file(self):
        token = Path("/etc/vidfetch-home/tunnel-token")
        with patch.object(Path, "exists", return_value=True), \
                patch.object(Path, "lstat", return_value=os.stat_result((stat.S_IFREG | 0o600, 0, 0, 1, 0, 0, 0, 0, 0, 0))) as info, \
                patch.object(Path, "open", side_effect=AssertionError("token opened")):
            control.recipe_token(token)
            info.return_value = os.stat_result((stat.S_IFLNK | 0o600, 0, 0, 1, 0, 0, 0, 0, 0, 0))
            with self.assertRaisesRegex(KitError, "root:root"):
                control.recipe_token(token)

    def test_scripts_exclude_global_management_commands(self):
        forbidden = ("flush " + "ruleset", "nftables" + ".service", "u" + "fw", "ip" + "tables", "doc" + "ker")
        for path in HOME_KIT.rglob("*"):
            if path.suffix not in (".sh", ".py", ".mjs"):
                continue
            body = path.read_text().casefold()
            for word in forbidden:
                with self.subTest(path=path.name, word=word):
                    self.assertNotIn(word, body)

    def test_dry_runs_are_available_without_privilege_or_network(self):
        for phase in ("phase2", "phase3", "phase4", "phase6", "phase7"):
            result = subprocess.run(
                [sys.executable, str(HOME_KIT / "control.py"), phase, "--dry-run", "--rollback"],
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("retour arrière", result.stdout)

    def test_static_address_outside_dhcp(self):
        self.assertEqual(isolation.config(NETWORK), "192.168.1.50")
        for address in ("192.168.1.160", "192.168.1.254", "192.168.2.50", "192.168.1.0", "192.168.1.255"):
            with self.subTest(address=address), self.assertRaises((KitError, ValueError)):
                isolation.config({**NETWORK, "address": address})

    def test_boot_guard_creates_a_traversable_runtime_under_private_umask(self):
        with tempfile.TemporaryDirectory() as folder:
            runtime = Path(folder) / "runtime"
            guard = runtime / "guard.json"
            old_umask = os.umask(0o077)
            try:
                with patch.multiple(isolation, RUN=runtime, GUARD=guard), \
                        patch.object(isolation, "identities", return_value=UIDS), \
                        patch.object(isolation, "nft"), \
                        patch.object(isolation, "table", return_value=[{"rule": {}}] * 3):
                    isolation.host_up()
            finally:
                os.umask(old_umask)
            self.assertEqual(stat.S_IMODE(runtime.stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE(guard.stat().st_mode), 0o600)

    def test_namespace_start_waits_for_public_address_after_a_boot_timeout(self):
        with patch.object(isolation, "public_address", side_effect=[KitError("curl code 28"), "8.8.4.4"]) as address, \
                patch.object(isolation.time, "sleep") as wait:
            self.assertEqual(isolation.wait_for_public_address(), "8.8.4.4")
            self.assertEqual(address.call_count, 2)
            wait.assert_called_once_with(3)

    def test_namespace_start_leaves_the_link_absent_when_public_probes_keep_failing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "network.json").write_text(json.dumps(NETWORK))
            with patch.multiple(isolation, CONF=root, NS_FILE=root / "ns", PROFILE=root / "profile.json"), \
                    patch.object(isolation, "host_check"), patch.object(isolation, "identities", return_value=UIDS), \
                    patch.object(isolation, "command") as command, patch.object(isolation.time, "sleep"), \
                    patch.object(isolation, "public_address", side_effect=KitError("curl code 28")) as address:
                with self.assertRaisesRegex(KitError, "Adresse IPv4 publique indisponible"):
                    isolation.prepare()
                self.assertEqual(address.call_count, 5)
                command.assert_not_called()
                self.assertFalse((root / "profile.json").exists())

    def test_rules_have_default_drop_and_preserve_uid_boundaries(self):
        rules = isolation.namespace_rules(UIDS, "192.168.1.50", "8.8.4.4")
        self.assertEqual(rules.count("policy drop;"), 4)
        self.assertIn("meta nfproto ipv6 counter name deny_other drop", rules)
        for chain in ("input", "output"):
            self.assertIn(f"chain {chain} {{\n  type filter hook {chain} priority 0; policy drop;\n  ct state invalid drop", rules)
        self.assertEqual(rules.count("ct state invalid drop"), 2)
        self.assertEqual(isolation.NAMESPACE_RULE_COUNT, 16)
        self.assertLess(rules.index("ip daddr @reserved"), rules.index("tcp dport { 80, 443 }"))
        self.assertLess(rules.index("ip daddr @box_public"), rules.index("tcp dport { 80, 443 }"))
        self.assertIn('oifname "lo" ip daddr 127.0.0.1 meta skuid 995 tcp dport 8788 accept', rules)
        self.assertIn("meta skuid 994 ip daddr @resolvers udp dport 53 accept", rules)
        self.assertIn("meta skuid 994 ip daddr @resolvers tcp dport 53 accept", rules)
        self.assertEqual(rules.count("set ready_link { type ifname; }"), 2)
        self.assertIn("oifname @ready_link meta skuid 994", rules)
        self.assertIn("iifname @ready_link arp saddr ip", rules)
        self.assertIn("arp saddr ether 38:35:fb:de:dc:cc", rules)
        for network in isolation.RESERVED:
            self.assertIn(network, rules)
        host = isolation.host_rules(UIDS)
        self.assertEqual(host.count('oifname "lo" ip daddr 127.0.0.1 tcp dport'), 3)
        for clause in ("{ 3001, 8789 } meta skuid != 991", "18788 meta skuid != 992", "8080 meta skuid != 993"):
            self.assertIn(clause, host)

    def test_denied_dns_probe_sends_a_wire_query_and_rejects_any_reply(self):
        with patch.object(probe.socket, "socket") as opened:
            connection = opened.return_value.__enter__.return_value
            connection.recv.side_effect = socket.timeout
            self.assertTrue(probe.denied("dns-udp", "9.9.9.9", 53))
            connection.connect.assert_called_once_with(("9.9.9.9", 53))
            question = connection.send.call_args.args[0]
            self.assertEqual(struct.unpack_from("!6H", question)[1:], (0x0100, 1, 0, 0, 0))
            self.assertEqual(question[12:], b"\x03www\x06tiktok\x03com\x00\x00\x01\x00\x01")
            connection.recv.side_effect = None
            connection.recv.return_value = b"unexpected reply"
            self.assertFalse(probe.denied("dns-udp", "9.9.9.9", 53))

    def test_egress_check_uses_dns_query_for_the_unapproved_udp_resolver(self):
        addresses = [{"addr_info": [{"local": "192.168.1.160"}]}]
        reply = subprocess.CompletedProcess([], 0, "200")
        with patch.object(isolation, "output", return_value=json.dumps(addresses)), \
                patch.object(isolation, "dns", return_value="93.184.215.14"), \
                patch.object(isolation, "counter", side_effect=[0, 7, 0, 1, 0, 4]), \
                patch.object(isolation, "as_role", return_value=reply) as as_role:
            isolation.check_egress("8.8.4.4")
        as_role.assert_any_call("worker", "/usr/bin/python3", isolation.BASE / "kit" / "probe.py",
                                "dns-udp", "9.9.9.9", 53, timeout=4)

    def test_fingerprints_ignore_counters_but_detect_rule_changes(self):
        live = [{"counter": {"name": "deny_reserved", "packets": 1, "bytes": 20}},
                {"rule": {"handle": 3, "expr": [{"drop": None}]}}]
        after = [{"counter": {"name": "deny_reserved", "packets": 7, "bytes": 90}},
                 {"rule": {"handle": 4, "expr": [{"drop": None}]}}]
        self.assertEqual(isolation.fingerprint(live), isolation.fingerprint(after))
        after[1]["rule"]["expr"] = [{"accept": None}]
        self.assertNotEqual(isolation.fingerprint(live), isolation.fingerprint(after))

    def test_failure_to_validate_rules_never_creates_macvlan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ns = root / "ns"
            network = root / "network.json"
            network.write_text(json.dumps(NETWORK))
            host = [{"addr_info": [{"local": "192.168.1.160", "prefixlen": 24}]}]
            calls = []

            def command(*args, **kwargs):
                calls.append(args)
                if args == ("ip", "netns", "add", isolation.NS):
                    ns.touch()

            with patch.multiple(isolation, CONF=root, NS_FILE=ns, NETWORK=root / "state.json", PROFILE=root / "profile.json"), \
                    patch.object(isolation, "command", side_effect=command), \
                    patch.object(isolation, "host_check"), patch.object(isolation, "identities", return_value=UIDS), \
                    patch.object(isolation, "output", return_value=json.dumps(host)), \
                    patch.object(isolation, "public_address", return_value="8.8.4.4"), \
                    patch.object(isolation, "down") as down, \
                    patch.object(isolation, "nft", side_effect=KitError("règle invalide")):
                with self.assertRaises(KitError):
                    isolation.prepare()
                down.assert_called_once()
            self.assertFalse(any(args[:3] == ("ip", "link", "add") for args in calls))
            self.assertFalse((root / "profile.json").exists())

    def test_backstop_cuts_off_on_changed_rule_fingerprint(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "network.json").write_text(json.dumps(NETWORK))
            (root / "resolv.conf").write_text(isolation.RESOLV_CONF)
            state = root / "network-state.json"
            state.write_text(json.dumps({"settings": NETWORK, "rules": "bad"}))
            with patch.multiple(isolation, CONF=root, RUN=root, NETWORK=state, PROFILE=root / "profile.json"), \
                    patch.object(isolation, "host_check"), patch.object(isolation, "named_namespace", return_value=True), \
                    patch.object(isolation, "topology"), patch.object(isolation, "ns_ruleset", return_value=[]), \
                    patch.object(isolation, "cut") as cut, patch.object(isolation, "check_egress") as probes:
                with self.assertRaises(KitError):
                    isolation.verify()
                cut.assert_called_once()
                probes.assert_not_called()
            self.assertFalse((root / "profile.json").exists())

    def test_boot_observation_includes_dual_stack_listeners(self):
        with patch.object(services, "output", side_effect=[
            "LISTEN 0 128 0.0.0.0:80 0.0.0.0:*\n", "LISTEN 0 128 [::]:443 [::]:*\n",
        ]):
            self.assertEqual(services.wildcard_ports(), ["IPv4:80", "IPv6:443"])

    def test_container_comparison_ignores_entry_order_but_checks_the_ports(self):
        ports = [{"PublicPort": 6001}, {"PublicPort": 8000, "PrivatePort": 8080}]
        entry = {"Names": ["/proxy", "/alias"], "Id": "synthetic", "State": "exited", "Ports": ports}
        observed = {**entry, "Names": list(reversed(entry["Names"])), "Ports": list(reversed(ports))}
        self.assertEqual(services.container_state([entry]), services.container_state([observed]))
        observed["Ports"] = ports[:1]
        self.assertNotEqual(services.container_state([entry]), services.container_state([observed]))

    def test_boot_observation_reports_listeners_when_container_api_is_not_ready(self):
        report = io.StringIO()
        with patch.object(services, "engine_get", side_effect=OSError), \
                patch.object(services, "wildcard_ports", return_value=["IPv6:443"]), patch("sys.stdout", report):
            services.reboot_observation()
        self.assertIn("indisponible", report.getvalue())
        self.assertIn("IPv6:443", report.getvalue())

    def test_existing_tunnel_route_parsing_handles_encoded_configuration(self):
        config = {"ingress": [{"hostname": "kitchenbylola.com", "service": "http://127.0.0.1:2368"}]}
        log = "Updated to new configuration config=" + json.dumps(json.dumps(config)) + " version=1"
        self.assertEqual(services.parse_ingress(log), config["ingress"])
        self.assertEqual(services.route_target(config["ingress"][0]["service"]), ["http", "127.0.0.1", 2368, ""])
        self.assertIsNone(services.route_target("https://127.0.0.1:2368/?token=ignored"))

    def test_runtime_keeps_keys_and_rebuilds_isolation_and_gateway_selection(self):
        key = "a" * 42 + "Y"
        web, gateway = migrate.configuration(key)
        self.assertEqual(web["VIDFETCH_CONNECTION_READY"], "0")
        self.assertEqual(gateway["VIDFETCH_ISOLATION_MODE"], "netns")
        self.assertEqual(gateway["VIDFETCH_PRIVATE_BACKEND"], "http://127.0.0.1:18788")
        self.assertEqual(gateway["VIDFETCH_GATEWAY_ORIGIN"], "https://dl.vidfetch.app")
        self.assertNotIn("YTDLP_COOKIES_FILE", gateway)

    def test_import_only_allows_the_four_expected_files(self):
        with tempfile.TemporaryDirectory() as folder:
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w") as archive:
                entry = tarfile.TarInfo("../web.env")
                archive.addfile(entry)
            data.seek(0)
            with self.assertRaises(KitError):
                migrate.extract(data, Path(folder))

    def test_release_refuses_symlinks_even_with_correct_archive_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "release.tgz"
            with tarfile.open(archive, "w:gz") as tar:
                info = tarfile.TarInfo("app/linked")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc"
                tar.addfile(info)
            with self.assertRaises(KitError):
                unpack_release(archive, sha256(archive), root)

    def test_only_dedicated_unit_can_load_tunnel_credentials(self):
        unit = (HOME_KIT / "systemd/cloudflared-vidfetch.service").read_text()
        self.assertIn("User=vidfetch-home-tunnel", unit)
        self.assertIn("--token-file %d/tunnel-token", unit)
        self.assertIn("LoadCredential=tunnel-token:/etc/vidfetch-home/tunnel-token", unit)
        worker = (HOME_KIT / "systemd/vidfetch-home-worker.service").read_text()
        self.assertIn("Requires=vidfetch-home-verify.service", worker)
        self.assertIn("NetworkNamespacePath=/run/netns/vidfetch-worker", worker)
        self.assertIn("VIDFETCH_PUBLIC_MAX_MIB=256 VIDFETCH_PUBLIC_MAX_MINUTES=30", worker)
        self.assertIn("MemoryMax=2G", worker)
        for name in ("worker", "relay"):
            unit = (HOME_KIT / f"systemd/vidfetch-home-{name}.service").read_text().splitlines()
            for setting in ("RestrictNamespaces=yes", "SystemCallArchitectures=native", "ProtectHostname=yes",
                            "ProtectClock=yes", "ProtectProc=invisible", "ProcSubset=pid"):
                self.assertIn(setting, unit)
        for name in ("vidfetch-home-relay.socket", "vidfetch-home-verify.timer"):
            unit = (HOME_KIT / "systemd" / name).read_text()
            self.assertIn("DefaultDependencies=no", unit)
            self.assertIn("WantedBy=multi-user.target", unit)


if __name__ == "__main__":
    unittest.main()
