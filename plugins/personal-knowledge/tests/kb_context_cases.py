# -*- coding: utf-8 -*-
"""Cases for kb_context.py, one behaviour per verdict row.

Every case gets a fresh temp root holding HOME, TMPDIR, a small fictional knowledge base and a plugin data directory
named like Claude Code names it (`personal-knowledge-<marketplace>`), so nothing touches a real home or KB. No case uses
the network: GEMINI_API_KEY is removed from every environment, the semantic cases inject a deterministic fake backend,
and the REST client cases replace urllib's urlopen. Expected values come from SKILL.md (commands, write rules, archive,
exclusion, frontmatter) and the fixture files below, not from the script's output.
"""
import contextlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "skills", "kb-context")
SCRIPTS = os.path.join(SKILL, "scripts")
SCRIPT = os.path.join(SCRIPTS, "kb_context.py")
DATA_NAME = "personal-knowledge-test-marketplace"
TODAY = date.today()
STALE = (TODAY - timedelta(days=400)).isoformat()
STALE_AFTER = (TODAY - timedelta(days=220)).isoformat()
FRESH = TODAY.isoformat()
FRESH_AFTER = (TODAY + timedelta(days=180)).isoformat()

sys.dont_write_bytecode = True
sys.path.insert(0, SCRIPTS)
import kb_context as kb  # noqa: E402
import kb_semantic as semantic  # noqa: E402


def fm(last_reviewed, review_after, status="active"):
    return f"---\nlast_reviewed: {last_reviewed}\nreview_after: {review_after}\nstatus: {status}\n---\n"


# Fictional KB: (relative path, text)
KB_FILES = [
    ("Admin/expense-policy.md", fm(STALE, STALE_AFTER) + "# Expense policy\n\nHow to file travel expenses and attach receipts.\n"),
    ("Admin/Receipts/acme-supplies/2026-01-invoice.md", fm(STALE, STALE_AFTER) + "# Invoice January\n\nOffice chairs from a fictional vendor.\n"),
    ("Admin/Receipts/README.md", fm(STALE, STALE_AFTER) + "# Receipts folder rules\n\nWhere receipts are filed.\n"),
    ("Plans/old-plan.md", fm(STALE, STALE_AFTER) + "# Old growth plan\n\nThe plan to open a second shop in a fictional town.\n"),
    ("Handbook/onboarding.md", fm(FRESH, FRESH_AFTER) + "# Onboarding checklist\n\nAccounts and laptops for new hires.\n"),
    ("Team/社会保険の手続き.md", fm(FRESH, FRESH_AFTER) + "# 社会保険の手続き\n\n社会保険の加入と喪失の手続きをまとめる。\n"),
    ("INDEX.md", "# Index\n\nFolders and what they hold.\n\n## Changelog\n\n| Date | Change |\n|---|---|\n| 2026-01-01 | First version |\n\n## Folders\n\n| Folder | Holds |\n|---|---|\n| Admin | money |\n"),
]


class Env:
    def __init__(self, files=KB_FILES):
        self.root = tempfile.mkdtemp(prefix="kbc-test-")
        self.home = os.path.join(self.root, "home")
        self.tmp = os.path.join(self.root, "tmp")
        self.kb = os.path.join(self.root, "kb")
        self.data = os.path.join(self.root, "plugins-data", DATA_NAME)
        for d in (self.home, self.tmp, self.kb):
            os.makedirs(d)
        for rel, text in files:
            self.write(rel, text)

    def write(self, rel, text):
        path = os.path.join(self.kb, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def read(self, rel):
        with open(os.path.join(self.kb, rel), encoding="utf-8") as f:
            return f.read()

    @property
    def state(self):
        return os.path.join(self.data, "kb-context")

    @property
    def db(self):
        return os.path.join(self.state, "kb-index.sqlite3")

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("LC_", "LANG", "PYTHON", "CLAUDE_")) and k != "GEMINI_API_KEY"}
        env.update(HOME=self.home, TMPDIR=self.tmp, CLAUDE_PLUGIN_DATA=self.data)
        env.update(extra)
        return env

    def run(self, *args, kb_dir=None, db="", bytecode_flag=True, **extra):
        cmd = [sys.executable] + (["-B"] if bytecode_flag else []) + [SCRIPT, "--kb-dir", self.kb if kb_dir is None else kb_dir, "--db", db, *args]
        p = subprocess.run(cmd, env=self.env(**extra), capture_output=True, cwd=self.tmp)
        try:
            out = json.loads(p.stdout.decode("utf-8"))
        except ValueError:
            out = None
        return p.returncode, out, p.stderr.decode("utf-8", "replace")

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


@contextlib.contextmanager
def in_process(e, backend=None):
    """Run kb.main() in this process with the Env's data dir; `backend` replaces SemanticBackend.create."""
    saved_env = dict(os.environ)
    saved_create = semantic.SemanticBackend.create
    os.environ.pop("GEMINI_API_KEY", None)
    os.environ.update(HOME=e.home, CLAUDE_PLUGIN_DATA=e.data)
    if backend is not None:
        semantic.SemanticBackend.create = classmethod(lambda cls: backend)
    try:
        yield
    finally:
        semantic.SemanticBackend.create = saved_create
        os.environ.clear()
        os.environ.update(saved_env)


