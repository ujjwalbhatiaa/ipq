# ipq

A small, dependency-free Python CLI for IPv4/IPv6 CIDR math — the
subnet questions that come up in networking coursework, firewall
rules, and cloud VPC setup, answered in the terminal instead of a
web calculator.

## What it does

- **`info`** — network address, CIDR, prefix length, netmask,
  hostmask, broadcast (IPv4), total addresses, usable host count and
  range, plus classification flags (private, global, loopback,
  link-local, multicast, reserved). A bare address also reports its
  compressed/exploded forms and reverse-DNS pointer.
  Usable-host math handles the edge cases: IPv4 `/31` point-to-point
  links (RFC 3021) and `/32` host routes reserve nothing, and IPv6
  never reserves a network/broadcast pair.
- **`contains`** — is this address inside that network?
- **`overlaps`** — do these two networks overlap? (Handy before
  peering two VPCs.)
- **`split`** — carve a network into subnets of a given prefix length
  (capped at 1024 subnets so a typo can't flood your terminal).
- **`range`** — summarise an arbitrary address range as the minimal
  list of CIDR blocks.
- `--json` on every command; exit codes `0` yes/success, `1` no
  (contains/overlaps), `2` error, so it composes in shell scripts.

## Requirements

Python 3.8+. No third-party packages (built on the stdlib
`ipaddress` module).

## Usage

```bash
python3 ipq.py info 192.0.2.0/24
python3 ipq.py info 2001:db8::1
python3 ipq.py contains 192.0.2.0/24 192.0.2.55
python3 ipq.py overlaps 192.0.2.0/25 192.0.2.128/25
python3 ipq.py split 192.0.2.0/24 --prefix 26
python3 ipq.py range 192.0.2.10 192.0.2.20
```

Example:

```text
$ python3 ipq.py info 192.0.2.0/24
input            192.0.2.0/24
version          4
network          192.0.2.0
cidr             192.0.2.0/24
prefix_length    24
netmask          255.255.255.0
hostmask         0.0.0.255
total_addresses  256
usable_hosts     254
first_usable     192.0.2.1
last_usable      192.0.2.254
is_private       True
is_global        False
is_loopback      False
is_link_local    False
is_multicast     False
is_reserved      False
broadcast        192.0.2.255
```

```text
$ python3 ipq.py split 192.0.2.0/24 --prefix 26
192.0.2.0/26
192.0.2.64/26
192.0.2.128/26
192.0.2.192/26
4 subnet(s)
```

(Examples use the RFC 5737 / RFC 3849 documentation ranges.)

## Tests

```bash
python3 -m unittest discover -s tests -v
```

31 tests covering IPv4 `/24`, `/30`, `/31`, `/32` edge cases, IPv6
networks and address forms, contains/overlaps (including adjacent
non-overlapping blocks), subnet splitting limits, range
summarisation, JSON output, and exit codes.

## License

MIT — see [LICENSE](LICENSE).
