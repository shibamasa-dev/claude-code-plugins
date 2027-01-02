#!/bin/bash
# motion-video's storyboard never builds over an earlier version when a feedback file was deleted or renamed.
# No Chrome: MOTION_VIDEO_CHROME is a stand-in that records that it was started and exits, so "started" means the
# version check let the run through. The v<N>/ folders are placeholders (the check reads only their names).
set -u
. "$(dirname "$0")/lib.sh"
RENDER="$TESTS/../skills/motion-video/scripts/render.mjs"

command -v node >/dev/null || { row 'node is installed' no yes; exit 0; }
dir=$(mktemp -d "${TMPDIR:-/tmp}/creative-storyboard.XXXXXX")
trap 'rm -rf "$dir"' EXIT
printf '#!/bin/sh\ntouch "%s/started"\nexit 1\n' "$dir" >"$dir/chrome"
chmod +x "$dir/chrome"
export MOTION_VIDEO_CHROME="$dir/chrome"
SB="$dir/p/out/storyboard"

# project LATEST FEEDBACK...: a project built up to v<LATEST> that has these feedback files
project() {
  local latest=$1 v; shift
  rm -rf "$dir/p"; mkdir -p "$dir/p/feedback"
  echo 'export const meta = {};' >"$dir/p/video.js"
  for v in $(seq 1 "$latest"); do mkdir -p "$SB/v$v"; echo "version $v" >"$SB/v$v/cutsheet.html"; done
  [ "$latest" = 0 ] || echo "version $latest" >"$SB/cutsheet.html"
  for v in "$@"; do echo '{"cuts":{"s1":{"fb":"bigger","response":"scaled"}}}' >"$dir/p/feedback/$v"; done
}
tree() { (cd "$SB" && find . -type f | LC_ALL=C sort | while read -r f; do echo "$f"; cat "$f"; done | cksum); }
storyboard() {
  rm -f "$dir/started"
  node "$RENDER" storyboard "$dir/p" --work "$dir/work" >/dev/null 2>"$dir/err"; rc=$?
  started=$(yesno test -e "$dir/started")
}
# refused NAME FILE: the run stops before Chrome, names FILE and leaves out/storyboard/ as it was
refused() {
  local before; before=$(tree); storyboard
  row "$1: exit status" "$rc" 1
  row "$1: names $2 as missing" "$(yesno grep -qF "$2 is missing" "$dir/err")" yes
  row "$1: Chrome started" "$started" no
  row "$1: out/storyboard/ unchanged" "$(yesno test "$before" = "$(tree)")" yes
}

project 2
refused 'v2 built, feedback/v1.json deleted' feedback/v1.json
project 2 v1-old.json
refused 'v2 built, feedback/v1.json renamed' feedback/v1.json
project 3 v1.json
refused 'v3 built, feedback/v2.json deleted' feedback/v2.json

project 0; storyboard
row 'first build goes ahead' "$started" yes
project 1 v1.json; storyboard
row 'new feedback on v1 goes ahead' "$started" yes
project 2 v1.json; storyboard
row 're-run without new feedback goes ahead' "$started" yes
