#!/usr/bin/env python3
"""Compares the design map's components and boundaries with the dependency linter's rules, and says where they disagree.

The design map is the source of truth; the rules should follow it. This script does not pick a side: each line is a
finding for the user to resolve, in the map or in the rules. Three kinds:
  rules-finer   the rules tell apart files of one component that the map does not name; the line proposes the rows
                to add to the map (child components and their boundaries)
  map-allows    the map's boundaries table lets a component use another, and a rule forbids it
  rules-allow   the rules let a component use a sibling, and the map's boundaries table does not state it

The map (repo-setup's architecture.md template): a component's id is its path under --root; a child component's id
is its path under its parent's id (`core` -> `core/domain`). The boundaries table has one row per component, with the
components it may use; a component without a row uses none of its siblings. Directions are compared between
top-level components and between children of one parent, plus any pair a row states. A map whose boundaries are
prose only is compared for rules-finer alone.

The rules come from dependency-cruiser's own reading of its config in --root (TypeScript), so `extends` and .cjs
configs count. A direction is judged on a file at the component's top (`<id>/index.ts`, or the file itself when the
id is a file). Rules with conditions other than path and pathNot are about something else and are not compared.
module-map (this plugin) imports the reading and the comparison, so both say the same.

Usage: python3 boundaries.py --root DIR --map PATH
Exit 0 when map and rules agree, 1 when they disagree, 2 when either cannot be read.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

from architecture_json import BOUNDARIES, COMPONENTS

LINTERS = {"typescript": ([".dependency-cruiser.cjs", ".dependency-cruiser.js", ".dependency-cruiser.mjs", ".dependency-cruiser.json"],
                          os.path.join("node_modules", ".bin", "depcruise"))}
SOURCE = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
DECLARATIONS = (".d.ts", ".d.mts", ".d.cts")
TESTS = ["**/*.test.*", "**/*.spec.*", "**/__tests__/**"]  # module-map's default `tests` setting


def glob(pattern):
    """A glob as a regex: ** crosses folders, * and ? do not."""
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    special = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(special.get(p, re.escape(p)) for p in parts) + r"\Z")
CONDITIONS = {"path", "pathNot"}


class Unreadable(Exception):
    pass


# The map

def table(text, words):
    """Rows (lists of cells) of the first table under the level-2 heading that starts with one of words, header and
    separator left out; None when there is no table there."""
    rows, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if rows:
                break
            inside = line[3:].strip().lower().startswith(words)
        elif inside and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not re.fullmatch(r":?-+:?", cells[0]):
                rows.append(cells)
    return rows[1:] if rows else None


def ids_in(cell):
    return [i.strip() for i in re.findall(r"`([^`]+)`", cell) if i.strip()]


def components(text):
    """[(id, responsibility)] of the components table."""
    out = []
    for cells in table(text, COMPONENTS) or []:
        found = ids_in(cells[0]) or [cells[0]]
        if found[0]:
            out.append((found[0].strip("/"), cells[1] if len(cells) > 1 else ""))
    return out


def allowed(text):
    """{component: set of what it may use} from the boundaries table, or None when the map has no such table. A table
    with no rows says that no component uses another."""
    rows = table(text, BOUNDARIES)
    if rows is None:
        return None
    out = {}
    for cells in rows:
        for c in ids_in(cells[0]):
            out.setdefault(c.strip("/"), set()).update(u.strip("/") for u in ids_in(cells[1] if len(cells) > 1 else ""))
    return out


def inside(path, cid):
    return path == cid or path.startswith(cid + "/")


def parents(ids):
    """{id: the id it nests in (the longest other id that holds its path), or None at the top}."""
    return {i: max((p for p in ids if p != i and inside(i, p)), key=len, default=None) for i in ids}


def owner(ids, path):
    """The deepest component whose path holds the file, or None."""
    return max((i for i in ids if inside(path, i)), key=len, default=None)


# The rules

def linter_config(root, language="typescript"):
    names, _ = LINTERS[language]
    return next((n for n in names if os.path.isfile(os.path.join(root, n))), None)


def run_linter(root, config, files, limit=300, language="typescript"):
    """dependency-cruiser's JSON output for the files, from its own binary in root."""
    root = os.path.abspath(root)  # the binary is run with root as its working directory
    binary = os.path.join(root, LINTERS[language][1])
    if not os.path.isfile(binary):
        raise Unreadable(f"{config} is in {root}, but dependency-cruiser is not installed there")
    try:
        r = subprocess.run([binary, "--config", config, "--output-type", "json", "--progress", "none", *files],
                           cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=limit)
    except subprocess.TimeoutExpired:
        raise Unreadable(f"dependency-cruiser did not finish within {limit} s")
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise Unreadable(f"dependency-cruiser gave no verdicts: {r.stderr.strip()[-600:]}")


