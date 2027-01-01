#!/bin/bash
# Measure git-freshness.py's post-merge-pull: after a merge, does it bring the local merge-target branch up to date?
# Does a GitHub connector merge (mcp__*__merge_pull_request) act only when the cwd's origin is the same repo?
# origin URLs use the github.com form and are redirected to a local bare repo with insteadOf (no network access).
set -u
HOOK="$(cd "$(dirname "$0")/.." && pwd)/hooks/git-freshness.py"
T=$(mktemp -d "${TMPDIR:-/tmp}/pmp.XXXX")
export HOME="$T" GIT_CONFIG_NOSYSTEM=1
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch main
git config --global advice.detachedHead false
git config --global url."file://$T/origin.git".insteadOf https://github.com/O/R.git
# Fake gh (so the real gh doesn't query GitHub). By default it fails = the merge target is unknown. After gh_base it answers
# the REST lookup of PR <number> only, and refuses GraphQL as a cloud session does
mkdir -p "$T/bin"; printf '#!/bin/sh\nexit 1\n' > "$T/bin/gh"; chmod +x "$T/bin/gh"; export PATH="$T/bin:$PATH"
gh_base() {  # gh_base <base branch>
  cat > "$T/bin/gh" <<SH
#!/bin/sh
echo "\$*" > "$T/gh_args"
case "\$1 \$2" in
  "api repos/"*"/pulls/"[0-9]*) echo '{"state":"closed","base":{"ref":"$1"}}' ;;
  "api repos/"*"/pulls?"*"head=o:feat%2Fx") echo '[{"state":"closed","base":{"ref":"$1"}}]' ;;
  "api repos/"*"/pulls?"*"head="*) echo '[]' ;;
  "api repos/"*"/pulls?state=all&per_page=100") echo '[{"state":"open","head":{"ref":"y"},"base":{"ref":"main"}},{"state":"closed","head":{"ref":"fork-x"},"base":{"ref":"$1"}}]' ;;
  *) echo "HTTP 403: GitHub GraphQL is not available from Claude Code sessions" >&2; exit 1 ;;
esac
SH
}
git init -q --bare "$T/origin.git"
git clone -q https://github.com/O/R.git "$T/up" 2>/dev/null
( cd "$T/up" && git commit -q --allow-empty -m init && git push -q origin main )
git clone -q https://github.com/O/R.git "$T/me" 2>/dev/null
advance() { ( cd "$T/up" && git commit -q --allow-empty -m "c$RANDOM" && git push -q origin main ); }
behind() { git -C "$T/me" fetch -q origin main; git -C "$T/me" rev-list --count HEAD..origin/main; }

# run <tool_name> <tool_input(JSON)> [tool_response(JSON)]
run() {
  printf '{"hook_event_name":"PostToolUse","session_id":"s","cwd":"%s","tool_name":"%s","tool_input":%s,"tool_response":%s}' \
    "$T/me" "$1" "$2" "${3:-\"ok\"}" | python3 "$HOOK"
}
# Shape of the connector result ([{"type":"text","text":"{\"sha\":...}"}])
merged() { python3 -c 'import json,sys; print(json.dumps([{"type":"text","text":json.dumps({"sha":sys.argv[1],"merged":True})}]))' "$1"; }
res() { case "$1" in *⚠️*) echo warned ;; *Auto-pulled*) echo pulled ;; '') echo silent ;; *) echo other ;; esac; }
row() { printf '  %-58s -> %-7s (expect %s)\n' "$1" "$2" "$3"; }

