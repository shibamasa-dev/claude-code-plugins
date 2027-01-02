#!/bin/bash
# Live check of dev_flow_gate.py. Each of the three stop points (PR body markers, forgetting to wait, merging without `## Result`)
# is checked as a "stops / passes" pair, through both the connector and gh.
# CLAUDE_PLUGIN_DATA points at a temp directory so real state is untouched (no network access).
set -u
HOOK="$(cd "$(dirname "$0")/.." && pwd)/hooks/dev_flow_gate.py"
T=$(mktemp -d "${TMPDIR:-/tmp}/dfg.XXXX")
export CLAUDE_PLUGIN_DATA="$T/data/workflow-test" HOME="$T"
unset GH_REPO
cd "$T" || exit 1

# ev <event> <session> <tool_name> <tool_input(JSON)> [tool_response(JSON)] -> the hook's output
ev() {
  python3 - "$@" <<'PY' | python3 "$HOOK"
import json, sys
a = sys.argv[1:] + ["null"] * 5
e, sid, tn, ti, tr = a[:5]
d = {"hook_event_name": e, "session_id": sid, "cwd": ".", "tool_name": tn,
     "tool_input": json.loads(ti) if ti != "null" else {}}
if e == "PostToolUse":
    d["tool_response"] = json.loads(tr)
print(json.dumps(d))
PY
}
j() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }   # string to JSON
bash_in() { printf '{"command":%s}' "$(j "$1")"; }
bash_out() { printf '{"stdout":%s,"stderr":""}' "$(j "$1")"; }

pre() { case "$(ev PreToolUse "$@")" in *'"deny"'*) echo deny ;; *) echo allow ;; esac; }
post() { case "$(ev PostToolUse "$@")" in *additionalContext*) echo inject ;; *) echo none ;; esac; }
stop() {  # stop <session> [active]
  out=$(printf '{"hook_event_name":"Stop","session_id":"%s","stop_hook_active":%s}' "$1" "${2:-false}" | python3 "$HOOK")
  case "$out" in *'"block"'*) echo block ;; *) echo allow ;; esac
}
row() { printf '  %-60s -> %-6s (expect %s)\n' "$1" "$2" "$3"; }

CREATE=mcp__github__create_pull_request
MERGE=mcp__github__merge_pull_request
AUTO=mcp__github__enable_pr_auto_merge
OK_BODY=$'## Summary\nx\n\nCloses #5\nArch-Review: not-needed — wording fix only'
pr_in() { printf '{"owner":"O","repo":"R","title":"t","head":"%s","base":"main","body":%s}' "${2:-feat}" "$(j "$1")"; }
# Shape of a connector result ([{"type":"text","text":"<JSON>"}]). macOS bash 3.2 misreads nested "$(... \" ...)", so build it in python
pr_out() { python3 -c 'import json,sys; n=int(sys.argv[1]); print(json.dumps([{"type":"text","text":json.dumps({"html_url":"https://github.com/O/R/pull/%d" % n,"number":n})}]))' "$1"; }

