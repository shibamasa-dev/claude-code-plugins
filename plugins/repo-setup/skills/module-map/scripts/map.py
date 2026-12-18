#!/usr/bin/env python3
"""Builds the module map of a repository. No AI: git, the design map, the dependency linter and the repository's own tests.

  map.py check     [--settings PATH]           the modules and the dependencies against the rules, without running the tests
  map.py build     [--settings PATH] --out DIR [--full]
                                               write DIR/index.html, DIR/record.json and DIR/build.json
  map.py hash      FILE                        the sourceHash of a dangerous case tried on FILE (from the root folder)
  map.py published --out DIR                   remember that the build in DIR is the one on the Artifact

Everything is read from the default branch on origin at one commit, never from the working tree (read_config in
repo.py names the one exception). build exits 0 when complete, 3 when a page was built but something could not be
measured, 1 when there is no page.

Each command takes --project DIR for one project of a repository that holds several: that project's settings file,
map and Artifact are its own.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import breakages
import config as cfg
import design
import layout
import repo
from history import history, of_file, web_url
from repo import MapError, git

HERE = os.path.dirname(os.path.abspath(__file__))
READERS = {"typescript": os.path.join(HERE, "readers", "typescript")}
TIME_LIMIT = 1200
GREEN, YELLOW = 0.8, 0.5


def digest(data):
    return hashlib.sha256(data).hexdigest()[:16]


def reader(language):
    """The folder holding the reader's parser, installed once into the plugin's data directory from the lockfile.

    The repository's own typescript is not used: from version 7 the package has no stable parsing API.
    """
    source = READERS[language]
    with open(os.path.join(source, "package-lock.json"), "rb") as f:
        target = os.path.join(repo.data_dir(), "readers", f"{language}-{digest(f.read())}")
    if not os.path.isdir(target):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = tempfile.mkdtemp(dir=os.path.dirname(target))
        try:
            for name in ("package.json", "package-lock.json"):
                shutil.copy(os.path.join(source, name), tmp)
            r = subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=tmp, capture_output=True, text=True)
            if r.returncode != 0:
                raise MapError(f"The {language} parser could not be installed (npm ci): {r.stderr.strip()[-600:]}")
            if not os.path.isdir(target):
                os.rename(tmp, target)
        except FileNotFoundError:
            raise MapError("npm is not on the PATH; the TypeScript reader needs Node.js")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return target


def read_code(language, root, files):
    r = subprocess.run(["node", os.path.join(READERS[language], "reader.mjs"), os.path.join(reader(language), "package.json"), root],
                       input=json.dumps(files), capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise MapError(f"The {language} reader failed: {r.stderr.strip()[-600:]}")
    return json.loads(r.stdout)


class Code:
    """The files of one commit: which module each is in, what it depends on, which tests load it."""

    def __init__(self, config, base, plan):
        self.config, self.base = config, base
        language = config.get("language", "typescript")
        paths = [os.path.relpath(os.path.join(d, f), base).replace(os.sep, "/") for d, dirs, names in walk(base) for f in names]
        self.source, self.tests, self.helpers = cfg.sort_files(config, paths)
        ids = [m["id"] for m in plan["modules"]]
        self.up = design.boundaries.parents(ids)
        deep = [i for i in ids if self.up[i] and self.up[self.up[i]]]
        if deep:
            raise MapError(f"The design map nests components more than two levels deep ({', '.join(deep)}); the module map "
                           "draws a component and its children")
        owner = {f: design.boundaries.owner(ids, f) for f in self.source}
        # A disc per top-level component; a file of a child component is in its parent's disc and on the child's ring
        self.module = {f: cfg.UNCLASSIFIED if o is None else self.up[o] or o for f, o in owner.items()}
        self.part = {f: o if o is not None and self.up[o] else None for f, o in owner.items()}
        used = set(self.module.values()) | {p for p in self.part.values() if p}
        self.map = plan["map"]
        self.modules = [m for m in plan["modules"] if not self.up[m["id"]] and m["id"] in used]  # a component with no source file is planned
        self.planned = [m for m in plan["modules"] if not self.up[m["id"]] and m["id"] not in used]
        self.planned_parts = [m for m in plan["modules"] if self.up[m["id"]] and m["id"] not in used]
        self.child = {m["id"]: m for m in plan["modules"] if self.up[m["id"]]}
        both = sorted({o["id"] for o in config.get("external", [])} & ({m["id"] for m in plan["modules"]} | {cfg.UNCLASSIFIED}))
        if both:
            raise MapError(f"external: {', '.join(both)} is also a component of the design map; give the service another id")
        self.facts = read_code(language, base, self.source + self.tests + self.helpers)
        known = set(self.source)
        self.edges = [(a, b) for a in self.source for b in self.facts[a]["imports"] if b in known]
        self.rules, against, ruleset = design.rules(language, base, self.source)
        finer = design.boundaries.finer(ids, self.source, ruleset)
        if finer:
            raise MapError(finer_message(self.map, ids, finer, ruleset, plan.get("allowed")))
        self.reverse = {e: against[e] for e in self.edges if e in against}
        self.loaded_by = {f: [] for f in self.source}
        self.closure = {t: self.reach(t) for t in self.tests}
        for t, files in self.closure.items():
            for f in files & known:
                self.loaded_by[f].append(t)

    def reach(self, start):
        seen, todo = {start}, [start]
        while todo:
            for f in self.facts[todo.pop()]["loads"]:
                if f not in seen:
                    seen.add(f)
                    todo.append(f)
        return seen

    def hash(self, path):
        with open(os.path.join(self.base, path), "rb") as f:
            return digest(f.read())

    def key(self, path, inputs):
        """Changes when the file, a test that loads it or anything that test loads, the files that are not code, or the
        way of measuring changes.

        Another source file the same test loads counts too: it can change whether a breakage here is noticed. So does
        any file that is not code (inputs): a test may read it, and which one cannot be told from the imports.
        """
        behind = sorted({p for t in self.loaded_by[path] for p in self.closure[t]} - {path})
        parts = [self.config["test"]["command"], self.config["test"].get("setup") or "", str(breakages.PER_FILE), reader_version(self.config), inputs, self.hash(path)]
        return digest("\n".join(parts + [f"{p} {self.hash(p)}" for p in behind]).encode())

    def parts_of(self, module):
        """{child component: its files} of a component, and the component's own files."""
        files = [f for f in self.source if self.module[f] == module]
        split = {}
        for f in files:
            if self.part[f]:
                split.setdefault(self.part[f], []).append(f)
        return dict(sorted(split.items())), [f for f in files if not self.part[f]]

    def own_tests(self, tests):
        """{source file: names of its tests}: x.test.ts belongs to x.ts next to it, or to the one x.ts it loads."""
        out = {f: [] for f in self.source}
        stem = {}
        for f in self.source:
            stem.setdefault(os.path.splitext(os.path.basename(f))[0], []).append(f)
        for path, name in tests:
            folder, base = os.path.split(path)
            same = stem.get(re.sub(r"\.(test|spec)$", "", os.path.splitext(base)[0]), [])
            near = [f for f in same if os.path.dirname(f) == folder] or [f for f in same if f in self.closure.get(path, ())]
            if len(near) == 1:
                out[near[0]].append(name)
        return out


