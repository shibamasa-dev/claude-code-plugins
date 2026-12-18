#!/usr/bin/env python3
"""Mechanics for the rule-test-check skill: a temp copy, one breakage at a time, restore, checksums, report.

The judgment (which rules, which breakages, which verdict) stays with the agents. This script makes the
parts that must never go wrong mechanical:

  start   stop when declared dependencies are not installed, copy the repository to a temp directory,
          record checksums and HEAD, number the design document for the extractor, run the test command
          twice as a baseline, print what a run will cost
  break   apply one breakage to the copy, run the tests (and the static checks while the tests stay green),
          run a probe with and without the breakage, restore the copy, record the result
  finish  compare the repository's checksums with the ones taken at start (telling files changed by commits
          made meanwhile from edits), remove the copy, write the report with working time apart from elapsed

Breakages only ever touch the copy. A lock makes them run one at a time, even when several matchers share
a run: parallel test runs make slow tests time out, and a timeout must never count as caught. Before a
breakage is applied, its originals are journaled, and the test process group is recorded, so a breakage
killed midway is undone, and its test run stopped, by the next `break` or by `finish`.

Dependency directories (node_modules, .venv, venv) are copied too, with absolute links and editable-install
paths that point into the repository rewritten to the copy, so tests in the copy neither import nor write
the repository's own files.

Usage (RUN is the run directory that start prints):
  rtc.py start --repo DIR --design FILE --test-cmd CMD [--check-cmd CMD] [--run-id ID]
  rtc.py break --run RUN SPEC.json
  rtc.py finish --run RUN [--tokens N] [--verdicts FILE ...]

A verdict may carry "entry_untested" (with caught: the entry point that calls the decision, which no test
loads) and "unrelated_failures" ([{"label", "why"}]: failing breakages that failed for a reason other than
the rule, which then count as green). rules.json may carry "doubts" ([{"rule", "about", "note"}]).

SPEC.json: {"rule": "R12", "label": "route passes a librarian actor",
            "edits": [{"file": "src/http/routes.ts", "old": "...", "new": "..."}],
            "probe": "node probe.mjs"}            # optional; runs in the copy, RTC_COPY is set
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

# Directories that are never copied or hashed. Dependency directories are copied but not hashed: hashing
# them is slow, and breakages never touch them.
SKIP = {".git", ".context", "__pycache__", ".pytest_cache", ".mypy_cache"}
LINK = {"node_modules", ".venv", "venv"}
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# Python must not reuse bytecode compiled before a breakage (its cache is keyed on whole-second mtimes).

VERDICTS = ["caught", "partly", "missed", "no test", "static", "by review", "outside", "code differs",
            "rule wrong"]
SEVERITY_ORDER = {"must": 0, "should": 1, "minor": 2}

# Cost of the trial this skill was built from, used for the estimate start prints.
TRIAL = {"design_lines": 947, "extract_tokens": 210000, "extract_minutes": 7,
         "matcher_tokens_per_rule": 2800, "agent_seconds_per_breakage": 15}


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def files_of(root):
    """Relative paths of every file and symlink under root, skipping SKIP and LINK directories.

    A symlink is listed itself (to a file or a directory) and never followed."""
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and x not in LINK)
        for f in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            p = os.path.join(d, f)
            if os.path.islink(p) or os.path.isfile(p):
                out.append(os.path.relpath(p, root))
    return sorted(out)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            h.update(block)
    return h.hexdigest()


def manifest(root):
    """Checksum of each file; for a symlink, where it points."""
    out = {}
    for p in files_of(root):
        path = os.path.join(root, p)
        out[p] = "link:" + os.readlink(path) if os.path.islink(path) else sha(path)
    return out


def rebase(value, repos, copy):
    """value with a leading repository path (in any of its spellings) replaced by the copy's path."""
    norm = os.path.normpath(value) if os.path.isabs(value) else value  # /a//b and /a/b/ name /a/b
    for repo in repos:
        if norm == repo or norm.startswith(repo + os.sep):
            return copy + norm[len(repo):]
    return value


def names_repository(cmd, state):
    """A command that names the repository by its absolute path would run the original, not the copy.
    The run directory is allowed: probes are kept there and read the copy through $RTC_COPY."""
    if state.get("run"):
        rel = os.path.relpath(state["run"], state["repo"])
        for repo in state["repo_paths"]:
            cmd = cmd.replace(os.path.join(repo, rel), "")
    return any(repo in cmd for repo in state["repo_paths"])


