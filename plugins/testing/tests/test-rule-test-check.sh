#!/bin/bash
# rule-test-check: the extractor guard hook, the extractor's tool list, and rtc.py's mechanics
# (copy, one breakage at a time, restore after a kill, probe, evidence checks, checksums, report).
#
# Test inputs: the Python fixtures under tests/fixtures/rule-test-check: notes-py, an invented app with planted
# gaps (see its docs/spec/design.md), and order-py, whose only failing test under a breakage fails because of
# test order (see the comment in its test file). Expected results for the accounting rows come from issue #241:
# a failure caused by test order alone is no catch, "decision caught, entry untested" is counted apart, working
# time is shown apart from elapsed time, commits made during a run are told apart from edits, and missing
# dependencies stop start before anything is measured, with the command to run. Python only, so the suite runs wherever the plugin's other tests run.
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
 "doubts": [{"rule": "R5", "about": "severity", "note": "a title cut short could lose what the note is about"}],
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
printf '[{"rule":"R2","verdict":"missed","entry_untested":"the search command"}]' > "$T/v-entry.json"
python3 "$RTC" finish --run "$RUN" --verdicts "$T/v-entry.json" >/dev/null 2>"$T/entry.err"
row "finish refuses entry_untested on a verdict other than caught" "$?/$(grep -c 'entry_untested goes with caught' "$T/entry.err")" 1/1
printf '[{"rule":"R1","verdict":"caught","entry_untested":"the delete command in notes/cli.py","missing_test":"deleting another user'"'"'s note from the command line is refused"},{"rule":"R2","verdict":"missed","missing_test":"two teams; search from one returns none of the other","cause":"one of each thing in the test data"},{"rule":"R4","verdict":"no test","missing_test":"archive of a private and a public note holds only the public one"}]' > "$T/v.json"
sleep 3  # idle after the last file the agents wrote: elapsed time grows, working time does not
python3 "$RTC" finish --run "$RUN" --tokens 4321 --verdicts "$T/v.json" > "$T/finish.json" 2>&1
row "finish with backed verdicts" "$?" 0
row "finish: repository checksums" "$(field checksums < "$T/finish.json")" unchanged
row "finish: temp copy removed" "$([ -e "$COPY" ] && echo present || echo removed)" removed
REP="$RUN/report.md"
row "report: missed rule with its green breakage and missing test" "$(grep -c '| 9 | must | .* | missed | search ignores team | two teams; search from one returns none of the other |' "$REP")" 1
row "report: ambiguity listed" "$(grep -c '^- Line 17: ' "$REP")" 1
row "report: working time, elapsed time and tokens" "$(grep -cE '^- Working time: |^- Elapsed: |^- Tokens: 4321 ' "$REP")" 3
row "finish: a wait before finish is in elapsed time, not in working time" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["elapsed_seconds"] - d["working_seconds"] >= 2.5)' "$T/finish.json")" True
row "summary: caught with an untested entry counted apart, not as caught (must: caught / entry untested / partly / missed / no test)" "$(grep '^| must |' "$REP" | cut -d'|' -f3-7 | tr -d ' ')" "0|1|0|1|1"
row "report: the untested entry named in the rule's row" "$(grep -c '| caught, entry untested (the delete command in notes/cli.py) |' "$REP")" 1
row "report: extractor's doubt listed for the user" "$(grep -c '^- R5 (line 15, severity): ' "$REP")" 1
row "report: should rules not given a verdict listed as not checked" "$(grep -cE '^- R(5|6) \(line [0-9]+, should\)' "$REP")" 2
row "verdicts.tsv: line, severity, verdict, rule" "$(sed -n 2p "$RUN/verdicts.tsv" | tr '\t' /)" 9/must/missed/R2
row "verdicts.tsv: caught with an untested entry" "$(awk -F'\t' '$3 == "caught, entry untested" {print $4}' "$RUN/verdicts.tsv")" R1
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
  res=$(kill -0 -"$pg" 2>/dev/null && echo running || echo stopped)
  python3 "$RTC" finish --run "$RUN" >/dev/null 2>&1
else
  kill -9 $pid; wait $pid 2>/dev/null; res="not recorded"
