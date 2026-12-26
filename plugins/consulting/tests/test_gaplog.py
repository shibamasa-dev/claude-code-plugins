"""Tests for skills/enterprise-map/scripts/gaplog.py, run as the skill runs it: as a command."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "enterprise-map", "scripts", "gaplog.py")


class GapLog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        self.data = os.path.join(tmp.name, "data", "consulting-shibamasa-plugins")
        self.log = os.path.join(self.data, "enterprise-map", "gaps.jsonl")

    def run_log(self, *args, data=None):
        env = dict(os.environ, HOME=self.home, USERPROFILE=self.home, CLAUDE_PLUGIN_DATA=self.data if data is None else data)
        return subprocess.run([sys.executable, SCRIPT] + list(args), env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)

    def write(self, entries):
        os.makedirs(os.path.dirname(self.log), exist_ok=True)
        with open(self.log, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e) + "\n" for e in entries)

    def read(self):
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def test_add_keeps_only_date_kind_and_name(self):
        self.assertEqual(self.run_log("add", "--kind", "framework", "--name", "hospital-processes").returncode, 0)
        self.assertEqual([sorted(e) for e in self.read()], [["date", "kind", "name"]])

    def test_same_case_on_one_day_is_logged_once(self):
        for _ in range(2):
            r = self.run_log("add", "--kind", "table", "--name", "batch-schedule")
        self.assertIn("already logged today", r.stdout)
        self.assertEqual(len(self.read()), 1)

    def test_free_text_is_refused_and_nothing_is_written(self):
        for name in ("Order system of the client", "受注システム", "a-b-c-d-e", "x" * 41, "-a", "", "job-logs\n"):
            with self.subTest(name=name):
                self.assertEqual(self.run_log("add", "--kind", "other", "--name", name).returncode, 2)
        self.assertFalse(os.path.exists(self.log))

    def test_list_names_a_candidate_at_the_third_entry(self):
        case = {"kind": "source", "name": "job-logs"}
        self.write([dict(case, date="2026-01-0%d" % d) for d in (1, 2)])
        out = self.run_log("list").stdout
        self.assertIn("open source job-logs: 2 (2026-01-01, 2026-01-02)", out)
        self.assertNotIn("candidate", out)
        self.run_log("add", "--kind", "source", "--name", "job-logs")
        self.assertIn("candidate source job-logs: 3", self.run_log("list").stdout)

    def test_promoted_entries_stop_counting_and_are_named_when_the_case_returns(self):
        case = {"kind": "table", "name": "batch-schedule"}
        self.write([dict(case, date="2026-01-0%d" % d) for d in (1, 2, 3)])
        self.assertIn("promoted to user: 3", self.run_log("done", "--kind", "table", "--name", "batch-schedule", "--to", "user").stdout)
        self.assertIn("no open cases", self.run_log("list").stdout)
        self.write(self.read() + [dict(case, date="2026-02-0%d" % d) for d in (1, 2, 3)])
        out = self.run_log("list").stdout
        self.assertIn("candidate table batch-schedule: 3", out)
        self.assertIn("promoted before:", out)

    def test_done_leaves_other_cases_open(self):
        self.write([{"date": "2026-01-01", "kind": "table", "name": "roles"}, {"date": "2026-01-01", "kind": "source", "name": "roles"}])
        self.run_log("done", "--kind", "table", "--name", "roles", "--to", "project")
        self.assertEqual([e.get("promoted_to") for e in self.read()], ["project", None])

    def test_done_without_a_match_fails(self):
        self.assertEqual(self.run_log("done", "--kind", "table", "--name", "roles", "--to", "public").returncode, 1)

    def test_another_plugins_data_directory_is_not_used(self):
        other = os.path.join(self.home, "data", "writing-shibamasa-plugins")
        self.run_log("add", "--kind", "table", "--name", "roles", data=other)
        self.assertFalse(os.path.exists(other))
        self.assertTrue(os.path.exists(os.path.join(self.home, ".claude", "state", "consulting", "enterprise-map", "gaps.jsonl")))

    def test_unsubstituted_placeholder_falls_back_to_the_state_directory(self):
        self.run_log("add", "--kind", "table", "--name", "roles", data="${CLAUDE_PLUGIN_DATA}")
        self.assertTrue(os.path.exists(os.path.join(self.home, ".claude", "state", "consulting", "enterprise-map", "gaps.jsonl")))

    def test_broken_log_is_reported_and_kept(self):
        self.write([{"date": "2026-01-01", "kind": "table", "name": "roles"}])
        with open(self.log, "a", encoding="utf-8") as f:
            f.write("not json\n")
        r = self.run_log("add", "--kind", "table", "--name", "roles")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not JSON", r.stderr)
        with open(self.log, encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()), 2)

    def test_row_without_the_expected_fields_is_reported_and_kept(self):
        for row in ({}, [], 1, {"date": "2026-01-01", "kind": "table", "name": 1}, {"date": "2026-01-01", "kind": "table", "name": "roles", "promoted": "2026-01-02"}):
            with self.subTest(row=row):
                self.write([row])
                for args in (["list"], ["add", "--kind", "table", "--name", "roles"]):
                    r = self.run_log(*args)
                    self.assertEqual(r.returncode, 2)
                    self.assertIn("gaps.jsonl", r.stderr)
                self.assertEqual(self.read(), [row])

    def test_parallel_adds_lose_nothing(self):
        names = ["case-%d" % i for i in range(12)]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda n: self.run_log("add", "--kind", "other", "--name", n), names))
        self.assertEqual(sorted(e["name"] for e in self.read()), sorted(names))


if __name__ == "__main__":
    unittest.main(verbosity=2)