echo '=== A: PR body markers (PreToolUse) ==='
row 'connector: both markers present' "$(pre a $CREATE "$(pr_in "$OK_BODY")")" allow
row 'connector: both markers missing' "$(pre a $CREATE "$(pr_in $'body only')")" deny
row 'connector: Closes only (no Arch-Review)' "$(pre a $CREATE "$(pr_in $'Closes #5')")" deny
row 'connector: Arch-Review only (no Closes/Refs)' "$(pre a $CREATE "$(pr_in $'Arch-Review: approved — https://example.com/go')")" deny
row 'connector: Refs: none (verbal request) + Arch-Review' "$(pre a $CREATE "$(pr_in $'Refs: none (verbal request)\nArch-Review: not-needed - typo')")" allow
row 'connector: Refs owner/repo#N in another repo' "$(pre a $CREATE "$(pr_in $'Refs other/repo#12\nArch-Review: approved -- GO in #12')")" allow
row 'connector: empty Arch-Review reason' "$(pre a $CREATE "$(pr_in $'Closes #5\nArch-Review: not-needed — ')")" deny
row 'connector: empty Arch-Review reason, more lines follow' "$(pre a $CREATE "$(pr_in $'Closes #5\nArch-Review: not-needed — \n\n## Summary')")" deny
row 'connector: markers only inside an HTML comment (template help)' "$(pre a $CREATE "$(pr_in $'<!-- Closes #5\nArch-Review: not-needed — x -->')")" deny
row 'connector: no body' "$(pre a $CREATE '{"owner":"O","repo":"R","title":"t","head":"f","base":"main"}')" deny
row 'gh: --body has both markers' "$(pre a Bash "$(bash_in "gh pr create -R O/R --title t --body '$OK_BODY'")")" allow
row 'gh: --body lacks markers' "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t -b 'x'")")" deny
printf '%s\n' "$OK_BODY" > body-ok.md; printf 'x\n' > body-ng.md
row 'gh: --body-file has markers' "$(pre a Bash "$(bash_in 'gh pr create -R O/R -t t --body-file body-ok.md')")" allow
row 'gh: --body-file lacks markers' "$(pre a Bash "$(bash_in 'cd . && gh pr create -R O/R -t t -F body-ng.md')")" deny
# The path as the shell would pass it to gh: a variable set in the same command, and ~ (HOME is $T here)
row 'gh: --body-file $S/..., S set in the command, has markers' "$(pre a Bash "$(bash_in "S=$T; gh pr create -R O/R -t t --body-file \"\$S/body-ok.md\"")")" allow
row 'gh: --body-file $S, S built from its own value' "$(pre a Bash "$(bash_in "S=$T; S=\$S/body-ok.md; gh pr create -R O/R -t t --body-file \$S")")" allow
row 'gh: --body-file ~/... has markers' "$(pre a Bash "$(bash_in 'cd / && gh pr create -R O/R -t t --body-file ~/body-ok.md')")" allow
# says <text> <command>: whether the hook denies the command with a reason that contains text
says() { case "$(ev PreToolUse a Bash "$(bash_in "$2")")" in *'"deny"'*"$1"*) echo said ;; *) echo silent ;; esac; }
NEW_FILE="cat > $T/new.md <<'EOF'
$OK_BODY
EOF
gh pr create -R O/R -t t --body-file $T/new.md"
row 'gh: --body-file written by the same command: names the path, why' "$(says "$T/new.md: no such file" "$NEW_FILE")" said
row 'gh: --body-file under a variable set elsewhere: names it, why' "$(says '$ELSEWHERE/body.md: the hook cannot resolve the variable' 'gh pr create -R O/R -t t --body-file $ELSEWHERE/body.md')" said
row 'gh: --body-file is a directory: the reason from the OS' "$(says "$T: Is a directory" "gh pr create -R O/R -t t --body-file $T")" said
row 'gh api: -F body=@file that does not exist: names the path, why' "$(says "gone.md: no such file" 'gh api repos/O/R/pulls -f title=t -F body=@gone.md')" said
row 'gh api: --input is not JSON: names the path, why' "$(says "body-ok.md: it is not a JSON object" 'gh api repos/O/R/pulls --input body-ok.md')" said
row 'gh: after a command -v gh guard, --body lacks markers' "$(pre a Bash "$(bash_in "command -v gh >/dev/null && gh pr create --title t --body nothing")")" deny
row 'gh: markers in --body via $(cat <<EOF ...)' "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t --body \"\$(cat <<'EOF'
$OK_BODY
EOF
)\"")")" allow
row 'gh: markers in a -F - <<EOF heredoc' "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t -F - <<'EOF'
$OK_BODY
EOF")")" allow
row "gh: a heredoc with ' and # is still read" "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t -F - <<'EOF'
## Summary
don't panic
$OK_BODY
EOF")")" allow
row 'gh: no markers in a -F - <<EOF heredoc' "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t -F - <<'EOF'
x
EOF")")" deny
row 'gh: --body "$BODY" (a variable; contents unknown)' "$(pre a Bash "$(bash_in 'gh pr create -R O/R -t t --body "$BODY"')")" deny
row 'gh: gh pr create --fill through env' "$(pre a Bash "$(bash_in 'env GH_REPO=O/R gh pr create --fill')")" deny
row 'gh: markers only in a different heredoc' "$(pre a Bash "$(bash_in "gh pr create -R O/R -t t -F - <<'A'
x
A
cat <<'B'
$OK_BODY
B")")" deny
row 'gh: piped stdin (cat f | gh pr create -F -)' "$(pre a Bash "$(bash_in 'cat body-ok.md | gh pr create -R O/R -t t -F -')")" deny
row 'gh: gh pr create --fill after a newline' "$(pre a Bash "$(bash_in $'git push -u origin feat\ngh pr create --fill')")" deny
row 'gh: --fill (body cannot be checked)' "$(pre a Bash "$(bash_in 'gh pr create --fill')")" deny
row 'not gh (gh pr create inside echo)' "$(pre a Bash "$(bash_in "echo 'gh pr create --fill'")")" allow
row 'gh pr view is out of scope' "$(pre a Bash "$(bash_in 'gh pr view 3 -R O/R')")" allow