advance
row 'after gh pr merge, pull if main is behind' "$(res "$(run Bash '{"command":"gh pr merge 3 --squash"}')")" pulled
row 'say nothing once caught up' "$(res "$(run Bash '{"command":"gh pr merge 3 --squash"}')")" silent
# A tag named origin/main on the old local commit must not stand in for the remote-tracking branch
git -C "$T/me" tag origin/main HEAD
advance; sha=$(git -C "$T/up" rev-parse HEAD)
row 'connector merge with a tag origin/main on an old commit' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"R","pullNumber":3}' "$(merged "$sha")")")" pulled
git -C "$T/me" tag -d origin/main >/dev/null
advance
row 'connector merge (same repo, owner case ignored)' "$(res "$(run mcp__github__merge_pull_request '{"owner":"o","repo":"r","pullNumber":3}')")" pulled
advance
row 'connector merge (another repo) leaves the checkout alone' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"other","pullNumber":3}')")" silent
row '  main stays behind then' "$( [ "$(behind)" -gt 0 ] && echo behind || echo synced)" behind
row 'other connector tools are ignored' "$(res "$(run mcp__github__pull_request_read '{"owner":"O","repo":"R","pullNumber":3}')")" silent
( cd "$T/up" && echo a > README && git add README && git commit -q -m readme && git push -q origin main )
git -C "$T/me" pull -q --ff-only origin main
echo local > "$T/me/README"   # local uncommitted change
( cd "$T/up" && echo b > README && git commit -q -am readme2 && git push -q origin main )
row 'local changes blocking ff: leave alone and report' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"R","pullNumber":4}')")" warned
git -C "$T/me" checkout -q -b feat
row 'does nothing on a branch other than the target (main)' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"R","pullNumber":4}')")" silent

# A PR whose merge target is develop (different from the default branch main)
git -C "$T/me" checkout -q -f main && git -C "$T/me" checkout -q -- . 2>/dev/null
( cd "$T/up" && git pull -q origin main && git checkout -q -b develop && git commit -q --allow-empty -m d0 && git push -q origin develop )
git -C "$T/me" fetch -q origin && git -C "$T/me" checkout -q -b develop origin/develop
adv_dev() { ( cd "$T/up" && git commit -q --allow-empty -m "d$RANDOM" && git push -q origin develop && git rev-parse HEAD ); }
sha=$(adv_dev)
row 'develop checked out, merged into develop (connector)' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"R","pullNumber":5}' "$(merged "$sha")")")" pulled
sha=$(adv_dev)
git -C "$T/me" checkout -q main
row 'main checked out, merged into develop (connector)' "$(res "$(run mcp__github__merge_pull_request '{"owner":"O","repo":"R","pullNumber":6}' "$(merged "$sha")")")" silent
git -C "$T/me" checkout -q develop
gh_base develop
row 'gh pr merge (GitHub says the target is develop)' "$(res "$(run Bash '{"command":"gh pr merge 6 --merge"}')")" pulled
adv_dev >/dev/null
printf '#!/bin/sh\nexit 1\n' > "$T/bin/gh"
row 'if the lookup fails, treat as the default branch (main)' "$(res "$(run Bash '{"command":"gh pr merge 7"}')")" silent
row 'gh pr merge -R another repo leaves the checkout alone' "$(res "$(run Bash '{"command":"gh pr merge 7 -R O/other"}')")" silent
gh_base develop
row 'gh pr merge -R github.com/O/R (same repo with host)' "$(res "$(run Bash '{"command":"gh pr merge 7 -R github.com/O/R"}')")" pulled
adv_dev >/dev/null
row 'gh pr merge -R otherhost/O/R leaves the checkout alone' "$(res "$(run Bash '{"command":"gh pr merge 8 -R ghe.example.com/O/R"}')")" silent

row 'gh pr merge <URL of a PR in another repo>: no change' "$(res "$(run Bash '{"command":"gh pr merge https://github.com/O/other/pull/9"}')")" silent
row 'gh pr merge <URL of a PR in the same repo>' "$(res "$(run Bash '{"command":"gh pr merge https://github.com/O/R/pull/9"}')")" pulled

# A PR named by its branch, and one that is not named (the branch checked out has no PR here: the default branch, main)
adv_dev >/dev/null
row 'gh pr merge <branch> looks the PR up by its head' "$(res "$(run Bash '{"command":"gh pr merge feat/x --squash"}')")" pulled
adv_dev >/dev/null
row 'gh pr merge <branch of a fork>' "$(res "$(run Bash '{"command":"gh pr merge fork-x --squash"}')")" pulled
adv_dev >/dev/null
row 'gh pr merge with no PR for the branch checked out' "$(res "$(run Bash '{"command":"gh pr merge --squash"}')")" silent