def call(e, *args):
    buf = io.BytesIO()
    out = io.TextIOWrapper(buf, encoding="utf-8")
    saved = sys.stdout
    sys.stdout = out
    try:
        rc = kb.main(["--kb-dir", e.kb, *args])
    finally:
        out.flush()
        sys.stdout = saved
    return rc, json.loads(buf.getvalue().decode("utf-8"))


def files_under(root):
    found = set()
    for d, _, names in os.walk(root):
        for n in names:
            found.add(os.path.relpath(os.path.join(d, n), root))
    return found


def tree_state(root):
    return {f: (os.path.getsize(os.path.join(root, f)), os.path.getmtime(os.path.join(root, f))) for f in files_under(root)}


def paths(out):
    return [r["path"] for r in out["results"]] if isinstance(out, dict) else [r["path"] for r in out]


# Deterministic vectors: the target doc and the disjoint query share a direction; nothing else does
TARGET = "Handbook/onboarding.md"
DISJOINT_QUERY = "welcoming someone who just joined"


class FakeBackend:
    model = semantic.EMBED_MODEL
    dim = 3
    disabled_reason = None
    available = True

    def __init__(self):
        self.doc_calls = 0

    def embed_documents(self, texts):
        self.doc_calls += len(texts)
        return [semantic._blob_from_values([1.0, 0.0, 0.0] if "Onboarding" in t else [0.0, 1.0, 0.0]) for t in texts]

    def embed_query(self, text):
        return semantic._normalize([0.9, 0.1, 0.0] if "joined" in text or "Onboarding" in text else [0.0, 0.0, 1.0])


class FailingQueryBackend(FakeBackend):
    def embed_query(self, text):
        raise RuntimeError("HTTP 429 RESOURCE_EXHAUSTED quotaId=PerMinute")


# Each case returns (got, want); the row is ok when they are equal
def case_keyword_without_key():
    e = Env()
    try:
        e.run("reindex")
        rc, out, _ = e.run("search", "travel expenses")
        return ((rc, paths(out), out["semantic"]["enabled"], "GEMINI_API_KEY" in out["semantic"]["reason"],
                 out["results"][0]["via"]),
                (0, ["Admin/expense-policy.md"], False, True, ["fts"]))
    finally:
        e.close()


def case_no_semantic_flag():
    e = Env()
    try:
        e.run("reindex")
        _, out, _ = e.run("search", "travel expenses", "--no-semantic")
        return out["semantic"], {"enabled": False, "reason": "disabled by --no-semantic"}
    finally:
        e.close()


def case_japanese_query():
    e = Env()
    try:
        e.run("reindex")
        _, out, _ = e.run("search", "社会保険", "--no-semantic")
        return paths(out), ["Team/社会保険の手続き.md"]
    finally:
        e.close()


def case_punctuation_query():
    e = Env()
    try:
        e.run("reindex")
        rc, out, _ = e.run("search", "second-shop: \"plan\"", "--no-semantic")
        return (rc, paths(out)), (0, [])
    finally:
        e.close()


def case_dept_filter():
    e = Env()
    try:
        e.run("reindex")
        _, out, _ = e.run("search", "receipts", "--dept", "Admin", "--no-semantic")
        _, other, _ = e.run("search", "receipts", "--dept", "Handbook", "--no-semantic")
        return (all(p.startswith("Admin/") for p in paths(out)) and len(paths(out)) > 0, paths(other)), (True, [])
    finally:
        e.close()


def case_short_words():
    e = Env()
    try:
        e.run("reindex")
        _, mixed, _ = e.run("search", "travel ab", "--no-semantic")
        _, short, _ = e.run("search", "ab cd", "--no-semantic")
        return (paths(mixed), paths(short)), (["Admin/expense-policy.md"], [])
    finally:
        e.close()


def case_writes_stay_in_kb_and_data():
    e = Env()
    try:
        # Each command must succeed, or "nothing written outside" proves nothing
        failed = [(a[0], err) for a in (("reindex",), ("inject-frontmatter",), ("mark-reviewed", "Handbook/onboarding.md"),
                                        ("archive", "Plans/old-plan.md"))
                  for rc, _, err in [e.run(*a)] if rc != 0]
        data = os.path.join("plugins-data", DATA_NAME) + os.sep
        outside = {f for f in files_under(e.root) if not f.startswith(("kb" + os.sep, data))}
        return (failed, outside), ([], set())
    finally:
        e.close()


def case_short_query():
    e = Env()
    try:
        rc, _, err = e.run("search", "ab")
        return (rc, "3 characters" in err), (1, True)
    finally:
        e.close()


def case_empty_index_note():
    e = Env()
    try:
        _, out, _ = e.run("search", "expense", kb_dir="")
        return ("reindex" in out.get("note", ""), out["results"]), (True, [])
    finally:
        e.close()


def case_fresh_run_writes_only_data():
    e = Env()
    try:
        before_kb = tree_state(e.kb)
        failed = [(a[0], err) for a in (("reindex",), ("search", "expense"), ("status",), ("hygiene-due",), ("embed",))
                  for rc, _, err in [e.run(*a)] if rc != 0]
        outside = {f for f in files_under(e.root)
                   if not f.startswith(("kb" + os.sep, os.path.join("plugins-data", DATA_NAME, "kb-context") + os.sep))}
        return ((failed, outside, tree_state(e.kb) == before_kb, files_under(e.state)),
                ([], set(), True, {"kb-index.sqlite3"}))
    finally:
        e.close()