echo
echo '=== B: forgetting to wait (Stop) ==='
row 'session that created no PR' "$(stop b0)" allow
row 'creating a PR via connector tells the next step' "$(post b1 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 7)")" inject
row 'create a PR and end without waiting (1st time)' "$(stop b1)" block
row 'not stopped a 2nd time for the same PR' "$(stop b1)" allow
post b2 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 8)" >/dev/null
post b2 mcp__claude-code-remote__subscribe_pr_activity '{"repo":"O/R","pr_number":8}' '"ok"' >/dev/null
row 'subscribe to PR events, then end' "$(stop b2)" allow
post b3 Bash "$(bash_in "gh pr create -R O/R -t t -b '$OK_BODY'")" "$(bash_out 'https://github.com/O/R/pull/9')" >/dev/null
post b3 Monitor '{"command":"gh pr checks 9 --watch"}' '"started"' >/dev/null
row 'create a PR with gh, start a Monitor, then end' "$(stop b3)" allow
post b4 Bash "$(bash_in "gh pr create -R O/R -t t -b '$OK_BODY'")" "$(bash_out 'https://github.com/O/R/pull/10')" >/dev/null
row 'create a PR with gh and end without waiting' "$(stop b4)" block
post b5 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 11)" >/dev/null
row 'not stopped when stop_hook_active' "$(stop b5 true)" allow
post b7 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 12)" >/dev/null
post b7 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 13)" >/dev/null
post b7 mcp__claude-code-remote__subscribe_pr_activity '{"owner":"O","repo":"R","pullNumber":12}' '"ok"' >/dev/null
row 'two PRs, one subscribed: stops for the other' "$(stop b7)" block
post b8 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 14)" >/dev/null
post b8 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 15)" >/dev/null
post b8 Monitor '{"command":"API=https://api.github.com/repos/O/R\nfor pr in 14 15; do get $API/pulls/$pr/reviews; done"}' '"started"' >/dev/null
row 'not stopped if the Monitor command has both numbers' "$(stop b8)" allow
post b9 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 16)" >/dev/null
post b9 Monitor '{"command":"API=https://api.github.com/repos/other/x\nfor pr in 16; do :; done"}' '"started"' >/dev/null
row 'a Monitor watching another repo does not count' "$(stop b9)" block
post b10 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 30)" >/dev/null
post b10 Monitor '{"command":"sleep 30; echo done"}' '"started"' >/dev/null
row 'a number not written as a PR (sleep 30) does not count' "$(stop b10)" block
post b11 $CREATE "$(pr_in "$OK_BODY")" "$(pr_out 18)" >/dev/null
post b11 Bash "$(bash_in "gh pr create -R other/x -t t -b '$OK_BODY'")" "$(bash_out 'https://github.com/other/x/pull/18')" >/dev/null
post b11 Monitor '{"command":"gh pr checks 18 --watch"}' '"started"' >/dev/null
row 'same PR number in two repos, Monitor names no repo' "$(stop b11)" block
post b6 Bash "$(bash_in "gh pr create -R O/R -t t -b '$OK_BODY'")" '{"stdout":"","stderr":"GraphQL: was submitted too quickly"}' >/dev/null
row 'a failed gh pr create is not recorded' "$(stop b6)" allow