def as_list(value):
    return value if isinstance(value, list) else [value] if isinstance(value, str) else []


UNKNOWN = "?"  # the allowed list holds rules with other conditions, so whether it allows a direction is not known


def directional(ruleset):
    """(forbidden, allowed, skipped): the rules whose conditions are paths only, and how many others there are.
    allowed is None when some allowed rule has other conditions: the list cannot be judged on paths."""
    out, skipped = {"forbidden": [], "allowed": []}, 0
    partial = False
    for kind in out:
        for rule in ruleset.get(kind, []):
            if rule.get("severity") == "ignore":
                continue
            ends = [rule.get("from") or {}, rule.get("to") or {}]
            if all(set(e) <= CONDITIONS for e in ends):
                out[kind].append(rule)
            else:
                skipped += 1
                partial = partial or kind == "allowed"
    return out["forbidden"], None if partial else out["allowed"], skipped


def search(pattern, path):
    try:
        return re.search(pattern, path)
    except re.error:
        return None


def matches(rule, src, dst):
    """Whether the rule's from and to hold for src -> dst; $1 in to takes the group from's path caught, as
    dependency-cruiser does."""
    frm, to = rule.get("from") or {}, rule.get("to") or {}
    groups = ()
    if as_list(frm.get("path")):
        m = next((m for p in as_list(frm["path"]) if (m := search(p, src))), None)
        if not m:
            return False
        groups = m.groups()
    if any(search(p, src) for p in as_list(frm.get("pathNot"))):
        return False
    def fill(p):  # a group that is not there, or caught nothing, stays as written, as in dependency-cruiser
        def one(g):
            n = int(g.group(1))
            return groups[n - 1] if 1 <= n <= len(groups) and groups[n - 1] is not None else g.group(0)
        return re.sub(r"\$(\d)", one, p)
    if as_list(to.get("path")) and not any(search(fill(p), dst) for p in as_list(to["path"])):
        return False
    return not any(search(fill(p), dst) for p in as_list(to.get("pathNot")))


def probe(cid):
    """The file a direction is judged on: the id itself when it names a file, else a file at the component's top."""
    return cid if re.search(r"\.[A-Za-z0-9]+$", cid.rsplit("/", 1)[-1]) else cid + "/index.ts"


def forbids(ruleset, a, b):
    """The name of the rule that forbids component a using b, None when the rules allow it, or UNKNOWN."""
    forbidden, allowed_rules, _ = directional(ruleset)
    src, dst = probe(a), probe(b)
    hit = next((r for r in forbidden if matches(r, src, dst)), None)
    if hit:
        return hit.get("name") or "forbidden"
    if allowed_rules is None:
        return UNKNOWN
    if allowed_rules and not any(matches(r, src, dst) for r in allowed_rules):
        return "not-in-allowed"
    return None