def case_skill_dir_unchanged():
    e = Env()
    try:
        before = files_under(SKILL)
        rcs = [e.run("reindex", bytecode_flag=False)[0], e.run("search", "expense", bytecode_flag=False)[0]]
        # The stock macOS python3 puts bytecode under ~/Library/Caches/com.apple.python (here the temp HOME), not
        # next to the source, so look there too
        cached = [f for f in files_under(e.root) if "kb_semantic" in f]
        return (rcs, sorted(files_under(SKILL) - before), cached), ([0, 0], [], [])
    finally:
        e.close()


def case_sqlite_path_moves_index():
    e = Env()
    try:
        moved = os.path.join(e.root, "elsewhere", "index.sqlite3")
        rc, out, _ = e.run("reindex", db=moved)
        _, found, _ = e.run("search", "expense", db=moved, kb_dir="")
        return ((rc, os.path.exists(moved), os.path.exists(e.db), len(found["results"]) > 0),
                (0, True, False, True))
    finally:
        e.close()


def case_missing_kb_dir():
    e = Env()
    try:
        rc1, _, err1 = e.run("reindex", kb_dir="")
        rc2, _, err2 = e.run("reindex", kb_dir="${user_config.kb_dir}")
        return (rc1, "kb_dir" in err1, rc2, "kb_dir" in err2, os.path.exists(e.db)), (1, True, 1, True, False)
    finally:
        e.close()


def case_index_commands_need_no_kb_dir():
    e = Env()
    try:
        e.run("reindex")
        codes = [e.run(*a, kb_dir="")[0] for a in (("search", "expense"), ("status",), ("hygiene-due",))]
        return codes, [0, 0, 0]
    finally:
        e.close()


def case_fallback_data_dir():
    e = Env()
    try:
        rc, out, err = e.run("reindex", CLAUDE_PLUGIN_DATA=os.path.join(e.root, "plugins-data", "other-plugin-mk"))
        fb = os.path.join(e.home, ".claude", "state", "personal-knowledge", "kb-context", "kb-index.sqlite3")
        return (rc, os.path.exists(fb), "note:" in err), (0, True, True)
    finally:
        e.close()


def case_hygiene_due_lists_stale_only():
    e = Env()
    try:
        e.run("reindex")
        _, out, _ = e.run("hygiene-due")
        # INDEX.md has no frontmatter, so its clock is its mtime (today): not due
        return set(paths(out)), {"Admin/expense-policy.md", "Admin/Receipts/acme-supplies/2026-01-invoice.md",
                                 "Admin/Receipts/README.md", "Plans/old-plan.md"}
    finally:
        e.close()


def write_excludes(e, text):
    os.makedirs(e.state, exist_ok=True)
    with open(os.path.join(e.state, "hygiene_exclude.txt"), "w", encoding="utf-8") as f:
        f.write(text)


def case_exclude_receipts():
    e = Env()
    try:
        e.run("reindex")
        write_excludes(e, "# permanent records\n\nAdmin/Receipts/*/*\n")
        _, out, _ = e.run("hygiene-due")
        _, st, _ = e.run("status")
        got = set(paths(out))
        return (("Admin/Receipts/acme-supplies/2026-01-invoice.md" in got, "Admin/Receipts/README.md" in got,
                 st["hygiene_excluded"], st["hygiene_due"] == len(got)),
                (False, True, 1, True))
    finally:
        e.close()


def case_limit_after_exclusion():
    files = [(f"Admin/Receipts/v/{i}.md", fm("2020-01-0%d" % (i + 1), "2020-06-01") + f"# r{i}\n\nreceipt\n") for i in range(3)]
    e = Env(files + [("Docs/a.md", fm("2021-01-01", "2021-06-01") + "# a\n\nstale doc a\n"),
                     ("Docs/b.md", fm("2021-02-01", "2021-07-01") + "# b\n\nstale doc b\n")])
    try:
        e.run("reindex")
        write_excludes(e, "Admin/Receipts/*/*\n")
        _, out, _ = e.run("hygiene-due", "--limit", "2")
        return paths(out), ["Docs/a.md", "Docs/b.md"]
    finally:
        e.close()


def case_nfd_exclude_pattern():
    e = Env([(unicodedata.normalize("NFD", "経費/バウチャー/店/1.md"), fm(STALE, STALE_AFTER) + "# v\n\nvoucher\n")])
    try:
        e.run("reindex")
        write_excludes(e, unicodedata.normalize("NFD", "経費/バウチャー/*/*") + "\n")
        _, out, _ = e.run("hygiene-due")
        return out, []
    finally:
        e.close()


def case_exclusion_keeps_search():
    e = Env()
    try:
        e.run("reindex")
        write_excludes(e, "Admin/Receipts/*/*\n")
        _, out, _ = e.run("search", "Office chairs", "--no-semantic")
        return paths(out), ["Admin/Receipts/acme-supplies/2026-01-invoice.md"]
    finally:
        e.close()


def case_inject_frontmatter():
    e = Env([("Notes/20240315_meeting.md", "# Meeting\n\nBody line.\n"),
             ("Notes/partial.md", "---\ntitle: Partial\nstatus: draft\n---\n# Partial\n"),
             ("Notes/done.md", fm(FRESH, FRESH_AFTER) + "# Done\n")])
    try:
        before = tree_state(e.kb)
        _, dry, _ = e.run("inject-frontmatter", "--dry-run")
        unchanged = tree_state(e.kb) == before
        _, real, _ = e.run("inject-frontmatter")
        _, again, _ = e.run("inject-frontmatter")
        meeting = e.read("Notes/20240315_meeting.md")
        partial = e.read("Notes/partial.md")
        return ((dry["injected"], unchanged, real["injected"], again["injected"],
                 meeting == fm("2024-03-15", "2024-09-11") + "# Meeting\n\nBody line.\n",
                 partial.startswith("---\ntitle: Partial\nstatus: draft\nlast_reviewed: ") and partial.endswith("---\n# Partial\n")),
                (2, True, 2, 0, True, True))
    finally:
        e.close()


