#!/usr/bin/env python3
"""Structural checks for doc-flow: the outline gate, the document against its approved outline, and the
argument skeleton for the fresh reader.

Usage:
  doccheck.py approve  <outline.md> [--date YYYY-MM-DD]   validate the outline, then record the approval
  doccheck.py check    <document.md> --outline <outline.md>
  doccheck.py skeleton <document.md> --outline <outline.md>

Output of check: one line per finding, "fail <id>: ..." or "report <id>: ...". The ids are stable and are what
callers and tests rely on; the text after the colon is for people.
Exit status: 0 no failures, 1 at least one failure, 2 a file could not be read or the arguments are wrong.

Fail ids: approval, outline, figures-zero, figure-list, chapters, conclusion-chapter.
Report ids: prose-chars, tables, headings, figures, prose-per-figure, conclusion-first-chapter.

Stdlib only; Python 3.9 or later.
"""
import argparse
import datetime
import hashlib
import re
import sys
import unicodedata

SHAPES = ("consult", "compare", "problem-target", "inform")
REQUIRED_KEYS = ("type", "shape", "reader", "after reading", "playbook")
CONCLUSION_KEYS = ("conclusion", "conclusion anchor", "conclusion chapter")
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


# ---------- outline ----------

def body_hash(text):
    """Hash of the outline without its approval line, so the approval goes stale when anything else changes."""
    lines = [ln.rstrip() for ln in APPROVED.sub("", text).splitlines()]
    return hashlib.sha256("\n".join(lines).strip().encode("utf-8")).hexdigest()[:12]


def parse_outline(text):
    out = {"keys": {}, "chapters": [], "figures": [], "applied": [], "has_figures": False}
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            out["has_figures"] = out["has_figures"] or section == "figures"
            continue
        if section is None:
            m = re.match(r"^[-*]\s*([A-Za-z][A-Za-z ]*?)\s*:\s*(.*)$", line)
            if m:
                out["keys"][m.group(1).lower()] = m.group(2).strip()
        elif section == "chapters":
            m = re.match(r"^\d+[.)]\s*(.+?)\s*\|\s*(.*)$", line)
            if m:
                out["chapters"].append({"heading": m.group(1).strip(), "claim": m.group(2).strip()})
            elif re.match(r"^\d+[.)]\s*\S", line):
                out["chapters"].append({"heading": re.sub(r"^\d+[.)]\s*", "", line), "claim": ""})
        elif section == "figures":
            m = re.match(r"^[-*]\s*(.+)$", line)
            if m:
                parts = [p.strip() for p in m.group(1).split("|")]
                out["figures"].append({"ref": parts[0], "kind": parts[1] if len(parts) > 1 else "",
                                       "what": parts[2] if len(parts) > 2 else ""})
        elif section.startswith("applied"):
            m = re.match(r"^[-*]\s*(.+)$", line)
            if m:
                out["applied"].append(m.group(1).strip())
    return out


def outline_problems(o):
    k = o["keys"]
    probs = ["missing '%s'" % key for key in REQUIRED_KEYS if not k.get(key)]
    shape = k.get("shape", "")
    if shape and shape not in SHAPES:
        probs.append("shape '%s' is not one of %s" % (shape, ", ".join(SHAPES)))
    if not o["chapters"]:
        probs.append("no chapters")
    for i, ch in enumerate(o["chapters"], 1):
        if not ch["claim"]:
            probs.append("chapter %d has no claim" % i)
    if shape != "inform":
        probs += ["missing '%s'" % key for key in CONCLUSION_KEYS if not k.get(key)]
        cc = k.get("conclusion chapter", "")
        if cc and not (re.fullmatch(r"[0-9]+", cc) and int(cc) <= len(o["chapters"])):
            probs.append("conclusion chapter '%s' is not 0..%d" % (cc, len(o["chapters"])))
    if not o["has_figures"]:
        probs.append("no Figures section (it may be empty)")
    for f in o["figures"]:
        if not f["ref"]:
            probs.append("a figure has no reference string")
        if f["kind"] not in ("figure", "clipping"):
            probs.append("figure '%s' has kind '%s' (figure or clipping)" % (f["ref"], f["kind"]))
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
    mermaid = len(re.findall(r"^\s*(?:```|~~~)\s*mermaid\b", text, re.M))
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
    probs = outline_problems(parse_outline(text))
    if probs:
        for p in probs:
            print("fail outline: %s" % p)
        return 1
    date = args.date or datetime.date.today().isoformat()
    body = APPROVED.sub("", text).rstrip() + "\n"
    new = body + "\napproved: %s %s\n" % (date, body_hash(body))
    with open(args.outline, "w", encoding="utf-8") as f:
        f.write(new)
    print("approved: %s %s" % (date, body_hash(body)))
    return 0