def reader_version(config):
    with open(os.path.join(READERS[config.get("language", "typescript")], "reader.mjs"), "rb") as f:
        return digest(f.read())


DATA = (".json", ".yaml", ".yml", ".toml", ".csv")


def test_inputs(code, listing):
    """The lines of `git ls-tree` for the files that are not code but that a test may read: data and config files
    (by extension, and .env files), and files the code names, by their name or by their folder when that folder holds
    no code. A README or an image no code names is left out, so a change to it measures nothing again."""
    code_files = set(code.source + code.tests + code.helpers)
    text = "\n".join(open(os.path.join(code.base, f), encoding="utf-8", errors="replace").read() for f in sorted(code_files))
    code_folders = {os.path.dirname(f) for f in code_files}
    out = []
    for line in listing:
        path = line.split("\t", 1)[1]
        if path in code_files:
            continue
        name, folder = os.path.basename(path), os.path.dirname(path)
        if (name.endswith(DATA) or name.startswith(".env") or name in text
                or folder and folder not in code_folders and os.path.basename(folder) in text):
            out.append(line)
    return out


def walk(base):
    for d, dirs, names in os.walk(base):
        dirs[:] = [x for x in dirs if x not in ("node_modules", ".git")]
        yield d, dirs, names


def newest(top):
    """(default branch, its newest commit on origin)."""
    branch = repo.default_branch(top)
    if not branch:
        raise MapError("origin's default branch is unknown: the map needs a remote named origin")
    if not repo.fetch(top, branch):
        print("note: origin could not be reached, so this is the last fetched commit", file=sys.stderr)
    commit = repo.tip(top, branch)
    if not commit:
        raise MapError(f"origin/{branch} has not been fetched and origin could not be reached")
    return branch, commit