def case_symlink_outside_kb_skipped():
    e = Env([("Notes/inside.md", "# Inside\n\nquarterly roadmap\n")])
    try:
        outside_dir = os.path.join(e.root, "outside")
        os.makedirs(outside_dir)
        outside = os.path.join(outside_dir, "secret.md")
        with open(outside, "w", encoding="utf-8") as f:
            f.write("# Secret\n\nquarterly roadmap outside\n")
        os.symlink(outside, os.path.join(e.kb, "Notes", "link.md"))
        os.symlink(outside_dir, os.path.join(e.kb, "Linked"))
        e.run("inject-frontmatter")
        with open(outside, encoding="utf-8") as f:
            untouched = f.read() == "# Secret\n\nquarterly roadmap outside\n"
        _, idx, _ = e.run("reindex")
        _, out, _ = e.run("search", "quarterly roadmap")
        return ((untouched, idx["updated"], paths(out)), (True, 1, ["Notes/inside.md"]))
    finally:
        e.close()


def case_mark_reviewed():
    e = Env()
    try:
        e.run("reindex")
        rc, out, _ = e.run("mark-reviewed", "Plans/old-plan.md")
        _, due, _ = e.run("hygiene-due")
        text = e.read("Plans/old-plan.md")
        backups = [f for f in files_under(os.path.join(e.state, "backup")) if f.endswith("old-plan.md")]
        return ((rc, f"last_reviewed: {FRESH}" in text, "Plans/old-plan.md" in paths(due), len(backups),
                 text.endswith("# Old growth plan\n\nThe plan to open a second shop in a fictional town.\n")),
                (0, True, False, 1, True))
    finally:
        e.close()


def case_mark_reviewed_refuses_archive():
    e = Env([("Archive/Plans/x.md", "# x\n")])
    try:
        rc, _, err = e.run("mark-reviewed", "Archive/Plans/x.md")
        return (rc, "Archive/" in err), (1, True)
    finally:
        e.close()


def case_archive_moves_and_hides():
    e = Env()
    try:
        e.run("reindex")
        rc, out, _ = e.run("archive", "Plans/old-plan.md", "--reason", "replaced | by the new plan")
        _, found, _ = e.run("search", "second shop", "--no-semantic")
        e.run("reindex")
        _, again, _ = e.run("search", "second shop", "--no-semantic")
        moved = e.read("Archive/Plans/old-plan.md")
        index = e.read("INDEX.md").splitlines()
        sep = index.index("|---|---|")
        return ((rc, out["moved"], os.path.exists(os.path.join(e.kb, "Plans/old-plan.md")),
                 "archived_from: Plans/old-plan.md" in moved and "status: archived" in moved,
                 "The plan to open a second shop" in moved, paths(found), paths(again),
                 index[sep + 1] == f"| {FRESH} | Moved Plans/old-plan.md to Archive/Plans/old-plan.md "
                                   "(replaced \\| by the new plan; kb-context archive) |",
                 index[sep + 2]),
                (0, True, False, True, True, [], [], True, "| 2026-01-01 | First version |"))
    finally:
        e.close()


def case_archive_rerun_is_noop():
    e = Env()
    try:
        e.run("reindex")
        e.run("archive", "Plans/old-plan.md")
        index1 = e.read("INDEX.md")
        rc, out, _ = e.run("archive", "Plans/old-plan.md")
        return ((rc, out["moved"], out["already_moved"], out["index_note"], e.read("INDEX.md") == index1),
                (0, False, True, "already recorded", True))
    finally:
        e.close()


def case_archive_dry_run():
    e = Env()
    try:
        e.run("reindex")
        before = tree_state(e.kb)
        rc, out, _ = e.run("archive", "Plans/old-plan.md", "--dry-run")
        return (rc, out["would_move"], tree_state(e.kb) == before), (0, True, True)
    finally:
        e.close()


def case_archive_refusals():
    e = Env(KB_FILES + [("Plans/notes.txt", "plain\n"), ("Archive/Handbook/onboarding.md", "# old copy\n")])
    try:
        e.run("reindex")
        codes = [e.run("archive", p)[0] for p in ("INDEX.md", "Archive/Handbook/onboarding.md", "../outside.md",
                                                   "Plans/notes.txt", "Handbook/onboarding.md", "Plans/missing.md")]
        return codes, [1, 1, 1, 1, 1, 1]
    finally:
        e.close()


def case_archive_nfd_filename():
    name = unicodedata.normalize("NFD", "Plans/バックアップ計画.md")
    e = Env([(name, fm(STALE, STALE_AFTER) + "# バックアップ計画\n\n古いバックアップ計画の記録。\n")])
    try:
        e.run("reindex")
        rc, out, _ = e.run("archive", unicodedata.normalize("NFC", "Plans/バックアップ計画.md"))
        _, found, _ = e.run("search", "バックアップ計画", "--no-semantic")
        return (rc, out["removed_doc_rows"], paths(found)), (0, 1, [])
    finally:
        e.close()


