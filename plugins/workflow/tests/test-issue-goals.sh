#!/bin/bash
# Live check of issue-goals.py: right after an issue is created, Claude is shown the repository's open goals and
# recent standalone issues, and nothing is shown when there is nothing to decide.
# A fake `gh` answers the GraphQL query from fixtures/issue-goals/repository.json (a trimmed real response from this
# repository), shifting every createdAt so the newest issue was created SHIFT_DAYS days ago (default 0). The issue
# aliases in the query (n<number>) get their parent from $T/parents ("<number> <parent>" lines); the numbers in
# $T/outsiders get authorAssociation NONE (an author who is not the owner, a member or a collaborator); the open and
# recent issues in $T/parents get that parent too; with $T/missing the aliases come back null.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
HOOK="$HERE/../hooks/issue-goals.py"
T=$(mktemp -d "${TMPDIR:-/tmp}/igoals.XXXX")
export HOME="$T" CLAUDE_PLUGIN_DATA="$T/data/workflow-test" FIXTURE="$HERE/fixtures/issue-goals/repository.json" T

mkdir -p "$T/bin"
cat > "$T/bin/gh" <<'SH'
#!/bin/bash
[ -f "$T/gh_rc" ] && exit "$(cat "$T/gh_rc")"
[ "$1 $2" = "api graphql" ] || exit 0
python3 - "$@" <<'PY'
import json, os, re, sys
from datetime import datetime, timedelta, timezone
q = next(a[6:] for a in sys.argv[1:] if a.startswith("query="))
d = json.load(open(os.environ["FIXTURE"]))
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
newest = max(ts(i["createdAt"]) for i in d["recent"]["nodes"])
shift = datetime.now(timezone.utc) - timedelta(days=int(os.environ.get("SHIFT_DAYS", "0"))) - newest
for i in d["recent"]["nodes"]:
    i["createdAt"] = (ts(i["createdAt"]) + shift).strftime("%Y-%m-%dT%H:%M:%SZ")
parents = {}
if os.path.exists(os.environ["T"] + "/parents"):
    for line in open(os.environ["T"] + "/parents"):
        n, p = line.split()
        parents[int(n)] = int(p)
outsiders = set()
if os.path.exists(os.environ["T"] + "/outsiders"):
    outsiders = {int(x) for x in open(os.environ["T"] + "/outsiders").read().split()}
for i in d["open"]["nodes"] + d["recent"]["nodes"]:
    if i["number"] in outsiders:
        i["authorAssociation"] = "NONE"
    if i["number"] in parents:
        i["parent"] = {"number": parents[i["number"]]}
missing = os.path.exists(os.environ["T"] + "/missing")
for n in re.findall(r"n(\d+): issue", q):
    n = int(n)
    d[f"n{n}"] = None if missing else {"number": n, "fullDatabaseId": str(7000000000 + n),
                  "parent": {"number": parents[n]} if n in parents else None}
print(json.dumps({"data": {"repository": d}}))
PY
SH
chmod +x "$T/bin/gh"
export PATH="$T/bin:$PATH"

# post <tool_name> <tool_input(JSON)> <tool_response(JSON)> [cwd]: prints the hook's output to $T/out, its exit code to $T/rc
post() {
  python3 - "$@" <<'PY' | python3 "$HOOK" > "$T/out"
import json, sys
tn, ti, tr = sys.argv[1:4]
cwd = sys.argv[4] if len(sys.argv) > 4 else "/"
print(json.dumps({"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": cwd,
                  "tool_name": tn, "tool_input": json.loads(ti), "tool_response": json.loads(tr)}))
PY
  echo "${PIPESTATUS[1]}" > "$T/rc"
}
j() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }
bash_post() {  # bash_post <command> <stdout> [stderr]
  post Bash "{\"command\":$(j "$1")}" "{\"stdout\":$(j "$2"),\"stderr\":$(j "${3:-}")}"
}
verdict() { [ -s "$T/out" ] && grep -q additionalContext "$T/out" && echo inject || { [ -s "$T/out" ] && echo other || echo none; }; }
# ctx: the injected text, decoded from the hook's JSON (so line anchors see real lines)
ctx() { python3 -c 'import json,sys; d=sys.stdin.read().strip(); print(json.loads(d)["hookSpecificOutput"]["additionalContext"] if d else "")' < "$T/out"; }
has() { ctx | grep -q -- "$1" && echo yes || echo no; }
row() { printf '  %-66s -> %-6s (expect %s)\n' "$1" "$2" "$3"; }
reset() { rm -f "$T/gh_rc" "$T/parents" "$T/outsiders" "$T/missing"; unset SHIFT_DAYS; }