def git_env():
    """The environment for git run inside the repository: no GIT_DIR, GIT_WORK_TREE or other variable that
    would point git at another repository than the working directory."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def copy_env(state):
    """The environment for commands run in the copy: every path into the repository found in an
    environment variable (an activated venv's PATH and VIRTUAL_ENV, PYTHONPATH, NODE_PATH, ...) points
    at the copy instead, so the tests run the copy's code and tools."""
    repos, copy = state["repo_paths"], state["copy"]

    def one(part):
        new = rebase(part, repos, copy)
        if new == part and os.path.isabs(part):  # spelled through a link, such as /tmp for /private/tmp
            real = os.path.realpath(part)
            new = rebase(real, repos, copy) if rebase(real, repos, copy) != real else part
        return new
    env = {k: os.pathsep.join(one(part) for part in v.split(os.pathsep)) for k, v in os.environ.items()}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run_cmd(cmd, cwd, timeout, env, pidfile=None):
    """Run a shell command in its own process group. Returns (status, seconds, output).

    The process group is written to pidfile while it runs, so a later call can stop it if this one is
    killed, and it is killed here whenever this function leaves early (timeout, signal, error)."""
    start = time.time()
    p = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env=env, start_new_session=True)
    if pidfile:
        with open(pidfile, "w") as f:
            f.write(str(p.pid))
    try:
        out, _ = p.communicate(timeout=timeout)
        status = "pass" if p.returncode == 0 else "fail"
    except subprocess.TimeoutExpired:
        kill_group(p.pid)
        out, _ = p.communicate()
        status = "timeout"
    except BaseException:
        kill_group(p.pid)
        raise
    finally:
        if pidfile and os.path.exists(pidfile):
            os.remove(pidfile)
    return status, round(time.time() - start, 2), out.decode("utf-8", "replace")


def tail(text, n=25):
    return "\n".join(text.rstrip().splitlines()[-n:])


def exclude_context(repo):
    """Keep .context/ out of git status without touching the tracked .gitignore."""
    r = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"], cwd=repo,
                       capture_output=True, text=True, env=git_env())
    if r.returncode != 0:
        return
    path = os.path.join(repo, r.stdout.strip())
    try:
        with open(path) as f:
            if ".context/" in f.read().split():
                return
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write("\n.context/\n")


def git_head(repo):
    """The commit checked out in the repository, or None outside git."""
    r = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=repo, capture_output=True, text=True,
                       env=git_env())
    return r.stdout.strip() or None


def git_lines(repo, *args):
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, env=git_env())
    return [x for x in r.stdout.splitlines() if x] if r.returncode == 0 else []


def missing_dependencies(repo):
    """The install command to run when the repository declares dependencies that are not installed, or None.

    Only what can be told from files at the root: a package.json with dependencies or workspaces and no
    node_modules (Yarn Plug'n'Play has none on purpose), or a uv.lock without the environment uv uses (.venv,
    or UV_PROJECT_ENVIRONMENT)."""
    def has(name):
        return os.path.exists(os.path.join(repo, name))
    try:
        pkg = load(os.path.join(repo, "package.json"))
    except ValueError:  # not JSON: the test command will say so
        pkg = None
    if isinstance(pkg, dict) and not has("node_modules") and not has(".pnp.cjs"):
        if pkg.get("workspaces") or any(pkg.get(k) for k in ("dependencies", "devDependencies",
                                                               "optionalDependencies")):
            for lock, cmd in (("pnpm-lock.yaml", "pnpm install --frozen-lockfile"),
                              ("yarn.lock", "yarn install --frozen-lockfile"),
                              ("bun.lock", "bun install --frozen-lockfile"),
                              ("bun.lockb", "bun install --frozen-lockfile"),
                              ("package-lock.json", "npm ci"), ("npm-shrinkwrap.json", "npm ci")):
                if has(lock):
                    return cmd, "package.json declares dependencies and there is no node_modules"
            return "npm install", "package.json declares dependencies and there is no node_modules"
    venv = os.environ.get("UV_PROJECT_ENVIRONMENT") or ".venv"
    if has("uv.lock") and not has(venv):  # an absolute path stays as it is in os.path.join
        return "uv sync", f"uv.lock is there and {venv} is not"
    return None


def repoint(root, repos, copy):
    """In a copied dependency directory, point what pointed into the repository at the copy instead.

    Absolute symlinks into the repository (workspace packages) are relinked, and small text files that
    name the repository's path (editable-install .pth and finder files, venv scripts) are rewritten, so
    tests in the copy import the copy's code. Returns the paths changed, relative to the copy."""
    changed = []
    for d, dirs, files in os.walk(root):
        for name in dirs + files:
            path = os.path.join(d, name)
            if os.path.islink(path):
                target = os.readlink(path)
                new = rebase(target, repos, copy) if os.path.isabs(target) else target
                if new != target:
                    os.remove(path)
                    os.symlink(new, path)
                    changed.append(os.path.relpath(path, copy))
            elif name in files and (name.endswith(".pth") or name.startswith("__editable__")
                                    or os.path.basename(d) in ("bin", "Scripts", ".bin")):
                try:
                    if os.path.getsize(path) > 1 << 20:
                        continue
                    with open(path, "rb") as f:
                        data = f.read()
                except OSError:
                    continue
                new = data
                for repo in repos:  # longest first, so a path that contains another is replaced whole
                    new = new.replace(repo.encode(), copy.encode())
                if new != data:
                    with open(path, "wb") as f:
                        f.write(new)
                    changed.append(os.path.relpath(path, copy))
    return changed


