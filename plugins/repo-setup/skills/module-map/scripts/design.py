"""What the map takes from the repository's design, so that it is written in one place only.

Modules: the components table of the design map that design-flow writes (step structure). A component's id is its
path, relative to the settings' root; a child component's id is its path under its parent's (`core/domain` in
`core`), drawn as a ring in its parent's disc. A component without source files there is drawn as planned.
Directions: the dependency linter's own verdicts, from its config in the root folder (dependency-cruiser for
TypeScript), run in the temporary copy. When those rules tell apart units the map does not name, the map is not built:
codebase-doctor's boundaries.py finds them and proposes the rows to add, so both say the same.
"""
from __future__ import annotations

import json
import os
import re
import sys

from repo import MapError, git

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "codebase-doctor", "scripts"))
import boundaries  # noqa: E402  the map's table reader and the comparison with the rules, shared with codebase-doctor
from architecture_json import BOUNDARIES, COMPONENTS  # noqa: E402  the words codebase-doctor finds a map by


def heads(text):
    return [line.strip()[3:].strip().lower() for line in text.splitlines() if line.startswith("## ")]


def is_map(text):
    h = heads(text)
    return any(x.startswith(COMPONENTS) for x in h) and any(x.startswith(BOUNDARIES) for x in h)


def find_map(top, commit, root, project):
    """Path of the design map at commit: the one .claude/architecture.json declares in root or a folder above it,
    else the markdown file with a components and a boundaries heading nearest to root, as codebase-doctor finds it.
    Both stay in the project's folder, so that a project never takes the map of the project next to it."""
    parts = root.split("/") if root else []
    folders = ["/".join(parts[:i]) for i in range(len(parts), -1, -1)]
    show = lambda path: git(top, "show", f"{commit}:{path}", check=False)
    mine = lambda path: project == "." or path == project or path.startswith(project + "/")
    for d in folders:
        try:
            declared = json.loads(show("/".join(p for p in (d, ".claude/architecture.json") if p)) or "{}").get("map")
        except (ValueError, AttributeError):
            declared = None
        path = os.path.normpath("/".join(p for p in (d, declared) if p)) if isinstance(declared, str) else None
        if path and mine(path) and show(path) is not None:
            return path
    words = "|".join(re.escape(w) for w in COMPONENTS)
    hits = git(top, "grep", "-l", "-i", "-E", f"^## +({words})", commit, "--", "*.md", check=False) or ""
    maps = [h.split(":", 1)[1] for h in hits.splitlines() if is_map(show(h.split(":", 1)[1]) or "")]
    for d in filter(mine, folders):
        under = [m for m in maps if not d or m.startswith(d + "/")]
        if under:
            return min(under, key=lambda m: (m.count("/"), m))
    return None


def components(text):
    """[(id, responsibility, [sections that mention it])] from the map's components table."""
    lines = text.splitlines()
    return [(cid, role, sections(lines, cid)) for cid, role in boundaries.components(text)]


def sections(lines, cid):
    """Headings of the map, other than the components table, whose section mentions `id`."""
    found, heading, body = [], None, []
    for line in lines + ["## "]:
        if line.startswith("#"):
            if heading and not heading.lower().startswith(COMPONENTS) and any(f"`{cid}`" in b for b in body):
                found.append(heading)
            heading, body = line.lstrip("#").strip(), []
        else:
            body.append(line)
    return found


def read(top, commit, root, project):
    """{"map": path, "modules": [...]} of the commit. No map is an error that sends the user to design-flow."""
    path = find_map(top, commit, root, project)
    if not path:
        raise MapError("No design map: the module map takes its modules from the components of the map that "
                       "repo-setup:design-flow writes. Run its step structure first (it picks up a design document the "
                       "repository already has)")
    text = git(top, "show", f"{commit}:{path}")
    rows = components(text)
    if not rows:
        raise MapError(f"The design map {path} has no rows in its components table")
    return {"map": path, "modules": [{"id": i, "role": role, "design": s} for i, role, s in rows],
            "allowed": boundaries.allowed(text)}


def rules(language, base, files, limit=300):
    """(path of the linter config in root or None, {(from, to): rule name}, the rule set the linter used) from the
    linter's own run. The config is the source of the directions; when it is missing, no direction is declared."""
    found = boundaries.linter_config(base, language)
    if not found:
        return None, {}, {}
    if not os.path.isfile(os.path.join(base, boundaries.LINTERS[language][1])):
        raise MapError(f"{found} is in the root folder, but dependency-cruiser is not installed there in the copy: "
                       "make test.setup install the repository's dependencies")
    try:
        out = boundaries.run_linter(base, found, files, limit, language)
    except boundaries.Unreadable as e:
        raise MapError(str(e))
    summary = out.get("summary", {})
    return found, {(v["from"], v["to"]): v["rule"]["name"] for v in summary.get("violations", []) if v.get("to")}, summary.get("ruleSetUsed", {})