CREATE="gh issue create -R shibamasa-dev/claude-code-plugins --title t --body b"
URL249="https://github.com/shibamasa-dev/claude-code-plugins/issues/249"
MCP_IN='{"method":"create","owner":"shibamasa-dev","repo":"claude-code-plugins","title":"t","body":"b"}'
MCP_OUT='[{"type":"text","text":"{\"id\":\"7151802858\",\"url\":\"https://github.com/shibamasa-dev/claude-code-plugins/issues/249\"}"}]'

echo '=== A: an issue is created with no parent ==='
reset
bash_post "$CREATE" "$URL249"
row 'gh issue create in Bash' "$(verdict)" inject
row '  lists open goal #175 with children done/total' "$(has '#175 .*(13/19)')" yes
row '  lists a recent standalone issue (#241, closed)' "$(has '#241 .*(closed)')" yes
row '  leaves the new issue out of both lists' "$(has '^  #249 ')" no
row '  gives the sub_issue_id to attach it' "$(has 'sub_issue_id #249 is 7000000249')" yes
post mcp__github__issue_write "$MCP_IN" "$MCP_OUT"
row 'connector issue_write create' "$(verdict)" inject
row '  lists open goal #175' "$(has '#175 ')" yes

echo
echo '=== B: silent ==='
reset
echo "249 175" > "$T/parents"
bash_post "$CREATE" "$URL249"
row 'the new issue already has a parent' "$(verdict)" none
reset
echo 1 > "$T/gh_rc"
bash_post "$CREATE" "$URL249"
row 'gh fails' "$(verdict)" none
row '  exit code' "$(cat "$T/rc")" 0
reset
post mcp__github__issue_write '{"method":"update","owner":"shibamasa-dev","repo":"claude-code-plugins","issue_number":249,"body":"b"}' "$MCP_OUT"
row 'connector issue_write update' "$(verdict)" none
bash_post "$CREATE" "" "HTTP 422: Validation Failed"
row 'gh issue create that failed' "$(verdict)" none
bash_post "gh issue view 249 -R shibamasa-dev/claude-code-plugins" "$URL249"
row 'gh issue view (not a create)' "$(verdict)" none
post mcp__github__issue_write "$MCP_IN" '[{"type":"text","text":"An interactive form has been shown to the user"}]'
row 'connector create that only showed an approval form' "$(verdict)" none

echo
echo '=== C: what is listed ==='
reset
SHIFT_DAYS=25 bash_post "$CREATE" "$URL249"
row 'newest created 25 days ago: #241 (3 days older) is still listed' "$(has '#241 ')" yes
row 'newest created 25 days ago: #218 (7 days older) is past 30 days' "$(has '#218 ')" no
row '  goals are listed whatever their age' "$(has '#175 ')" yes
URL2="https://github.com/shibamasa-dev/claude-code-plugins/issues/248"
bash_post "gh issue create -R shibamasa-dev/claude-code-plugins -t a -b x && $CREATE" "$URL2
$URL249"
row 'two creates in one call: both named, neither listed' \
  "$(ctx | grep -q 'New issue #248, #249' && ! ctx | grep -q '^  #24[89] ' && echo ok || echo bad)" ok
reset
echo "241 175" > "$T/outsiders"
bash_post "$CREATE" "$URL249"
row 'issues by authors who are not owner, member or collaborator are not listed (#241, #175)' \
  "$(! ctx | grep -q '#241 ' && ! ctx | grep -q '#175 ' && ctx | grep -q '#232 ' && echo ok || echo bad)" ok
reset
echo "175 60" > "$T/parents"
bash_post "$CREATE" "$URL249"
row 'a goal that has a parent itself is not offered (#175 under #60)' "$(has '^  #175 ')" no
row '  its parent goal still is' "$(has '^  #60 ')" yes

echo
echo '=== D: the created issue must be the one the create named ==='
reset
bash_post "$CREATE && echo https://github.com/someone/else/issues/3" "$URL249
https://github.com/someone/else/issues/3"
row 'Bash: the last URL is in another repository than -R' "$(verdict)" none
post mcp__github__issue_write "$MCP_IN" '[{"type":"text","text":"{\"url\":\"https://github.com/someone/else/issues/3\"}"}]'
row 'connector: the URL is in another repository than owner/repo' "$(verdict)" none
touch "$T/missing"
bash_post "$CREATE" "$URL249"
row 'GitHub returns no such issue (null)' "$(verdict)" none
reset
git init -q "$T/fork" && git -C "$T/fork" remote add origin https://github.com/someone/claude-code-plugins.git
post Bash "{\"command\":\"gh issue create --title t --body b\"}" "{\"stdout\":\"$URL249\",\"stderr\":\"\"}" "$T/fork"
row 'no -R, cwd origin differs (a fork clone creating upstream)' "$(verdict)" inject
bash_post "gh issue create -R https://github.com/shibamasa-dev/claude-code-plugins --title t --body b" "$URL249"
row '-R given as a URL' "$(verdict)" inject

rm -rf "$T"
