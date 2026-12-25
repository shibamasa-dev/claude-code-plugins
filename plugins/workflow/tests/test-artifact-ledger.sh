#!/bin/bash
# Live check of hooks/artifact-ledger.py on the oldest supported Python (3.9).
# Runs the real hook in a throwaway git repo (CLAUDE_PROJECT_DIR), so no real ledger is touched.
#
# What the publish payloads are made of:
# - Real: the key structure of tool_input and of the tool's result, taken from one real Artifact publish in a
#   session transcript (key names and value types only; every value below is made up):
#     tool_input:    file_path (str), favicon (str), description (str), label (str)
#     tool_response: url, path, artifact_id, title (str), updated (bool), audience, version, contract,
#                    liveSubscription (str)
#   Case 1 uses exactly these keys. pub() sends the same tool_response keys with a tool_input chosen per case.
# - Not real: the envelope around them. No local hook logged a raw PostToolUse event, so it is the one the docs
#   show (https://code.claude.com/docs/en/hooks: session_id, transcript_path, cwd, permission_mode,
#   hook_event_name, tool_name, tool_input, tool_response, tool_use_id, duration_ms), with made-up values.
# - Unverified: what the result's `path` points to. Only its name and type are known; src_path prefers it over
#   tool_input.file_path, so the values below assume a local file path.
# The tool_input field `icon` (current; the real publish used the deprecated `favicon`) comes from the Artifact
# tool's own input schema. The ledger line in case 5 is hand-written in the shape older versions of the hook wrote.
#
# What the claude-artifacts MCP payloads (cases 7 to 11, fixtures/artifact-ledger-mcp.json) are made of:
# - Real: tool_input and the result of one real call each, from session transcripts (publish_files new, update and
#   failed; edit_version; create_from_type; list_artifacts): key structure, block order and value types. Titles,
#   ids, URLs, paths, names, notes and other text are replaced; long arrays are cut to two items.
# - Real: tool_response is what PostToolUse receives for an MCP tool, the bare list of text blocks (captured with
#   `claude -p` 2.1.357 and a local stdio server). A call with isError runs PostToolUseFailure instead, so the hook
#   does not get the failed fixture in a session; case 10 feeds it anyway.
# - No real payload: publish_version (no call was found). Case 8 reuses the edit_version result for it.
set -u
HOOK="$(cd "$(dirname "$0")/.." && pwd)/hooks/artifact-ledger.py"
HOOKS_JSON="${HOOK%/*}/hooks.json"
FIX="$(cd "$(dirname "$0")" && pwd)/fixtures/artifact-ledger-mcp.json"
# python3 from PATH, so each CI leg (stock macOS 3.9, setup-python 3.9, default) runs the hook under its own interpreter
PY=python3
T=$(mktemp -d "${TMPDIR:-/tmp}/ledger-fixture.XXXX") || exit 1
trap 'rm -rf "$T"' EXIT
# Drop a repository or config inherited from the caller (GIT_DIR from a git hook, XDG or GIT_CONFIG_GLOBAL config)
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_GLOBAL
git -C "$T" init -q 2>/dev/null
LEDGER="$T/.artifacts/ledger.jsonl"
INDEX="$T/.artifacts/index.html"

