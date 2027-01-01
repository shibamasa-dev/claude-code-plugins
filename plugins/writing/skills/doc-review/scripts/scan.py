#!/usr/bin/env python3
"""scan.py: the part of the layers above the sentence that a machine can tell apart.

    python3 scan.py <document.md|.txt> [--doctype auto|general|contract] [--json]

Two kinds of output:
  finding: a candidate to fix. Whether to fix it or keep it is decided by the reader of the output, in context.
  info:    where to look. Not counted.

Findings:
  label_systems   option labels come from two or more series ("Option A / B" and "ア / イ")
  item_xref       a reference to a numbered item ("5.1 の 2・3", "(4.2)", "Article 4" in a non-contract)
  figure_no_icon  a figure (an HTML or SVG file the document includes) with no icon at all
Info:
  labels_by_chapter, chapter_ref, count_words, money_by_chapter, figure_similar

A contract (three or more article headings, "第 N 条" or "Article N") gets neither label_systems nor item_xref:
references by article number and enumerated items are the right form there.

The patterns cover Japanese and English text. Exit status 0 whatever is found; 1 when the input cannot be read.
Stdlib only; Python 3.9 or later.
"""
import argparse
import difflib
import json
import os
import re
import sys
from itertools import combinations

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
SEC_NUM = re.compile(r"^(\d+(?:\.\d+)*)\.?(?:\s|$)")
ARTICLE_HEAD = re.compile(r"^\s*(?:第\s*([0-9０-９一二三四五六七八九十百]+)\s*条|Article\s+(\d+)\b)")
ARTICLE_REF = re.compile(r"第\s*([0-9０-９一二三四五六七八九十百]+)\s*条|\bArticle\s+(\d+)\b")
COMMENT = re.compile(r"<!--.*?-->")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
FIG_INCLUDE = re.compile(r"<!--\s*[\w-]+:\s*(\S+?\.(?:html?|svg))\s*-->", re.I)
FIG_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")

# A unit after an item number makes it a quantity, not a reference ("2.5 倍", "1.5 GB")
UNIT_AFTER = re.compile(
    r"\s?(?:[%％倍円万億件個台本回分秒日週月年点人名社問]|時間|か月|GB|MB|GiB|vCPU|ドル|USD|mm|cm|kg"
    r"|times\b|hours?\b|days?\b|weeks?\b|months?\b|years?\b|points?\b|percent\b)"
)
ITEM_REF = re.compile(r"(?<![\d.,〜約$])(\d+\.\d+)(?![\d.])((?: の [0-9]+(?:[・〜][0-9]+)*)?)")
CHAPTER_REF = re.compile(r"(?<![\d.])(\d+) ?章|\b(?:Chapter|Section) (\d+)\b(?!\.\d)")

LABEL_WORDS = ("案", "プラン", "パターン", "オプション", "方式", "コース", "タイプ", "Option", "Plan")
NOT_LABEL_WORDS = ("付録", "別紙", "別表", "図", "表", "Appendix", "Figure", "Table")
WORD_LATIN = re.compile(r"({})\s?([A-Z])(?![A-Za-z])".format("|".join(LABEL_WORDS)))
BARE_LATIN = re.compile(r"(?<![A-Za-z0-9])([A-E])(?=\.\s| の)")
KANA = re.compile(r"「([ア-オ])」|(?:(?<=[\s|])|^)([ア-オ])\.\s")

COUNT_WORD = re.compile(r"(?<![\d.])(\d+) ?(つの案|案|通り|択)|\b(two|three|four|2|3|4) (options|plans)\b", re.I)
EITHER_WORD = re.compile(r"どちらの|どちらも|両方|両案|いずれの案|\b(?:both options|either option|both plans)\b", re.I)
MONEY = re.compile(r"[0-9][0-9,.〜]* ?(?:万円|円|ドル)|[$¥€][0-9][0-9,.]*|\b[0-9][0-9,.]* ?(?:USD|JPY|EUR)\b")

KANJI_DIGITS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
FRONT = "front matter"  # the text before the first chapter, not YAML front matter


def article_number(raw):
    """Turn "１２", "十二" or "12" into an int."""
    raw = raw.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    if raw.isdigit():
        return int(raw)
    total, current = 0, 0
    for ch in raw:
        if ch in KANJI_DIGITS:
            current = KANJI_DIGITS[ch]
        elif ch == "十":
            total += (current or 1) * 10
            current = 0
        elif ch == "百":
            total += (current or 1) * 100
            current = 0
    return total + current


def article_of(m):
    return article_number(m.group(1) or m.group(2))