echo
echo '=== C: merging without `## Result` (PreToolUse) ==='
mk() { post "$1" $CREATE "$(pr_in "$2" "${4:-feat}")" "$(pr_out "$3")" >/dev/null; }
iw_out() { python3 -c 'import json,sys; o,r,n=sys.argv[1:4]; print(json.dumps([{"type":"text","text":json.dumps({"html_url":"https://github.com/%s/%s/issues/%s" % (o,r,n)})}]))' "$@"; }
mi() { printf '{"owner":"%s","repo":"R","pullNumber":%s}' "${2:-O}" "$1"; }
mk c1 "$OK_BODY" 20
row 'no `## Result` record for the Closes issue (connector)' "$(pre c1 $MERGE "$(mi 20)")" deny
row 'same (enable_pr_auto_merge)' "$(pre c1 $AUTO "$(mi 20)")" deny
row 'same (gh pr merge <number> -R)' "$(pre c1 Bash "$(bash_in 'gh pr merge 20 -R O/R --squash')")" deny
row 'same (gh pr merge <URL>)' "$(pre c1 Bash "$(bash_in 'gh pr merge https://github.com/O/R/pull/20')")" deny
post c1 mcp__github__issue_write '{"method":"update","owner":"o","repo":"r","issue_number":5,"body":"Body\n\n## Result\n- done"}' "$(iw_out o r 5)" >/dev/null
row 'after writing `## Result` with issue_write (owner case ignored)' "$(pre c1 $MERGE "$(mi 20 o)")" allow
mk c2 "$OK_BODY" 21
post c2 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"Result pending"}' "$(iw_out O R 5)" >/dev/null
post c2 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"##\nResult"}' "$(iw_out O R 5)" >/dev/null
row '`##` and `Result` on separate lines is not a heading' "$(pre c2 $MERGE "$(mi 21)")" deny
row 'an update with no `## Result` in the body does not pass' "$(pre c2 $MERGE "$(mi 21)")" deny
post c2 mcp__github__issue_read '{"method":"get","owner":"O","repo":"R","issue_number":5}' "$(printf '[{"type":"text","text":%s}]' "$(j '{"body":"x\n\n## Result\nok"}')")" >/dev/null
row 'after reading and confirming `## Result` with issue_read' "$(pre c2 $MERGE "$(mi 21)")" allow
mk c3 "$OK_BODY" 22
row 'does not pass if the issue_read body has no `## Result`' "$(post c3 mcp__github__issue_read '{"method":"get","owner":"O","repo":"R","issue_number":5}' '{"body":"x"}' >/dev/null; pre c3 $MERGE "$(mi 22)")" deny
post c3 Bash "$(bash_in 'gh issue edit 5 -R O/R --body-file r.md')" "$(bash_out '')" >/dev/null
row 'not recorded if the gh issue edit body-file is unreadable' "$(pre c3 $MERGE "$(mi 22)")" deny
printf 'x\n\n## Result\n- done\n' > r.md
post c3 Bash "$(bash_in 'gh issue edit 5 -R O/R --body-file r.md')" "$(bash_out 'https://github.com/O/R/issues/5')" >/dev/null
row 'after writing `## Result` with gh issue edit (gh pr merge)' "$(pre c3 Bash "$(bash_in 'gh pr merge 22 -R O/R')")" allow
mk c3b "$OK_BODY" 22
post c3b Bash "$(bash_in "S=$T; gh issue edit 5 -R O/R --body-file \$S/r.md")" "$(bash_out 'https://github.com/O/R/issues/5')" >/dev/null
row 'the same, with a variable set in the command in the path' "$(pre c3b $MERGE "$(mi 22)")" allow
mk c4 "$OK_BODY" 23
post c4 Bash "$(bash_in 'gh issue view 5 -R O/R')" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
row 'after confirming with gh issue view (gh pr merge by branch name)' "$(pre c4 Bash "$(bash_in 'gh pr merge feat -R O/R')")" allow
mk c4b "$OK_BODY" 23
post c4b Bash "$(bash_in 'gh issue view -c 5 -R O/R')" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
row 'gh issue view -c (a switch there, not a value) still confirms #5' "$(pre c4b Bash "$(bash_in 'gh pr merge feat -R O/R')")" allow
mk c4c "$OK_BODY" 23
post c4c Bash "$(bash_in 'R=O/R; gh issue view 5 --repo $R')" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
row 'gh issue view with the repo in a variable confirms #5' "$(pre c4c $MERGE "$(mi 23)")" allow
mk c4d "$OK_BODY" 23
post c4d Bash "$(bash_in 'N=5; gh issue view $N -R O/R')" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
row 'gh issue view with the number in a variable confirms #5' "$(pre c4d $MERGE "$(mi 23)")" allow
mk c4e "$OK_BODY" 23
post c4e Bash "$(bash_in 'R=O/R; gh issue edit 5 --repo $R --body-file r.md')" "$(bash_out 'https://github.com/O/R/issues/5')" >/dev/null
row 'gh issue edit with the repo in a variable records #5' "$(pre c4e $MERGE "$(mi 23)")" allow
# A variable keeps the value it had when it was assigned: this reads issue 5, not 6
for i in 5 6; do
  mk "c4g$i" "${OK_BODY/Closes #5/Closes #$i}" 23
  post "c4g$i" Bash "$(bash_in 'N=5; ISSUE=$N; N=6; gh issue view "$ISSUE" -R O/R')" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
