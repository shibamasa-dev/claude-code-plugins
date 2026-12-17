"""Reads the settings file (references/settings.md describes it) and puts every source file in its module."""
from __future__ import annotations

import json
import re

from repo import MapError

EXTENSIONS = {"typescript": (".ts", ".tsx", ".mts", ".cts")}
DEFAULT_TESTS = ["**/*.test.*", "**/*.spec.*", "**/__tests__/**"]
UNCLASSIFIED = "unclassified"


def glob(pattern):
    """A glob as a regex: ** crosses folders, * and ? do not."""
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    special = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(special.get(p, re.escape(p)) for p in parts) + r"\Z")


def parse(text):
    try:
        c = json.loads(text)
    except ValueError as e:
        raise MapError(f"The settings file is not valid JSON: {e}")
    errors = []
    if c.get("language", "typescript") not in EXTENSIONS:
        errors.append(f"language: only {', '.join(EXTENSIONS)} is supported")
    for key in ("modules", "planned"):
        if key in c:
            errors.append(f"{key}: modules come from the components of the design map now; remove it from the settings")
    for o in c.get("external", []):
        if not o.get("id"):
            errors.append(f"external: an id is needed ({o})")
    for case in c.get("dangerousCases", []):
        if not case.get("file") or not case.get("what") or not isinstance(case.get("noticed"), bool) or not case.get("sourceHash"):
            errors.append(f"dangerousCases: file, what, noticed (true or false) and sourceHash are needed ({case.get('what')})")
    test = c.get("test") or {}
    if "{report}" not in test.get("command", ""):
        errors.append("test.command: must write a JUnit report to {report}")
    if errors:
        raise MapError("The settings file needs fixing:\n- " + "\n- ".join(errors))
    c["root"] = re.sub(r"^\./|^\.$", "", c.get("root") or "").strip("/")
    return c


def sort_files(config, paths):
    """(source files, test files, other code files: helpers the tests may load)."""
    ext = EXTENSIONS[config.get("language", "typescript")]
    tests = [glob(p) for p in config.get("tests", DEFAULT_TESTS)]
    skip = [glob(p) for p in config.get("exclude", [])]
    source, test, other = [], [], []
    for p in sorted(paths):
        if not p.endswith(ext) or p.endswith((".d.ts", ".d.mts", ".d.cts")):
            continue
        (test if any(g.match(p) for g in tests) else other if any(g.match(p) for g in skip) else source).append(p)
    return source, test, other


def assign(ids, source):
    """{file: module id}: the component whose path holds the file, the deepest one when components nest.
    A file in no component gets UNCLASSIFIED."""
    out = {}
    for f in source:
        hits = [i for i in ids if f == i.strip("/") or f.startswith(i.strip("/") + "/")]
        out[f] = max(hits, key=len) if hits else UNCLASSIFIED
    return out
