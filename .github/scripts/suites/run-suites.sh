#!/bin/bash
# Run plugins/<name>/tests/run-all.sh for each name given; fail on a non-zero exit or any mismatch.
# Shared by ci.yml (ubuntu, per shard) and macos.yml (all suites).
fail=0
for p in "$@"; do
  t=plugins/$p/tests/run-all.sh
  echo "::group::$t"
  rc=0; out=$(bash "$t" 2>&1) || rc=$?   # print the output before judging, even on failure
  echo "$out"
  echo "::endgroup::"
  if [ "$rc" != 0 ]; then echo "::error::$t exited with $rc"; fail=1; fi
  echo "$out" | grep -qE '/ 0 mismatches ====' || { echo "::error::$t reported mismatches"; fail=1; }
done
exit $fail
