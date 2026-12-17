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

from fixture import CONFIG, FILES, PLUGIN, Repo, files_under
import breakages
import config
import layout
from repo import MapError

PRICE, TYPES, ROUTE, LABEL, MAIN = "domain/price.ts", "domain/types.ts", "http/route.ts", "http/label.ts", "main.ts"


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

    def test_refresh_measures_only_what_changed(self):
        r = self.start()
        r.build()
        # route.test.ts loads route, price and label, so a change to one of them can change what the others' breakages do
        cases = [("a source file, so the files loaded by the same tests", {"app/" + LABEL: FILES["app/" + LABEL].replace("open", "due")}, 3),
                 ("a test, so the files it loads", {"app/http/route.test.ts": FILES["app/http/route.test.ts"] + "// more\n"}, 3),
                 ("nothing the tests load", {"app/" + MAIN: "export {};\n"}, 0)]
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
        self.assertEqual([(paths[a], paths[b]) for a, b, reverse in page["edges"] if reverse], [(TYPES, LABEL)])
        self.assertEqual([f["path"] for f in page["files"] if f["module"] == "unclassified"], ["extra.ts"])
        self.assertIn("in no module: extra.ts", output)

    def test_failing_tests(self):
        r = self.start()
        r.build()
        r.commit({"app/" + PRICE: FILES["app/" + PRICE].replace("100", "101")})
        status, output, page = r.build()
        self.assertEqual((status, page["problem"]), (3, "testsFail"), output)
        # Nothing can be measured. label did not change, but route.test.ts loads it together with price, so it is due again
        self.assertEqual((page["by"][PRICE]["state"], page["by"][LABEL]["state"]), ("gray", "gray"))

    def test_time_limit(self):
        test = {"command": "sleep 5; " + CONFIG["test"]["command"], "timeLimitSeconds": 1}
        r = self.start(config={**CONFIG, "test": test})
        status, output, page = r.build()
        self.assertEqual((status, page["problem"]), (3, "timeLimit"), output)
        self.assertEqual({f["state"] for f in page["files"]}, {"gray", "none"})

    def test_interrupted(self):
        marker = "$MM_TEST_STARTED"
        test = {"command": f"echo x >> \"{marker}\"; sleep 1; " + CONFIG["test"]["command"]}
        r = self.start(config={**CONFIG, "test": test})
        r.map("check")  # the parser is there before the clock starts
        before, started = files_under(r.top), os.path.join(r.dir, "started")
        for number, left in ((signal.SIGTERM, 0), (signal.SIGKILL, 1)):
            with self.subTest(number):
                if os.path.exists(started):
                    os.remove(started)
                p = subprocess.Popen(r.command("build", "--out", r.out), cwd=r.top, env={**r.env(), "MM_TEST_STARTED": started}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                while not os.path.exists(started) or os.path.getsize(started) < 2 * 3:  # breakages are being tried
                    self.assertIsNone(p.poll())
                    time.sleep(0.1)
                p.send_signal(number)
                p.wait()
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


class Parts(unittest.TestCase):
    def test_reports_of_other_runners(self):
        here = os.path.join(PLUGIN, "tests", "fixtures")
        with tempfile.TemporaryDirectory() as base:
            for path in ("src/price.test.ts", "jst/price.test.js"):
                os.makedirs(os.path.dirname(os.path.join(base, path)))
                open(os.path.join(base, path), "w").close()
            self.assertEqual(breakages.report(os.path.join(here, "vitest.xml"), base), [("src/price.test.ts", "total > doubles"), ("src/price.test.ts", "total > later")])
            self.assertEqual(breakages.report(os.path.join(here, "jest.xml"), base), [("jst/price.test.js", "total > total doubles")])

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

    def test_config_mistakes_are_named(self):
        bad = {"modules": [{"id": "a", "paths": ["a"], "role": "x", "mayUse": ["zz"]}, {"id": "a", "paths": ["b"]}], "test": {"command": "npm test"}}
        with self.assertRaises(MapError) as e:
            config.parse(json.dumps(bad))
        for part in ("a may use zz", "id a is used twice", "id, paths and role", "{report}"):
            self.assertIn(part, str(e.exception))


if __name__ == "__main__":
    unittest.main()
