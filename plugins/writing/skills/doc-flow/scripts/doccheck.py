#!/usr/bin/env python3
"""Structural checks and the gap log for doc-flow.

The outline gate, the document against its approved outline, the argument skeleton for the fresh reader, and the
log of cases the references do not cover yet.

Usage:
  doccheck.py approve  <outline.md> [--date YYYY-MM-DD]   validate the outline, then record the approval
  doccheck.py check    <document.md> --outline <outline.md>
  doccheck.py skeleton <document.md> --outline <outline.md> [--full N ...]
  doccheck.py gap add --kind lesson --scope <type|elements|all> --text "<lesson>"
  doccheck.py gaps
  doccheck.py gap done --to <project|user|public> (<type|shape> <name> | --id N [--id N ...])

Output of check: one line per finding, "fail <id>: ..." or "report <id>: ...". The ids are stable and are what
callers and tests rely on; the text after the colon is for people.
Exit status: 0 no failures, 1 at least one failure, 2 a file could not be read or the arguments are wrong.

Fail ids: approval, outline, figures-zero, chapters.
Report ids: chapter-wording, figure-list, figure-file, conclusion-chapter, conclusion-first-chapter,
changes-after-approval, prose-chars, tables, headings, figures, prose-per-figure; and, only when there is a finding, the rules of
references/elements.md that can be counted: heading-skip, open-items, xref-undefined, xref-duplicate; and
conclusion-strength, when the paragraph holding the conclusion anchor drops a hedge the outline's conclusion has
or adds a word of certainty it lacks (a prompt for step 7's comparison, not a judgment of the meaning).

The optional `size: short` line takes part in the approval hash only when it is present, so an outline approved
without it keeps its approval, and adding it after approval needs the gate again.

A `trial:` line marks an outline nobody approved, for a trial run of the flow. While it is there, approve refuses the
outline, check fails `approval` whatever approved: line the file holds, and skeleton says "Unapproved trial".

Known types are the files in references/ other than argument-shapes.md, examples.md and elements.md; known shapes are the
"## <name>: ..." headings of argument-shapes.md. A promoted reference is known as soon as it is added.
`type` and `shape` also take "other (<name>)" for a case no reference covers yet.

Gap log: <data>/doc-flow/gaps.jsonl, one JSON object per line; writers hold <data>/doc-flow/gaps.jsonl.lock. <data> is $CLAUDE_PLUGIN_DATA when it names this
plugin's own directory (`writing-<marketplace>` or `writing-inline`), else ~/.claude/state/writing: a command run
through Bash may carry another plugin's value, or none. Fields: id, date, kind (type, shape or lesson), then
name and question (type, shape) or scope and text (lesson), then promoted (a date) and promoted_to (project, user
or public: the scope the user picked) once `gap done` marks it.
approve appends one type or shape line per "other (<name>)", unless an open line with the same kind, name and
question is there already (re-approving one document does not count twice).
Output of gaps: "open <kind> <name>: <count>" per type and shape, each followed by its logged questions as
"  question <id> <date>: <question>", the lessons grouped by scope newest first as
"lesson <id> <date> <scope>: <text>", then "candidate <kind> <name>: <count>" for each type or shape, and
"candidate lesson <scope>: <count> ids <id,id,...>" for each set of identical lessons (after NFKC, case and spacing
are normalized), that reached PROMOTE_AT open entries. A candidate whose type, shape or lesson was promoted before
is followed by "  promoted before: <date> to <scope>" for each earlier promotion. A candidate is a suggestion to
ask about, not a decision; an entry below the count can be promoted too.

Stdlib only; Python 3.9 or later.
"""
import argparse
import contextlib
import datetime
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.parse

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

PLUGIN = "writing"
FEATURE = "doc-flow"
REFERENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references")
NOT_TYPES = ("argument-shapes", "examples", "elements")  # references that are not a document type
OTHER = re.compile(r"^other\s*\(\s*([^()]*?\S)\s*\)$", re.I)
# A type is references/<name>.md and a shape a "## <name>:" heading; other (<name>) follows the same rule, so a
# promoted name is the one already logged.
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PROMOTE_AT = 3  # open entries of one type, shape or lesson at which gaps lists it as a candidate
SCOPES = ("project", "user", "public")  # where gap done --to says an entry was promoted
ROLES = ("context", "analysis", "judgment", "information", "appendix")
CLAIM_ROLES = ("analysis", "judgment")  # roles whose claim must be one that could turn out wrong
REQUIRED_KEYS = ("type", "shape", "question", "reader", "after reading", "scope", "guide")
CONCLUSION_KEYS = ("conclusion", "would change if")  # not required for inform
# The argument fields: the approval covers these and the chapters' roles and claims, nothing else. Heading wording,
# figures, clippings and the Changes after approval section can change without a new approval.
HASH_KEYS = ("shape", "question", "reader", "after reading", "scope", "conclusion", "would change if", "figures")
FIGURES_NONE = re.compile(r"^none\s*\(\s*\S.*\)$", re.I)
SIZES = ("short",)
# Words that soften or harden a conclusion. Japanese entries are data matched in Japanese text.
HEDGES = re.compile(r"可能性|見込|考えられ|と考え|だろう|でしょう|かもしれ|おそれ|場合は|場合に|条件|"
                    r"\b(?:may|might|could|likely|probably|possibly|expect\w*|if|unless|suggests?)\b", re.I)
STRONG = re.compile(r"必ず|確実|間違いなく|絶対|断言|唯一|べきです|べきである|すぐに|全社|全員|"
                    r"\b(?:always|certainly|definitely|guarantee\w*|must|never|only|immediately)\b", re.I)
# Read with any list marker, space, bold or code marks, and as "trial run:", so a mark written loosely is not missed.
TRIAL = re.compile(r"^[-*+_`\s]*trial(?:\s+run)?[*_`]*\s*:[*_`]*\s*(.*)$", re.I)
APPROVED = re.compile(r"^approved:\s*(\d{4}-\d{2}-\d{2})\s+([0-9a-f]{12})\s*$", re.M)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