run() {  # $1 = stdin payload
  printf '%s' "$1" | CLAUDE_PROJECT_DIR="$T" "$PY" "$HOOK" >"$T/out" 2>"$T/err"
  echo $?
}
lines() { [ -f "$LEDGER" ] && wc -l <"$LEDGER" | tr -d ' ' || echo 0; }
check() {  # $1 label, $2 got, $3 want
  [ "$2" = "$3" ] && r=ok || r=ng
  echo "  $1: got '$2' -> $r (expect ok: '$3')"
}
# envelope <tool_input json> <tool_response json>: the documented PostToolUse envelope (made-up values)
envelope() {
  printf '{"session_id":"00000000-0000-4000-8000-00000000000a","transcript_path":"%s/transcript.jsonl","cwd":"%s","permission_mode":"default","hook_event_name":"PostToolUse","tool_name":"Artifact","tool_input":%s,"tool_response":%s,"tool_use_id":"toolu_01AAAAAAAAAAAAAAAAAAAAAAAA","duration_ms":1840}' \
    "$T" "$T" "$1" "$2"
}
# result <id> <path> [<updated: true|false>]: a tool result with the real key structure
result() {
  printf '{"url":"https://claude.ai/code/artifact/%s","path":"%s","artifact_id":"%s","title":"Page %s","updated":%s,"audience":"private","version":"1","contract":"1.0.0","liveSubscription":"watching"}' \
    "$1" "$2" "$1" "$1" "${3:-false}"
}
# pub <id> <tool_input json> [<result path>]: a publish payload (the result path defaults to $T/<id>.html)
pub() {
  envelope "$2" "$(result "$1" "${3:-$T/$1.html}")"
}
# mcp <fixture> [python statements that change the payload p]: the PostToolUse payload of that MCP call
mcp() {
  "$PY" - "$FIX" "$1" "$T" "${2:-}" <<'PY'
import json, sys
fix, name, root, change = sys.argv[1:]
p = json.loads(open(fix, encoding="utf-8").read().replace("__ROOT__", root))[name]
exec(change)
print(json.dumps(dict(p, session_id="00000000-0000-4000-8000-00000000000a", cwd=root, hook_event_name="PostToolUse")))
PY
}
# field <id> <key>: <key> of the last ledger row for artifact <id> ("(none)" when absent or null)
field() {
  "$PY" - "$LEDGER" "$1" "$2" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8") if l.strip()]
rows = [r for r in rows if r.get("artifact_id") == sys.argv[2]]
v = rows[-1].get(sys.argv[3]) if rows else None
print("(none)" if v is None else v)
PY
}
# icon_cell <id>: the first-column text of the index.html row that links to artifact <id>
icon_cell() {
  "$PY" - "$INDEX" "$1" <<'PY'
import re, sys
m = re.search(r'<tr><td class="ic">([^<]*)</td><td><a href="https://claude\.ai/(?:code/)?artifact/%s">' % re.escape(sys.argv[2]),
              open(sys.argv[1], encoding="utf-8").read())
print(m.group(1) if m else "(no row)")
PY
}

echo "=== case 1: a publish with the real key structure appends one line ==="
PUB=$(envelope '{"file_path":"'"$T"'/page.html","favicon":"chart","description":"A page","label":"First draft"}' \
  '{"url":"https://claude.ai/code/artifact/abc123","path":"'"$T"'/page.html","artifact_id":"abc123","title":"Demo Page","updated":false,"audience":"private","version":"1","contract":"1.0.0","liveSubscription":"watching"}')
rc=$(run "$PUB")
check "exit" "$rc" 0
check "ledger lines" "$(lines)" 1
check "stdout empty" "$(wc -c <"$T/out" | tr -d ' ')" 0
check "stderr empty" "$(wc -c <"$T/err" | tr -d ' ')" 0
"$PY" - "$LEDGER" <<'PY'
import json, sys
r = json.loads(open(sys.argv[1]).read().splitlines()[0])
ok = (r["event"] == "publish" and r["artifact_id"] == "abc123"
      and r["url"].endswith("/abc123") and r["title"] == "Demo Page"
      and r["src_path"] == "page.html")  # repo-relative, never absolute
print("  row fields -> %s (expect ok: publish / id / url / title / relative src_path)" % ("ok" if ok else "ng"))
PY
check "row fields script exit" "$?" 0
[ -f "$INDEX" ] && r=ok || r=ng; echo "  index.html -> $r (expect ok)"
check "favicon recorded" "$(field abc123 favicon)" chart
check "updated (a boolean) stored as JSON false" "$(grep -c '"updated": false' "$LEDGER")" 1
check "index.html row" "$(icon_cell abc123)" chart

echo "=== case 1b: a redeploy of the same page (updated true) ==="
run "$(envelope '{"file_path":"'"$T"'/page.html","favicon":"chart","description":"A page","label":"Second draft"}' "$(result abc123 "$T/page.html" true)")" >/dev/null
check "ledger lines" "$(lines)" 2
check "updated (a boolean) stored as JSON true" "$(grep -c '"updated": true' "$LEDGER")" 1
check "index.html still one row for the page" "$(grep -c 'artifact/abc123"' "$INDEX")" 1
check "index.html shows the publish count" "$(grep -c '<span class="n">2</span>' "$INDEX")" 1

