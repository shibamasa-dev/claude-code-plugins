#!/usr/bin/env python3
"""PreToolUse guard for the rule-test-check extractor: it may read the design document and nothing else.

The extractor turns a design document into rules. If it could read the code or the tests, it would write
rules that repeat what the code does, and a gap between design and code would vanish from the report. Its
agent definition allows only Read and Write; this hook narrows those to two files of one run:

  Read   <repo>/.context/testing/rule-test-check/<run>/design.txt   (the numbered copy rtc.py start writes)
  Write  <repo>/.context/testing/rule-test-check/<run>/rules.json

Other file, shell and web tools are denied for that agent too (its tool list allows only Read and Write in
the first place), and so is anything the hook can't read clearly. Calls from every other agent and from
the main session pass straight through (the hook checks `agent_type` first and exits).
"""
import json
import os
import re
import sys

AGENT = "rule-extractor"
RUN_DIR = r"/\.context/testing/rule-test-check/[^/]+/"
ALLOWED = {"Read": re.compile(RUN_DIR + r"design\.txt$"), "Write": re.compile(RUN_DIR + r"rules\.json$")}


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return  # can't tell which agent called; the agent's own tool list still holds
    agent = data.get("agent_type") or ""
    if agent != AGENT and not agent.endswith(":" + AGENT):
        return
    try:
        check(data)
    except Exception as e:  # anything unexpected about the extractor's call is refused, not let through
        deny(f"The rule extractor's call could not be checked ({type(e).__name__}).")


def check(data):
    tool = data.get("tool_name", "")
    pattern = ALLOWED.get(tool)
    if not pattern:
        deny(f"The rule extractor may only Read design.txt and Write rules.json of its run, not use {tool}.")
    raw = (data.get("tool_input") or {}).get("file_path") or ""
    if not os.path.isabs(raw):
        raw = os.path.join(data.get("cwd") or os.getcwd(), raw)
    if os.path.islink(raw):
        deny("The rule extractor may not read or write through a symbolic link.")
    path = os.path.join(os.path.realpath(os.path.dirname(raw)), os.path.basename(raw))
    if not pattern.search(path):
        deny("The rule extractor sees only the design document: Read the run's design.txt and Write its "
             f"rules.json. Refused: {raw}")
    if tool == "Write" and not os.path.isfile(os.path.join(os.path.dirname(path), "design.txt")):
        deny("rules.json goes next to the run's design.txt.")


if __name__ == "__main__":
    main()