def fence(line, mark):
    """Fence state after this line: the opening marker while inside a fenced block, None outside.
    A block closes only on the same character, at least as long as the opener, with nothing after it."""
    m = FENCE.match(line)
    if not m:
        return mark
    if mark is None:
        return m.group(1)
    if m.group(1)[0] == mark[0] and len(m.group(1)) >= len(mark) and not m.group(2).strip():
        return None
    return mark
# Leading chapter numbering stripped before headings are compared: "1.", "1.2.", "1)", "(1)", "Chapter 1:", "第1章".
# A number is stripped only with its delimiter, so a heading that starts with a number ("3 options") keeps it.
NUMBERING = re.compile(r"^\s*(?:chapter\s*\d+\s*[.:]?\s+|第\s*\d+\s*章|\(\d+\)|\d+(?:\.\d+)*[.)])\s*", re.I)


def norm(text):
    return unicodedata.normalize("NFKC", text).strip()


def flat(text):
    """Text for finding the conclusion anchor: whitespace removed inside each paragraph, so a soft line break or a
    wrapped Japanese line still matches, while blank lines still separate paragraphs."""
    return "\n\n".join(re.sub(r"\s+", "", p) for p in re.split(r"\n\s*\n", norm(text)))


def heading_key(text):
    return re.sub(r"\s+", " ", NUMBERING.sub("", norm(text))).lower()


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        print("error: cannot read %s: %s" % (path, e.strerror), file=sys.stderr)
        sys.exit(2)


INCLUDE = re.compile(r"<!--[ \t]*[\w.-]+:[ \t]*[^\s>]+[ \t]*-->")


def visible(text):
    """The document as it renders: writer comments (<!-- ... -->) outside fenced code blocks removed before
    any scan. An include line, a one-line comment of the form <!-- name: file -->, is kept: the build replaces it."""
    out, mark, in_comment = [], None, False
    for line in text.splitlines():
        if not in_comment:
            was, mark = mark, fence(line, mark)
            if was is not None or mark is not None:
                out.append(line)
                continue
        kept, rest = [], line
        while rest:
            if in_comment:
                end = rest.find("-->")
                rest, in_comment = ("", True) if end < 0 else (rest[end + 3:], False)
                continue
            start = rest.find("<!--")
            if start < 0:
                kept.append(rest)
                break
            kept.append(rest[:start])
            end = rest.find("-->", start + 4)
            if end < 0:
                rest, in_comment = "", True
                continue
            if INCLUDE.fullmatch(rest[start:end + 3]):
                kept.append(rest[start:end + 3])
            rest = rest[end + 3:]
        out.append("".join(kept))
    return "\n".join(out)


def mermaid_blocks(text):
    """Fenced mermaid blocks that render: openers outside any other fenced block."""
    count, mark = 0, None
    for line in text.splitlines():
        was, mark = mark, fence(line, mark)
        if was is None and mark is not None and re.match(r"^\s*(?:```|~~~)\s*mermaid\b", line):
            count += 1
    return count


# ---------- outline ----------

def argument_hash(o):
    """Hash of the argument fields, so the approval goes stale only when the argument changes."""
    fields = {key: re.sub(r"\s+", " ", norm(o["keys"].get(key, ""))) for key in HASH_KEYS}
    if "size" in o["keys"]:
        fields["size"] = norm(o["keys"]["size"]).lower()
    fields["chapters"] = [[norm(c["role"]).lower(), re.sub(r"\s+", " ", norm(c["claim"]))] for c in o["chapters"]]
    data = json.dumps(fields, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:12]


def parse_outline(text):
    out = {"keys": {}, "chapters": [], "figures": [], "changes": [], "applied": [], "trial": None}
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        trial = TRIAL.match(norm(line))  # in any section: a mark in the wrong place must not pass unseen
        if trial:
            out["trial"] = "unapproved trial (%s)" % (trial.group(1) or "no reason given")
        if section is None:
            m = re.match(r"^[-*]\s*([A-Za-z][A-Za-z ]*?)\s*:\s*(.*)$", line)
            if m:
                out["keys"][m.group(1).lower()] = m.group(2).strip()
        elif section == "chapters":
            m = re.match(r"^\d+[.)]\s*(.+)$", line)
            if m:
                parts = [p.strip() for p in m.group(1).split("|")]
                out["chapters"].append({"heading": parts[0], "role": parts[1] if len(parts) > 1 else "",
                                        "claim": " | ".join(parts[2:]) if len(parts) > 2 else "",
                                        "fields": len(parts)})
        elif section in ("figures", "clippings"):
            m = re.match(r"^[-*]\s*(.+)$", line)
            if m:
                parts = [p.strip() for p in m.group(1).split("|")]
                out["figures"].append({"kind": section[:-1], "ref": parts[0],
                                       "chapter": parts[1] if len(parts) > 1 else "",
                                       "what": " | ".join(parts[2:]) if len(parts) > 2 else ""})
        elif section == "changes after approval":
            m = re.match(r"^[-*]\s*(.+)$", line)
            if m:
                out["changes"].append(m.group(1).strip())
        elif section.startswith("applied"):
            m = re.match(r"^[-*]\s*(.+)$", line)
            if m:
                out["applied"].append(m.group(1).strip())
    return out


def chapter_number(field):
    m = re.fullmatch(r"(?:chapter\s*)?([0-9]+)", field.strip(), re.I)
    return int(m.group(1)) if m else None


def figures_none(o):
    return bool(FIGURES_NONE.match(o["keys"].get("figures", "")))


def known_types():
    names = (os.path.splitext(f)[0] for f in os.listdir(REFERENCES) if f.endswith(".md"))
    return sorted(n for n in names if n not in NOT_TYPES)


def known_shapes():
    with open(os.path.join(REFERENCES, "argument-shapes.md"), encoding="utf-8") as f:
        return re.findall(r"^##\s+([a-z0-9][a-z0-9-]*):", f.read(), re.M)


