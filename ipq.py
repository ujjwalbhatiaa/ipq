#!/usr/bin/env python3
"""ipq - IPv4/IPv6 CIDR calculator for the terminal.

Answers the subnet questions that come up in networking coursework,
firewall rules, and cloud VPC setup, without a web calculator:

    ipq.py info 192.0.2.0/24          network facts for a CIDR block
    ipq.py info 2001:db8::1           facts for a single address
    ipq.py contains 192.0.2.0/24 192.0.2.55
    ipq.py overlaps 192.0.2.0/25 192.0.2.64/26
    ipq.py split 192.0.2.0/24 --prefix 26
    ipq.py range 192.0.2.10 192.0.2.20   summarise a range as CIDRs

Add --json to any command for scripting.
Exit codes: 0 = yes / success, 1 = no (contains/overlaps), 2 = error.
"""

import argparse
import ipaddress
import json
import sys

MAX_SPLIT = 1024


def parse_network(text):
    """Parse a CIDR block; a bare address becomes a host route (/32, /128)."""
    return ipaddress.ip_network(text, strict=False)


def usable_bounds(network):
    """First/last usable host addresses.

    IPv4 /31 links (RFC 3021) and /32 host routes have no network or
    broadcast address to reserve; IPv6 never reserves either.
    """
    first, last = network.network_address, network.broadcast_address
    if network.version == 4 and network.prefixlen <= 30:
        return first + 1, last - 1
    return first, last


def network_info(text):
    network = parse_network(text)
    first, last = usable_bounds(network)
    info = {
        "input": text,
        "version": network.version,
        "network": str(network.network_address),
        "cidr": str(network),
        "prefix_length": network.prefixlen,
        "netmask": str(network.netmask),
        "hostmask": str(network.hostmask),
        "total_addresses": network.num_addresses,
        "usable_hosts": int(last) - int(first) + 1,
        "first_usable": str(first),
        "last_usable": str(last),
        "is_private": network.is_private,
        "is_global": network.is_global,
        "is_loopback": network.is_loopback,
        "is_link_local": network.is_link_local,
        "is_multicast": network.is_multicast,
        "is_reserved": network.is_reserved,
    }
    if network.version == 4:
        info["broadcast"] = str(network.broadcast_address)
    # If the user typed a bare address, also describe that address itself.
    if "/" not in text:
        address = ipaddress.ip_address(text)
        info["address"] = str(address)
        info["compressed"] = address.compressed
        info["exploded"] = address.exploded
        info["reverse_pointer"] = address.reverse_pointer
    return info


def cmd_info(args):
    info = network_info(args.target)
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        width = max(len(k) for k in info)
        for key, value in info.items():
            print("%-*s  %s" % (width, key, value))
    return 0


def contains(network_text, address_text):
    network = parse_network(network_text)
    address = ipaddress.ip_address(address_text)
    if network.version != address.version:
        raise ValueError("address family mismatch: %s vs %s"
                         % (network_text, address_text))
    return address in network


def cmd_contains(args):
    result = contains(args.network, args.address)
    if args.json:
        print(json.dumps({"network": args.network, "address": args.address,
                          "contains": result}, indent=2))
    else:
        print("%s %s in %s" % (args.address,
                               "is" if result else "is not", args.network))
    return 0 if result else 1


def overlaps(a_text, b_text):
    a, b = parse_network(a_text), parse_network(b_text)
    if a.version != b.version:
        raise ValueError("address family mismatch: %s vs %s"
                         % (a_text, b_text))
    return a.overlaps(b)


def cmd_overlaps(args):
    result = overlaps(args.network_a, args.network_b)
    if args.json:
        print(json.dumps({"network_a": args.network_a,
                          "network_b": args.network_b,
                          "overlaps": result}, indent=2))
    else:
        print("%s and %s %s" % (args.network_a, args.network_b,
                                "overlap" if result else "do not overlap"))
    return 0 if result else 1


def split_network(text, new_prefix):
    network = parse_network(text)
    if new_prefix < network.prefixlen:
        raise ValueError("new prefix /%d is shorter than the network's /%d"
                         % (new_prefix, network.prefixlen))
    count = 2 ** (new_prefix - network.prefixlen)
    if count > MAX_SPLIT:
        raise ValueError("splitting into %d subnets exceeds the %d limit"
                         % (count, MAX_SPLIT))
    return [str(sub) for sub in network.subnets(new_prefix=new_prefix)]


def cmd_split(args):
    subnets = split_network(args.network, args.prefix)
    if args.json:
        print(json.dumps({"network": args.network, "prefix": args.prefix,
                          "count": len(subnets), "subnets": subnets},
                         indent=2))
    else:
        for subnet in subnets:
            print(subnet)
        print("%d subnet(s)" % len(subnets))
    return 0


def summarise_range(first_text, last_text):
    first = ipaddress.ip_address(first_text)
    last = ipaddress.ip_address(last_text)
    if first.version != last.version:
        raise ValueError("address family mismatch: %s vs %s"
                         % (first_text, last_text))
    if int(last) < int(first):
        raise ValueError("range end %s is before range start %s"
                         % (last_text, first_text))
    return [str(net) for net in ipaddress.summarize_address_range(first, last)]


def cmd_range(args):
    blocks = summarise_range(args.first, args.last)
    if args.json:
        print(json.dumps({"first": args.first, "last": args.last,
                          "cidr_blocks": blocks}, indent=2))
    else:
        for block in blocks:
            print(block)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ipq",
        description="IPv4/IPv6 CIDR calculator: info, contains, overlaps, "
                    "split, and range summarisation.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="facts about a CIDR block or address")
    p_info.add_argument("target", help="e.g. 192.0.2.0/24 or 2001:db8::1")
    p_info.add_argument("--json", action="store_true", help="JSON output")
    p_info.set_defaults(func=cmd_info)

    p_contains = sub.add_parser("contains",
                                help="is an address inside a network?")
    p_contains.add_argument("network")
    p_contains.add_argument("address")
    p_contains.add_argument("--json", action="store_true", help="JSON output")
    p_contains.set_defaults(func=cmd_contains)

    p_overlaps = sub.add_parser("overlaps", help="do two networks overlap?")
    p_overlaps.add_argument("network_a")
    p_overlaps.add_argument("network_b")
    p_overlaps.add_argument("--json", action="store_true", help="JSON output")
    p_overlaps.set_defaults(func=cmd_overlaps)

    p_split = sub.add_parser("split", help="split a network into subnets")
    p_split.add_argument("network")
    p_split.add_argument("--prefix", type=int, required=True,
                         help="prefix length of each subnet")
    p_split.add_argument("--json", action="store_true", help="JSON output")
    p_split.set_defaults(func=cmd_split)

    p_range = sub.add_parser("range",
                             help="summarise an address range as CIDR blocks")
    p_range.add_argument("first")
    p_range.add_argument("last")
    p_range.add_argument("--json", action="store_true", help="JSON output")
    p_range.set_defaults(func=cmd_range)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print("ipq: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