def open_config(top, args, commit):
    """The settings of the map of args.project. Their root is a folder of the project; config["root"] is made a path
    from the repository's top."""
    text, where = repo.read_config(top, args.settings, args.project, commit)
    if text is None:
        raise MapError(f"No settings file at {where}")
    if where == "working tree":
        print("note: the settings file is not on the default branch yet; using the one in the working tree", file=sys.stderr)
    config = cfg.parse(text)
    for note in cfg.moved(config):
        print(f"note: {note}", file=sys.stderr)
    root = os.path.normpath(os.path.join(args.project, config["root"] or "."))
    if not (args.project == "." or root == args.project or root.startswith(args.project + "/")) or root.startswith(".."):
        raise MapError(f"root is a folder of the project {args.project}: {config['root']}")
    config["root"] = re.sub(r"^\.$", "", root)
    config["project"] = args.project
    return config


def state_of(noticed, tried, loaded, fact):
    if fact["typesOnly"]:
        return "gray"
    if not loaded:
        return "none"
    if not tried:
        return "gray"
    return "green" if noticed / tried >= GREEN else "yellow" if noticed / tried >= YELLOW else "red"


PART_GAP = 0.6  # free space around a child component's ring on its parent's disc


def finer_message(path, ids, finer, ruleset, stated):
    lines = [f"The dependency rules tell apart units that the design map {path} does not name, so the map is not drawn:"]
    up = design.boundaries.parents(ids)
    for m, found in finer.items():
        if found["units"]:
            lines.append(f"- {m}: {', '.join(found['units'])}")
        lines += [f"- {m}: files no child component can name, to resolve in the map or the rules: {', '.join(fs)}" for fs in found["unnamed"]]
        lines += [f"- {m}: {design.boundaries.deeper_line(m, unit, holder, up[m])}" for unit, holder in found["deeper"]]
    named = {m: f for m, f in finer.items() if f["units"]}
    if named:
        lines.append(f"Add these rows to {path} with repo-setup:design-flow (step structure), filling in what each one owns:")
        lines += design.boundaries.proposal(ids, named, ruleset, stated)
    return "\n".join(lines)


def strength_of(files, loaded_by):
    """The breakages of these files the tests notice, of those tried, and how many of the files no test loads (types
    only or not), which a share alone would hide."""
    return {"noticed": sum(f["noticed"] for f in files), "tried": sum(f["tried"] for f in files),
            "notLoaded": sum(not loaded_by[f["path"]] for f in files)}