done
row 'a copy of a variable changed later confirms #5/not #6' "$(pre c4g5 $MERGE "$(mi 23)")/$(pre c4g6 $MERGE "$(mi 23)")" allow/deny
# seen5 <command>: whether the command, whose output has `## Result`, counts as having read O/R#5
k5=0
seen5() {
  mk "c4h$k5" "$OK_BODY" 23
  post "c4h$k5" Bash "$(bash_in "$1")" "$(bash_out $'title: x\n--\nbody\n\n## Result\nok')" >/dev/null
  case "$(pre "c4h$k5" $MERGE "$(mi 23)")" in allow) echo yes ;; *) echo no ;; esac
}
V='gh issue view "$N" -R O/R'
while IFS='|' read -r want name cmd; do
  k5=$((k5 + 1))
  row "$name" "$(seen5 "${cmd//PIPE/|}")" "$want"
done <<EOF
yes|N set again in a subshell: still 5|N=5; (N=6); $V
no|N set only in a subshell: unset after it|(N=5); $V
yes|N set and used in the same subshell|(N=5; $V)
no|N set in a pipeline|N=6; N=5 PIPE cat; $V
no|N is a for variable|N=5; for N in 6; do $V; done
no|N is read|N=5; read -r N <<< 6; $V
no|N is read in a while loop after a pipe|N=5; gh issue list PIPE while read -r N; do $V; done
no|N is unset|N=5; unset N; $V
no|N is declared again|N=5; declare N=6; $V
no|N is set by printf -v|N=5; printf -v N 6; $V
no|N is appended to|N=5; N+=1; $V
no|N is counted up|N=5; ((N++)); $V
no|N changes at the end of the loop that uses it|N=5; while [ \$N -lt 7 ]; do $V; N=\$((N+1)); done
yes|N is made readonly, its value kept|N=5; readonly N; $V
yes|N is set by declare|declare N=5; $V
yes|N is counted up only after the call|N=5; $V; ((N++))
yes|N is compared in arithmetic|N=5; ((N < 7)) && $V
no|N is shifted|N=5; ((N<<=1)); $V
no|N is appended to by declare|N=5; declare N+=1; $V
no|N is set by a C-style for|N=5; for ((N=6; N<9; N++)); do $V; done
yes|((N=6)) in quoted text|N=5; echo "((N=6))"; $V
yes|a case pattern inside a subshell|(N=5; case x in a) : ;; esac; $V)
yes|a loop that leaves N alone|N=5; for i in 1 2; do $V; done
no|bash -c does not get a variable that is not exported|R=O/R; bash -c 'gh issue view 5 -R \$R'
yes|bash -c gets an exported one|R=O/R; export R; bash -c 'gh issue view 5 -R \$R'
yes|bash -c gets one set in front of it|R=O/R bash -c 'gh issue view 5 -R \$R'
yes|in double quotes the outer shell fills it in|R=O/R; bash -c "gh issue view 5 -R \$R"
EOF
post c4f Bash "$(bash_in "B=feat; gh pr create -R O/R -H \$B -t t -b '$OK_BODY'")" "$(bash_out 'https://github.com/O/R/pull/23')" >/dev/null
row 'created with the head in a variable, merged by branch name' "$(pre c4f Bash "$(bash_in 'gh pr merge feat -R O/R')")" deny
mk c5 $'Refs #5\nArch-Review: not-needed — x' 24
row 'a PR with only Refs is not stopped' "$(pre c5 $MERGE "$(mi 24)")" allow
row 'a PR not created in this session is not stopped' "$(pre c5 $MERGE "$(mi 99)")" allow
row 'reminder after merging a PR not created here' "$(post c5 $MERGE "$(mi 99)" '"merged"')" inject
row 'nothing after merging a PR created here' "$(post c5 $MERGE "$(mi 24)" '"merged"')" none
mk c6 $'Fixes other/x#3, closes #6\nArch-Review: approved — #6' 25
post c6 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":6,"body":"## Result\nok"}' "$(iw_out O R 6)" >/dev/null
row 'two Closes, the one in another repo not written' "$(pre c6 $MERGE "$(mi 25)")" deny
post c6 mcp__github__issue_write '{"method":"update","owner":"other","repo":"x","issue_number":3,"body":"## Results\nok"}' "$(iw_out other x 3)" >/dev/null
row 'after writing both' "$(pre c6 $MERGE "$(mi 25)")" allow
row 'another session has separate records' "$(pre c1x $MERGE "$(mi 20)")" allow
mk c7 "$OK_BODY" 26
post c7 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"## Result\nok"}' '"interactive form has been shown to the user"' >/dev/null
row 'not recorded if issue_write only showed an approval form' "$(pre c7 $MERGE "$(mi 26)")" deny
row 'through a wrapper (env GH_REPO=O/R gh pr merge)' "$(pre c7 Bash "$(bash_in 'env GH_REPO=O/R gh pr merge 26')")" deny
row 'through a wrapper (command gh pr merge)' "$(pre c7 Bash "$(bash_in 'command gh pr merge 26 -R O/R')")" deny
row 'through a wrapper (timeout -s KILL 30 gh pr merge)' "$(pre c7 Bash "$(bash_in 'timeout -s KILL 30 gh pr merge 26 -R O/R')")" deny
row 'GH_REPO exported on an earlier line' "$(pre c7 Bash "$(bash_in 'export GH_REPO=O/R; gh pr merge 26 --squash')")" deny
row "inside bash -c '...'" "$(pre c7 Bash "$(bash_in "bash -c 'gh pr merge 26 -R O/R'")")" deny
row 'inside ( ... )' "$(pre c7 Bash "$(bash_in '(cd . && gh pr merge 26 -R O/R)')")" deny
row 'inside (( ... ); ...), a subshell in a subshell' "$(pre c7 Bash "$(bash_in '((gh pr merge 26 -R O/R); true)')")" deny
row 'between quoted (( and ))' "$(pre c7 Bash "$(bash_in "echo '(('; gh pr merge 26 -R O/R; echo '))'")")" deny
row 'bash -c between quoted (( and ))' "$(pre c7 Bash "$(bash_in "echo '(('; bash -c 'gh pr merge 26 -R O/R'; echo '))'")")" deny
row 'gh pr merge continued with a trailing \\' "$(pre c7 Bash "$(bash_in $'gh pr merge 26 \\\n  -R O/R')")" deny
row 'gh pr merge after a newline' "$(pre c7 Bash "$(bash_in $'git fetch\ngh pr merge 26 -R O/R')")" deny
# The repo, number and branch as the shell would pass them to gh: variables set in the same command
row 'the repo in a variable set in the command (--repo $R)' "$(pre c7 Bash "$(bash_in 'R=O/R; gh pr merge 26 --repo $R')")" deny
row 'the repo in a variable set in the command (GH_REPO=$R)' "$(pre c7 Bash "$(bash_in 'R=O/R; GH_REPO=$R gh pr merge 26')")" deny
row 'the same through gh api with {owner}/{repo}' "$(pre c7 Bash "$(bash_in 'R=O/R; GH_REPO=$R gh api -X PUT repos/{owner}/{repo}/pulls/26/merge')")" deny
row 'the PR number in a variable set in the command' "$(pre c7 Bash "$(bash_in 'N=26; gh pr merge "$N" -R O/R')")" deny
row 'a variable copied inside bash -c from one set outside' "$(pre c7 Bash "$(bash_in "export N=26; bash -c 'M=\$N; gh pr merge \$M -R O/R'")")" deny
row 'a variable in bash -c "..." is filled in by the outer shell' "$(pre c7 Bash "$(bash_in 'R=O/R; bash -c "gh pr merge 26 -R $R"')")" deny
row 'the repo in a variable set elsewhere names no PR' "$(pre c7 Bash "$(bash_in 'gh pr merge 26 --repo $ELSEWHERE')")" allow
row 'command -v gh does not run gh' "$(pre c7 Bash "$(bash_in 'command -v gh && echo ok')")" allow

