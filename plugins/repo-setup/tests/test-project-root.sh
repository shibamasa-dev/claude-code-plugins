#!/bin/bash
# A repo that holds two independent projects, from #211 (rows 1, 4 and 8 of #200): apps/ledger is in design (a
# manifest, little source, one commit, "Phase: design" in its own CLAUDE.md, its map at design-flow's default place),
# apps/shop is further on (tests, a Dockerfile, a root workflow that runs in its folder, several commits). The names and files are made up for the
# test; they are not a real tree. Rows: the generator and the copied check script work on one project root and
# never pick up the other project's files, the history a project root reads is its own, and the skill texts state
# the project-root rules (design-phase SKIP reason, per-project report folder, map default, linter per language).
# The phase a doctor run reports is skill behaviour, not checked here.
# Usage: bash test-project-root.sh [DIR]   (with DIR, the fixture is built there and kept)
set -u
PLUGIN="$(cd "$(dirname "$0")/.." && pwd)"
GEN="$PLUGIN/skills/codebase-doctor/scripts/architecture_json.py"
DOCTOR="$PLUGIN/skills/codebase-doctor/SKILL.md"
DOCTOR_REF="$PLUGIN/skills/codebase-doctor/references/architecture-check.md"
FLOW="$PLUGIN/skills/design-flow/SKILL.md"
if [ $# -ge 1 ]; then R=$1; mkdir -p "$R"; else R=$(mktemp -d) || exit 1; trap 'rm -rf "$R"' EXIT; fi
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
decl() { python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$1/.claude/architecture.json"; }
commit() { git -C "$R" add -A && git -C "$R" -c user.name=t -c user.email=t@example.invalid commit -qm "$1"; }
map() {  # map <path> <component>...
  local f=$1; shift; mkdir -p "$(dirname "$f")"
  { sed -n '1,/^| `<id>`/p' "$PLUGIN/templates/architecture.md" | sed '$d'
    for c in "$@"; do echo "| \`$c\` | Owns $c |"; done
    sed -n '/^| `<id>`/,$p' "$PLUGIN/templates/architecture.md" | sed '1d'; } > "$f"
}

git -C "$R" init -q
# apps/shop: past design, several commits
mkdir -p "$R/apps/shop/src/shop" "$R/apps/shop/tests" "$R/.github/workflows"
printf '[project]\nname = "shop"\nversion = "0.1.0"\n' > "$R/apps/shop/pyproject.toml"
printf 'def total(items):\n    return sum(items)\n' > "$R/apps/shop/src/shop/cart.py"
commit "shop: cart"
printf 'from shop.cart import total\n\ndef test_total():\n    assert total([1, 2]) == 3\n' > "$R/apps/shop/tests/test_cart.py"
commit "shop: tests"
printf 'FROM python:3.12-slim\nCOPY . /app\n' > "$R/apps/shop/Dockerfile"
printf 'on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    defaults:\n      run:\n        working-directory: apps/shop\n    steps:\n      - uses: actions/checkout@v4\n      - run: python -m pytest\n' > "$R/.github/workflows/shop.yml"
commit "shop: docker and ci"
map "$R/apps/shop/docs/design/architecture.md" cart
commit "shop: map"
# apps/ledger: in design, one commit
mkdir -p "$R/apps/ledger/src"
echo '{"name": "ledger", "private": true}' > "$R/apps/ledger/package.json"
printf '# ledger\n\nBookkeeping app.\n\nPhase: design\n' > "$R/apps/ledger/CLAUDE.md"
: > "$R/apps/ledger/src/index.ts"
map "$R/apps/ledger/docs/design/architecture.md" entries reports
sed -e 's/<component>.<capability>/entries.post/' -e 's/<component id from the architecture map>/entries/' \
    -e 's/<one line>/post an entry/' "$PLUGIN/templates/capabilities.yaml" > "$R/apps/ledger/capabilities.yaml"
mkdir -p "$R/apps/ledger/scripts/architecture"; cp "$PLUGIN/templates/check-architecture.py" "$R/apps/ledger/scripts/architecture/"
commit "ledger: start the design"

L="$R/apps/ledger"; S="$R/apps/shop"
row "ledger: the history its root reads is its own (1 commit of 5)" \
  "$(git -C "$R" log --oneline -- apps/ledger | wc -l | tr -d ' ')/$(git -C "$R" log --oneline | wc -l | tr -d ' ')" 1/5
row "ledger: generator run on its root writes" "$(python3 "$GEN" --root "$L" | head -1)" written
row "ledger: declares its own map, ledger and check script only" "$(decl "$L")" \
  '{"checkScript": "scripts/architecture/check-architecture.py", "ledgers": ["capabilities.yaml"], "map": "docs/design/architecture.md"}'
row "ledger: the map is not directly under a docs/ folder" \
  "$(python3 -c 'import json,sys,pathlib; print(pathlib.PurePosixPath(json.load(open(sys.argv[1]))["map"]).parent.name)' "$L/.claude/architecture.json")" design
row "nothing is written at the repo root" "$([ -e "$R/.claude/architecture.json" ] && echo yes || echo no)" no
(cd "$R" && python3 apps/ledger/scripts/architecture/check-architecture.py --root apps/ledger >/dev/null 2>&1); rc=$?
row "ledger: the copied script passes when run from the repo root on the project root" "$rc" 0
row "shop: generator declares only its own map" "$(python3 "$GEN" --root "$S" >/dev/null; decl "$S")" '{"map": "docs/design/architecture.md"}'

# The skill texts carry the project-root rules
row "doctor: checks 2-5 are SKIP in design, with the stated reason" \
  "$(grep -c 'rate checks 2–5 `\[SKIP\]` with the reason "prototype code; checked from `build` on"' "$DOCTOR")" 1
row "doctor: no fix proposal for out-of-set checks in design" "$(grep -c 'one line with its rating and no fix proposal' "$DOCTOR")" 1
row "doctor: a project's history is read with git log on its root" "$(grep -c 'git log -- <project root>' "$DOCTOR")" 1
row "doctor: a subfolder project's reports go to their own folder" "$(grep -c 'doctor/<project path>/' "$DOCTOR")" 1
row "doctor: the generator runs on the project root" "$(grep -c "architecture_json.py' --root <project root>" "$DOCTOR")" 1
row "doctor: no single root linter config for projects in different languages" \
  "$(grep -c 'Projects in different languages are not one workspace' "$DOCTOR_REF")/$(grep -c 'In a monorepo, one config at the root' "$DOCTOR_REF")" 1/0
row "design-flow: reads this project's reports" "$(grep -c 'doctor/<project path>/' "$FLOW")" 1
row "design-flow: the default map is docs/design/architecture.md" "$(grep -c 'With no map yet, they go to `docs/design/architecture.md`' "$FLOW")" 1
