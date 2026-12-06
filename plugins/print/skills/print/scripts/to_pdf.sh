#!/usr/bin/env bash
# Turns HTML / Markdown / text into a PDF with headless Chrome.
# Page numbers ("3 / 16") go at the bottom center through a CSS @page margin box.
# Chrome's own header and footer (file name, date) are removed with --no-pdf-header-footer.
# The file can come from anywhere, so the page runs no script and reaches no network: a Content-Security-Policy
# put first in the page allows only local files and data: URLs and no script at all, a page that may hold a meta
# refresh (which could move to another file, outside the policy) is refused, and Chrome sends every
# network request to a closed local port and resolves no host name. Chrome runs on a throwaway profile under
# the work directory, removed on exit, so the user's own Chrome profile is never opened.
#
# Usage: to_pdf.sh <input .html|.htm|.md|.markdown|.txt> <output.pdf> [--size A4] [--no-page-numbers]
# Exit codes: 0 success / 2 bad arguments / 3 no Chrome / 4 conversion failed / 5 refused (meta refresh)
set -euo pipefail

usage() { echo "Usage: $0 <input> <output.pdf> [--size A4] [--no-page-numbers]" >&2; exit 2; }
[ $# -ge 2 ] || usage
IN="$1"; OUT="$2"; shift 2
SIZE=""; NUMBERS=1
while [ $# -gt 0 ]; do
  case "$1" in
    --size) SIZE="${2:-}"; [ -n "$SIZE" ] || usage; shift 2 ;;
    --no-page-numbers) NUMBERS=0; shift ;;
    *) usage ;;
  esac
done
[ -f "$IN" ] || { echo "Input file not found: $IN" >&2; exit 2; }