mk c8 "$OK_BODY" 27
for d in or:O/R ox:other/x; do
  git init -q "repo-${d%%:*}" && git -C "repo-${d%%:*}" remote add origin "https://github.com/${d#*:}.git"
done
row 'resolved in the cd target repo (same number in another repo not stopped)' "$(pre c8 Bash "$(bash_in 'cd repo-ox && gh pr merge 27 --squash')")" allow
row 'resolved in the cd target repo (the repo of the created PR)' "$(pre c8 Bash "$(bash_in 'cd repo-or && gh pr merge 27 --squash')")" deny
row 'resolved with the inherited GH_REPO' "$(GH_REPO=other/x pre c8 Bash "$(bash_in 'gh pr merge 27')")" allow
post c8 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"x\n<!--\n## Result\n-->"}' "$(iw_out O R 5)" >/dev/null
post c8 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"x\n```md\n## Result\n```"}' "$(iw_out O R 5)" >/dev/null
row '`## Result` inside an HTML comment or code block does not count' "$(pre c8 $MERGE "$(mi 27)")" deny
# Older issues use the Japanese headings (`## 結果` / `## 次回への引き継ぎ`); they must stay accepted
mk c9 "$OK_BODY" 28
post c9 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"x\n\n## 結果\n- 済み"}' "$(iw_out O R 5)" >/dev/null
row 'legacy Japanese heading `## 結果` is still accepted' "$(pre c9 $MERGE "$(mi 28)")" allow
mk c10 "$OK_BODY" 29
post c10 mcp__github__issue_write '{"method":"update","owner":"O","repo":"R","issue_number":5,"body":"x\n\n## Notes for next time\n- y"}' "$(iw_out O R 5)" >/dev/null
row '`## Notes for next time` is accepted' "$(pre c10 $MERGE "$(mi 29)")" allow

