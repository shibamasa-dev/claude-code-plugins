#!/bin/bash
# Runs codebase-doctor's scripts/boundaries.py on the layered repository of the module map's tests (fixture.py): one
# component, core, with four children and a boundaries table that states what the dependency rules allow. From #239,
# each kind of disagreement is made by one change, and agreement is reported when there is none. The expected lines
# are read off the rules in fixture.py.
set -u
PLUGIN="$(cd "$(dirname "$0")/.." && pwd)"
TOOL="$PLUGIN/skills/codebase-doctor/scripts/boundaries.py"
MM="$PLUGIN/tests/module-map"
TMP=$(mktemp -d) || exit 1; trap 'rm -rf "$TMP"' EXIT
LINTER=$(cd "$MM" && python3 -B -c 'import fixture; fixture.install_linter(); print(fixture.LINTER)') || exit 1
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
# repo <name> <change>: the layered repository with one change; prints its folder
repo() {
  local d="$TMP/$1"
  python3 -B - "$MM" "$d" "$2" <<'EOF'
import json, os, sys
sys.path.insert(0, sys.argv[1])
from fixture import FLAT_MAP, LAYERED
d, change = sys.argv[2], sys.argv[3]
files = dict(LAYERED)
rules = json.loads(files["srv/.dependency-cruiser.json"])
if change == "flat":
    files["docs/design/architecture.md"] = FLAT_MAP
elif change == "domain-may-use-app":
    files["docs/design/architecture.md"] = files["docs/design/architecture.md"].replace("| `core/domain` | nothing |", "| `core/domain` | `core/app` |")
elif change == "adapters-may-use-main":
    rules["forbidden"] = [r for r in rules["forbidden"] if r["name"] != "adapters-not-main"]
elif change == "init-rules":  # two rules as `depcruise --init` writes them (its init-config/config-template.mjs)
    files["srv/core/types.d.ts"] = "export type Id = string;\n"
    rules["forbidden"] += [
        {"name": "no-orphans", "severity": "warn", "to": {},
         "from": {"orphan": True, "pathNot": ["(^|/)[.][^/]+[.](?:js|cjs|mjs|ts|cts|mts|json)$", "[.]d[.]ts$",
                                              "(^|/)tsconfig[.]json$", "(^|/)(?:babel|webpack)[.]config[.](?:js|cjs|mjs|ts|cts|mts|json)$"]}},
        {"name": "not-to-dev-dep", "severity": "error",
         "from": {"path": "^(core)", "pathNot": "[.](?:spec|test)[.](?:js|mjs|cjs|jsx|ts|mts|cts|tsx)$"},
         "to": {"dependencyTypes": ["npm-dev"], "dependencyTypesNot": ["type-only"], "pathNot": ["node_modules/@types/"]}}]
elif change == "nested":  # a rule draws core/adapters/db inside the child core/adapters, a third level (#242)
    files["srv/core/adapters/db/pg.ts"] = "export const pg = 1;\n"
    rules["forbidden"].append({"name": "db-not-app", "severity": "error", "from": {"path": "^core/adapters/db/"}, "to": {"path": "^core/app/"}})
elif change == "prose":
    text = files["docs/design/architecture.md"]
    files["docs/design/architecture.md"] = text[:text.index("| Component | May use |")] + "`core/app` uses `core/domain`.\n"
files["srv/.dependency-cruiser.json"] = json.dumps(rules)
for path, text in files.items():
    os.makedirs(os.path.dirname(os.path.join(d, path)), exist_ok=True)
    with open(os.path.join(d, path), "w", encoding="utf-8") as f:
        f.write(text)
EOF
  git -C "$d" init -q && ln -s "$LINTER/node_modules" "$d/srv/node_modules" && echo "$d"
}
check() { python3 "$TOOL" --root "$1/srv" --map "$1/docs/design/architecture.md"; }

d=$(repo agree none); out=$(check "$d"); rc=$?
row "map and rules agree: exit 0" "$rc" 0
row "map and rules agree: said so" "$(echo "$out" | grep -c '^agree:')" 1

d=$(repo finer flat); out=$(check "$d"); rc=$?
row "rules finer than the map: exit 1" "$rc" 1
row "rules finer than the map: the units named" "$(echo "$out" | grep '^rules-finer:' | sed 's/.*name: //')" "core/adapters, core/app, core/domain, core/main"
row "rules finer than the map: a row for each child" "$(echo "$out" | grep -c '(what it owns, inside core) |$')" 4
row "rules finer than the map: the boundaries rows as the rules have them" \
  "$(echo "$out" | grep -F '| `core/main` | `core/adapters`, `core/app`, `core/domain` |' | sed 's/^ *//')" '| `core/main` | `core/adapters`, `core/app`, `core/domain` |'
row "rules finer than the map: the parent's own file is no unit" "$(echo "$out" | grep -c 'limits')" 0
row "rules finer than the map: directions not compared without a table" "$(echo "$out" | grep -c '^note: directions not compared')" 1

d=$(repo allows domain-may-use-app); out=$(check "$d"); rc=$?
row "map allows what a rule forbids: exit 1" "$rc" 1
row "map allows what a rule forbids: the one direction and the rule" "$(echo "$out" | grep -E '^(map-allows|rules-allow|rules-finer):')" \
  "map-allows: core/domain -> core/app: the map allows it, rule domain-is-pure forbids it"

d=$(repo allow adapters-may-use-main); out=$(check "$d"); rc=$?
row "rules allow what the map does not state: exit 1" "$rc" 1
row "rules allow what the map does not state: the one direction" "$(echo "$out" | grep -E '^(map-allows|rules-allow|rules-finer):')" \
  "rules-allow: core/adapters -> core/main: the rules allow it, the map does not state it"

d=$(repo nested nested); out=$(check "$d"); rc=$?
row "a rule unit inside a child: exit 1" "$rc" 1
row "a rule unit inside a child: the third level and the two ways out" "$(echo "$out" | grep -E '^(map-allows|rules-allow|rules-finer):')" \
  "rules-finer: the rules that start from core/adapters/db tell it apart inside core/adapters, a third level the map cannot name (it nests two): widen those rules to start from core/adapters, or move core/adapters/db up to be a child of core of its own"

d=$(repo prose prose); out=$(check "$d"); rc=$?
row "boundaries in prose only: exit 0" "$rc" 0
row "boundaries in prose only: directions not compared" "$(echo "$out" | grep -c '^note: directions not compared')" 1

d=$(repo empty none)
python3 - "$d/docs/design/architecture.md" <<'PY'
import sys
p = sys.argv[1]; text = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(text[:text.index("| Component | May use |")] + "| Component | May use |\n|---|---|\n")
PY
out=$(check "$d")
row "an empty boundaries table: no child may use another, so the directions the rules allow are reported" "$(echo "$out" | grep -c '^rules-allow:')" 6
d=$(repo relative none); out=$(cd "$d" && python3 "$TOOL" --root srv --map docs/design/architecture.md); rc=$?
row "a relative root: compared, exit 0" "$rc" 0

d=$(repo init init-rules); out=$(check "$d"); rc=$?
row "rules from depcruise --init that set tests and type declarations apart: still agree, exit 0" "$rc" 0
