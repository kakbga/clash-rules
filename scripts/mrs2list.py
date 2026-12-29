#!/usr/bin/env python3
"""Convert mihomo .mrs rulesets into universal plain-text .list files.

The generated files use the Surge rule-set syntax without a policy:

    DOMAIN-SUFFIX,example.com
    DOMAIN,www.example.com
    IP-CIDR,1.2.3.0/24
    IP-CIDR6,2001:db8::/32

Shadowrocket, Loon and Surge can use these lists directly as RULE-SET files.
Quantumult X can use them after its resource parser is enabled.

For list generation, the input is generated .mrs files: upstream data and
custom/domain or custom/ipcidr YAML compiled by scripts/build.sh (including
merged results), plus the APNIC CN IPv4/IPv6 rulesets from scripts/build_apnic.py
(delegated stats merged with WHOIS CN objects). mihomo decodes them so each
.list stays semantically identical to its .mrs ruleset. Raw files under
custom/mrs and custom/list are not read here.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


# Loyalsoldier source domain rulesets built by scripts/build.sh.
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
UPSTREAM_IPCIDR_RULES = frozenset({"telegramcidr", "cncidr", "lancidr"})
APNIC_RULES = frozenset({"cnipv4", "cnipv6"})
IPCIDR_RULES = UPSTREAM_IPCIDR_RULES | APNIC_RULES

REPOSITORY_URL = "https://github.com/kakbga/clash-rules"
LIST_BASE_URL = (
    "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list"
)
UPSTREAM_URL = "https://github.com/Loyalsoldier/clash-rules"
APNIC_URL = "https://ftp.apnic.net/stats/apnic/delegated-apnic-latest"
APNIC_WHOIS_URLS = {
    "cnipv4": "https://ftp.apnic.net/apnic/whois/apnic.db.inetnum.gz",
    "cnipv6": "https://ftp.apnic.net/apnic/whois/apnic.db.inet6num.gz",
}
BEIJING_TZ = timezone(timedelta(hours=8))
UPDATED_RE = re.compile(r"^#\s*Updated\s*:\s*(.+?)\s*$")

RULESET_DESCRIPTIONS = {
    "direct": "常用直连域名",
    "cncidr": "Loyalsoldier 中国 IPv4/IPv6 段",
    "private": "私有网络域名",
    "lancidr": "局域网 IP 段",
    "gfw": "GFW 域名列表",
    "proxy": "常用代理域名",
    "reject": "广告及隐私追踪域名",
    "apple": "Apple 可直连的域名",
    "google": "谷歌服务域名",
    "icloud": "iCloud 可直连域名",
    "tld-not-cn": "非CN顶级域名",
    "telegram": "Telegram 域名 段",
    "telegramcidr": "Telegram IP 段",
    "greatfire": "GreatFire 域名列表",
    "adobe": "Adobe 屏蔽域名（自定义）",
    "ai": "AI 代理合集域名（自定义）",
    "steamcn": "Steam 直连相关域名（自定义）",
    "cnipv4": "APNIC 合并的中国 IPv4 地址段",
    "cnipv6": "APNIC 合并的中国 IPv6 地址段",
}


def now_beijing() -> str:
    return datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S +08:00")


def read_previous_list(path: Path) -> tuple[list[str] | None, str | None]:
    """Return previous rule lines and Updated value from a published list."""
    if not path.is_file():
        return None, None
    rules: list[str] = []
    updated: str | None = None
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            match = UPDATED_RE.match(line)
            if match:
                updated = match.group(1).strip()
            continue
        rules.append(line)
    return rules, updated


def ruleset_description(name: str, behavior: str) -> str:
    return RULESET_DESCRIPTIONS.get(name, f"自定义 {behavior} 规则集")


def ruleset_source(name: str, behavior: str) -> str:
    if name in APNIC_RULES:
        return f"{APNIC_URL} + {APNIC_WHOIS_URLS[name]}"
    if name in DOMAIN_RULES or name in UPSTREAM_IPCIDR_RULES:
        return UPSTREAM_URL
    return f"custom/{behavior}/{name}.yaml"


def render_list(
    name: str, behavior: str, rules: list[str], updated: str, source: str
) -> bytes:
    header = [
        f"# Rule Set      : {name}",
        f"# Description   : {ruleset_description(name, behavior)}",
        f"# Type          : {behavior}",
        "# Format        : Surge-style rule set",
        f"# Repository    : {REPOSITORY_URL}",
        f"# Source        : {source}",
        f"# Subscribe URL : {LIST_BASE_URL}/{name}.list",
        f"# Updated       : {updated}",
        f"# Rule Count    : {len(rules)}",
        "",
    ]
    return ("\n".join(header + rules) + "\n").encode("utf-8")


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
        "--previous-dir",
        type=Path,
        help="directory of previously published .list files (preserves Updated when rules are unchanged)",
    )
    parser.add_argument(
        "--updated",
        help="timestamp to use for new/changed lists (default: current Beijing time)",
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

    previous_lists: dict[str, tuple[list[str] | None, str | None]] = {}
    if args.previous_dir:
        for source in sources:
            previous_lists[source.stem] = read_previous_list(
                args.previous_dir / f"{source.stem}.list"
            )

    timestamp_now = args.updated.strip() if args.updated else now_beijing()
    if not timestamp_now:
        print("--updated must not be empty", file=sys.stderr)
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

            previous_rules, previous_updated = previous_lists.get(
                source.stem, (None, None)
            )
            if previous_rules == rules:
                updated = previous_updated or timestamp_now
                state = "unchanged" if previous_updated else "header initialized"
            else:
                updated = timestamp_now
                state = "changed" if previous_rules is not None else "new"

            target = args.output / f"{source.stem}.list"
            source_label = ruleset_source(source.stem, behavior)
            target.write_bytes(
                render_list(source.stem, behavior, rules, updated, source_label)
            )
            print(
                f"{source.name} -> {target} "
                f"({behavior}, {len(rules)} rules, {state}, Updated: {updated})"
            )

    print(f"Generated {len(sources)} universal list files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