# ---------------------------------------------------------------------------- start

def cmd_start(a):
    repo = os.path.realpath(a.repo)
    design = os.path.realpath(a.design)
    if not os.path.isfile(design):
        sys.exit(f"design document not found: {a.design}")
    run_id = a.run_id or datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    if not RUN_ID.match(run_id):
        sys.exit("--run-id takes letters, digits, '.', '_' and '-', starting with a letter or digit")
    missing = missing_dependencies(repo)
    if missing:
        sys.exit(f"dependencies are not installed: {missing[1]}. Run `{missing[0]}` in the repository (the copy "
                 "takes its dependency directories from there), then start again. Nothing was copied or run.")
    run =os.path.join(repo, ".context", "testing", "rule-test-check", run_id)
    if os.path.exists(os.path.join(run, "state.json")):
        sys.exit(f"run {run_id} already exists: {run}")
    t_start = time.time()
    os.makedirs(run, exist_ok=True)
    exclude_context(repo)

    head = git_head(repo)  # before the design and the snapshot: a commit after this shows as a moved HEAD
    with open(design, encoding="utf-8") as f:
        lines = f.read().splitlines()
    with open(os.path.join(run, "design.txt"), "w", encoding="utf-8") as f:
        for n, line in enumerate(lines, 1):
            f.write(f"{n:5d}| {line}\n")

    before = manifest(repo)
    save(os.path.join(run, "manifest.json"), before)

    # the repository as resolved and as given (a link such as /tmp -> /private/tmp gives two spellings)
    repo_paths = sorted({repo, os.path.abspath(a.repo).rstrip(os.sep)}, key=len, reverse=True)
    for name, cmd in (("--test-cmd", a.test_cmd), ("--check-cmd", a.check_cmd or "")):
        if names_repository(cmd, {"repo_paths": repo_paths}):
            sys.exit(f"{name} names the repository by its absolute path, so it would run the original instead "
                     "of the copy. Write paths relative to the repository; commands run from the copy's root.")
    copy = tempfile.mkdtemp(prefix=f"rtc-{run_id}-")
    for rel in before:
        src, dst = os.path.join(repo, rel), os.path.join(copy, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            # a link into the repository points at the same place in the copy; one leaving it keeps its target
            target = os.readlink(src)
            whole = os.path.normpath(os.path.join(os.path.dirname(src), target))
            inside = rebase(whole, [repo], copy) != whole
            os.symlink(target if not os.path.isabs(target) and inside
                       else rebase(whole, repo_paths, copy), dst)
        else:
            shutil.copy2(src, dst)
    t0 = time.time()
    rewritten = []
    for d, dirs, _ in os.walk(repo):
        for x in list(dirs):
            if x in LINK:
                rel = os.path.relpath(os.path.join(d, x), repo)
                shutil.copytree(os.path.join(d, x), os.path.join(copy, rel), symlinks=True)
                rewritten += repoint(os.path.join(copy, rel), repo_paths, copy)
        dirs[:] = [x for x in dirs if x not in SKIP and x not in LINK]
    if git_head(repo) != head:
        shutil.rmtree(copy, ignore_errors=True)
        sys.exit("the checkout moved (a new commit) while start was copying the repository, so the copy and the "
                 "checksums may mix two commits. Start again once it is quiet.")

    state = {"repo": repo, "repo_paths": repo_paths, "design": os.path.relpath(design, repo), "copy": copy, "run": run,
             "test_cmd": a.test_cmd, "check_cmd": a.check_cmd, "started": now(), "started_ts": t_start,
             "head": head,
             "baseline": [], "dependency_copy_seconds": round(time.time() - t0, 1),
             "dependency_paths_repointed": rewritten}
    save(os.path.join(run, "state.json"), state)

    # a killed start leaves its test run recorded where the next break or finish stops it
    journal = os.path.join(run, "journal")
    os.makedirs(journal, exist_ok=True)
    pidfile = os.path.join(journal, "child.pid")
    for s_ in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s_, _raise)
    try:
        baseline(a, state, copy, pidfile)
    except Interrupted:
        sys.exit("start was interrupted; its test run was stopped. Start a new run.")
    state["ready"] = True
    state["ready_ts"] = time.time()
    save(os.path.join(run, "state.json"), state)
    print_start(state, lines, rewritten)