fi
row "after SIGKILL during start, the next break stops its baseline test run" "$res" stopped
row "break on a run whose start never finished is refused with a reason" "${k1:-}/$(grep -c "start did not finish" "$T/k1.err" 2>/dev/null)" 1/1

# ---------------------------------------------------------------- a failure caused by test order alone is no catch
O="$T/order"; cp -R "$SRC/tests/fixtures/rule-test-check/order-py" "$O"
git -C "$O" init -q && git -C "$O" add -A && git -C "$O" -c user.name=t -c user.email=t@example.com commit -qm f
GUARDLINE='    if user.get("guest"):
        raise PermissionError("guests cannot sign up")
'
# the fixture is really order-dependent: with the guest check removed (by hand, in a scratch copy), the suite
# fails, and the test that fails passes when run alone
OS="$T/order-scratch"; cp -R "$O" "$OS"
python3 - "$OS/signup/sheet.py" "$GUARDLINE" <<'PY'
import sys
p, old = sys.argv[1], sys.argv[2]
s = open(p).read(); assert s.count(old) == 1; open(p, "w").write(s.replace(old, ""))
PY
(cd "$OS" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . >/dev/null 2>&1); suite=$?
(cd "$OS" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_sheet.BOrderTest >/dev/null 2>&1); alone=$?
row "order fixture, guest check removed: whole suite / the failing test alone (exit codes)" "$suite/$alone" 1/0
python3 "$RTC" start --repo "$O" --design "$O/docs/spec/design.md" --test-cmd "$TC" --run-id o1 >/dev/null 2>&1
ORUN="$O/.context/testing/rule-test-check/o1"
# the probe lives in the run directory and reads the copy through $RTC_COPY
mkdir -p "$ORUN/probes" && cat > "$ORUN/probes/r1.py" <<'PROBE'
import os, sys
sys.path.insert(0, os.environ["RTC_COPY"])
from signup import sheet
try:
    sheet.add({"guest": True}, "gus")
    print("added")
except PermissionError:
    print("refused")
PROBE
python3 - "$T" "$GUARDLINE" "$ORUN" <<'PY'
import json, sys
t, old, run = sys.argv[1], sys.argv[2], sys.argv[3]
json.dump({"rule": "R1", "label": "guest check removed", "edits": [{"file": "signup/sheet.py", "old": old, "new": ""}],
           "probe": "python3 " + run + "/probes/r1.py"}, open(t + "/guest.json", "w"))
