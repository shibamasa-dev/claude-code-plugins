#!/usr/bin/env python3
"""Log of cases the enterprise-map skill does not cover yet.

  gaplog.py add  --kind <framework|table|source|other> --name <generic-name>
  gaplog.py list
  gaplog.py done --kind <kind> --name <generic-name> --to <project|user|public>

An entry is a date, a kind and a name, and nothing else: the log outlives the engagement, so there is no field for free
text. The name is a general term (hospital-processes, batch-schedule), never a client, system, department or project.
The script can only check its form; that the name is general is up to the caller. The same case is logged once a day.

Log: <data>/enterprise-map/gaps.jsonl. <data> is $CLAUDE_PLUGIN_DATA when it names this plugin's own directory
(consulting or consulting-<marketplace>), otherwise ~/.claude/state/consulting.

list prints "open <kind> <name>: <count> (<dates>)" per case, and "candidate <kind> <name>: <count>" for one that
reached the threshold. Exit status: 0 done, 1 nothing matched, 2 wrong input or an unreadable log.
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import sys

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

PLUGIN = "consulting"
FEATURE = "enterprise-map"
KINDS = ("framework", "table", "source", "other")
SCOPES = ("project", "user", "public")
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+){0,3}")  # up to four words: room for a term, not for a sentence
NAME_MAX = 40
PROMOTE_AT = 3


def data_root():
    data = os.environ.get("CLAUDE_PLUGIN_DATA", "").strip()
    name = os.path.basename(os.path.normpath(data)) if data else ""
    if name == PLUGIN or name.startswith(PLUGIN + "-"):
        return data
    return os.path.join(os.path.expanduser("~"), ".claude", "state", PLUGIN)


def log_path():
    return os.path.join(data_root(), FEATURE, "gaps.jsonl")


@contextlib.contextmanager
def lock():
    """One writer at a time for a whole read-modify-write: sessions share the data directory."""
    path = log_path() + ".lock"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        else:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)
            else:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def parse(line):
    e = json.loads(line)
    fields = ["date", "kind", "name"]
    if isinstance(e, dict) and "promoted" in e:
        fields += ["promoted", "promoted_to"]
    if not isinstance(e, dict) or not all(isinstance(e.get(k), str) for k in fields):
        raise ValueError("needs the text fields %s" % ", ".join(fields))
    return e


def load():
    try:
        with open(log_path(), encoding="utf-8") as f:
            return [parse(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []
    except ValueError as e:
        print("error: %s has a line that is not JSON or not an entry (%s); fix or remove that line" % (log_path(), e), file=sys.stderr)
        sys.exit(2)


def save(entries):
    tmp = "%s.%d.tmp" % (log_path(), os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(e) + "\n" for e in entries)
    os.replace(tmp, log_path())


def is_open(e, kind, name):
    return e["kind"] == kind and e["name"] == name and not e.get("promoted")


def generic_name(value):
    if len(value) > NAME_MAX or not NAME.fullmatch(value):
        raise argparse.ArgumentTypeError(
            "use a general English term of one to four words, lowercase and joined by '-' (hospital-processes)")
    return value


def cmd_add(args):
    today = datetime.date.today().isoformat()
    with lock():
        entries = load()
        if any(is_open(e, args.kind, args.name) and e["date"] == today for e in entries):
            print("already logged today: %s %s" % (args.kind, args.name))
            return 0
        save(entries + [{"date": today, "kind": args.kind, "name": args.name}])
    print("logged: %s %s" % (args.kind, args.name))
    return 0


def cmd_list(_args):
    entries = load()
    cases = {}
    for e in entries:
        if not e.get("promoted"):
            cases.setdefault((e["kind"], e["name"]), []).append(e["date"])
    if not cases:
        print("no open cases (%s)" % log_path())
        return 0
    for (kind, name), dates in sorted(cases.items()):
        print("open %s %s: %d (%s)" % (kind, name, len(dates), ", ".join(sorted(dates))))
    for (kind, name), dates in sorted(cases.items()):
        if len(dates) >= PROMOTE_AT:
            print("candidate %s %s: %d" % (kind, name, len(dates)))
            for e in entries:
                if e.get("promoted") and (e["kind"], e["name"]) == (kind, name):
                    print("  promoted before: %s to %s" % (e["promoted"], e["promoted_to"]))
    return 0


def cmd_done(args):
    today = datetime.date.today().isoformat()
    marked = 0
    with lock():
        entries = load()
        for e in entries:
            if is_open(e, args.kind, args.name):
                e["promoted"], e["promoted_to"] = today, args.to
                marked += 1
        if marked:
            save(entries)
    if not marked:
        print("error: no open case matches %s %s" % (args.kind, args.name), file=sys.stderr)
        return 1
    print("promoted to %s: %d" % (args.to, marked))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("add", "done"):
        p = sub.add_parser(name)
        p.add_argument("--kind", required=True, choices=KINDS)
        p.add_argument("--name", required=True, type=generic_name)
        if name == "done":
            p.add_argument("--to", required=True, choices=SCOPES)
    sub.add_parser("list")
    args = ap.parse_args(argv)
    return {"add": cmd_add, "list": cmd_list, "done": cmd_done}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
