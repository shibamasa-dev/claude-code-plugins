#!/bin/bash
# rule-test-check: the extractor guard hook, the extractor's tool list, and rtc.py's mechanics
# (copy, one breakage at a time, restore after a kill, probe, evidence checks, checksums, report).
#
# Test inputs: the Python fixture tests/fixtures/rule-test-check/notes-py, an invented app with planted gaps
# (see its docs/spec/design.md). Python only, so the suite runs wherever the plugin's other tests run.
# The hook payloads follow the shape a real PreToolUse call from a plugin subagent has: agent_type is
# "<plugin>:<agent>" (captured from a `claude plugin eval` run on 2026-12-17).
# Expected results come from the rules in SKILL.md, references/verdicts.md and the hook docstring.
set -u
SRC="$(cd "$(dirname "$0")/.." && pwd)"
T=$(mktemp -d "${TMPDIR:-/tmp}/rtc-test.XXXX") || exit 1
T=$(cd "$T" && pwd -P)  # no // from a TMPDIR that ends in /, no /tmp vs /private/tmp
trap 'rm -rf "$T"' EXIT
RTC="$SRC/skills/rule-test-check/scripts/rtc.py"
GUARD="$SRC/hooks/rule-extractor-guard.py"
row() { printf '  %s -> %s (expect %s)\n' "$1" "$2" "$3"; }
# wait until a break has started its test run (the breakage is in place), or report that it never did
started() { for _ in $(seq 100); do grep -qE '^[0-9]+$' "$RUN/journal/child.pid" 2>/dev/null && return 0; sleep 0.1; done; return 1; }

# ---------------------------------------------------------------- guard hook
RUN="$T/repo/.context/testing/rule-test-check/r1"
mkdir -p "$RUN" "$T/repo/src" && echo "    1| rule" > "$RUN/design.txt" && echo "code" > "$T/repo/src/a.py"
ln -s "$T/repo/src/a.py" "$T/repo/.context/testing/rule-test-check/r1/link.txt"
mkdir -p "$T/repo/.context/testing/rule-test-check/r2" && ln -s "$T/repo/src/a.py" "$T/repo/.context/testing/rule-test-check/r2/design.txt"
echo "code" > "$T/repo/src/design.txt" && ln -s "$T/repo/src" "$T/repo/.context/testing/rule-test-check/r4"
ln -s "$T/repo/src/a.py" "$RUN/rules.json"
guard() { # <agent_type or ""> <tool> <file_path JSON value> -> allow / deny
  local agent=""; [ -n "$1" ] && agent="\"agent_type\":\"$1\","
  local fp="\"$3\""; case "$3" in [0-9]*|\[*) fp="$3" ;; esac
  out=$(printf '{%s"hook_event_name":"PreToolUse","cwd":"%s","tool_name":"%s","tool_input":{"file_path":%s,"command":"cat src/a.py"}}' \
        "$agent" "$T/repo" "$2" "$fp" | python3 "$GUARD")
  if printf '%s' "$out" | grep -q '"permissionDecision": "deny"'; then echo deny; elif [ -z "$out" ]; then echo allow; else echo "other:$out"; fi
}
X=testing:rule-extractor
row "extractor reads the run's design.txt" "$(guard $X Read "$RUN/design.txt")" allow
row "extractor reads source code" "$(guard $X Read "$T/repo/src/a.py")" deny
row "extractor reads design.txt in a run dir that links to the source tree" "$(guard $X Read "$T/repo/.context/testing/rule-test-check/r4/design.txt")" deny
row "extractor reads a design.txt that is a symlink to code" "$(guard $X Read "$T/repo/.context/testing/rule-test-check/r2/design.txt")" deny
row "extractor reads another file in the run dir" "$(guard $X Read "$RUN/link.txt")" deny
row "extractor writes a rules.json that links to code" "$(guard $X Write "$RUN/rules.json")" deny
rm "$RUN/rules.json"
row "extractor writes rules.json next to design.txt" "$(guard $X Write "$RUN/rules.json")" allow
row "extractor sends a file_path that is not a string" "$(guard $X Read 42)" deny
row "extractor edits a notebook" "$(guard $X NotebookEdit "$RUN/design.txt")" deny
row "extractor writes rules.json in a dir without design.txt" "$(guard $X Write "$T/repo/.context/testing/rule-test-check/r3/rules.json")" deny
row "extractor writes into the repository" "$(guard $X Write "$T/repo/src/a.py")" deny
row "extractor runs Bash" "$(guard $X Bash "")" deny
row "extractor greps" "$(guard $X Grep "")" deny
row "extractor without the plugin prefix reads code" "$(guard rule-extractor Read "$T/repo/src/a.py")" deny
row "matcher reads source code" "$(guard testing:rule-matcher Read "$T/repo/src/a.py")" allow
row "main session reads source code" "$(guard "" Read "$T/repo/src/a.py")" allow