def patterns(ruleset):
    """The paths the rules start from, whatever their other conditions: they name the units the rules tell apart. The other end may name a
    single file of a unit (its entry point), so it does not. Patterns with $1 or that Python cannot read are left out."""
    out = []
    for rule in ruleset.get("forbidden", []) + ruleset.get("allowed", []):
        for p in [p for k in CONDITIONS for p in as_list((rule.get("from") or {}).get(k))]:
            if re.search(r"\$\d", p):
                continue
            try:
                out.append(re.compile(p))
            except re.error:
                continue
    return out


# The comparison

def finer(ids, files, ruleset):
    """{component: {"units": [ids the map lacks], "unnamed": [[files], ...], "deeper": [[unit, holder], ...]}} for each
    component whose files the rules tell apart. The files the same patterns match are one unit, named by the path they
    share (a single file's folder when the patterns name that folder); files no pattern matches stay in the component.
    The map nests two levels, so a unit inside another unit or inside a child is a third level: it is reported in
    "deeper" with the unit or child that holds it, and its files are proposed as part of that unit. A unit cannot be
    named when its files share no path below the component, when two units share one path, or when it would sit inside
    a child the map has."""
    found = patterns(ruleset)
    up = parents(ids)
    groups = {}
    for f in files:
        m = owner(ids, f)
        if m is not None:
            groups.setdefault(m, {}).setdefault(tuple(bool(r.search(f)) for r in found), []).append(f)
    out = {}
    for m, g in sorted(groups.items()):
        if len(g) < 2:
            continue
        named, unnamed, deeper = {}, [], []
        for hits, fs in g.items():
            if not any(hits):
                continue
            path = os.path.commonpath(fs)
            folder = os.path.dirname(path)
            if path in fs and folder and inside(folder, m) and folder != m \
                    and all(r.search(folder + "/") for r, hit in zip(found, hits) if hit):
                path = folder  # one file of a folder the patterns name: the unit is the folder
            if up[m] is not None and path != m and inside(path, m):
                deeper.append([path, m])
            elif up[m] is not None or path == m:
                unnamed.append(sorted(fs))
            else:
                named.setdefault(path, []).append(sorted(fs))
        if deeper and len(g) - len(deeper) < 2:
            unnamed = []  # what the deeper units leave is the child itself
        inner = [o for o in named if any(p != o and inside(o, p) for p in named)]
        for o in inner:  # proposed as part of the outermost unit that holds it
            holder = min((p for p in named if p != o and inside(o, p) and p not in inner), key=len)
            named[holder][0] = sorted(named[holder][0] + [f for fs in named.pop(o) for f in fs])
            deeper.append([o, holder])
        kids = [i for i in ids if up[i] == m]
        bad = {p for p, sets in named.items()
               if len(sets) > 1 or any(o != p and (inside(o, p) or inside(p, o)) for o in list(named) + kids)}
        unnamed += [fs for p in bad for fs in named[p]]
        named = {p: sets for p, sets in named.items() if p not in bad}
        if named or unnamed or deeper:
            out[m] = {"units": sorted(named), "unnamed": sorted(unnamed), "deeper": sorted(deeper)}
    return out


def deeper_line(m, unit, holder, up):
    """Why a unit inside a unit or child gets no row of its own, and the two ways out."""
    top = m if holder != m else up
    return (f"the rules that start from {unit} tell it apart inside {holder}, a third level the map cannot name (it nests "
            f"two): widen those rules to start from {holder}, or move {unit} up to be a child of {top} of its own")


def proposal(ids, split, ruleset, stated=None):
    """The rows to add to the map for the units the rules tell apart, as markdown lines: the child components, then
    the boundaries rows of every child of those parents, with the siblings the rules let it use and whatever else its
    row in the map (stated) already allows."""
    rows = ["Components rows:"]
    for m, found in split.items():
        rows += [f"| `{u}` | (what it owns, inside {m}) |" for u in found["units"]]
    rows.append("Boundaries rows (replace the rows these components have):")
    up = parents(ids)
    for m, found in split.items():
        kids = sorted({i for i in ids if up[i] == m} | set(found["units"]))
        for a in kids:
            others = sorted(u for u in (stated or {}).get(a, ()) if u not in kids)  # a row's other directions are kept
            uses = [f"`{b}`" for b in kids if b != a and forbids(ruleset, a, b) is None] + [f"`{u}`" for u in others]
            rows.append(f"| `{a}` | {', '.join(uses) or 'nothing'} |")
    return rows


