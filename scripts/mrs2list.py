#!/usr/bin/env python3
"""Convert mihomo .mrs rulesets into universal plain-text .list files.

The generated files use the Surge rule-set syntax without a policy:

    DOMAIN-SUFFIX,example.com
    DOMAIN,www.example.com
    IP-CIDR,1.2.3.0/24
    IP-CIDR6,2001:db8::/32

Shadowrocket, Loon and Surge can use these lists directly as RULE-SET files.
Quantumult X can use them after its resource parser is enabled.

For list generation, the input is the .mrs files compiled by scripts/build.sh
from upstream data and custom/domain or custom/ipcidr YAML (including merged
results). mihomo decodes them so each .list stays semantically identical to its
.mrs ruleset. Raw files under custom/mrs and custom/list are not read here.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


# Loyalsoldier source rulesets built by scripts/build.sh.
DOMAIN_RULES = frozenset(
    {
        "reject",
        "icloud",
        "apple",
        "google",
        "proxy",
        "direct",
        "private",
        "gfw",
        "greatfire",
        "tld-not-cn",
    }
)
IPCIDR_RULES = frozenset({"telegramcidr", "cncidr", "lancidr"})


def run_decoder(mihomo: str, behavior: str, source: Path, target: Path) -> str | None:
    """Decode one .mrs file. Return None on success, or the error output."""
    result = subprocess.run(
        [mihomo, "convert-ruleset", behavior, "mrs", str(source), str(target)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if result.returncode == 0 and target.is_file():
        return None
    return result.stdout.strip() or f"mihomo exited with code {result.returncode}"


def decode_ruleset(
    mihomo: str, name: str, source: Path, work_dir: Path
) -> tuple[str, list[str]]:
    """Decode a ruleset and return its behavior and normalized entries."""
    target = work_dir / f"{name}.txt"

    if name in IPCIDR_RULES:
        candidates = ["ipcidr"]
    elif name in DOMAIN_RULES:
        candidates = ["domain"]
    else:
        # Custom rulesets: the MRS header records the behavior and mihomo
        # refuses to decode it with the wrong one, so try both.
        candidates = ["domain", "ipcidr"]

    errors = []
    for behavior in candidates:
        target.unlink(missing_ok=True)
        error = run_decoder(mihomo, behavior, source, target)
        if error is None:
            entries = [
                line.strip()
                for line in target.read_text(encoding="utf-8-sig").splitlines()
                if line.strip()
            ]
            return behavior, entries
        errors.append(f"{behavior}: {error}")

    raise RuntimeError(f"Failed to decode {source}:\n" + "\n".join(errors))


def to_list_rules(behavior: str, entries: list[str]) -> list[str]:
    """Convert decoded mihomo entries to sorted, deduplicated list rules."""
    rules: set[str] = set()

    if behavior == "domain":
        for value in entries:
            if value.startswith("+."):
                kind, domain = "DOMAIN-SUFFIX", value[2:]
            elif value.startswith(".") or "*" in value:
                raise ValueError(
                    f"Unsupported wildcard or suffix-only domain entry: {value!r}"
                )
            else:
                kind, domain = "DOMAIN", value

            if not domain or any(ch.isspace() for ch in domain) or "," in domain:
                raise ValueError(f"Invalid domain entry: {value!r}")
            rules.add(f"{kind},{domain}")
    elif behavior == "ipcidr":
        for value in entries:
            try:
                network = ipaddress.ip_network(value, strict=False)
            except ValueError as exc:
                raise ValueError(f"Invalid CIDR entry: {value!r}") from exc
            kind = "IP-CIDR6" if network.version == 6 else "IP-CIDR"
            rules.add(f"{kind},{value}")
    else:
        raise ValueError(f"Unsupported behavior: {behavior!r}")

    return sorted(rules)


def find_mihomo(explicit: str | None) -> str:
    for candidate in (explicit, os.environ.get("MIHOMO"), shutil.which("mihomo")):
        if not candidate:
            continue
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
        path = Path(candidate)
        if path.is_file():
            return str(path)
    raise FileNotFoundError(
        "mihomo executable not found. Install it on PATH, set the MIHOMO "
        "environment variable, or pass --mihomo /path/to/mihomo."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=Path("ruleset/mrs"),
        help="directory containing .mrs rulesets (default: ruleset/mrs)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("out/list"),
        help="directory for generated .list files (default: out/list)",
    )
    parser.add_argument(
        "--mihomo",
        help="path to the mihomo executable (default: $MIHOMO or mihomo on PATH)",
    )
    args = parser.parse_args()

    mihomo = find_mihomo(args.mihomo)
    sources = sorted(args.input.glob("*.mrs"))
    if not sources:
        print(f"No .mrs files found in {args.input}", file=sys.stderr)
        return 1

    args.output.mkdir(parents=True, exist_ok=True)
    for old in args.output.glob("*.list"):
        old.unlink()

    with tempfile.TemporaryDirectory(prefix="mrs2list-") as temp_dir:
        work_dir = Path(temp_dir)
        for source in sources:
            behavior, entries = decode_ruleset(mihomo, source.stem, source, work_dir)
            rules = to_list_rules(behavior, entries)
            if not rules:
                raise ValueError(f"{source} contains no rules")
            target = args.output / f"{source.stem}.list"
            target.write_bytes(("\n".join(rules) + "\n").encode("utf-8"))
            print(f"{source.name} -> {target} ({behavior}, {len(rules)} rules)")

    print(f"Generated {len(sources)} universal list files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