# ---------------------------------------------------------------- the extractor's tools
tools=$(sed -n '/^---$/,/^---$/p' "$SRC/agents/rule-extractor.md" | sed -n 's/^tools: *//p')
row "rule-extractor agent tools" "$(printf '%s' "$tools" | tr -d ' ')" "Read,Write"
hook=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(any("rule-extractor-guard.py" in h["command"] and set(e["matcher"].split("|")) >= {"Read","Write","Bash","Grep","Glob"} for e in d["hooks"]["PreToolUse"] for h in e["hooks"]))' "$SRC/hooks/hooks.json")
row "guard wired to PreToolUse for Read, Write, Bash, Grep, Glob" "$hook" True
nb=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(any("rule-extractor-guard.py" in h["command"] and set(e["matcher"].split("|")) >= {"NotebookEdit","MultiEdit","WebFetch","WebSearch","Edit"} for e in d["hooks"]["PreToolUse"] for h in e["hooks"]))' "$SRC/hooks/hooks.json")
row "guard wired for Edit, MultiEdit, NotebookEdit, WebFetch, WebSearch" "$nb" True

# ---------------------------------------------------------------- rtc.py on the Python fixture
R="$T/notes"; cp -R "$SRC/tests/fixtures/rule-test-check/notes-py" "$R"
git -C "$R" init -q && git -C "$R" add -A && git -C "$R" -c user.name=t -c user.email=t@example.com commit -qm f
before=$(cd "$R" && find . \( -path ./.git -o -path ./.context \) -prune -o -type f -print | sort | xargs shasum | shasum)
TC='python3 -m unittest discover -s tests -t .'
# test command that logs its start and end (to check that breakages never overlap) and sleeps when told to
LOG="$T/times"
SLOWTC="python3 -c 'import time;open(\"$LOG\",\"a\").write(\"s %f\\n\" % time.time())'; grep -q SLOWDOWN notes/model.py && sleep 30; sleep 0.3; $TC; rc=\$?; python3 -c 'import time;open(\"$LOG\",\"a\").write(\"e %f\\n\" % time.time())'; exit \$rc"
python3 "$RTC" start --repo "$R" --design "$R/docs/spec/design.md" --test-cmd "$SLOWTC" --run-id t1 > "$T/start.json" 2>"$T/start.err"
row "start: baseline green" "$?" 0
RUN="$R/.context/testing/rule-test-check/t1"
row "start: numbered design for the extractor" "$(sed -n 7p "$RUN/design.txt" | cut -c1-12)" "    7| Only "
row "start: .context/ added to .git/info/exclude" "$(git -C "$R" status --short | wc -l | tr -d ' ')" 0