find_chrome() {
  if [ -n "${CHROME:-}" ] && [ -x "$CHROME" ]; then echo "$CHROME"; return; fi
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
           "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    [ -x "$c" ] && { echo "$c"; return; }
  done
  for c in google-chrome google-chrome-stable chromium chromium-browser; do
    command -v "$c" >/dev/null 2>&1 && { command -v "$c"; return; }
  done
  return 1
}
CHROME_BIN="$(find_chrome)" || { echo "Chrome / Chromium not found, so HTML, Markdown and text cannot be turned into PDF. Stopping (set the CHROME environment variable to its path)" >&2; exit 3; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/print-to-pdf.XXXXXX")"
CPID=""
# Stop Chrome first (also on Ctrl-C), so nothing is still writing into the profile when it is removed
cleanup() {
  if [ -n "$CPID" ]; then kill "$CPID" 2>/dev/null || true; wait "$CPID" 2>/dev/null || true; fi
  rm -rf "$WORK"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
SRC_HTML="$WORK/page.html"

# Turn the input into HTML and inject the policy, the @page rule for page numbers (and the paper size when --size
# is given). HTML gets its own directory as <base>, so images and CSS on relative paths resolve.
# -I: don't import modules from the current directory or the user's site-packages.
python3 -I - "$IN" "$SRC_HTML" "$SIZE" "$NUMBERS" <<'PY'
import html, os, pathlib, re, shutil, subprocess, sys

src, dst, size, numbers = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1"
ext = os.path.splitext(src)[1].lower()
with open(src, encoding="utf-8", errors="replace") as f:
    text = f.read()

page_rules = []
if size:
    page_rules.append("size:%s;" % size)
if numbers:
    page_rules.append('@bottom-center{content:counter(page) " / " counter(pages);'
                      "font:9pt sans-serif;color:#444;}")
inject = "<style>@page{%s}</style>" % "".join(page_rules) if page_rules else ""
base = '<base href="%s/">' % pathlib.Path(os.path.dirname(os.path.abspath(src))).as_uri()
# A policy can't stop <meta http-equiv="refresh"> from moving to another page (a local file, say), which has no
# policy and could run scripts. Removing such tags can't be made safe (Python's parser and Chrome's can disagree, and
# cutting a tag out can join its neighbours into a new one), so refuse the page instead. The check runs on the
# entity-decoded text and needs no <meta> around it, so it matches whatever Chrome could read as a refresh; it also
# matches the phrase written as text, which is rare in a page to print.
REFRESH = re.compile(r"""http-equiv\s*=\s*["']?\s*refresh""", re.I)


def refuse_refresh(markup):
    if REFRESH.search(html.unescape(markup)):
        sys.stderr.write("Not converted: %s may hold a <meta http-equiv=\"refresh\">, which could load another file. "
                         "Remove it (or the text http-equiv=\"refresh\") from the file and try again\n" % src)
        sys.exit(5)


# No script, no frame, no object, no network: only local files, data: URLs and inline styles.
# A later policy in the document can only add restrictions, never lift these.
CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'none\'; '
       "style-src file: data: 'unsafe-inline'; img-src file: data:; font-src file: data:; media-src file: data:\">")

BODY_CSS = ("<style>body{font-family:sans-serif;line-height:1.6;}"
            "pre{white-space:pre-wrap;word-break:break-word;}"
            "table{border-collapse:collapse;}td,th{border:1px solid #999;padding:2px 6px;}"
            "tr,li,pre,img{break-inside:avoid;}</style>")

if ext in (".html", ".htm"):
    refuse_refresh(text)
    # Put it before anything else in the document (right after a doctype, which must stay first), so the policy
    # covers every script and request, and the document's own @page rules (margins, size) come later and win.
    # The parser moves these tags into <head> and ignores the document's own <head> tag after them.
    head = "<meta charset='utf-8'>" + CSP + base + inject
    # Only ASCII whitespace: the parser drops it, but other leading text (a no-break space) would start <body>
    # before the policy, and Chrome ignores a policy outside <head>
    m = re.match(r"\ufeff?[ \t\r\n\f]*(<!doctype[^>]*>)?", text, re.I)
    out = text[:m.end()] + head + text[m.end():]
elif ext in (".md", ".markdown"):
    title = html.escape(os.path.basename(src))
    pandoc = shutil.which("pandoc")
    body = None
    if pandoc:
        r = subprocess.run([pandoc, "-f", "gfm", "-t", "html", src],
                           capture_output=True, text=True)
        if r.returncode == 0:
            body = r.stdout
            refuse_refresh(body)  # pandoc passes raw HTML through
    if body is None:
        # Without pandoc it stays preformatted text (no script runs, so nothing can render it in the page)
        body = "<pre>%s</pre>" % html.escape(text)
    out = ("<!doctype html><html><head><meta charset='utf-8'>%s<title>%s</title>%s%s%s</head>"
           "<body>%s</body></html>") % (CSP, title, base, BODY_CSS, inject, body)
else:
    out = ("<!doctype html><html><head><meta charset='utf-8'>%s%s%s</head>"
           "<body><pre>%s</pre></body></html>") % (CSP, BODY_CSS, inject, html.escape(text))

with open(dst, "w", encoding="utf-8") as f:
    f.write(out)
PY

mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
# Network off: every request goes to a closed port on this machine (<-loopback> sends localhost there too, which
# Chrome otherwise never proxies) and no host name resolves. A throwaway profile, removed by cleanup.
# Chrome sometimes does not exit after writing the PDF when given --user-data-dir (seen on macOS 2026-10-08), so
# stop waiting once it reports the file written, and stop it after 90 seconds anyway (macOS has no timeout command)
LOG="$WORK/chrome.log"
"$CHROME_BIN" --headless=new --disable-gpu --no-pdf-header-footer --virtual-time-budget=15000 \
  --user-data-dir="$WORK/profile" --no-first-run --no-default-browser-check --disable-extensions \
  --disable-background-networking --disable-component-update --disable-sync --disable-breakpad \
  --proxy-server=127.0.0.1:9 --proxy-bypass-list='<-loopback>' --host-resolver-rules='MAP * ~NOTFOUND' \
  --print-to-pdf="$OUT" "file://$SRC_HTML" >"$LOG" 2>&1 &
CPID=$!
for _ in $(seq 1 360); do
  kill -0 "$CPID" 2>/dev/null || break
  grep -q "bytes written to file" "$LOG" 2>/dev/null && { sleep 0.5; break; }
  sleep 0.25
done
kill "$CPID" 2>/dev/null || true
wait "$CPID" 2>/dev/null || true
CPID=""
[ -s "$OUT" ] || { echo "Could not convert to PDF: $IN" >&2; exit 4; }
echo "$OUT"