def read_lines(path):
    """Return (line number, text, is heading) for the body, and the figures each line's include comments name.
    Code blocks, HTML comments and YAML front matter (a first line '---' up to the next '---') are left out of the
    body; front matter lines are blanked, so line numbers stay those of the file."""
    with open(path, encoding="utf-8") as f:
        raw = f.read().splitlines()
    end = next((i for i, text in enumerate(raw) if i and text.rstrip() == "---"), 0)
    if end and raw[0].rstrip() == "---":
        raw[:end + 1] = [""] * (end + 1)
    lines, includes, fence, in_comment = [], {}, None, False
    for no, text in enumerate(raw, 1):
        m = FENCE.match(text)
        if fence:
            # a fence closes on the same character, at least as long, with nothing after it
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            continue
        if m and not in_comment and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            continue
        if not in_comment:
            includes[no] = FIG_INCLUDE.findall(text)
        shown, in_comment = strip_comments(text, in_comment)
        lines.append((no, shown, bool(HEADING.match(shown))))
    return lines, includes


def strip_comments(text, in_comment):
    """The part of a line outside HTML comments, and whether a comment is still open at its end."""
    shown, rest = "", text
    while rest:
        if in_comment:
            end = rest.find("-->")
            if end < 0:
                return shown, True
            rest, in_comment = rest[end + 3:], False
        else:
            start = rest.find("<!--")
            if start < 0:
                return shown + rest, False
            shown, rest, in_comment = shown + rest[:start], rest[start + 4:], True
    return shown, in_comment


def parse_sections(lines):
    """Chapter, item and article numbers from the headings, and the chapter each line belongs to."""
    chapters, items, articles, chapter_of = set(), set(), set(), {}
    current = FRONT
    for no, text, _ in lines:
        m = HEADING.match(text)
        if m:
            title = m.group(2).strip()
            num = SEC_NUM.match(title)
            if num:
                if "." in num.group(1):
                    items.add(num.group(1))
                else:
                    chapters.add(num.group(1))
            if len(m.group(1)) == 2:
                current = num.group(1) if num else (title.split() or [current])[0]
        article = ARTICLE_HEAD.match(m.group(2) if m else text)
        if article:
            articles.add(article_of(article))
        chapter_of[no] = current
    return chapters, items, articles, chapter_of


def find_item_xrefs(lines, items, articles):
    found = []
    for no, text, is_heading in lines:
        if is_heading:
            continue
        for m in ITEM_REF.finditer(text):
            if m.group(1) not in items:
                continue
            if not m.group(2) and UNIT_AFTER.match(text[m.end():]):
                continue
            shown = m.group(0)
            if text[m.start() - 1:m.start()] in ("（", "(") and text[m.end():m.end() + 1] in ("）", ")"):
                shown = text[m.start() - 1:m.end() + 1]
            found.append((no, shown))
        if articles and not ARTICLE_HEAD.match(text):
            for m in ARTICLE_REF.finditer(text):
                if article_of(m) in articles:
                    found.append((no, m.group(0)))
    return found


def find_label_families(lines):
    """Collect option labels per series. A series counts only with two or more different labels in it."""
    families = {}

    def add(name, label, no):
        fam = families.setdefault(name, {"labels": set(), "lines": []})
        fam["labels"].add(label)
        fam["lines"].append(no)

    for no, text, is_heading in lines:
        for m in WORD_LATIN.finditer(text):
            add("%s + letter (%s A)" % (m.group(1), m.group(1)), m.group(2), no)
        if is_heading:
            continue
        for m in BARE_LATIN.finditer(text):
            before = text[:m.start()].rstrip()
            if before.endswith(LABEL_WORDS) or before.endswith(NOT_LABEL_WORDS):
                continue
            add("bare letter (A. / B)", m.group(1), no)
        for m in KANA.finditer(text):
            add("kana", m.group(1) or m.group(2), no)
    return [
        {"name": name, "labels": sorted(fam["labels"]), "lines": sorted(set(fam["lines"]))}
        for name, fam in families.items()
        if len(fam["labels"]) >= 2
    ]


def chapter_label(chapter):
    return "chapter %s" % chapter if chapter.isdigit() else chapter


def figure_text(source):
    source = re.sub(r"<(style|script)\b.*?</\1>", "", source, flags=re.DOTALL)
    source = re.sub(r"data:[^\"')\s]+", "", source)
    return [t.strip() for t in re.findall(r">([^<>]+)<", source) if t.strip()]


def collect_figures(lines, includes, base_dir):
    """Figures the reader sees: images outside code and comments, and the include comments that place a figure."""
    figures = []
    for no, text, _ in lines:
        for rel in includes.get(no, []) + FIG_IMAGE.findall(text):
            path = os.path.join(base_dir, rel)
            fig = {"line": no, "path": rel, "text": None, "icons": None}
            if rel.lower().endswith((".html", ".htm", ".svg")) and os.path.isfile(path):
                with open(path, encoding="utf-8", errors="replace") as f:
                    source = f.read()
                fig["text"] = figure_text(source)
                marks = r"<img\b|<image\b|<use\b"
                if not rel.lower().endswith(".svg"):
                    marks += r"|<svg\b"
                fig["icons"] = len(re.findall(marks, source))
            figures.append(fig)
    return figures