def case_on_disk_form_nfd_fallback():
    # macOS finds an NFD file by its NFC name; pretend it doesn't (as on Linux) to reach the fallback
    import pathlib
    nfc = unicodedata.normalize("NFC", "Plans/バックアップ計画.md")
    e = Env([(unicodedata.normalize("NFD", nfc), "# x\n")])
    saved = pathlib.Path.exists
    pathlib.Path.exists = lambda self: saved(self) and unicodedata.normalize("NFD", str(self)) == str(self)
    try:
        root = pathlib.Path(e.kb).resolve()
        found = kb.on_disk_form(root / nfc, root)
        return found.name == unicodedata.normalize("NFD", "バックアップ計画.md"), True
    finally:
        pathlib.Path.exists = saved
        e.close()


def case_index_row_not_in_later_table():
    e = Env([("Plans/old.md", "# old\n"),
             ("INDEX.md", "# Index\n\n## Changelog\n\nNo table yet.\n\n## Folders\n\n| Folder | Holds |\n|---|---|\n| A | a |\n")])
    try:
        e.run("reindex")
        before = e.read("INDEX.md")
        _, out, _ = e.run("archive", "Plans/old.md")
        return (out["moved"], out["index_updated"], e.read("INDEX.md") == before), (True, False, True)
    finally:
        e.close()


def case_kb_dir_change_rebuilds():
    e = Env()
    try:
        e.run("reindex")
        other = os.path.join(e.root, "kb2")
        os.makedirs(os.path.join(other, "Plans"))
        with open(os.path.join(other, "Plans", "old-plan.md"), "w", encoding="utf-8") as f:
            f.write("# Another KB plan\n\nCompletely different text about gardening.\n")
        os.utime(os.path.join(other, "Plans", "old-plan.md"), (0, 0))  # older than the indexed file
        rc_arch, _, _ = e.run("archive", "Plans/old-plan.md", kb_dir=other)
        _, out, _ = e.run("reindex", "--incremental", kb_dir=other)
        _, found, _ = e.run("search", "gardening", "--no-semantic", kb_dir=other)
        _, gone, _ = e.run("search", "second shop", "--no-semantic", kb_dir=other)
        return (rc_arch, out["mode"], out["total_indexed"], paths(found), paths(gone)), (1, "full", 1, ["Plans/old-plan.md"], [])
    finally:
        e.close()


def case_ascii_locale():
    e = Env()
    try:
        e.run("reindex")
        rc, out, _ = e.run("search", "社会保険", "--no-semantic", LANG="C", LC_ALL="C", PYTHONIOENCODING="ascii")
        return (rc, paths(out)), (0, ["Team/社会保険の手続き.md"])
    finally:
        e.close()


# --- semantic, in process with a fake backend ---------------------------------------------------------------------


def case_hybrid_recalls_disjoint_query():
    e = Env()
    try:
        backend = FakeBackend()
        with in_process(e, backend):
            call(e, "reindex", "--no-embed")
            _, fts_only = call(e, "search", DISJOINT_QUERY, "--no-semantic")
            _, emb = call(e, "embed")
            _, hybrid = call(e, "search", DISJOINT_QUERY)
        top = hybrid["results"][0]
        return ((paths(fts_only), emb["embedded"], hybrid["semantic"]["enabled"], top["path"], top["via"]),
                ([], len(KB_FILES), True, TARGET, ["semantic"]))
    finally:
        e.close()


def case_hybrid_both_sources():
    e = Env()
    try:
        with in_process(e, FakeBackend()):
            call(e, "reindex")
            _, out = call(e, "search", "Onboarding checklist")
        row = next(r for r in out["results"] if r["path"] == TARGET)
        return sorted(row["via"]), ["fts", "semantic"]
    finally:
        e.close()


def case_semantic_dept_filter():
    e = Env()
    try:
        with in_process(e, FakeBackend()):
            call(e, "reindex")
            _, ops = call(e, "search", DISJOINT_QUERY, "--dept", "Handbook", "--limit", "1")
            _, fin = call(e, "search", DISJOINT_QUERY, "--dept", "Admin")
        return (paths(ops), all(p.startswith("Admin/") for p in paths(fin))), ([TARGET], True)
    finally:
        e.close()


def case_embed_incremental():
    e = Env()
    try:
        backend = FakeBackend()
        with in_process(e, backend):
            call(e, "reindex")
            first = backend.doc_calls
            _, again = call(e, "embed")
            e.write("Handbook/onboarding.md", fm(FRESH, FRESH_AFTER) + "# Onboarding checklist\n\nNow with a badge step.\n")
            call(e, "reindex", "--incremental")
        return (first, again["embedded"], again["skipped"], backend.doc_calls - first), (len(KB_FILES), 0, len(KB_FILES), 1)
    finally:
        e.close()


def case_model_change_reembeds():
    e = Env()
    try:
        backend = FakeBackend()
        with in_process(e, backend):
            call(e, "reindex")
            backend.model = "another-model"
            _, out = call(e, "search", DISJOINT_QUERY)
            _, emb = call(e, "embed")
        return (out["semantic"]["enabled"], emb["embedded"]), (False, len(KB_FILES))
    finally:
        e.close()


def case_query_failure_falls_back():
    e = Env()
    try:
        with in_process(e, FakeBackend()):
            call(e, "reindex")
        with in_process(e, FailingQueryBackend()):
            rc, out = call(e, "search", "travel expenses")
        return ((rc, out["semantic"]["enabled"], "429" in out["semantic"]["reason"], paths(out)),
                (0, False, True, ["Admin/expense-policy.md"]))
    finally:
        e.close()


