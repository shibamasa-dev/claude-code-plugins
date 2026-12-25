"""map.py on the small repository of fixture.py. The expected values are read off its source, or counted by node itself."""
import json
import math
import os
import re
import signal
import subprocess
import tempfile
import time
import unittest

from fixture import CONFIG, FILES, FLAT_MAP, HERE, LAYERED, Repo, files_under, shared_readers
from design import boundaries
import breakages
import config
import layout
import map as map_py
from repo import MapError

PRICE, TYPES, ROUTE, LABEL, MAIN = "domain/price.ts", "domain/types.ts", "http/route.ts", "http/label.ts", "main.ts"
ORDER, CLOCK, PLACE, STORE, ROW, START, LIMITS = ("core/domain/order.ts", "core/app/clock.ts", "core/app/place.ts", "core/adapters/store.ts",
                                                  "core/adapters/row.ts", "core/main/start.ts", "core/limits.ts")
# The rows the rules call for when the map has core alone, read off the rules in fixture.py: domain may use none of its
# siblings, app only domain (app-uses-domain-only), adapters all but main (adapters-not-main), main all of them
# (only-main-uses-adapters does not start from main)
CHILD_ROWS = ["| `core/adapters` | (what it owns, inside core) |", "| `core/app` | (what it owns, inside core) |",
              "| `core/domain` | (what it owns, inside core) |", "| `core/main` | (what it owns, inside core) |"]
BOUNDARY_ROWS = ["| `core/adapters` | `core/app`, `core/domain` |", "| `core/app` | `core/domain` |", "| `core/domain` | nothing |",
                 "| `core/main` | `core/adapters`, `core/app`, `core/domain` |"]


def with_config(**changes):
    return {".claude/module-map.json": json.dumps({**CONFIG, **changes})}


