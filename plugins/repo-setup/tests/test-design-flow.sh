#!/bin/bash
# Checks that design-flow and the design criteria keep one home per fact: the step ids live in
# references/design-criteria.md (seven of them, per the 0->1 flow), the skill's Parts table names exactly those ids
# in the same order, and every ${CLAUDE_PLUGIN_ROOT}/ path the skill points at exists in the plugin. codebase-doctor
# reads the same file for its design phase (Check 18): it must not restate the criteria either, its plugin paths
# must exist, and every design step it names must be one of the ids.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$ROOT/skills/design-flow/SKILL.md"
DOCTOR="$ROOT/skills/codebase-doctor/SKILL.md"
DOCTOR_REF="$ROOT/skills/codebase-doctor/references/architecture-check.md"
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
# missing_paths <skill>: how many ${CLAUDE_PLUGIN_ROOT}/ paths in it do not exist in the plugin
missing_paths() {
  local missing=0
  for p in $(grep -oE '\$\{CLAUDE_PLUGIN_ROOT\}/[A-Za-z0-9_./-]+' "$1" | sed 's/^\${CLAUDE_PLUGIN_ROOT}\///' | sed 's/[.]$//' | sort -u); do
    [ -e "$ROOT/$p" ] || { echo "  missing: $p" >&2; missing=$((missing + 1)); }
  done
  echo "$missing"
}
row "every \${CLAUDE_PLUGIN_ROOT}/ path in the skill exists" "$(missing_paths "$SKILL")" 0
row "every \${CLAUDE_PLUGIN_ROOT}/ path in codebase-doctor exists" "$(missing_paths "$DOCTOR")" 0
row "codebase-doctor points at the criteria file" "$(grep -c 'CLAUDE_PLUGIN_ROOT}/references/design-criteria.md' "$DOCTOR")" 1
row "codebase-doctor does not restate the done criteria" "$(cat "$DOCTOR" "$DOCTOR_REF" | grep -c 'Done when')" 0
# Step names in codebase-doctor's Check 18 text: "step `<id>`" and "`<id>`" after "belongs to"
unknown=0
for id in $(cat "$DOCTOR" "$DOCTOR_REF" | grep -oE '(step|belongs to) `[a-z]+`' | sed -E 's/.*`([a-z]+)`/\1/' | sort -u); do
  case " $crit_ids " in *" $id "*) ;; *) echo "  unknown step: $id" >&2; unknown=$((unknown + 1));; esac
done
row "every design step codebase-doctor names is an id in the criteria file" "$unknown" 0
