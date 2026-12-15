#!/bin/bash
# The unit tests (test_*.py), one verdict row per test. They use a fake App Server: no Codex CLI, sign-in or network.
cd "$(dirname "$0")" || exit 1
out=$(python3 -B -m unittest -v 2>&1); rc=$?
echo "$out" | awk '/ \.\.\. / { split($0, p, " [.][.][.] "); n = $1; r = p[2]; sub(/[ \t].*$/, "", r); printf "  %s -> %s (expect ok)\n", n, r }'
[ "$rc" = 0 ] || echo "$out"
echo "$out" | grep -qE '^Ran [1-9][0-9]* tests' && r=yes || r=no
echo "  some tests ran -> $r (expect yes)"
exit "$rc"
