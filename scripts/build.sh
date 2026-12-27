#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-https://raw.githubusercontent.com/Loyalsoldier/clash-rules/release}"
RAW_DIR="raw/loyalsoldier"
OUT_DIR="out/loyalsoldier"
CUSTOM_DIR="custom"
CUSTOM_OUT_DIR="out/custom"
CUSTOM_MRS_DIR="custom/mrs"
CUSTOM_MRS_ONLY_OUT_DIR="out/mrs-only"
SKIPPED_UPSTREAM_FILE="out/skipped-upstream.txt"
MERGE_DIR="out/merge"

# 每次构建都从空目录开始，避免已删除或改名的规则集残留旧产物
rm -rf "$OUT_DIR" "$CUSTOM_OUT_DIR" "$CUSTOM_MRS_ONLY_OUT_DIR" "$MERGE_DIR"
mkdir -p "$RAW_DIR" "$OUT_DIR" "$CUSTOM_OUT_DIR" "$CUSTOM_MRS_ONLY_OUT_DIR" "$MERGE_DIR"
: > "$SKIPPED_UPSTREAM_FILE"

DOMAIN_RULES=("reject" "icloud" "apple" "google" "proxy" "direct" "private" "gfw" "greatfire" "tld-not-cn")
IPCIDR_RULES=("telegramcidr" "cncidr" "lancidr")

has_payload_entries() {
  grep -qE '^[[:space:]]*-[[:space:]]+' "$1"
}

echo "===> [1/4] Converting domain rulesets to .mrs (loyalsoldier)..."
for name in "${DOMAIN_RULES[@]}"; do
  curl -fsSL --retry 3 --retry-delay 2 "$BASE_URL/$name.txt" -o "$RAW_DIR/$name.txt"
  if ! has_payload_entries "$RAW_DIR/$name.txt"; then
    echo "  -> SKIP $name.txt: upstream payload is empty (keeping last published version)"
    printf '%s\n' "$name" >> "$SKIPPED_UPSTREAM_FILE"
    continue
  fi
  echo "  -> Converting $name.txt -> $name.mrs"
  mihomo convert-ruleset domain yaml "$RAW_DIR/$name.txt" "$OUT_DIR/$name.mrs"
done

echo "===> [2/4] Converting ipcidr rulesets to .mrs (loyalsoldier)..."
for name in "${IPCIDR_RULES[@]}"; do
  curl -fsSL --retry 3 --retry-delay 2 "$BASE_URL/$name.txt" -o "$RAW_DIR/$name.txt"
  if ! has_payload_entries "$RAW_DIR/$name.txt"; then
    echo "  -> SKIP $name.txt: upstream payload is empty (keeping last published version)"
    printf '%s\n' "$name" >> "$SKIPPED_UPSTREAM_FILE"
    continue
  fi
  echo "  -> Converting $name.txt -> $name.mrs"
  mihomo convert-ruleset ipcidr yaml "$RAW_DIR/$name.txt" "$OUT_DIR/$name.mrs"
done

echo "===> [3/4] Converting custom rulesets to .mrs (custom/<behavior>/*.yaml)..."
shopt -s nullglob

upstream_behavior() {
  local name="$1" item
  for item in "${DOMAIN_RULES[@]}"; do
    if [[ "$item" == "$name" ]]; then
      printf 'domain\n'
      return 0
    fi
  done
  for item in "${IPCIDR_RULES[@]}"; do
    if [[ "$item" == "$name" ]]; then
      printf 'ipcidr\n'
      return 0
    fi
  done
  return 0
}

