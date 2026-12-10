"""Tests for doccheck.py.

Expected results come from the design of the structural checks (fail ids and when each fires), not from the
script's output. The fixtures are small spec examples in Japanese, one rule each; they are not stand-ins for the
real before/after reports, whose regression tests are added when that material arrives.
Each test copies the outline to a temp dir and approves it there, so the fixtures never carry an approval line.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")
SCRIPT = os.path.join(HERE, "..", "skills", "doc-flow", "scripts", "doccheck.py")


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout


def ids(out, kind):
    return set(re.findall(r"^%s ([a-z-]+):" % kind, out, re.M))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def outline(self, name, approve=True):
        path = os.path.join(self.tmp, name)
        shutil.copy(os.path.join(FIX, name), path)
        if approve:
            rc, out = run("approve", path, "--date", "2026-12-10")
            self.assertEqual(rc, 0, out)
        return path

    def check(self, doc, outline):
        return run("check", os.path.join(FIX, doc), "--outline", outline)


class Approve(Base):
    def test_approve_refuses_incomplete_outline(self):
        path = self.outline("outline-incomplete.md", approve=False)
        rc, out = run("approve", path)
        self.assertEqual(rc, 1)
        self.assertEqual(ids(out, "fail"), {"outline"})
        with open(path, encoding="utf-8") as f:
            self.assertNotIn("approved:", f.read())

    def test_approve_refuses_bad_figures_and_chapter_number(self):
        path = os.path.join(self.tmp, "outline.md")
        base = ("- type: research-report\n- shape: consult\n- reader: 総務部\n- after reading: 決める\n"
                "- conclusion: 入れる\n- conclusion anchor: 入れる\n- conclusion chapter: %s\n- playbook: none\n\n"
                "## Chapters\n\n1. 提言 | 入れる\n%s")
        for cc, figures in (("1", ""), ("1", "\n## Figures\n\n-  | figure | 空の参照\n"), ("²", "\n## Figures\n")):
            with open(path, "w", encoding="utf-8") as f:
                f.write(base % (cc, figures))
            rc, out = run("approve", path)
            self.assertEqual(rc, 1, (cc, figures))
            self.assertEqual(ids(out, "fail"), {"outline"})

    def test_unapproved_outline_fails_check(self):
        rc, out = self.check("doc-pass.md", self.outline("outline-consult.md", approve=False))
        self.assertEqual(rc, 1)
        self.assertIn("approval", ids(out, "fail"))

    def test_outline_edited_after_approval_fails_check(self):
        path = self.outline("outline-consult.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("40 名の会社", "50 名の会社"))
        rc, out = self.check("doc-pass.md", path)
        self.assertEqual(rc, 1)
        self.assertEqual(ids(out, "fail"), {"approval"})

    def test_reapproving_replaces_the_approval_line(self):
        path = self.outline("outline-consult.md")
        rc, _ = run("approve", path, "--date", "2026-12-11")
        self.assertEqual(rc, 0)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(len(re.findall(r"^approved:", f.read(), re.M)), 1)


class Check(Base):
    def test_document_matching_its_outline_passes(self):
        rc, out = self.check("doc-pass.md", self.outline("outline-consult.md"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(ids(out, "fail"), set())
        self.assertIn("report figures: 2", out)
        self.assertIn("report conclusion-first-chapter: 3", out)

    def test_zero_figures_fails(self):
        rc, out = self.check("doc-zero-figures.md", self.outline("outline-consult.md"))
        self.assertEqual(rc, 1)
        self.assertIn("figures-zero", ids(out, "fail"))
        self.assertIn("figure-list", ids(out, "fail"))

    def test_include_line_counts_through_the_figure_list(self):
        # doc-pass.md has one Markdown image and one include line; the include line is found only by its reference
        rc, out = self.check("doc-pass.md", self.outline("outline-consult.md"))
        self.assertNotIn("figure-list", ids(out, "fail"))

    def test_lead_blockquote_is_not_a_clipping(self):
        rc, out = self.check("doc-lead-blockquote-only.md", self.outline("outline-inform.md"))
        self.assertIn("figures-zero", ids(out, "fail"))

    def test_standard_embeds_count_without_a_figure_list(self):
        rc, out = self.check("doc-standard-embeds.md", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("report figures: 2", out)  # one mermaid block, one <figure> holding an <svg>

    def test_conclusion_in_the_lead_fails_for_a_consultation_answer(self):
        rc, out = self.check("doc-conclusion-top.md", self.outline("outline-consult.md"))
        self.assertEqual(ids(out, "fail"), {"conclusion-chapter"})
        self.assertIn("report conclusion-first-chapter: 0", out)

    def test_missing_conclusion_anchor_fails(self):
        rc, out = self.check("doc-no-anchor.md", self.outline("outline-consult.md"))
        self.assertEqual(ids(out, "fail"), {"conclusion-chapter"})

    def test_inform_shape_has_no_conclusion_check(self):
        rc, out = self.check("doc-standard-embeds.md", self.outline("outline-inform.md"))
        self.assertNotIn("conclusion-chapter", ids(out, "fail"))
        self.assertNotIn("conclusion-first-chapter", ids(out, "report"))

    def test_chapter_added_after_approval_fails(self):
        rc, out = self.check("doc-chapters-drift.md", self.outline("outline-consult.md"))
        self.assertIn("chapters", ids(out, "fail"))

    def test_numbering_and_width_do_not_count_as_drift(self):
        path = self.outline("outline-consult.md", approve=False)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("1. ご相談と現状 |", "1. 第１章　ご相談と現状 |"))
        run("approve", path, "--date", "2026-12-10")
        rc, out = self.check("doc-pass.md", path)
        self.assertNotIn("chapters", ids(out, "fail"))

    def test_heading_that_starts_with_a_number_keeps_it(self):
        path = os.path.join(self.tmp, "outline.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("- type: research-report\n- shape: inform\n- reader: 総務部\n- after reading: 読む\n"
                    "- playbook: none\n\n## Chapters\n\n1. 3 つの選択肢 | 選択肢は 3 つある\n\n## Figures\n")
        run("approve", path, "--date", "2026-12-10")
        doc = os.path.join(self.tmp, "doc.md")
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 題\n\n## 1. 3 つの選択肢\n\n![図](a.png)\n")
        rc, out = run("check", doc, "--outline", path)
        self.assertEqual(rc, 0, out)

    def test_missing_file_exits_2(self):
        rc, _ = run("check", os.path.join(FIX, "no-such.md"), "--outline", os.path.join(FIX, "outline-consult.md"))
        self.assertEqual(rc, 2)


class Skeleton(Base):
    def test_skeleton_holds_the_argument_and_not_the_outline_conclusion(self):
        rc, out = run("skeleton", os.path.join(FIX, "doc-pass.md"), "--outline", self.outline("outline-consult.md"))
        self.assertEqual(rc, 0)
        for heading in ("## 1. ご相談と現状", "## 2. 資料が示していること", "## 3. 提言"):
            self.assertIn(heading, out)
        self.assertIn("Reader: 総務部長", out)
        self.assertIn("[clipping: 漏えいの原因の内訳（出典の表の切り抜き）]", out)
        self.assertIn("共有の保管庫を持つツールを、経理チームから入れることをお勧めします。", out)
        self.assertNotIn("共有の保管庫を持つパスワード管理ツールを経理チームから入れる", out)  # the outline's conclusion
        self.assertNotIn("ご相談への回答です", out)  # the lead blockquote is not the lead paragraph

    def test_heading_inside_a_code_block_is_not_a_subsection(self):
        doc = os.path.join(self.tmp, "doc.md")
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n```markdown\n### 例\n\n逆の推奨をする例文です。\n```\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertNotIn("### 例", out)
        self.assertNotIn("逆の推奨をする例文です。", out)

    def test_comment_and_code_example_stay_out_of_the_skeleton(self):
        doc = os.path.join(self.tmp, "doc.md")
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 題\n\n## 1. 流れ\n\n<!--\n書き手だけが読むメモです。\n-->\n\n本文の主張です。\n\n"
                    "````markdown\n```\n## 偽の章\n![例の画像](x.png)\n````\n\n```mermaid\nflowchart LR\n  A --> B\n```\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertIn("本文の主張です。", out)
        self.assertNotIn("書き手だけが読むメモです。", out)
        self.assertNotIn("偽の章", out)  # a shorter fence inside a longer one does not close it
        self.assertNotIn("例の画像", out)
        self.assertIn("[figure: Mermaid diagram]", out)

    def test_listed_image_is_shown_once(self):
        rc, out = run("skeleton", os.path.join(FIX, "doc-pass.md"), "--outline", self.outline("outline-consult.md"))
        self.assertEqual(out.count("[figure:"), 1)
        self.assertIn("[figure: いまのパスワードの置き場と共有の流れ]", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
