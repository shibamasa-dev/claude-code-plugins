"""Reads the settings file (references/settings.md describes it) and puts every source file in its module."""
from __future__ import annotations

import json
import re

from design import boundaries
from repo import MapError

glob = boundaries.glob

EXTENSIONS = {"typescript": (".ts", ".tsx", ".mts", ".cts")}
UNCLASSIFIED = "unclassified"


def parse(text):
    try:
        c = json.loads(text)
    except ValueError as e:
        raise MapError(f"The settings file is not valid JSON: {e}")
    errors = []
    if c.get("language", "typescript") not in EXTENSIONS:
        errors.append(f"language: only {', '.join(EXTENSIONS)} is supported")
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


# Keys of settings files written before 0.14.0, and where what they held lives now
MOVED = {
    "modules": "each module is a row of the components table in the design map: its folder (under root) as the id, its "
               "role as the responsibility",
    "planned": "a planned module is a row of the components table too; one with no source file yet is drawn as planned",
    "mayUse": "the directions are the design map's boundaries table and the dependency rules (dependency-cruiser's "
              "config in the root folder), which draw the red lines",
}


def moved(c):
    """Notes on keys the map no longer reads, each saying where its content goes. The map ignores them."""
    found = [k for k in MOVED if k in c]
    old = c.get("modules")
    if "mayUse" not in found and isinstance(old, list) and any(isinstance(m, dict) and "mayUse" in m for m in old):
        found.append("mayUse")
    return [f"the settings file has {k}, which the map no longer reads: {MOVED[k]}. Write it there with "
            f"repo-setup:design-flow (step structure), then remove {k} from the settings" for k in found]


def sort_files(config, paths):
    """(source files, test files, other code files: helpers the tests may load)."""
    ext = EXTENSIONS[config.get("language", "typescript")]
    tests = [glob(p) for p in config.get("tests", boundaries.TESTS)]
    skip = [glob(p) for p in config.get("exclude", [])]
    source, test, other = [], [], []
    for p in sorted(paths):
        if not p.endswith(ext) or p.endswith(boundaries.DECLARATIONS):
            continue
        (test if any(g.match(p) for g in tests) else other if any(g.match(p) for g in skip) else source).append(p)
    return source, test, other