def scan(path, doctype):
    lines, includes = read_lines(path)
    chapters, items, articles, chapter_of = parse_sections(lines)
    source = "given"
    if doctype == "auto":
        doctype, source = ("contract" if len(articles) >= 3 else "general"), "auto"
    findings, info = [], []
    body = [(no, text) for no, text, is_heading in lines if not is_heading]

    if doctype != "contract":
        families = find_label_families(lines)
        if len(families) >= 2:
            findings.append({
                "kind": "label_systems", "line": min(f["lines"][0] for f in families),
                "text": " / ".join("%s: %s" % (f["name"], ", ".join(f["labels"])) for f in families),
                "families": families,
                "message": "Option labels come from %d series. With a series per axis, the reader loses track of "
                           "which A is meant. Keep labels for one axis and call the others by what they are."
                           % len(families),
            })
        for no, shown in find_item_xrefs(lines, items, articles):
            findings.append({
                "kind": "item_xref", "line": no, "text": shown,
                "message": "A reference by item number: the reader has to go and look it up. Say what is there, "
                           "by name or in one sentence.",
            })
        if families:
            by_chapter = {}
            for fam in families:
                for no in fam["lines"]:
                    by_chapter.setdefault(chapter_of.get(no, "?"), set()).add(fam["name"])
            info.append({
                "kind": "labels_by_chapter", "line": 0,
                "text": " / ".join("%s: %s" % (chapter_label(c), ", ".join(sorted(n))) for c, n in by_chapter.items()),
                "message": "Chapters where option labels appear. When one axis of decision is spread over three or "
                           "more chapters, see whether it can be compared in one place.",
            })

        chapter_refs = [(no, m.group(0)) for no, text in body for m in CHAPTER_REF.finditer(text)
                        if (m.group(1) or m.group(2)) in chapters]
        if chapter_refs:
            info.append({
                "kind": "chapter_ref", "line": chapter_refs[0][0], "count": len(chapter_refs),
                "text": "%d places (%s)" % (len(chapter_refs), ", ".join("L%d" % n for n, _ in chapter_refs)),
                "message": "References by chapter number. A few are fine; many are a sign that the structure is "
                           "spread out.",
            })

        counts = [(no, m.group(0)) for no, text in body for m in COUNT_WORD.finditer(text)]
        eithers = [(no, m.group(0)) for no, text in body for m in EITHER_WORD.finditer(text)]
        if counts or eithers:
            info.append({
                "kind": "count_words", "line": (counts or eithers)[0][0],
                "text": " ".join('L%d "%s"' % (no, word) for no, word in counts + eithers),
                "message": "Words that depend on the number of options. When an option is added or removed, check "
                           "every one of them.",
            })

        money = {}
        for no, text in body:
            hits = len(MONEY.findall(text))
            if hits:
                chapter = chapter_of.get(no, "?")
                money[chapter] = money.get(chapter, 0) + hits
        if len(money) >= 2:
            info.append({
                "kind": "money_by_chapter", "line": 0,
                "text": " / ".join("%s: %d" % (chapter_label(c), n) for c, n in money.items()),
                "message": "Chapters where amounts of money appear. Costs in a chapter apart from the comparison "
                           "leave the reader to match them up.",
            })

    figures = collect_figures(lines, includes, os.path.dirname(os.path.abspath(path)))
    readable = [f for f in figures if f["text"] is not None]
    for fig in readable:
        if fig["icons"] == 0:
            findings.append({
                "kind": "figure_no_icon", "line": fig["line"], "text": fig["path"],
                "message": "The figure has no icon. A component diagram that names services or products shows "
                           "their official icons; a flow or a concept diagram can stay as it is.",
            })
    for a, b in combinations(readable, 2):
        ratio = difflib.SequenceMatcher(None, a["text"], b["text"]).ratio()
        if ratio >= 0.6:
            info.append({
                "kind": "figure_similar", "line": a["line"], "ratio": round(ratio, 2),
                "text": "%s and %s (text match %.2f)" % (a["path"], b["path"], ratio),
                "message": "Figures with much the same text. Render them side by side and check that the difference "
                           "can be seen at a glance.",
            })

    return {
        "file": path, "doctype": doctype, "doctype_source": source,
        "figures": len(figures), "findings": findings, "info": info,
        "summary": {"findings": len(findings), "info": len(info)},
    }


def print_text(result):
    s = result["summary"]
    print("scan: %s" % result["file"])
    print("doctype: %s (%s)  figures: %d  findings: %d  info: %d"
          % (result["doctype"], result["doctype_source"], result["figures"], s["findings"], s["info"]))
    if result["doctype"] == "contract":
        print("A contract: references by article number and enumerated items are not reported.")
    for key in ("findings", "info"):
        for item in result[key]:
            where = "L%d " % item["line"] if item["line"] else ""
            print("\n%s %s: %s%s\n    %s" % (key.rstrip("s") if key == "findings" else key, item["kind"], where,
                                            item["text"], item["message"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--doctype", choices=["auto", "general", "contract"], default="auto")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    try:
        result = scan(args.file, args.doctype)
    except (OSError, UnicodeDecodeError) as e:
        print("error: cannot read %s: %s" % (args.file, e), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_text(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
