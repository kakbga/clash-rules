#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-https://raw.githubusercontent.com/Loyalsoldier/clash-rules/release}"
RAW_DIR="raw/loyalsoldier"
OUT_DIR="out/loyalsoldier"
CUSTOM_DIR="custom"
CUSTOM_OUT_DIR="out/custom"

# 每次构建都从空目录开始，避免已删除或改名的规则集残留旧产物
rm -rf "$OUT_DIR" "$CUSTOM_OUT_DIR"
mkdir -p "$RAW_DIR" "$OUT_DIR" "$CUSTOM_OUT_DIR"

DOMAIN_RULES=("reject" "icloud" "apple" "google" "proxy" "direct" "private" "gfw" "greatfire" "tld-not-cn")
IPCIDR_RULES=("telegramcidr" "cncidr" "lancidr")

echo "===> [1/3] Converting domain rulesets to .mrs (loyalsoldier)..."
for name in "${DOMAIN_RULES[@]}"; do
  echo "  -> Converting $name.txt -> $name.mrs"
  curl -fsSL --retry 3 --retry-delay 2 "$BASE_URL/$name.txt" -o "$RAW_DIR/$name.txt"
  mihomo convert-ruleset domain yaml "$RAW_DIR/$name.txt" "$OUT_DIR/$name.mrs"
done

echo "===> [2/3] Converting ipcidr rulesets to .mrs (loyalsoldier)..."
for name in "${IPCIDR_RULES[@]}"; do
  echo "  -> Converting $name.txt -> $name.mrs"
  curl -fsSL --retry 3 --retry-delay 2 "$BASE_URL/$name.txt" -o "$RAW_DIR/$name.txt"
  mihomo convert-ruleset ipcidr yaml "$RAW_DIR/$name.txt" "$OUT_DIR/$name.mrs"
done

echo "===> [3/3] Converting custom rulesets to .mrs (custom/<behavior>/*.yaml)..."
shopt -s nullglob
convert_custom() {
  local behavior="$1"
  shift
  local src name
  for src in "$@"; do
    name="$(basename "$src" .yaml)"
    if [[ -e "$OUT_DIR/$name.mrs" || -e "$CUSTOM_OUT_DIR/$name.mrs" ]]; then
      echo "ERROR: custom ruleset '$name' conflicts with another ruleset name." >&2
      exit 1
    fi
    echo "  -> Converting $src -> $name.mrs"
    mihomo convert-ruleset "$behavior" yaml "$src" "$CUSTOM_OUT_DIR/$name.mrs"
  done
}
convert_custom domain "$CUSTOM_DIR"/domain/*.yaml
convert_custom ipcidr "$CUSTOM_DIR"/ipcidr/*.yaml
shopt -u nullglob

echo "===> Conversion completed successfully."
ls -lh "$OUT_DIR" "$CUSTOM_OUT_DIR"
