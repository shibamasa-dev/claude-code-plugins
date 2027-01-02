#!/bin/bash
# Runs codebase-doctor's scripts/architecture_json.py on a single-package repo and a monorepo built in a temp dir,
# then the copied check script on what it wrote. Expected declarations come from #175 Q3 / #178: locations only
# (map, ledgers, copied check script), taken from where the files are and updated when they move; never a package
# list. Single package: the map in docs/ and a root capabilities.yaml. Monorepo: one root map, a ledger only in the
# package that has one. The map and ledgers start from part 1's templates. Japanese map: from #200 rows 2 and 3, a
# map whose headings are in Japanese is found (and its Components table read by the copied script), and a
# non-ASCII path is written as UTF-8, not as \u escapes; the headings are the issue's examples, not a real map.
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

# Japanese map in a non-ASCII folder
J="$TMP/ja"; mkdir -p "$J/docs/設計" "$J/.github/scripts"; git -C "$J" init -q; echo '{"name": "x"}' > "$J/package.json"
cat > "$J/docs/設計/architecture.md" <<'MD'
# アーキテクチャ

## 目的

チームのメモを共有する。

## コンポーネントと責務

| コンポーネント | 責務 |
|---|---|
| `notes` | メモを保存する |
| `auth` | ログインを扱う |

## 境界

`notes` は `auth` だけを呼ぶ。
MD
ledger "$J/capabilities.yaml" notes create
cp "$CHECK" "$J/.github/scripts/check-architecture.py"
gen "$J" >/dev/null
row "japanese headings: the map is found" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8")).get("map") == "docs/設計/architecture.md")' "$J/.claude/architecture.json")" True
row "non-ascii path: written as UTF-8 text" "$(grep -c 'docs/設計/architecture.md' "$J/.claude/architecture.json")" 1
row "non-ascii path: no \\u escapes in the file" "$(grep -c '\\u' "$J/.claude/architecture.json")" 0
row "non-ascii path: a second run changes nothing" "$(gen "$J" | head -1)" unchanged
row "chained: the copied script reads the Japanese Components table" "$(python3 "$J/.github/scripts/check-architecture.py" --root "$J" >/dev/null; echo $?)" 0
ledger "$J/capabilities.yaml" billing create
row "chained: a ledger component missing from the Japanese table still fails refs" "$(python3 "$J/.github/scripts/check-architecture.py" --root "$J" | grep -c '^FAIL refs:')" 1
I="$TMP/indent"; mkdir -p "$I"; git -C "$I" init -q; printf '# Map\n\n  ## Components\n\n  ## Boundaries\n' > "$I/map.md"
row "a map whose headings are indented (up to 3 spaces, still headings) is found" "$(python3 "$GEN" --root "$I" --dry-run | grep -c '"map": "map.md"')" 1
printf '# メモ\n\n## コンポーネント\n\n下を参照\n' > "$J/README.md"
row "japanese headings: a file with only the components heading is not a map" "$(cd "$J" && rm docs/設計/architecture.md && rm .claude/architecture.json && python3 "$GEN" --root . --dry-run | grep -c '"map"')" 0

# Past design (source in place), adopted without a declaration: the doctor looks with --dry-run, then proposes the command
A="$TMP/adopted"; mkdir -p "$A/src"; git -C "$A" init -q; echo '{"name": "x"}' > "$A/package.json"; echo 'export const x = 1;' > "$A/src/index.js"
map "$A/docs/architecture.md" notes auth; ledger "$A/capabilities.yaml" notes create
dry=$(python3 "$GEN" --root "$A" --dry-run)
row "past design: --dry-run shows the map and the ledger" "$(grep -cE '"map": "docs/architecture.md"|^    "capabilities.yaml"$' <<<"$dry")" 2
row "past design: --dry-run leaves the file missing" "$([ -e "$A/.claude/architecture.json" ] && echo written || echo none)" none
gen "$A" >/dev/null
row "past design: the same command without --dry-run writes what it showed" "$(cat "$A/.claude/architecture.json")" "$(tail -n +2 <<<"$dry")"
sed -i.orig 's/^## Components/## Modules/' "$A/docs/architecture.md"; rm "$A/docs/architecture.md.orig" "$A/.claude/architecture.json"
row "past design: a map without the headings is not shown, the ledger is" "$(python3 "$GEN" --root "$A" --dry-run | grep -oE '"(map|ledgers)"')" '"ledgers"'

# Nothing yet
E="$TMP/empty"; mkdir -p "$E"; git -C "$E" init -q; echo '{"name": "x"}' > "$E/package.json"
gen "$E" >/dev/null
row "a repo with no design files yet gets an empty declaration" "$(decl "$E")" "{}"
row "--dry-run writes nothing" "$(rm "$E/.claude/architecture.json"; python3 "$GEN" --root "$E" --dry-run >/dev/null; [ -e "$E/.claude/architecture.json" ] && echo written || echo none)" none
