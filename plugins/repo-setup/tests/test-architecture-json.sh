#!/bin/bash
# Runs codebase-doctor's scripts/architecture_json.py on a single-package repo and a monorepo built in a temp dir,
# then the copied check script on what it wrote. Expected declarations come from #175 Q3 / #178: locations only
# (map, ledgers, copied check script), taken from where the files are and updated when they move; never a package
# list. Single package: the map in docs/ and a root capabilities.yaml. Monorepo: one root map, a ledger only in the
# package that has one. The map and ledgers start from part 1's templates.
set -u
PLUGIN="$(cd "$(dirname "$0")/.." && pwd)"
GEN="$PLUGIN/skills/codebase-doctor/scripts/architecture_json.py"
CHECK="$PLUGIN/templates/check-architecture.py"
TMP=$(mktemp -d) || exit 1; trap 'rm -rf "$TMP"' EXIT
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
# decl <repo>: the written declaration on one line, keys sorted
decl() { python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$1/.claude/architecture.json"; }
gen() { python3 "$GEN" --root "$1"; }
# map <path> <component>...: the map template with its Components rows filled in
map() {
  local f=$1; shift; mkdir -p "$(dirname "$f")"
  { sed -n '1,/^| `<id>`/p' "$PLUGIN/templates/architecture.md" | sed '$d'
    for c in "$@"; do echo "| \`$c\` | Owns $c |"; done
    sed -n '/^| `<id>`/,$p' "$PLUGIN/templates/architecture.md" | sed '1d'; } > "$f"
}
# ledger <path> <component> <capability>: the ledger template with one entry filled in
ledger() {
  mkdir -p "$(dirname "$1")"
  sed -e "s/<component>.<capability>/$2.$3/" -e "s/<component id from the architecture map>/$2/" \
      -e "s/<one line>/$3 for the team/" "$PLUGIN/templates/capabilities.yaml" > "$1"
}

# Single package
S="$TMP/single"; mkdir -p "$S/src"; git -C "$S" init -q
echo '{"name": "team-notes", "private": true}' > "$S/package.json"; : > "$S/src/index.ts"
printf '# team-notes\n\n## Components\n\nsee docs\n' > "$S/README.md"   # one of the two map headings only: not a map
map "$S/docs/architecture.md" notes auth
ledger "$S/capabilities.yaml" notes create
row "single package: first run writes" "$(gen "$S" | head -1)" written
row "single package: map in docs/, ledger at the root" "$(decl "$S")" '{"ledgers": ["capabilities.yaml"], "map": "docs/architecture.md"}'
before=$(cat "$S/.claude/architecture.json")
row "single package: a second run changes nothing" "$(gen "$S" | head -1)" unchanged
row "single package: the file is byte-identical after the second run" "$([ "$before" = "$(cat "$S/.claude/architecture.json")" ] && echo same)" same
mkdir -p "$S/.github/scripts"; cp "$CHECK" "$S/.github/scripts/check-architecture.py"
gen "$S" > "$TMP/out"
row "single package: the copied check script is found by its stamp" "$(decl "$S")" '{"checkScript": ".github/scripts/check-architecture.py", "ledgers": ["capabilities.yaml"], "map": "docs/architecture.md"}'
row "single package: a copy of the current template is reported current" "$(grep -c ': current$' "$TMP/out")" 1
row "chained: the copied script passes on what the generator declared" "$(python3 "$S/.github/scripts/check-architecture.py" --root "$S" >/dev/null; echo $?)" 0
mkdir -p "$S/docs/design"; git -C "$S" mv -f docs/architecture.md docs/design/architecture.md 2>/dev/null || mv "$S/docs/architecture.md" "$S/docs/design/architecture.md"
row "single package: a moved map is followed" "$(gen "$S" >/dev/null; python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["map"])' "$S/.claude/architecture.json")" docs/design/architecture.md
sed -i.orig 's/template version: [0-9]*/template version: 0/' "$S/.github/scripts/check-architecture.py"; rm "$S/.github/scripts/check-architecture.py.orig"
row "single package: an older copy is reported older" "$(gen "$S" | grep -c ': older$')" 1

# Monorepo
M="$TMP/mono"; mkdir -p "$M/packages/api/src" "$M/packages/web/src"; git -C "$M" init -q
printf 'packages:\n  - "packages/*"\n' > "$M/pnpm-workspace.yaml"
echo '{"name": "api"}' > "$M/packages/api/package.json"; echo '{"name": "web"}' > "$M/packages/web/package.json"
map "$M/docs/architecture.md" api web
ledger "$M/packages/api/capabilities.yaml" api notes.create
mkdir -p "$M/node_modules/some-dep"; cp "$M/packages/api/capabilities.yaml" "$M/node_modules/some-dep/"
echo node_modules/ > "$M/.gitignore"
gen "$M" >/dev/null
row "monorepo: root map, ledger only in the package that has one" "$(decl "$M")" '{"ledgers": ["packages/api/capabilities.yaml"], "map": "docs/architecture.md"}'
row "monorepo: no package list (packages/web appears nowhere)" "$(grep -c 'packages/web' "$M/.claude/architecture.json")" 0
row "monorepo: no key beyond map, ledgers, checkScript" "$(python3 -c 'import json,sys; print(sorted(set(json.load(open(sys.argv[1]))) - {"map","ledgers","checkScript"}))' "$M/.claude/architecture.json")" "[]"
mkdir -p "$M/.github/scripts"; cp "$CHECK" "$M/.github/scripts/check-architecture.py"; gen "$M" >/dev/null
row "chained: the copied script passes on the monorepo declaration" "$(python3 "$M/.github/scripts/check-architecture.py" --root "$M" >/dev/null; echo $?)" 0

# Nothing yet
E="$TMP/empty"; mkdir -p "$E"; git -C "$E" init -q; echo '{"name": "x"}' > "$E/package.json"
gen "$E" >/dev/null
row "a repo with no design files yet gets an empty declaration" "$(decl "$E")" "{}"
row "--dry-run writes nothing" "$(rm "$E/.claude/architecture.json"; python3 "$GEN" --root "$E" --dry-run >/dev/null; [ -e "$E/.claude/architecture.json" ] && echo written || echo none)" none
