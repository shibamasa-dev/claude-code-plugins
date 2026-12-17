#!/usr/bin/env python3
"""Keeps the published map from falling behind. One script for three events.

  PostToolUse   after a command or tool that merges a PR: when the default branch now has something the map does not
                show, mark "refresh pending" with that commit and this session
  Stop          ask once per marked commit to refresh. The mark is written before asking, so it can never loop
  SessionStart  say how many merges the map is behind (merged on GitHub's site, or the request was not followed)

Does nothing unless the repository has the settings file and this machine has recorded a published map (map.py
published), and returns before any fetch otherwise. Whether a PR was merged is read from origin, not from the
command's output. A merge counts when it touches what the published page was built from (map.py published records
it): the mapped folder, the design map, the dependency rules or the settings file.
"""
import json
import os
import re
import sys

MERGE = re.compile(r"\bgh\b.*\bmerge\b", re.S)


def main():
    inp = json.load(sys.stdin)
    event, tool = inp.get("hook_event_name"), inp.get("tool_name", "")
    if event == "PostToolUse" and tool == "Bash" and not MERGE.search((inp.get("tool_input") or {}).get("command") or ""):
        return
    if event == "Stop" and inp.get("stop_hook_active"):
        return  # asked again at the next stop

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "module-map", "scripts"))
    import repo
    top = repo.toplevel(inp.get("cwd") or os.getcwd())
    state = top and repo.load(top, "state.json")
    if not state or not state.get("published"):
        return
    option = os.environ.get("CLAUDE_PLUGIN_OPTION_MODULE_MAP_SETTINGS", "")
    branch = repo.default_branch(top)
    if not branch or repo.read_config(top, option, repo.tip(top, branch))[0] is None:
        return
    if event != "Stop":
        repo.fetch(top, branch, timeout=15 if event == "SessionStart" else 30)
    tip = repo.tip(top, branch)
    text, _ = repo.read_config(top, option, tip)
    if not tip or text is None:
        return
    config = json.loads(text)
    at = f" ({config['artifact']})" if config.get("artifact") else ""
    pending = state.get("pending")

    if event == "Stop":
        if not pending or pending["session"] != inp.get("session_id") or state.get("asked") == pending["commit"]:
            return
        state["asked"] = pending["commit"]
        repo.save(top, "state.json", state)
        print(json.dumps({"decision": "block", "reason":
            f"[module-map] A PR was merged in this session (origin/{branch} is now {pending['commit'][:8]}) and the module map{at} "
            "does not show it yet. Refresh it with the module-map skill, unless the user said not to. This is asked once."}))
        return

    behind = repo.merges_since(top, state["published"], tip, state["watch"])
    if event == "PostToolUse":
        if behind != 0:
            state["pending"] = {"commit": tip, "session": inp.get("session_id")}
            repo.save(top, "state.json", state)
    elif behind != 0:
        many = "an unknown number of merges" if behind is None else f"{behind} merge{'s' if behind > 1 else ''}"
        print(f"[module-map] The module map{at} is {many} behind origin/{branch}: it shows {state['published'][:8]}, the branch is at "
              f"{tip[:8]}. Tell the user, and offer to refresh it with the module-map skill.")
    elif pending:
        print(f"[module-map] The last refresh of the module map{at} could not measure everything. Tell the user, and offer to "
              "run it again with the module-map skill.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a map must never get in the way of the session
        print(f"module-map: {e}", file=sys.stderr)