def case_archive_drops_vector():
    e = Env()
    try:
        with in_process(e, FakeBackend()):
            call(e, "reindex")
            _, out = call(e, "archive", "Handbook/onboarding.md")
        conn = sqlite3.connect(e.db)
        left = conn.execute("select count(*) from embeddings where ref_id = 'Handbook/onboarding.md'").fetchone()[0]
        conn.close()
        return (out["removed_vectors"], left), (1, 0)
    finally:
        e.close()


# --- REST client, with urlopen replaced ---------------------------------------------------------------------------


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@contextlib.contextmanager
def fake_urlopen(handler):
    saved = semantic.urllib.request.urlopen
    semantic.urllib.request.urlopen = handler
    try:
        yield
    finally:
        semantic.urllib.request.urlopen = saved


def case_rest_request_shape():
    seen = []

    def handler(req, timeout=None):
        seen.append((req.full_url, req.get_header("X-goog-api-key"), json.loads(req.data.decode("utf-8")), timeout))
        return FakeResponse({"embedding": {"values": [3.0, 4.0]}})

    backend = semantic.SemanticBackend(key="test-key-123")
    with fake_urlopen(handler):
        blobs = backend.embed_documents(["title: A | text: one", "title: B | text: two"])
        q = backend.embed_query("find me")
    url, key, body, timeout = seen[0]
    return ((len(seen), len(blobs), url, key, "test-key-123" in url, body["model"], body["output_dimensionality"],
             body["content"]["parts"][0]["text"], seen[2][2]["content"]["parts"][0]["text"], [round(v, 2) for v in q],
             timeout),
            (3, 2, "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent",
             "test-key-123", False, "models/gemini-embedding-2", 768, "title: A | text: one",
             "task: search result | query: find me", [0.6, 0.8], semantic.REQUEST_TIMEOUT_S))


def case_rest_429_details():
    body = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded.", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "EmbedContentRequestsPerMinutePerUserPerProjectPerModel-FreeTier"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "41s"}]}}

    def handler(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(json.dumps(body).encode()))

    backend = semantic.SemanticBackend(key="secret-key-xyz")
    conn = sqlite3.connect(":memory:")
    with fake_urlopen(handler):
        stats = semantic.embed_records(conn, backend, "kb_doc", [("a.md", "", "text a"), ("b.md", "", "text b")])
    msg = stats.get("first_error", "")
    return ((stats["errors"], stats["embedded"], "PerMinute" in msg, "retryDelay=41s" in msg, "secret-key-xyz" in msg),
            (2, 0, True, True, False))


def case_rest_timeout():
    def handler(req, timeout=None):
        raise urllib.error.URLError(TimeoutError("timed out"))

    backend = semantic.SemanticBackend(key="k")
    conn = sqlite3.connect(":memory:")
    semantic.create_embeddings_schema(conn)
    conn.execute("insert into embeddings values ('kb_doc', 'a.md', '', ?, 2, 'h', ?, 'now')",
                 (semantic.EMBED_MODEL, semantic._blob_from_values([1.0, 0.0])))
    with fake_urlopen(handler):
        rows, err = semantic.semantic_search(conn, backend, "query", 5, ref_kind="kb_doc")
    return (rows, err.startswith("query embed failed: request failed")), ([], True)


def case_no_key_backend():
    saved = os.environ.pop("GEMINI_API_KEY", None)
    try:
        b = semantic.SemanticBackend.create()
        return (b.available, "GEMINI_API_KEY" in b.disabled_reason), (False, True)
    finally:
        if saved is not None:
            os.environ["GEMINI_API_KEY"] = saved


def case_crlf_body_kept():
    body = "# Windows note\r\n\r\nLine one.\r\nLine two.\r\n"
    e = Env([("Notes/win.md", "---\r\ntitle: Win\r\n---\r\n" + body)])
    try:
        rc1, _, _ = e.run("inject-frontmatter")
        with open(os.path.join(e.kb, "Notes/win.md"), "rb") as f:
            after_inject = f.read()
        rc2, _, _ = e.run("reindex")
        rc3, _, _ = e.run("mark-reviewed", "Notes/win.md")
        with open(os.path.join(e.kb, "Notes/win.md"), "rb") as f:
            after_mark = f.read()
        _, st, _ = e.run("status")
        return ((rc1, rc2, rc3, after_inject.endswith(body.encode()), after_mark.endswith(body.encode()),
                 b"\r\nstatus: active\r\n" in after_mark, b"\n" not in after_mark.replace(b"\r\n", b""),
                 st["hygiene_due"]),
                (0, 0, 0, True, True, True, True, 0))
    finally:
        e.close()


def case_review_after_from_existing_last_reviewed():
    e = Env([("Notes/old.md", "---\nlast_reviewed: 2020-01-01\n---\n# Old\n\nEdited today.\n"),
             ("Notes/later.md", fm(STALE, FRESH_AFTER) + "# Later\n\nReview postponed by hand.\n")])
    try:
        e.run("inject-frontmatter")
        old = e.read("Notes/old.md")
        e.run("reindex")
        _, due, _ = e.run("hygiene-due", "--limit", "10")
        return (("review_after: 2020-06-29\n" in old), paths(due)), (True, ["Notes/old.md"])
    finally:
        e.close()


