#!/usr/bin/env python3
"""Build CN IPv4/IPv6 ipcidr MRS rulesets from APNIC delegated stats and WHOIS.

Delegated records for country CN with status allocated/assigned are combined
with APNIC WHOIS inetnum/inet6num objects whose country is CN (all statuses,
including portable and non-portable). Address ranges are converted to minimal
CIDR ranges, then collapsed to remove overlaps and adjacent duplicates.

Outputs <output>/cnipv4.mrs and <output>/cnipv6.mrs. The matching
universal .list files are produced later by scripts/mrs2list.py.
"""

from __future__ import annotations

import argparse
import gzip
import ipaddress
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mrs2list import find_mihomo  # noqa: E402


APNIC_URL = "https://ftp.apnic.net/stats/apnic/delegated-apnic-latest"
APNIC_WHOIS_V4_URL = "https://ftp.apnic.net/apnic/whois/apnic.db.inetnum.gz"
APNIC_WHOIS_V6_URL = "https://ftp.apnic.net/apnic/whois/apnic.db.inet6num.gz"
VALID_STATUSES = frozenset({"allocated", "assigned"})
OUTPUT_NAMES = {"ipv4": "cnipv4.mrs", "ipv6": "cnipv6.mrs"}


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


def parse_whois(
    path: Path, family: str
) -> tuple[
    list[ipaddress.IPv4Network] | list[ipaddress.IPv6Network], dict[str, int]
]:
    """Parse an APNIC WHOIS gzip dump and return collapsed CN networks."""
    if family not in ("ipv4", "ipv6"):
        raise ValueError(f"unsupported WHOIS address family: {family}")

    key = "inetnum" if family == "ipv4" else "inet6num"
    stats = {"objects": 0, "cn_objects": 0}
    networks: list[ipaddress.IPv4Network] | list[ipaddress.IPv6Network] = []
    current: dict[str, str] = {}
    object_start: int | None = None

    def process_object(attributes: dict[str, str], start_line: int) -> None:
        stats["objects"] += 1
        if attributes.get("country", "").strip().upper() != "CN":
            return

        raw = attributes.get(key)
        if not raw:
            raise ValueError(f"{path}:{start_line}: CN WHOIS object is missing {key}")

        value = raw.strip()
        try:
            if family == "ipv4":
                if "-" in value:
                    first_text, last_text = value.split("-", 1)
                    first = ipaddress.IPv4Address(first_text.strip())
                    last = ipaddress.IPv4Address(last_text.strip())
                    if first > last:
                        raise ValueError("IPv4 range start is after end")
                    networks.extend(ipaddress.summarize_address_range(first, last))
                else:
                    networks.append(ipaddress.IPv4Network(value, strict=False))
            else:
                networks.append(ipaddress.IPv6Network(value, strict=False))
        except ValueError as exc:
            raise ValueError(
                f"{path}:{start_line}: invalid {key} value: {value!r}"
            ) from exc

        stats["cn_objects"] += 1

    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        for lineno, raw_line in enumerate(handle, 1):
            line = raw_line.rstrip("\r\n")
            if not line.strip():
                if object_start is not None:
                    process_object(current, object_start)
                    current = {}
                    object_start = None
                continue
            if line.lstrip().startswith(("#", "%")):
                continue
            if line[0].isspace():
                # RPSL continuation line (for attributes we do not need).
                continue
            if ":" not in line:
                raise ValueError(f"{path}:{lineno}: invalid WHOIS line: {line!r}")
            if object_start is None:
                object_start = lineno
            attribute, value = line.split(":", 1)
            attribute = attribute.strip().lower()
            if attribute in (key, "country", "status"):
                current.setdefault(attribute, value.strip())

    if object_start is not None:
        process_object(current, object_start)

    if stats["cn_objects"] == 0:
        raise ValueError(f"{path}: no CN WHOIS objects found")

    collapsed = sorted(ipaddress.collapse_addresses(networks))
    return collapsed, stats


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
        "--whois-v4",
        type=Path,
        default=Path("raw/apnic/apnic.db.inetnum.gz"),
        help="APNIC WHOIS inetnum gzip dump (default: raw/apnic/apnic.db.inetnum.gz)",
    )
    parser.add_argument(
        "--whois-v6",
        type=Path,
        default=Path("raw/apnic/apnic.db.inet6num.gz"),
        help="APNIC WHOIS inet6num gzip dump (default: raw/apnic/apnic.db.inet6num.gz)",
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
    if not args.whois_v4.is_file():
        print(f"APNIC WHOIS IPv4 file not found: {args.whois_v4}", file=sys.stderr)
        return 1
    if not args.whois_v6.is_file():
        print(f"APNIC WHOIS IPv6 file not found: {args.whois_v6}", file=sys.stderr)
        return 1

    delegated_ipv4, delegated_ipv6, stats = parse_delegated(args.input)
    whois_ipv4, whois_ipv4_stats = parse_whois(args.whois_v4, "ipv4")
    whois_ipv6, whois_ipv6_stats = parse_whois(args.whois_v6, "ipv6")
    ipv4 = sorted(ipaddress.collapse_addresses([*delegated_ipv4, *whois_ipv4]))
    ipv6 = sorted(ipaddress.collapse_addresses([*delegated_ipv6, *whois_ipv6]))
    mihomo = find_mihomo(args.mihomo)
    args.output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="build-apnic-") as temp_dir:
        work_dir = Path(temp_dir)
        build_mrs(mihomo, ipv4, args.output / OUTPUT_NAMES["ipv4"], work_dir)
        build_mrs(mihomo, ipv6, args.output / OUTPUT_NAMES["ipv6"], work_dir)

    print(
        f"APNIC CN IPv4: {stats['ipv4_records']} delegated records + "
        f"{whois_ipv4_stats['cn_objects']} WHOIS CN objects -> "
        f"{len(ipv4)} collapsed CIDRs"
    )
    print(
        f"APNIC CN IPv6: {stats['ipv6_records']} delegated records + "
        f"{whois_ipv6_stats['cn_objects']} WHOIS CN objects -> "
        f"{len(ipv6)} collapsed CIDRs"
    )
    print(f"Generated APNIC CN MRS files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
