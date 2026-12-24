import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import ipq  # noqa: E402

# Fixture addresses use the RFC 5737 / RFC 3849 documentation ranges
# (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32).


class TestInfo(unittest.TestCase):
    def test_ipv4_slash24(self):
        info = ipq.network_info("192.0.2.0/24")
        self.assertEqual(info["network"], "192.0.2.0")
        self.assertEqual(info["broadcast"], "192.0.2.255")
        self.assertEqual(info["netmask"], "255.255.255.0")
        self.assertEqual(info["total_addresses"], 256)
        self.assertEqual(info["usable_hosts"], 254)
        self.assertEqual(info["first_usable"], "192.0.2.1")
        self.assertEqual(info["last_usable"], "192.0.2.254")

    def test_host_bits_are_normalised(self):
        info = ipq.network_info("192.0.2.55/24")
        self.assertEqual(info["cidr"], "192.0.2.0/24")

    def test_ipv4_slash30(self):
        info = ipq.network_info("198.51.100.0/30")
        self.assertEqual(info["usable_hosts"], 2)
        self.assertEqual(info["broadcast"], "198.51.100.3")

    def test_ipv4_slash31_point_to_point(self):
        info = ipq.network_info("203.0.113.0/31")
        self.assertEqual(info["usable_hosts"], 2)
        self.assertEqual(info["first_usable"], "203.0.113.0")
        self.assertEqual(info["last_usable"], "203.0.113.1")

    def test_ipv4_slash32_host_route(self):
        info = ipq.network_info("203.0.113.7/32")
        self.assertEqual(info["total_addresses"], 1)
        self.assertEqual(info["usable_hosts"], 1)

    def test_bare_ipv4_address(self):
        info = ipq.network_info("192.0.2.1")
        self.assertEqual(info["prefix_length"], 32)
        self.assertEqual(info["reverse_pointer"],
                         "1.2.0.192.in-addr.arpa")

    def test_ipv6_network(self):
        info = ipq.network_info("2001:db8::/32")
        self.assertEqual(info["version"], 6)
        self.assertEqual(info["total_addresses"], 2 ** 96)
        self.assertNotIn("broadcast", info)

    def test_bare_ipv6_address_forms(self):
        info = ipq.network_info("2001:db8::1")
        self.assertEqual(info["compressed"], "2001:db8::1")
        self.assertEqual(
            info["exploded"],
            "2001:0db8:0000:0000:0000:0000:0000:0001")

    def test_private_and_loopback_flags(self):
        self.assertTrue(ipq.network_info("192.168.0.0/16")["is_private"])
        self.assertTrue(ipq.network_info("127.0.0.1")["is_loopback"])
        self.assertTrue(ipq.network_info("fe80::/10")["is_link_local"])

    def test_invalid_input_raises(self):
        with self.assertRaises(ValueError):
            ipq.network_info("999.0.2.0/24")
        with self.assertRaises(ValueError):
            ipq.network_info("192.0.2.0/33")


class TestContainsAndOverlaps(unittest.TestCase):
    def test_contains_true(self):
        self.assertTrue(ipq.contains("192.0.2.0/24", "192.0.2.55"))

    def test_contains_network_and_broadcast(self):
        self.assertTrue(ipq.contains("192.0.2.0/24", "192.0.2.0"))
        self.assertTrue(ipq.contains("192.0.2.0/24", "192.0.2.255"))

    def test_contains_false(self):
        self.assertFalse(ipq.contains("192.0.2.0/24", "198.51.100.1"))

    def test_contains_ipv6(self):
        self.assertTrue(ipq.contains("2001:db8::/32", "2001:db8:abcd::1"))
        self.assertFalse(ipq.contains("2001:db8::/32", "2001:db9::1"))

    def test_contains_family_mismatch(self):
        with self.assertRaises(ValueError):
            ipq.contains("192.0.2.0/24", "2001:db8::1")

    def test_overlaps_true(self):
        self.assertTrue(ipq.overlaps("192.0.2.0/25", "192.0.2.64/26"))

    def test_overlaps_false_adjacent(self):
        self.assertFalse(ipq.overlaps("192.0.2.0/25", "192.0.2.128/25"))

    def test_overlaps_identical(self):
        self.assertTrue(ipq.overlaps("2001:db8::/32", "2001:db8::/32"))


class TestSplitAndRange(unittest.TestCase):
    def test_split_slash24_into_slash26(self):
        self.assertEqual(
            ipq.split_network("192.0.2.0/24", 26),
            ["192.0.2.0/26", "192.0.2.64/26",
             "192.0.2.128/26", "192.0.2.192/26"])

    def test_split_same_prefix(self):
        self.assertEqual(ipq.split_network("192.0.2.0/24", 24),
                         ["192.0.2.0/24"])

    def test_split_shorter_prefix_rejected(self):
        with self.assertRaises(ValueError):
            ipq.split_network("192.0.2.0/24", 16)

    def test_split_too_many_rejected(self):
        with self.assertRaises(ValueError):
            ipq.split_network("10.0.0.0/8", 24)

    def test_split_ipv6(self):
        result = ipq.split_network("2001:db8::/126", 127)
        self.assertEqual(result, ["2001:db8::/127", "2001:db8::2/127"])

    def test_range_summarised(self):
        self.assertEqual(
            ipq.summarise_range("192.0.2.0", "192.0.2.255"),
            ["192.0.2.0/24"])

    def test_range_partial_blocks(self):
        result = ipq.summarise_range("192.0.2.10", "192.0.2.20")
        self.assertEqual(result[0], "192.0.2.10/31")
        self.assertIn("192.0.2.16/30", result)

    def test_range_reversed_rejected(self):
        with self.assertRaises(ValueError):
            ipq.summarise_range("192.0.2.20", "192.0.2.10")


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = ipq.main(argv)
        return code, buffer.getvalue()

    def test_info_json(self):
        code, out = self.run_cli(["info", "192.0.2.0/24", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["broadcast"], "192.0.2.255")

    def test_contains_exit_codes(self):
        self.assertEqual(
            self.run_cli(["contains", "192.0.2.0/24", "192.0.2.9"])[0], 0)
        self.assertEqual(
            self.run_cli(["contains", "192.0.2.0/24", "203.0.113.9"])[0], 1)

    def test_overlaps_exit_code(self):
        code, out = self.run_cli(
            ["overlaps", "192.0.2.0/25", "192.0.2.128/25"])
        self.assertEqual(code, 1)
        self.assertIn("do not overlap", out)

    def test_split_cli(self):
        code, out = self.run_cli(["split", "192.0.2.0/24", "--prefix", "25"])
        self.assertEqual(code, 0)
        self.assertIn("192.0.2.128/25", out)
        self.assertIn("2 subnet(s)", out)

    def test_bad_input_exit_2(self):
        code, _ = self.run_cli(["info", "not-an-ip"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
