#!/usr/bin/env python3
"""Keeps the published map from falling behind. One script for three events.

  PostToolUse   after a command or tool that merges a PR: when the default branch now has something the map does not
                show, mark "refresh pending" with that commit and this session
  Stop          ask once per marked commit to refresh. The mark is written before asking, so it can never loop
  SessionStart  say how many merges the map is behind (merged on GitHub's site, or the request was not followed)

Does nothing unless this machine has recorded a published map of the repository (map.py published) and its settings
file is there, and returns before any fetch otherwise. A repository that holds several projects has one map per
project, and each is followed on its own. Whether a PR was merged is read from origin, not from the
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
    maps = top and repo.published_maps(top)
    if not maps:
        return
    option = os.environ.get("CLAUDE_PLUGIN_OPTION_MODULE_MAP_SETTINGS", "")
    branch = repo.default_branch(top)
    if not branch:
        return

    def settings(state, commit):
        """The settings of a map's project at commit, or None when they are absent or not a JSON object."""
        try:
            config = json.loads(repo.read_config(top, option, state.get("project", "."), commit)[0] or "null")
        except ValueError:
            return None
        return config if isinstance(config, dict) else None

    # A map was published here, so fetch before reading the settings: they may have come back on the default branch
    if event != "Stop":
        repo.fetch(top, branch, timeout=15 if event == "SessionStart" else 30)
    tip = repo.tip(top, branch)
    if not tip:
        return
    asks = []
    for d, state in maps:
        config, project = settings(state, tip), state.get("project", ".")
        if config is None:
            continue
        name = "the module map" + ("" if project == "." else f" of {project}") + (f" ({config['artifact']})" if config.get("artifact") else "")
        pending = state.get("pending")

        if event == "Stop":
            if pending and pending["session"] == inp.get("session_id") and state.get("asked") != pending["commit"]:
                state["asked"] = pending["commit"]
                repo.save(d, "state.json", state)
                asks.append(name)
            continue

        behind = repo.merges_since(top, state["published"], tip, state["watch"])
        if event == "PostToolUse":
            # Only what was merged since the last mark: an earlier merge the user chose not to refresh is not asked again
            if (repo.merges_since(top, pending["commit"], tip, state["watch"]) if pending else behind) != 0:
                state["pending"] = {"commit": tip, "session": inp.get("session_id")}
                repo.save(d, "state.json", state)
        elif behind != 0:
            many = "an unknown number of merges" if behind is None else f"{behind} merge{'s' if behind > 1 else ''}"
            print(f"[module-map] {name[0].upper() + name[1:]} is {many} behind origin/{branch}: it shows {state['published'][:8]}, "
                  f"the branch is at {tip[:8]}. Tell the user, and offer to refresh it with the module-map skill.")
        elif pending:
            print(f"[module-map] The last refresh of {name} could not measure everything. Tell the user, and offer to "
                  "run it again with the module-map skill.")

    if asks:
        print(json.dumps({"decision": "block", "reason":
            f"[module-map] A PR was merged in this session (origin/{branch} is now {tip[:8]}) and {' and '.join(asks)} "
            f"{'does' if len(asks) == 1 else 'do'} not show it yet. Refresh {'it' if len(asks) == 1 else 'each'} with the "
            "module-map skill, unless the user said not to. This is asked once."}))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # a map must never get in the way of the session
        print(f"module-map: {e}", file=sys.stderr)