def other_name(value):
    """The name in "other (<name>)", lowercased with spaces turned into '-' ("Incident Timeline" -> "incident-timeline");
    None for any other value. The result may still break NAME; outline_problems reports that."""
    m = OTHER.match(norm(value))
    return re.sub(r"\s+", "-", m.group(1)).lower() if m else None


def outline_problems(o):
    k = o["keys"]
    shape = k.get("shape", "")
    required = REQUIRED_KEYS + (CONCLUSION_KEYS if shape != "inform" else ())
    probs = ["missing '%s'" % key for key in required if not k.get(key)]
    for key, known in (("type", known_types()), ("shape", known_shapes())):
        value = k.get(key, "")
        name = other_name(value)
        if value and value not in known and name is None:
            probs.append("%s '%s' is not one of %s; for a %s no reference covers yet, write 'other (<name>)'"
                         % (key, value, ", ".join(known), key))
        elif name is not None and not NAME.match(name):
            probs.append("%s '%s': the name in other (<name>) is a short English name in lowercase letters, digits "
                         "and '-' (it becomes a reference file or heading when promoted)" % (key, value))
    n = len(o["chapters"])
    if not n:
        probs.append("no chapters")
    for i, ch in enumerate(o["chapters"], 1):
        role = ch["role"].lower()
        if role not in ROLES:
            probs.append("chapter %d has role '%s' (one of %s; the line is 'N. heading | role | claim')"
                         % (i, ch["role"], ", ".join(ROLES)))
        elif role in CLAIM_ROLES and not ch["claim"]:
            probs.append("chapter %d is %s and has no claim" % (i, role))
    if "size" in k and norm(k["size"]).lower() not in SIZES:
        probs.append("size '%s' is not one of %s (leave the line out for a document of usual length)"
                     % (k["size"], ", ".join(SIZES)))
    elif "size" in k and shape != "inform" and not k.get("conclusion anchor"):
        probs.append("size: short needs a conclusion anchor, so check can compare the body's conclusion with the "
                     "outline's when step 7 is skipped")
    cc = k.get("conclusion chapter", "")
    if cc and not (re.fullmatch(r"[0-9]+", cc) and int(cc) <= n):
        probs.append("conclusion chapter '%s' is not 0..%d" % (cc, n))
    if "figures" in k and not figures_none(o):
        probs.append("figures '%s' is not 'none (<reason>)'" % k["figures"])
    if figures_none(o) and o["figures"]:
        probs.append("figures is 'none' but the Figures or Clippings section lists some")
    if not o["figures"] and not figures_none(o):
        probs.append("no figures or clippings planned: list them, or write 'figures: none (<reason>)'")
    for f in o["figures"]:
        if not f["ref"]:
            probs.append("a %s has no reference string" % f["kind"])
        num = chapter_number(f["chapter"])
        if num is None or num > n:
            probs.append("%s '%s' names chapter '%s' (the line is '- ref | chapter N | what', N 0..%d)"
                         % (f["kind"], f["ref"], f["chapter"], n))
    return probs


# ---------- document ----------

def split_front_matter(text):
    """Return (title, body). Front matter runs from a '---' first line to the next '---' line. body has those lines
    blanked, so line numbers stay those of the file; title is the top-level 'title:' value without its quotes and quote
    escapes, or ''."""
    lines = text.split("\n")
    end = next((i for i, line in enumerate(lines) if i and line.rstrip() == "---"), 0)
    if lines[0].rstrip() != "---" or not end:
        return "", text
    title = next((line[len("title:"):].strip() for line in lines[1:end] if line.startswith("title:")), "")
    if len(title) > 1 and title[0] == title[-1] == "'":
        title = title[1:-1].replace("''", "'")
    elif len(title) > 1 and title[0] == title[-1] == '"':
        title = re.sub(r'\\(["\\])', r"\1", title[1:-1])
    return title, "\n".join([""] * (end + 1) + lines[end + 1:])


def split_document(text):
    """Return (title, chapters) where chapters[0] is the lead and chapters[i] is the i-th H2 with its heading.
    Headings inside fenced code blocks are ignored."""
    title, chapters, mark = "", [{"heading": "", "lines": []}], None
    for line in text.splitlines():
        was, mark = mark, fence(line, mark)
        fenced = was is not None or mark is not None
        if not fenced and re.match(r"^#\s+\S", line) and not title:
            title = line.lstrip("#").strip()
            continue
        if not fenced and re.match(r"^##\s+\S", line):
            chapters.append({"heading": line[2:].strip(), "lines": []})
            continue
        chapters[-1]["lines"].append(line)
    return title, chapters


def strip_fences(text):
    out, mark = [], None
    for line in text.splitlines():
        was, mark = mark, fence(line, mark)
        if was is None and mark is None:
            out.append(line)
    return "\n".join(out)


def standard_embeds(text):
    """Figures embedded the standard ways: Markdown images, <figure> blocks, <img>/<svg> outside a <figure>,
    fenced mermaid blocks. Blockquotes are not counted (documents use them for leads and asides), nor is an image
    written as inline code."""
    mermaid = mermaid_blocks(text)
    prose = INLINE_CODE.sub("", strip_fences(text))
    figures = len(re.findall(r"<figure\b", prose, re.I))
    rest = re.sub(r"<figure\b.*?</figure>", "", prose, flags=re.I | re.S)
    images = len(re.findall(r"!\[[^\]]*\]\([^)]+\)", rest))
    loose = len(re.findall(r"<(?:img|svg)\b", rest, re.I))
    return mermaid + figures + images + loose


# ---------- planned figures ----------

# What shows something at its place in the document: a Markdown image, an HTML or JSX tag with attributes (not a link),
# an include line, and the embed syntax of article platforms and site generators (![[file]], @[service](id),
# {{< name >}}, {{ name(...) }}, {% name %}). A file name anywhere else is a mention.
IMAGE = re.compile(r"!\[(?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\]"
                   r"\(((?:<[^>\n]*>|<(?![^>\n]*>)|[^()<]|\([^()]*\))*)\)")  # group 1: the target, with its title
