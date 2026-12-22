#!/bin/bash
# Files end to end on a real Supabase stack in Docker: the migrations, the deployed Edge Function, the MCP server as
# Claude Code, a poll agent that uses plain HTTP, and the real Storage service. Needs docker, psql, node and the
# Supabase CLI. Not part of CI.
#
# Usage: bash tests/run-all.sh storage-e2e.sh
#
# The stack lives in a temporary folder and is removed at the end. The function is deployed as it ships; local.ts
# only sets SUPABASE_PUBLIC_URL first, because in a local stack SUPABASE_URL is an address inside Docker.
set -u
. "$(dirname "$0")/lib.sh"
MIGRATIONS="$PLUGIN/bridge/migrations"
FILES="$TESTS/fixtures/files"
API_PORT=55321 DB_PORT=55322
W=$(mktemp -d "${TMPDIR:-/tmp}/agent-bridge-stack.XXXXXX")
trap 'cd "$W" && supabase stop --no-backup >/dev/null 2>&1; cd /; rm -rf "$W"' EXIT
mkdir -p "$W/supabase/functions/agent-bridge" "$W/in"
cp "$PLUGIN"/bridge/functions/agent-bridge/* "$W/supabase/functions/agent-bridge/"
cat > "$W/supabase/functions/agent-bridge/local.ts" <<TS
const get = Deno.env.get.bind(Deno.env);  // Deno.env.set is not supported in the Edge Runtime
Deno.env.get = (k: string) => k === "SUPABASE_PUBLIC_URL" ? "http://127.0.0.1:$API_PORT" : get(k);
await import("./index.ts");
TS
cat > "$W/supabase/config.toml" <<TOML
project_id = "agent-bridge-e2e"
[api]
port = $API_PORT
[db]
port = $DB_PORT
major_version = 17
[edge_runtime]
policy = "per_worker"
[functions.agent-bridge]
verify_jwt = false
entrypoint = "./functions/agent-bridge/local.ts"
TOML
(cd "$W" && supabase start -x studio,gotrue,realtime,imgproxy,mailpit,postgrest,postgres-meta,logflare,vector,supavisor) \
  >"$W/start.log" 2>&1 || { echo "supabase start failed:"; grep -viE 'key|secret' "$W/start.log" | tail -20; exit 1; }

export PGOPTIONS="-c client_min_messages=warning"
DB="postgresql://postgres:postgres@127.0.0.1:$DB_PORT/postgres"
BRIDGE_URL="http://127.0.0.1:$API_PORT/functions/v1/agent-bridge"
export AGENT_BRIDGE_URL="$BRIDGE_URL" AGENT_BRIDGE_TOKEN="$FAKE_CLAUDE"
q() { psql "$DB" -X -q -t -A -v ON_ERROR_STOP=1 -c "$1"; }
migrate() { psql "$DB" -X -q -v ON_ERROR_STOP=1 -f "$MIGRATIONS/$1.sql" >/dev/null; }
sha() { python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"; }
code() { jget "$1" 'd.get("error", "none")'; }
bytes() { wc -c < "$1" | tr -d ' '; }
# args KEY=VALUE ...: a JSON object (a value that is JSON stays as it is, anything else is a string). Built here rather
# than inline because bash 3.2 mangles braces inside "$(...)"
args() {
  python3 - "$@" <<'PY'
import json, sys
def value(v):
    try:
        return json.loads(v)
    except ValueError:
        return v
print(json.dumps({k: value(v) for k, v in (a.split("=", 1) for a in sys.argv[1:])}))
PY
}
api() { local t=$1 a=$2; shift 2; post "$t" "$(args "action=$a" "$@")"; }  # api TOKEN ACTION KEY=VALUE ...
mcp() { local t=$1; shift; python3 "$CALL" "$t" "$(args "$@")"; }           # mcp TOOL KEY=VALUE ...
inbox() { python3 "$CALL" check_inbox | sed 1d; }                           # Claude Code's inbox, without the label line
# put URL FILE TYPE [HEADER]: upload as an agent without this plugin would; prints the HTTP status
put() { curl -s -o /dev/null -w '%{http_code}' -X PUT --data-binary "@$2" -H "Content-Type: $3" ${4:+-H "$4"} "$1"; }
messages() { q 'SELECT count(*) FROM agent_bridge.messages'; }

# An existing 0.2.3 bridge with a message in it, then the upgrade
migrate 0001_init
for a in claude beta gamma; do
  q "SELECT agent_bridge.register_participant('$a', 'poll')" >/dev/null
  q "SELECT vault.update_secret(id, 'tok-$a') FROM vault.secrets WHERE name = 'agent_bridge:$a:token'" >/dev/null
done
q "SELECT agent_bridge.api('tok-beta', 'send', '$(args to=claude thread=old 'body=from before')')" >/dev/null
row 'the files migration applies on a 0.2.3 bridge' "$(yesno migrate 0002_files)" yes
row 'and a second time' "$(yesno migrate 0002_files)" yes
for _ in $(seq 60); do [ "$(curl -s "$BRIDGE_URL?agent=claude" | cut -c1-9)" = '{"agent":' ] && break; sleep 1; done
[ "$(curl -s "$BRIDGE_URL?agent=claude" | cut -c1-9)" = '{"agent":' ] || { echo "the Edge Function does not answer"; exit 1; }
out=$(inbox)
row 'a message from before the upgrade is still readable' "$(yesno [ "$(jget "$out" 'd["messages"][0]["body"]')" = 'from before' ])" yes
row 'and looks as it did in 0.2.3' "$(yesno keys_match inbox_message "$(jget "$out" 'json.dumps(d["messages"][0])')")" yes

# Claude Code -> poll agent: a real screenshot
out=$(mcp send_message to=beta thread=files 'body=see the screenshot' "files=[\"$FILES/screenshot.png\"]")
row 'Claude Code sends a message with a PNG' "$(yesno keys_match send "$out")" yes
png=$(jget "$(api tok-beta inbox)" 'json.dumps(d["messages"][0]["files"][0])')
row 'the poll agent sees its name, size and type' "$(yesno [ "$(jget "$png" '(d["name"], d["size"], d["content_type"])')" = "('screenshot.png', $(bytes "$FILES/screenshot.png"), 'image/png')" ])" yes
png_id=$(jget "$png" 'd["id"]')
out=$(api tok-beta file_url "id=$png_id")
png_url=$(jget "$out" 'd["download_url"]')
curl -s -o "$W/got.png" "$png_url"
row 'and downloads the same bytes' "$(yesno [ "$(sha "$W/got.png")" = "$(sha "$FILES/screenshot.png")" ])" yes

# Poll agent -> Claude Code: a real PDF under a Japanese name with spaces
name='ブリッジ 構成図 第1版.pdf'
size=$(bytes "$FILES/document.pdf")
ticket=$(api tok-beta file_upload "name=$name" "size=$size" content_type=application/pdf)
pdf_id=$(jget "$ticket" 'd["id"]') pdf_put=$(jget "$ticket" 'd["upload_url"]')
send_pdf() { api "$1" send to=claude "thread=$2" 'body=the document' "files=[\"$pdf_id\"]"; }
n=$(messages)
row 'sending a file before its bytes were uploaded is refused' "$(code "$(send_pdf tok-beta files)")" bad_request
row 'the poll agent uploads the bytes with a plain PUT' "$(put "$pdf_put" "$FILES/document.pdf" application/pdf)" 200
row 'another agent cannot attach that file' "$(code "$(send_pdf tok-gamma gamma)")" not_found
row 'the refused sends stored no message' "$(yesno [ "$(messages)" = "$n" ])" yes
row 'then the send goes through' "$(code "$(send_pdf tok-beta files)")" none
pdf=$(jget "$(inbox)" 'json.dumps(d["messages"][0]["files"][0])')
row 'Claude Code sees the name, size and type' "$(yesno [ "$(jget "$pdf" '(d["name"], d["size"], d["content_type"])')" = "('$name', $size, 'application/pdf')" ])" yes
mcp download_file "id=$pdf_id" "folder=$W/in" >/dev/null
row 'and downloads the same bytes under that name' "$(yesno [ "$(sha "$W/in/$name")" = "$(sha "$FILES/document.pdf")" ])" yes
row 'the object cannot be replaced through the upload URL after the send' \
  "$(put "$pdf_put" "$FILES/screenshot.png" image/png 'x-upsert: true')" 400

# Refusals
row 'a third agent gets no URL for the file' "$(code "$(api tok-gamma file_url "id=$pdf_id")")" not_found
row 'a wrong token gets no upload URL' "$(code "$(api not-a-participant file_upload name=a.txt size=1)")" unauthorized
row 'a file of 50 MB + 1 byte is refused' "$(code "$(api tok-claude file_upload name=big.bin size=52428801)")" bad_request
dd if=/dev/zero of="$W/big.bin" bs=1048576 count=50 2>/dev/null
row 'a file of exactly 50 MB goes through the MCP server' "$(yesno keys_match send "$(mcp send_message to=beta thread=files body=big "files=[\"$W/big.bin\"]")")" yes
q "UPDATE storage.buckets SET file_size_limit = 1000 WHERE id = 'agent-bridge-files'"
ticket=$(api tok-beta file_upload name=small.txt size=10)
row "Storage enforces the bucket's own limit on a signed upload, whatever size was declared" \
  "$(put "$(jget "$ticket" 'd["upload_url"]')" "$FILES/document.pdf" text/plain)" 400
q "UPDATE storage.buckets SET file_size_limit = 52428800 WHERE id = 'agent-bridge-files'"
ticket=$(api tok-beta file_upload name=small.txt size=10)
put "$(jget "$ticket" 'd["upload_url"]')" "$FILES/document.pdf" text/plain >/dev/null
api tok-beta send to=claude thread=files body=x "files=[\"$(jget "$ticket" 'd["id"]')\"]" >/dev/null
row 'the recipient sees the real size, not the declared one' "$(yesno [ "$(jget "$(inbox)" 'd["messages"][0]["files"][0]["size"]')" = "$size" ])" yes

# Expiry and clean-up. Neighbours: a file of the bridge that has not expired, and objects the bridge did not record,
# in its bucket (one whose name starts with the expired object's) and in another bucket
objects() { q "SELECT string_agg(bucket_id || '/' || name, ' ' ORDER BY name) FROM storage.objects WHERE $1"; }
stored() { docker exec supabase_storage_agent-bridge-e2e sh -c "find / -path /proc -prune -o -path '*$1*' -type f -print 2>/dev/null | wc -l" | tr -d ' '; }
png_path=$(q "SELECT object_path FROM agent_bridge.files WHERE id = '$png_id'")
q "INSERT INTO storage.buckets (id, name, public) VALUES ('other', 'other', false)"
secret=$(docker exec supabase_edge_runtime_agent-bridge-e2e printenv SUPABASE_SERVICE_ROLE_KEY)
umask 077; printf 'Authorization: Bearer %s\n' "$secret" > "$W/hdr"
for o in "agent-bridge-files/$png_path-neighbour" "agent-bridge-files/$png_path/child" "other/$png_path"; do
  curl -s -o /dev/null -X POST -H "@$W/hdr" --data-binary "@$FILES/screenshot.png" -H 'Content-Type: image/png' \
    "http://127.0.0.1:$API_PORT/storage/v1/object/$o"
done
row 'the neighbours are stored' "$(q "SELECT count(*) FROM storage.objects WHERE name LIKE '$png_path%'")" 4
before=$(objects "NOT (bucket_id = 'agent-bridge-files' AND name = '$png_path')")
q "UPDATE agent_bridge.files SET expires_at = now() - interval '1 second' WHERE id = '$png_id'"
row 'an expired file gets no URL' "$(code "$(api tok-beta file_url "id=$png_id")")" not_found
n=$(stored "agent-bridge-files/$png_path/")
api tok-claude file_upload name=next.txt size=1 >/dev/null
for _ in $(seq 20); do [ "$(q "SELECT state FROM agent_bridge.files WHERE id = '$png_id'")" = deleted ] && break; sleep 0.5; done  # in the background
row 'the next file_upload deletes the expired object' "$(yesno [ -z "$(objects "bucket_id = 'agent-bridge-files' AND name = '$png_path'")" ])" yes
row 'and its bytes on disk' "$(yesno [ "$(stored "agent-bridge-files/$png_path/")" = $((n - 1)) ])" yes
row 'its signed URL stops working' "$(curl -s -o /dev/null -w '%{http_code}' "$png_url")" 400
row 'every other object is left alone' "$(yesno [ "$(objects true)" = "$before" ])" yes
