#!/bin/bash
# Checks against the real Codex CLI, in throwaway CODEX_HOMEs: no sign-in, no GPT answer. Not run by CI, which has no codex.
cd "$(dirname "$0")" || exit 1
rc=0
for s in live_smoke.py live_threads.py; do
  echo; echo "▼ $s"
  python3 -B "$s" && r=ok || { r=failed; rc=1; }
  echo "  $s -> $r (expect ok)"
done
exit "$rc"