TAG = r"<(?!a\s)[A-Za-z][\w.-]*\s(?=[^>]*=)(?:\"[^\"]*\"|'[^']*'|[^>\"'])*>"
PLATFORM = r"!\[\[[^\]]+\]\]|@\[[^\]]*\]\([^)]*\)|\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}"
EMBED = re.compile(IMAGE.pattern + "|" + TAG + "|" + PLATFORM, re.I)
IMAGE_REF = re.compile(r"!\[([^\]]*)\](?:\[([^\]]*)\])?(?![\[(])")  # ![alt][id] or ![id]
LINK_DEF = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(?:<([^>\n]*)>|(\S+))", re.M)
BARE_URL = re.compile(r"^[ \t]*<?(https?://[^\s>]+)>?[ \t]*$", re.M)  # alone on its line: platforms turn it into an embed
# A planned figure named by its file or URL, not by its caption
FILE_REF = re.compile(r"://|\.(?:png|jpe?g|gif|svg|webp|avif|html?|pdf|mp4|webm|mov)$|/[^/\s]+\.[a-z]\w*$", re.I)
# Captioned too, besides element_lines' objects and reference-style images
FRAME = re.compile(r"^[ \t]*>|<(?:iframe|video|audio|object|embed|picture)\b|" + PLATFORM + "|" + BARE_URL.pattern,
                   re.I | re.M)


def image_refs(text, whole):
    """(alt, target) of the reference-style images in text; the targets may be defined anywhere in the document."""
    targets = {i.lower(): angled or url for i, angled, url in LINK_DEF.findall(strip_fences(whole))}
    found = ((m.group(1), targets.get((m.group(2) or m.group(1)).lower())) for m in IMAGE_REF.finditer(text))
    return [(alt, url) for alt, url in found if url]


def captions(text, whole):
    """Text that names a figure: the lines next to one (an image, a table, a code block, a frame, an embed, a quoted
    excerpt), and the text of <figure> and caption elements."""
    lines, objects = element_lines(text)
    bare = [INLINE_CODE.sub("", line) for line in lines]
    objects = [o or bool(image_refs(line, whole)) for o, line in zip(objects, bare)]
    prose = "\n".join(bare)
    for m in FRAME.finditer(prose):  # an embed may run over several lines
        for i in range(prose.count("\n", 0, m.start()), prose.count("\n", 0, m.end()) + 1):
            objects[i] = True
    near = [line for i, line in enumerate(lines)
            if line.strip() and (objects[i] or any(objects[j] for j in neighbors(lines, objects, i)))]
    joined = "\n".join(lines)
    near += re.findall(r"<figure\b.*?</figure>", joined, re.I | re.S)
    return near + [m.group(2) for m in HTML_CAPTION.finditer(joined)]


def shows(ref, text, whole):
    """Whether text (the document `whole`, or a chapter of it) shows the figure the outline plans as ref. A name in
    running text, in a link or in code does not count; a caption counts only next to what it names."""
    prose = INLINE_CODE.sub("", strip_fences(text))
    marks = [m.group(0) for m in EMBED.finditer(prose)] + INCLUDE.findall(prose) + BARE_URL.findall(prose)
    marks += [part for image in image_refs(prose, whole) for part in image]
    if any(ref in mark or ref in urllib.parse.unquote(mark) for mark in marks):
        return True
    return not FILE_REF.search(ref) and any(ref in caption for caption in captions(text, whole))


