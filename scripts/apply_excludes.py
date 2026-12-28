#!/usr/bin/env python3
"""Apply exact rule exclusions to generated .mrs rulesets.

Files under custom/exclude/<name>.list contain final universal rule lines to
remove from the generated <name>.mrs, for example:

    DOMAIN-SUFFIX,example.com
    DOMAIN,www.example.com
    IP-CIDR,203.0.113.0/24
    IP-CIDR6,2001:db8::/32

Matching is exact on the rule line (after trimming whitespace). Only generated
MRS rulesets (upstream/custom YAML from build.sh and APNIC from build_apnic.py)
are filtered; raw files copied by the custom/list and custom/mrs channels are
intentionally untouched.
"""

from __future__ import annotations

import argparse
import ipaddress
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mrs2list  # noqa: E402


DOMAIN_TYPES = frozenset({"DOMAIN", "DOMAIN-SUFFIX"})
IP_TYPES = frozenset({"IP-CIDR", "IP-CIDR6"})


def normalize_rule(raw: str, source: Path, lineno: int) -> str | None:
    """Normalize one exclusion line; return None for blank/comment lines."""
    line = raw.strip()
    if not line or line.startswith("#"):
        return None

    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError(f"{source}:{lineno}: expected 'TYPE,VALUE': {raw!r}")

    kind = parts[0].strip().upper()
    value = parts[1].strip()
    if kind in DOMAIN_TYPES:
        value = value.lower()
        if (
            not value
            or any(ch.isspace() for ch in value)
            or "*" in value
            or value.startswith(".")
        ):
            raise ValueError(f"{source}:{lineno}: invalid domain rule value: {raw!r}")
        return f"{kind},{value}"
    if kind in IP_TYPES:
        try:
            network = ipaddress.ip_network(value, strict=False)
        except ValueError as exc:
            raise ValueError(f"{source}:{lineno}: invalid CIDR value: {raw!r}") from exc
        canonical_kind = "IP-CIDR6" if network.version == 6 else "IP-CIDR"
        return f"{canonical_kind},{network}"

    raise ValueError(f"{source}:{lineno}: unsupported rule type: {raw!r}")


def load_exclusions(path: Path) -> set[str]:
    rules: set[str] = set()
    text = path.read_text(encoding="utf-8-sig")
    for lineno, raw in enumerate(text.splitlines(), 1):
        rule = normalize_rule(raw, path, lineno)
        if rule is not None:
            rules.add(rule)
    return rules


def rule_to_mrs_key(rule: str) -> str:
    """Map a normalized universal rule line to mihomo's decoded MRS form."""
    kind, value = rule.split(",", 1)
    if kind == "DOMAIN-SUFFIX":
        return f"+.{value}"
    if kind == "DOMAIN":
        return value
    if kind in IP_TYPES:
        return value
    raise ValueError(f"Unsupported rule line: {rule!r}")


def apply_exclusion_file(
    mihomo: str, mrs_dir: Path, exclude_file: Path, work_dir: Path
) -> bool:
    """Filter one generated MRS. Return True when the MRS was rewritten."""
    name = exclude_file.stem
    target = mrs_dir / f"{name}.mrs"
    if not target.is_file():
        raise RuntimeError(
            f"{exclude_file}: no generated MRS '{target}' to filter "
            "(raw custom/list and custom/mrs files are copy-only and are not filtered)"
        )

    excluded = load_exclusions(exclude_file)
    if not excluded:
        print(f"  -> {exclude_file}: no exclusion rules, skipped.")
        return False

    work = work_dir / name
    work.mkdir(parents=True, exist_ok=True)
    behavior, entries = mrs2list.decode_ruleset(mihomo, name, target, work)
    current_rules = mrs2list.to_list_rules(behavior, entries)
    current_set = set(current_rules)

    for missing in sorted(excluded - current_set):
        print(
            f"WARNING: {exclude_file}: rule not found in {target.name}: {missing}",
            file=sys.stderr,
        )

    excluded_keys = {rule_to_mrs_key(rule) for rule in excluded}
    kept_entries = [entry for entry in entries if entry not in excluded_keys]
    removed = len(entries) - len(kept_entries)
    print(
        f"  -> {exclude_file} -> {target}: {len(current_rules)} -> "
        f"{len(kept_entries)} rules (removed {removed})"
    )

    if removed == 0:
        return False
    if not kept_entries:
        raise RuntimeError(f"{exclude_file}: excluding these rules would leave {name} empty")

    entries_file = work / "filtered.txt"
    filtered_mrs = work / "filtered.mrs"
    entries_file.write_bytes(("\n".join(kept_entries) + "\n").encode("utf-8"))
    result = subprocess.run(
        [
            mihomo,
            "convert-ruleset",
            behavior,
            "text",
            str(entries_file),
            str(filtered_mrs),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if result.returncode != 0 or not filtered_mrs.is_file():
        raise RuntimeError(
            f"Failed to rebuild filtered {target}:\n{result.stdout.strip()}"
        )

    target.write_bytes(filtered_mrs.read_bytes())
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--mrs-dir",
        type=Path,
        default=Path("ruleset/mrs"),
        help="directory containing generated .mrs rulesets (default: ruleset/mrs)",
    )
    parser.add_argument(
        "--exclude-dir",
        type=Path,
        default=Path("custom/exclude"),
        help="directory containing <name>.list exclusion files (default: custom/exclude)",
    )
    parser.add_argument(
        "--mihomo",
        help="path to the mihomo executable (default: $MIHOMO or mihomo on PATH)",
    )
    args = parser.parse_args()

    if not args.exclude_dir.is_dir():
        print(f"No exclusion directory {args.exclude_dir}; nothing to do.")
        return 0

    exclude_files = sorted(args.exclude_dir.glob("*.list"))
    if not exclude_files:
        print(f"No exclusion files in {args.exclude_dir}; nothing to do.")
        return 0

    mihomo = mrs2list.find_mihomo(args.mihomo)
    with tempfile.TemporaryDirectory(prefix="apply-excludes-") as temp_dir:
        work_dir = Path(temp_dir)
        for exclude_file in exclude_files:
            apply_exclusion_file(mihomo, args.mrs_dir, exclude_file, work_dir)

    print("Exclusions applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