def case_review_after_default_in_index():
    # A note with last_reviewed only and no inject: the index derives review_after from it, not from the mtime
    e = Env([("Notes/old.md", "---\nlast_reviewed: 2020-01-01\n---\n# Old\n\nEdited today.\n")])
    try:
        e.run("reindex")
        _, due, _ = e.run("hygiene-due")
        return [(r["path"], r["review_after"]) for r in due], [("Notes/old.md", "2020-06-29")]
    finally:
        e.close()


def case_nfd_link_outside_refused():
    # Where NFC and NFD names differ (Linux), the NFD entry picked for an NFC path must still be inside the KB
    import pathlib
    nfc = unicodedata.normalize("NFC", "Plans/バックアップ計画.md")
    e = Env([("Plans/keep.md", "# keep\n")])
    outside = os.path.join(e.root, "outside.md")
    with open(outside, "w", encoding="utf-8") as f:
        f.write("# outside\n")
    os.symlink(outside, os.path.join(e.kb, unicodedata.normalize("NFD", nfc)))
    root = pathlib.Path(e.kb).resolve()
    saved, saved_resolve = pathlib.Path.exists, pathlib.Path.resolve
    pathlib.Path.exists = lambda self: saved(self) and unicodedata.normalize("NFD", str(self)) == str(self)
    # and the NFC name does not resolve to the NFD entry either
    pathlib.Path.resolve = lambda self, strict=False: self if str(self) == str(root / nfc) else saved_resolve(self, strict)
    try:
        try:
            kb.resolve_kb_path(nfc, root)
            refused = False
        except SystemExit:
            refused = True
        return refused, True
    finally:
        pathlib.Path.exists, pathlib.Path.resolve = saved, saved_resolve
        e.close()


def case_first_write_binds_kb():
    e = Env()
    other = Env([("Notes/b.md", "# B\n\nanother knowledge base\n")])
    try:
        rc1, _, _ = e.run("mark-reviewed", "Handbook/onboarding.md")
        rc2, _, err = e.run("mark-reviewed", "Notes/b.md", kb_dir=other.kb, db=e.db)
        return (rc1, rc2, "reindex" in err), (0, 1, True)
    finally:
        e.close()
        other.close()


def case_mark_reviewed_refuses_non_md():
    e = Env()
    try:
        e.write("Admin/notes.txt", "plain text\n")
        rc, _, _ = e.run("mark-reviewed", "Admin/notes.txt")
        return (rc, e.read("Admin/notes.txt")), (1, "plain text\n")
    finally:
        e.close()


def case_archive_link_outside_refused():
    e = Env()
    try:
        outside = os.path.join(e.root, "outside-archive")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(e.kb, "Archive"))
        before = e.read("Plans/old-plan.md")
        e.run("reindex")
        rc_dry, _, _ = e.run("archive", "Plans/old-plan.md", "--dry-run")
        rc, _, _ = e.run("archive", "Plans/old-plan.md")
        return (rc_dry, rc, e.read("Plans/old-plan.md") == before, files_under(outside)), (1, 1, True, set())
    finally:
        e.close()


def case_index_link_outside_untouched():
    e = Env([f for f in KB_FILES if f[0] != "INDEX.md"])
    try:
        outside = os.path.join(e.root, "INDEX.md")
        text = dict(KB_FILES)["INDEX.md"]
        with open(outside, "w", encoding="utf-8") as f:
            f.write(text)
        os.symlink(outside, os.path.join(e.kb, "INDEX.md"))
        e.run("reindex")
        rc, out, _ = e.run("archive", "Plans/old-plan.md")
        with open(outside, encoding="utf-8") as f:
            same = f.read() == text
        backed = [f for f in files_under(e.state) if f.endswith("INDEX.md")]
        return (rc, out["index_updated"], same, backed), (0, False, True, [])
    finally:
        e.close()


def case_changed_body_drops_old_vector():
    e = Env()
    try:
        with in_process(e, FakeBackend()):
            call(e, "reindex")
            e.write(TARGET, fm(FRESH, FRESH_AFTER) + "# Laptop returns\n\nHow to hand back a laptop.\n")
            call(e, "reindex", "--incremental", "--no-embed")
            _, out = call(e, "search", DISJOINT_QUERY)
        return [r["path"] for r in out["results"] if "semantic" in r["via"] and r["path"] == TARGET], []
    finally:
        e.close()


def case_search_names_the_indexed_kb():
    e = Env()
    other = Env([("Notes/b.md", "# B\n\ntravel expenses elsewhere\n")])
    try:
        e.run("reindex")
        _, same, _ = e.run("search", "travel expenses", "--no-semantic")
        _, out, _ = e.run("search", "travel expenses", "--no-semantic", kb_dir=other.kb, db=e.db)
        return ((same["kb_root"] == os.path.realpath(e.kb), "kb_mismatch" in same,
                 out["kb_root"] == os.path.realpath(e.kb), "reindex" in out.get("kb_mismatch", ""))
                , (True, False, True, True))
    finally:
        e.close()
        other.close()


def case_dept_before_limit():
    e = Env()
    try:
        e.run("reindex")
        # "and" matches notes in several folders; with --limit 1 the dept filter must apply before the cut
        _, top, _ = e.run("search", "and", "--limit", "1", "--no-semantic")
        _, out, _ = e.run("search", "and", "--dept", "Admin", "--limit", "1", "--no-semantic")
        assert not paths(top)[0].startswith("Admin/"), "pick a query whose top hit is outside Admin"
        return [p.split("/")[0] for p in paths(out)], ["Admin"]
    finally:
        e.close()