# Merges through gh api. The command shapes are those of real merges (repo, number and SHA replaced)
H=740e96528425ce9c24164ac8e67d2819887bea43
api() { python3 -c 'import json,sys; print(json.dumps({"command": sys.argv[1]}))' "$1"; }
out() { python3 -c 'import json,sys; print(json.dumps({"stdout": sys.argv[1], "stderr": ""}))' "$1"; }
row 'gh api GET pulls/<n>/merge (asks whether it is merged)' "$(res "$(run Bash "$(api 'gh api repos/O/R/pulls/7/merge')")")" silent
row 'gh api PUT merge of a PR in another repo' "$(res "$(run Bash "$(api "gh api -X PUT repos/O/other/pulls/7/merge -f merge_method=merge -f sha=$H --jq .sha")")")" silent
row 'gh api PUT merge on another host' "$(res "$(run Bash "$(api "gh api --hostname ghe.example.com -X PUT repos/O/R/pulls/7/merge")")")" silent
row 'gh api PUT merge' "$(res "$(run Bash "$(api "gh api -X PUT repos/O/R/pulls/7/merge -f merge_method=merge -f sha=$H --jq .sha")")")" pulled
adv_dev >/dev/null
row 'gh api PUT merge split over lines' "$(res "$(run Bash "$(api "gh api -X PUT \\
  repos/O/R/pulls/7/merge \\
  -f merge_method=merge")")")" pulled
adv_dev >/dev/null
row 'gh api PUT merge-async' "$(res "$(run Bash "$(api "gh api -X PUT repos/O/R/pulls/7/merge-async -f merge_method=merge -f sha=$H -f merge_action=direct_merge --jq .status")")")" pulled
sha=$(adv_dev)
LOOP='gh api -X PUT repos/$R/pulls/$n/merge -f merge_method=merge -f sha=$sha --jq .sha'
row 'gh api PUT merge with variables, the output names a commit of no branch here' "$(res "$(run Bash "$(api "$LOOP")" "$(out "$H")")")" silent
row 'gh api PUT merge with variables, the output names the merge commit' "$(res "$(run Bash "$(api "$LOOP")" "$(out "$sha")")")" pulled

# A GitHub Enterprise clone, pointed at with -R OWNER/REPO without the host
gh_base develop
git config --global --add url."file://$T/origin.git".insteadOf https://ghe.example.com/O/R.git
git -C "$T/me" remote set-url origin https://ghe.example.com/O/R.git
adv_dev >/dev/null
row 'GHE clone: gh pr merge -R O/R (host omitted)' "$(res "$(run Bash '{"command":"gh pr merge 11 -R O/R"}')")" pulled
adv_dev >/dev/null
row 'GHE clone: gh pr merge with no -R' "$(res "$(run Bash '{"command":"gh pr merge 11"}')")" pulled
row '  asks the clone host' "$(grep -q -- '--hostname ghe.example.com' "$T/gh_args" && echo ghe || echo default)" ghe
git config --global --add url."file://$T/origin.git".insteadOf https://github.company.example/O/R.git
git -C "$T/me" remote set-url origin https://github.company.example/O/R.git
run Bash '{"command":"gh pr merge 11"}' >/dev/null
row '  another host whose name contains github.com' "$(grep -q -- '--hostname github.company.example' "$T/gh_args" && echo ghe || echo default)" ghe
git -C "$T/me" remote set-url origin git@github.com-work:O/R.git
run Bash '{"command":"gh pr merge 11"}' >/dev/null
row '  an ssh alias of github.com is not passed as a host' "$(grep -q -- '--hostname' "$T/gh_args" && echo passed || echo default)" default
git -C "$T/me" remote set-url origin https://github.com/O/R.git

# The default branch was changed to develop on origin (local origin/HEAD stays main; fetch doesn't update it)
printf '#!/bin/sh\nexit 1\n' > "$T/bin/gh"
git -C "$T/origin.git" symbolic-ref HEAD refs/heads/develop
adv_dev >/dev/null
row '  local origin/HEAD is still the old one (main)' "$(git -C "$T/me" symbolic-ref --short refs/remotes/origin/HEAD | sed 's#^origin/##')" main
row 'target unknown: use the current origin default (develop)' "$(res "$(run Bash '{"command":"gh pr merge 10"}')")" pulled

# origin unreachable: the local origin/HEAD (develop) is used even with a tag origin/develop on an old commit.
# Local develop is behind the remote-tracking develop, and the pull fails offline, so it warns
adv_dev >/dev/null; git -C "$T/me" fetch -q origin develop
git -C "$T/me" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/develop
git -C "$T/me" tag origin/develop HEAD
git -C "$T/me" remote set-url origin "file://$T/gone.git"
row 'origin unreachable, tag origin/develop: compare with the remote branch' "$(res "$(run Bash '{"command":"gh pr merge 12"}')")" warned

rm -rf "$T"