echo
echo '=== F: the same three stop points through gh api (REST, all a cloud session has) ==='
# The shapes marked (real) are commands that ran, with repo, number, SHA and text replaced; the others are spellings from
# the gh manual (`gh help api`)
SHA=740e96528425ce9c24164ac8e67d2819887bea43
python3 - "$OK_BODY" <<'PY'
import json, sys
json.dump({"title": "t", "head": "feat", "base": "main", "body": sys.argv[1]}, open("pr-ok.json", "w"))
json.dump({"title": "t", "head": "feat", "base": "main", "body": "x"}, open("pr-ng.json", "w"))
PY
# What `POST .../pulls` prints without --jq: the PR as one JSON object, its body (which may name other PRs) after html_url
pr_json() { python3 -c 'import json,sys; n=sys.argv[1]; print(json.dumps({"url":"https://api.github.com/repos/O/R/pulls/"+n,"html_url":"https://github.com/O/R/pull/"+n,"number":int(n),"body":"see https://github.com/O/R/pull/1"}))' "$1"; }
api() { pre "$1" Bash "$(bash_in "$2")"; }
row 'create (real): -f body lacks markers' "$(api f1 "gh api repos/O/R/pulls -f title=t -f head=feat -f base=main -f body='no marker'")" deny
row 'create: -f body has markers' "$(api f1 "gh api repos/O/R/pulls -f title=t -f head=feat -f base=main -f body='$OK_BODY'")" allow
row 'create (real): -F body=@file has markers' "$(api f1 'gh api repos/O/R/pulls -f title=t -f head=feat -f base=main -F body=@body-ok.md --jq .html_url')" allow
row 'create: -X POST -F body=@file lacks markers' "$(api f1 'gh api -X POST repos/O/R/pulls -f title=t -f head=feat -f base=main -F body=@body-ng.md --jq .html_url')" deny
row 'create: -F body=@$F, F set in the command' "$(api f1 'F=body-ok.md; gh api --method=POST "repos/O/R/pulls" -f title=t -f head=feat -f base=main -F body=@$F')" allow
row 'create: -f body=@file sends that text, not the file' "$(api f1 'gh api repos/O/R/pulls -f title=t -f head=feat -f base=main -f body=@body-ok.md')" deny
row 'create: --input file has markers' "$(api f1 'gh api repos/O/R/pulls --input pr-ok.json')" allow
row 'create: --input file lacks markers' "$(api f1 'gh api repos/O/R/pulls --input pr-ng.json')" deny
row 'create: --input - from a heredoc' "$(api f1 "gh api repos/O/R/pulls --input - <<'EOF'
$(cat pr-ok.json)
EOF")" allow
row 'create: --input - from a pipe cannot be checked' "$(api f1 'jq -n "{}" | gh api repos/O/R/pulls --input -')" deny
row 'create: -F body=@file that does not exist cannot be checked' "$(api f1 'gh api repos/O/R/pulls -f title=t -F body=@gone.md')" deny
row 'create: -f body="$BODY" cannot be checked' "$(api f1 'gh api repos/O/R/pulls -f title=t -f body="$BODY"')" deny
row 'create: the method in a variable' "$(api f1 'M=POST; gh api -X "$M" repos/O/R/pulls -f title=t -f body=x')" deny
# The shell fills $BODY in before the assignment in front of gh takes effect, so gh sends the earlier value
row 'create: an assignment in front of gh is not what $BODY holds' "$(api f1 "BODY=x; BODY='$OK_BODY' gh api repos/O/R/pulls -f title=t -f \"body=\$BODY\"")/$(api f1 "BODY='$OK_BODY'; gh api repos/O/R/pulls -f title=t -f \"body=\$BODY\"")" deny/allow
row 'create: no body' "$(api f1 'gh api repos/O/R/pulls -f title=t -f head=feat -f base=main')" deny
row 'create: {owner}/{repo} and repos/$R' "$(api f1 'gh api repos/{owner}/{repo}/pulls -f title=t -f body=x')/$(api f1 'gh api repos/$R/pulls -f title=t -f body=x')" deny/deny
row 'read (real): gh api repos/$R/pulls' "$(api f1 "gh api repos/\$R/pulls --jq '.[].number'")" allow
row 'read: a PR, its files and a filtered list' "$(api f1 'gh api repos/O/R/pulls/9')/$(api f1 "gh api 'repos/O/R/pulls/9/files?per_page=100'")/$(api f1 'gh api "repos/O/R/pulls?state=all&head=O:feat"')" allow/allow/allow
row 'read: -X GET with -f sends a query' "$(api f1 'gh api -X GET repos/O/R/pulls -f state=all')" allow
row 'other writes on a PR (real): PATCH the body, a comment' "$(api f1 'gh api -X PATCH repos/O/R/pulls/9 -F body=@body-ng.md --jq .html_url')/$(api f1 'gh api repos/O/R/issues/9/comments -f body=x')" allow/allow

made() { post "$1" Bash "$(bash_in "gh api repos/O/R/pulls -f title=t -f head=feat -f base=main -F body=@body-ok.md $2")" "$(bash_out "$3")"; }
row 'created (whole JSON printed): next step injected' "$(made f2 '' "$(pr_json 40)")" inject
row '  end without waiting' "$(stop f2)" block
made f3 '' "$(pr_json 41)" >/dev/null
post f3 Monitor '{"command":"gh api repos/O/R/pulls/41/reviews --jq length"}' '"started"' >/dev/null
row '  end after starting to wait for that PR' "$(stop f3)" allow
made f4 '--jq .html_url' 'https://github.com/O/R/pull/42' >/dev/null
row 'created with --jq .html_url: end without waiting' "$(stop f4)" block
made f5 '--jq .number' '43' >/dev/null
row 'created with --jq .number: end without waiting' "$(stop f5)" block
row 'created with --silent: says the wait cannot be checked' "$(ev PostToolUse f6 Bash "$(bash_in 'gh api repos/O/R/pulls --silent -F body=@body-ok.md')" "$(bash_out '')" | grep -q 'names no PR' && echo said || echo silent)" said
post f7 Bash "$(bash_in 'gh api repos/O/R/pulls')" "$(bash_out "[$(pr_json 44)]")" >/dev/null
row 'listing PRs records none of them' "$(stop f7)" allow