def pairs(ids, stated):
    """The directions compared: between top-level components, between children of one parent, and any a row states."""
    up = parents(ids)
    sibling = {(a, b) for a in ids for b in ids if a != b and up[a] == up[b]}
    return sorted(sibling | {(a, b) for a, uses in (stated or {}).items() for b in uses if a in ids and b in ids})


def compare(text, files, ruleset):
    """The disagreements, one line each, and a note on what was not compared."""
    ids = [i for i, _ in components(text)]
    lines, notes = [], []
    up = parents(ids)
    split = finer(ids, files, ruleset)
    for m, found in split.items():
        if found["units"]:
            lines.append(f"rules-finer: the rules tell apart units of {m} that the map does not name: {', '.join(found['units'])}")
        for fs in found["unnamed"]:
            lines.append(f"rules-finer: the rules tell apart files of {m} that no child component can name: {', '.join(fs)}")
        lines += [f"rules-finer: {deeper_line(m, unit, holder, up[m])}" for unit, holder in found["deeper"]]
    named = {m: f for m, f in split.items() if f["units"]}
    stated = allowed(text)
    if named:
        lines += ["  " + r for r in proposal(ids, named, ruleset, stated)]
    _, _, skipped = directional(ruleset)
    unknown = 0
    if stated is None:
        notes.append("directions not compared: the map has no boundaries table (one row per component, with what it may use)")
    else:
        for a, b in pairs(ids, stated):
            rule = forbids(ruleset, a, b)
            if rule == UNKNOWN:
                unknown += 1
            elif b in stated.get(a, ()) and rule:
                lines.append(f"map-allows: {a} -> {b}: the map allows it, rule {rule} forbids it")
            elif b not in stated.get(a, ()) and not rule and up[a] == up[b]:
                lines.append(f"rules-allow: {a} -> {b}: the rules allow it, the map does not state it")
    if unknown:
        notes.append(f"{unknown} direction(s) not compared: the allowed list has rules with conditions other than path")
    if skipped:
        notes.append(f"{skipped} rule(s) with conditions other than path were not compared")
    return lines, notes


def source_files(root):
    """The source files the map's components own, as module-map counts them: tests and type declarations left out."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard", "-z", "--", "."],
                             capture_output=True, check=True).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        raise Unreadable(f"{root} is not in a git work tree")
    tests = [glob(p) for p in TESTS]
    return sorted(p for p in out.split("\0") if p.endswith(SOURCE) and not p.endswith(DECLARATIONS)
                  and not any(g.match(p) for g in tests) and os.path.isfile(os.path.join(root, p)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="the folder that holds the dependency linter config; component ids are paths under it")
    ap.add_argument("--map", required=True, help="the design map")
    args = ap.parse_args()
    try:
        with open(args.map, encoding="utf-8") as f:
            text = f.read()
        if not components(text):
            raise Unreadable(f"{args.map} has no rows in its components table")
        config = linter_config(args.root)
        if not config:
            print(f"not checked: no dependency-cruiser config in {args.root}")
            return 2
        files = source_files(args.root)
        if not files:
            raise Unreadable(f"no source files under {args.root}")
        ruleset = run_linter(args.root, config, files[:1]).get("summary", {}).get("ruleSetUsed", {})
    except (OSError, Unreadable) as e:
        print(f"not checked: {e}")
        return 2
    lines, notes = compare(text, files, ruleset)
    for line in lines + [f"note: {n}" for n in notes]:
        print(line)
    if not lines:
        print("agree: the map's components and boundaries and the dependency rules agree" if not notes
              else "no disagreement in what was compared (see the notes)")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
