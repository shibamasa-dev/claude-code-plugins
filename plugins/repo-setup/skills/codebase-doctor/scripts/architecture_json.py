#!/usr/bin/env python3
"""Writes .claude/architecture.json from where the design artifacts actually are.

Locations only, relative to --root, the project root (the repo root, or one project's folder in a repo that holds
several; the file goes to <root>/.claude/architecture.json). A key is left out when nothing is found, and a package
list never goes in (the workspace definition already states it):
  map          the architecture map: the declared one while it still exists, else the markdown file with both a
               components heading and a boundaries heading (level 2, starting with a word in COMPONENTS and
               BOUNDARIES: the map template's English headings or their Japanese equivalents), fewest directories
               first
  ledgers      every capabilities.yaml / capabilities.yml, sorted
  checkScript  the copy of repo-setup's check-architecture template, found by its version stamp line

Files are what git tracks plus untracked files it does not ignore (outside git: a walk that skips dependency and
build folders). Prints "written" or "unchanged", the declaration, and for a copied script its version next to the
template's, so the doctor can propose an update when the copy is older.

Usage: python3 architecture_json.py [--root DIR] [--dry-run]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

STAMP = re.compile(r"repo-setup check-architecture template version: (\d+)")
TEMPLATE = Path(__file__).resolve().parents[3] / "templates" / "check-architecture.py"
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", ".venv", "__pycache__"}
# Words a map's two headings start with. templates/check-architecture.py keeps the same COMPONENTS list (it is
# copied into projects and cannot import this file); change both together.
COMPONENTS = ("components", "コンポーネント", "構成要素")
BOUNDARIES = ("boundaries", "境界")


def files(root):
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, check=True).stdout
        return sorted(p for p in out.decode("utf-8", "replace").split("\0") if p)
    except (OSError, subprocess.CalledProcessError):
        found = []
        for d, dirs, names in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            found += [os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in names]
        return sorted(found)


def head(path, lines=5):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readline() for _ in range(lines))
    except OSError:
        return ""


def stamp(path):
    m = STAMP.search(head(path))
    return int(m.group(1)) if m else None


def is_map(path):
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    heads = [line.strip()[3:].strip().lower() for line in lines if line.strip().startswith("## ")]
    return any(h.startswith(COMPONENTS) for h in heads) and any(h.startswith(BOUNDARIES) for h in heads)


def generate(root, old):
    listed = [f for f in files(root) if (root / f).is_file()]
    decl = {}
    kept = old.get("map") if isinstance(old.get("map"), str) else None
    if kept and (root / kept).is_file():
        decl["map"] = kept
    else:
        maps = [f for f in listed if f.lower().endswith(".md") and is_map(root / f)]
        if maps:
            decl["map"] = min(maps, key=lambda f: (f.count("/"), f))
    ledgers = [f for f in listed if f.rsplit("/", 1)[-1] in ("capabilities.yaml", "capabilities.yml")]
    if ledgers:
        decl["ledgers"] = ledgers
    scripts = [f for f in listed if stamp(root / f) is not None]
    if scripts:
        decl["checkScript"] = scripts[0]
    return decl, scripts


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="project root (default: the current directory)")
    ap.add_argument("--dry-run", action="store_true", help="print the declaration without writing it")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    target = root / ".claude" / "architecture.json"
    old = {}
    if target.is_file():
        try:
            old = json.loads(target.read_text(encoding="utf-8"))
        except ValueError:
            print(f"note: {target} was not valid JSON; regenerating it")
        if not isinstance(old, dict):
            old = {}
    decl, scripts = generate(root, old)
    text = json.dumps(decl, indent=2, ensure_ascii=False) + "\n"
    before = target.read_text(encoding="utf-8") if target.is_file() else None
    if text == before:
        print("unchanged")
    elif args.dry_run:
        print("would write")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print("written")
    print(text, end="")
    if len(scripts) > 1:
        print(f"note: more than one copy of the check script: {', '.join(scripts)}")
    if scripts:
        copy, tmpl = stamp(root / scripts[0]), stamp(TEMPLATE)
        state = "current" if copy == tmpl else "older" if tmpl is not None and copy < tmpl else "newer"
        print(f"checkScript version {copy}, template version {tmpl}: {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
