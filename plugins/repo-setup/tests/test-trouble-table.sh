#!/bin/bash
# Checks that the trouble table and the test policy keep one home each: verification-skill-builder's
# references/trouble-table.md holds the table's location and a template with no rows, codebase-doctor (Check 17b)
# points there without naming the path itself, and the test policy's path lives only in testcase-generator's layout
# (testing plugin), which codebase-doctor's Check 6 points at.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOCTOR="$ROOT/skills/codebase-doctor/SKILL.md"
VSB="$ROOT/skills/verification-skill-builder/SKILL.md"
REF="$ROOT/skills/verification-skill-builder/references/trouble-table.md"
LAYOUT="$ROOT/../testing/skills/testcase-generator/references/perspectives-common.md"
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
yn() { if "$@"; then echo yes; else echo no; fi; }

# The template: the fenced block in the reference has the header row, the separator and nothing after them
table=$(awk '/^```markdown/{f=1; next} /^```/{f=0} f' "$REF" | grep -E '^\|')
row "the template has a header row with the four columns" "$(echo "$table" | head -n 1 | awk -F'|' '{print NF - 2}')" 4
row "the template has no data rows (header and separator only)" "$(echo "$table" | wc -l | tr -d ' ')" 2
location=$(grep -oE '`docs/[A-Za-z0-9_./-]+\.md`' "$REF" | head -n 1 | tr -d '`')
row "the reference names the table's location" "$(yn [ -n "$location" ])" yes
row "verification-skill-builder points at the reference" "$(yn grep -q 'references/trouble-table.md' "$VSB")" yes
row "verification-skill-builder says why the template has no rows" "$(yn grep -q 'a guessed row reads as' "$VSB")" yes

# codebase-doctor: Check 17b reads the location from the reference and never names it
row "codebase-doctor has a Check 17b heading" "$(yn grep -qE '^#### 17b\. ' "$DOCTOR")" yes
row "codebase-doctor points at the reference" "$(yn grep -q 'references/trouble-table.md' "$DOCTOR")" yes
row "codebase-doctor does not name the table's path" "$(grep -cF "$location" "$DOCTOR")" 0
phase_has() { grep -E "^\| \`$1\` \|" "$DOCTOR" | awk -F'|' '{print $4}' | grep -qE '(^|[ ,])17b([ ,]|$)'; }
row "17b is weighted in test" "$(yn phase_has test)" yes
row "17b is weighted in release" "$(yn phase_has release)" yes

# The test policy: its path is in testcase-generator's layout only
# The layout is in the testing plugin; an installed copy of this plugin has no sibling to read
if [ -f "$LAYOUT" ]; then
  row "testcase-generator's layout names test-policy.md" "$(yn grep -q 'knowledge/test-policy.md' "$LAYOUT")" yes
else
  echo "  testcase-generator's layout: not checked (the testing plugin is not next to this one)"
fi
row "codebase-doctor does not name the policy's path" "$(grep -c 'test-policy.md' "$DOCTOR")" 0
row "codebase-doctor's Check 6 points at the layout" "$(yn grep -q 'perspectives-common.md' "$DOCTOR")" yes
