#!/bin/bash
# Runs the postcount.py unit tests (social-post) and prints one verdict row per test (run-all.sh tallies them).
cd "$(dirname "$0")" || exit 1
out=$(python3 -I test_postcount.py 2>&1); rc=$?
printf '%s\n' "$out" | awk '
  / \.\.\. ok$/ { sub(/ \.\.\. ok$/, ""); printf "  %s -> ok (expect ok)\n", $0 }
  / \.\.\. (FAIL|ERROR)$/ { sub(/ \.\.\. (FAIL|ERROR)$/, ""); printf "  %s -> failed (expect ok)\n", $0 }'
[ "$rc" = 0 ] || printf '%s\n' "$out"
exit "$rc"
