#!/bin/bash
# Live check of skills/pr-review-triage/scripts/classify.sh: light vs heavy for real diffs.
# Each case is a branch in a throwaway clone of a local bare remote: real files, real commits, fed to the script the way
# SKILL.md step 2 does (`git diff --numstat origin/<base>...HEAD | bash classify.sh`). classify.sh calls neither gh nor
# git, so no fake gh is needed. HOME and XDG_CONFIG_HOME point at a temp directory and inherited GIT_DIR-style variables are
# unset, so no outside repository or global git config (renames, quotepath, ignores) leaks in;
# no network is used.
# Expected results come from SKILL.md step 2: heavy for a non-document file (no extension included) or a binary, a
# document under skills/ hooks/ agents/ commands/ rules/ .github/ or named SKILL.md / CLAUDE.md / AGENTS.md, more than
# 200 changed lines (added + deleted), or an empty diff; light for everything else. The "review it heavier" request and
# the review:light label are steps the skill takes around the script, not inputs to it, so they have no rows here.
# A rename is judged by its new name (classify.sh's own comment; the skill does not say): those rows are implementation-derived.
set -u
CL="$(cd "$(dirname "$0")/.." && pwd)/skills/pr-review-triage/scripts/classify.sh"
T=$(mktemp -d "${TMPDIR:-/tmp}/classify.XXXX") || exit 1
trap 'rm -rf "$T"' EXIT
# Drop a repository or config inherited from the caller (GIT_DIR from a git hook, XDG or GIT_CONFIG_GLOBAL config)
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_GLOBAL
export HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.invalid GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.invalid
mkdir -p "$HOME"
row() { printf '  %-62s -> %-5s (expect %s)\n' "$1" "$2" "$3"; }

git init -q --bare "$T/remote.git"
git -C "$T/remote.git" symbolic-ref HEAD refs/heads/main
R="$T/work"; git clone -q "$T/remote.git" "$R" 2>/dev/null
(cd "$R" && git checkout -q -b main && echo base > README.md && seq 1 300 > docs-long.md && mkdir -p docs \
  && echo guide > docs/guide.md && git add -A && git commit -qm init && git push -q -u origin main) \
  || { echo 'setup: could not push the base commit'; exit 1; }

# case <name>: start branch <name> from origin/main (the shell body that follows edits and commits in $R)
case_() { git -C "$R" checkout -q -B "$1" origin/main; }
commit() { git -C "$R" add -A && git -C "$R" commit -qm "$1" --allow-empty; }
# verdict: line 1 of classify.sh's output for the current branch's diff against origin/main
verdict() { (cd "$R" && git diff --numstat origin/main...HEAD | bash "$CL" | head -1); }
is() { [ "$1" = "$2" ] && echo ok || echo "bad: $1"; }

echo '=== documents only ==='
for ext in md markdown txt rst adoc; do
  case_ "doc-$ext"; echo x > "$R/docs/note.$ext"; commit "doc $ext"
  row "a new .$ext document: light" "$(is "$(verdict)" light)" ok
done
case_ doc-near-skills; echo x > "$R/docs/skills-guide.md"; commit near
row 'docs/skills-guide.md (skills in a name, not a directory): light' "$(is "$(verdict)" light)" ok
# Derived from classify.sh, not the skill: "skills/ in the path" is read as a whole directory name, so myskills/ is not it
case_ doc-near-dir; mkdir -p "$R/docs/myskills"; echo x > "$R/docs/myskills/notes.md"; commit near
row 'docs/myskills/notes.md (a directory ending in skills): light' "$(is "$(verdict)" light)" ok
case_ doc-near-name; echo x > "$R/docs/CLAUDE-notes.md"; commit near
row 'docs/CLAUDE-notes.md (not exactly CLAUDE.md): light' "$(is "$(verdict)" light)" ok

echo
echo '=== non-document files ==='
case_ code; echo 'print(1)' > "$R/tool.py"; commit code
row 'a .py file: heavy' "$(is "$(verdict)" heavy)" ok
case_ config; echo '{}' > "$R/settings.json"; commit config
row 'a .json config file: heavy' "$(is "$(verdict)" heavy)" ok
case_ noext; echo '*.log' > "$R/.gitignore"; commit noext
row 'a file with no extension (.gitignore): heavy' "$(is "$(verdict)" heavy)" ok
case_ binary; printf 'a\000b' > "$R/docs/data.txt"; commit binary
row 'a binary file with a document extension: heavy' "$(is "$(verdict)" heavy)" ok

echo
echo '=== behavior-defining documents ==='
for d in skills hooks agents commands rules .github; do
  case_ "path-${d#.}"; mkdir -p "$R/$d"; echo x > "$R/$d/x.md"; commit "path $d"
  row "a document under $d/: heavy" "$(is "$(verdict)" heavy)" ok
done
case_ path-nested; mkdir -p "$R/plugins/p/skills/s"; echo x > "$R/plugins/p/skills/s/notes.md"; commit nested
row 'a document under a nested skills/ directory: heavy' "$(is "$(verdict)" heavy)" ok
for n in SKILL.md CLAUDE.md AGENTS.md; do
  case_ "name-${n%.md}"; echo x > "$R/docs/$n"; commit "name $n"
  row "docs/$n (named, outside those directories): heavy" "$(is "$(verdict)" heavy)" ok