MERGE_API="-f merge_method=merge -f sha=$SHA --jq .sha"
row 'merge (real) without `## Result`' "$(api f2 "gh api -X PUT repos/O/R/pulls/40/merge $MERGE_API")" deny
row 'merge (real) with the repo in a variable' "$(api f2 "R=O/R; gh api -X PUT repos/\$R/pulls/40/merge $MERGE_API")" deny
row 'merge-async (real)' "$(api f2 "gh api -X PUT repos/O/R/pulls/40/merge-async -f merge_method=merge -f sha=$SHA -f merge_action=direct_merge --jq .status")" deny
row 'merge spelled --method PUT, -XPUT, with a leading slash' "$(api f2 'gh api --method PUT /repos/O/R/pulls/40/merge')/$(api f2 'gh api -XPUT repos/O/R/pulls/40/merge')" deny/deny
row 'merge with the method in a variable' "$(api f2 'M=PUT; gh api -X "$M" repos/O/R/pulls/40/merge')/$(api f2 'M=GET; gh api -X "$M" repos/O/R/pulls/40/merge')" deny/allow
row 'asking whether it is merged (GET)' "$(api f2 'gh api repos/O/R/pulls/40/merge')" allow
row 'merging another PR' "$(api f2 "gh api -X PUT repos/O/R/pulls/39/merge $MERGE_API")" allow
row '  after it: a reminder about the PR of another session' "$(post f2 Bash "$(bash_in "gh api -X PUT repos/O/R/pulls/39/merge $MERGE_API")" "$(bash_out "$SHA")")" inject
row 'a connector merge of a PR created with gh api' "$(pre f2 $MERGE "$(mi 40)")" deny
post f2 Bash "$(bash_in "gh api repos/O/R/issues/5 --jq .body")" "$(bash_out 'no result yet')" >/dev/null
row 'after reading an issue with no `## Result` (real)' "$(api f2 "gh api -X PUT repos/O/R/pulls/40/merge $MERGE_API")" deny
post f2 Bash "$(bash_in "gh api repos/O/R/issues/5 --jq .body")" "$(bash_out $'x\n\n## Result\nok')" >/dev/null
row 'after reading `## Result` (real: --jq .body)' "$(api f2 "gh api -X PUT repos/O/R/pulls/40/merge $MERGE_API")" allow
post f4 Bash "$(bash_in "gh api repos/O/R/issues/5")" "$(bash_out '{"html_url":"https://github.com/O/R/issues/5","body":"x\n\n## Result\nok"}')" >/dev/null
row 'after reading `## Result` in the whole JSON' "$(api f4 "gh api -X PUT repos/O/R/pulls/42/merge $MERGE_API")" allow
printf 'x\n\n## Result\nok\n' > r2.md
post f5 Bash "$(bash_in "gh api -X PATCH repos/O/R/issues/5 -F body=@r2.md -q .html_url")" "$(bash_out '')" >/dev/null
row 'an update whose output does not show the issue is not recorded' "$(api f5 "gh api -X PUT repos/O/R/pulls/43/merge $MERGE_API")" deny
post f5 Bash "$(bash_in "gh api -X PATCH repos/O/R/issues/5 -F body=@r2.md -q .html_url")" "$(bash_out 'https://github.com/O/R/issues/5')" >/dev/null
row 'after writing `## Result` (real: PATCH -F body=@file)' "$(api f5 "gh api -X PUT repos/O/R/pulls/43/merge $MERGE_API")" allow

echo
echo '=== D: cleanup (SessionStart) ==='
# touch -d is GNU-only (macOS touch lacks it), so set the mtime back with python
python3 -c 'import os,sys,time; t=time.time()-40*86400; os.utime(sys.argv[1],(t,t))' "$CLAUDE_PLUGIN_DATA/dev-flow-gate/c1.json"
printf '{"hook_event_name":"SessionStart","session_id":"s"}' | python3 "$HOOK"
[ -e "$CLAUDE_PLUGIN_DATA/dev-flow-gate/c1.json" ] && r=kept || r=gone
row 'state files older than 30 days are removed' "$r" gone
[ -e "$CLAUDE_PLUGIN_DATA/dev-flow-gate/c2.json" ] && r=kept || r=gone
row 'newer state files are kept' "$r" kept

echo
echo '=== E: broken input does not crash ==='
out=$(printf 'not json' | python3 "$HOOK"; echo "rc=$?")
row 'broken JSON' "$( [ "$out" = 'rc=0' ] && echo quiet || echo noisy)" quiet

rm -rf "$T"