echo "=== case 2: payloads the hook does not handle exit 0 and write nothing ==="
rm -rf "$T/.artifacts"
for p in '{}' \
         '{"tool_name":"Write","tool_input":{"file_path":"/x"},"tool_response":{"filePath":"/x","type":"create"}}' \
         '{"tool_name":"Artifact","tool_input":{},"tool_response":"plain text"}' \
         '{"tool_name":"Artifact","tool_input":{},"tool_response":{"artifacts":[{"url":"https://claude.ai/artifact/zzz","updatedAt":"2026-01-01T00:00:00Z"}]}}' \
         'not json'; do
  rc=$(run "$p")
  check "exit for ${p:0:40}" "$rc" 0
  check "  no ledger" "$([ -e "$LEDGER" ] && echo written || echo none)" none
  check "  stdout empty" "$(wc -c <"$T/out" | tr -d ' ')" 0
done

echo "=== case 3: the icon of a publish (icon is current, favicon deprecated) ==="
rm -rf "$T/.artifacts"
run "$(pub ic1 '{"file_path":"a.html","icon":"chart"}')" >/dev/null
check "icon only: recorded" "$(field ic1 favicon)" chart
check "icon only: shown in index.html" "$(icon_cell ic1)" chart
run "$(pub ic2 '{"file_path":"b.html","favicon":"calendar"}')" >/dev/null
check "favicon only: recorded" "$(field ic2 favicon)" calendar
run "$(pub ic3 '{"file_path":"c.html","icon":"map","favicon":"recipe"}')" >/dev/null
check "both passed: icon wins" "$(field ic3 favicon)" map
run "$(pub ic4 '{"file_path":"d.html"}')" >/dev/null
check "neither passed: nothing recorded" "$(field ic4 favicon)" "(none)"
check "neither passed: default glyph in index.html" "$(icon_cell ic4)" "📄"

echo "=== case 4: a redeploy that omits icon keeps the icon of the first publish ==="
run "$(pub ic1 '{"file_path":"a.html"}')" >/dev/null
check "ledger rows for ic1" "$(grep -c '"artifact_id": "ic1"' "$LEDGER")" 2
check "index.html still shows the first icon" "$(icon_cell ic1)" chart

echo "=== case 5: a row an older version wrote (favicon) still renders ==="
rm -rf "$T/.artifacts"; mkdir -p "$T/.artifacts"
printf '%s\n' '{"ts": "2026-10-01T09:00:00+09:00", "event": "publish", "artifact_id": "old1", "url": "https://claude.ai/artifact/old1", "title": "Old page", "description": null, "favicon": "📊", "updated": null, "version": "3", "src_path": "old.html", "session_id": "s0"}' >"$LEDGER"
rc=$(run '{"tool_name":"Artifact","tool_input":{},"tool_response":"plain text"}')   # nothing to append: rebuilds the missing index
check "exit" "$rc" 0
check "ledger untouched" "$(lines)" 1
check "index.html rebuilt with the old icon" "$(icon_cell old1)" "📊"

echo "=== case 6: src_path prefers the response's path and never writes an absolute path ==="
rm -rf "$T/.artifacts"
run "$(pub p1 '{"file_path":"'"$T"'/draft.html"}' "$T/site/page.html")" >/dev/null
check "response path inside the project: repo-relative" "$(field p1 src_path)" site/page.html
OUT=$(mktemp -d "${TMPDIR:-/tmp}/ledger-outside.XXXX") || exit 1
run "$(pub p2 '{"file_path":"'"$T"'/draft.html"}' "$OUT/scratch/report.html")" >/dev/null
rm -rf "$OUT"
check "response path outside the project: file name only" "$(field p2 src_path)" report.html
check "no src_path starts with /" "$(grep -c '"src_path": "/' "$LEDGER")" 0
check "the temp directory name is nowhere in the ledger" "$(grep -c -F -e "$(basename "$T")" -e "$(basename "$OUT")" "$LEDGER")" 0

A1=00000000-0000-4000-8000-000000000001
A2=00000000-0000-4000-8000-000000000002