def page_data(top, commit, config, code, steps, tests, results, problem):
    with open(os.path.join(HERE, "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)
    unknown = sorted(set(config.get("labels", {})) - set(labels))
    if unknown:
        raise MapError(f"labels: no such label: {', '.join(unknown)}")
    labels.update(config.get("labels", {}))
    own = code.own_tests(tests)
    often = max(3, -(-len(steps) // 10))
    cases, files = {}, []
    for c in config.get("dangerousCases", []):
        if c["file"] not in code.module:
            raise MapError(f"dangerousCases: {c['file']} is no source file at this commit")
        cases.setdefault(c["file"], []).append({"what": c["what"], "noticed": c["noticed"], "stale": c["sourceHash"] != code.hash(c["file"])})
    for f in code.source:
        fact, r, (first, changes) = code.facts[f], results.get(f, {}), of_file(steps, f)
        state = state_of(r.get("noticed", 0), r.get("tried", 0), code.loaded_by[f], fact)
        size, dots, room = layout.ball(fact["lines"], len(own[f]))
        files.append({"path": f, "module": code.module[f], "part": code.part[f], "lines": fact["lines"], "r": size, "dots": dots, "room": room,
                      "tests": own[f], "state": state, "noticed": r.get("noticed", 0), "tried": r.get("tried", 0), "excluded": r.get("excluded", 0),
                      "typesOnly": fact["typesOnly"], "places": len(fact["places"]), "cases": cases.get(f, []),
                      "first": first, "changes": changes, "often": len(changes) >= often and state in ("yellow", "red", "none")})
    modules = [dict(id=m["id"], role=m["role"], design=m["design"], classified=True) for m in code.modules]
    if cfg.UNCLASSIFIED in code.module.values():
        modules.append({"id": cfg.UNCLASSIFIED, "role": "", "design": [], "classified": False})
    radius, spots = {}, {}
    by_path = {f["path"]: f for f in files}
    for m in modules:
        members = [f for f in files if f["module"] == m["id"]]
        split, loose = code.parts_of(m["id"]) if m["classified"] else ({}, [])
        if split:  # each child packed on its own ring, then the rings and the parent's own files on the disc
            inner = {p: layout.pack([by_path[f]["room"] for f in fs]) for p, fs in split.items()}
            at, radius[m["id"]] = layout.pack([r + PART_GAP for _, r in inner.values()] + [by_path[f]["room"] for f in loose])
            m["parts"], spots[m["id"]] = [], [(by_path[f], xz) for f, xz in zip(loose, at[len(split):])]
            for (p, fs), (px, pz) in zip(split.items(), at):
                spots[m["id"]] += [(by_path[f], (px + x, pz + z)) for f, (x, z) in zip(fs, inner[p][0])]
                m["parts"].append({"id": p, "name": p.split("/")[-1], "role": code.child[p]["role"], "design": code.child[p]["design"], "dx": px, "dz": pz, "r": round(inner[p][1], 2),
                                   "strength": strength_of([by_path[f] for f in fs], code.loaded_by)})
        else:
            at, radius[m["id"]] = layout.pack([f["room"] for f in members])
            spots[m["id"]], m["parts"] = list(zip(members, at)), []
        m["strength"] = strength_of(members, code.loaded_by)
        m["tried"] = any(not c["stale"] for f in members for c in f["cases"])
    for o in code.planned:
        radius[o["id"]] = 5.0
    for o in config.get("external", []):
        radius[o["id"]] = len(o["id"]) * 0.41 + 1.3  # half the width of the box, which holds the name
    ends = set(radius)
    for pair in config.get("links", []):
        for end in pair:
            if (code.up.get(end) or end) not in ends:
                raise MapError(f"links: {end} is no component of the design map and no external service")
    # a link to a child component is drawn from its parent's disc
    links = [tuple(code.up.get(end) or end for end in pair) for pair in config.get("links", [])]
    between = sorted({(code.module[a], code.module[b]) for a, b in code.edges if code.module[a] != code.module[b]})
    for m in modules:  # a small disc has no room for its whole path
        m["name"] = labels["unclassified"] if not m["classified"] else m["id"].split("/")[-1] if radius[m["id"]] < 5 else m["id"]
    at = layout.place(radius, between + links, {m["id"]: m["name"] for m in modules})
    spot = lambda i: dict(zip(("x", "z", "y"), at[i]), r=round(radius[i], 2))
    for m in modules:
        m.update(spot(m["id"]))
        for p in m["parts"]:
            p["x"], p["z"] = round(m["x"] + p.pop("dx"), 2), round(m["z"] + p.pop("dz"), 2)
        for f, (x, z) in spots[m["id"]]:
            f.update(x=round(m["x"] + x, 2), z=round(m["z"] + z, 2))
            del f["room"]
    index = {f["path"]: n for n, f in enumerate(files)}
    return {
        "title": config.get("title") or f"{labels['mapTitle']}: {repo.repo_name(top)}"
                 + ("" if config["project"] == "." else f" / {config['project']}"), "lang": config.get("lang", "en"),
        "labels": labels, "url": web_url(top), "commit": commit[:8], "problem": problem, "view": layout.VIEW,
        "often": often, "tests": len(tests), "modules": modules, "files": files,
        "external": [{"id": o["id"], "role": o.get("role", ""), **spot(o["id"])} for o in config.get("external", [])],
        "planned": [{"id": o["id"], "role": o["role"], **spot(o["id"])} for o in code.planned],
        "design": code.map, "rules": code.rules,
        "links": links, "edges": [[index[a], index[b], code.reverse.get((a, b), 0)] for a, b in code.edges],
        "history": [{k: s[k] for k in ("pr", "hash", "date", "title")} for s in steps],
    }


def write_page(out, data):
    with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
        page = f.read()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    escape = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    marks = {"__LANG__": escape(data["lang"]), "__TITLE__": escape(data["title"]), "__DATA__": text}
    page = re.sub("|".join(marks), lambda m: marks[m.group(0)], page)  # one pass: a title may hold a mark
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def build(top, args):
    started = time.monotonic()
    _, commit = newest(top)
    config = open_config(top, args, commit)
    plan = design.read(top, commit, config["root"], config["project"])
    here = repo.map_dir(top, args.project)
    test, last = config["test"], {} if args.full else repo.load(here, "results.json")
    limit = test.get("timeLimitSeconds", TIME_LIMIT)
    with breakages.Copy() as copy:
        copy.export(top, commit, config["root"])
        breakages.setup(copy, test.get("setup"))
        code = Code(config, copy.base, plan)
        steps = history(top, commit, config["root"])
        tests, problem, seconds = breakages.run_tests(copy, test["command"], limit)
        listing = git(top, "ls-tree", "-r", "-z", f"{commit}:{config['root']}").split("\0")[:-1]
        read = test_inputs(code, listing)
        inputs = digest("\n".join(read).encode())
        keys = {f: code.key(f, inputs) for f in code.source}
        # A file that is a link out of the copy is not broken: the write would reach the file it points to
        inside = os.path.realpath(copy.base) + os.sep
        can = [f for f in code.source if code.facts[f]["places"] and code.loaded_by[f]
               and os.path.realpath(os.path.join(copy.base, f)).startswith(inside)]
        results = {f: last[f] for f in can if last.get(f, {}).get("key") == keys[f]}
        todo = sorted((f for f in can if f not in results), key=lambda f: -len(of_file(steps, f)[1]))
        if not problem:
            fresh = breakages.measure(copy, test["command"], {f: code.facts[f]["places"] for f in todo}, seconds,
                                      time.monotonic() + limit)
            results.update({f: {"key": keys[f], "noticed": n, "tried": t, "excluded": x} for f, (n, t, x) in fresh.items()})
            if len(fresh) < len(todo):
                problem = "timeLimit"
        data = page_data(top, commit, config, code, steps, tests, results, problem)
    repo.save(here, "results.json", results)
    counts = {s: sum(f["state"] == s for f in data["files"]) for s in ("green", "yellow", "red", "none", "gray")}
    record = {"commit": commit, "pr": steps[-1]["pr"] if steps else None, "date": steps[-1]["date"] if steps else None, "counts": counts}
    os.makedirs(args.out, exist_ok=True)
    write_page(args.out, data)
    with open(os.path.join(args.out, "record.json"), "w", encoding="utf-8") as f:
        json.dump(record, f)
    # What `published` records, kept with the page so that another build in between cannot stand in for it.
    # watch: the paths a merge must touch to make this page out of date
    # minus the files under the root that are neither code nor read by a test (a README): a merge of only those changes nothing
    inside, _ = repo.locate_config(top, args.settings, args.project)
    rules = code.rules and "/".join(p for p in (config["root"], code.rules) if p)
    named = [p for p in (plan["map"], rules, inside) if p]
    code_files, read = set(code.source + code.tests + code.helpers), {line.split("\t", 1)[1] for line in read}
    quiet = ["/".join(p for p in (config["root"], line.split("\t", 1)[1]) if p) for line in listing
             if line.split("\t", 1)[1] not in code_files | read]
    with open(os.path.join(args.out, "build.json"), "w", encoding="utf-8") as f:
        json.dump({"commit": commit, "complete": not problem, "project": args.project,
                   "watch": [config["root"] or ".", *named] + [f":(exclude,literal){p}" for p in quiet if p not in named]}, f)
    summary(config, code, data, counts, todo, results)
    print(f"title: {data['title']}")
    print(f"built: {os.path.join(args.out, 'index.html')} from {commit[:8]} in {time.monotonic() - started:.0f} s")
    print(f"record for the Artifact's database: history/{commit[:8]} = {json.dumps(record)}")
    missing = [f for f in todo if f not in results]
    if problem:
        why = {"testsFail": "the tests fail on this commit before anything is broken",
               "noTests": "every test is skipped, so no breakage can be noticed", "timeLimit": f"the time limit of {limit} s was reached"}[problem]
        print(f"INCOMPLETE: {why}. Not measured (gray): {', '.join(missing) or 'nothing'}")
        return 3
    return 0


def summary(config, code, data, counts, todo, results):
    print(f"{len(code.source)} source files, {len(code.edges)} dependencies, {data['tests']} tests, {len(data['history'])} PRs")
    print("no test loads: " + (", ".join(f["path"] for f in data["files"] if f["state"] == "none") or "-"))
    fresh = [results[f] for f in todo if f in results]
    left = sum(r.get("excluded", 0) for r in fresh)
    print(f"measured now: {len(fresh)} files, {sum(r['tried'] + r.get('excluded', 0) for r in fresh)} breakages"
          + (f" ({left} left out: the command failed with no failing test)" if left else "") + "; "
          f"kept: {len(results) - sum(f in results for f in todo)} files; " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    warnings(code)


def warnings(code):
    if not code.rules:
        print("no dependency rules in the root folder, so no direction is checked")
    drawn = sum(len(code.parts_of(m["id"])[0]) or 1 for m in code.modules)
    if not 5 <= drawn <= 15:
        print(f"{drawn} modules are drawn (components of the design map with code, a parent counted by its children); a map "
              "reads best with about 5 to 15. If they do not match how the code is divided, refine the map with "
              "repo-setup:design-flow (step structure)")
    for (a, b), rule in code.reverse.items():
        print(f"against the dependency rule {rule}: {a} -> {b}")
    for f, m in code.module.items():
        if m == cfg.UNCLASSIFIED:
            print(f"in no module: {f}")
    for f in code.source:
        for name in code.facts[f]["unresolved"]:
            print(f"import not found: {f} -> {name}")


def check(top, args):
    _, commit = newest(top)
    config = open_config(top, args, commit)
    plan = design.read(top, commit, config["root"], config["project"])
    with breakages.Copy() as copy:
        copy.export(top, commit, config["root"])
        breakages.setup(copy, config["test"].get("setup"))
        code = Code(config, copy.base, plan)
    print(f"{commit[:8]}: {len(code.source)} source files, {len(code.tests)} test files, {len(code.edges)} dependencies")
    print(f"design map: {code.map}; dependency rules: {code.rules or 'none'}")
    for m in code.modules:
        uses = sorted({code.module[b] for a, b in code.edges if code.module[a] == m["id"] != code.module[b]})
        print(f"- {m['id']}: {sum(v == m['id'] for v in code.module.values())} files; uses {', '.join(uses) or 'nothing'}")
        for p, fs in code.parts_of(m["id"])[0].items():
            print(f"  - {p}: {len(fs)} files")
    for m in code.planned:
        print(f"- {m['id']}: no source file under the root folder, so it is drawn as planned")
    for m in code.planned_parts:
        print(f"- {m['id']}: no source file under the root folder yet, so {code.up[m['id']]} has no ring for it")
    warnings(code)
    return 0


def source_hash(top, args):
    _, commit = newest(top)
    config = open_config(top, args, commit)
    path = "/".join(p for p in (config["root"], args.file) if p)
    print(digest(git(top, "show", f"{commit}:{path}", text=False)))
    return 0


def published(top, args):
    try:
        with open(os.path.join(args.out, "build.json"), encoding="utf-8") as f:
            last = json.load(f)
    except (OSError, ValueError):
        raise MapError(f"No build in {args.out}")
    here = repo.map_dir(top, last["project"])
    state = repo.load(here, "state.json")
    state["published"], state["watch"], state["project"] = last["commit"], last["watch"], last["project"]
    pending = state.get("pending")
    if last["complete"] and pending and repo.contains(top, last["commit"], pending["commit"]):
        del state["pending"]
    elif not last["complete"] and not pending:  # a first build that ran out of time: SessionStart says so
        state["pending"] = {"commit": last["commit"], "session": None}
    repo.save(here, "state.json", state)
    print(f"recorded: the Artifact shows {last['commit'][:8]}" + ("" if last["complete"] else "; parts are unmeasured, so the refresh stays pending"))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["check", "build", "hash", "published"])
    p.add_argument("file", nargs="?")
    p.add_argument("--settings", default=os.environ.get("CLAUDE_PLUGIN_OPTION_MODULE_MAP_SETTINGS", ""))
    p.add_argument("--project", default=".", help="the project's folder, from the repository's top, when the repository holds several")
    p.add_argument("--out")
    p.add_argument("--full", action="store_true", help="measure every file again")
    args = p.parse_args()
    if args.command in ("build", "published") and not args.out or args.command == "hash" and not args.file:
        p.error("build and published need --out, hash needs a file")
    top = repo.toplevel(os.getcwd())
    try:
        if not top:
            raise MapError("Not inside a git repository")
        args.project = repo.project_path(args.project)
        return {"check": check, "build": build, "hash": source_hash, "published": published}[args.command](top, args)
    except MapError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
