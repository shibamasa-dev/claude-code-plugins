#!/usr/bin/env python3
"""Builds the module map of a repository. No AI: git, the config file and the repository's own tests.

  map.py check     [--config PATH]             the modules as the config splits them, without running the tests
  map.py build     [--config PATH] --out DIR [--full]
                                               write DIR/index.html and DIR/record.json
  map.py hash      FILE                        the sourceHash of a dangerous case tried on FILE (from the root folder)
  map.py published                             remember that the last build is the one on the Artifact

Everything is read from the default branch on origin at one commit, never from the working tree (read_config in
repo.py names the one exception). build exits 0 when complete, 3 when a page was built but something could not be
measured, 1 when there is no page.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import breakages
import config as cfg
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

    def __init__(self, config, base):
        self.config, self.base = config, base
        paths = [os.path.relpath(os.path.join(d, f), base).replace(os.sep, "/") for d, dirs, names in walk(base) for f in names]
        self.source, self.tests, self.helpers = cfg.sort_files(config, paths)
        self.module = cfg.assign(config, self.source)
        self.facts = read_code(config.get("language", "typescript"), base, self.source + self.tests + self.helpers)
        known = set(self.source)
        self.edges = [(a, b) for a in self.source for b in self.facts[a]["imports"] if b in known]
        self.reverse = [e for e in self.edges if not cfg.allowed(config, self.module[e[0]], self.module[e[1]])]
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

    def key(self, path):
        """Changes when the file, a test that loads it or anything that test loads, or the way of measuring changes.

        Another source file the same test loads counts too: it can change whether a breakage here is noticed.
        """
        behind = sorted({p for t in self.loaded_by[path] for p in self.closure[t]} - {path})
        parts = [self.config["test"]["command"], str(breakages.PER_FILE), reader_version(self.config), self.hash(path)]
        return digest("\n".join(parts + [f"{p} {self.hash(p)}" for p in behind]).encode())

    def own_tests(self, tests):
        """{source file: names of its tests}: x.test.ts belongs to x.ts next to it, or to the one x.ts it loads."""
        out = {f: [] for f in self.source}
        stem = {}
        for f in self.source:
            stem.setdefault(os.path.basename(f).split(".")[0], []).append(f)
        for path, name in tests:
            folder, base = os.path.split(path)
            same = stem.get(base.split(".")[0], [])
            near = [f for f in same if os.path.dirname(f) == folder] or [f for f in same if f in self.closure.get(path, ())]
            if len(near) == 1:
                out[near[0]].append(name)
        return out


def reader_version(config):
    with open(os.path.join(READERS[config.get("language", "typescript")], "reader.mjs"), "rb") as f:
        return digest(f.read())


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


def open_config(top, option, commit):
    text, where = repo.read_config(top, option, commit)
    if text is None:
        raise MapError(f"No config file at {where}")
    if where == "working tree":
        print("note: the config file is not on the default branch yet; using the one in the working tree", file=sys.stderr)
    return cfg.parse(text)


def state_of(noticed, tried, loaded, fact):
    if fact["typesOnly"]:
        return "gray"
    if not loaded:
        return "none"
    if not tried:
        return "gray"
    return "green" if noticed / tried >= GREEN else "yellow" if noticed / tried >= YELLOW else "red"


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
        files.append({"path": f, "module": code.module[f], "lines": fact["lines"], "r": size, "dots": dots, "room": room,
                      "tests": own[f], "state": state, "noticed": r.get("noticed", 0), "tried": r.get("tried", 0),
                      "typesOnly": fact["typesOnly"], "places": len(fact["places"]), "cases": cases.get(f, []),
                      "first": first, "changes": changes, "often": len(changes) >= often and state in ("yellow", "red", "none")})
    modules = [dict(id=m["id"], role=m["role"], design=m.get("design", []), classified=True) for m in config["modules"]]
    if cfg.UNCLASSIFIED in code.module.values():
        modules.append({"id": cfg.UNCLASSIFIED, "role": "", "design": [], "classified": False})
    radius, spots = {}, {}
    for m in modules:
        members = [f for f in files if f["module"] == m["id"]]
        at, radius[m["id"]] = layout.pack([f["room"] for f in members])
        spots[m["id"]] = list(zip(members, at))
        m["tried"] = any(not c["stale"] for f in members for c in f["cases"])
    for o in config.get("planned", []):
        radius[o["id"]] = 5.0
    for o in config.get("external", []):
        radius[o["id"]] = len(o["id"]) * 0.41 + 1.3  # half the width of the box, which holds the name
    links = [tuple(pair) for pair in config.get("links", [])]
    between = sorted({(code.module[a], code.module[b]) for a, b in code.edges if code.module[a] != code.module[b]})
    for m in modules:  # a small disc has no room for its whole path
        m["name"] = labels["unclassified"] if not m["classified"] else m["id"].split("/")[-1] if radius[m["id"]] < 5 else m["id"]
    at = layout.place(radius, between + links, {m["id"]: m["name"] for m in modules})
    spot = lambda i: dict(zip(("x", "z", "y"), at[i]), r=round(radius[i], 2))
    for m in modules:
        m.update(spot(m["id"]))
        for f, (x, z) in spots[m["id"]]:
            f.update(x=round(m["x"] + x, 2), z=round(m["z"] + z, 2))
            del f["room"]
    index = {f["path"]: n for n, f in enumerate(files)}
    return {
        "title": config.get("title") or f"{repo.repo_name(top)} module map", "lang": config.get("lang", "en"),
        "labels": labels, "url": web_url(top), "commit": commit[:8], "problem": problem, "view": layout.VIEW,
        "often": often, "tests": len(tests), "modules": modules, "files": files,
        "external": [{"id": o["id"], "role": o.get("role", ""), **spot(o["id"])} for o in config.get("external", [])],
        "planned": [{"id": o["id"], "role": o.get("role", ""), **spot(o["id"])} for o in config.get("planned", [])],
        "links": links, "edges": [[index[a], index[b], int((a, b) in code.reverse)] for a, b in code.edges],
        "history": [{k: s[k] for k in ("pr", "hash", "date", "title")} for s in steps],
    }


def write_page(out, data):
    with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
        page = f.read()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    escape = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    page = page.replace("__LANG__", escape(data["lang"])).replace("__TITLE__", escape(data["title"])).replace("__DATA__", text)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def build(top, args):
    started = time.monotonic()
    _, commit = newest(top)
    config = open_config(top, args.config, commit)
    test, last = config["test"], {} if args.full else repo.load(top, "results.json")
    with breakages.Copy() as copy:
        copy.export(top, commit, config["root"])
        breakages.setup(copy, test.get("setup"))
        code = Code(config, copy.base)
        steps = history(top, commit, config["root"])
        limit = test.get("timeLimitSeconds", TIME_LIMIT)
        tests, passed, seconds = breakages.run_tests(copy, test["command"], limit)
        keys = {f: code.key(f) for f in code.source}
        # A file that is a link out of the copy is not broken: the write would reach the file it points to
        inside = os.path.realpath(copy.base) + os.sep
        can = [f for f in code.source if code.facts[f]["places"] and code.loaded_by[f]
               and os.path.realpath(os.path.join(copy.base, f)).startswith(inside)]
        results = {f: last[f] for f in can if last.get(f, {}).get("key") == keys[f]}
        todo = sorted((f for f in can if f not in results), key=lambda f: -len(of_file(steps, f)[1]))
        problem = "timeLimit" if seconds is None else "" if passed else "testsFail"
        if not problem:
            fresh = breakages.measure(copy, test["command"], {f: code.facts[f]["places"] for f in todo}, seconds,
                                      time.monotonic() + limit)
            results.update({f: {"key": keys[f], "noticed": n, "tried": t} for f, (n, t) in fresh.items()})
            if len(fresh) < len(todo):
                problem = "timeLimit"
        data = page_data(top, commit, config, code, steps, tests, results, problem)
    repo.save(top, "results.json", results)
    counts = {s: sum(f["state"] == s for f in data["files"]) for s in ("green", "yellow", "red", "none", "gray")}
    record = {"commit": commit, "pr": steps[-1]["pr"] if steps else None, "date": steps[-1]["date"] if steps else None, "counts": counts}
    repo.save(top, "build.json", {"commit": commit, "complete": not problem})
    os.makedirs(args.out, exist_ok=True)
    write_page(args.out, data)
    with open(os.path.join(args.out, "record.json"), "w", encoding="utf-8") as f:
        json.dump(record, f)
    summary(config, code, data, counts, todo, results)
    print(f"built: {os.path.join(args.out, 'index.html')} from {commit[:8]} in {time.monotonic() - started:.0f} s")
    print(f"record for the Artifact's database: history/{commit[:8]} = {json.dumps(record)}")
    missing = [f for f in todo if f not in results]
    if problem:
        why = {"testsFail": "the tests fail on this commit before anything is broken", "timeLimit": f"the time limit of {limit} s was reached"}[problem]
        print(f"INCOMPLETE: {why}. Not measured (gray): {', '.join(missing) or 'nothing'}")
        return 3
    return 0


def summary(config, code, data, counts, todo, results):
    print(f"{len(code.source)} source files, {len(code.edges)} dependencies, {data['tests']} tests, {len(data['history'])} PRs")
    print("no test loads: " + (", ".join(f["path"] for f in data["files"] if f["state"] == "none") or "-"))
    print(f"measured now: {sum(f in results for f in todo)} files, {sum(results[f]['tried'] for f in todo if f in results)} breakages; "
          f"kept: {len(results) - sum(f in results for f in todo)} files; " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    warnings(code)


def warnings(code):
    for a, b in code.reverse:
        print(f"against the declared direction: {a} -> {b}")
    for f, m in code.module.items():
        if m == cfg.UNCLASSIFIED:
            print(f"in no module: {f}")
    for f in code.source:
        for name in code.facts[f]["unresolved"]:
            print(f"import not found: {f} -> {name}")


def check(top, args):
    _, commit = newest(top)
    config = open_config(top, args.config, commit)
    with breakages.Copy() as copy:
        copy.export(top, commit, config["root"])
        code = Code(config, copy.base)
    print(f"{commit[:8]}: {len(code.source)} source files, {len(code.tests)} test files, {len(code.edges)} dependencies")
    for m in config["modules"]:
        uses = sorted({code.module[b] for a, b in code.edges if code.module[a] == m["id"] != code.module[b]})
        print(f"- {m['id']}: {sum(v == m['id'] for v in code.module.values())} files; uses {', '.join(uses) or 'nothing'}")
    warnings(code)
    return 0


def source_hash(top, args):
    _, commit = newest(top)
    config = open_config(top, args.config, commit)
    path = "/".join(p for p in (config["root"], args.file) if p)
    print(digest(git(top, "show", f"{commit}:{path}", text=False)))
    return 0


def published(top, _args):
    last = repo.load(top, "build.json")
    if not last:
        raise MapError("Nothing has been built on this machine")
    state = repo.load(top, "state.json")
    state["published"] = last["commit"]
    pending = state.get("pending")
    if last["complete"] and pending and repo.contains(top, last["commit"], pending["commit"]):
        del state["pending"]
    repo.save(top, "state.json", state)
    print(f"recorded: the Artifact shows {last['commit'][:8]}" + ("" if last["complete"] else "; parts are unmeasured, so the refresh stays pending"))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["check", "build", "hash", "published"])
    p.add_argument("file", nargs="?")
    p.add_argument("--config", default=os.environ.get("CLAUDE_PLUGIN_OPTION_MODULE_MAP_SETTINGS", ""))
    p.add_argument("--out")
    p.add_argument("--full", action="store_true", help="measure every file again")
    args = p.parse_args()
    if args.command == "build" and not args.out or args.command == "hash" and not args.file:
        p.error("build needs --out, hash needs a file")
    top = repo.toplevel(os.getcwd())
    try:
        if not top:
            raise MapError("Not inside a git repository")
        return {"check": check, "build": build, "hash": source_hash, "published": published}[args.command](top, args)
    except MapError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