done

echo
echo '=== changed lines (added + deleted) ==='
case_ lines-200; seq 1 200 > "$R/docs/new.md"; commit 200
row '200 added lines: light' "$(is "$(verdict)" light)" ok
case_ lines-201; seq 1 201 > "$R/docs/new.md"; commit 201
row '201 added lines: heavy' "$(is "$(verdict)" heavy)" ok
# docs-long.md has lines 1..300: keep 1..200 (lines 201..300 deleted) and append new lines
case_ lines-mixed-200; (cd "$R" && seq 1 200 > docs-long.md && seq 1 100 | sed 's/^/n/' >> docs-long.md); commit mixed
row '100 deleted + 100 added in one file (200): light' "$(is "$(verdict)" light)" ok
case_ lines-mixed-201; (cd "$R" && seq 1 200 > docs-long.md && seq 1 101 | sed 's/^/n/' >> docs-long.md); commit mixed
row '100 deleted + 101 added in one file (201): heavy' "$(is "$(verdict)" heavy)" ok
case_ lines-split; seq 1 150 > "$R/docs/a.md"; seq 1 51 > "$R/docs/b.md"; commit split
row '150 + 51 lines across two documents (201): heavy' "$(is "$(verdict)" heavy)" ok

echo
echo '=== renames (judged by the new name) ==='
# `git mv` with no content change: git diff --numstat (renames on by default) prints `old => new` or `dir/{old => new}`
case_ ren-doc-to-code; git -C "$R" mv docs/guide.md docs/guide.py; commit ren
row 'docs/guide.md renamed to docs/guide.py: heavy' "$(is "$(verdict)" heavy)" ok
case_ ren-doc-to-doc; git -C "$R" mv docs/guide.md docs/manual.md; commit ren
row 'docs/guide.md renamed to docs/manual.md: light' "$(is "$(verdict)" light)" ok
case_ ren-into-skills; mkdir -p "$R/skills"; git -C "$R" mv docs/guide.md skills/guide.md; commit ren
row 'docs/guide.md moved to skills/guide.md: heavy' "$(is "$(verdict)" heavy)" ok
row '  ...numstat really printed rename notation' "$(is "$(cd "$R" && git diff --numstat origin/main...HEAD | grep -c ' => ')" 1)" ok

echo
echo '=== non-ASCII paths (git quotes them: core.quotepath is on by default) ==='
case_ ja-docs; mkdir -p "$R/資料"; echo x > "$R/資料/手順書.md"; echo x > "$R/docs/設計メモ.md"; commit ja
row 'documents with Japanese paths only: light' "$(is "$(verdict)" light)" ok
row '  ...numstat really printed both paths in quotes' "$(is "$(cd "$R" && git diff --numstat origin/main...HEAD | grep -c '"$')" 2)" ok
case_ ja-ren-doc; git -C "$R" mv docs/guide.md docs/手引き.md; commit ja
row 'docs/guide.md renamed to a Japanese .md: light' "$(is "$(verdict)" light)" ok
case_ ja-ren-code; git -C "$R" mv docs/guide.md docs/手引き.py; commit ja
row 'docs/guide.md renamed to a Japanese .py: heavy' "$(is "$(verdict)" heavy)" ok
case_ ja-code; echo 'print(1)' > "$R/docs/集計.py"; commit ja
row 'a .py file with a Japanese name: heavy' "$(is "$(verdict)" heavy)" ok
for d in skills .github; do
  case_ "ja-path-${d#.}"; mkdir -p "$R/$d"; echo x > "$R/$d/手順書.md"; commit ja
  row "a document with a Japanese name under $d/: heavy" "$(is "$(verdict)" heavy)" ok
done
case_ ja-arrow; mkdir -p "$R/skills"; echo x > "$R/skills/手順 => メモ.md"; commit ja
row 'a new Japanese name with " => " in it, under skills/: heavy' "$(is "$(verdict)" heavy)" ok
case_ ja-arrow-ren; mkdir -p "$R/skills"; git -C "$R" mv docs/guide.md "skills/手順 => メモ.md"; commit ja
row 'docs/guide.md renamed to that name: heavy' "$(is "$(verdict)" heavy)" ok
case_ ja-ren-ascii; git -C "$R" mv docs/guide.md docs/手引き.md; commit ja; git -C "$R" branch -qf ja-base
git -C "$R" mv docs/手引き.md docs/guide.py; commit ja
row 'a Japanese .md renamed to an ASCII .py: heavy' "$(is "$(cd "$R" && git diff --numstat ja-base HEAD | bash "$CL" | head -1)" heavy)" ok
case_ ja-named; mkdir -p "$R/資料"; echo x > "$R/資料/SKILL.md"; commit ja
row 'SKILL.md in a Japanese directory: heavy' "$(is "$(verdict)" heavy)" ok

echo
echo '=== empty diff ==='
case_ empty; commit empty
row 'a branch whose diff is empty: heavy' "$(is "$(verdict)" heavy)" ok
