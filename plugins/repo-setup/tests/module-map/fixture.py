"""A small TypeScript repository with an origin, for the tests. Every file is short enough to read off what the map must say."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(os.path.dirname(HERE))
SCRIPTS = os.path.join(PLUGIN, "skills", "module-map", "scripts")
sys.path.insert(0, SCRIPTS)

FILES = {
    "app/domain/price.ts": """import type { Order } from "./types.ts";
export function total(order: Order): number {
	if (order.count > 10) return order.count * 90;
	return order.count * 100;
}
""",
    "app/domain/types.ts": "export interface Order { count: number }\n",
    "app/domain/price.test.ts": """import test from "node:test";
import assert from "node:assert";
import { total } from "./price.ts";
test("one costs 100", () => assert.equal(total({ count: 1 }), 100));
test("eleven get 10% off", () => assert.equal(total({ count: 11 }), 990));
test("ten do not", () => assert.equal(total({ count: 10 }), 1000));
""",
    "app/http/route.ts": """import { total } from "../domain/price.ts";
export { label } from "./label.ts";
export function route(count: string): string {
	if (count === "") throw new Error("no count");
	return String(total({ count: Number(count) }));
}
""",
    "app/http/label.ts": "export const label = (paid: boolean) => (paid ? \"paid\" : \"open\");\n",
    "app/http/route.test.ts": """import test from "node:test";
import { route } from "./route.ts";
test("a route answers", () => { route("2"); });
""",
    "app/main.ts": "import { route } from \"./http/route.ts\";\nif (process.argv[2]) console.log(route(process.argv[2]));\n",
    "app/package.json": "{\"type\": \"module\"}\n",
    "README.md": "x\n",
    # The design map, as design-flow writes it: component ids are paths under the settings' root
    "docs/design/architecture.md": """# Architecture

## Components

| Component | Responsibility |
|---|---|
| `domain` | Prices, without any input or output |
| `http` | Turns requests into prices |
| `main.ts` | Starts the program |
| `invoices` | Sends invoices |

## Boundaries

`http` uses `domain`. Nothing uses `main.ts`.
""",
    # The dependency rules, in dependency-cruiser's own format; paths are relative to app
    "app/.dependency-cruiser.json": json.dumps({"forbidden": [
        {"name": "domain-uses-nothing", "severity": "error", "from": {"path": "^domain/"}, "to": {"pathNot": "^domain/"}},
        {"name": "nothing-uses-main", "severity": "error", "from": {}, "to": {"path": "^main\\.ts$"}}],
        "options": {"tsPreCompilationDeps": True}}),
}
# One component of the design map with four children, its layers: domain, app, adapters and main. limits.ts is the
# parent's own file. order.ts uses app, which domain-is-pure forbids. row.ts holds types only and no test loads it.
# The boundaries table states what the rules allow between the children, so map and rules agree
LAYERED = {
    "srv/core/domain/order.ts": """import "../app/clock.ts";
export function discount(count: number): number {
	if (count > 10) return 10;
	return 0;
}
""",
    "srv/core/domain/order.test.ts": """import test from "node:test";
import assert from "node:assert";
import { discount } from "./order.ts";
test("eleven get 10", () => assert.equal(discount(11), 10));
test("ten get nothing", () => assert.equal(discount(10), 0));
""",
    "srv/core/app/clock.ts": "export const now = () => Date.now();\n",
    "srv/core/app/place.ts": """import { discount } from "../domain/order.ts";
export function place(count: number): number {
	if (count < 1) throw new Error("nothing to place");
	return discount(count);
}
""",
    "srv/core/app/place.test.ts": """import test from "node:test";
import assert from "node:assert";
import { place } from "./place.ts";
test("two get nothing off", () => assert.equal(place(2), 0));
test("none is refused", () => assert.throws(() => place(0)));
""",
    "srv/core/adapters/store.ts": """import { place } from "../app/place.ts";
export const save = (count: number) => (count === 0 ? "empty" : String(place(count)));
""",
    "srv/core/adapters/row.ts": "export interface Row { count: number }\n",
    "srv/core/main/start.ts": "import { save } from \"../adapters/store.ts\";\nconsole.log(save(Number(process.argv[2] ?? \"1\")));\n",
    "srv/core/limits.ts": "export const tooMany = (count: number) => count > 99;\n",
    "srv/core/limits.test.ts": """import test from "node:test";
import assert from "node:assert";
import { tooMany } from "./limits.ts";
test("a hundred is too many", () => assert.equal(tooMany(100), true));
test("ninety-nine is not", () => assert.equal(tooMany(99), false));
""",
    "srv/package.json": "{\"type\": \"module\"}\n",
    "docs/design/architecture.md": """# Architecture

## Components

| Component | Responsibility |
|---|---|
| `core` | Takes orders and prices them |
| `core/domain` | Discounts, without any input or output |
| `core/app` | Places orders |
| `core/adapters` | Stores orders |
| `core/main` | Starts the server |

## Boundaries

| Component | May use |
|---|---|
| `core/domain` | nothing |
| `core/app` | `core/domain` |
| `core/adapters` | `core/app`, `core/domain` |
| `core/main` | `core/adapters`, `core/app`, `core/domain` |
""",
    "srv/.dependency-cruiser.json": json.dumps({"forbidden": [
        {"name": "domain-is-pure", "severity": "error", "from": {"path": "^core/domain/"}, "to": {"pathNot": "^core/domain/"}},
        {"name": "app-uses-domain-only", "severity": "error", "from": {"path": "^core/app/"}, "to": {"pathNot": "^core/(app|domain)/"}},
        {"name": "adapters-not-main", "severity": "error", "from": {"path": "^core/adapters/"}, "to": {"path": "^core/main/"}},
        {"name": "only-main-uses-adapters", "severity": "error", "from": {"pathNot": "^core/(main|adapters)/"}, "to": {"path": "^core/adapters/"}}],
        "options": {"tsPreCompilationDeps": True}}),
}
# The same repository with the children taken out of the design map: the rules are finer than the map
FLAT_MAP = """# Architecture