spec() { printf '%s' "$2" > "$T/$1.json"; echo "$T/$1.json"; }
field() { python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print(d.get(sys.argv[1]))' "$1"; }
DEL=$(spec del '{"rule":"R1","label":"author check removed","edits":[{"file":"notes/service.py","old":"        if note.author != user.id:\n            raise PermissionError(\"not the author\")\n","new":""}]}')
# the probes print what a caller would see: which notes a search returns, whether an over-long title is refused
python3 - "$T" <<'PY'
import json, sys
t = sys.argv[1]
pre = "import sys,os;sys.path.insert(0,os.environ['RTC_COPY']);from notes.service import Notes;from notes.model import User;"
team = pre + "n=Notes();n.create(User('a','blue','editor'),'1','t','x w','1');n.create(User('b','red','editor'),'2','t','y w','2');print([x.id for x in n.search(User('c','blue','viewer'),'w')])"
title = pre + "n=Notes()\ntry:\n n.create(User('a','b','editor'),'1','x'*121,'v','1');print('created')\nexcept ValueError: print('refused')"
json.dump({"rule": "R2", "label": "search ignores team", "edits": [{"file": "notes/service.py", "old": "n.team == user.team and ", "new": ""}],
           "probe": "python3 -c " + json.dumps(team)}, open(t + "/team.json", "w"))
json.dump({"rule": "R5", "label": "service length check removed",
           "edits": [{"file": "notes/service.py", "old": "        if len(title) > TITLE_MAX:\n            raise ValueError(\"TITLE_TOO_LONG\")\n", "new": ""}],
           "probe": "python3 -c " + json.dumps(title)}, open(t + "/noop.json", "w"))
PY
TEAM="$T/team.json"; NOOP="$T/noop.json"
TWICE=$(spec twice '{"rule":"R3","label":"ambiguous edit","edits":[{"file":"notes/service.py","old":"self.rows","new":"self.other"}]}')
SLOW=$(spec slow '{"rule":"R6","label":"slow","edits":[{"file":"notes/model.py","old":"TITLE_MAX = 120","new":"TITLE_MAX = 120  # SLOWDOWN"}]}')

row "break: author check removed" "$(python3 "$RTC" break --run "$RUN" "$DEL" 2>/dev/null | field tests)" fail
out=$(python3 "$RTC" break --run "$RUN" "$TEAM" 2>/dev/null)
row "break: team filter removed, tests" "$(printf '%s' "$out" | field tests)" pass
row "break: team filter removed, probe" "$(printf '%s' "$out" | field probe)" changed
out=$(python3 "$RTC" break --run "$RUN" "$NOOP" 2>/dev/null)
row "break: one of two length checks removed, tests" "$(printf '%s' "$out" | field tests)" pass
row "break: one of two length checks removed, probe" "$(printf '%s' "$out" | field probe)" unchanged
python3 "$RTC" break --run "$RUN" "$TWICE" >/dev/null 2>&1
row "break: an 'old' that occurs twice is refused" "$?" 1
row "break: refused spec ran no tests" "$(grep -c '"R3"' "$RUN/results.jsonl")" 0
out=$(python3 "$RTC" break --run "$RUN" --timeout 2 "$SLOW" 2>/dev/null)
row "break: a run past its time limit is a timeout, not a catch" "$(printf '%s' "$out" | field tests)" timeout

# two matchers at once: the lock runs their breakages one after the other
: > "$LOG"
python3 "$RTC" break --run "$RUN" "$DEL" >/dev/null 2>&1 & python3 "$RTC" break --run "$RUN" "$TEAM" >/dev/null 2>&1 & wait
overlap=$(python3 -c '
import sys
ev=[l.split() for l in open(sys.argv[1])]
depth=0; worst=0
for kind,t in sorted(ev, key=lambda x: float(x[1])):
    depth += 1 if kind=="s" else -1; worst=max(worst,depth)
print(worst)' "$LOG")
row "two breakages started together: most test runs at once" "$overlap" 1

# killed midway: SIGKILL leaves the copy broken; the next command restores it, the repository never changed
python3 "$RTC" break --run "$RUN" "$SLOW" >/dev/null 2>&1 & pid=$!
started || echo "  SIGKILL row: the breakage never started"
kill -9 $pid; wait $pid 2>/dev/null
COPY=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["copy"])' "$RUN/state.json")
row "killed with SIGKILL: copy left broken" "$(grep -c SLOWDOWN "$COPY/notes/model.py")" 1
out=$(python3 "$RTC" break --run "$RUN" "$DEL" 2>/dev/null)
row "next break restores the interrupted breakage first" "$(printf '%s' "$out" | field recovered_from_interrupted_breakage)" "['notes/model.py']"
row "next break runs on a clean copy" "$(printf '%s' "$out" | field tests)" fail
# SIGTERM: restored right away
python3 "$RTC" break --run "$RUN" "$SLOW" > "$T/term.json" 2>/dev/null & pid=$!
started || echo "  SIGTERM row: the breakage never started"
kill -TERM $pid; wait $pid 2>/dev/null
row "killed with SIGTERM: recorded as interrupted" "$(field tests < "$T/term.json")" interrupted
row "killed with SIGTERM: copy restored at once" "$(grep -c SLOWDOWN "$COPY/notes/model.py")" 0
: > "$LOG"; python3 "$RTC" break --run "$RUN" "$DEL" >/dev/null 2>&1
row "after SIGTERM no test run is left running (log entries of the next break)" "$(grep -c . "$LOG")" 2
# SIGKILL: the orphaned test run is stopped by the next command
python3 "$RTC" break --run "$RUN" "$SLOW" >/dev/null 2>&1 & pid=$!
started || echo "  orphan row: the breakage never started"
pg=$(cat "$RUN/journal/child.pid"); kill -9 $pid; wait $pid 2>/dev/null
python3 "$RTC" break --run "$RUN" "$DEL" >/dev/null 2>&1
row "after SIGKILL the next break stops the orphaned test run" "$(kill -0 -"$pg" 2>/dev/null && echo running || echo stopped)" stopped
# a probe whose clean runs differ (state it leaves behind) is unstable, never changed
python3 - "$T" <<'PY'
import json, sys
json.dump({"rule": "R5", "label": "comment only", "edits": [{"file": "notes/model.py", "old": "TITLE_MAX = 120", "new": "TITLE_MAX = 120  # same"}],
           "probe": "test -e marker && echo second || { touch marker; echo first; }"}, open(sys.argv[1] + "/state.json", "w"))
PY
row "probe that leaves state behind" "$(python3 "$RTC" break --run "$RUN" "$T/state.json" 2>/dev/null | field probe)" unstable

# ---------------------------------------------------------------- finish: evidence, report, checksums
cat > "$RUN/rules.json" <<'EOF'
{"rules": [
 {"id": "R1", "severity": "must", "line": 7, "quote": "Only the author of a note can delete it."},
 {"id": "R2", "severity": "must", "line": 9, "quote": "Search returns only notes that belong to the caller's team."},
 {"id": "R4", "severity": "must", "line": 13, "quote": "The archive export never includes notes marked private."},
 {"id": "R5", "severity": "should", "line": 15, "quote": "A note title longer than 120 characters is refused."},
 {"id": "R6", "severity": "should", "line": 17, "quote": "Search results are sorted by date."}],
 "ambiguities": [{"line": 17, "quote": "Search results are sorted by date.", "readings": ["oldest first", "newest first"]}]}
EOF
printf '[{"rule":"R5","verdict":"missed","missing_test":"x"}]' > "$T/v-noop.json"
python3 "$RTC" finish --run "$RUN" --verdicts "$T/v-noop.json" >/dev/null 2>"$T/finish.err"
row "finish refuses missed for a green breakage that changed nothing" "$?" 1
row "finish says why" "$(grep -c 'probe showed that behavior changed' "$T/finish.err")" 1
printf '[{"rule":"R1","verdict":"missed"}]' > "$T/v-caught.json"
python3 "$RTC" finish --run "$RUN" --verdicts "$T/v-caught.json" >/dev/null 2>&1
row "finish refuses missed for a rule whose breakage failed a test" "$?" 1
printf '[{"rule":"R1","verdict":"no test"}]' > "$T/v-notest.json"
python3 "$RTC" finish --run "$RUN" --verdicts "$T/v-notest.json" >/dev/null 2>&1
row "finish refuses no test for a rule whose breakage failed a test" "$?" 1
printf '[{"rule":"R1","verdict":"caught"},{"rule":"R1","verdict":"caught"}]' > "$T/v-dup.json"
python3 "$RTC" finish --run "$RUN" --verdicts "$T/v-dup.json" >/dev/null 2>&1
row "finish refuses two verdicts for one rule" "$?" 1
printf '[{"rule":"R1","verdict":"caught"},{"rule":"R2","verdict":"missed","missing_test":"two teams; search from one returns none of the other","cause":"one of each thing in the test data"},{"rule":"R4","verdict":"no test","missing_test":"archive of a private and a public note holds only the public one"}]' > "$T/v.json"
python3 "$RTC" finish --run "$RUN" --tokens 4321 --verdicts "$T/v.json" > "$T/finish.json" 2>&1
row "finish with backed verdicts" "$?" 0
row "finish: repository checksums" "$(field checksums < "$T/finish.json")" unchanged
row "finish: temp copy removed" "$([ -e "$COPY" ] && echo present || echo removed)" removed
REP="$RUN/report.md"
row "report: missed rule with its green breakage and missing test" "$(grep -c '| 9 | must | .* | missed | search ignores team | two teams; search from one returns none of the other |' "$REP")" 1
row "report: ambiguity listed" "$(grep -c '^- Line 17: ' "$REP")" 1
row "report: time and tokens" "$(grep -cE 'min\)$|^- Tokens: 4321 ' "$REP")" 2
row "report: should rules not given a verdict listed as not checked" "$(grep -cE '^- R(5|6) ' "$REP")" 2
row "verdicts.tsv: line, severity, verdict, rule" "$(sed -n 2p "$RUN/verdicts.tsv" | tr '\t' /)" 9/must/missed/R2
after=$(cd "$R" && find . \( -path ./.git -o -path ./.context \) -prune -o -type f -print | sort | xargs shasum | shasum)
row "fixture files unchanged after the run (independent shasum)" "$([ "$after" = "$before" ] && echo same || echo differ)" same

# ---------------------------------------------------------------- dependency directories and run ids
L="$T/deps"; mkdir -p "$L/packages/ws" "$L/node_modules" "$L/.venv/lib/site-packages" "$L/src"
echo 'module.exports = 1' > "$L/packages/ws/index.js"; echo orig > "$L/node_modules/cache.txt"
ln -s "$L/packages/ws" "$L/node_modules/ws"
printf '%s\n' "$L/src" > "$L/.venv/lib/site-packages/__editable__.app.pth"
echo 'x = 1' > "$L/src/app.py"; echo design > "$L/design.md"
echo real > "$L/real.txt"; ln -s real.txt "$L/config.txt"; ln -s src "$L/lib"
mkdir -p "$L/.venv/bin"; printf '#!/bin/sh\necho tool\n' > "$L/.venv/bin/whereami"; chmod +x "$L/.venv/bin/whereami"
# tests run with the repository's venv activated, as they would from a developer's shell
VENVCMD='test "$(cd "$(dirname "$(command -v whereami)")/../.." && pwd -P)" = "$(pwd -P)"'
PATH="$L/.venv/bin:$PATH" VIRTUAL_ENV="$L/.venv" python3 "$RTC" start --repo "$L" --design "$L/design.md" --test-cmd "$VENVCMD" --run-id d0 >/dev/null 2>&1
row "with the repository's venv activated, commands in the copy run the copy's venv" "$?" 0
python3 "$RTC" finish --run "$L/.context/testing/rule-test-check/d0" >/dev/null 2>&1
python3 "$RTC" start --repo "$L" --design "$L/design.md" --test-cmd 'echo touched >> node_modules/cache.txt && cat config.txt lib/app.py >/dev/null' --run-id d1 > "$T/d1.json" 2>/dev/null
row "links to a file and a directory inside the repository exist in the copy" "$?" 0
LC=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["copy"])' "$T/d1.json")
row "test runs in the copy don't write the repository's node_modules" "$(cat "$L/node_modules/cache.txt")" orig
where() { case "$1" in "$LC"/*) echo copy ;; *) echo repository ;; esac; }
row "workspace link in the copy points into the copy" "$(where "$(readlink "$LC/node_modules/ws")")" copy
row "editable-install path in the copy points into the copy" "$(grep -c "^$LC/src$" "$LC/.venv/lib/site-packages/__editable__.app.pth")" 1
row "a relative link inside the repository stays relative in the copy" "$(readlink "$LC/config.txt")" real.txt
python3 "$RTC" finish --run "$L/.context/testing/rule-test-check/d1" >/dev/null 2>&1
row "finish after a run with dependency directories and links" "$?" 0
python3 "$RTC" start --repo "$L" --design "$L/design.md" --test-cmd true --run-id ../../x >/dev/null 2>&1
row "a run id with .. is refused" "$?" 1
row "the refused run id wrote nothing" "$([ -e "$L/.context/x" ] || [ -e "$L/x" ] && echo written || echo none)" none

# ---------------------------------------------------------------- commands that would read the original, timeouts that show nothing
R2="$T/notes2"; cp -R "$SRC/tests/fixtures/rule-test-check/notes-py" "$R2"
git -C "$R2" init -q && git -C "$R2" add -A && git -C "$R2" -c user.name=t -c user.email=t@example.com commit -qm f
D2="$R2/docs/spec/design.md"
python3 "$RTC" start --repo "$R2" --design "$D2" --test-cmd "cd $R2 && $TC" --run-id abs >/dev/null 2>&1
row "a test command that names the repository by its absolute path is refused" "$?" 1
mkdir -p "$T/other" && git -C "$T/other" init -q
GIT_DIR="$T/other/.git" python3 "$RTC" start --repo "$R2" --design "$D2" --test-cmd "$TC" \
  --check-cmd 'grep -q CHECKSLOW notes/model.py && sleep 30; true' --run-id c1 >/dev/null 2>&1
row "with GIT_DIR set elsewhere, .context/ goes to this repository's exclude file" \
  "$(grep -c '^.context/$' "$R2/.git/info/exclude")/$(grep -c '^.context/$' "$T/other/.git/info/exclude")" 1/0
RUN2="$R2/.context/testing/rule-test-check/c1"
python3 - "$T" "$R2" <<'PY'
import json, sys
t, repo = sys.argv[1], sys.argv[2]
edit = [{"file": "notes/model.py", "old": "TITLE_MAX = 120", "new": "TITLE_MAX = 120  # CHECKSLOW"}]
json.dump({"rule": "R1", "label": "check runs long", "edits": edit, "probe": "grep -c CHECKSLOW notes/model.py"},
          open(t + "/checkslow.json", "w"))
json.dump({"rule": "R1", "label": "probe reads the original", "edits": edit, "probe": "cat " + repo + "/notes/model.py"},
          open(t + "/absprobe.json", "w"))
edit = [{"file": "notes/model.py", "old": "TITLE_MAX = 120", "new": "TITLE_MAX = 120  # PROBESLOW"}]
json.dump({"rule": "R2", "label": "probe runs long", "edits": edit,
           "probe": "grep -q PROBESLOW notes/model.py && sleep 30; echo done"}, open(t + "/probeslow.json", "w"))
PY
python3 "$RTC" break --run "$RUN2" "$T/absprobe.json" >/dev/null 2>&1
row "a probe that names the repository by its absolute path is refused" "$?" 1
mkdir -p "$RUN2/probes" && echo 'echo probe' > "$RUN2/probes/p.sh"
python3 - "$T" "$RUN2" <<'PY'
import json, sys
json.dump({"rule": "R1", "label": "probe kept in the run directory",
           "edits": [{"file": "notes/model.py", "old": "TITLE_MAX = 120", "new": "TITLE_MAX = 120  # same"}],
           "probe": "sh " + sys.argv[2] + "/probes/p.sh"}, open(sys.argv[1] + "/runprobe.json", "w"))
PY
row "a probe kept in the run directory is run" "$(python3 "$RTC" break --run "$RUN2" "$T/runprobe.json" 2>/dev/null | field probe)" unchanged
out=$(python3 "$RTC" break --run "$RUN2" --timeout 2 "$T/checkslow.json" 2>/dev/null)
row "check command that timed out" "$(printf '%s' "$out" | field check)" timeout
row "no probe after a check that timed out" "$(printf '%s' "$out" | field probe)" "not run"
out=$(python3 "$RTC" break --run "$RUN2" --timeout 2 "$T/probeslow.json" 2>/dev/null)
row "probe that timed out on the broken copy" "$(printf '%s' "$out" | field probe)" timeout
cp "$RUN/rules.json" "$RUN2/rules.json"
printf '[{"rule":"R2","verdict":"missed"}]' > "$T/v-slow.json"
python3 "$RTC" finish --run "$RUN2" --verdicts "$T/v-slow.json" >/dev/null 2>"$T/slow.err"
row "finish refuses missed when the probe timed out" "$(grep -c 'probe showed that behavior changed' "$T/slow.err")" 1
# a start killed during its baseline leaves its test run where the next command stops it
python3 "$RTC" start --repo "$R2" --design "$D2" --test-cmd 'sleep 30' --run-id k1 >/dev/null 2>&1 & pid=$!
RUN="$R2/.context/testing/rule-test-check/k1"
if started; then
  pg=$(cat "$RUN/journal/child.pid"); kill -9 $pid; wait $pid 2>/dev/null
  python3 "$RTC" break --run "$RUN" "$DEL" >/dev/null 2>"$T/k1.err"; k1=$?
  python3 "$RTC" finish --run "$RUN" >/dev/null 2>&1
  res=$(kill -0 -"$pg" 2>/dev/null && echo running || echo stopped)
else
  kill -9 $pid; wait $pid 2>/dev/null; res="not recorded"
fi
row "after SIGKILL during start, the next command stops its baseline test run" "$res" stopped
row "break on a run whose start never finished is refused with a reason" "${k1:-}/$(grep -c "start did not finish" "$T/k1.err" 2>/dev/null)" 1/1