PY
out=$(python3 "$RTC" break --run "$ORUN" "$T/guest.json" 2>/dev/null)
row "order fixture break: tests / probe (the probe runs on a failing breakage too)" "$(printf '%s' "$out" | field tests)/$(printf '%s' "$out" | field probe)" fail/changed
cat > "$ORUN/rules.json" <<'JSON'
{"rules": [{"id": "R1", "severity": "must", "line": 7, "quote": "A guest cannot put a name on the sheet."}]}
JSON
UNREL='"unrelated_failures":[{"label":"guest check removed","why":"the order test failed on a name the guest test left on the sheet"}]'
printf '[{"rule":"R1","verdict":"caught",%s}]' "$UNREL" > "$T/o-caught.json"
python3 "$RTC" finish --run "$ORUN" --verdicts "$T/o-caught.json" >/dev/null 2>"$T/o.err"
row "finish refuses caught when the only failure was discounted as test order" "$?/$(grep -c 'caught needs a breakage that made a test fail' "$T/o.err")" 1/1
printf '[{"rule":"R1","verdict":"partly",%s}]' "$UNREL" > "$T/o-partly.json"
python3 "$RTC" finish --run "$ORUN" --verdicts "$T/o-partly.json" >/dev/null 2>&1
row "finish refuses partly when the only failure was discounted as test order" "$?" 1
printf '[{"rule":"R1","verdict":"missed","unrelated_failures":[{"label":"no such breakage","why":"x"}]}]' > "$T/o-bad.json"
python3 "$RTC" finish --run "$ORUN" --verdicts "$T/o-bad.json" >/dev/null 2>"$T/o-bad.err"
row "finish refuses a discount that names no failing breakage of the rule" "$?/$(grep -c "names 'no such breakage'" "$T/o-bad.err")" 1/1
printf '[{"rule":"R1","verdict":"missed",%s,"missing_test":"a guest adding a name is refused and the sheet stays empty"}]' "$UNREL" > "$T/o-missed.json"
python3 "$RTC" finish --run "$ORUN" --verdicts "$T/o-missed.json" >/dev/null 2>&1
row "finish accepts missed for the discounted breakage whose probe changed" "$?" 0
row "report lists the failure not counted, with why" "$(grep -c '^- R1: guest check removed — the order test failed' "$ORUN/report.md")" 1
row "report: the discounted breakage shows as the one that stayed green" "$(grep -c '| missed | guest check removed |' "$ORUN/report.md")" 1
# the same label on two failing breakages: a discount by label alone is ambiguous; by number it covers one
python3 "$RTC" start --repo "$O" --design "$O/docs/spec/design.md" --test-cmd "$TC" --run-id o3 >/dev/null 2>&1
O3="$O/.context/testing/rule-test-check/o3"; cp "$ORUN/rules.json" "$O3/"; mkdir -p "$O3/probes" && cp "$ORUN/probes/r1.py" "$O3/probes/"
sed "s#$ORUN#$O3#" "$T/guest.json" > "$T/guest3.json"
n1=$(python3 "$RTC" break --run "$O3" "$T/guest3.json" 2>/dev/null | field n); python3 "$RTC" break --run "$O3" "$T/guest3.json" >/dev/null 2>&1
printf '[{"rule":"R1","verdict":"missed",%s}]' "$UNREL" > "$T/o3-label.json"
python3 "$RTC" finish --run "$O3" --verdicts "$T/o3-label.json" >/dev/null 2>"$T/o3.err"
row "finish refuses a discount whose label two failing breakages carry" "$?/$(grep -c 'add the n of the one' "$T/o3.err")" 1/1
printf '[{"rule":"R1","verdict":"missed","unrelated_failures":[{"label":"guest check removed","n":%s,"why":"order"}]}]' "$n1" > "$T/o3-one.json"
python3 "$RTC" finish --run "$O3" --verdicts "$T/o3-one.json" >/dev/null 2>&1
row "a discount of one numbered breakage leaves the other failure counted (missed refused)" "$?" 1
sed 's/"missed"/"partly"/' "$T/o3-one.json" > "$T/o3-partly.json"
python3 "$RTC" finish --run "$O3" --verdicts "$T/o3-partly.json" >/dev/null 2>&1
row "with one failure discounted and one counted, partly is accepted" "$?" 0
# a check command that fails on the breakage while a test also caught it does not make the rule static
python3 "$RTC" start --repo "$O" --design "$O/docs/spec/design.md" --test-cmd "$TC" --check-cmd "grep -q 'if user.get' signup/sheet.py" --run-id o2 >/dev/null 2>&1
O2="$O/.context/testing/rule-test-check/o2"; cp "$ORUN/rules.json" "$O2/"; mkdir -p "$O2/probes" && cp "$ORUN/probes/r1.py" "$O2/probes/"
sed "s#$ORUN#$O2#" "$T/guest.json" > "$T/guest2.json"
out=$(python3 "$RTC" break --run "$O2" "$T/guest2.json" 2>/dev/null)
row "breakage with a probe that a test fails on: tests / check" "$(printf '%s' "$out" | field tests)/$(printf '%s' "$out" | field check)" fail/fail
printf '[{"rule":"R1","verdict":"static"}]' > "$T/o2-static.json"
python3 "$RTC" finish --run "$O2" --verdicts "$T/o2-static.json" >/dev/null 2>&1
row "finish refuses static when a test caught that breakage" "$?" 1
printf '[{"rule":"R1","verdict":"static",%s}]' "$UNREL" > "$T/o2-static-off.json"
python3 "$RTC" finish --run "$O2" --verdicts "$T/o2-static-off.json" >/dev/null 2>&1
row "finish accepts static when that failure was discounted as unrelated" "$?" 0

