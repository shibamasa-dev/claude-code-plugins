#!/usr/bin/env python3
"""Structural checks for doc-flow: the outline gate, the document against its approved outline, and the
argument skeleton for the fresh reader.

Usage:
  doccheck.py approve  <outline.md> [--date YYYY-MM-DD]   validate the outline, then record the approval
  doccheck.py check    <document.md> --outline <outline.md>
  doccheck.py skeleton <document.md> --outline <outline.md> [--full N ...]

Output of check: one line per finding, "fail <id>: ..." or "report <id>: ...". The ids are stable and are what
callers and tests rely on; the text after the colon is for people.
Exit status: 0 no failures, 1 at least one failure, 2 a file could not be read or the arguments are wrong.

Fail ids: approval, outline, figures-zero, chapters.
Report ids: chapter-wording, figure-list, conclusion-chapter, conclusion-first-chapter, changes-after-approval,
prose-chars, tables, headings, figures, prose-per-figure.

Stdlib only; Python 3.9 or later.
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
import unicodedata

SHAPES = ("consult", "compare", "problem-target", "inform")
ROLES = ("context", "analysis", "judgment", "information", "appendix")
CLAIM_ROLES = ("analysis", "judgment")  # roles whose claim must be one that could turn out wrong
REQUIRED_KEYS = ("type", "shape", "question", "reader", "after reading", "scope", "playbook")
CONCLUSION_KEYS = ("conclusion", "would change if")  # not required for inform
# The argument fields: the approval covers these and the chapters' roles and claims, nothing else. Heading wording,
# figures, clippings and the Changes after approval section can change without a new approval.
HASH_KEYS = ("shape", "question", "reader", "after reading", "scope", "conclusion", "would change if", "figures")
FIGURES_NONE = re.compile(r"^none\s*\(\s*\S.*\)$", re.I)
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
    fields["chapters"] = [[norm(c["role"]).lower(), re.sub(r"\s+", " ", norm(c["claim"]))] for c in o["chapters"]]
    data = json.dumps(fields, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:12]


def parse_outline(text):
    out = {"keys": {}, "chapters": [], "figures": [], "changes": [], "applied": []}
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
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


def outline_problems(o):
    k = o["keys"]
    shape = k.get("shape", "")
    required = REQUIRED_KEYS + (CONCLUSION_KEYS if shape != "inform" else ())
    probs = ["missing '%s'" % key for key in required if not k.get(key)]
    if shape and shape not in SHAPES:
        probs.append("shape '%s' is not one of %s" % (shape, ", ".join(SHAPES)))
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
    fenced mermaid blocks. Blockquotes are not counted (documents use them for leads and asides)."""
    mermaid = mermaid_blocks(text)
    prose = strip_fences(text)
    figures = len(re.findall(r"<figure\b", prose, re.I))
    rest = re.sub(r"<figure\b.*?</figure>", "", prose, flags=re.I | re.S)
    images = len(re.findall(r"!\[[^\]]*\]\([^)]+\)", rest))
    loose = len(re.findall(r"<(?:img|svg)\b", rest, re.I))
    return mermaid + figures + images + loose


def prose_chars(text):
    t = strip_fences(text)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<figure\b.*?</figure>", "", t, flags=re.I | re.S)
    t = re.sub(r"<svg\b.*?</svg>", "", t, flags=re.I | re.S)
    kept = []
    for line in t.splitlines():
        s = line.strip()
        if not s or s.startswith("|") or s.startswith("#"):
            continue
        s = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", s)
        s = re.sub(r"<[^>]+>", "", s)
        kept.append(s)
    return len(re.sub(r"\s", "", "".join(kept)))


def count_tables(text):
    return len(re.findall(r"^\s*\|.*\|\s*\n\s*\|\s*:?-{3,}", strip_fences(text), re.M))


def count_headings(text):
    t = strip_fences(text)
    return len(re.findall(r"^##\s+\S", t, re.M)), len(re.findall(r"^###\s+\S", t, re.M))


# ---------- commands ----------

def cmd_approve(args):
    text = read(args.outline)
    o = parse_outline(text)
    probs = outline_problems(o)
    if probs:
        for p in probs:
            print("fail outline: %s" % p)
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
    otext, dtext = read(args.outline), visible(read(args.document))
    o = parse_outline(otext)
    k = o["keys"]
    fails, reports = [], []

    m = APPROVED.search(otext)
    approved = bool(m) and m.group(2) == argument_hash(o)
    if not m:
        fails.append(("approval", "the outline has no approved: line (run approve after the user says yes)"))
    elif not approved:
        fails.append(("approval", "the argument changed after approval on %s (shape, question, reader, scope, "
                      "conclusion, what would change it, figures, or a chapter's role or claim); get it approved "
                      "again" % m.group(1)))
    for p in outline_problems(o):
        fails.append(("outline", p))

    prose = strip_fences(dtext)
    found = [f for f in o["figures"] if f["ref"] and f["ref"] in prose]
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
                      if anchor in norm("\n".join([c["heading"]] + c["lines"]))), None)
        cc = k.get("conclusion chapter", "")
        if first is None:
            reports.append(("conclusion-chapter", "the conclusion anchor '%s' is not in the document" % anchor))
        else:
            reports.append(("conclusion-first-chapter", str(first)))
            if re.fullmatch(r"[0-9]+", cc) and first != int(cc):
                reports.append(("conclusion-chapter", "the conclusion anchor first appears in chapter %d, the "
                                "outline names chapter %s (0 is the lead)" % (first, cc)))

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


def first_paragraph(lines):
    block = []
    lines = re.sub(r"<!--.*?-->", "", strip_fences("\n".join(lines)), flags=re.S).splitlines()
    for line in lines:
        s = line.strip()
        if not s:
            if block:
                break
            continue
        if s.startswith(("|", "<", "!", ">", "#")):
            if block:
                break
            continue
        block.append(s)
    return " ".join(block)


def cmd_skeleton(args):
    o = parse_outline(read(args.outline))
    dtext = visible(read(args.document))
    title, chapters = split_document(dtext)
    full = set(args.full or [])
    bad = sorted(n for n in full if not 1 <= n < len(chapters))
    if bad:
        print("error: --full %s: the document has chapters 1..%d" % (bad[0], len(chapters) - 1), file=sys.stderr)
        return 2
    k = o["keys"]
    out = ["# %s" % title, "", "Reader: %s" % k.get("reader", ""),
           "After reading: %s" % k.get("after reading", ""), ""]
    for i, ch in enumerate(chapters):
        if i:
            out.append("## %s" % ch["heading"] + (" (full text)" if i in full else ""))
        raw = "\n".join(ch["lines"])
        listed = [f for f in o["figures"] if f["ref"] and f["ref"] in strip_fences(raw)]
        if i in full:  # the body as written, without writer comments; listed figures still named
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
        first = first_paragraph(sub[0])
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
    args = ap.parse_args(argv)
    return {"approve": cmd_approve, "check": cmd_check, "skeleton": cmd_skeleton}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
