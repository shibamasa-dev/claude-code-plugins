#!/bin/bash
# Checks that codebase-doctor's verification layers keep one home: the seven layers and what each guarantees live in
# references/verification-layers.md, every check heading in SKILL.md carries a layer tag, the phase table's Layers
# column names only those layers, and SKILL.md points at the reference without restating the guarantees.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOCTOR="$ROOT/skills/codebase-doctor/SKILL.md"
LAYERS="$ROOT/skills/codebase-doctor/references/verification-layers.md"
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
layer_rows=$(grep -E '^\| [0-9]+\. ' "$LAYERS")
row "the reference has seven layer rows, numbered 1-7" "$(echo "$layer_rows" | sed -E 's/^\| ([0-9]+)\..*/\1/' | tr '\n' ' ')" "1 2 3 4 5 6 7 "
# Check headings: "#### <n>. <name> [L<n>]" or "[L<n>, L<n>]"
untagged=$(grep -E '^#### [0-9]+b?\. ' "$DOCTOR" | grep -cvE ' \[L[1-7](, L[1-7])*\]$')
row "every check heading carries a layer tag of 1-7" "$untagged" 0
row "there are check headings to tag" "$( [ "$(grep -cE '^#### [0-9]+b?\. ' "$DOCTOR")" -gt 0 ] && echo yes || echo no)" yes
# Phase table: the last cell of each phase row is the Layers column
bad_cells=0
phases=$(grep -E '^\| `[a-z]+` \|' "$DOCTOR" | head -n 5)
while IFS= read -r line; do
  cell=$(echo "$line" | awk -F'|' '{print $(NF-1)}' | tr -d ' ')
  echo "$cell" | grep -qE '^[1-7](,[1-7])*$' || { echo "  bad Layers cell: $cell" >&2; bad_cells=$((bad_cells + 1)); }
done <<< "$phases"
row "each phase row's Layers cell names only layers 1-7" "$bad_cells" 0
row "the phase table has the five phases" "$(echo "$phases" | sed -E 's/^\| `([a-z]+)`.*/\1/' | tr '\n' ' ')" "setup design build test release "
row "codebase-doctor points at the layer reference" "$( [ "$(grep -c 'references/verification-layers.md' "$DOCTOR")" -ge 1 ] && echo yes || echo no)" yes
# The Guarantees cells must not be copied into SKILL.md
restated=0
while IFS= read -r g; do
  grep -qF "$g" "$DOCTOR" && { echo "  restated: $g" >&2; restated=$((restated + 1)); }
done <<< "$(echo "$layer_rows" | awk -F'|' '{gsub(/^ +| +$/, "", $3); print $3}')"
row "codebase-doctor does not restate what a layer guarantees" "$restated" 0