## Components

| Component | Responsibility |
|---|---|
| `core` | Takes orders and prices them |

## Boundaries

Nothing outside uses `core`.
"""
# dependency-cruiser, installed once from the lockfile in fixtures/linter and linked into each temporary copy
with open(os.path.join(HERE, "fixtures", "linter", "package-lock.json"), "rb") as _lock:  # a new lockfile installs anew
    LINTER = os.path.join(tempfile.gettempdir(), "module-map-test-linter-" + hashlib.sha256(_lock.read()).hexdigest()[:10])
CONFIG = {
    "root": "app",
    "test": {"setup": f"ln -s {LINTER}/node_modules node_modules",
             "command": "node --test --test-reporter=junit --test-reporter-destination={report} \"**/*.test.ts\"", "timeLimitSeconds": 300},
}


def shared_readers(data):
    """The parser is installed once for all tests: every data directory links to the same readers."""
    shared = os.path.join(tempfile.gettempdir(), "module-map-test-readers")
    own = os.path.join(data, "module-map")
    os.makedirs(shared, exist_ok=True)
    os.makedirs(own, exist_ok=True)
    if not os.path.lexists(os.path.join(own, "readers")):
        os.symlink(shared, os.path.join(own, "readers"))


def install_linter():
    if os.path.isdir(os.path.join(LINTER, "node_modules")):
        return
    tmp = tempfile.mkdtemp(prefix="module-map-test-linter-")
    for name in ("package.json", "package-lock.json"):
        shutil.copy(os.path.join(HERE, "fixtures", "linter", name), tmp)
    subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=tmp, check=True, capture_output=True)
    try:
        os.rename(tmp, LINTER)
    except OSError:  # another test run installed it first
        shutil.rmtree(tmp, ignore_errors=True)


class Repo:
    """A checkout in a temporary folder, its bare origin, and a data directory for the plugin."""

    def __init__(self, files=FILES, config=CONFIG):
        install_linter()
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="mm-test-"))
        self.top, self.origin, self.tmp = (os.path.join(self.dir, d) for d in ("work", "origin.git", "tmp"))
        self.data = os.path.join(self.dir, "data", "repo-setup-test")
        self.out = os.path.join(self.dir, "out")
        os.makedirs(self.tmp)
        run("git", "init", "-q", "--bare", "-b", "main", self.origin)
        run("git", "init", "-q", "-b", "main", self.top)
        self.git("remote", "add", "origin", self.origin)
        self.n = 0
        self.commit({**files, **({".claude/module-map.json": json.dumps(config)} if config else {})})
        self.git("remote", "set-head", "origin", "main")

    def git(self, *args, cwd=None):
        return run("git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args, cwd=cwd or self.top)

    def commit(self, files, push=True):
        """Commit the files as a squash-merged PR; None removes a file. Returns the commit."""
        for path, text in files.items():
            full = os.path.join(self.top, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if text is None:
                os.remove(full)
            else:
                with open(full, "w", encoding="utf-8") as f:
                    f.write(text)
        self.n += 1
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"change {self.n} (#{self.n})")
        if push:
            self.git("push", "-q", "origin", "main")
        return self.git("rev-parse", "HEAD").strip()

    def merge_elsewhere(self, files):
        """A PR merged on the site: origin moves, this checkout does not know yet."""
        before = self.git("rev-parse", "HEAD").strip()
        self.git("pull", "-q", "--ff-only", "origin", "main")
        commit = self.commit(files)
        self.git("reset", "-q", "--hard", before)
        self.git("update-ref", "refs/remotes/origin/main", before)
        return commit

    def env(self):
        return {**os.environ, "CLAUDE_PLUGIN_DATA": self.data, "TMPDIR": self.tmp, "GIT_CONFIG_GLOBAL": os.devnull}

    def command(self, *args):
        return [sys.executable, "-B", os.path.join(SCRIPTS, "map.py"), *args]

    def map(self, *args):
        """(exit status, output) of map.py."""
        shared_readers(self.data)
        r = subprocess.run(self.command(*args), cwd=self.top, env=self.env(), capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def build(self, *args):
        status, output = self.map("build", "--out", self.out, *args)
        return status, output, self.page() if status in (0, 3) else None

    def page(self):
        with open(os.path.join(self.out, "index.html"), encoding="utf-8") as f:
            data = json.loads(re.search(r'id="data">(.*?)</script>', f.read(), re.S).group(1))
        data["by"] = {f["path"]: f for f in data["files"]}
        return data

    def hook(self, event, session="s1", **more):
        """What the hook prints for an event."""
        r = subprocess.run([sys.executable, "-B", os.path.join(PLUGIN, "hooks", "refresh.py")], text=True, capture_output=True, env=self.env(),
                           input=json.dumps({"hook_event_name": event, "session_id": session, "cwd": self.top, **more}))
        if r.returncode or r.stderr:
            raise AssertionError(f"hook: {r.returncode} {r.stderr}")
        return r.stdout

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def files_under(top):
    """{path: content} of a folder, git's own files left out."""
    out = {}
    for d, dirs, names in os.walk(top):
        dirs[:] = [x for x in dirs if x != ".git"]
        for n in names:
            with open(os.path.join(d, n), "rb") as f:
                out[os.path.relpath(os.path.join(d, n), top)] = f.read()
    return out