CASES = [
    ("keyword search works with GEMINI_API_KEY unset and says why semantic is off", case_keyword_without_key),
    ("--no-semantic reports it as the reason", case_no_semantic_flag),
    ("Japanese query finds the Japanese document", case_japanese_query),
    ("punctuation in a query is text, not FTS syntax", case_punctuation_query),
    ("--dept limits results to that folder", case_dept_filter),
    ("a query under 3 characters exits 1", case_short_query),
    ("a short word is ignored next to a longer one; only short words find nothing", case_short_words),
    ("inject-frontmatter/mark-reviewed/archive write only in the KB and the data dir", case_writes_stay_in_kb_and_data),
    ("search on an empty index says to run reindex", case_empty_index_note),
    ("reindex/search/status/hygiene-due/embed write only the index under the data dir", case_fresh_run_writes_only_data),
    ("running without -B writes no bytecode of kb_semantic anywhere", case_skill_dir_unchanged),
    ("kb_sqlite_path moves the index", case_sqlite_path_moves_index),
    ("empty or unsubstituted kb_dir exits 1 asking to set it", case_missing_kb_dir),
    ("search, status and hygiene-due need no kb_dir", case_index_commands_need_no_kb_dir),
    ("another plugin's CLAUDE_PLUGIN_DATA falls back to ~/.claude/state", case_fallback_data_dir),
    ("hygiene-due lists stale documents only", case_hygiene_due_lists_stale_only),
    ("exclude file drops permanent records; README stays; status counts them", case_exclude_receipts),
    ("--limit applies after exclusion", case_limit_after_exclusion),
    ("an NFD exclude pattern matches an NFD file name", case_nfd_exclude_pattern),
    ("excluded files are still found by search", case_exclusion_keeps_search),
    ("inject-frontmatter: dry run, date prefix, missing keys only, idempotent", case_inject_frontmatter),
    ("a .md symlink or folder link resolving outside the KB is neither written nor indexed", case_symlink_outside_kb_skipped),
    ("mark-reviewed resets the clock, keeps the body, backs up once", case_mark_reviewed),
    ("mark-reviewed refuses a file under Archive/", case_mark_reviewed_refuses_archive),
    ("archive moves, hides from search, survives reindex, adds an escaped history row on top", case_archive_moves_and_hides),
    ("archive run twice changes nothing more", case_archive_rerun_is_noop),
    ("archive --dry-run changes nothing", case_archive_dry_run),
    ("archive refuses INDEX.md, Archive/, outside, non-md, occupied destination, missing file", case_archive_refusals),
    ("archive drops the index row of an NFD Japanese file name", case_archive_nfd_filename),
    ("an NFC path finds the NFD file where the file system does not fold them", case_on_disk_form_nfd_fallback),
    ("archive never puts its row into a later table", case_index_row_not_in_later_table),
    ("a changed kb_dir rebuilds the index and blocks archive until then", case_kb_dir_change_rebuilds),
    ("Japanese output prints under an ASCII locale", case_ascii_locale),
    ("semantic finds a document sharing no word with the query", case_hybrid_recalls_disjoint_query),
    ("a document found both ways is marked fts and semantic", case_hybrid_both_sources),
    ("--dept applies to semantic hits too", case_semantic_dept_filter),
    ("embed is incremental by content hash", case_embed_incremental),
    ("vectors of another model are not ranked and get re-embedded", case_model_change_reembeds),
    ("a failing query embed falls back to keyword results with the reason", case_query_failure_falls_back),
    ("archive deletes the document's vector", case_archive_drops_vector),
    ("REST: one request per text, key in header only, documented body", case_rest_request_shape),
    ("REST: a 429 is counted with quotaId and retryDelay, never the key", case_rest_429_details),
    ("REST: a timeout disables semantic with a reason", case_rest_timeout),
    ("no GEMINI_API_KEY means the backend is unavailable", case_no_key_backend),
    ("CRLF notes keep their body bytes and parse as active", case_crlf_body_kept),
    ("inject derives review_after from an existing last_reviewed; a later review_after wins", case_review_after_from_existing_last_reviewed),
    ("the index derives a missing review_after from last_reviewed", case_review_after_default_in_index),
    ("an NFD link picked for an NFC path is refused when it resolves outside the KB", case_nfd_link_outside_refused),
    ("the first write binds the index to its KB", case_first_write_binds_kb),
    ("mark-reviewed refuses a non-markdown file", case_mark_reviewed_refuses_non_md),
    ("archive refuses an Archive/ link outside the KB, dry run too", case_archive_link_outside_refused),
    ("archive leaves an INDEX.md link outside the KB unread and unwritten", case_index_link_outside_untouched),
    ("a changed body drops the old vector until it is embedded again", case_changed_body_drops_old_vector),
    ("search names the indexed KB and flags a different kb_dir", case_search_names_the_indexed_kb),
    ("--dept applies before --limit in keyword search", case_dept_before_limit),
]


def main():
    bad = 0
    for name, fn in CASES:
        try:
            got, want = fn()
        except Exception as exc:  # a crashing case is a mismatch, not a crashed run
            got, want = "crashed: %r" % exc, "ok"
        if got == want:
            print("  %s -> ok (expect ok)" % name)
        else:
            bad += 1
            print("  %s [got: %r, want: %r] -> bad (expect ok)" % (name, got, want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
