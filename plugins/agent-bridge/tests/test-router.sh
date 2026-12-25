#!/bin/bash
# The Edge Function's router (router.mjs) under node with a stub database: routing, auth header and error mapping.
set -u
. "$(dirname "$0")/lib.sh"

out=$(node --input-type=module - "$PLUGIN/bridge/functions/agent-bridge/router.mjs" 2>/dev/null <<'JS'
const { handle } = await import(process.argv[2]);
const calls = [];
const db = {
  async status(agent) { calls.push(["status", agent]); return { agent, unread: 2, latest_id: 9 }; },
  async api(token, action, args) {
    calls.push(["api", token, action, args]);
    if (action === "send" && args.thread === "full") throw new Error("hop_limit: thread full already has 20 messages");
    if (token !== "good") throw new Error("unauthorized: the token does not match any participant");
    if (action === "boom") throw new Error("connection reset by peer");
    if (action === "file_upload") return { id: "f9", object_path: "p9", expires_at: "2026-12-29T00:00:00Z" };
    if (action === "file_url") return { id: "f1", name: "a.png", size: 5, content_type: "image/png", object_path: "p1", expires_at: "2026-12-29T00:00:00Z" };
    return { ok: true };
  },
  async filesToSend(token, files) { calls.push(["filesToSend", token, files]); return [{ id: "f1", object_path: "p1" }, { id: "f2", object_path: "gone" }]; },
  async fileStored(id, size) { calls.push(["fileStored", id, size]); },
  async expiredFiles() { return expired; },
  async filesDeleted(ids) { calls.push(["filesDeleted", ids]); expired = []; },
};
let expired = [];
let pending;  // the clean-up the last request left in the background
let removeFails = false;
let removeGate;
const storage = {
  async uploadUrl(path) { return "https://x.supabase.co/up/" + path; },
  async downloadUrl(path) { return "https://x.supabase.co/down/" + path; },
  async size(path) { return path === "gone" ? null : 115799; },
  async remove(paths) { await removeGate; if (removeFails) throw new Error("storage is down"); calls.push(["remove", paths]); },
};
const U = "https://x.supabase.co/functions/v1/agent-bridge";
const post = (body, token = "good") =>
  new Request(U, { method: "POST", headers: token ? { Authorization: "Bearer " + token } : {}, body });
const show = async (name, req) => {
  const r = await handle(req, db, storage, (p) => { pending = p; });
  const j = await r.json();
  console.log(name, r.status, j.error || "-");
  return j;
};
await show("status", new Request(U + "?agent=claude"));
await show("status_bad_agent", new Request(U + "?agent=Bad%20Id"));
await show("no_token", post('{"action":"inbox"}', ""));
await show("not_json", post("{"));
await show("no_action", post('{"to":"a"}'));
await show("ok", post('{"action":"inbox","limit":5}'));
await show("bad_token", post('{"action":"inbox"}', "nope"));
await show("hop_limit", post('{"action":"send","thread":"full"}'));
await show("internal", post('{"action":"boom"}'));
await show("put", new Request(U, { method: "PUT" }));
const ja = "\u65e5\u672c\u8a9e".repeat(6667).slice(0, 20000);  // 20000 Japanese characters
await show("ja_raw", post(JSON.stringify({ action: "send", to: "a", thread: "t", body: ja })));
const escaped = JSON.stringify({ action: "send", to: "a", thread: "t", body: ja }).replace(/[^\x00-\x7f]/g,
  (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
await show("ja_escaped", post(escaped));
await show("too_large", post(JSON.stringify({ action: "send", body: "x".repeat(300000) })));
// An endless upload: the router must stop reading once it passes the limit, not wait for the end.
let pulled = 0;
const endless = new ReadableStream({ pull(c) { pulled += 1; c.enqueue(new Uint8Array(64 * 1024).fill(120)); } });
await show("endless", new Request(U, { method: "POST", headers: { Authorization: "Bearer good" }, body: endless, duplex: "half" }));
console.log("endless_pulls", pulled < 10 ? "yes" : "no");
const api = calls.find((c) => c[0] === "api" && c[2] === "inbox" && c[1] === "good");
const say = (name, v) => console.log(name, typeof v === "string" ? v : JSON.stringify(v));
say("upload_answer", await show("upload", post('{"action":"file_upload","name":"a.png","size":5}')));
say("url_answer", await show("url", post('{"action":"file_url","id":"f1"}')));
calls.length = 0;
await show("send_files", post('{"action":"send","to":"a","thread":"t","body":"x","files":["f1","f2"]}'));
say("send_calls", calls.map((c) => c[0] + (c[0] === "fileStored" ? ":" + c[1] + ":" + c[2] : "")).join(","));
calls.length = 0;
await show("send_plain", post('{"action":"send","to":"a","thread":"t","body":"x"}'));
say("plain_calls", calls.map((c) => c[0]).join(","));
expired = [{ id: "e1", object_path: "old1" }, { id: "e2", object_path: "old2" }];
removeFails = true;
calls.length = 0;
await show("upload_dirty", post('{"action":"file_upload","name":"a.png","size":5}'));
await pending;
say("kept", String(calls.some((c) => c[0] === "filesDeleted")));
removeFails = false;
let open;
removeGate = new Promise((r) => { open = r; });
const answer = show("upload_clean", post('{"action":"file_upload","name":"a.png","size":5}'));
const first = await Promise.race([answer.then(() => "yes"), new Promise((r) => setTimeout(r, 2000, "no"))]);
say("answered_first", first);  // "no" when the answer waits for remove(), which is still held back
open();
await answer;
await pending;
say("cleaned", calls.filter((c) => c[0] === "remove" || c[0] === "filesDeleted"));
console.log("args_passed", JSON.stringify(api[3]) === '{"limit":5}' ? "yes" : "no");
JS
)
st() { awk -v n="$1" '$1 == n {print $2 "_" $3}' <<<"$out"; }
row 'GET ?agent= answers the status with 200' "$(yesno [ "$(st status)" = 200_- ])" yes
row 'an agent id outside ^[a-z0-9_-]{1,40}$ is a 400' "$(yesno [ "$(st status_bad_agent)" = 400_bad_request ])" yes
row 'a POST without a bearer token is a 401 before the database is asked' "$(yesno [ "$(st no_token)" = 401_unauthorized ])" yes
row 'a body that is not JSON is a 400' "$(yesno [ "$(st not_json)" = 400_bad_request ])" yes
row 'a body without an action is a 400' "$(yesno [ "$(st no_action)" = 400_bad_request ])" yes
row 'a valid call reaches the database and answers 200' "$(yesno [ "$(st ok)" = 200_- ])" yes
row 'the action arguments reach the database without the action key' "$(awk '$1 == "args_passed" {print $2}' <<<"$out")" yes
row 'an unauthorized error from SQL becomes a 401' "$(yesno [ "$(st bad_token)" = 401_unauthorized ])" yes
row 'a hop_limit error from SQL becomes a 409' "$(yesno [ "$(st hop_limit)" = 409_hop_limit ])" yes
row 'an unexpected error becomes a 500 without its text' "$(yesno [ "$(st internal)" = 500_internal ])" yes
row 'other methods are a 405' "$(yesno [ "$(st put)" = 405_bad_request ])" yes
row 'a 20000-character Japanese body is accepted as UTF-8' "$(yesno [ "$(st ja_raw)" = 200_- ])" yes
row 'and also when every character is \u-escaped' "$(yesno [ "$(st ja_escaped)" = 200_- ])" yes
row 'a request far over that size is a 413' "$(yesno [ "$(st too_large)" = 413_bad_request ])" yes
row 'an endless upload is a 413 after reading just past the limit' "$(yesno [ "$(st endless)/$(awk '$1 == "endless_pulls" {print $2}' <<<"$out")" = 413_bad_request/yes ])" yes

val() { sed -n "s/^$1 //p" <<<"$out"; }
row 'file_upload answers with the contract keys: the URL, not the object path' "$(yesno keys_match file_upload "$(val upload_answer)")" yes
row 'file_url too' "$(yesno keys_match file_url "$(val url_answer)")" yes
row 'the URLs are signed for the path SQL gave' "$(yesno [ "$(jget "$(val upload_answer)" 'd["upload_url"][-5:]')$(jget "$(val url_answer)" 'd["download_url"][-7:]')" = up/p9down/p1 ])" yes
row 'a send with files records the real size of those Storage holds, and only those, before the send' "$(yesno [ "$(val send_calls)" = filesToSend,fileStored:f1:115799,api ])" yes
row 'a send without files is one call, as before' "$(val plain_calls)" api
row 'a failing clean-up does not fail the upload' "$(yesno [ "$(st upload_dirty)" = 200_- ])" yes
row 'and the files stay listed as expired' "$(val kept)" false
row 'the next upload removes exactly the recorded objects, then marks them' "$(yesno [ "$(val cleaned)" = '[["remove",["old1","old2"]],["filesDeleted",["e1","e2"]]]' ])" yes
row 'the answer does not wait for the clean-up' "$(val answered_first)" yes
