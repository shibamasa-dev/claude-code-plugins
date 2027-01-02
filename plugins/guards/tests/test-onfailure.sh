#!/bin/bash
# hooks.json: a guard that cannot run blocks Bash, and only Bash. onFailure: "block" belongs on the PreToolUse "Bash"
# hook and nowhere else: on Write it would also stop the tool needed for repairs, and the GitHub connector entry
# (publish-guard) must never block on its own errors.
set -u
export HOOKS_JSON="$(cd "$(dirname "$0")/.." && pwd)/hooks/hooks.json"

echo '=== onFailure per hooks.json entry ==='
python3 - <<'PY'
import json, os
found_bash = False
for event, groups in json.load(open(os.environ["HOOKS_JSON"]))["hooks"].items():
    for group in groups:
        matcher = group.get("matcher", "")
        is_bash = (event, matcher) == ("PreToolUse", "Bash")
        found_bash = found_bash or is_bash
        for hook in group["hooks"]:
            # Claude Code reads the key on the hook itself, so one on the matcher group is a mistake
            got = "misplaced" if "onFailure" in group else hook.get("onFailure", "unset")
            print("  %s [%s] -> %s (expect %s)" % (event, matcher[:40], got, "block" if is_bash else "unset"))
print("  PreToolUse has a Bash entry -> %s (expect True)" % found_bash)
PY
