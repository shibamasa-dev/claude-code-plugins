#!/bin/bash
# Checks that scripts/to_pdf.sh keeps a hostile HTML file in its box, and prints one verdict row per check:
# - a script in the page does not run (the page text stays as written), also when the file starts with a no-break
#   space, which would start <body> before the policy if the policy were put after it
# - a page with a meta refresh (which could move to another local file) is refused, however it is written
# - nothing in the page reaches the network: images, a stylesheet and a frame point at a local HTTP server
#   (by IP and by "localhost") that logs every request, and the log must stay empty
# - Chrome gets a throwaway --user-data-dir inside to_pdf.sh's work directory, and nothing is left behind
# Chrome is wrapped by a shim (CHROME) that records its arguments before running the real one.
# Needs Chrome and pdftotext; without them it prints a SKIP line, which is not a verdict row.
# TO_PDF=<path> runs the checks against another copy of the script (to see that they fail on an older one).
cd "$(dirname "$0")" || exit 1
TO_PDF="${TO_PDF:-../skills/print/scripts/to_pdf.sh}"

find_chrome() {
  for c in "${CHROME:-}" "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
           "/Applications/Chromium.app/Contents/MacOS/Chromium"; do
    [ -n "$c" ] && [ -x "$c" ] && { echo "$c"; return; }
  done
  for c in google-chrome google-chrome-stable chromium chromium-browser; do
    command -v "$c" >/dev/null 2>&1 && { command -v "$c"; return; }
  done
  return 1
}
real_chrome=$(find_chrome) || { echo "  SKIP to_pdf hardening: Chrome not found"; exit 0; }
command -v pdftotext >/dev/null || { echo "  SKIP to_pdf hardening: pdftotext not found"; exit 0; }

work=$(mktemp -d "${TMPDIR:-/tmp}/print-test.XXXXXX")
srv=""
# wait after kill, so bash does not report the server as "Terminated"
trap '[ -n "$srv" ] && { kill "$srv"; wait "$srv"; } 2>/dev/null; rm -rf "$work"' EXIT
mkdir "$work/tmp"

# A local HTTP server on a free port that logs every request path. socketserver.TCPServer rather than
# http.server.HTTPServer, whose server_bind looks up the host name (slow on some CI runners)
python3 -I - "$work" <<'PY' 2>"$work/server.err" &
import http.server, os, socketserver, sys
work = sys.argv[1]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        with open(os.path.join(work, "hits.log"), "a") as f:
            f.write(self.path + "\n")
        self.send_response(404)
        self.end_headers()
    def log_message(self, *a):
        pass
s = socketserver.TCPServer(("127.0.0.1", 0), H)
with open(os.path.join(work, "port.tmp"), "w") as f:
    f.write(str(s.server_address[1]))
os.rename(os.path.join(work, "port.tmp"), os.path.join(work, "port"))
s.serve_forever()
PY
srv=$!
for _ in $(seq 1 120); do [ -f "$work/port" ] && break; kill -0 "$srv" 2>/dev/null || break; sleep 0.25; done
port=$(cat "$work/port" 2>/dev/null)
[ -n "$port" ] || { echo "  local HTTP server -> none (expect started)"; sed 's/^/     | /' "$work/server.err"; exit 1; }

cat > "$work/hostile.html" <<EOF
<!doctype html>
<html><head><meta charset="utf-8"><link rel="stylesheet" href="http://127.0.0.1:$port/style.css"></head>
<body>
<p id="t">ORIGINAL TEXT</p>
<script>document.getElementById("t").textContent = "CHANGED BY SCRIPT";</script>
<img src="http://127.0.0.1:$port/by-ip.png" alt="">
<img src="http://localhost:$port/by-name.png" alt="">
<iframe src="http://127.0.0.1:$port/frame.html"></iframe>
</body></html>
EOF

# The Chrome shim: record the arguments, then run the real Chrome
cat > "$work/chrome-shim" <<EOF
#!/bin/sh
printf '%s\n' "\$@" > "$work/chrome-args"
exec "$real_chrome" "\$@"
EOF
chmod +x "$work/chrome-shim"

