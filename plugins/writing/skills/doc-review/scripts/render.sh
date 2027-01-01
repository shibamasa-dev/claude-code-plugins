#!/usr/bin/env bash
# Render an HTML page to an image, to look at its figures.
# Usage: render.sh <page.html> <out.png> [width, default 1200] [height, default 4000] [top] [whole height, default 4000]
#   Without a top, the page is rendered in a window width x height. When the image ends before the page does,
#   render it again taller.
#   With a top, only the part from that many px below the top of the page, height px tall, is captured. The page
#   keeps the viewport of the whole render (whole height), so parts sized in vh stay where the whole render had them.
#   Render the whole page once to find the figures, then each figure on its own, at full size.
#   Under 500 px wide (a phone), the page is laid out in a frame of that width: Chrome itself lays a page out no
#   narrower than 500 px and cuts the image at the width asked for.
# Give it the built page, not a figure on its own: colors and spacing often come from the page.
# A browser may fail to start inside a sandbox; then run it outside.
# CHROME names the browser when it is not in one of the usual places.
set -euo pipefail
if [ $# -lt 2 ]; then
  echo "usage: $0 <page.html> <out.png> [width] [height] [top] [whole height]" >&2
  exit 2
fi
src="$1"; out="$2"; width="${3:-1200}"; height="${4:-4000}"; top="${5:-}"; view="${6:-4000}"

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
case "$width$height$top$view" in *[!0-9]*) echo "width, height, top and whole height are integers" >&2; exit 2 ;; esac
if [ -z "$top" ] && [ "$width" -lt 500 ]; then top=0; view="$height"; fi
if [ -n "$top" ] && [ $((top + height)) -gt "$view" ]; then
  echo "top + height ($((top + height))) is below the whole render ($view px): give the whole render's height as the 6th argument" >&2
  exit 2
fi
# Encode the path as a URL, so a path with quotes or spaces is never written into HTML as it is
url="$(python3 -c 'import os, sys, urllib.parse; print("file://" + urllib.parse.quote(os.path.abspath(sys.argv[1])))' "$src")"
out="$(cd "$(dirname "$out")" && pwd)/$(basename "$out")"

work="$(mktemp -d "${TMPDIR:-/tmp}/doc-review-render.XXXXXX")"
trap 'rm -rf "$work"' EXIT
if [ -n "$top" ]; then
  # Put the page in a frame as tall as the whole render, shifted up, so only the part below the offset is captured
  cat > "$work/crop.html" <<EOF
<!doctype html><meta charset="utf-8">
<style>html,body{margin:0;overflow:hidden}iframe{border:0;display:block;width:${width}px;height:${view}px;margin-top:-${top}px}</style>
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
