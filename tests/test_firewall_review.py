"""Model ONLY the documented packet predicates; not a kernel/syntax acceptance test."""

import ipaddress
import shlex
import unittest
from dataclasses import dataclass, replace
from pathlib import Path

DOCUMENT = (Path(__file__).resolve().parents[1] / "DEPLOYMENT.md").read_text(
    encoding="utf-8"
)


@dataclass(frozen=True)
class Packet:
    direction: str = "original"
    source: str = "192.168.0.20"
    ingress: str = "enp4s0"
    original_destination: str = "192.168.0.156"
    original_port: int = 8096
    protocol: str = "tcp"
    state: str = "NEW"


def iptables_rules():
    rules = []
    for line in DOCUMENT.splitlines():
        if line.startswith("sudo iptables "):
            tokens = shlex.split(line)
            if "-I" in tokens:
                index = tokens.index("-I")
                assert tokens[index + 1] == "DOCKER-USER"
                rules.append((int(tokens[index + 2]), tokens[index + 3 :]))
    return [rule for _, rule in sorted(rules)]


def iptables_verdict(rules, packet):
    for rule in rules:
        options = dict(zip(rule[::2], rule[1::2], strict=True))
        known = {
            "-i",
            "-p",
            "-s",
            "-m",
            "--ctdir",
            "--ctorigdst",
            "--ctorigdstport",
            "--comment",
            "-j",
        }
        assert set(options) <= known
        # -m can repeat (conntrack/comment), but neither alters the match here.
        if options.get("-p", packet.protocol) != packet.protocol:
            continue
        if options.get("--ctdir", packet.direction.upper()) != packet.direction.upper():
            continue
        if (
            options.get("--ctorigdst", packet.original_destination)
            != packet.original_destination
        ):
            continue
        if (
            int(options.get("--ctorigdstport", packet.original_port))
            != packet.original_port
        ):
            continue
        if options.get("-i", packet.ingress) != packet.ingress:
            continue
        if "-s" in options and ipaddress.ip_address(
            packet.source
        ) not in ipaddress.ip_network(options["-s"]):
            continue
        return "drop" if options["-j"] == "DROP" else "delegate"
    return "delegate"


def nft_rules():
    return [
        shlex.split(line.strip())
        for line in DOCUMENT.splitlines()
        if line.strip().startswith("meta l4proto ")
    ]


def nft_verdict(rules, packet):
    # Interpret the exact small vocabulary used by the examples; fail on anything else.
    for rule in rules:
        matches, index = True, 0
        while index < len(rule):
            if rule[index : index + 2] == ["meta", "l4proto"]:
                matches &= packet.protocol == rule[index + 2]
                index += 3
            elif rule[index : index + 2] == ["ct", "direction"]:
                matches &= packet.direction == rule[index + 2]
                index += 3
            elif rule[index : index + 4] == ["ct", "original", "ip", "daddr"]:
                matches &= packet.original_destination == rule[index + 4]
                index += 5
            elif rule[index : index + 3] == ["ct", "original", "proto-dst"]:
                matches &= packet.original_port == int(rule[index + 3])
                index += 4
            elif rule[index : index + 3] == ["ip", "saddr", "!="]:
                matches &= ipaddress.ip_address(
                    packet.source
                ) not in ipaddress.ip_network(rule[index + 3])
                index += 4
            elif rule[index : index + 2] == ["iifname", "!="]:
                matches &= packet.ingress != rule[index + 2]
                index += 3
            elif rule[index] == "counter":
                index += 1
            elif rule[index] == "drop" and index == len(rule) - 1:
                if matches:
                    return "drop"
                break
            else:
                raise AssertionError(f"Unmodeled nft expression: {rule[index:]}")
    return "delegate"


class FirewallReviewTests(unittest.TestCase):
    def test_actual_documented_rules_original_reply_matrix(self):
        base = Packet()
        cases = [
            (base, "delegate"),
            (replace(base, state="ESTABLISHED"), "delegate"),
            (
                replace(
                    base,
                    direction="reply",
                    source="172.19.0.2",
                    ingress="br-home",
                    state="ESTABLISHED",
                ),
                "delegate",
            ),
            (replace(base, source="10.20.0.4"), "drop"),
            (replace(base, source="10.20.0.4", state="ESTABLISHED"), "drop"),
            (replace(base, ingress="other0"), "drop"),
            (replace(base, original_port=8080, source="10.20.0.4"), "delegate"),
            (
                replace(base, original_destination="192.168.0.157", source="10.20.0.4"),
                "delegate",
            ),
            (replace(base, protocol="udp", source="10.20.0.4"), "delegate"),
        ]
        self.assertEqual(len(iptables_rules()), 2)
        self.assertEqual(len(nft_rules()), 2)
        for packet, expected in cases:
            with self.subTest(packet=packet):
                self.assertEqual(iptables_verdict(iptables_rules(), packet), expected)
                self.assertEqual(nft_verdict(nft_rules(), packet), expected)

    def test_reply_with_outside_source_and_bridge_never_matches_our_drop(self):
        for source in ["172.19.0.2", "10.20.0.4", "192.168.0.20"]:
            packet = Packet(direction="reply", source=source, ingress="br-home")
            self.assertEqual(iptables_verdict(iptables_rules(), packet), "delegate")
            self.assertEqual(nft_verdict(nft_rules(), packet), "delegate")

    def test_removing_direction_guard_reproduces_reply_drop(self):
        packet = Packet(direction="reply", source="172.19.0.2", ingress="br-home")
        old_iptables = []
        for rule in iptables_rules():
            index = rule.index("--ctdir")
            old_iptables.append(rule[:index] + rule[index + 2 :])
        old_nft = []
        for rule in nft_rules():
            index = rule.index("direction") - 1
            old_nft.append(rule[:index] + rule[index + 3 :])
        self.assertEqual(iptables_verdict(old_iptables, packet), "drop")
        self.assertEqual(nft_verdict(old_nft, packet), "drop")

    def test_rollback_deletes_exact_owned_rules_deny_before_allow(self):
        rollback = DOCUMENT.split("### iptables: безпечний rollback", 1)[1].split(
            "### Native nftables:", 1
        )[0]
        deleted = []
        for line in rollback.splitlines():
            if line.startswith("sudo iptables ") and " -D " in line:
                tokens = shlex.split(line)
                index = tokens.index("-D")
                self.assertEqual(tokens[index + 1], "DOCKER-USER")
                deleted.append(tokens[index + 2 :])
        self.assertEqual(deleted, list(reversed(iptables_rules())))
        self.assertIn("docker compose stop home-remote", DOCUMENT)
        self.assertIn("sudo nft --check -f host-results/home-remote.nft", DOCUMENT)
        self.assertIn("sudo nft delete table inet home_remote", DOCUMENT)
        for line in DOCUMENT.splitlines():
            if line.startswith("sudo "):
                self.assertNotIn("flush", line)
                self.assertNotIn("iptables-restore", line)


if __name__ == "__main__":
    unittest.main()
