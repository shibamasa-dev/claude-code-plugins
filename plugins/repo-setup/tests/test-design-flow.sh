#!/bin/bash
# Checks that design-flow and the design criteria keep one home per fact: the step ids live in
# references/design-criteria.md (seven of them, per the 0->1 flow), the skill's Parts table names exactly those ids
# in the same order, and every ${CLAUDE_PLUGIN_ROOT}/ path the skill points at exists in the plugin.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$ROOT/skills/design-flow/SKILL.md"
CRIT="$ROOT/references/design-criteria.md"
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
# Step ids: the first backticked cell of each table row
ids() { grep -E '^\| `[a-z]+` \|' "$1" | sed -E 's/^\| `([a-z]+)`.*/\1/' | tr '\n' ' '; }
crit_ids=$(ids "$CRIT"); skill_ids=$(ids "$SKILL")
row "criteria file has seven step ids" "$(echo $crit_ids | wc -w | tr -d ' ')" 7
row "skill's Parts table names the same ids in the same order" "$skill_ids" "$crit_ids"
row "skill does not restate the done criteria" "$(grep -c 'Done when' "$SKILL")" 0
missing=0
for p in $(grep -oE '\$\{CLAUDE_PLUGIN_ROOT\}/[A-Za-z0-9_./-]+' "$SKILL" | sed 's/^\${CLAUDE_PLUGIN_ROOT}\///' | sort -u); do
  [ -e "$ROOT/$p" ] || { echo "  missing: $p"; missing=$((missing + 1)); }
done
row "every \${CLAUDE_PLUGIN_ROOT}/ path in the skill exists" "$missing" 0