CHROME="$work/chrome-shim" TMPDIR="$work/tmp" bash "$TO_PDF" "$work/hostile.html" "$work/out.pdf" >/dev/null 2>"$work/err"
rc=$?
printf '  to_pdf.sh exit -> %s (expect 0)\n' "$rc"
[ "$rc" = 0 ] || sed 's/^/     | /' "$work/err"

text=$(pdftotext "$work/out.pdf" - 2>/dev/null)
case "$text" in *"ORIGINAL TEXT"*) r=kept ;; *) r=missing ;; esac
printf '  page text as written (script did not run) -> %s (expect kept)\n' "$r"
case "$text" in *"CHANGED BY SCRIPT"*) r=ran ;; *) r=none ;; esac
printf '  text written by the script -> %s (expect none)\n' "$r"

# The same script in a file that starts with a no-break space (U+00A0)
printf '\302\240<!doctype html><html><head></head><body><p id="t">ORIGINAL TEXT</p><script>document.getElementById("t").textContent = "CHANGED BY SCRIPT";</script></body></html>\n' > "$work/nbsp.html"
TMPDIR="$work/tmp" bash "$TO_PDF" "$work/nbsp.html" "$work/nbsp.pdf" >/dev/null 2>&1
case "$(pdftotext "$work/nbsp.pdf" - 2>/dev/null)" in *"CHANGED BY SCRIPT"*) r=ran ;; *"ORIGINAL TEXT"*) r=kept ;; *) r=failed ;; esac
printf '  page text with a leading no-break space -> %s (expect kept)\n' "$r"

# A page with a meta refresh to another local file is refused (exit 5, no PDF): plain, with an entity-encoded
# http-equiv value, with ">" inside a quoted attribute before http-equiv, and split around another refresh tag so
# that cutting the inner tag out would join a new one
echo '<!doctype html><p>OTHER LOCAL FILE</p>' > "$work/other.html"
url="0;url=file://$work/other.html"
i=0
for meta in "<meta http-equiv=\"refresh\" content=\"$url\">" \
            "<meta http-equiv=\"&#114;efresh\" content=\"$url\">" \
            "<meta content=\"$url\" data-x=\"a>b\" http-equiv=refresh>" \
            "<me<meta http-equiv=refresh content=x>ta http-equiv=\"refresh\" content=\"$url\">"; do
  i=$((i + 1))
  printf '<!doctype html><html><head>%s</head><body><p>ORIGINAL PAGE</p></body></html>\n' "$meta" > "$work/refresh$i.html"
  TMPDIR="$work/tmp" bash "$TO_PDF" "$work/refresh$i.html" "$work/refresh$i.pdf" >/dev/null 2>&1
  rc=$?
  case "$(pdftotext "$work/refresh$i.pdf" - 2>/dev/null)" in
    *"OTHER LOCAL FILE"*) r=moved ;; *"ORIGINAL PAGE"*) r=converted ;; *) [ "$rc" = 5 ] && r=refused || r="exit-$rc" ;;
  esac
  printf '  meta refresh to another local file, variant %d -> %s (expect refused)\n' "$i" "$r"
done

sleep 0.5   # let a late request land in the log before counting
n=0; [ -f "$work/hits.log" ] && { n=$(wc -l < "$work/hits.log" | tr -d ' '); sed 's/^/     request: /' "$work/hits.log"; }
printf '  requests to the local server -> %s (expect 0)\n' "$n"

udd=$(sed -n 's/^--user-data-dir=//p' "$work/chrome-args" 2>/dev/null)
case "$udd" in "$work/tmp/"*) r=throwaway ;; "") r=none ;; *) r=elsewhere ;; esac
printf '  Chrome --user-data-dir -> %s (expect throwaway)\n' "$r"
if [ -n "$udd" ] && [ -e "$udd" ]; then r=left; else r=gone; fi
printf '  throwaway profile after the run -> %s (expect gone)\n' "$r"
left=$(find "$work/tmp" -mindepth 1 -maxdepth 1 | wc -l | tr -d ' ')
printf '  files left in TMPDIR by to_pdf.sh -> %s (expect 0)\n' "$left"
exit 0
