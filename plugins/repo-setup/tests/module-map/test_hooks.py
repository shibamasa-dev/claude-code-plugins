"""The refresh hook: when it speaks, and that it never loops. A merge is a commit pushed to origin."""
import json
import os
import unittest

from fixture import CONFIG, Repo
import repo

MERGE = {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 2 --squash"}}
# What map.py build records for the fixture: the mapped folder, the design map, the dependency rules, the settings
WATCH = ["app", "docs/design/architecture.md", "app/.dependency-cruiser.json", ".claude/module-map.json"]


class Base(unittest.TestCase):
    config = CONFIG

    def setUp(self):
        self.repo = Repo(config=self.config)
        self.addCleanup(self.repo.close)
        self.shown(self.repo.git("rev-parse", "HEAD").strip())

    def shown(self, commit, complete=True):
        """The map of this commit was built and published."""
        os.environ["CLAUDE_PLUGIN_DATA"] = self.repo.data
        self.addCleanup(os.environ.pop, "CLAUDE_PLUGIN_DATA", None)
        os.makedirs(self.repo.out, exist_ok=True)
        with open(os.path.join(self.repo.out, "build.json"), "w", encoding="utf-8") as f:
            json.dump({"commit": commit, "complete": complete, "project": ".", "watch": WATCH}, f)
        status, output = self.repo.map("published", "--out", self.repo.out)
        self.assertEqual(status, 0, output)

    def merge(self, **more):
        commit = self.repo.merge_elsewhere({"app/domain/price.ts": f"export const n = {self.repo.n};\n"})
        self.assertEqual(self.repo.hook("PostToolUse", **{**MERGE, **more}), "")
        return commit


class Hooks(Base):
    def test_asks_once_per_merge_commit(self):
        for _ in range(2):  # the second merge is asked about again
            commit = self.merge()
            asked = json.loads(self.repo.hook("Stop"))
            self.assertEqual(asked["decision"], "block")
            self.assertIn(commit[:8], asked["reason"])
            self.assertEqual(self.repo.hook("Stop"), "")

    def test_merge_through_a_connector_is_seen(self):
        self.merge(tool_name="mcp__github__merge_pull_request", tool_input={"pullNumber": 2})
        self.assertIn("block", self.repo.hook("Stop"))

    def test_other_commands_do_not_ask(self):
        self.repo.merge_elsewhere({"app/main.ts": "export {};\n"})
        self.repo.hook("PostToolUse", tool_name="Bash", tool_input={"command": "git status"})
        self.assertEqual(self.repo.hook("Stop"), "")

    def test_merge_outside_the_mapped_folder_does_not_ask(self):
        self.repo.merge_elsewhere({"README.md": "y\n"})
        self.repo.hook("PostToolUse", **MERGE)
        self.assertEqual(self.repo.hook("Stop"), "")

    def test_merge_of_a_file_no_test_reads_does_not_ask(self):
        self.repo.commit({"app/README.md": "x\n"})
        status, output, _ = self.repo.build()
        self.assertEqual(status, 0, output)
        self.assertEqual(self.repo.map("published", "--out", self.repo.out)[0], 0)
        self.repo.merge_elsewhere({"app/README.md": "y\n"})
        self.repo.hook("PostToolUse", **MERGE)
        self.assertEqual(self.repo.hook("Stop"), "")
        self.assertEqual(self.repo.hook("SessionStart", source="startup"), "")

    def test_merge_that_changes_only_the_design_map_asks(self):
        self.repo.merge_elsewhere({"docs/design/architecture.md": "# Architecture\n"})
        self.repo.hook("PostToolUse", **MERGE)
        self.assertIn("block", self.repo.hook("Stop"))

    def test_does_not_ask_while_another_stop_hook_is_continuing(self):
        self.merge()
        self.assertEqual(self.repo.hook("Stop", stop_hook_active=True), "")
        self.assertIn("block", self.repo.hook("Stop"))

    def test_session_that_did_not_merge_is_not_asked(self):
        self.merge()
        self.assertEqual(self.repo.hook("Stop", session="s2"), "")

    def test_refresh_clears_the_mark(self):
        commit = self.merge()
        self.shown(commit)
        self.assertEqual(self.repo.hook("Stop"), "")
        self.assertEqual(self.repo.hook("SessionStart", source="startup"), "")

    def test_partial_refresh_keeps_the_mark(self):
        commit = self.merge()
        self.repo.hook("Stop")
        self.shown(commit, complete=False)
        self.assertIn("could not measure everything", self.repo.hook("SessionStart", source="startup"))

    def test_first_build_that_ran_out_of_time_is_said_at_start(self):
        self.shown(self.repo.git("rev-parse", "HEAD").strip(), complete=False)
        self.assertIn("could not measure everything", self.repo.hook("SessionStart", source="startup"))

    def test_settings_removed_on_the_default_branch_switch_it_off(self):
        # This checkout still has the file, as an old branch would
        self.repo.merge_elsewhere({".claude/module-map.json": None, "app/main.ts": "export {};\n"})
        seen = [self.repo.hook("PostToolUse", **MERGE), self.repo.hook("Stop"), self.repo.hook("SessionStart", source="startup")]
        self.assertEqual(seen, ["", "", ""])

    def test_settings_restored_on_the_default_branch_switch_it_on_again(self):
        with open(os.path.join(self.repo.top, ".claude", "module-map.json"), encoding="utf-8") as f:
            text = f.read()
        self.repo.merge_elsewhere({".claude/module-map.json": None})
        self.assertEqual(self.repo.hook("SessionStart", source="startup"), "")
        fetched = self.repo.git("rev-parse", "refs/remotes/origin/main").strip()  # the hook fetched the removal
        self.repo.merge_elsewhere({".claude/module-map.json": text, "app/main.ts": "export {};\n"})
        self.repo.git("update-ref", "refs/remotes/origin/main", fetched)
        self.assertIn("behind", self.repo.hook("SessionStart", source="startup"))

    def test_new_session_hears_how_far_behind_the_map_is(self):
        self.repo.merge_elsewhere({"app/main.ts": "export {};\n"})
        self.assertIn("1 merge behind", self.repo.hook("SessionStart", source="startup"))
        self.repo.merge_elsewhere({"app/main.ts": "export const a = 1;\n"})
        self.assertIn("2 merges behind", self.repo.hook("SessionStart", source="startup"))


class TwoProjects(unittest.TestCase):
    """A repository that holds two projects, each with its own settings and published map."""

    def setUp(self):
        files = {"README.md": "x\n"}
        for project in ("apps/a", "apps/b"):
            files.update({f"{project}/app/main.ts": "export {};\n", f"{project}/.claude/module-map.json": json.dumps(CONFIG)})
        self.repo = Repo(files=files, config=None)
        self.addCleanup(self.repo.close)
        commit = self.repo.git("rev-parse", "HEAD").strip()
        for project in ("apps/a", "apps/b"):
            os.makedirs(self.repo.out, exist_ok=True)
            with open(os.path.join(self.repo.out, "build.json"), "w", encoding="utf-8") as f:
                json.dump({"commit": commit, "complete": True, "project": project,
                           "watch": [f"{project}/app", f"{project}/.claude/module-map.json"]}, f)
            status, output = self.repo.map("published", "--out", self.repo.out)
            self.assertEqual(status, 0, output)

    def test_a_merge_asks_about_the_map_of_its_project_only(self):
        self.repo.merge_elsewhere({"apps/b/app/main.ts": "export const b = 1;\n"})
        self.repo.hook("PostToolUse", **MERGE)
        reason = json.loads(self.repo.hook("Stop"))["reason"]
        self.assertIn("the module map of apps/b", reason)
        self.assertNotIn("apps/a", reason)
        self.assertEqual(self.repo.hook("SessionStart", source="startup").count("behind"), 1)


    def test_broken_settings_of_one_project_leave_the_other_asked(self):
        self.repo.merge_elsewhere({"apps/a/.claude/module-map.json": "", "apps/b/app/main.ts": "export const b = 1;\n"})
        self.repo.hook("PostToolUse", **MERGE)
        self.assertIn("the module map of apps/b", json.loads(self.repo.hook("Stop"))["reason"])

    def test_a_merge_not_refreshed_is_not_asked_about_again(self):
        self.repo.merge_elsewhere({"apps/a/app/main.ts": "export const a = 1;\n"})
        self.repo.hook("PostToolUse", **MERGE)
        self.assertIn("apps/a", self.repo.hook("Stop"))  # the user does not refresh it
        self.repo.merge_elsewhere({"apps/b/app/main.ts": "export const b = 1;\n"})
        self.repo.hook("PostToolUse", **MERGE)
        reason = json.loads(self.repo.hook("Stop"))["reason"]
        self.assertIn("the module map of apps/b", reason)
        self.assertNotIn("apps/a", reason)


class WithoutConfig(Base):
    """The same repository without the settings file."""
    config = None

    def test_nothing_happens(self):
        self.repo.merge_elsewhere({"app/main.ts": "export {};\n"})
        seen = [self.repo.hook("PostToolUse", **MERGE), self.repo.hook("Stop"), self.repo.hook("SessionStart", source="startup")]
        self.assertEqual(seen, ["", "", ""])


if __name__ == "__main__":
    unittest.main()