merge_mrs() {
  local behavior="$1" base="$2" extra="$3" output="$4" work_dir="$5"
  mkdir -p "$work_dir"
  mihomo convert-ruleset "$behavior" mrs "$base" "$work_dir/upstream.txt"
  mihomo convert-ruleset "$behavior" mrs "$extra" "$work_dir/custom.txt"
  LC_ALL=C sort -u "$work_dir/upstream.txt" "$work_dir/custom.txt" > "$work_dir/merged.txt"
  if cmp -s "$work_dir/upstream.txt" "$work_dir/merged.txt"; then
    echo "    No new rules after deduplication; keeping upstream MRS unchanged."
    cp -f "$base" "$output"
  else
    mihomo convert-ruleset "$behavior" text "$work_dir/merged.txt" "$output"
  fi
}

convert_custom() {
  local behavior="$1"
  shift
  local src name upstream base
  for src in "$@"; do
    name="$(basename "$src" .yaml)"
    if [[ -e "$CUSTOM_OUT_DIR/$name.mrs" ]]; then
      echo "ERROR: duplicate custom ruleset name '$name'." >&2
      exit 1
    fi
    if ! has_payload_entries "$src"; then
      echo "ERROR: custom ruleset '$src' has an empty payload." >&2
      exit 1
    fi
    upstream="$(upstream_behavior "$name")"
    if [[ -n "$upstream" && "$upstream" != "$behavior" ]]; then
      echo "ERROR: custom $behavior ruleset '$name' conflicts with upstream $upstream ruleset '$name'." >&2
      exit 1
    fi
    echo "  -> Converting $src -> $name.mrs"
    mihomo convert-ruleset "$behavior" yaml "$src" "$CUSTOM_OUT_DIR/$name.mrs"

    if [[ -z "$upstream" ]]; then
      continue
    fi

    # 同名上游规则集：优先使用本次刚编译的 MRS；上游为空被跳过时回退到上次发布的版本
    base="$OUT_DIR/$name.mrs"
    if [[ ! -f "$base" ]]; then
      base="ruleset/mrs/$name.mrs"
    fi
    if [[ ! -f "$base" ]]; then
      echo "  -> WARNING: no upstream or published '$name.mrs' to merge; keeping custom-only '$name'."
      continue
    fi

    echo "  -> Merging '$name' with upstream '$base' (deduplicating)"
    merge_mrs "$behavior" "$base" "$CUSTOM_OUT_DIR/$name.mrs" "$CUSTOM_OUT_DIR/$name.mrs" "$MERGE_DIR/$name"
  done
}
convert_custom domain "$CUSTOM_DIR"/domain/*.yaml
convert_custom ipcidr "$CUSTOM_DIR"/ipcidr/*.yaml

echo "===> [4/4] Importing precompiled custom MRS files (custom/mrs/*.mrs)..."
for src in "$CUSTOM_MRS_DIR"/*.mrs; do
  name="$(basename "$src" .mrs)"
  if [[ -e "$CUSTOM_OUT_DIR/$name.mrs" ]]; then
    echo "ERROR: duplicate custom ruleset name '$name'." >&2
    exit 1
  fi
  upstream="$(upstream_behavior "$name")"
  if [[ -z "$upstream" ]]; then
    echo "  -> Importing $src -> $name.mrs (MRS only, no list)"
    cp -f "$src" "$CUSTOM_MRS_ONLY_OUT_DIR/$name.mrs"
    continue
  fi
  base="$OUT_DIR/$name.mrs"
  if [[ ! -f "$base" ]]; then
    base="ruleset/mrs/$name.mrs"
  fi
  if [[ ! -f "$base" ]]; then
    echo "  -> WARNING: no upstream or published '$name.mrs' to merge; importing custom MRS '$name' as-is."
    cp -f "$src" "$CUSTOM_OUT_DIR/$name.mrs"
    continue
  fi
  echo "  -> Merging custom MRS '$src' with upstream '$base' (deduplicating)"
  merge_mrs "$upstream" "$base" "$src" "$CUSTOM_OUT_DIR/$name.mrs" "$MERGE_DIR/$name"
done
shopt -u nullglob

echo "===> Conversion completed successfully."
ls -lh "$OUT_DIR" "$CUSTOM_OUT_DIR" "$CUSTOM_MRS_ONLY_OUT_DIR"
