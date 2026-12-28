#!/usr/bin/env python3
"""Build CN IPv4/IPv6 ipcidr MRS rulesets from APNIC delegated statistics.

Only APNIC records for country CN with status allocated/assigned are used.
IPv4 address counts are converted to minimal CIDR ranges, IPv6 prefixes are
used directly, then each family is collapsed to remove overlaps and adjacent
duplicates.

Outputs <output>/apnic-cn-ipv4.mrs and <output>/apnic-cn-ipv6.mrs. The matching
universal .list files are produced later by scripts/mrs2list.py.
"""

from __future__ import annotations

import argparse
import ipaddress
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mrs2list import find_mihomo  # noqa: E402


APNIC_URL = "https://ftp.apnic.net/stats/apnic/delegated-apnic-latest"
VALID_STATUSES = frozenset({"allocated", "assigned"})
OUTPUT_NAMES = {"ipv4": "apnic-cn-ipv4.mrs", "ipv6": "apnic-cn-ipv6.mrs"}


def parse_delegated(
    path: Path,
) -> tuple[list[ipaddress.IPv4Network], list[ipaddress.IPv6Network], dict[str, int]]:
    """Parse APNIC delegated stats and return collapsed CN networks."""
    saw_header = False
    ipv4_ranges: list[ipaddress.IPv4Network] = []
    ipv6_networks: list[ipaddress.IPv6Network] = []
    stats = {"ipv4_records": 0, "ipv6_records": 0}

    with path.open("r", encoding="utf-8") as handle:
        for lineno, raw in enumerate(handle, 1):
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            fields = line.split("|")
            if fields[0] == "2" and len(fields) >= 2 and fields[1] == "apnic":
                saw_header = True
                continue
            if len(fields) < 7 or fields[0] != "apnic" or fields[1] != "CN":
                continue

            registry, country, kind, start, value, date, status = fields[:7]
            if kind not in ("ipv4", "ipv6") or status not in VALID_STATUSES:
                continue

            try:
                if kind == "ipv4":
                    first = ipaddress.IPv4Address(start)
                    count = int(value)
                    if count <= 0 or int(first) + count - 1 > 0xFFFFFFFF:
                        raise ValueError("invalid IPv4 range")
                    last = ipaddress.IPv4Address(int(first) + count - 1)
                    ipv4_ranges.extend(ipaddress.summarize_address_range(first, last))
                    stats["ipv4_records"] += 1
                else:
                    prefix = int(value)
                    if not 0 <= prefix <= 128:
                        raise ValueError("invalid IPv6 prefix length")
                    ipv6_networks.append(
                        ipaddress.IPv6Network((start, prefix), strict=False)
                    )
                    stats["ipv6_records"] += 1
            except ValueError as exc:
                raise ValueError(
                    f"{path}:{lineno}: invalid {kind} record: {line!r}"
                ) from exc

    if not saw_header:
        raise ValueError(f"{path}: missing APNIC delegated-stats version header")
    if not ipv4_ranges or not ipv6_networks:
        raise ValueError(
            f"{path}: no CN records found (IPv4={len(ipv4_ranges)}, IPv6={len(ipv6_networks)})"
        )

    ipv4 = sorted(ipaddress.collapse_addresses(ipv4_ranges))
    ipv6 = sorted(ipaddress.collapse_addresses(ipv6_networks))
    return ipv4, ipv6, stats


def build_mrs(
    mihomo: str,
    networks: list[ipaddress.IPv4Network] | list[ipaddress.IPv6Network],
    output: Path,
    work_dir: Path,
) -> None:
    entries_file = work_dir / f"{output.stem}.txt"
    temp_mrs = work_dir / output.name
    entries_file.write_bytes(
        ("\n".join(str(net) for net in networks) + "\n").encode("utf-8")
    )
    result = subprocess.run(
        [mihomo, "convert-ruleset", "ipcidr", "text", str(entries_file), str(temp_mrs)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if result.returncode != 0 or not temp_mrs.is_file():
        raise RuntimeError(f"Failed to build {output}:\n{result.stdout.strip()}")
    output.write_bytes(temp_mrs.read_bytes())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("raw/apnic/delegated-apnic-latest.txt"),
        help="APNIC delegated-apnic-latest file (default: raw/apnic/delegated-apnic-latest.txt)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("out/apnic"),
        help="output directory for generated MRS files (default: out/apnic)",
    )
    parser.add_argument(
        "--mihomo",
        help="path to the mihomo executable (default: $MIHOMO or mihomo on PATH)",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        print(f"APNIC delegated file not found: {args.input}", file=sys.stderr)
        return 1

    ipv4, ipv6, stats = parse_delegated(args.input)
    mihomo = find_mihomo(args.mihomo)
    args.output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="build-apnic-") as temp_dir:
        work_dir = Path(temp_dir)
        build_mrs(mihomo, ipv4, args.output / OUTPUT_NAMES["ipv4"], work_dir)
        build_mrs(mihomo, ipv6, args.output / OUTPUT_NAMES["ipv6"], work_dir)

    print(
        f"APNIC CN IPv4: {stats['ipv4_records']} records -> {len(ipv4)} collapsed CIDRs"
    )
    print(
        f"APNIC CN IPv6: {stats['ipv6_records']} records -> {len(ipv6)} collapsed CIDRs"
    )
    print(f"Generated APNIC CN MRS files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
