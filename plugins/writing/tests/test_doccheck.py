"""Tests for doccheck.py.

Expected results come from the design of the structural checks (which ids fail, which only report, and what the
approval covers), not from the script's output. The fixtures are small spec examples in Japanese, one rule each;
they are not stand-ins for the real before/after reports, whose regression tests are added when that material
arrives. Each test copies the outline to a temp dir and approves it there, so the fixtures never carry an
approval line. Every run gets a temp CLAUDE_PLUGIN_DATA (named like the plugin's own directory, which the script
requires) and a temp HOME, so the gap log never touches the real one.
"""
import json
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


SANDBOX = tempfile.mkdtemp()
DATA = os.path.join(SANDBOX, "writing-inline")
ENV = dict(os.environ, CLAUDE_PLUGIN_DATA=DATA, HOME=os.path.join(SANDBOX, "home"))
GAPS = os.path.join(DATA, "doc-flow", "gaps.jsonl")


def tearDownModule():
    shutil.rmtree(SANDBOX)


def run(*args, env=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT] + list(args), capture_output=True, text=True, env=env or ENV)
    return p.returncode, p.stdout


def ids(out, kind):
    return set(re.findall(r"^%s ([a-z-]+):" % kind, out, re.M))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        shutil.rmtree(DATA, ignore_errors=True)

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
           "- guide: none\n%s\n## Chapters\n\n%s\n%s")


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

    def test_size_short_is_the_only_size(self):
        placeholder = "<short: about two pages or less, and the type's reference has a Short documents section>"
        for value, ok in (("short", True), ("long", False), ("", False), (placeholder, False)):
            with self.subTest(value):
                path = self.outline("outline-consult.md", approve=False)
                self.edit(path, "- guide: none", "- guide: none\n- size: %s" % value)
                rc, out = run("approve", path)
                self.assertEqual(rc, 0 if ok else 1, out)
                if not ok:
                    self.assertIn("size", out)

    def test_size_short_needs_a_conclusion_anchor(self):
        path = self.outline("outline-consult.md", approve=False)
        self.edit(path, "- conclusion anchor: 経理チームから入れる\n", "- size: short\n")
        rc, out = run("approve", path)
        self.assertEqual(rc, 1, out)
        self.assertIn("conclusion anchor", out)

    def test_an_outline_without_size_keeps_the_approval_of_earlier_versions(self):
        # recorded by writing 0.8.0's approve on outline-consult.md, before size existed
        path = self.outline("outline-consult.md", approve=False)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\napproved: 2026-12-10 525006742e48\n")
        rc, out = self.check("doc-pass.md", path)
        self.assertNotIn("approval", ids(out, "fail"), out)

    def test_adding_or_removing_size_after_approval_needs_the_gate(self):
        path = self.outline("outline-consult.md")
        self.edit(path, "- guide: none", "- guide: none\n- size: short")
        _, out = self.check("doc-pass.md", path)
        self.assertIn("approval", ids(out, "fail"))
        rc, _ = run("approve", path)
        self.assertEqual(rc, 0)
        self.edit(path, "- guide: none\n- size: short", "- guide: none")
        _, out = self.check("doc-pass.md", path)
        self.assertIn("approval", ids(out, "fail"))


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
        self.write("outline-consult.md", text.replace("- guide: none", "- guide: none\n"
                                                      "- figures: none (メールで返す短い回答)"))
        rc, out = self.check("doc-zero-figures.md", path)
        self.assertEqual(rc, 1, out)  # not approved yet: the exemption does not apply
        self.assertEqual(ids(out, "fail"), {"approval", "figures-zero"})
        run("approve", path, "--date", "2026-12-10")
        rc, out = self.check("doc-zero-figures.md", path)
        self.assertEqual(rc, 0, out)

    def test_approved_figures_none_exempts_an_inform_outline(self):
        # the same document fails figures-zero without the line (test_lead_blockquote_is_not_a_clipping)
        path = self.outline("outline-inform.md", approve=False)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"## Figures.*?(?=## Applied)", "", text, flags=re.S)
        self.write("outline-inform.md", text.replace(
            "- guide: none", "- guide: none\n- figures: none (a short note read as text)"))
        run("approve", path, "--date", "2026-12-14")
        rc, out = self.check("doc-lead-blockquote-only.md", path)
        self.assertEqual(rc, 0, out)
        self.assertEqual(ids(out, "fail"), set())
        self.assertIn("report figures: 0", out)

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

    def test_a_body_that_states_the_conclusion_more_strongly_is_reported(self):
        # the outline says "try it first in one team, it seems"; the body says "everyone, now, it will surely work"
        rc, out = self.check("doc-conclusion-stronger.md", self.outline("outline-hedged.md"))
        self.assertEqual(rc, 0, out)  # a report, not a failure
        line = re.search(r"^report conclusion-strength: (.*)$", out, re.M)
        self.assertIsNotNone(line, out)
        for word in ("必ず", "すぐに", "全社"):
            self.assertIn(word, line.group(1))
        self.assertIn("no hedge", line.group(1))

    def test_a_body_that_keeps_the_outlines_conditions_reports_nothing(self):
        for doc, outline in (("doc-conclusion-faithful.md", "outline-hedged.md"), ("doc-pass.md", "outline-consult.md"),
                             ("doc-conclusion-top.md", "outline-consult.md")):
            with self.subTest(doc):
                rc, out = self.check(doc, self.outline(outline))
                self.assertEqual(rc, 0, out)
                self.assertNotIn("conclusion-strength", ids(out, "report"))

    def english_outline(self, conclusion):
        outline = self.write("outline-en.md", "\n".join([
            "- type: research-report", "- shape: consult", "- question: How should the team share passwords?",
            "- reader: the office manager", "- after reading: put it to the director", "- scope: the office's own systems",
            "- conclusion: " + conclusion,
            "- would change if: the trial team still shares passwords in spreadsheets", "- conclusion anchor: shared vault",
            "- figures: none (a two-paragraph note)", "- guide: none", "", "## Chapters", "",
            "1. Recommendation | judgment | one team tries a shared vault first", ""]))
        self.assertEqual(run("approve", outline)[0], 0)
        return outline

    def strength(self, outline, chapter):
        doc = self.write("doc-en.md", "# Passwords\n\n## %s\n" % chapter)
        rc, out = self.check(doc, outline)
        self.assertEqual(rc, 0, out)
        m = re.search(r"^report conclusion-strength: (.*)$", out, re.M)
        return m.group(1) if m else ""

    def test_the_strength_report_reads_the_conclusion_the_reader_reads(self):
        hedged = self.english_outline("a shared vault is likely to cut password sharing if one team tries it first")
        # a code example quoting the hedged sentence is not the conclusion: the paragraph after it is
        said = self.strength(hedged, "Recommendation\n\n```\nA shared vault is likely to cut sharing if one team tries it first.\n```\n\n"
                                     "A shared vault will always stop leaks.")
        self.assertIn("always", said)
        # a soft line break inside the anchor is the same paragraph to the reader
        said = self.strength(hedged, "Recommendation\n\nA shared\nvault will always stop leaks.")
        self.assertIn("always", said)
        # the anchor only in the heading: nothing in the body to compare, and the report says so
        said = self.strength(hedged, "A shared vault first\n\nIt is likely to help if one team tries it first.")
        self.assertIn("not compared", said)
        self.assertNotIn("no hedge", said)
        # the same word in capitals is not a new word
        strong = self.english_outline("every team must move to a shared vault")
        self.assertEqual(self.strength(strong, "Recommendation\n\nEvery team MUST move to a shared vault."), "")

    def test_english_hedges_and_certainty_words_are_read_too(self):
        outline = self.english_outline("a shared vault is likely to cut password sharing if one team tries it first")
        bodies = (("A shared vault is likely to cut sharing if one team tries it first.", False),
                  ("A shared vault will always stop leaks, and every team must move to it now.", True))
        # the anchor in the chapter heading too: the paragraph under it is still the one compared
        for heading in ("Recommendation", "A shared vault first"):
            for body, reported in bodies:
                with self.subTest(heading=heading, reported=reported):
                    doc = self.write("doc-en.md", "# Passwords\n\n## %s\n\n%s\n" % (heading, body))
                    rc, out = self.check(doc, outline)
                    self.assertEqual(rc, 0, out)
                    self.assertEqual("conclusion-strength" in ids(out, "report"), reported, out)
                    if reported:
                        line = re.search(r"^report conclusion-strength: (.*)$", out, re.M).group(1)
                        for word in ("always", "must", "no hedge"):
                            self.assertIn(word, line)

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
                          "- reader: 総務部\n- after reading: 読む\n- scope: 社内\n- guide: none\n\n"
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

    def test_table_without_outer_pipes_is_a_table_not_prose(self):
        # GFM tables may leave out the leading and trailing '|'; the same table must count the same either way
        piped = "| 項目 | 推奨 |\n|---|---|\n| 保管庫 | 共有にする |\n"
        bare = "項目 | 推奨\n---|---\n保管庫 | 共有にする\n"
        outs = {}
        for name, table in (("piped", piped), ("bare", bare)):
            doc = self.write("doc-%s.md" % name, "# 題\n\n## 1. 確認したいこと\n\n本文の主張です。\n\n%s\n![図](a.png)\n" % table)
            rc, out = run("check", doc, "--outline", self.outline("outline-inform.md"))
            outs[name] = out
            self.assertIn("report tables: 1", out, name)
        prose = {n: re.search(r"^report prose-chars: (\d+)$", o, re.M).group(1) for n, o in outs.items()}
        self.assertEqual(prose["piped"], prose["bare"])
        self.assertEqual(prose["piped"], str(len("本文の主張です。")))

    def test_a_row_without_pipes_inside_a_table_is_not_prose(self):
        # GFM keeps a table going to the next blank line, so a data row with no '|' is still a row
        doc = self.write("doc.md", "# 題\n\n## 1. 確認したいこと\n\n本文の主張です。\n\n| 操作 | 担当 |\n|---|---|\n"
                         "| 申請 | 総務部 |\n承認\n\n![図](a.png)\n")
        rc, out = run("check", doc, "--outline", self.outline("outline-inform.md"))
        self.assertIn("report prose-chars: %d" % len("本文の主張です。"), out)

    def test_missing_file_exits_2(self):
        rc, _ = run("check", os.path.join(FIX, "no-such.md"), "--outline", os.path.join(FIX, "outline-consult.md"))
        self.assertEqual(rc, 2)


