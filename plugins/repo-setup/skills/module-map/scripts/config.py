"""Reads the map's config file (references/config.md describes it) and puts every source file in its module."""
from __future__ import annotations

import fnmatch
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
        raise MapError(f"The config file is not valid JSON: {e}")
    errors = []
    if c.get("language", "typescript") not in EXTENSIONS:
        errors.append(f"language: only {', '.join(EXTENSIONS)} is supported")
    modules = c.get("modules") or []
    ids = [m.get("id") for m in modules]
    if not modules:
        errors.append("modules: at least one is needed")
    for m in modules:
        if not m.get("id") or not m.get("paths") or not m.get("role"):
            errors.append(f"modules: id, paths and role are needed ({m.get('id') or m})")
    others = [o.get("id") for o in c.get("external", []) + c.get("planned", [])]
    for i in sorted({i for i in ids + others if (ids + others).count(i) > 1}, key=str):
        errors.append(f"the id {i} is used twice")
    for m in modules:
        for pattern in m.get("mayUse", []):
            if not fnmatch.filter([str(i) for i in ids], pattern):
                errors.append(f"modules: {m.get('id')} may use {pattern}, which is no module")
    for pair in c.get("links", []):
        for end in pair:
            if end not in ids + others:
                errors.append(f"links: {end} is no module, external service or planned module")
    for case in c.get("dangerousCases", []):
        if not case.get("file") or not case.get("what") or not isinstance(case.get("noticed"), bool) or not case.get("sourceHash"):
            errors.append(f"dangerousCases: file, what, noticed (true or false) and sourceHash are needed ({case.get('what')})")
    test = c.get("test") or {}
    if "{report}" not in test.get("command", ""):
        errors.append("test.command: must write a JUnit report to {report}")
    if errors:
        raise MapError("The config file needs fixing:\n- " + "\n- ".join(errors))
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


def assign(config, source):
    """{file: module id}; a file in no module gets UNCLASSIFIED. A file in two modules is an error."""
    out = {}
    for f in source:
        hits = [m["id"] for m in config["modules"] if any(f == p.strip("/") or f.startswith(p.strip("/") + "/") for p in m["paths"])]
        if len(hits) > 1:
            raise MapError(f"{f} is in more than one module: {', '.join(hits)}")
        out[f] = hits[0] if hits else UNCLASSIFIED
    empty = [m["id"] for m in config["modules"] if m["id"] not in out.values()]
    if empty:
        raise MapError(f"No source file in: {', '.join(empty)}. Fix the paths, or move a module without code to planned")
    return out


def allowed(config, a, b):
    """Whether module a may depend on module b. A module without mayUse has no declared direction."""
    m = next((m for m in config["modules"] if m["id"] == a), None)
    return a == b or m is None or "mayUse" not in m or any(fnmatch.fnmatchcase(b, p) for p in m["mayUse"])