def baseline(a, state, copy, pidfile):
    run = state["run"]
    for _ in range(2):
        status, secs, out = run_cmd(a.test_cmd, copy, a.timeout, copy_env(state), pidfile)
        state["baseline"].append({"tests": status, "seconds": secs})
        if status != "pass":
            save(os.path.join(run, "state.json"), state)
            print(tail(out), file=sys.stderr)
            sys.exit("baseline: the test command is not green in the copy. A breakage could not be told apart "
                     "from this failure. Fix the command, or exclude the failing or flaky tests from it, and "
                     "start a new run.")
    if a.check_cmd:
        status, secs, out = run_cmd(a.check_cmd, copy, a.timeout, copy_env(state), pidfile)
        state["baseline_check"] = {"check": status, "seconds": secs}
        if status != "pass":
            save(os.path.join(run, "state.json"), state)
            print(tail(out), file=sys.stderr)
            sys.exit("baseline: the check command is not green in the copy. Fix it or leave it out.")


def print_start(state, lines, rewritten):
    secs = max(b["seconds"] for b in state["baseline"])
    k = len(lines) / TRIAL["design_lines"]
    print(json.dumps({
        "run": state["run"],
        "copy": state["copy"],
        "design_lines": len(lines),
        "baseline_test_seconds": secs,
        "dependency_copy_seconds": state["dependency_copy_seconds"],
        "dependency_paths_repointed": len(rewritten),
        "estimate": {
            "extract_tokens": int(TRIAL["extract_tokens"] * k),
            "extract_minutes": round(TRIAL["extract_minutes"] * k, 1),
            "seconds_per_breakage": round(secs + TRIAL["agent_seconds_per_breakage"], 1),
            "matcher_tokens_per_rule": TRIAL["matcher_tokens_per_rule"],
            "basis": "a trial on a 947-line design: 210k tokens and 7 minutes to extract 230 rules; "
                     "300-350k tokens per matcher for about 190 breakages each",
        },
    }, indent=1))


# ---------------------------------------------------------------------------- break

class Interrupted(Exception):
    pass


def _raise(signum, frame):
    raise Interrupted(signum)


def recover(run, copy):
    """Stop a test run left behind by a killed breakage, and undo the breakage."""
    journal = os.path.join(run, "journal")
    pidfile = os.path.join(journal, "child.pid")
    if os.path.exists(pidfile):
        try:
            with open(pidfile) as f:
                kill_group(int(f.read().strip()))
        except ValueError:
            pass
        os.remove(pidfile)
    pending = load(os.path.join(journal, "pending.json"))
    if not pending:
        return []
    for i, rel in enumerate(pending["files"]):
        shutil.copy2(os.path.join(journal, f"{i}.orig"), os.path.join(copy, rel))
    os.remove(os.path.join(journal, "pending.json"))
    return pending["files"]


def check_clean(run, copy, files):
    """The copy's files match the repository's checksums taken at start."""
    m = load(os.path.join(run, "manifest.json"), {})
    return [f for f in files if sha(os.path.join(copy, f)) != m.get(f)]