def missing_files(text, folder):
    """Images whose relative path names no file next to the document. Only reported: the build may put the file in
    place. Nothing is said about what names no local file by itself: a URL, a data: URI, a path from the site's root,
    an include line (the build resolves it), a frame, an inline <svg> or a mermaid block."""
    prose = INLINE_CODE.sub("", strip_fences(text))
    paths = [m.group(1).strip() for m in IMAGE.finditer(prose)]
    paths = [p[1:p.index(">")] if p.startswith("<") and ">" in p else re.sub(r"\s+(?:[\"'(]|=\d*x).*$", "", p, flags=re.S)
             for p in paths]
    paths += [url for _, url in image_refs(prose, text)]
    paths += [m.group(2) for m in re.finditer(r"<img\b[^>]*?\ssrc\s*=\s*([\"'])(.*?)\1", prose, re.I)]
    out = []
    for path in dict.fromkeys(paths):
        local = html.unescape(re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", path))
        local = urllib.parse.unquote(re.sub(r"[?#].*$", "", local))
        if not local or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|[/{]", local):
            continue
        if not os.path.isfile(os.path.join(folder, path)) and not os.path.isfile(os.path.join(folder, local)):
            out.append(("figure-file", "'%s' is embedded, and no such file is next to the document" % path))
    return out


DELIMITER_CELL = re.compile(r"^:?-+:?$")


def table_cells(line):
    """The cells of a table row: the line split on unescaped '|', without the optional outer pipes."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def table_rows(lines):
    """Indexes of the lines that belong to a GFM table: a header row, a delimiter row with the same number of
    cells, then the rows up to a blank line or the start of another block (a heading, a blockquote, a fence). As in
    GFM, a row without any '|' is still a row, and the outer pipes are optional."""
    rows, i = set(), 0
    while i + 1 < len(lines):
        head, delim = lines[i], lines[i + 1]
        if "|" in head and "|" in delim and head.strip():
            cells = table_cells(delim)
            if all(DELIMITER_CELL.match(c) for c in cells) and len(cells) == len(table_cells(head)):
                rows.update((i, i + 1))
                i += 2
                while i < len(lines) and lines[i].strip() and not re.match(r"^\s*(?:#|>|```|~~~)", lines[i]):
                    rows.add(i)
                    i += 1
                continue
        i += 1
    return rows


def prose_chars(text):
    t = strip_fences(text)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<figure\b.*?</figure>", "", t, flags=re.I | re.S)
    t = re.sub(r"<svg\b.*?</svg>", "", t, flags=re.I | re.S)
    kept, lines = [], t.splitlines()
    tables = table_rows(lines)
    for i, line in enumerate(lines):
        s = line.strip()
        if not s or i in tables or s.startswith("|") or s.startswith("#"):
            continue
        s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
        s = re.sub(r"<[^>]+>", "", s)
        kept.append(s)
    return len(re.sub(r"\s", "", "".join(kept)))


def count_tables(text):
    lines = strip_fences(text).splitlines()
    rows = table_rows(lines)
    return sum(1 for i in rows if i - 1 not in rows)


def count_headings(text):
    t = strip_fences(text)
    return len(re.findall(r"^##\s+\S", t, re.M)), len(re.findall(r"^###\s+\S", t, re.M))


# ---------- elements (references/elements.md) ----------

# A figure or table number: 図2, 表1, Figure 2, Fig. 2, Table 1 (also 2.1 or 2-1). Not a number: 図 and 表 right after
# another kanji (地図1枚, 代表1名), an English label glued to its number (table136, an identifier), or a number that
# starts with 0. In running text a number followed by a counter (COUNTERS) is a count, not a reference ("表 0 件",
# "図 3 つ", "図 2 枚目"); a word that only starts with one is not ("図1 人員の配置"). A caption's title may start with
# one ("図1：人数の内訳").
COUNTERS = "件|行|列|つ|個|枚|名|人|本|回|点|種|項|以上|以下|未満"
LABEL = r"(?:(?<![々㐀-鿿])(図|表)\s*|(?<![A-Za-z])(Figure\s|Table\s|Fig\.)\s*)([1-9]\d*(?:[.-]\d+)*)(?![\d.-]*\d)"
XREF_DEF = re.compile(LABEL, re.I)
XREF = re.compile(LABEL + r"(?!\s*(?:%s)[目分]?(?![々㐀-鿿]))" % COUNTERS, re.I)
CAPTION_SEP = re.compile(r"\s*[:：.．](?!\d)")  # a caption line: the label, the number, then a colon or a period
MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
HTML_CAPTION = re.compile(r"<(figcaption|caption)\b[^>]*>(.*?)</\1>", re.I | re.S)
OPEN_ITEM = re.compile(r"(?<![A-Za-z])(?:TODO|TBD|FIXME|XXX)(?![A-Za-z])|要確認")
INLINE_CODE = re.compile(r"(`+)[^\n]*?(?<!`)\1(?!`)")  # a code span: the same run of backticks on both ends


def xref_key(m):
    return ("table" if (m.group(1) or m.group(2)).strip().lower() in ("表", "table") else "figure", m.group(3))


def element_lines(text):
    """The rendered document's lines with fenced code blocks blanked out, and a flag per line for whether it holds a
    figure or a table (an image, a figure element, an include line, a table row, a code block): the things a
    caption line sits next to. Include lines are blanked too: the build replaces them. Line numbers stay those of
    the file."""
    lines, objects, mark = [], [], None
    for line in text.splitlines():
        was, mark = mark, fence(line, mark)
        fenced = was is not None or mark is not None
        lines.append("" if fenced else INCLUDE.sub("", line))
        objects.append(fenced or bool(MD_IMAGE.search(line) or INCLUDE.search(line)
                                      or re.search(r"<(?:img|svg|figure)\b|</figure>", line, re.I)))
    for i in table_rows(lines):
        objects[i] = True
    return lines, objects


def neighbors(lines, objects, i):
    """The nearest line above and below line i that is not blank or is an object (a blanked code block or include
    line still counts)."""
    out = []
    for step in (-1, 1):
        j = i + step
        while 0 <= j < len(lines) and not lines[j].strip() and not objects[j]:
            j += step
        if 0 <= j < len(lines):
            out.append(j)
    return out


def xref_problems(text):
    """Figure and table numbers referred to with no caption, or given by two captions. A caption is a <figcaption>
    or <caption>, or a line next to an image, a table or a code block that starts with the label, the number and a
    colon or a period ("Figure 2: ..."). Alt text is not a caption: a rendered or printed page does not show it.
    Every other mention is a reference, a sentence that starts with the label ("Figure 1 shows ...") included."""
    lines, objects = element_lines(text)
    defs, refs, body = {}, {}, []
    for i, line in enumerate(lines):
        bare = norm(re.sub(r"<[^>]+>|[*_]+|^[\s>]+", "", line))
        m = XREF_DEF.match(bare)
        if (m and not objects[i] and CAPTION_SEP.match(bare[m.end():])
                and any(objects[j] for j in neighbors(lines, objects, i))):
            defs.setdefault(xref_key(m), []).append((i, m.group(0)))
            body.append("")
            continue
        body.append(MD_IMAGE.sub("", line))
    joined = "\n".join(body)
    for m in HTML_CAPTION.finditer(joined):
        c = XREF_DEF.match(norm(re.sub(r"<[^>]+>", "", m.group(2))).strip())
        if c:
            defs.setdefault(xref_key(c), []).append((joined.count("\n", 0, m.start()), c.group(0)))
    joined = HTML_CAPTION.sub(lambda m: "\n" * m.group(0).count("\n"), joined)
    joined = re.sub(r"<[^>]+>", "", re.sub(r"\]\([^)]*\)", "]", joined))
    for i, line in enumerate(joined.splitlines()):
        for m in XREF.finditer(norm(line)):
            refs.setdefault(xref_key(m), (i, m.group(0)))
    out = []
    for key, (i, label) in sorted(refs.items(), key=lambda kv: kv[1][0]):
        if key not in defs:
            out.append(("xref-undefined", "%s is referred to (line %d) but no caption gives it" % (label, i + 1)))
    for key, found in sorted(defs.items(), key=lambda kv: kv[1][0][0]):
        if len(found) > 1:
            out.append(("xref-duplicate", "%s is given by %d captions (lines %s)"
                        % (found[0][1], len(found), ", ".join(str(i + 1) for i, _ in found))))
    return out


def open_items(text):
    """Open-item markers left in what the reader sees: outside code blocks, inline code and comments."""
    lines, _ = element_lines(text)
    return [("open-items", "line %d: %s" % (i + 1, m.group(0)))
            for i, line in enumerate(lines) for m in OPEN_ITEM.finditer(INLINE_CODE.sub("", line))]


def heading_skips(text):
    """Headings that go down more than one level. A document may start at H2 when its title lives outside the body."""
    lines, _ = element_lines(text)
    out, prev = [], 1
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+\S", line)
        if not m:
            continue
        level = len(m.group(1))
        if level > prev + 1:
            out.append(("heading-skip", "line %d: H%d after H%d: %s" % (i + 1, level, prev, line.strip())))
        prev = level
    return out


# ---------- commands ----------

def cmd_approve(args):
    text = read(args.outline)
    o = parse_outline(text)
    probs = outline_problems(o)
    if probs:
        for p in probs:
            print("fail outline: %s" % p)
        return 1
    if o["trial"]:
        print("fail approval: %s: an outline with a trial: line is not approved. When the user has said yes to this "
              "outline, take the line out and run approve again" % o["trial"])
        return 1
    date = args.date or datetime.date.today().isoformat()
    line = "approved: %s %s" % (date, argument_hash(o))
    if APPROVED.search(text):
        new = APPROVED.sub(line, text, count=1)
    else:
        new = text.rstrip() + "\n\n" + line + "\n"
    with open(args.outline, "w", encoding="utf-8") as f:
        f.write(new)
    print(line)
    log_other(o, date)
    return 0


def chapter_problems(got, want):
    """Fail when the number of chapters differs or the chapters both lists share come in another order;
    report each position whose heading wording differs."""
    gk, wk = [heading_key(h) for h in got], [heading_key(h) for h in want]
    if len(gk) != len(wk):
        return [("chapters", "the document has %d chapters %s, the outline %d %s" % (len(got), got, len(want), want))]
    common = set(gk) & set(wk)
    if [h for h in gk if h in common] != [h for h in wk if h in common]:
        return [("chapters", "document chapters %s come in another order than the outline %s" % (got, want))]
    return [("chapter-wording", "chapter %d is '%s', the outline says '%s'" % (i, g, w))
            for i, (g, w, a, b) in enumerate(zip(got, want, gk, wk), 1) if a != b]


def cmd_check(args):
    otext, dtext = read(args.outline), visible(split_front_matter(read(args.document))[1])
    o = parse_outline(otext)
    k = o["keys"]
    fails, reports = [], []

    m = APPROVED.search(otext)
    approved = bool(m) and m.group(2) == argument_hash(o) and not o["trial"]
    if o["trial"]:
        fails.append(("approval", "%s: nobody approved this outline, and the document is not one to send"
                      % o["trial"]))
    elif not m:
        fails.append(("approval", "the outline has no approved: line (run approve after the user says yes)"))
    elif not approved:
        fails.append(("approval", "the argument changed after approval on %s (shape, question, reader, scope, "
                      "conclusion, what would change it, figures, size, or a chapter's role or claim); get it approved "
                      "again" % m.group(1)))
    for p in outline_problems(o):
        fails.append(("outline", p))

    found = [f for f in o["figures"] if f["ref"] and shows(f["ref"], dtext, dtext)]
    embeds = standard_embeds(dtext)
    figures = len(found) if found else embeds
    if figures == 0 and not (figures_none(o) and approved):
        fails.append(("figures-zero", "no figure or source clipping in the document, and no approved "
                      "'figures: none (<reason>)' in the outline"))
    for f in o["figures"]:
        if f not in found:
            reports.append(("figure-list", "%s '%s' from the outline is not in the document" % (f["kind"], f["ref"])))

    title, chapters = split_document(dtext)
    for item in chapter_problems([c["heading"] for c in chapters[1:]], [c["heading"] for c in o["chapters"]]):
        (fails if item[0] == "chapters" else reports).append(item)

    anchor = norm(k.get("conclusion anchor", ""))
    if k.get("shape") != "inform" and anchor:
        first = next((i for i, c in enumerate(chapters)
                      if flat(anchor) in flat(c["heading"] + "\n\n" + strip_fences("\n".join(c["lines"])))), None)
        cc = k.get("conclusion chapter", "")
        if first is None:
            reports.append(("conclusion-chapter", "the conclusion anchor '%s' is not in the document" % anchor))
        else:
            reports.append(("conclusion-first-chapter", str(first)))
            if re.fullmatch(r"[0-9]+", cc) and first != int(cc):
                reports.append(("conclusion-chapter", "the conclusion anchor first appears in chapter %d, the "
                                "outline names chapter %s (0 is the lead)" % (first, cc)))
            para = anchor_paragraph(chapters[first], anchor)
            if not para:
                reports.append(("conclusion-strength", "the anchor is only in the heading of chapter %d: the body's "
                                "statement of the conclusion was not compared with the outline's" % first))
            elif conclusion_strength(k.get("conclusion", ""), para):
                reports.append(("conclusion-strength", conclusion_strength(k.get("conclusion", ""), para)))

    reports += missing_files(dtext, os.path.dirname(os.path.abspath(args.document)))
    reports += heading_skips(dtext) + open_items(dtext) + xref_problems(dtext)
    reports.append(("changes-after-approval", str(len(o["changes"]))))
    chars = prose_chars(dtext)
    h2, h3 = count_headings(dtext)
    reports += [("prose-chars", str(chars)), ("tables", str(count_tables(dtext))),
                ("headings", "H2 %d / H3 %d" % (h2, h3)), ("figures", str(figures))]
    if figures:
        reports.append(("prose-per-figure", str(chars // figures)))

    for fid, msg in fails:
        print("fail %s: %s" % (fid, msg))
    for rid, msg in reports:
        print("report %s: %s" % (rid, msg))
    return 1 if fails else 0


def anchor_paragraph(chapter, anchor):
    """The paragraph (lines between blank lines) of a chapter's prose where the conclusion anchor first appears.
    Headings and fenced code are not prose: they separate paragraphs and are never the one returned."""
    para, mark = [], None
    for line in chapter["lines"] + [""]:
        was, mark = mark, fence(line, mark)
        if line.strip() and not line.lstrip().startswith("#") and was is None and mark is None:
            para.append(line)
            continue
        if flat(anchor) in flat("\n".join(para)):
            return "\n".join(para)
        para = []
    return ""


def conclusion_strength(outline_text, body_text):
    """Say how the body's statement of the conclusion is stronger than the outline's, or return ''."""
    said = []
    if HEDGES.search(outline_text) and not HEDGES.search(body_text):
        said.append("the outline's conclusion is hedged (%s) and the paragraph with the anchor has no hedge"
                    % HEDGES.search(outline_text).group(0))
    outline_words = {m.group(0).casefold() for m in STRONG.finditer(outline_text)}
    added = sorted({m.group(0) for m in STRONG.finditer(body_text) if m.group(0).casefold() not in outline_words})
    if added:
        said.append("the paragraph with the anchor adds %s, which the outline's conclusion does not say"
                    % ", ".join("'%s'" % w for w in added))
    return "; ".join(said)


def first_paragraph(lines, opening_table=False):
    """The first paragraph of a section for the skeleton. With opening_table (a chapter, not a subsection), a table
    that comes before any paragraph is kept too: a proposal's first chapter may open with the "what we want to
    confirm" table."""
    block, table = [], []
    lines = re.sub(r"<!--.*?-->", "", strip_fences("\n".join(lines)), flags=re.S).splitlines()
    tables = table_rows(lines)
    for i, line in enumerate(lines):
        s = line.strip()
        if i in tables:
            if block:
                break
            if opening_table:
                table.append(s)
            continue
        if not s:
            if block:
                break
            continue
        if s.startswith(("|", "<", "!", ">", "#")):
            if block:
                break
            continue
        block.append(s)
    return "\n".join(table + ([" ".join(block)] if block else []))


def cmd_skeleton(args):
    o = parse_outline(read(args.outline))
    front_title, body = split_front_matter(read(args.document))
    dtext = visible(body)
    title, chapters = split_document(dtext)
    full = set(args.full or [])
    bad = sorted(n for n in full if not 1 <= n < len(chapters))
    if bad:
        print("error: --full %s: the document has chapters 1..%d" % (bad[0], len(chapters) - 1), file=sys.stderr)
        return 2
    k = o["keys"]
    out = ["# %s" % (title or front_title), "", "Reader: %s" % k.get("reader", ""),
           "After reading: %s" % k.get("after reading", "")]
    out += [o["trial"][0].upper() + o["trial"][1:], ""] if o["trial"] else [""]
    for i, ch in enumerate(chapters):
        if i:
            out.append("## %s" % ch["heading"] + (" (full text)" if i in full else ""))
        raw = "\n".join(ch["lines"])
        listed = [f for f in o["figures"] if f["ref"] and shows(f["ref"], raw, dtext)]
        # As written, without writer comments, and listed figures still named. The opening is always given whole:
        # the chapters rest on the facts it states.
        if i in full or not i:
            out.append(re.sub(r"<!--.*?-->", "", raw, flags=re.S).strip())
            out += ["[%s: %s]" % (f["kind"], f["what"] or f["ref"]) for f in listed] + [""]
            continue
        sub, cur, mark = [], [], None
        for line in ch["lines"]:
            was, mark = mark, fence(line, mark)
            if was is None and mark is None and re.match(r"^###\s+\S", line):
                sub.append(cur)
                cur = [line]
            else:
                cur.append(line)
        sub.append(cur)
        first = first_paragraph(sub[0], opening_table=True)
        if first:
            out.append(first)
        for s in sub[1:]:
            out.append(s[0].strip())
            p = first_paragraph(s[1:])
            if p:
                out.append(p)
        text = strip_fences(raw)
        for f in listed:
            out.append("[%s: %s]" % (f["kind"], f["what"] or f["ref"]))
        for alt, src in re.findall(r"!\[([^\]]+)\]\(([^)]+)\)", text):
            if not any(f["ref"] in src or f["ref"] == alt for f in listed):  # a listed figure is shown once
                out.append("[figure: %s]" % alt)
        for cap in re.findall(r"<figcaption[^>]*>(.*?)</figcaption>", text, re.S | re.I):
            out.append("[figure: %s]" % re.sub(r"<[^>]+>|\s+", " ", cap).strip())
        out += ["[figure: Mermaid diagram]"] * mermaid_blocks(raw)
        out.append("")
    print("\n".join(out).rstrip())
    return 0


# ---------- gap log ----------

def unset(value):
    """Empty, or a ${...} placeholder Claude Code did not substitute."""
    value = (value or "").strip()
    return not value or value.startswith("${")


def data_root():
    data = os.environ.get("CLAUDE_PLUGIN_DATA", "")
    if not unset(data):
        name = os.path.basename(os.path.normpath(data))
        if name == PLUGIN or name.startswith(PLUGIN + "-"):
            return data
    return os.path.join(os.path.expanduser("~"), ".claude", "state", PLUGIN)


def gaps_path():
    return os.path.join(data_root(), FEATURE, "gaps.jsonl")


@contextlib.contextmanager
def gaps_lock():
    """Hold an exclusive lock on <log>.lock for a whole read-modify-write: two sessions share the data directory,
    and without it they allocate the same id or a rewrite by `gap done` drops a line appended meanwhile."""
    path = gaps_path() + ".lock"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
        else:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)
            else:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def load_gaps():
    try:
        with open(gaps_path(), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []
    except ValueError as e:
        print("error: %s has a line that is not JSON (%s); fix or remove that line" % (gaps_path(), e), file=sys.stderr)
        sys.exit(2)


def append_gap(entries, entry):
    entry = dict(id=max([e.get("id", 0) for e in entries] + [0]) + 1, **entry)
    path = gaps_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    entries.append(entry)
    return entry


def log_other(o, date):
    """Append one line per "other (<name>)" in the approved outline. A failure to write warns and does not undo
    the approval, which is already recorded."""
    question = re.sub(r"\s+", " ", norm(o["keys"].get("question", "")))
    try:
        with gaps_lock():
            log_other_locked(o, date, question)
    except (OSError, SystemExit) as e:
        print("warning: could not write the gap log %s: %s" % (gaps_path(), e), file=sys.stderr)


def log_other_locked(o, date, question):
    entries = load_gaps()
    for kind in ("type", "shape"):
        name = other_name(o["keys"].get(kind, ""))
        if name is None:
            continue
        if any(e.get("kind") == kind and e.get("name") == name and e.get("question") == question
               and not e.get("promoted") for e in entries):
            continue
        entry = append_gap(entries, {"date": date, "kind": kind, "name": name, "question": question})
        print("gap logged: %s other (%s), id %d" % (kind, name, entry["id"]))


def lesson_key(text):
    """Lessons count together when they match after width, case and spacing are normalized and a closing period is
    dropped. Other symbols stay: "x < 10" and "x > 10" are different lessons."""
    return re.sub(r"\s+", "", norm(text)).lower().rstrip("。.")


def cmd_gap_add(args):
    scope = re.sub(r"\s+", " ", norm(args.scope)).lower()
    text = re.sub(r"\s+", " ", norm(args.text))
    if not scope or not text:
        print("error: --scope and --text must not be empty", file=sys.stderr)
        return 2
    date = args.date or datetime.date.today().isoformat()
    with gaps_lock():
        entry = append_gap(load_gaps(), {"date": date, "kind": "lesson", "scope": scope, "text": text})
    print("gap logged: lesson %s, id %d" % (scope, entry["id"]))
    return 0


def gap_key(e):
    """What makes two entries the same case: kind and name for a type or shape, scope and wording for a lesson."""
    if e["kind"] in ("type", "shape"):
        return (e["kind"], e["name"])
    return ("lesson", e["scope"], lesson_key(e["text"]))


def cmd_gaps(args):
    every = load_gaps()
    entries = [e for e in every if not e.get("promoted")]
    if not entries:
        print("no open gaps (%s)" % gaps_path())
        return 0
    earlier = {}
    for e in every:
        if e.get("promoted"):
            earlier.setdefault(gap_key(e), set()).add((e["promoted"], e.get("promoted_to", "unknown")))
    counts, groups = {}, {}
    for e in entries:
        if e["kind"] in ("type", "shape"):
            counts[(e["kind"], e["name"])] = counts.get((e["kind"], e["name"]), 0) + 1
        else:
            groups.setdefault((e["scope"], lesson_key(e["text"])), []).append(e)
    for (kind, name), n in sorted(counts.items()):
        print("open %s %s: %d" % (kind, name, n))
        for e in entries:
            if e["kind"] == kind and e.get("name") == name:
                print("  question %d %s: %s" % (e["id"], e["date"], e["question"]))
    lessons = sorted((e for e in entries if e["kind"] == "lesson"), key=lambda e: (e["scope"], -e["id"]))
    for e in lessons:
        print("lesson %d %s %s: %s" % (e["id"], e["date"], e["scope"], e["text"]))
    for (kind, name), n in sorted(counts.items()):
        if n >= PROMOTE_AT:
            print("candidate %s %s: %d" % (kind, name, n))
            print_earlier(earlier.get((kind, name)))
    for (scope, key), group in sorted(groups.items()):
        if len(group) >= PROMOTE_AT:
            print("candidate lesson %s: %d ids %s" % (scope, len(group), ",".join(str(e["id"]) for e in group)))
            print_earlier(earlier.get(("lesson", scope, key)))
    return 0


def print_earlier(promotions):
    for date, scope in sorted(promotions or ()):
        print("  promoted before: %s to %s" % (date, scope))


def cmd_gap_done(args):
    if bool(args.ids) == bool(args.kind):
        print("error: give either <type|shape> <name> or --id N", file=sys.stderr)
        return 2
    if args.kind and (args.kind not in ("type", "shape") or not args.name):
        print("error: the kind is type or shape, followed by the name", file=sys.stderr)
        return 2
    name = re.sub(r"\s+", " ", norm(" ".join(args.name or []))).lower()
    with gaps_lock():
        return mark_promoted(args, name, args.date or datetime.date.today().isoformat())


def mark_promoted(args, name, date):
    entries, marked = load_gaps(), 0
    for e in entries:
        if e.get("promoted"):
            continue
        if (args.ids and e.get("id") in args.ids) or (args.kind and e.get("kind") == args.kind and e.get("name") == name):
            e["promoted"] = date
            e["promoted_to"] = args.to
            marked += 1
    if not marked:
        print("error: no open entry matches", file=sys.stderr)
        return 1
    path = gaps_path()
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)
    os.replace(tmp, path)
    print("promoted to %s: %d entries" % (args.to, marked))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("approve")
    a.add_argument("outline")
    a.add_argument("--date")
    for name in ("check", "skeleton"):
        p = sp.add_parser(name)
        p.add_argument("document")
        p.add_argument("--outline", required=True)
        if name == "skeleton":
            p.add_argument("--full", type=int, action="append", metavar="N",
                           help="also print chapter N in full (repeatable)")
    sp.add_parser("gaps")
    g = sp.add_parser("gap").add_subparsers(dest="gap_cmd", required=True)
    add = g.add_parser("add")
    add.add_argument("--kind", required=True, choices=("lesson",))
    add.add_argument("--scope", required=True,
                     help="a document type, elements (the form of one element, for every type), or all; never a reader")
    add.add_argument("--text", required=True, help="the general lesson, without names or the reader's words")
    add.add_argument("--date")
    done = g.add_parser("done")
    done.add_argument("kind", nargs="?", help="type or shape")
    done.add_argument("name", nargs="*")
    done.add_argument("--id", dest="ids", type=int, action="append", metavar="N")
    done.add_argument("--to", required=True, choices=SCOPES,
                      help="where it was promoted: this project's guide, the user's guide, or the plugin (a PR)")
    done.add_argument("--date")
    args = ap.parse_args(argv)
    if args.cmd == "gap":
        return {"add": cmd_gap_add, "done": cmd_gap_done}[args.gap_cmd](args)
    return {"approve": cmd_approve, "check": cmd_check, "skeleton": cmd_skeleton, "gaps": cmd_gaps}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