echo "=== case 7: each publishing MCP tool appends one line under the response's id ==="
# one <fixture> <artifact id> <updated>
one() {
  rm -rf "$T/.artifacts"
  rc=$(run "$(mcp "$1")")
  check "$1: exit" "$rc" 0
  check "$1: stdout empty" "$(wc -c <"$T/out" | tr -d ' ')" 0
  check "$1: ledger lines" "$(lines)" 1
  check "$1: event" "$(field "$2" event)" publish
  check "$1: updated" "$(field "$2" updated)" "$3"
  check "$1: url" "$(field "$2" url)" "https://claude.ai/artifact/SampleShortId${2:27}"
}
one publish_files_new "$A2" False
check "new: favicon from icon" "$(field "$A2" favicon)" chart
check "new: src_path is the file served as index.html" "$(field "$A2" src_path)" site/index.html
one publish_files_update "$A1" True
check "update without a title" "$(field "$A1" title)" "(none)"
check "update without index.html: first file" "$(field "$A1" src_path)" site/project/note-3.txt
one edit_version "$A1" True
check "edit: no src_path" "$(field "$A1" src_path)" "(none)"
one create_from_type "$A2" False
check "create: the type's id is not recorded" "$(grep -c "$A1" "$LEDGER")" 0

echo "=== case 8: publish_version (no real payload) ==="
rm -rf "$T/.artifacts"
run "$(mcp edit_version 'p["tool_name"] = "mcp__claude-artifacts__publish_version"; p["tool_input"] = {"slug": p["tool_input"]["slug"], "base_version": "1", "content": "<!DOCTYPE html>"}')" >/dev/null
check "ledger lines" "$(lines)" 1
check "updated" "$(field "$A1" updated)" True

echo "=== case 9: src_path of an MCP publish ==="
rm -rf "$T/.artifacts"
run "$(mcp publish_files_new 'p["tool_input"]["files"].insert(0, {"as": "a.css", "path": "'"$T"'/a.css"})')" >/dev/null
check "index.html listed second still wins" "$(field "$A2" src_path)" site/index.html
run "$(mcp publish_files_new 'p["tool_input"]["files"][0]["path"] = "/sample/elsewhere/report.html"')" >/dev/null
check "outside the project: file name only" "$(field "$A2" src_path)" report.html

echo "=== case 10: a failed MCP call appends nothing ==="
rm -rf "$T/.artifacts"
rc=$(run "$(mcp publish_files_error)")
check "Error: string: exit" "$rc" 0
check "Error: string: no ledger" "$([ -e "$LEDGER" ] && echo written || echo none)" none
rc=$(run "$(mcp publish_files_new 'p["tool_response"] = p["tool_response"][1:]')")
check "no JSON block: exit" "$rc" 0
check "no JSON block: no ledger" "$([ -e "$LEDGER" ] && echo written || echo none)" none

echo "=== case 11: list_artifacts syncs dates of ids already in the ledger only ==="
rm -rf "$T/.artifacts"
run "$(mcp list_artifacts)" >/dev/null
check "empty ledger: nothing written" "$([ -e "$LEDGER" ] && echo written || echo none)" none
run "$(mcp edit_version)" >/dev/null
# an unknown id next to the known one, behind the leading notice block
run "$(mcp list_artifacts 'b = p["tool_response"][1]; j = json.loads(b["text"]); j["artifacts"].append(dict(j["artifacts"][0], slug="unknown1")); b["text"] = json.dumps(j)')" >/dev/null
check "ledger lines" "$(lines)" 2
check "known id: sync line" "$(field "$A1" event)" sync
check "known id: date from updated_at" "$(field "$A1" updated_at)" 2026-01-02T03:04:05Z
check "unknown id: no row" "$(grep -c unknown1 "$LEDGER")" 0

echo "=== case 12: the hooks.json matcher ==="
# matched <tool name>: yes when the PostToolUse entry that runs artifact-ledger.py matches it
matched() {
  "$PY" - "$HOOKS_JSON" "$1" <<'PY'
import json, re, sys
ms = [e["matcher"] for e in json.load(open(sys.argv[1]))["hooks"]["PostToolUse"]
      if any("artifact-ledger.py" in h["command"] for h in e["hooks"])]
print("yes" if any(re.search(m, sys.argv[2]) for m in ms) else "no")
PY
}
for t in Artifact mcp__claude-artifacts__{publish_files,publish_version,edit_version,create_from_type,list_artifacts}; do
  check "$t" "$(matched "$t")" yes
done
check "mcp__claude-artifacts__list_files" "$(matched mcp__claude-artifacts__list_files)" no