def cmd_break(a):
    run = os.path.realpath(a.run)
    state = load(os.path.join(run, "state.json"))
    if not state:
        sys.exit(f"no run at {a.run}")
    if state.get("finished"):
        sys.exit("this run is finished; start a new one")
    if not state.get("ready"):
        with open(os.path.join(run, "lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            recover(run, state["copy"])  # stop the test run a killed start left behind
        sys.exit("this run's start did not finish (no green baseline); start a new run")
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    copy = state["copy"]
    edits = spec.get("edits") or []
    if not spec.get("rule") or not edits:
        sys.exit("the spec needs a rule and at least one edit")
    if spec.get("probe") and names_repository(spec["probe"], state):
        sys.exit("the probe names the repository by its absolute path, so it would read the original. "
                 "Use paths relative to the copy, or $RTC_COPY.")

    lock = open(os.path.join(run, "lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)  # one breakage at a time, across matchers
    old = {s: signal.signal(s, _raise) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    journal = os.path.join(run, "journal")
    os.makedirs(journal, exist_ok=True)
    pidfile = os.path.join(journal, "child.pid")
    result = {"rule": spec["rule"], "label": spec.get("label", ""), "at": now()}
    applied = False
    files = []
    try:
        recovered = recover(run, copy)
        if recovered:
            result["recovered_from_interrupted_breakage"] = recovered

        # Validate every edit before touching anything.
        new_text = {}
        for e in edits:
            rel = os.path.normpath(e["file"])
            path = os.path.join(copy, rel)
            if (rel.startswith("..") or os.path.isabs(rel) or os.path.islink(path) or not os.path.isfile(path)
                    or not os.path.realpath(path).startswith(os.path.realpath(copy) + os.sep)):
                sys.exit(f"not a file in the copy: {e['file']}")
            text = new_text.get(rel)
            if text is None:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                files.append(rel)
            count = text.count(e["old"])
            if count != 1:
                sys.exit(f"`old` must occur exactly once in {rel}; it occurs {count} times")
            new_text[rel] = text.replace(e["old"], e["new"], 1)
        dirty = check_clean(run, copy, files)
        if dirty:
            sys.exit(f"the copy differs from the repository before the breakage: {dirty}")
        result["files"] = files

        def apply():
            for i, rel in enumerate(files):
                shutil.copy2(os.path.join(copy, rel), os.path.join(journal, f"{i}.orig"))
            save(os.path.join(journal, "pending.json"), {"files": files, "rule": spec["rule"]})
            for rel in files:
                with open(os.path.join(copy, rel), "w", encoding="utf-8") as f:
                    f.write(new_text[rel])

        apply()
        applied = True
        timeout = max(a.timeout, 10 * max(b["seconds"] for b in state["baseline"]))
        status, secs, out = run_cmd(state["test_cmd"], copy, timeout, copy_env(state), pidfile)
        result.update({"tests": status, "seconds": secs})
        if status == "fail":
            result["failed_output"] = tail(out)
        result["check"] = "not run"
        # the check runs whenever the probe may: a failure later discounted as unrelated leaves it green
        if state.get("check_cmd") and (status == "pass" or status == "fail" and spec.get("probe")):
            cstatus, _, cout = run_cmd(state["check_cmd"], copy, timeout, copy_env(state), pidfile)
            result["check"] = cstatus
            if cstatus == "fail":
                result["check_output"] = tail(cout, 10)
        result["probe"] = "not run"
        # The probe runs on a failing breakage too: when the failure turns out unrelated to the rule (test
        # order, say), the matcher discounts it, and the probe is what shows whether the rule was broken.
        if status in ("pass", "fail") and result["check"] in ("not run", "pass") and spec.get("probe"):
            # clean, broken, clean: a probe whose two clean runs differ (state it leaves behind, times,
            # random ids) can't show a change, so it is "unstable", never "changed".
            env = dict(copy_env(state), RTC_COPY=copy)
            recover(run, copy)
            clean1 = run_cmd(spec["probe"], copy, timeout, env, pidfile)
            apply()
            broken = run_cmd(spec["probe"], copy, timeout, env, pidfile)
            recover(run, copy)
            clean2 = run_cmd(spec["probe"], copy, timeout, env, pidfile)
            outcome = lambda r: (r[0], r[2])
            result["probe_status"] = [clean1[0], broken[0], clean2[0]]
            if "timeout" in result["probe_status"]:
                result["probe"] = "timeout"  # a probe that did not finish shows nothing; make it faster or rerun
            elif outcome(clean1) != outcome(clean2):
                result["probe"] = "unstable"
            else:
                result["probe"] = "unchanged" if outcome(broken) == outcome(clean1) else "changed"
            result["probe_broken"] = tail(broken[2], 10)
            result["probe_clean"] = tail(clean1[2], 10)
    except Interrupted:
        result["tests"] = "interrupted"
    finally:
        recover(run, copy)
        dirty = check_clean(run, copy, files) if applied else []
        for s_, h in old.items():
            signal.signal(s_, h)
        if dirty:
            result["restore_failed"] = dirty
        if applied:  # a spec refused before any edit leaves no record
            result["ended"] = now()
            try:  # the breakage's number, for naming this one record (labels may repeat)
                with open(os.path.join(run, "results.jsonl"), encoding="utf-8") as f:
                    result["n"] = sum(1 for x in f if x.strip()) + 1
            except FileNotFoundError:
                result["n"] = 1
            with open(os.path.join(run, "results.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
    print(json.dumps(result, indent=1, ensure_ascii=False))
    if result.get("restore_failed"):
        sys.exit("the copy could not be restored; stop and start a new run")


# ---------------------------------------------------------------------------- finish

def discounted(v, results):
    """(ids of the failing breakages the matcher says failed for a reason other than the rule, problem).

    A discount names a breakage by its label, and by its number `n` too when the label was used for more
    than one failing breakage of the rule, so one discount never covers a failure it was not meant for."""
    failing = [r for r in results if r["rule"] == v["rule"] and r.get("tests") == "fail"]
    off = set()
    for x in v.get("unrelated_failures") or []:
        if not isinstance(x, dict):
            continue
        hits = [r for r in failing if r.get("label") == x.get("label")
                and ("n" not in x or r.get("n") == x["n"])]
        if not hits:
            return off, (f"unrelated_failures names {x.get('label')!r}" + (f" n={x['n']}" if "n" in x else "")
                         + ", which is not a failing breakage of this rule")
        if len(hits) > 1:
            return off, (f"unrelated_failures names {x.get('label')!r}, which {len(hits)} failing breakages of "
                         f"this rule carry (n={', '.join(str(r.get('n')) for r in hits)}); add the n of the one "
                         "you mean")
        off.add(id(hits[0]))
    return off, None


def sort_results(v, results):
    """(failing, green and changed, green and check failed) breakages of the verdict's rule. A failure the
    matcher discounted as unrelated to the rule (test order, a shared fixture) is no catch: the breakage
    counts as green."""
    mine = [r for r in results if r["rule"] == v["rule"]]
    off = discounted(v, results)[0]
    fail = [r for r in mine if r.get("tests") == "fail" and id(r) not in off]
    green = [r for r in mine if r.get("tests") == "pass" or id(r) in off]
    # green and changed also needs the check command to have passed, if there is one (a check that timed out
    # has not shown it misses the breakage)
    green_changed = [r for r in green if r.get("check") in ("not run", "pass") and r.get("probe") == "changed"]
    return fail, green_changed, [r for r in green if r.get("check") == "fail"]


def evidence_problem(v, results):
    """Why the recorded breakage results do not support the verdict, or None."""
    problem = discounted(v, results)[1]
    if problem:
        return problem
    if v.get("entry_untested") and v["verdict"] != "caught":
        return "entry_untested goes with caught; a partly already says a way of breaking it was not caught"
    fail, green_changed, green_check_failed = sort_results(v, results)
    if v["verdict"] == "caught" and not fail:
        return "caught needs a breakage that made a test fail (one discounted in unrelated_failures does not count)"
    if v["verdict"] == "caught" and green_changed:
        return "caught, but a green breakage changed behavior (" + green_changed[0]["label"] + "): that is partly"
    if v["verdict"] == "missed" and not green_changed:
        return "missed needs a green breakage whose probe showed that behavior changed"
    if v["verdict"] == "missed" and fail:
        return "missed, but a breakage made a test fail (" + fail[0]["label"] + "): that is partly"
    if v["verdict"] == "partly" and not (fail and green_changed):
        return "partly needs one failing breakage and one green breakage whose probe showed a change"
    if v["verdict"] == "static" and not green_check_failed:
        return ("static needs a breakage that the check command failed on while the tests passed (or failed only "
                "for a discounted reason)")
    if v["verdict"] == "no test" and fail:
        return "no test, but a breakage made a test fail (" + fail[0]["label"] + "), so a test reaches it"
    return None


def split_changed(state, changed, after):
    """(changed by commits made during the run, edited otherwise, HEAD now).

    Another process may move the checkout while a run is going (a `git pull`). A file counts as changed by
    those commits when the commits between the HEAD recorded at start and HEAD now touch it and it matches
    HEAD now; anything else is an edit, which the run must never make."""
    repo, head0 = state["repo"], state.get("head")
    head1 = git_head(repo) if head0 else None
    if not changed or not head0 or not head1 or head1 == head0:
        return [], changed, head1

    # git names files from the top of the work tree; the repository given to start may be a folder below it
    prefix = (git_lines(repo, "rev-parse", "--show-prefix") or [""])[0]

    def z(*args):
        r = subprocess.run(["git", *args], cwd=repo, capture_output=True, env=git_env())
        return [x.decode("utf-8", "surrogateescape") for x in r.stdout.split(b"\0") if x]

    def here(paths):
        return {p[len(prefix):] for p in paths if p.startswith(prefix)}
    touched = here(z("diff", "--name-only", "--no-renames", "-z", head0, head1))

    def matches_head(p):
        """The file as it is now (its manifest entry, or absent) is what HEAD holds. git status is not
        asked: it hides ignored files and those marked assume-unchanged."""
        r = subprocess.run(["git", "cat-file", "-p", f"{head1}:{prefix}{p}"], cwd=repo, capture_output=True,
                           env=git_env())
        now_ = after.get(p)
        if r.returncode != 0:  # not in HEAD
            return now_ is None
        if now_ is not None and now_.startswith("link:"):
            return now_ == "link:" + r.stdout.decode("utf-8", "surrogateescape")
        return now_ == hashlib.sha256(r.stdout).hexdigest()
    by_commits = [p for p in changed if p in touched and matches_head(p)]
    return by_commits, [p for p in changed if p not in by_commits], head1


def timing(state, results, verdict_paths, rules_path):
    """Elapsed time (start to finish) and working time (start to the last file the agents wrote: rules.json,
    a breakage record, a verdict file), so a wait before finish is not counted as work."""
    t0 = state["started_ts"]
    ready = state.get("ready_ts", t0)
    rules_at = os.path.getmtime(rules_path) if os.path.exists(rules_path) else None
    ends = [datetime.datetime.fromisoformat(r["ended"]).timestamp() for r in results if r.get("ended")]
    ends += [os.path.getmtime(p) for p in verdict_paths if os.path.exists(p)]
    end = max([ready] + ([rules_at] if rules_at else []) + ends)
    extracted = rules_at if rules_at and rules_at <= end else ready
    return {"elapsed": time.time() - t0, "working": end - t0, "setup": ready - t0,
            "extraction": max(0, extracted - ready), "matching": max(0, end - extracted),
            "tests": sum(r.get("seconds") or 0 for r in results)}


def verdict_label(v):
    return "caught, entry untested" if v["verdict"] == "caught" and v.get("entry_untested") else v["verdict"]


def cell(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def cmd_finish(a):
    run = os.path.realpath(a.run)
    state = load(os.path.join(run, "state.json"))
    if not state:
        sys.exit(f"no run at {a.run}")
    lock = open(os.path.join(run, "lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    if os.path.isdir(state["copy"]):
        recover(run, state["copy"])
        shutil.rmtree(state["copy"], ignore_errors=True)
    if os.path.exists(state["copy"]):
        state["copy_left"] = state["copy"]
        print(f"the temp copy could not be removed: {state['copy']}", file=sys.stderr)
    before = load(os.path.join(run, "manifest.json"), {})
    after = manifest(state["repo"])
    changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    by_commits, edited, head = split_changed(state, changed, after)
    state["finished"] = now()
    state["checksums"] = "CHANGED" if edited else "new commits" if by_commits else "unchanged"
    state["changed_files"] = edited
    state["changed_by_commits"] = by_commits
    save(os.path.join(run, "state.json"), state)

    rules = load(os.path.join(run, "rules.json"), {})
    rule_list = rules.get("rules", []) if isinstance(rules, dict) else rules
    ambiguities = rules.get("ambiguities", []) if isinstance(rules, dict) else []
    by_id = {r["id"]: r for r in rule_list}
    results = []
    try:
        with open(os.path.join(run, "results.jsonl"), encoding="utf-8") as f:
            results = [json.loads(x) for x in f if x.strip()]
    except FileNotFoundError:
        pass
    verdicts = []
    for path in a.verdicts:
        data = load(path, [])
        verdicts.extend(data.get("verdicts", []) if isinstance(data, dict) else data)

    problems = []
    seen = set()
    for v in verdicts:
        if v.get("rule") in seen:
            problems.append(f"{v.get('rule')}: more than one verdict")
        seen.add(v.get("rule"))
        if v.get("verdict") not in VERDICTS:
            problems.append(f"{v.get('rule')}: unknown verdict {v.get('verdict')!r}")
            continue
        if v["rule"] not in by_id:
            problems.append(f"{v['rule']}: not in rules.json")
            continue
        why = evidence_problem(v, results)
        if why:
            problems.append(f"{v['rule']}: {why}")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        sys.exit("the verdicts are not backed by the recorded breakages; fix them (or break again) and rerun "
                 "finish. The copy is gone, so a new breakage needs a new run.")

    order = ["missed", "partly", "no test", "code differs", "rule wrong", "static", "by review", "outside",
             "caught, entry untested", "caught"]
    verdicts.sort(key=lambda v: (SEVERITY_ORDER.get(by_id[v["rule"]].get("severity"), 9),
                                 order.index(verdict_label(v)), by_id[v["rule"]].get("line", 0)))
    with open(os.path.join(run, "verdicts.tsv"), "w", encoding="utf-8") as f:
        f.write("line\tseverity\tverdict\trule\n")
        for v in verdicts:
            r = by_id[v["rule"]]
            f.write(f"{r.get('line')}\t{r.get('severity')}\t{verdict_label(v)}\t{v['rule']}\n")

    t = timing(state, results, a.verdicts, os.path.join(run, "rules.json"))
    mins = lambda s: round(s / 60, 1)
    columns = VERDICTS[:1] + ["caught, entry untested"] + VERDICTS[1:]
    counts = {}
    for v in verdicts:
        sev = by_id[v["rule"]].get("severity", "?")
        counts.setdefault(sev, {}).setdefault(verdict_label(v), 0)
        counts[sev][verdict_label(v)] += 1
    checked = {v["rule"] for v in verdicts}
    out = [f"# Rule test check: {state['design']}", "",
           f"- Repository: {os.path.basename(state['repo'])}",
           f"- Working time: {mins(t['working'])} min, from start to the last file the agents wrote (copy and "
           f"baseline {mins(t['setup'])}, extraction {mins(t['extraction'])}, matching {mins(t['matching'])}; "
           f"test runs of breakages {mins(t['tests'])} of it)",
           f"- Elapsed: {mins(t['elapsed'])} min, started {state['started']}, finished {state['finished']} "
           "(includes waiting before finish)",
           f"- Tokens: {a.tokens if a.tokens else 'not given'} (subagents, from their completion notices; the "
           "main session's own use is not included)",
           f"- Breakages run: {len(results)} (one at a time, in a temp copy)",
           f"- Checksums of the repository: {state['checksums']}"
           + (f" (edited: {', '.join(edited)})" if edited else "")]
    if by_commits:
        log = git_lines(state["repo"], "log", "--format=%h %s", f"{state['head']}..{head}")
        out.append(f"- The checkout moved from {state['head'][:12]} to {head[:12]} during the run "
                   f"({len(log)} commit(s): {cell('; '.join(log[:5]))}{' ...' if len(log) > 5 else ''}). "
                   f"Files changed by those commits, not by this run: {', '.join(by_commits)}. "
                   f"The verdicts describe {state['head'][:12]}")
    if state.get("copy_left"):
        out.append(f"- The temp copy could not be removed: {state['copy_left']} (delete it by hand)")
    out += ["",
           "## Summary", "", "| Severity | " + " | ".join(columns) + " |",
           "|---|" + "---|" * len(columns)]
    for sev in ["must", "should", "minor"]:
        if sev in counts:
            out.append(f"| {sev} | " + " | ".join(str(counts[sev].get(x, 0)) for x in columns) + " |")
    out += ["", "`caught, entry untested`: the decision is caught, but the entry point that calls it (a route, a "
            "command) is loaded by no test. `caught` counts only the rest.",
            "", "## Rules", "",
            "| Line | Severity | Rule | Verdict | Breakage that stayed green | Missing test | Cause |",
            "|---|---|---|---|---|---|---|"]
    for v in verdicts:
        r = by_id[v["rule"]]
        green = list(dict.fromkeys(x["label"] for x in sort_results(v, results)[1]))
        shown = verdict_label(v) + (f" ({v['entry_untested']})" if isinstance(v.get("entry_untested"), str)
                                    else "")
        out.append(f"| {r.get('line')} | {r.get('severity')} | {cell(r.get('quote'))} | {cell(shown)} | "
                   f"{cell('; '.join(green))} | {cell(v.get('missing_test'))} | {cell(v.get('cause'))} |")
    notes = [v for v in verdicts if v.get("note")]
    if notes:
        out += ["", "## Notes", ""] + [f"- {v['rule']} (line {by_id[v['rule']].get('line')}): {v['note']}"
                                       for v in notes]
    unrelated = [(v["rule"], x) for v in verdicts for x in v.get("unrelated_failures") or [] if isinstance(x, dict)]
    if unrelated:
        out += ["", "## Failures not counted as catches", "",
                "The matcher judged that these failing breakages failed for a reason other than the rule.", ""]
        out += [f"- {rule}: {cell(x.get('label'))} — {cell(x.get('why') or 'no reason given')}"
                for rule, x in unrelated]
    doubts = rules.get("doubts", []) if isinstance(rules, dict) else []
    out += ["", "## The extractor's doubts, for you to decide", ""]
    out += [f"- {x.get('rule')} (line {by_id.get(x.get('rule'), {}).get('line')}, {x.get('about')}): "
            f"{cell(x.get('note'))}" for x in doubts if isinstance(x, dict)] or ["None."]
    out += ["", "## Sentences that read two ways", ""]
    out += [f"- Line {x.get('line')}: {cell(x.get('quote'))} — {cell('; or '.join(x.get('readings', [])))}"
            for x in ambiguities] or ["None found."]
    rest = [r for r in rule_list if r["id"] not in checked]
    out += ["", "## Not checked in this run", ""]
    out += [f"- {r['id']} (line {r.get('line')}, {r.get('severity')}): {cell(r.get('quote'))}"
            for r in rest] or ["None."]
    with open(os.path.join(run, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(json.dumps({"report": os.path.join(run, "report.md"), "verdicts": os.path.join(run, "verdicts.tsv"),
                      "checksums": state["checksums"], "changed_files": edited, "changed_by_commits": by_commits,
                      "minutes": mins(t["elapsed"]), "working_minutes": mins(t["working"]),
                      "elapsed_seconds": round(t["elapsed"], 1), "working_seconds": round(t["working"], 1)},
                     indent=1))
    lock.close()
    if edited:
        sys.exit("the repository changed during the run; see changed_files")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--repo", required=True)
    s.add_argument("--design", required=True)
    s.add_argument("--test-cmd", required=True)
    s.add_argument("--check-cmd")
    s.add_argument("--run-id")
    s.add_argument("--timeout", type=int, default=600)
    b = sub.add_parser("break")
    b.add_argument("--run", required=True)
    b.add_argument("--timeout", type=int, default=120)
    b.add_argument("spec")
    f = sub.add_parser("finish")
    f.add_argument("--run", required=True)
    f.add_argument("--tokens")
    f.add_argument("--verdicts", nargs="*", default=[])
    a = p.parse_args()
    {"start": cmd_start, "break": cmd_break, "finish": cmd_finish}[a.cmd](a)


if __name__ == "__main__":
    main()
