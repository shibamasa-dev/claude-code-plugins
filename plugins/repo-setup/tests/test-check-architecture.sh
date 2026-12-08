#!/bin/bash
# Runs templates/check-architecture.py on small repos in a temp dir: a pass case and a fail case for each check
# (paths, ids, refs, map-size), plus the exit code for an unreadable declaration or ledger. Expected results come
# from #175 / #178 (ledger ids unique, ledger references exist, declared paths exist, the map stays short) and the
# script's docstring; the map and ledger are filled-in copies of part 1's templates (templates/architecture.md and
# templates/capabilities.yaml), an API for team notes.
set -u
PLUGIN="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$PLUGIN/templates/check-architecture.py"
TMP=$(mktemp -d) || exit 1; trap 'rm -rf "$TMP"' EXIT
row() {  # row <description> <got> <want>
  if [ "$2" = "$3" ]; then printf '  %s -> ok (expect ok)\n' "$1"; else printf '  %s [got: %s, want: %s] -> bad (expect ok)\n' "$1" "$2" "$3"; fi
}
# repo <dir>: a single-package repo whose declaration, map and ledger all hold
repo() {
  mkdir -p "$1/.claude" "$1/docs" "$1/tests"
  cat > "$1/docs/architecture.md" <<'MD'
# Architecture

## Purpose

An API where a small team keeps shared notes. Use case and success criteria: the architecture goal issue.

## Components

| Component | Responsibility |
|---|---|
| `notes` | Owns notes: create, edit, list, search |
| `auth` | Owns sessions and who may read which note |

## Boundaries

`notes` calls `auth` to check access; `auth` never calls `notes`. The note schema is generated from `src/notes/schema.ts`.

## Representative flow

```mermaid
sequenceDiagram
  Client->>notes: POST /notes
  notes->>auth: may write?
  alt denied
    auth-->>notes: no
    notes-->>Client: 403
  else allowed
    notes-->>Client: 201
  end
```
MD
  cat > "$1/capabilities.yaml" <<'YAML'
# Capability ledger: one entry per thing the system can do. Looked up by grep, never loaded into context.
- id: notes.create   # unique, stable
  purpose: Store a new note for the team
  aliases: [add a note, write a note, "post: new note"]
  component: notes
  tests: [tests/notes_create.test.ts]
- id: notes.search
  purpose: Find notes by words in the title or body
  aliases:
    - search notes
    - find a note
  component: notes
  tests:
    - tests/notes_search.test.ts::finds by title
- id: auth.login
  purpose: Start a session
  aliases: []
  component: auth
  tests: [login works]
YAML
  : > "$1/tests/notes_create.test.ts"; : > "$1/tests/notes_search.test.ts"
  printf '{\n  "map": "docs/architecture.md",\n  "ledgers": [\n    "capabilities.yaml"\n  ]\n}\n' > "$1/.claude/architecture.json"
}
# run <dir> [args...]: "<exit code> <FAIL lines joined by |>"
run() {
  local d=$1; shift
  out=$(python3 "$CHECK" --root "$d" "$@" 2>&1); rc=$?
  echo "$rc $(printf '%s\n' "$out" | grep '^FAIL' | sed 's/^FAIL //' | cut -d: -f1 | sort -u | tr '\n' '|')"
}

repo "$TMP/ok"
row "a repo whose map and ledger hold passes (a test id without a / is not checked as a path)" "$(run "$TMP/ok")" "0 "

# paths
repo "$TMP/paths"; rm "$TMP/paths/capabilities.yaml"
row "paths: a declared ledger that is gone fails" "$(run "$TMP/paths")" "1 paths|"
repo "$TMP/paths2"; printf '{"map": "docs/architecture.md", "checkScript": ".github/scripts/check-architecture.py"}\n' > "$TMP/paths2/.claude/architecture.json"
row "paths: a declared check script that is gone fails" "$(run "$TMP/paths2")" "1 paths|"
mkdir -p "$TMP/paths2/.github/scripts"; cp "$CHECK" "$TMP/paths2/.github/scripts/check-architecture.py"
row "paths: the same declaration passes once the script is there" "$(run "$TMP/paths2")" "0 "

# ids
repo "$TMP/ids"; printf -- '- id: notes.create\n  purpose: Same id again\n  component: notes\n' >> "$TMP/ids/capabilities.yaml"
row "ids: a duplicate id in one ledger fails" "$(run "$TMP/ids")" "1 ids|"
repo "$TMP/ids2"; mkdir -p "$TMP/ids2/packages/api"
printf -- '- id: notes.create\n  purpose: Same id, other ledger\n  component: notes\n' > "$TMP/ids2/packages/api/capabilities.yaml"
printf '{"map": "docs/architecture.md", "ledgers": ["capabilities.yaml", "packages/api/capabilities.yaml"]}\n' > "$TMP/ids2/.claude/architecture.json"
row "ids: a duplicate id across two ledgers fails" "$(run "$TMP/ids2")" "1 ids|"
sed -i.orig 's/notes.create/notes.archive/' "$TMP/ids2/packages/api/capabilities.yaml"
row "ids: unique ids across two ledgers pass" "$(run "$TMP/ids2")" "0 "
repo "$TMP/ids3"; printf -- '- purpose: No id\n  component: notes\n' >> "$TMP/ids3/capabilities.yaml"
row "ids: an entry without an id fails" "$(run "$TMP/ids3")" "1 ids|"