def cmd_check(args):
    otext, dtext = read(args.outline), read(args.document)
    o = parse_outline(otext)
    k = o["keys"]
    fails, reports = [], []

    m = APPROVED.search(otext)
    if not m:
        fails.append(("approval", "the outline has no approved: line (run approve after the user says yes)"))
    elif m.group(2) != body_hash(otext):
        fails.append(("approval", "the outline changed after it was approved (approved %s); get it approved again"
                      % m.group(1)))
    for p in outline_problems(o):
        fails.append(("outline", p))

    found = [f for f in o["figures"] if f["ref"] and f["ref"] in dtext]
    missing = [f for f in o["figures"] if f not in found]
    embeds = standard_embeds(dtext)
    figures = len(found) if found else embeds
    if figures == 0:
        fails.append(("figures-zero", "no figure or source clipping in the document"))
    for f in missing:
        fails.append(("figure-list", "'%s' from the figure list is not in the document" % f["ref"]))

    title, chapters = split_document(dtext)
    got = [c["heading"] for c in chapters[1:]]
    want = [c["heading"] for c in o["chapters"]]
    if [heading_key(h) for h in got] != [heading_key(h) for h in want]:
        fails.append(("chapters", "document chapters %s differ from the outline %s" % (got, want)))

    anchor = norm(k.get("conclusion anchor", ""))
    if k.get("shape") != "inform" and anchor:
        first = next((i for i, c in enumerate(chapters)
                      if anchor in norm("\n".join([c["heading"]] + c["lines"]))), None)
        cc = k.get("conclusion chapter", "")
        if first is None:
            fails.append(("conclusion-chapter", "the conclusion anchor '%s' is not in the document" % anchor))
        else:
            reports.append(("conclusion-first-chapter", str(first)))
            if re.fullmatch(r"[0-9]+", cc) and first != int(cc):
                fails.append(("conclusion-chapter", "the conclusion anchor first appears in chapter %d, the outline "
                              "puts the conclusion in chapter %s (0 is the lead)" % (first, cc)))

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
    dtext = read(args.document)
    title, chapters = split_document(dtext)
    k = o["keys"]
    out = ["# %s" % title, "", "Reader: %s" % k.get("reader", ""),
           "After reading: %s" % k.get("after reading", ""), ""]
    for i, ch in enumerate(chapters):
        if i:
            out.append("## %s" % ch["heading"])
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
        raw = "\n".join(ch["lines"])
        text = strip_fences(raw)
        listed = [f for f in o["figures"] if f["ref"] and f["ref"] in raw]
        for f in listed:
            out.append("[%s: %s]" % (f["kind"], f["what"] or f["ref"]))
        for alt, src in re.findall(r"!\[([^\]]+)\]\(([^)]+)\)", text):
            if not any(f["ref"] in src or f["ref"] == alt for f in listed):  # a listed figure is shown once
                out.append("[figure: %s]" % alt)
        for cap in re.findall(r"<figcaption[^>]*>(.*?)</figcaption>", text, re.S | re.I):
            out.append("[figure: %s]" % re.sub(r"<[^>]+>|\s+", " ", cap).strip())
        for _ in re.findall(r"^\s*(?:```|~~~)\s*mermaid\b", raw, re.M):
            out.append("[figure: Mermaid diagram]")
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
    args = ap.parse_args(argv)
    return {"approve": cmd_approve, "check": cmd_check, "skeleton": cmd_skeleton}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