class Figures(Base):
    """A planned figure counts when the document shows it, not when its name is only mentioned."""

    def figure_outline(self, ref, kind="Figures"):
        path = self.write("outline.md", OUTLINE % ("", "1. 提言 | judgment | 入れる",
                                                   "\n## %s\n\n- %s | chapter 1 | 役割の分担\n" % (kind, ref)))
        rc, out = run("approve", path)
        self.assertEqual(rc, 0, out)
        return path

    def check_body(self, body, ref="images/role-split.png", kind="Figures"):
        return self.check(self.write("doc.md", "# 題\n\n## 1. 提言\n\n入れる。\n\n%s\n" % body),
                          self.figure_outline(ref, kind))

    def test_a_name_in_plain_text_is_not_a_figure(self):
        self.assertEqual(ids(self.check_body("> 予定: images/role.drawio", "images/role.drawio")[1], "fail"),
                         {"figures-zero"})
        for body in ("[planned figure, not made: images/role-split.png]", "図は images/role-split.png に置く予定です。",
                     "`![役割](images/role-split.png)` と書く予定です。", "[役割の図](images/role-split.png)",
                     '<a href="images/role-split.png">役割の図</a>', "> 予定: images/role-split.png"):
            with self.subTest(body):
                rc, out = self.check_body(body)
                self.assertEqual(rc, 1, out)
                self.assertEqual(ids(out, "fail"), {"figures-zero"})
                self.assertIn("figure-list", ids(out, "report"))
                self.assertIn("report figures: 0", out)

    def test_a_caption_in_plain_text_with_no_figure_is_not_a_figure(self):
        rc, out = self.check_body("[planned figure, not made: 役割の分担]", ref="役割の分担")
        self.assertEqual(ids(out, "fail"), {"figures-zero"}, out)

    def test_a_name_next_to_another_figure_is_not_that_figure(self):
        rc, out = self.check_body("![別の図](images/other.png)\n\n[planned figure, not made: images/role-split.png]")
        self.assertEqual(rc, 0, out)  # the document does show a figure
        self.assertIn("figure-list", ids(out, "report"))

    def test_every_way_to_embed_a_planned_figure_counts(self):
        path, url = "images/role-split.png", "https://example.com/deck/player?slide=4"
        cases = (
            (path, "![役割](images/role-split.png)"),
            (path, '![役割](images/role-split.png "役割の分担")'),
            ("images/role (1).png", "![役割](<images/role (1).png>)"),
            (path, "[![役割](images/role-split.png)](https://example.com/)"),
            (path, "![役割][split]\n\n[split]: images/role-split.png"),
            (path, "![役割][split]\n\n[split]: <images/role-split.png>"),
            (path, '<img alt="役割" src="images/role-split.png">'),
            (path, '<img alt="総務 > 各部" src="images/role-split.png">'),
            (path, "![役割 [図 [1]] 案](images/role-split.png)"),
            (path, '{{< figure\n  src="images/role-split.png"\n>}}'),
            (path, '{{ figure(src="images/role-split.png") }}'),
            ("images/役割.png", "![役割](images/%E5%BD%B9%E5%89%B2.png)"),
            (path, '<figure>\n<img\n  src="images/role-split.png">\n</figure>'),
            (path, '<picture><source srcset="images/role-split.png"></picture>'),
            ("parts/role.html", "<!-- html: parts/role.html -->"),
            (path, "![[images/role-split.png]]"),
            (path, '{{< figure src="images/role-split.png" >}}'),
            (url, '<iframe src="%s"></iframe>' % url),
            (url, url),  # a URL alone on its line, which article platforms turn into an embed
            ("abc123", "@[speakerdeck](abc123)"),
            ("役割の分担", "![役割の分担](images/role-split.png)"),
            ("役割の分担", "![役割](images/role-split.png)\n\n図1：役割の分担"),
            ("役割の分担", "<figure>\n<svg></svg>\n<figcaption>図1 役割の分担</figcaption>\n</figure>"),
            ("役割の分担", "```mermaid\nflowchart LR\n  A --> B\n```\n\n図1：役割の分担"),
            ("役割の分担", '<iframe src="%s"></iframe>\n\n役割の分担（4 枚目）' % url),
            ("費用は 1.25", "![費用](images/cost.png)\n\n図1：費用は 1.25 倍"),
            ("役割の分担", "> 総務が決め、各部が使う。\n\n役割の分担（社内規程より）"),
        )
        for ref, body in cases:
            with self.subTest(body):
                rc, out = self.check_body(body, ref, "Clippings")
                self.assertEqual(rc, 0, out)
                self.assertNotIn("figure-list", ids(out, "report"))
                self.assertRegex(out, r"(?m)^report figures: 1$")

    def test_a_caption_counts_next_to_every_way_to_embed(self):
        for embed in ("![役割][split]", "![split]", "![[images/role.png]]", '{{< figure src="images/role.png" >}}',
                      '{{< figure\n  src="images/role.png"\n>}}', "{% image images/role.png %}", "@[speakerdeck](abc123)", "https://example.com/deck",
                      '<picture><source srcset="images/role.png"></picture>'):
            with self.subTest(embed):
                rc, out = self.check_body(embed + "\n\n図1：役割の分担\n\n[split]: images/role.png", "役割の分担")
                self.assertEqual(rc, 0, out)
                self.assertNotIn("figure-list", ids(out, "report"))
        for mention in ("![役割][undefined]", "`![[images/role.png]]`", "[split]"):
            with self.subTest(mention):
                _, out = self.check_body(mention + "\n\n図1：役割の分担\n\n[split]: images/role.png", "役割の分担")
                self.assertEqual(ids(out, "fail"), {"figures-zero"}, out)

    def test_an_image_whose_local_file_is_missing_is_reported_and_still_counts(self):
        # the build may put the file in place, so a missing one is a line to look at, not a failure
        rc, out = self.check_body("![役割](images/role-split.png)")
        self.assertEqual(rc, 0, out)
        self.assertEqual(re.findall(r"(?m)^report figure-file: '([^']+)'", out), ["images/role-split.png"])
        os.mkdir(os.path.join(self.tmp, "images"))
        self.write("images/role split.png", "x")
        for body in ("![役割](images/role%20split.png)", "![役割](images/role%20split.png =250x)",
                     "![役割 [図](1) 案](images/role%20split.png)", "![役割](images/role%20split\\.png)", '![役割](<images/role split.png> "題")',
                     '<img src="images/role split.png">', "![役割][split]\n\n[split]: <images/role split.png>"):
            with self.subTest(body):
                _, out = self.check_body(body)
                self.assertNotIn("figure-file", ids(out, "report"))

    def test_an_image_left_open_does_not_stall_the_check(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 提言\n\n![役割](%s\n" % ("<x>" * 40))
        cmd = [sys.executable, SCRIPT, "check", doc, "--outline", self.figure_outline("images/role-split.png")]
        self.assertEqual(subprocess.run(cmd, capture_output=True, timeout=20).returncode, 1)

    def test_embeds_that_name_no_local_file_get_no_missing_file_report(self):
        for body in ("![役割](https://example.com/role.png)", "![役割](/images/role.png)", "![役割](data:image/png;base64,AAAA)",
                     "<!-- html: parts/role.html -->", '<iframe src="https://example.com/"></iframe>',
                     "```mermaid\nflowchart LR\n```", "<svg></svg>"):
            with self.subTest(body):
                _, out = self.check_body(body)
                self.assertNotIn("figure-file", ids(out, "report"))


class Trial(Base):
    """`trial:` marks an outline nobody approved. It shows in every command's output and never counts as a yes."""

    def trial(self, line="- trial: trying the flow on a sample post", name="outline-consult.md", approve=False):
        path = self.outline(name, approve=approve)
        self.edit(path, "- guide: none", "- guide: none\n" + line)
        return path

    def test_approve_refuses_a_trial_and_leaves_the_outline_as_it_is(self):
        for line in ("- trial: trying the flow", "- trial:", "trial: trying the flow", "- Trial： trying the flow",
                     "- **trial**: trying the flow", "-trial: trying the flow", "+ trial: trying the flow",
                     "- `trial`: trying the flow", "- trial run: trying the flow"):
            with self.subTest(line):
                path = self.trial(line)
                with open(path, encoding="utf-8") as f:
                    before = f.read()
                rc, out = run("approve", path)
                self.assertEqual(rc, 1, out)
                self.assertEqual(ids(out, "fail"), {"approval"})
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(f.read(), before)

    def test_a_trial_line_in_any_section_counts(self):
        path = self.outline("outline-consult.md")
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n## Applied from the guide\n\n- trial: trying the flow\n")
        _, out = self.check("doc-pass.md", path)
        self.assertEqual(ids(out, "fail"), {"approval"}, out)
        rc, out = run("approve", path)
        self.assertEqual(rc, 1, out)

    def test_a_trial_fails_the_approval_and_the_rest_is_still_checked(self):
        rc, out = self.check("doc-pass.md", self.trial())
        self.assertEqual(rc, 1, out)
        self.assertEqual(ids(out, "fail"), {"approval"})
        self.assertRegex(out, r"(?m)^fail approval: unapproved trial")
        self.assertIn("report figures: 2", out)

    def test_an_approval_line_does_not_turn_a_trial_into_an_approval(self):
        rc, out = self.check("doc-pass.md", self.trial(approve=True))
        self.assertEqual(rc, 1, out)
        self.assertRegex(out, r"(?m)^fail approval: unapproved trial")

    def test_a_trial_does_not_exempt_a_document_without_figures(self):
        path = self.trial()
        with open(path, encoding="utf-8") as f:
            text = re.sub(r"## Figures.*?(?=## Changes)", "", f.read(), flags=re.S)
        self.write("outline-consult.md", text.replace("- guide: none", "- guide: none\n- figures: none (短い回答)"))
        rc, out = self.check("doc-zero-figures.md", path)
        self.assertEqual(ids(out, "fail"), {"approval", "figures-zero"})

    def test_the_skeleton_says_it_is_a_trial(self):
        doc = os.path.join(FIX, "doc-pass.md")
        rc, out = run("skeleton", doc, "--outline", self.trial())
        self.assertEqual(rc, 0, out)
        self.assertIn("Unapproved trial", out)
        _, out = run("skeleton", doc, "--outline", self.outline("outline-consult.md"))
        self.assertNotIn("Unapproved trial", out)


class Elements(Base):
    """Report lines for the rules of references/elements.md that can be counted: figure and table numbers, open-item
    markers, heading levels. They only report; a document that trips them still passes."""

    REPORT = ("# 社内のパスワード管理について\n\n総務部からいただいたご相談に、集めた資料からお答えします。\n\n"
              "## 1. ご相談と現状\n\n%s\n\n## 2. 資料が示していること\n\n%s\n\n## 3. 提言\n\n%s\n")

    def report(self, ch1, ch2="同じ規模の会社では、漏えいの多くが使い回しと共有から始まっています。\n\n"
                              "<!-- html: parts/clip-causes.html -->",
               ch3="共有の保管庫を持つツールを、経理チームから入れることをお勧めします。"):
        doc = self.write("report.md", self.REPORT % (ch1, ch2, ch3))
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertEqual(rc, 0, out)  # report lines never fail the check
        return out

    def test_a_number_referred_to_with_no_caption_is_reported(self):
        out = self.report("社員 40 名で、パスワードは表計算のファイルで共有しています（図1）。部署ごとの内訳は表2 のとおりです。\n\n"
                          "![いまのパスワードの置き場](img/now.png)\n\n図1：いまのパスワードの置き場")
        self.assertEqual(re.findall(r"(?m)^report xref-undefined: (\S+)", out), ["表2"])

    def test_a_number_given_by_two_captions_is_reported(self):
        out = self.report("いまの置き場は図1 のとおりです。\n\n![いまのパスワードの置き場](img/now.png)\n\n"
                          "図1：いまのパスワードの置き場\n\n共有の流れも見ておきます。\n\n![共有の流れ](img/flow.png)\n\n"
                          "図1：共有の流れ")
        self.assertEqual(re.findall(r"(?m)^report xref-duplicate: (\S+)", out), ["図1"])

    def test_captioned_numbers_that_are_referred_to_report_nothing(self):
        # caption lines below an image and above a table, and a figcaption
        out = self.report("置き場は図1、使っている人の数は表1 にまとめました。\n\n"
                          "![いまのパスワードの置き場](img/now.png)\n\n図1: いまのパスワードの置き場\n\n"
                          "表1: 部署ごとの利用者\n\n| 部署 | 人数 |\n|---|---|\n| 経理 | 6 |\n| 営業 | 18 |",
                          ch2="漏えいの原因の内訳は図2 のとおりです。\n\n<figure><img src=\"img/causes.png\">"
                              "<figcaption>図2 漏えいの原因の内訳</figcaption></figure>")
        self.assertFalse({"xref-undefined", "xref-duplicate"} & ids(out, "report"), out)

    def test_words_that_contain_the_label_character_are_not_numbers(self):
        out = self.report("代表1名と、地図1枚ぶんの拠点の情報を、表計算のファイルで共有しています。\n\n"
                          "![いまのパスワードの置き場](img/now.png)")
        self.assertNotIn("xref-undefined", ids(out, "report"))

    def test_a_caption_next_to_a_mermaid_block_or_an_include_line_is_a_caption(self):
        out = self.report("共有の流れは図1、原因の内訳は図2 のとおりです。\n\n![いまのパスワードの置き場](img/now.png)\n\n"
                          "```mermaid\nflowchart LR\n  総務 --> 営業\n```\n\n図1：共有の流れ",
                          ch2="漏えいの原因です。\n\n<!-- html: parts/clip-causes.html -->\n\n図2：漏えいの原因の内訳")
        self.assertFalse({"xref-undefined", "xref-duplicate"} & ids(out, "report"), out)

    def test_a_caption_with_a_bold_label_is_a_caption(self):
        out = self.report("いまの置き場は図1 のとおりです。\n\n![いまのパスワードの置き場](img/now.png)\n\n**図1**：いまの置き場",
                          ch2="Figure 2 shows the causes.\n\n![causes](img/causes.png)\n\n__Figure 2__: Causes of leaks")
        self.assertFalse({"xref-undefined", "xref-duplicate"} & ids(out, "report"), out)

    def test_a_number_only_in_alt_text_is_not_a_caption(self):
        # alt text is not seen on a rendered or printed page, so the reader has no Figure 1 to look at
        out = self.report("いまの置き場は図1 のとおりです。\n\n![図1 いまのパスワードの置き場](img/now.png)")
        self.assertEqual(re.findall(r"(?m)^report xref-undefined: (\S+)", out), ["図1"])

    def test_a_caption_whose_title_starts_with_a_counter_word_is_a_caption(self):
        out = self.report("部署ごとの人数は図1、件数の推移は表1 のとおりです。\n\n![人数](img/now.png)\n\n"
                          "図1：人数の内訳\n\n表1：件数の推移\n\n| 月 | 件数 |\n|---|---|\n| 10 月 | 12 |",
                          ch2="構成は図2 のとおりです。\n\n<figure><img src=\"img/prod.png\">"
                              "<figcaption>図2 本番環境の構成</figcaption></figure>")
        self.assertFalse({"xref-undefined", "xref-duplicate"} & ids(out, "report"), out)

    def test_a_sentence_that_starts_with_the_label_is_a_reference(self):
        out = self.report("Passwords sit in one shared spreadsheet.\n\nFigure 1 shows who opens the file.\n\n"
                          "![Who opens the file](img/now.png)\n\nFigure 1: Who opens the file\n\n"
                          "図1 は、開く人の内訳です。")
        self.assertFalse({"xref-undefined", "xref-duplicate"} & ids(out, "report"), out)

    def test_a_count_after_the_label_is_not_a_number(self):
        out = self.report("照合で残った表 0 件、確認した表 83 行、作り直した図 3 つ、差し替えが要る図 4 以上を、"
                          "表計算のファイルにまとめています。\n\n![いまのパスワードの置き場](img/now.png)")
        self.assertNotIn("xref-undefined", ids(out, "report"))

    def test_a_word_that_starts_with_a_counter_is_not_a_count(self):
        out = self.report("図1 人員の配置を示します。表2 回答の内訳です。差し替えは図 2 枚目と表 3 件です。\n\n"
                          "![いまのパスワードの置き場](img/now.png)")
        self.assertEqual(len(re.findall(r"(?m)^report xref-undefined: ", out)), 2, out)

    def test_english_labels_are_read_the_same_way(self):
        out = self.report("Passwords sit in a shared spreadsheet (Fig. 1); Figure 3 shows who opens it.\n\n"
                          "![Where passwords are kept](img/now.png)\n\nFigure 1: Where passwords are kept")
        self.assertEqual(re.findall(r"(?m)^report xref-undefined: (\S+ \S+)", out), ["Figure 3"])

    def test_open_item_markers_are_reported(self):
        out = self.report("社員 40 名で、パスワードは表計算のファイルで共有しています。[TODO: 部署ごとの人数]\n\n"
                          "![いまのパスワードの置き場](img/now.png)",
                          ch3="共有の保管庫を持つツールを、経理チームから入れることをお勧めします。費用は要確認。")
        self.assertEqual(len(re.findall(r"(?m)^report open-items: ", out)), 2, out)

    def test_markers_in_code_and_comments_are_not_open_items(self):
        out = self.report("社員 40 名で、パスワードは表計算のファイルで共有しています。<!-- TODO 人数を確かめる -->\n\n"
                          "![いまのパスワードの置き場](img/now.png)\n\n設定ファイルの例です。\n\n"
                          "```yaml\nvault: shared  # TODO: name\n```\n\n画面には `TODO` の欄があります。")
        self.assertNotIn("open-items", ids(out, "report"))

    def test_markers_in_code_spans_with_longer_delimiters_are_not_open_items(self):
        out = self.report("社員 40 名で、パスワードは表計算のファイルで共有しています。\n\n"
                          "![いまのパスワードの置き場](img/now.png)\n\n"
                          "画面には ``TODO`` の欄と ``a `TODO` b`` の欄があります。")
        self.assertNotIn("open-items", ids(out, "report"))

    def test_a_skipped_heading_level_is_reported(self):
        out = self.report("社員 40 名で、パスワードは表計算のファイルで共有しています。\n\n"
                          "![いまのパスワードの置き場](img/now.png)\n\n#### 経理チームの場合\n\n月末に共有が増えます。")
        self.assertEqual(len(re.findall(r"(?m)^report heading-skip: ", out)), 1, out)

    def test_a_document_without_a_title_may_start_at_h2(self):
        doc = self.write("article.md", "## 1. ご相談と現状\n\n社員 40 名です。\n\n![置き場](img/now.png)\n\n"
                                       "### 経理チームの場合\n\n月末に共有が増えます。\n\n"
                                       "## 2. 資料が示していること\n\n使い回しが多い。\n\n## 3. 提言\n\n入れます。\n")
        rc, out = self.check(doc, self.outline("outline-consult.md"))
        self.assertNotIn("heading-skip", ids(out, "report"))


class Proposal(Base):
    # an answer to the client's required table of contents: their chapters in their order, each mapped to a role
    OUTLINE = ("# Outline: 経費精算の電子化のご提案\n\n- type: proposal\n"
               "- shape: problem-target\n- question: 経費精算をどう電子化するか\n- reader: 経理部長\n"
               "- after reading: 採用する案を決める\n- scope: 本社の経費精算。給与計算は含めない\n"
               "- conclusion: クラウドの精算サービスを、まず本社の営業部で使い始める\n"
               "- would change if: 社内の承認経路が三段より深い\n- guide: none\n\n## Chapters\n\n"
               "1. 提案の概要 | judgment | まず営業部でクラウドの精算サービスを使い始める (Options compared)\n"
               "2. 現状の課題 | context | 紙の精算に二週間かかっている (Background and problem)\n"
               "3. 費用 | judgment | 月額の費用は紙の保管費より安い (Options compared)\n"
               "4. 導入の進め方 | information | 三か月で本社に広げる (How to proceed)\n\n"
               "## Figures\n\n- img/flow.png | chapter 2 | いまの精算の流れ\n")
    DOC = ("# 経費精算の電子化のご提案\n\n## 1. 提案の概要\n\nまず営業部で使い始めます。\n\n"
           "## 2. 現状の課題\n\n紙の精算に二週間かかっています。\n\n![いまの精算の流れ](img/flow.png)\n\n"
           "## 3. 費用\n\n| 案 | 月額 |\n|---|---|\n| クラウド | 3 万円 |\n\n## 4. 導入の進め方\n\n三か月で広げます。\n")

    def test_a_given_table_of_contents_is_checked_in_its_own_order(self):
        outline = self.write("outline.md", self.OUTLINE)
        run("approve", outline, "--date", "2026-12-12")
        rc, out = self.check(self.write("proposal.md", self.DOC), outline)
        self.assertEqual(rc, 0, out)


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
        self.assertIn("> ご相談への回答です。", out)  # the opening is given whole, its blockquote included

    def test_the_opening_is_printed_whole(self):
        # an article that opens with a one-line quote: the facts the chapters rest on come in the paragraphs after it
        opening = ("「昨日決めたことを、もう忘れています」\n\n朝の 9 時、画面にはそう出ていました。\n\n> 前日のメモの引用です。\n\n"
                   "- 決めたことは 3 つ\n- 残っていたのは 1 つ\n\n<!-- 書き手のメモ -->\n\n原因は、メモをどこにも残していないことでした。\n")
        doc = self.write("doc.md", "# 題\n\n%s\n## 1. 流れ\n\n本文の主張です。\n\n二段落目の説明です。\n" % opening)
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0, out)
        for line in opening.splitlines():
            if line and not line.startswith("<!--"):
                self.assertIn(line, out)
        self.assertNotIn("書き手のメモ", out)
        self.assertNotIn("二段落目の説明です。", out)  # the chapters stay a skeleton

    def test_a_planned_figure_named_only_in_text_is_not_listed(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 流れ\n\n本文の主張です。\n\n[planned figure, not made: img/flow.svg]\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("[figure:", out)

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

    def test_a_table_that_opens_a_chapter_is_in_the_skeleton(self):
        # a proposal's first chapter may open with the "what we want to confirm" table, before any paragraph
        doc = self.write("doc.md", "# 題\n\n## 1. 確認したいこと\n\n| 確認したいこと | 推奨 |\n|---|---|\n"
                         "| 保管庫の置き場 | 共有にする |\n\n本文の主張です。\n\n二段落目の説明です。\n\n"
                         "## 2. 次\n\n次の主張です。\n\n| 表の途中 | 値 |\n|---|---|\n| 中の行 | 1 |\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertIn("| 保管庫の置き場 | 共有にする |", out)
        self.assertIn("本文の主張です。", out)
        self.assertNotIn("二段落目の説明です。", out)
        self.assertNotIn("中の行", out)  # a table after the first paragraph stays out

    def test_a_table_that_opens_a_subsection_stays_out_of_the_skeleton(self):
        doc = self.write("doc.md", "# 題\n\n## 1. 進め方\n\n三段階で進めます。\n\n### 第一段階\n\n"
                         "| 作業 | 担当 |\n|---|---|\n| 段階の中の作業 | 情報システム部 |\n\n段階の説明です。\n\n"
                         "### 第二段階\n\n作業 | 担当\n---|---\n外枠の無い表の作業 | 総務部\n\n二段階目の説明です。\n")
        rc, out = run("skeleton", doc, "--outline", self.outline("outline-inform.md"))
        self.assertEqual(rc, 0)
        self.assertIn("段階の説明です。", out)
        self.assertNotIn("段階の中の作業", out)
        self.assertIn("二段階目の説明です。", out)
        self.assertNotIn("外枠の無い表の作業", out)

    def test_full_with_a_chapter_the_document_lacks_exits_2(self):
        rc, _ = run("skeleton", os.path.join(FIX, "doc-pass.md"), "--outline", self.outline("outline-consult.md"),
                    "--full", "9")
        self.assertEqual(rc, 2)


class FrontMatter(Base):
    DOC = '---\nstatus: draft\ntitle: "Sample title"\n---\n\nFirst intro paragraph.\n\n## Chapter one\n\nBody text.\n'
    OUTLINE = "# Outline\n\n- question: Q\n- conclusion: C\n\n## Chapter one\n- claim: Body text\n"

    def skeleton(self, text):
        rc, out = run("skeleton", self.write("doc.md", text), "--outline", self.write("outline.md", self.OUTLINE))
        self.assertEqual(rc, 0, out)
        return out

    def report(self, text):
        _, out = self.check(self.write("doc.md", text), self.write("outline.md", self.OUTLINE))
        return out

    def test_skeleton_takes_the_title_from_front_matter_and_leaves_it_out_of_the_lead(self):
        out = self.skeleton(self.DOC)
        self.assertEqual(out.splitlines()[0], "# Sample title")
        self.assertIn("First intro paragraph.", out)
        for line in ("---", "status:", "title:"):
            self.assertNotIn(line, out)

    def test_the_h1_wins_over_the_front_matter_title(self):
        out = self.skeleton(self.DOC.replace("\nFirst intro", "\n# Heading title\n\nFirst intro"))
        self.assertEqual(out.splitlines()[0], "# Heading title")
        self.assertNotIn("Sample title", out)

    def test_front_matter_without_a_title_keeps_the_h1(self):
        out = self.skeleton("---\nstatus: draft\n---\n\n# Heading title\n\nFirst intro paragraph.\n")
        self.assertEqual(out.splitlines()[0], "# Heading title")
        self.assertNotIn("status:", out)

    def test_a_japanese_title_in_front_matter_gives_the_same_skeleton_as_the_h1(self):
        with open(os.path.join(FIX, "doc-blog.md"), encoding="utf-8") as f:
            heading, body = f.read().split("\n", 1)
        title = heading[len("# "):]
        for quoted in (title, "'%s'" % title, '"%s"' % title):
            with self.subTest(quoted):
                self.assertEqual(self.skeleton("---\ntitle: %s\n---\n%s" % (quoted, body)),
                                 self.skeleton("%s\n%s" % (heading, body)))

    def test_escapes_inside_a_quoted_title_are_read(self):
        for written, title in (("'It''s ready'", "It's ready"), ('"The \\"new\\" flow"', 'The "new" flow')):
            with self.subTest(written):
                out = self.skeleton("---\ntitle: %s\n---\n" % written)
                self.assertEqual(out.splitlines()[0], "# " + title)

    def test_front_matter_with_crlf_line_endings_is_read(self):
        path = os.path.join(self.tmp, "crlf.md")
        with open(path, "wb") as f:
            f.write(self.DOC.replace("\n", "\r\n").encode("utf-8"))
        rc, out = run("skeleton", path, "--outline", self.write("outline.md", self.OUTLINE))
        self.assertEqual(out.splitlines()[0], "# Sample title", out)
        self.assertNotIn("status:", out)

    def test_a_rule_that_does_not_open_the_file_stays_body_text(self):
        out = self.skeleton("# Heading title\n\n---\ntitle: not front matter\n---\n")
        self.assertIn("title: not front matter", out)

    def test_an_opening_rule_that_is_never_closed_is_not_front_matter(self):
        out = self.skeleton("---\ntitle: Sample title\n\nFirst intro paragraph.\n")
        self.assertEqual(out.splitlines()[0], "# ")
        self.assertIn("title: Sample title", out)

    def test_check_does_not_count_front_matter_as_body_text(self):
        with_h1 = "# Sample title\n\nFirst intro paragraph.\n\n## Chapter one\n\nBody text.\n"
        for doc in (self.DOC, with_h1):
            self.assertIn("report prose-chars: 29\n", self.report(doc))

    def test_check_skips_front_matter_and_keeps_the_line_numbers_of_the_file(self):
        out = self.report("---\nstatus: TODO\n---\n\nTBD\n")
        self.assertEqual(re.findall(r"^report open-items: (.*)$", out, re.M), ["line 5: TBD"])


class BlogArticle(Base):
    # a how-to article in Japanese: inform shape, a narrator line, a note inside its section, a command block
    def test_blog_article_outline_is_approved_and_its_article_passes(self):
        rc, out = self.check("doc-blog.md", self.outline("outline-blog.md"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(ids(out, "fail"), set())
        self.assertIn("report figures: 2", out)  # two listed images; the note and the command block are not figures
        self.assertNotIn("figure-list", ids(out, "report"))
        self.assertNotIn("chapter-wording", ids(out, "report"))
        self.assertNotIn("conclusion-chapter", ids(out, "report"))  # inform has no conclusion

    def test_narrator_is_not_part_of_the_approval(self):
        path = self.outline("outline-blog.md")
        self.edit(path, "- narrator: 著者本人の名義。声の指定なし", "- narrator: チームの名義。声は writing-guide.md の Voice 節")
        rc, out = self.check("doc-blog.md", path)
        self.assertEqual(rc, 0, out)

    def test_blog_skeleton_holds_every_heading_and_the_full_chapter(self):
        rc, out = run("skeleton", os.path.join(FIX, "doc-blog.md"), "--outline", self.outline("outline-blog.md"),
                      "--full", "2")
        self.assertEqual(rc, 0, out)
        for heading in ("## 1. 始める前に", "## 2. フックを書く", "## 3. 動作を確かめる", "## 4. 片付け"):
            self.assertIn(heading, out)
        self.assertIn("Reader: Claude Code を毎日使っているエンジニア", out)
        self.assertIn("[clipping: 新しいセッションの応答（手元で試した画面）]", out)
        self.assertIn("cp read-notes.py .claude/hooks/", out)  # chapter 2 in full, command block included
        self.assertNotIn("会社のリポで試すとき", out)  # chapter 1 is not full: its note after the first paragraph stays out


class Gaps(Base):
    def gaps(self):
        if not os.path.exists(GAPS):
            return []
        with open(GAPS, encoding="utf-8") as f:
            return [json.loads(line) for line in f]

    def other_outline(self, kind="type", value="other (manual)", question="どう操作するか"):
        text = (OUTLINE % ("", "1. 提言 | judgment | 入れる", "\n## Figures\n\n- img/a.png | chapter 1 | 図\n"))
        text = text.replace("- question: どう変えるか", "- question: " + question)
        old = {"type": "- type: research-report", "shape": "- shape: consult"}[kind]
        return self.write("outline.md", text.replace(old, "- %s: %s" % (kind, value)))

    def test_every_shipped_type_and_shape_is_accepted(self):
        # the five shapes of argument-shapes.md and the five document types of references/
        for kind, values in (("type", ("research-report", "proposal", "user-guide", "blog-article", "slides")),
                             ("shape", ("consult", "compare", "problem-target", "argue", "inform"))):
            for value in values:
                with self.subTest(value):
                    rc, out = run("approve", self.other_outline(kind=kind, value=value))
                    self.assertEqual(rc, 0, out)
        for kind, value in (("type", "argument-shapes"), ("type", "examples"), ("type", "elements"),
                            ("shape", "chapter roles")):
            with self.subTest(value):
                rc, out = run("approve", self.other_outline(kind=kind, value=value))
                self.assertEqual(rc, 1, out)  # references that are not a type, sections that are not a shape
        self.assertEqual(self.gaps(), [])

    def test_known_type_and_shape_log_nothing(self):
        rc, out = run("approve", self.outline("outline-consult.md", approve=False))
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.gaps(), [])

    def test_approve_accepts_other_and_logs_one_line(self):
        rc, out = run("approve", self.other_outline(), "--date", "2026-12-12")
        self.assertEqual(rc, 0, out)
        self.assertEqual([(e["date"], e["kind"], e["name"], e["question"]) for e in self.gaps()],
                         [("2026-12-12", "type", "manual", "どう操作するか")])
        self.assertEqual(set(self.gaps()[0]), {"id", "date", "kind", "name", "question"})  # nothing else is kept

    def test_other_outline_is_checked_like_the_others(self):
        path = self.other_outline(kind="shape", value="other (timeline)")
        run("approve", path, "--date", "2026-12-12")
        doc = self.write("doc.md", "# 題\n\n## 1. 提言\n\n入れる。\n\n![図](img/a.png)\n")
        rc, out = run("check", doc, "--outline", path)
        self.assertEqual(rc, 0, out)
        self.assertEqual(ids(out, "fail"), set())

    def test_unknown_type_or_shape_without_other_fails(self):
        for kind, value in (("type", "manual"), ("shape", "timeline"), ("shape", "other ()")):
            with self.subTest(kind=kind, value=value):
                rc, out = run("approve", self.other_outline(kind=kind, value=value))
                self.assertEqual(rc, 1, out)
                self.assertEqual(ids(out, "fail"), {"outline"})
                self.assertIn("other (<name>)", out)
        self.assertEqual(self.gaps(), [])

    def test_other_names_follow_the_reference_naming_rule(self):
        # a promoted type is references/<name>.md and a promoted shape a '## <name>:' heading, so the name logged
        # is the one those use: lowercase, words joined by '-'
        run("approve", self.other_outline(kind="shape", value="other (Incident Timeline)"))
        self.assertEqual([e["name"] for e in self.gaps()], ["incident-timeline"])
        rc, out = run("approve", self.other_outline(kind="shape", value="other (時系列)"))
        self.assertEqual(rc, 1, out)
        self.assertEqual(ids(out, "fail"), {"outline"})

    def test_reapproving_the_same_document_logs_once(self):
        path = self.other_outline(value="other (Manual)")
        run("approve", path)
        run("approve", path)
        run("approve", self.other_outline(value="other ( manual )"))
        self.assertEqual(len(self.gaps()), 1)

    def test_lesson_round_trip(self):
        rc, out = run("gap", "add", "--kind", "lesson", "--scope", "proposal", "--text", "図の上に一文を置く",
                      "--date", "2026-12-01")
        self.assertEqual(rc, 0, out)
        run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "結論を先に置かない", "--date", "2026-12-02")
        run("gap", "add", "--kind", "lesson", "--scope", "proposal", "--text", "仕様は付録に残す", "--date", "2026-12-03")
        rc, out = run("gaps")
        self.assertEqual(rc, 0)
        lessons = re.findall(r"^lesson (\d+) \S+ (\S+): (.*)$", out, re.M)
        self.assertEqual(lessons, [("2", "all", "結論を先に置かない"), ("3", "proposal", "仕様は付録に残す"),
                                   ("1", "proposal", "図の上に一文を置く")])  # grouped by scope, newest first
        rc, out = run("gap", "done", "--to", "user", "--id", "1")
        self.assertEqual(rc, 0, out)
        rc, out = run("gaps")
        self.assertNotIn("図の上に一文を置く", out)
        self.assertIn("仕様は付録に残す", out)

    def test_done_by_kind_and_name_stops_counting(self):
        for q in ("一", "二"):
            run("approve", self.other_outline(question=q))
        rc, out = run("gaps")
        self.assertIn("open type manual: 2", out)
        self.assertEqual(re.findall(r"(?m)^  question \d+ \S+: (.*)$", out), ["一", "二"])
        rc, out = run("gap", "done", "--to", "public", "type", "manual")
        self.assertEqual(rc, 0, out)
        rc, out = run("gaps")
        self.assertNotIn("type manual", out)
        rc, _ = run("gap", "done", "--to", "public", "type", "manual")
        self.assertEqual(rc, 1)  # nothing open is left to mark

    def test_candidate_is_listed_at_three(self):
        for q in ("一", "二"):
            run("approve", self.other_outline(question=q))
        for text in ("表のセルは一、二項目にする", "表のセルは 一、二項目にする。"):
            run("gap", "add", "--kind", "lesson", "--scope", "proposal", "--text", text)
        rc, out = run("gaps")
        self.assertNotIn("candidate", out)
        run("approve", self.other_outline(question="三"))
        run("gap", "add", "--kind", "lesson", "--scope", "proposal", "--text", "表のセルは一、二項目にする")
        rc, out = run("gaps")
        self.assertIn("candidate type manual: 3", out)
        m = re.search(r"(?m)^candidate lesson proposal: 3 ids ([\d,]+)$", out)
        self.assertTrue(m, out)
        self.assertEqual(set(m.group(1).split(",")), set(re.findall(r"(?m)^lesson (\d+) ", out)))

    def test_done_records_the_scope_the_user_picked(self):
        run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "結論を先に置く")
        rc, out = run("gap", "done", "--id", "1")
        self.assertEqual(rc, 2, out)  # the scope is required: where it went is what makes it stop counting
        rc, out = run("gap", "done", "--to", "everyone", "--id", "1")
        self.assertEqual(rc, 2, out)
        self.assertFalse(self.gaps()[0].get("promoted"))
        rc, out = run("gap", "done", "--to", "user", "--id", "1", "--date", "2026-12-12")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.gaps()[0]["promoted"], self.gaps()[0]["promoted_to"]), ("2026-12-12", "user"))

    def test_a_candidate_promoted_before_says_where(self):
        # a type kept in the user's guide is still other (<name>) in outlines, so it is logged and counted again;
        # gaps says which scope it went to, so the next offer can skip a guide that already has it
        for q in ("一", "二", "三"):
            run("approve", self.other_outline(question=q))
        run("gap", "done", "--to", "user", "type", "manual", "--date", "2026-12-01")
        for q in ("四", "五"):
            run("approve", self.other_outline(question=q))
        rc, out = run("gaps")
        self.assertIn("open type manual: 2", out)
        self.assertNotIn("candidate", out)
        run("approve", self.other_outline(question="六"))
        rc, out = run("gaps")
        self.assertRegex(out, r"(?m)^candidate type manual: 3\n  promoted before: 2026-12-01 to user$")
        for _ in range(3):
            run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "表は比べる軸で並べる")
        rc, out = run("gaps")
        self.assertRegex(out, r"(?m)^candidate lesson all: 3 ids [\d,]+$(?!\n  promoted before)")

    def test_concurrent_writers_get_distinct_ids_and_lose_nothing(self):
        # two sessions share the data directory: every add keeps its own id, and a done running alongside the adds
        # neither drops an appended line nor marks one it was not given
        run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "最初の教訓")
        cmd = [sys.executable, "-I", SCRIPT, "gap", "add", "--kind", "lesson", "--scope", "all", "--text"]
        procs = [subprocess.Popen(cmd + ["教訓 %d" % i], env=ENV, stdout=subprocess.DEVNULL) for i in range(30)]
        procs.append(subprocess.Popen([sys.executable, "-I", SCRIPT, "gap", "done", "--to", "project", "--id", "1"], env=ENV,
                                      stdout=subprocess.DEVNULL))
        for p in procs:
            p.wait()
        entries = self.gaps()
        self.assertEqual(len(entries), 31)
        self.assertEqual(len({e["id"] for e in entries}), 31)
        self.assertEqual([e["text"] for e in entries if e.get("promoted")], ["最初の教訓"])

    def test_lessons_that_differ_by_a_symbol_are_not_counted_together(self):
        for text in ("値は x < 10 にする", "値は x<10 にする", "値は x > 10 にする"):
            run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", text)
        rc, out = run("gaps")
        self.assertNotIn("candidate", out)

    def test_element_lessons_are_counted_apart_from_all(self):
        for _ in range(3):
            run("gap", "add", "--kind", "lesson", "--scope", "elements", "--text", "表のセルは一、二項目にする")
        run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "表のセルは一、二項目にする")
        rc, out = run("gaps")
        self.assertRegex(out, r"(?m)^candidate lesson elements: 3 ids ")
        self.assertNotIn("candidate lesson all", out)

    def test_another_plugins_data_dir_is_not_used(self):
        other = os.path.join(SANDBOX, "testing-inline")
        env = dict(ENV, CLAUDE_PLUGIN_DATA=other)
        run("gap", "add", "--kind", "lesson", "--scope", "all", "--text", "一", env=env)
        self.assertFalse(os.path.exists(other))
        self.assertTrue(os.path.exists(os.path.join(SANDBOX, "home", ".claude", "state", "writing", "doc-flow",
                                                    "gaps.jsonl")))
        shutil.rmtree(os.path.join(SANDBOX, "home"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