# refs
repo "$TMP/refs"; sed -i.orig 's/component: auth/component: sessions/' "$TMP/refs/capabilities.yaml"
row "refs: a component not in the map's Components table fails" "$(run "$TMP/refs")" "1 refs|"
repo "$TMP/refs2"; rm "$TMP/refs2/tests/notes_search.test.ts"
row "refs: a test path that does not exist fails (the part before ::)" "$(run "$TMP/refs2")" "1 refs|"
repo "$TMP/refs3"; printf '{"ledgers": ["capabilities.yaml"]}\n' > "$TMP/refs3/.claude/architecture.json"
row "refs: a ledger with no map declared fails" "$(run "$TMP/refs3")" "1 refs|"

repo "$TMP/refs4"; mkdir -p "$TMP/refs4/tests"; : > "$TMP/refs4/tests/test_notes.py"
printf -- '- id: notes.edit\n  purpose: Edit a note\n  component: notes\n  tests: ["tests/test_notes.py::test_edit[a,b]", tests/notes_create.test.ts]\n' >> "$TMP/refs4/capabilities.yaml"
row "refs: a quoted test id with a comma stays one entry and passes" "$(run "$TMP/refs4")" "0 "

repo "$TMP/refs5"; printf -- '- id: notes.list\n  purpose: List notes\n  component: notes\n  tests: [./notes_list.test.ts]\n' >> "$TMP/refs5/capabilities.yaml"
row "refs: a root-level test written as ./file that does not exist fails" "$(run "$TMP/refs5")" "1 refs|"
: > "$TMP/refs5/notes_list.test.ts"
row "refs: the same ./file passes once it exists" "$(run "$TMP/refs5")" "0 "
repo "$TMP/refs6"; mkdir -p "$TMP/refs6/packages/api/tests"; : > "$TMP/refs6/packages/api/tests/notes_archive.test.ts"
printf -- '- id: notes.archive\n  purpose: Archive a note\n  component: notes\n  tests: [tests/notes_archive.test.ts]\n' > "$TMP/refs6/packages/api/capabilities.yaml"
printf '{"map": "docs/architecture.md", "ledgers": ["capabilities.yaml", "packages/api/capabilities.yaml"]}\n' > "$TMP/refs6/.claude/architecture.json"
row "refs: a package ledger's test path resolves from the ledger's folder" "$(run "$TMP/refs6")" "0 "
rm "$TMP/refs6/packages/api/tests/notes_archive.test.ts"
row "refs: and fails when that package file is gone" "$(run "$TMP/refs6")" "1 refs|"

# map-size
repo "$TMP/size"; for i in $(seq 1 150); do echo "- line $i" >> "$TMP/size/docs/architecture.md"; done
row "map-size: a map over 150 lines fails" "$(run "$TMP/size")" "1 map-size|"
row "map-size: --map-max-lines raises the limit" "$(run "$TMP/size" --map-max-lines 250)" "0 "
row "map-size: the filled template map fits even a 40-line limit" "$(run "$TMP/ok" --map-max-lines 40)" "0 "

# a block list at the same indent as its key is valid YAML
repo "$TMP/seq"; printf -- '- id: notes.share\n  purpose: Share a note\n  component: notes\n  tests:\n  - tests/notes_create.test.ts\n  aliases:\n  - send a note\n' >> "$TMP/seq/capabilities.yaml"
row "a block list at its key's indent is read" "$(run "$TMP/seq")" "0 "

# an apostrophe inside a plain value is not a quote (YAML quotes only open a value)
repo "$TMP/apos"; printf -- "- id: notes.pin\n  purpose: Pin a user's note   # top of the list\n  aliases: [user's notes]   # words requests use\n  component: notes\n" >> "$TMP/apos/capabilities.yaml"
row "an apostrophe in a plain value, with a trailing comment, is read" "$(run "$TMP/apos")" "0 "

# unreadable input exits 2 instead of passing
mkdir -p "$TMP/none"
row "no .claude/architecture.json exits 2" "$(run "$TMP/none" | cut -d' ' -f1)" 2
repo "$TMP/bad"; printf 'notes:\n  - create\n' > "$TMP/bad/capabilities.yaml"
row "a ledger that is not a list of entries exits 2" "$(run "$TMP/bad" | cut -d' ' -f1)" 2
repo "$TMP/bad2"; printf -- '- id: notes.create\n  aliases: [add a note\n  component: notes\n' > "$TMP/bad2/capabilities.yaml"
row "an unclosed flow list exits 2" "$(run "$TMP/bad2" | cut -d' ' -f1)" 2
repo "$TMP/bad3"; printf -- '- id: notes.create\n  aliases: ["add a note]\n  component: notes\n' > "$TMP/bad3/capabilities.yaml"
row "an unclosed quote in a flow list exits 2" "$(run "$TMP/bad3" | cut -d' ' -f1)" 2
repo "$TMP/empty"; printf '# no entries yet\n' > "$TMP/empty/capabilities.yaml"
row "a ledger with only comments passes" "$(run "$TMP/empty")" "0 "
