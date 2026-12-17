#!/bin/bash
# The module map's unit tests (module-map/test_*.py), one verdict row per test. They build small repositories in a temporary folder; npm (for the parser) is the only network use.
cd "$(dirname "$0")/module-map" || exit 1
out=$(python3 -B -m unittest -v 2>&1); rc=$?
echo "$out" | awk '/ \.\.\. / { split($0, p, " [.][.][.] "); n = $1; r = p[2]; sub(/[ \t].*$/, "", r); printf "  %s -> %s (expect ok)\n", n, r }'
[ "$rc" = 0 ] || echo "$out"
echo "$out" | grep -qE '^Ran [1-9][0-9]* tests' && r=yes || r=no
echo "  some tests ran -> $r (expect yes)"
exit "$rc"
