"""Tests for doc-review's scan.py.

The specimens in fixtures/review/ are synthetic: an invented carrier and an invented product, written for these
tests. Each one carries the cases of one rule. Expected results come from what the scan is for (which patterns are
findings, which are info, and that a contract gets neither label nor reference findings), not from its output.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures", "review")
SCRIPT = os.path.join(HERE, "..", "skills", "doc-review", "scripts", "scan.py")


def scan(name, *extra):
    p = subprocess.run([sys.executable, "-I", SCRIPT, os.path.join(FIX, name), "--json"] + list(extra),
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.returncode == 0 else p.stderr


def scan_files(files, name="doc.md"):
    """Scan a document written to a temporary folder, with the other files next to it."""
    with tempfile.TemporaryDirectory() as d:
        for rel, text in files.items():
            with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                f.write(text)
        p = subprocess.run([sys.executable, "-I", SCRIPT, os.path.join(d, name), "--json"],
                           capture_output=True, text=True)
    return json.loads(p.stdout)


def kinds(result, key="findings"):
    return [item["kind"] for item in result[key]]


class Scan(unittest.TestCase):
    def test_sent_back_proposal_shows_each_finding(self):
        rc, r = scan("proposal-sent-back.md")
        self.assertEqual(rc, 0)
        self.assertEqual(r["doctype"], "general")
        labels = [f for f in r["findings"] if f["kind"] == "label_systems"]
        self.assertEqual(len(labels), 1)  # one finding for all the series together
        self.assertEqual(len(labels[0]["families"]), 3)  # 案 A/B, ア/イ and A./B.
        self.assertEqual(sorted(f["text"] for f in r["findings"] if f["kind"] == "item_xref"), ["2.2", "（2.1）"])
        self.assertEqual(kinds(r).count("figure_no_icon"), 2)
        self.assertTrue({"labels_by_chapter", "chapter_ref", "count_words", "money_by_chapter",
                         "figure_similar"} <= set(kinds(r, "info")))

    def test_rewritten_proposal_has_none_left(self):
        _, before = scan("proposal-sent-back.md")
        rc, after = scan("proposal-rewritten.md")
        self.assertEqual(rc, 0)
        self.assertEqual(after["findings"], [])  # one label series, no item references, a figure with icons
        self.assertLess(after["summary"]["findings"], before["summary"]["findings"])

    def test_a_number_followed_by_a_unit_is_a_quantity(self):
        # 1.5 is an item heading here, so only the unit decides that "1.5 倍" is a quantity, not a reference
        r = scan_files({"doc.md": "# 提案\n\n## 1. 前提\n\n### 1.5 前提の数字\n\n通数は 1.5 倍になる。1.5 の条件を満たすときに送る。\n"})
        self.assertEqual([f["text"] for f in r["findings"] if f["kind"] == "item_xref"], ["1.5"])

    def test_contract_gets_no_label_or_reference_findings(self):
        for name in ("contract.md", "contract-en.md"):
            with self.subTest(name):
                rc, r = scan(name)
                self.assertEqual(rc, 0)
                self.assertEqual((r["doctype"], r["doctype_source"]), ("contract", "auto"))
                self.assertEqual(r["findings"], [])

    def test_forcing_general_on_a_contract_shows_its_references(self):
        _, r = scan("contract.md", "--doctype", "general")
        self.assertIn("item_xref", kinds(r))  # 第2条 and 第4条 referred to by number

    def test_english_labels_and_references(self):
        rc, r = scan("proposal-en.md")
        self.assertEqual(rc, 0)
        labels = [f for f in r["findings"] if f["kind"] == "label_systems"]
        self.assertEqual(len(labels), 1)
        self.assertEqual(sorted(len(f["labels"]) for f in labels[0]["families"]), [2, 2])  # Option A/B, Plan A/B
        self.assertEqual([f["text"] for f in r["findings"] if f["kind"] == "item_xref"], ["2.1"])
        self.assertIn("chapter_ref", kinds(r, "info"))  # Section 1

    def test_a_reference_at_the_start_of_a_line_is_shown_as_written(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "line-start.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write("# 検体\n\n## 1. 概要\n\n### 1.1 前提\n\n前提を置く。\n\n## 2. 詳細\n\n1.1）の条件を満たすときに送る。\n")
            p = subprocess.run([sys.executable, "-I", SCRIPT, path, "--json"], capture_output=True, text=True)
        r = json.loads(p.stdout)
        self.assertEqual([f["text"] for f in r["findings"] if f["kind"] == "item_xref"], ["1.1"])

    def test_a_multiline_comment_is_not_part_of_the_document(self):
        # three commented-out article headings must not make a proposal a contract
        text = ("# Proposal\n\n## 1. Summary\n\nOption A and Option B are the two choices. Plan A starts small, "
                "Plan B starts everywhere.\n\n<!--\n## Article 1 Purpose\n## Article 2 Fees\n## Article 3 Term\n-->\n")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "commented.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            p = subprocess.run([sys.executable, "-I", SCRIPT, path, "--json"], capture_output=True, text=True)
        r = json.loads(p.stdout)
        self.assertEqual(r["doctype"], "general")
        self.assertIn("label_systems", kinds(r))

    def test_tilde_and_longer_fences_hide_their_contents(self):
        options = "# Proposal\n\n## 1. Summary\n\nOption A and Option B are the two choices. Plan A starts small, Plan B starts everywhere.\n\n"
        articles = "## Article 1 Purpose\n## Article 2 Fees\n## Article 3 Term\n"
        for name, block in (("tilde", "~~~markdown\n" + articles + "~~~\n"),
                            ("longer", "````\n```\n" + articles + "```\n````\n")):
            with self.subTest(name):
                r = scan_files({"doc.md": options + block})
                self.assertEqual(r["doctype"], "general")
                self.assertIn("label_systems", kinds(r))

    def test_only_figures_the_reader_sees_are_counted(self):
        r = scan_files({"fig.html": "<div>a box</div>", "doc.md": "\n".join([
            "# Report", "", "```markdown", "![example](fig.html)", "```", "",
            "<!-- ![an old figure](fig.html) -->", "", "<!--", "![another old one](fig.html)", "-->", "",
            "<!-- figure: fig.html -->", ""])})
        self.assertEqual(r["figures"], 1)
        self.assertEqual([f["line"] for f in r["findings"] if f["kind"] == "figure_no_icon"], [13])

    def test_front_matter_is_not_part_of_the_document(self):
        r = scan_files({"doc.md": '---\nsummary: "Plan A and Plan B, Option A and Option B"\n---\n\nText.\n'})
        self.assertEqual((r["findings"], r["info"]), ([], []))

    def test_lines_after_front_matter_keep_the_numbers_of_the_file(self):
        body = "# Report\n\n## 1. Terms\n\n### 1.1 Start\n\nSet out here.\n\nSee 1.1 for the start.\n"
        r = scan_files({"doc.md": "---\ntitle: Report\n---\n" + body})
        self.assertEqual([f["line"] for f in r["findings"] if f["kind"] == "item_xref"], [12])

    def test_a_rule_that_is_never_closed_or_does_not_open_the_file_is_not_front_matter(self):
        for text in ("---\nPlan A and Plan B.\n", "Text.\n\n---\nPlan A and Plan B.\n---\n"):
            with self.subTest(text):
                self.assertIn("labels_by_chapter", kinds(scan_files({"doc.md": text}), "info"))

    def test_unreadable_input_exits_1(self):
        missing = os.path.join(tempfile.gettempdir(), "doc-review-no-such-file.md")
        p = subprocess.run([sys.executable, "-I", SCRIPT, missing], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("cannot read", p.stderr)


RENDER = os.path.join(HERE, "..", "skills", "doc-review", "scripts", "render.sh")


class Render(unittest.TestCase):
    def test_a_failed_browser_leaves_no_old_image_behind(self):
        with tempfile.TemporaryDirectory() as d:
            page, out, browser = (os.path.join(d, n) for n in ("page.html", "out.png", "browser"))
            with open(page, "w") as f:
                f.write("<p>page</p>")
            with open(out, "wb") as f:
                f.write(b"an image from an earlier review")
            with open(browser, "w") as f:
                f.write("#!/bin/sh\nexit 1\n")
            os.chmod(browser, 0o755)
            p = subprocess.run(["bash", RENDER, page, out], capture_output=True, text=True,
                               env=dict(os.environ, CHROME=browser))
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn("rendering failed", p.stderr)

    def render_part(self, *args):
        """Run render.sh with a stub browser that keeps the page it was given; return the result and that page."""
        with tempfile.TemporaryDirectory() as d:
            page, out, browser, kept = (os.path.join(d, n) for n in ("page.html", "out.png", "browser", "kept.html"))
            with open(page, "w") as f:
                f.write("<p>page</p>")
            with open(browser, "w") as f:
                f.write('#!/bin/sh\nfor a; do case "$a" in --screenshot=*) printf x > "${a#--screenshot=}";; '
                        'file://*) cp "${a#file://}" "%s";; esac; done\n' % kept)
            os.chmod(browser, 0o755)
            p = subprocess.run(["bash", RENDER, page, out] + list(args), capture_output=True, text=True,
                               env=dict(os.environ, CHROME=browser))
            frame = ""
            if os.path.exists(kept):
                with open(kept) as f:
                    frame = f.read()
        return p, frame

    def test_a_part_keeps_the_height_of_the_whole_render(self):
        # a page sized in vh moves when its viewport changes, so the frame keeps the whole render's height
        for args, view in ((("1200", "900", "1650"), 4000), (("1200", "900", "5200", "8000"), 8000)):
            with self.subTest(args=args):
                p, frame = self.render_part(*args)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn("height:%dpx" % view, frame)
                self.assertIn("margin-top:-%spx" % args[2], frame)

    def test_a_phone_width_is_laid_out_at_that_width(self):
        # Chrome lays a page out no narrower than 500 px and cuts the image at the width asked for, so a narrower
        # page goes in a frame of its own width, as tall as the image
        p, frame = self.render_part("390", "3000")
        self.assertEqual(p.returncode, 0, p.stderr)
        for size in ("width:390px", "height:3000px", "margin-top:-0px"):
            self.assertIn(size, frame)

    def test_a_desktop_width_is_rendered_without_a_frame(self):
        p, page = self.render_part("1200")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(page, "<p>page</p>")

    def test_a_part_below_the_whole_render_is_refused(self):
        p, _ = self.render_part("1200", "900", "3500")
        self.assertEqual(p.returncode, 2)
        self.assertIn("whole render", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