# ---------------------------------------------------------------- the checkout moves during a run
N="$T/notes3"; cp -R "$SRC/tests/fixtures/rule-test-check/notes-py" "$N"
gitc() { git -C "$N" -c user.name=t -c user.email=t@example.com "$@"; }
git -C "$N" init -q && git -C "$N" add -A && gitc commit -qm f
python3 "$RTC" start --repo "$N" --design "$N/docs/spec/design.md" --test-cmd "$TC" --run-id m1 >/dev/null 2>&1
echo "# pulled" >> "$N/notes/model.py" && gitc commit -qam "pulled change"   # another process advances the checkout
python3 "$RTC" finish --run "$N/.context/testing/rule-test-check/m1" > "$T/m1.json" 2>&1
row "finish after a commit moved the checkout: exit" "$?" 0
row "finish: files changed by the commit are listed apart" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["checksums"], d["changed_by_commits"], d["changed_files"])' "$T/m1.json" | tr -d " '")" "newcommits[notes/model.py][]"
row "report names the commit and what the verdicts describe" "$(grep -c '^- The checkout moved from .* pulled change.* The verdicts describe ' "$N/.context/testing/rule-test-check/m1/report.md")" 1
python3 "$RTC" start --repo "$N" --design "$N/docs/spec/design.md" --test-cmd "$TC" --run-id m2 >/dev/null 2>&1
echo "# pulled" >> "$N/notes/cli.py" && echo "# pulled" >> "$N/notes/model.py" && gitc commit -qam "second pull"
echo "# edited" >> "$N/notes/service.py"; echo "# edited after" >> "$N/notes/cli.py"   # edits, one on a committed file
python3 "$RTC" finish --run "$N/.context/testing/rule-test-check/m2" > "$T/m2.json" 2>/dev/null
row "finish with a commit and uncommitted edits: exit" "$?" 1
row "finish: only the uncommitted edits count as changed" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["checksums"], d["changed_by_commits"], d["changed_files"])' "$T/m2.json" | tr -d " '")" "CHANGED[notes/model.py][notes/cli.py,notes/service.py]"
# the repository given to start is a folder below the top of the git work tree
W="$T/mono"; mkdir -p "$W/apps" && cp -R "$SRC/tests/fixtures/rule-test-check/notes-py" "$W/apps/notes"
gitw() { git -C "$W" -c user.name=t -c user.email=t@example.com "$@"; }
git -C "$W" init -q && git -C "$W" add -A && gitw commit -qm f
python3 "$RTC" start --repo "$W/apps/notes" --design "$W/apps/notes/docs/spec/design.md" --test-cmd "$TC" --run-id s1 >/dev/null 2>&1
echo "# pulled" >> "$W/apps/notes/notes/model.py" && gitw commit -qam "pulled change"
python3 "$RTC" finish --run "$W/apps/notes/.context/testing/rule-test-check/s1" > "$T/s1.json" 2>/dev/null
row "repository below the git top level: a commit made during the run is told apart" "$?/$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["checksums"], d["changed_by_commits"])' "$T/s1.json" | tr -d " '")" "0/newcommits[notes/model.py]"
# a commit stops tracking a file and ignores it; the file comes back with other content: git status shows
# nothing, but it is not what HEAD holds, so it is an edit
G="$T/notes4"; cp -R "$SRC/tests/fixtures/rule-test-check/notes-py" "$G"; echo v1 > "$G/gen.txt"
gitg() { git -C "$G" -c user.name=t -c user.email=t@example.com "$@"; }
git -C "$G" init -q && git -C "$G" add -A && gitg commit -qm f
python3 "$RTC" start --repo "$G" --design "$G/docs/spec/design.md" --test-cmd "$TC" --run-id g1 >/dev/null 2>&1
git -C "$G" rm -q --cached gen.txt && echo gen.txt > "$G/.gitignore" && git -C "$G" add .gitignore && gitg commit -qm "ignore gen.txt"
echo v2 > "$G/gen.txt"
python3 "$RTC" finish --run "$G/.context/testing/rule-test-check/g1" > "$T/g1.json" 2>/dev/null
row "an ignored file that differs from HEAD is an edit, not a commit's change" "$?/$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["changed_by_commits"], d["changed_files"])' "$T/g1.json" | tr -d " '")" "1/[.gitignore][gen.txt]"
# a commit made while start is copying: the dependency copy is wrapped so the commit lands mid-copy
mkdir -p "$N/node_modules" && echo x > "$N/node_modules/dep.js"
echo "# before copy" >> "$N/notes/model.py" && gitc commit -qam "settle"
python3 - "$RTC" "$N" "$TC" > /dev/null 2>"$T/m3.err" <<'PY'
import importlib.util, shutil, subprocess, sys
rtc_path, repo, tc = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("rtc", rtc_path); rtc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rtc)
copytree = shutil.copytree
def copytree_with_commit(*args, **kw):
    with open(repo + "/notes/model.py", "a") as f:
        f.write("# during copy\n")
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qam",
                    "commit during copy"], check=True)
    return copytree(*args, **kw)
