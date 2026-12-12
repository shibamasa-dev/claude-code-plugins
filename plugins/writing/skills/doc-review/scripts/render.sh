#!/usr/bin/env bash
# Render an HTML page to an image, to look at its figures.
# Usage: render.sh <page.html> <out.png> [width, default 1200] [height, default 4000] [top, default 0]
#   With a top offset, only the part from that many px below the top of the page, height px tall, is captured.
#   Render the whole page once to find the figures, then each figure on its own, at full size.
# Give it the built page, not a figure on its own: colors and spacing often come from the page.
# A browser may fail to start inside a sandbox; then run it outside.
# CHROME names the browser when it is not in one of the usual places.
set -euo pipefail
if [ $# -lt 2 ]; then
  echo "usage: $0 <page.html> <out.png> [width] [height] [top]" >&2
  exit 2
fi
src="$1"; out="$2"; width="${3:-1200}"; height="${4:-4000}"; top="${5:-0}"

chrome="${CHROME:-}"
[ -n "$chrome" ] || for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
         "/Applications/Chromium.app/Contents/MacOS/Chromium" \
         google-chrome google-chrome-stable chromium chromium-browser; do
  if [ -x "$c" ] || command -v "$c" >/dev/null 2>&1; then chrome="$c"; break; fi
done
if [ -z "$chrome" ]; then
  echo "No Chrome or Chromium found: the figures were not rendered." >&2
  exit 1
fi

[ -f "$src" ] || { echo "no such file: $src" >&2; exit 1; }
case "$width$height$top" in *[!0-9]*) echo "width, height and top are integers" >&2; exit 2 ;; esac
# Encode the path as a URL, so a path with quotes or spaces is never written into HTML as it is
url="$(python3 -c 'import os, sys, urllib.parse; print("file://" + urllib.parse.quote(os.path.abspath(sys.argv[1])))' "$src")"
out="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"

work="$(mktemp -d "${TMPDIR:-/tmp}/doc-review-render.XXXXXX")"
trap 'rm -rf "$work"' EXIT
if [ "$top" != "0" ]; then
  # Put the page in a frame shifted up, so only the part below the offset is captured
  cat > "$work/crop.html" <<EOF
<!doctype html><meta charset="utf-8">
<style>html,body{margin:0;overflow:hidden}iframe{border:0;display:block;width:${width}px;height:$((top + height))px;margin-top:-${top}px}</style>
<iframe src="$url"></iframe>
EOF
  url="file://$work/crop.html"
fi
# The page may come from someone else: a fresh profile keeps its scripts away from other local files
"$chrome" --headless=new --disable-gpu --no-first-run --hide-scrollbars \
  --user-data-dir="$work/profile" --window-size="$width,$height" \
  --screenshot="$work/shot.png" "$url" >/dev/null 2>&1 || true

# Only an image this run made counts: an old file at the output path must not pass for the current page
if [ ! -s "$work/shot.png" ]; then
  echo "rendering failed: no image was made, $out is left as it was. Inside a sandbox, run it outside." >&2
  exit 1
fi
mv "$work/shot.png" "$out"
echo "$out"
