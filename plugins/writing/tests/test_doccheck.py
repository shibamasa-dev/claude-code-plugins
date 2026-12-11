"""Tests for doccheck.py.

Expected results come from the design of the structural checks (which ids fail, which only report, and what the
approval covers), not from the script's output. The fixtures are small spec examples in Japanese, one rule each;
they are not stand-ins for the real before/after reports, whose regression tests are added when that material
arrives. Each test copies the outline to a temp dir and approves it there, so the fixtures never carry an
approval line.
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

    def edit(self, path, old, new):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn(old, text)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def check(self, doc, outline):
        return run("check", doc if os.path.isabs(doc) else os.path.join(FIX, doc), "--outline", outline)


OUTLINE = ("- type: research-report\n- shape: consult\n- question: どう変えるか\n- reader: 総務部\n"
           "- after reading: 決める\n- scope: 社内\n- conclusion: 入れる\n- would change if: 効果が無い\n"
           "- playbook: none\n%s\n## Chapters\n\n%s\n%s")


class Approve(Base):
    def test_approve_refuses_incomplete_outline(self):
        path = self.outline("outline-incomplete.md", approve=False)
        rc, out = run("approve", path)
        self.assertEqual(rc, 1)
        self.assertEqual(ids(out, "fail"), {"outline"})
        with open(path, encoding="utf-8") as f:
            self.assertNotIn("approved:", f.read())

    def test_approve_refuses_malformed_fields(self):
        figure = "\n## Figures\n\n- img/a.png | chapter 1 | 図\n"
        cases = {
            "chapter without a role": ("", "1. 提言 | 入れる", figure),
            "judgment without a claim": ("", "1. 提言 | judgment |", figure),
            "figure without a chapter": ("", "1. 提言 | judgment | 入れる", "\n## Figures\n\n- img/a.png | figure | 図\n"),
            "figure with an empty reference": ("", "1. 提言 | judgment | 入れる", "\n## Figures\n\n-  | chapter 1 | 図\n"),
            "no figures planned": ("", "1. 提言 | judgment | 入れる", ""),
            "figures none without a reason": ("- figures: none\n", "1. 提言 | judgment | 入れる", ""),
            "figures none with a list": ("- figures: none (要らない)\n", "1. 提言 | judgment | 入れる", figure),
            "conclusion chapter out of range": ("- conclusion chapter: ²\n", "1. 提言 | judgment | 入れる", figure),
        }
        path = os.path.join(self.tmp, "outline.md")
        for name, (extra, chapters, figures) in cases.items():
            with self.subTest(name):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(OUTLINE % (extra, chapters, figures))
                rc, out = run("approve", path)
                self.assertEqual(rc, 1, out)
                self.assertEqual(ids(out, "fail"), {"outline"})

    def test_inform_needs_no_conclusion(self):
        rc, out = run("approve", self.outline("outline-inform.md", approve=False))
        self.assertEqual(rc, 0, out)

    def test_figures_none_with_a_reason_is_accepted(self):
        path = self.write("outline.md", OUTLINE % ("- figures: none (メールで返す短い回答)\n",
                                                   "1. 提言 | judgment | 入れる", ""))
        rc, out = run("approve", path)
        self.assertEqual(rc, 0, out)

    def test_unapproved_outline_fails_check(self):
        rc, out = self.check("doc-pass.md", self.outline("outline-consult.md", approve=False))
        self.assertEqual(rc, 1)
        self.assertIn("approval", ids(out, "fail"))

    def test_argument_edits_after_approval_fail_check(self):
        edits = {
            "a chapter claim": ("40 名の会社で", "50 名の会社で"),
            "a chapter role": ("資料が示していること | analysis", "資料が示していること | context"),
            "the conclusion": ("- conclusion: 共有の保管庫", "- conclusion: 個人の保管庫"),
            "the reader": ("- reader: 総務部長", "- reader: 社長"),
            "a chapter added": ("## Figures", "4. 費用 | analysis | 年 20 万円で収まる\n\n## Figures"),
        }
        for name, (old, new) in edits.items():
            with self.subTest(name):
                path = self.outline("outline-consult.md")
                self.edit(path, old, new)
                rc, out = self.check("doc-pass.md", path)
                self.assertIn("approval", ids(out, "fail"))

    def test_other_edits_after_approval_keep_it(self):
        edits = {
            "a heading's wording": ("3. 提言 |", "3. ご提案 |"),
            "a figure replaced": ("- img/now.png | chapter 1 |", "- img/now-v2.png | chapter 1 |"),
            "a clipping added": ("## Changes after approval", "- parts/clip-cost.html | chapter 3 | 費用の表\n\n"
                                                               "## Changes after approval"),
            "a change noted": ("## Changes after approval\n", "## Changes after approval\n\n- 図を差し替えた\n"),
            "the conclusion anchor": ("- conclusion anchor: 経理チームから入れる", "- conclusion anchor: 経理チーム"),
        }
        for name, (old, new) in edits.items():
            with self.subTest(name):
                path = self.outline("outline-consult.md")
                self.edit(path, old, new)
                rc, out = self.check("doc-pass.md", path)
                self.assertNotIn("approval", ids(out, "fail"), out)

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
        self.assertIn("report figures: 2", out)  # one Markdown image, one include line found by its reference
        self.assertIn("report conclusion-first-chapter: 3", out)
        self.assertIn("report changes-after-approval: 0", out)
        self.assertNotIn("figure-list", ids(out, "report"))

    def test_zero_figures_fails(self):
        rc, out = self.check("doc-zero-figures.md", self.outline("outline-consult.md"))
        self.assertEqual(rc, 1)
        self.assertEqual(ids(out, "fail"), {"figures-zero"})
        self.assertIn("figure-list", ids(out, "report"))

    def test_approved_figures_none_exempts_zero_figures(self):
        path = self.outline("outline-consult.md", approve=False)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"## Figures.*?(?=## Changes)", "", text, flags=re.S)
        self.write("outline-consult.md", text.replace("- playbook: none", "- playbook: none\n"
                                                      "- figures: none (メールで返す短い回答)"))
        rc, out = self.check("doc-zero-figures.md", path)
        self.assertEqual(rc, 1, out)  # not approved yet: the exemption does not apply
        self.assertEqual(ids(out, "fail"), {"approval", "figures-zero"})
        run("approve", path, "--date", "2026-12-10")
        rc, out = self.check("doc-zero-figures.md", path)
        self.assertEqual(rc, 0, out)

    def test_lead_blockquote_is_not_a_clipping(self):
        rc, out = self.check("doc-lead-blockquote-only.md", self.outline("outline-inform.md"))
        self.assertIn("figures-zero", ids(out, "fail"))

    def test_standard_embeds_count_when_listed_figures_are_not_found(self):
        rc, out = self.check("doc-standard-embeds.md", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("report figures: 2", out)  # one mermaid block, one <figure> holding an <svg>
        self.assertIn("figure-list", ids(out, "report"))

    def test_conclusion_position_is_only_reported(self):
        for doc, first in (("doc-conclusion-top.md", "0"), ("doc-no-anchor.md", None)):
            with self.subTest(doc):
                rc, out = self.check(doc, self.outline("outline-consult.md"))
                self.assertEqual(rc, 0, out)
                self.assertIn("conclusion-chapter", ids(out, "report"))
                if first:
                    self.assertIn("report conclusion-first-chapter: %s" % first, out)

    def test_inform_shape_has_no_conclusion_check(self):
        rc, out = self.check("doc-standard-embeds.md", self.outline("outline-inform.md"))
        self.assertNotIn("conclusion-chapter", ids(out, "report"))
        self.assertNotIn("conclusion-first-chapter", ids(out, "report"))

    def test_chapter_added_after_approval_fails(self):
        rc, out = self.check("doc-chapters-drift.md", self.outline("outline-consult.md"))
        self.assertEqual(ids(out, "fail"), {"chapters"})

    def test_chapters_in_another_order_fail(self):
        with open(os.path.join(FIX, "doc-pass.md"), encoding="utf-8") as f:
            text = f.read()
        text = text.replace("## 1. ご相談と現状", "## X").replace("## 2. 資料が示していること", "## 1. ご相談と現状")
        doc = self.write("doc.md", text.replace("## X", "## 2. 資料が示していること"))
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertEqual(rc, 1)
        self.assertEqual(ids(out, "fail"), {"chapters"})

    def test_heading_wording_is_only_reported(self):
        with open(os.path.join(FIX, "doc-pass.md"), encoding="utf-8") as f:
            doc = self.write("doc.md", f.read().replace("## 3. 提言", "## 3. ご提案"))
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("chapter-wording", ids(out, "report"))

    def test_numbering_and_width_do_not_count_as_wording(self):
        path = self.outline("outline-consult.md")
        self.edit(path, "1. ご相談と現状 |", "1. 第１章　ご相談と現状 |")
        rc, out = self.check("doc-pass.md", path)
        self.assertNotIn("chapter-wording", ids(out, "report"))

    def test_heading_that_starts_with_a_number_keeps_it(self):
        path = self.write("outline.md", "- type: research-report\n- shape: inform\n- question: 何があるか\n"
                          "- reader: 総務部\n- after reading: 読む\n- scope: 社内\n- playbook: none\n\n"
                          "## Chapters\n\n1. 3 つの選択肢 | information | 選択肢は 3 つある\n\n"
                          "## Figures\n\n- a.png | chapter 1 | 選択肢\n")
        run("approve", path, "--date", "2026-12-10")
        doc = self.write("doc.md", "# 題\n\n## 1. 3 つの選択肢\n\n![図](a.png)\n")
        rc, out = run("check", doc, "--outline", path)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("chapter-wording", ids(out, "report"))

    def test_headings_inside_a_comment_are_not_chapters(self):
        with open(os.path.join(FIX, "doc-pass.md"), encoding="utf-8") as f:
            text = f.read()
        doc = self.write("doc.md", text.replace("## 2. 資料が示していること",
                                                "<!--\n## 書き手のメモの章\n\n消した段落\n-->\n\n## 2. 資料が示していること"))
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("report headings: H2 3 / H3 0", out)

    def test_commented_out_images_are_not_figures(self):
        with open(os.path.join(FIX, "doc-zero-figures.md"), encoding="utf-8") as f:
            text = f.read()
        for name, hidden in (("a planned image", "<!-- ![旧](img/now.png) -->"),
                             ("an unplanned image", "<!--\n![旧の図](old.png)\n-->")):
            with self.subTest(name):
                doc = self.write("doc.md", text.replace("## 2. 資料", hidden + "\n\n## 2. 資料"))
                rc, out = self.check(doc, self.outline("outline-consult.md"))
                self.assertIn("figures-zero", ids(out, "fail"))

    def test_a_comment_marker_inside_a_code_block_hides_nothing(self):
        with open(os.path.join(FIX, "doc-pass.md"), encoding="utf-8") as f:
            text = f.read()
        doc = self.write("doc.md", text.replace("## 2. 資料が示していること",
                                                "```html\n<!--\n```\n\n## 2. 資料が示していること")
                         .replace("## 3. 提言", "<!-- 書き手のメモ -->\n\n## 3. 提言"))
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertEqual(rc, 0, out)
        self.assertIn("report headings: H2 3 / H3 0", out)

    def test_examples_inside_code_blocks_are_not_figures(self):
        with open(os.path.join(FIX, "doc-zero-figures.md"), encoding="utf-8") as f:
            text = f.read()
        for name, example in (("a planned image", "```markdown\n![例](img/now.png)\n```"),
                              ("a mermaid block", "````markdown\n```mermaid\nflowchart LR\n  A --> B\n```\n````")):
            with self.subTest(name):
                doc = self.write("doc.md", text.replace("## 2. 資料", example + "\n\n## 2. 資料"))
                rc, out = self.check(doc, self.outline("outline-consult.md"))
                self.assertIn("figures-zero", ids(out, "fail"))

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
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n```markdown\n### 例\n\n逆の推奨をする例文です。\n```\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertNotIn("### 例", out)
        self.assertNotIn("逆の推奨をする例文です。", out)

    def test_comment_and_code_example_stay_out_of_the_skeleton(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n<!--\n書き手だけが読むメモです。\n-->\n\n本文の主張です。\n\n"
                         "````markdown\n```\n## 偽の章\n![例の画像](x.png)\n````\n\n```mermaid\nflowchart LR\n  A --> B\n```\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertIn("本文の主張です。", out)
        self.assertNotIn("書き手だけが読むメモです。", out)
        self.assertNotIn("偽の章", out)  # a shorter fence inside a longer one does not close it
        self.assertNotIn("例の画像", out)
        self.assertIn("[figure: Mermaid diagram]", out)

    def test_subsection_inside_a_comment_stays_out_of_the_skeleton(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n<!--\n### 隠した節\n\n隠した段落です。\n-->\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertNotIn("隠した節", out)
        self.assertNotIn("隠した段落です。", out)

    def test_a_mermaid_example_inside_a_code_block_is_not_shown_as_a_figure(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n````markdown\n```mermaid\nflowchart LR\n```\n````\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertNotIn("Mermaid", out)

    def test_listed_image_is_shown_once(self):
        rc, out = run("skeleton", os.path.join(FIX, "doc-pass.md"), "--outline", self.outline("outline-consult.md"))
        self.assertEqual(out.count("[figure:"), 1)
        self.assertIn("[figure: いまのパスワードの置き場と共有の流れ]", out)

    def test_full_prints_the_chosen_chapter_whole(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n<!-- 書き手のメモ -->\n\n二段落目の説明です。\n\n"
                         "## 2. 次\n\n次の主張です。\n\n次の二段落目です。\n")
        outline = self.outline("outline-inform.md")
        rc, out = run("skeleton", doc, "--outline", outline)
        self.assertNotIn("二段落目の説明です。", out)
        rc, out = run("skeleton", doc, "--outline", outline, "--full", "1")
        self.assertEqual(rc, 0)
        self.assertIn("二段落目の説明です。", out)
        self.assertNotIn("書き手のメモ", out)
        self.assertNotIn("次の二段落目です。", out)  # chapter 2 stays a skeleton

    def test_full_with_a_chapter_the_document_lacks_exits_2(self):
        rc, _ = run("skeleton", os.path.join(FIX, "doc-pass.md"), "--outline", self.outline("outline-consult.md"),
                    "--full", "9")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