rtc.shutil.copytree = copytree_with_commit
sys.argv = ["rtc.py", "start", "--repo", repo, "--design", repo + "/docs/spec/design.md", "--test-cmd", tc,
            "--run-id", "m3"]
rtc.main()
PY
m3=$?
row "start stops when a commit lands while it copies (exit / run left ready)" "$m3/$([ -e "$N/.context/testing/rule-test-check/m3/state.json" ] && echo yes || echo no)" 1/no

# ---------------------------------------------------------------- missing dependencies stop start before anything runs
deps() { # <name> <files...>: start on a repository with those files; prints exit status and the command named
  local D="$T/deps-$1"; shift; mkdir -p "$D"; echo design > "$D/design.md"
  for f in "$@"; do case "$f" in */) mkdir -p "$D/$f" ;; package.json) echo '{"devDependencies":{"left-pad":"1.3.0"}}' > "$D/$f" ;; *) echo x > "$D/$f" ;; esac; done
  python3 "$RTC" start --repo "$D" --design "$D/design.md" --test-cmd "touch '$T/ran-$(basename "$D")'" --run-id x >/dev/null 2>"$T/deps.err"
  local rc=$?
  [ "$rc" = 0 ] && python3 "$RTC" finish --run "$D/.context/testing/rule-test-check/x" >/dev/null 2>&1  # removes the copy
  printf '%s/%s' "$rc" "$(sed -n 's/.*Run `\([^`]*\)`.*/\1/p' "$T/deps.err" | tr ' ' _)"
}
row "package.json with dependencies, package-lock.json, no node_modules" "$(deps npm package.json package-lock.json)" "1/npm_ci"
row "the test command did not run" "$([ -e "$T/ran-deps-npm" ] && echo ran || echo none)" none
row "nothing was written in the repository" "$([ -e "$T/deps-npm/.context" ] && echo written || echo none)" none
row "package.json with dependencies and no lockfile" "$(deps bare package.json)" "1/npm_install"
row "pnpm lockfile" "$(deps pnpm package.json pnpm-lock.yaml)" "1/pnpm_install_--frozen-lockfile"
row "uv.lock without .venv" "$(deps uv uv.lock)" "1/uv_sync"
row "uv.lock with UV_PROJECT_ENVIRONMENT naming a folder that is not there" "$(UV_PROJECT_ENVIRONMENT=env deps uvenv uv.lock)" "1/uv_sync"
row "uv.lock with UV_PROJECT_ENVIRONMENT naming a folder that is there: start runs" "$(UV_PROJECT_ENVIRONMENT=env deps uvok uv.lock env/)" "0/"
row "package.json with dependencies and node_modules: start runs" "$(deps ok package.json package-lock.json node_modules/)" "0/"
D="$T/deps-none"; mkdir -p "$D"; echo design > "$D/design.md"; echo '{"name":"x","scripts":{"test":"node --test"}}' > "$D/package.json"
python3 "$RTC" start --repo "$D" --design "$D/design.md" --test-cmd true --run-id x >/dev/null 2>&1
row "package.json without dependencies (nothing to install): start runs" "$?" 0
python3 "$RTC" finish --run "$D/.context/testing/rule-test-check/x" >/dev/null 2>&1