class Build(unittest.TestCase):
    def start(self, **kwargs):
        self.repo = Repo(**kwargs)
        self.addCleanup(self.repo.close)
        return self.repo

    def measured(self, output):
        return int(re.search(r"measured now: (\d+) files", output).group(1))

    def test_first_build(self):
        r = self.start()
        r.commit({"notes/else.ts": "export {};\n"})  # outside root
        with open(os.path.join(r.top, "app", PRICE), "a", encoding="utf-8") as f:
            f.write("// not committed\n")
        before = files_under(r.top)
        status, output, page = r.build()
        with self.subTest("complete"):
            self.assertEqual((status, page["problem"]), (0, ""), output)
        with self.subTest("the user's files are unchanged and no copy is left"):
            self.assertEqual(files_under(r.top), before)
            self.assertEqual(os.listdir(r.tmp), [])
        with self.subTest("reads the commit, not the working tree"):
            self.assertEqual(page["by"][PRICE]["lines"], 5)
        with self.subTest("modules: the components of the design map, with their responsibility"):
            self.assertEqual([(m["id"], m["role"]) for m in page["modules"]],
                             [("domain", "Prices, without any input or output"), ("http", "Turns requests into prices"), ("main.ts", "Starts the program")])
            self.assertEqual([m["id"] for m in page["planned"]], ["invoices"])
            self.assertEqual(page["modules"][1]["design"], ["Boundaries"])
        with self.subTest("dependencies"):
            paths = [f["path"] for f in page["files"]]
            self.assertEqual({(paths[a], paths[b]) for a, b, _ in page["edges"]}, {(PRICE, TYPES), (ROUTE, PRICE), (ROUTE, LABEL), (MAIN, ROUTE)})
        with self.subTest("tests, as node counts them"):
            summary = subprocess.run(["node", "--test", "--test-reporter=tap", "**/*.test.ts"], cwd=os.path.join(r.top, "app"), capture_output=True, text=True).stdout
            self.assertEqual(page["tests"], int(re.search(r"^# tests (\d+)", summary, re.M).group(1)))
            self.assertEqual(page["by"][PRICE]["tests"], ["one costs 100", "eleven get 10% off", "ten do not"])
        with self.subTest("strength"):
            # price: > to >= and the if, both noticed. route: === to !== noticed, the if and the throw not. label: the condition, not
            got = {p: (f["state"], f["noticed"], f["tried"]) for p, f in page["by"].items()}
            self.assertEqual(got, {PRICE: ("green", 2, 2), ROUTE: ("red", 1, 3), LABEL: ("red", 0, 1), MAIN: ("none", 0, 0), TYPES: ("gray", 0, 0)})

    def test_each_project_has_its_own_map(self):
        # A second project in the same repository, with its own design map, rules and settings file
        billing = {f"apps/billing/{p}": t for p, t in FILES.items() if p.startswith(("app/", "docs/"))}
        billing["apps/billing/docs/design/architecture.md"] = FILES["docs/design/architecture.md"].replace("Sends invoices", "Sends bills")
        r = self.start(files={**FILES, **billing, "apps/billing/.claude/module-map.json": json.dumps(CONFIG)})
        status, output, page = r.build("--project", "apps/billing")
        self.assertEqual(status, 0, output)
        self.assertEqual(page["title"], "Module map: work / apps/billing")
        self.assertEqual([(m["id"], m["role"]) for m in page["planned"]], [("invoices", "Sends bills")])
        self.assertEqual(sorted(page["by"]), sorted(f[len("app/"):] for f in FILES if f.startswith("app/") and f.endswith(".ts") and ".test." not in f))
        status, output, page = r.build()
        self.assertEqual((status, page["title"]), (0, "Module map: work"), output)
        # Its own results, not the other project's: every file a test loads is measured (price, route, label)
        self.assertEqual(self.measured(output), 3)

    def test_refresh_measures_only_what_changed(self):
        r = self.start()
        r.build()
        # route.test.ts loads route, price and label, so a change to one of them can change what the others' breakages do
        cases = [("a source file, so the files loaded by the same tests", {"app/" + LABEL: FILES["app/" + LABEL].replace("open", "due")}, 3),
                 ("a test, so the files it loads", {"app/http/route.test.ts": FILES["app/http/route.test.ts"] + "// more\n"}, 3),
                 ("nothing the tests load", {"app/" + MAIN: "export {};\n"}, 0),
                 ("a data file, which a test may read", {"app/domain/rates.json": "{}\n"}, 3),
                 ("a note no code names", {"app/domain/notes.md": "x\n"}, 0),
                 ("the setup command", with_config(test={**CONFIG["test"], "setup": CONFIG["test"]["setup"] + " && true"}), 3)]
        for what, change, files in cases:
            with self.subTest(what):
                r.commit(change)
                _, output, page = r.build()
                self.assertEqual(self.measured(output), files, output)
                self.assertEqual(page["files"], r.build("--full")[2]["files"])

    def test_link_out_of_the_copy_is_not_broken(self):
        r = self.start()
        outside = os.path.join(r.dir, "flag.ts")
        with open(outside, "w", encoding="utf-8") as f:
            f.write("export const on = (n: number) => n > 1;\n")
        os.symlink(outside, os.path.join(r.top, "app", "http", "flag.ts"))
        r.commit({"app/http/flag.test.ts": 'import test from "node:test";\nimport assert from "node:assert";\nimport { on } from "./flag.ts";\ntest("two is on", () => assert.ok(on(2)));\n'})
        page = r.build()[2]
        self.assertEqual((page["by"]["http/flag.ts"]["state"], page["by"]["http/flag.ts"]["tried"]), ("gray", 0))
        with open(outside, encoding="utf-8") as f:
            self.assertEqual(f.read(), "export const on = (n: number) => n > 1;\n")

    def test_red_line_and_unclassified(self):
        r = self.start()
        r.commit({"app/domain/types.ts": "import \"../http/label.ts\";\nexport interface Order { count: number }\n", "app/extra.ts": "export const a = 1;\n"})
        _, output, page = r.build()
        paths = [f["path"] for f in page["files"]]
        self.assertEqual([(paths[a], paths[b], rule) for a, b, rule in page["edges"] if rule], [(TYPES, LABEL, "domain-uses-nothing")])
        self.assertEqual([f["path"] for f in page["files"] if f["module"] == "unclassified"], ["extra.ts"])
        self.assertIn("in no module: extra.ts", output)

    def test_modules_and_directions_live_in_the_design_and_the_rules(self):
        r = self.start()
        r.commit({"app/domain/types.ts": "import \"../http/label.ts\";\nexport interface Order { count: number }\n"})
        before = r.build()[2]
        rules = json.loads(FILES["app/.dependency-cruiser.json"])
        rules["forbidden"] = rules["forbidden"][1:]  # domain may now use anything
        r.commit({"docs/design/architecture.md": FILES["docs/design/architecture.md"].replace("Turns requests into prices", "Answers requests"),
                  "app/.dependency-cruiser.json": json.dumps(rules)})
        page = r.build()[2]
        self.assertEqual([sum(1 for e in p["edges"] if e[2]) for p in (before, page)], [1, 0])
        self.assertEqual([m["role"] for m in page["modules"] if m["id"] == "http"], ["Answers requests"])

    def test_without_design_map_the_user_is_sent_to_design_flow(self):
        r = self.start(files={k: v for k, v in FILES.items() if not k.startswith("docs/")})
        status, output, _ = r.build()
        self.assertEqual(status, 1)
        self.assertIn("repo-setup:design-flow", output)

    def test_child_components_are_rings_in_their_parent(self):
        r = self.start(files=LAYERED, config={**CONFIG, "root": "srv"})
        status, output, page = r.build()
        with self.subTest("built, not stopped"):
            self.assertEqual((status, page["problem"]), (0, ""), output)
            self.assertRegex(output, r"(?m)^4 modules are drawn")
        core = page["modules"][0]
        with self.subTest("one disc, its four children as rings, the parent's own file on the disc"):
            self.assertEqual([m["id"] for m in page["modules"]], ["core"])
            self.assertEqual([p["id"] for p in core["parts"]], ["core/adapters", "core/app", "core/domain", "core/main"])
            self.assertEqual({p["id"]: p["role"] for p in core["parts"]}["core/app"], "Places orders")
            self.assertEqual({p["id"]: p["design"] for p in core["parts"]}["core/app"], ["Boundaries"])
            self.assertEqual({f["path"]: f["part"] for f in page["files"]},
                             {ORDER: "core/domain", CLOCK: "core/app", PLACE: "core/app", STORE: "core/adapters", ROW: "core/adapters",
                              START: "core/main", LIMITS: None})
            self.assertEqual({f["module"] for f in page["files"]}, {"core"})
        with self.subTest("a forbidden import between two children is red"):
            paths = [f["path"] for f in page["files"]]
            self.assertEqual([(paths[a], paths[b], rule) for a, b, rule in page["edges"] if rule], [(ORDER, CLOCK, "domain-is-pure")])
        with self.subTest("test strength per file"):
            # order: > to >= and the if, both noticed. place: < to <= not noticed, the if and the throw noticed by place(0).
            # limits: > to >= noticed. clock has nothing to break, row holds types only; store and start are loaded by no test
            got = {p: (f["state"], f["noticed"], f["tried"]) for p, f in page["by"].items()}
            self.assertEqual(got, {ORDER: ("green", 2, 2), CLOCK: ("gray", 0, 0), PLACE: ("yellow", 2, 3), STORE: ("none", 0, 0),
                                   ROW: ("gray", 0, 0), START: ("none", 0, 0), LIMITS: ("green", 1, 1)})
        with self.subTest("test strength per child and per component; row.ts is loaded by no test though it is gray"):
            self.assertEqual({p["id"]: p["strength"] for p in core["parts"]},
                             {"core/adapters": {"noticed": 0, "tried": 0, "notLoaded": 2}, "core/app": {"noticed": 2, "tried": 3, "notLoaded": 0},
                              "core/domain": {"noticed": 2, "tried": 2, "notLoaded": 0}, "core/main": {"noticed": 0, "tried": 0, "notLoaded": 1}})
            self.assertEqual(core["strength"], {"noticed": 5, "tried": 6, "notLoaded": 3})
        with self.subTest("each file on its child's ring, each ring on the disc"):
            ring = {p["id"]: p for p in core["parts"]}
            for f in page["files"]:
                around = ring.get(f["part"], core)
                self.assertLessEqual(math.hypot(f["x"] - around["x"], f["z"] - around["z"]) + f["r"], around["r"], f["path"])
            for p in core["parts"]:
                self.assertLessEqual(math.hypot(p["x"] - core["x"], p["z"] - core["z"]) + p["r"], core["r"], p["id"])

    def test_rules_finer_than_the_map_stop_with_the_rows_to_add(self):
        r = self.start(files={**LAYERED, "docs/design/architecture.md": FLAT_MAP}, config={**CONFIG, "root": "srv"})
        status, output = r.map("check")
        self.assertEqual(status, 1, output)
        lines = output.splitlines()
        with self.subTest("the child rows and their boundaries, as the rules have them"):
            for row in CHILD_ROWS + BOUNDARY_ROWS:
                self.assertIn(row, lines)
            self.assertNotIn(LIMITS, output)
        with self.subTest("sent to design-flow's step structure"):
            self.assertIn("repo-setup:design-flow (step structure)", output)

    def test_the_proposed_rows_make_a_map_that_builds(self):
        r = self.start(files={**LAYERED, "docs/design/architecture.md": FLAT_MAP}, config={**CONFIG, "root": "srv"})
        lines = r.map("check")[1].splitlines()
        child = [x for x in lines if x.startswith("| ") and "(what it owns" in x]
        bounds = [x for x in lines if x.startswith("| ") and "(what it owns" not in x]
        fixed = FLAT_MAP.replace("| `core` | Takes orders and prices them |\n", "| `core` | Takes orders and prices them |\n" + "\n".join(child) + "\n")
        fixed = fixed.replace("Nothing outside uses `core`.\n", "| Component | May use |\n|---|---|\n" + "\n".join(bounds) + "\n")
        r.commit({"docs/design/architecture.md": fixed})
        status, output = r.map("check")
        self.assertEqual(status, 0, output)
        self.assertEqual([x.strip() for x in output.splitlines() if x.startswith("  - core/")],
                         ["- core/adapters: 2 files", "- core/app: 2 files", "- core/domain: 1 files", "- core/main: 1 files"])

    def test_a_rule_unit_inside_another_stops_twice(self):
        # A rule starts from core/adapters/db, inside the unit core/adapters. The design map stays the source: the rows to add
        # put each file under exactly one proposed child (core/adapters), and with them the map stops again, since the rule
        # draws a third level the map cannot name
        rules = json.loads(LAYERED["srv/.dependency-cruiser.json"])
        rules["forbidden"].append({"name": "db-not-app", "severity": "error", "from": {"path": "^core/adapters/db/"}, "to": {"path": "^core/app/"}})
        db = {"srv/core/adapters/db/pg.ts": "export const pg = 1;\n", "srv/core/adapters/db/pool.ts": "export const pool = 2;\n"}
        r = self.start(files={**LAYERED, **db, "docs/design/architecture.md": FLAT_MAP, "srv/.dependency-cruiser.json": json.dumps(rules)},
                       config={**CONFIG, "root": "srv"})
        status, output = r.map("check")
        self.assertEqual(status, 1, output)
        lines = output.splitlines()
        child = [x for x in lines if x.startswith("| ") and "(what it owns" in x]
        proposed = [re.match(r"\| `([^`]+)`", x).group(1) for x in child]
        with self.subTest("first stop: each file of core's units under exactly one proposed component"):
            self.assertEqual(proposed, ["core/adapters", "core/app", "core/domain", "core/main"], output)
            for f in (STORE, ROW, "core/adapters/db/pg.ts", "core/adapters/db/pool.ts", ORDER, CLOCK, PLACE, START):
                self.assertEqual(len([p for p in proposed if f == p or f.startswith(p + "/")]), 1, f"{f}\n{output}")
            self.assertNotIn("no child component can name", output)
        with self.subTest("first stop: the third level and the two ways out"):
            self.assertIn("- core: the rules that start from core/adapters/db tell it apart inside core/adapters, a third level the map "
                          "cannot name (it nests two): widen those rules to start from core/adapters, or move core/adapters/db up to "
                          "be a child of core of its own", lines)
        bounds = [x for x in lines if x.startswith("| ") and "(what it owns" not in x]
        fixed = FLAT_MAP.replace("| `core` | Takes orders and prices them |\n", "| `core` | Takes orders and prices them |\n" + "\n".join(child) + "\n")
        fixed = fixed.replace("Nothing outside uses `core`.\n", "| Component | May use |\n|---|---|\n" + "\n".join(bounds) + "\n")
        r.commit({"docs/design/architecture.md": fixed})
        status, output = r.map("check")
        with self.subTest("second stop, with the rows applied: the same third level, and nothing else"):
            self.assertEqual(status, 1, output)
            self.assertEqual([x for x in output.splitlines() if x.startswith("- ")],
                             ["- core/adapters: the rules that start from core/adapters/db tell it apart inside core/adapters, a third "
                              "level the map cannot name (it nests two): widen those rules to start from core/adapters, or move "
                              "core/adapters/db up to be a child of core of its own"], output)

    def test_single_file_the_rules_name_is_proposed_as_a_child(self):
        # A rule that starts from one file of http: the map is to name that file as a child of http
        rules = json.loads(FILES["app/.dependency-cruiser.json"])
        rules["forbidden"].append({"name": "label-uses-nothing", "severity": "error", "from": {"path": "^http/label\\.ts$"}, "to": {"path": "^domain/"}})
        r = self.start(files={**FILES, "app/.dependency-cruiser.json": json.dumps(rules)})
        status, output = r.map("check")
        self.assertEqual(status, 1, output)
        self.assertIn("| `http/label.ts` | (what it owns, inside http) |", output.splitlines())

    def test_link_to_a_child_is_drawn_from_its_parent(self):
        r = self.start(files=LAYERED, config={**CONFIG, "root": "srv", "external": [{"id": "PostgreSQL"}], "links": [["core/adapters", "PostgreSQL"]]})
        status, output, page = r.build()
        self.assertEqual(status, 0, output)
        self.assertEqual(page["links"], [["core", "PostgreSQL"]])

    def test_two_rule_groups_in_one_folder_get_no_row(self):
        # Two units of one folder would both be named core/shared: no row is proposed, the files are listed instead
        files = ["core/shared/a1.ts", "core/shared/a2.ts", "core/shared/b1.ts", "core/shared/b2.ts"]
        rules = {"forbidden": [{"name": "a", "from": {"path": "^core/shared/a"}, "to": {"path": "^x/"}},
                               {"name": "b", "from": {"path": "^core/shared/b"}, "to": {"path": "^x/"}}]}
        self.assertEqual(boundaries.finer(["core"], files, rules), {"core": {"units": [], "unnamed": [files[:2], files[2:]], "deeper": []}})

    def test_a_unit_inside_another_is_proposed_as_part_of_it(self):
        # core/domain/special would be a third level under core/domain: only core/domain is proposed, holding all four files
        files = ["core/domain/a.ts", "core/domain/b.ts", "core/domain/special/c.ts", "core/domain/special/d.ts"]
        rules = {"forbidden": [{"name": "d", "from": {"path": "^core/domain/"}, "to": {"path": "^x/"}},
                               {"name": "s", "from": {"path": "^core/domain/special/"}, "to": {"path": "^x/"}}]}
        self.assertEqual(boundaries.finer(["core"], files, rules),
                         {"core": {"units": ["core/domain"], "unnamed": [], "deeper": [["core/domain/special", "core/domain"]]}})

    def test_a_unit_inside_a_child_the_map_has_is_a_third_level(self):
        files = ["core/domain/a.ts", "core/domain/special/c.ts"]
        rules = {"forbidden": [{"name": "s", "from": {"path": "^core/domain/special/"}, "to": {"path": "^x/"}}]}
        self.assertEqual(boundaries.finer(["core", "core/domain"], files, rules),
                         {"core/domain": {"units": [], "unnamed": [], "deeper": [["core/domain/special", "core/domain"]]}})

    def test_a_rule_with_other_conditions_still_tells_units_apart(self):
        files = ["core/a/x.ts", "core/b/y.ts"]
        rules = {"forbidden": [{"name": "a", "from": {"path": "^core/a/"}, "to": {"circular": True}}]}
        self.assertEqual(boundaries.finer(["core"], files, rules), {"core": {"units": ["core/a"], "unnamed": [], "deeper": []}})

    def test_a_group_the_rule_does_not_catch_stays_as_written(self):
        rules = {"forbidden": [{"name": "self", "from": {"path": "^core/"}, "to": {"path": "^$0"}}]}
        self.assertIsNone(boundaries.forbids(rules, "core/a", "core/b"))

    def test_an_allowed_list_with_other_conditions_is_not_judged(self):
        rules = {"allowed": [{"from": {"path": "^a/"}, "to": {"path": "^b/"}}, {"from": {}, "to": {"dependencyTypes": ["local"]}}]}
        self.assertEqual(boundaries.forbids(rules, "a", "c"), boundaries.UNKNOWN)

    def test_proposed_rows_keep_what_a_child_row_allows_beyond_its_siblings(self):
        rules = {"forbidden": [{"name": "d", "from": {"path": "^core/domain/"}, "to": {"pathNot": "^core/domain/"}}]}
        rows = boundaries.proposal(["core", "core/app", "shared"], {"core": {"units": ["core/domain"], "unnamed": []}}, rules,
                                   {"core/app": {"core/domain", "shared"}})
        self.assertIn("| `core/app` | `core/domain`, `shared` |", rows)

    def test_project_takes_no_design_map_of_the_project_next_to_it(self):
        files = {f"apps/{p}/{f}": t for f, t in FILES.items() if f.startswith("app/") for p in ("a", "b")}
        files["apps/b/docs/design/architecture.md"] = FILES["docs/design/architecture.md"]
        r = self.start(files={**files, "apps/a/.claude/module-map.json": json.dumps(CONFIG)}, config=None)
        status, output = r.map("check", "--project", "apps/a")
        self.assertEqual(status, 1, output)
        self.assertIn("No design map", output)

    def test_project_takes_no_design_map_declared_for_the_project_next_to_it(self):
        files = {f"apps/{p}/{f}": t for f, t in FILES.items() if f.startswith("app/") for p in ("a", "b")}
        files["apps/b/docs/design/architecture.md"] = FILES["docs/design/architecture.md"]
        files[".claude/architecture.json"] = json.dumps({"map": "apps/b/docs/design/architecture.md"})
        r = self.start(files={**files, "apps/a/.claude/module-map.json": json.dumps(CONFIG)}, config=None)
        status, output = r.map("check", "--project", "apps/a")
        self.assertEqual(status, 1, output)
        self.assertIn("No design map", output)

    def test_root_outside_the_project_is_refused(self):
        files = {f"apps/{p}/{f}": t for f, t in FILES.items() if f.startswith(("app/", "docs/")) for p in ("a", "b")}
        r = self.start(files={**files, "apps/a/.claude/module-map.json": json.dumps({**CONFIG, "root": "../b/app"})}, config=None)
        status, output = r.map("check", "--project", "apps/a")
        self.assertEqual(status, 1, output)
        self.assertIn("root is a folder of the project apps/a", output)

    def test_external_service_named_like_a_component_is_refused(self):
        r = self.start(config={**CONFIG, "external": [{"id": "domain", "role": "Prices from outside"}]})
        status, output = r.map("check")
        self.assertEqual(status, 1, output)
        self.assertIn("external: domain is also a component of the design map", output)

    def test_every_test_skipped_is_not_a_pass(self):
        r = self.start(files={p: t.replace('test("', 'test.skip("') if ".test." in p else t for p, t in FILES.items()})
        status, output, page = r.build()
        self.assertEqual((status, page["problem"]), (3, "noTests"), output)
        self.assertEqual({f["state"] for f in page["files"]}, {"gray", "none"})

    def test_breakage_that_stops_the_type_check_is_left_out(self):
        # Run by hand with tsc and node: `>=` passes both; `if (false)` fails the test; without the throw, tsc fails
        # (a function lacks an ending return) and node never runs, so the report holds no failing test
        files = {"app/package.json": '{"type": "module"}\n',
                 "docs/architecture.md": "# A\n\n## Components\n\n| Component | Responsibility |\n|---|---|\n| `calc.ts` | Signs |\n\n## Boundaries\n\nNone.\n",
                 "app/calc.ts": 'export function sign(n: number): number {\n\tif (n > 0) return 1;\n\tthrow new Error("not positive");\n}\n',
                 "app/calc.test.ts": 'import test from "node:test";\nimport assert from "node:assert";\nimport { sign } from "./calc.ts";\n'
                                     'test("two is positive", () => assert.equal(sign(2), 1));\n'}
        test = {**CONFIG["test"], "command": "node_modules/.bin/tsc --noEmit --strict --target esnext calc.ts && " + CONFIG["test"]["command"]}
        r = self.start(files=files, config={**CONFIG, "test": test})
        status, output, page = r.build()
        self.assertEqual(status, 0, output)
        f = page["by"]["calc.ts"]
        self.assertEqual((f["noticed"], f["tried"], f["excluded"]), (1, 2, 1))

    def test_failing_tests(self):
        r = self.start()
        r.build()
        r.commit({"app/" + PRICE: FILES["app/" + PRICE].replace("100", "101")})
        status, output, page = r.build()
        self.assertEqual((status, page["problem"]), (3, "testsFail"), output)
        # Nothing can be measured. label did not change, but route.test.ts loads it together with price, so it is due again
        self.assertEqual((page["by"][PRICE]["state"], page["by"][LABEL]["state"]), ("gray", "gray"))

    def test_tests_reach_no_repository_named_in_the_environment(self):
        test = {**CONFIG["test"], "setup": CONFIG["test"]["setup"] + "; git config --local module-map.probe 1 || true"}
        r = self.start(config={**CONFIG, "test": test})
        r.map("check")
        p = subprocess.run(r.command("build", "--out", r.out), cwd=r.top, env={**r.env(), "GIT_DIR": os.path.join(r.top, ".git")}, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("probe", r.git("config", "--local", "--list"))

    def test_helper_named_like_the_source_takes_no_test(self):
        r = self.start(files={**FILES, "app/domain/price.helpers.ts": "export const two = 2;\n"})
        status, output, page = r.build()
        self.assertEqual(status, 0, output)
        self.assertEqual(page["by"][PRICE]["tests"], ["one costs 100", "eleven get 10% off", "ten do not"])

    def test_time_limit(self):
        test = {**CONFIG["test"], "command": "sleep 5; " + CONFIG["test"]["command"], "timeLimitSeconds": 1}
        r = self.start(config={**CONFIG, "test": test})
        status, output, page = r.build()
        self.assertEqual((status, page["problem"]), (3, "timeLimit"), output)
        self.assertEqual({f["state"] for f in page["files"]}, {"gray", "none"})

    def test_interrupted(self):
        marker = "$MM_TEST_STARTED"
        test = {**CONFIG["test"], "command": f"echo x >> \"{marker}\"; sleep 1; " + CONFIG["test"]["command"]}
        r = self.start(config={**CONFIG, "test": test})
        r.map("check")  # the parser is there before the clock starts
        before, started = files_under(r.top), os.path.join(r.dir, "started")
        for number, left in ((signal.SIGTERM, 0), (signal.SIGKILL, 1)):
            with self.subTest(number):
                if os.path.exists(started):
                    os.remove(started)
                p = subprocess.Popen(r.command("build", "--out", r.out), cwd=r.top, env={**r.env(), "MM_TEST_STARTED": started}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.addCleanup(lambda p=p: p.poll() is None and (p.kill(), p.wait()))
                until = time.monotonic() + 300
                while not os.path.exists(started) or os.path.getsize(started) < 2 * 3:  # breakages are being tried
                    self.assertIsNone(p.poll())
                    self.assertLess(time.monotonic(), until, "no breakage was tried in 300 s")
                    time.sleep(0.1)
                p.send_signal(number)
                p.wait(60)
                self.assertEqual(files_under(r.top), before)
                self.assertEqual(len(os.listdir(r.tmp)), left)
        r.map("check")
        self.assertEqual(os.listdir(r.tmp), [])  # the next run removes what a killed one left

    def test_dangerous_case_goes_out_of_date(self):
        r = self.start()
        case = {"file": LABEL, "what": "shows paid for an open order", "noticed": False, "sourceHash": r.map("hash", LABEL)[1].strip()}
        r.commit(with_config(dangerousCases=[case]))
        page = r.build()[2]
        seen = [(page["by"][LABEL]["cases"][0]["stale"], [m["id"] for m in page["modules"] if m["tried"]])]
        r.commit({"app/" + LABEL: FILES["app/" + LABEL] + "\n"})
        page = r.build()[2]
        seen.append((page["by"][LABEL]["cases"][0]["stale"], [m["id"] for m in page["modules"] if m["tried"]]))
        self.assertEqual(seen, [(False, ["http"]), (True, [])])

    def test_history(self):
        r = self.start()
        r.commit({"app/" + LABEL: FILES["app/" + LABEL] + "\n"})
        r.commit({"README.md": "y\n"})  # not in the mapped folder
        page = r.build()[2]
        self.assertEqual([s["pr"] for s in page["history"]], [1, 2])
        self.assertEqual((page["by"][LABEL]["changes"], page["by"][PRICE]["changes"]), ([0, 1], [0]))

    def test_settings_from_before_the_design_map_are_flagged_with_where_they_go(self):
        # A settings file of the development version listed modules, with their directions in mayUse
        old = {**CONFIG, "modules": [{"id": "domain", "paths": ["domain"], "role": "prices", "mayUse": []},
                                     {"id": "http", "paths": ["http"], "role": "requests", "mayUse": ["domain"]}]}
        r = self.start(config=old)
        status, output = r.map("check")
        self.assertEqual(status, 0, output)
        notes = [x for x in output.splitlines() if x.startswith("note: the settings file has")]
        self.assertEqual(len(notes), 2, output)
        self.assertRegex(notes[0], r"has modules, .*components table in the design map.*remove modules")
        self.assertRegex(notes[1], r"has mayUse, .*boundaries table and the dependency rules.*remove mayUse")


class Parts(unittest.TestCase):
    def test_reports_of_other_runners(self):
        here = os.path.join(HERE, "fixtures")
        with tempfile.TemporaryDirectory() as base:
            for path in ("src/price.test.ts", "jst/price.test.js"):
                os.makedirs(os.path.dirname(os.path.join(base, path)))
                open(os.path.join(base, path), "w").close()
            self.assertEqual(breakages.report(os.path.join(here, "vitest.xml"), base), [("src/price.test.ts", "total > doubles"), ("src/price.test.ts", "total > later")])
            self.assertEqual(breakages.report(os.path.join(here, "jest.xml"), base), [("jst/price.test.js", "total > total doubles")])

    def test_report_whose_root_is_a_suite(self):
        with tempfile.TemporaryDirectory() as base:
            os.makedirs(os.path.join(base, "http"))
            open(os.path.join(base, "http", "route.test.ts"), "w").close()
            suite = '<testsuite file="http/route.test.ts" name="routes"><testcase name="answers"/></testsuite>'
            got = []
            for text in (suite, f"<testsuites>{suite}</testsuites>"):
                with open(os.path.join(base, "r.xml"), "w") as f:
                    f.write(text)
                got.append(breakages.report(os.path.join(base, "r.xml"), base))
            self.assertEqual(got[0], got[1])
            self.assertEqual(got[0][0][0], "http/route.test.ts")

    def test_placement_leaves_no_overlap(self):
        for n in (1, 3, 9, 40):
            ids = [f"packages/module-{i}" for i in range(n)]
            radius = {m: 4 + i * 7 % 23 for i, m in enumerate(ids)}
            spots = layout.place(radius, [(ids[i], ids[j]) for i in range(n) for j in range(i + 1, n) if (i * 5 + j) % 4 == 0], {m: m for m in ids})
            for a in ids:
                for b in ids:
                    if a == b:
                        continue
                    (ax, az, ay), (bx, bz, by) = spots[a], spots[b]
                    self.assertGreater(math.hypot(ax - bx, az - bz), radius[a] + radius[b], (n, a, b))
                    for k in range(24):  # a's rim, followed along the line of sight to b's height, is not on b
                        x, z = ax + radius[a] * math.cos(k * math.pi / 12), az + radius[a] * math.sin(k * math.pi / 12)
                        t = (by - ay) / layout.VIEW[1]
                        self.assertGreater(math.hypot(x + t * layout.VIEW[0] - bx, z + t * layout.VIEW[2] - bz), radius[b], (n, a, b))

    def test_commonjs_import_is_a_load(self):
        with tempfile.TemporaryDirectory() as base:
            files = {"bridge.ts": 'import impl = require("./impl");\nimport type { T } from "./t";\nexport const x: T = impl.run();\n',
                     "impl.ts": "export function run() { return 1; }\n", "t.ts": "export type T = number;\n"}
            for name, text in files.items():
                with open(os.path.join(base, name), "w", encoding="utf-8") as f:
                    f.write(text)
            data = os.path.join(base, "data", "repo-setup-test")
            shared_readers(data)
            os.environ["CLAUDE_PLUGIN_DATA"] = data
            self.addCleanup(os.environ.pop, "CLAUDE_PLUGIN_DATA", None)
            facts = map_py.read_code("typescript", base, sorted(files))
        self.assertEqual(facts["bridge.ts"]["loads"], ["impl.ts"])

    def test_decorator_metadata_import_is_a_load(self):
        # tsc with these options keeps `import { A } from "./a"` in b.js; without them it drops it
        with tempfile.TemporaryDirectory() as base:
            files = {"tsconfig.json": '{"compilerOptions": {"experimentalDecorators": true, "emitDecoratorMetadata": true}}\n',
                     "a.ts": "export class A {}\n",
                     "b.ts": 'import { A } from "./a";\nconst dec = (_: unknown) => {};\n@dec\nexport class B { constructor(a: A) {} }\n'}
            for name, text in files.items():
                with open(os.path.join(base, name), "w", encoding="utf-8") as f:
                    f.write(text)
            data = os.path.join(base, "data", "repo-setup-test")
            shared_readers(data)
            os.environ["CLAUDE_PLUGIN_DATA"] = data
            self.addCleanup(os.environ.pop, "CLAUDE_PLUGIN_DATA", None)
            facts = map_py.read_code("typescript", base, ["a.ts", "b.ts"])
        self.assertEqual(facts["b.ts"]["loads"], ["a.ts"])

    def test_title_holding_a_mark_stays_a_title(self):
        with tempfile.TemporaryDirectory() as out:
            map_py.write_page(out, {"lang": "en", "title": "Report __DATA__", "x": 1})
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                self.assertIn("<title>Report __DATA__</title>", f.read())

    def test_config_mistakes_are_named(self):
        bad = {"external": [{"role": "x"}], "test": {"command": "npm test"}}
        with self.assertRaises(MapError) as e:
            config.parse(json.dumps(bad))
        for part in ("external: an id is needed", "{report}"):
            self.assertIn(part, str(e.exception))

    def test_old_modules_of_any_shape_get_the_note(self):
        # Not a list (CodeRabbit on #243): the note still says where modules go, and nothing is read from inside
        self.assertEqual([n.split(",")[0] for n in config.moved({"modules": 1})], ["the settings file has modules"])


if __name__ == "__main__":
    unittest.main()
