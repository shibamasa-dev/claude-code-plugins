// HTTP router for the agent-bridge Edge Function. Plain JavaScript with no imports, so the tests run it with node.
// It only passes parameters through: every rule lives in SQL (agent_bridge.api and agent_bridge.status).
//
//   GET  <function URL>?agent=<id>          no auth  -> {"agent", "unread", "latest_id"} (counts only, never a body)
//   POST <function URL>  Authorization: Bearer <token>  {"action": "send"|"inbox"|"ack"|"participants"|"message"
//                                                               |"file_upload"|"file_url", ...}
//
// index.ts backs both of these:
//   db       {status(agent), api(token, action, args), filesToSend(token, files), fileStored(id, size),
//             expiredFiles(), filesDeleted(ids)}, one SQL function each
//   storage  {uploadUrl(path), downloadUrl(path), size(path) -> bytes or null, remove(paths)}
// background(promise) keeps the function alive until the promise settles, without delaying the answer.

const HTTP_STATUS = {
  unauthorized: 401,
  bad_request: 400,
  unknown_agent: 400,
  not_found: 404,
  thread_closed: 409,
  hop_limit: 409,
};
const AGENT_ID = /^[a-z0-9_-]{1,40}$/;
// The request body, in bytes. Room for a 20000-character body even if every character arrives \u-escaped
// (6 bytes each, 12 for a surrogate pair); SQL enforces the real 20000-character limit on the body.
const MAX_REQUEST_BYTES = 256 * 1024;

function json(status, obj) {
  return new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json" } });
}

// "hop_limit: thread x already has ..." -> ["hop_limit", "thread x already has ..."]
export function splitError(message) {
  const m = /^([a-z_]+): (.*)$/s.exec(String(message || ""));
  return m && m[1] in HTTP_STATUS ? [m[1], m[2]] : null;
}

// Read the body as text, stopping as soon as it passes the limit so a huge upload is never held in memory.
// null when it is too large.
async function readLimited(req, limit) {
  if (!req.body) return "";
  const reader = req.body.getReader();
  const chunks = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > limit) {
      await reader.cancel().catch(() => {});
      return null;
    }
    chunks.push(value);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const c of chunks) {
    all.set(c, at);
    at += c.byteLength;
  }
  return new TextDecoder().decode(all);
}

// Remove expired files from Storage, a small batch per upload. A failure here must not fail the caller's upload.
async function cleanUp(db, storage) {
  try {
    const expired = await db.expiredFiles();
    if (!expired.length) return;
    await storage.remove(expired.map((f) => f.object_path));
    await db.filesDeleted(expired.map((f) => f.id));
  } catch (e) {
    console.error("agent-bridge: file clean-up failed:", e && e.code, e && e.message);
  }
}

async function act(token, action, args, db, storage, background) {
  if (action === "file_upload") {
    const { object_path, ...file } = await db.api(token, action, args);
    const upload_url = await storage.uploadUrl(object_path);
    background(cleanUp(db, storage));
    return { ...file, upload_url };
  }
  if (action === "file_url") {
    const { object_path, ...file } = await db.api(token, action, args);
    return { ...file, download_url: await storage.downloadUrl(object_path) };
  }
  if (action === "send" && args.files) {
    // Tell SQL which of the files Storage really holds, and their real size; api() refuses the send for the others
    for (const f of await db.filesToSend(token, args.files)) {
      const size = await storage.size(f.object_path);
      if (size !== null) await db.fileStored(f.id, size);
    }
  }
  return db.api(token, action, args);
}

export async function handle(req, db, storage, background) {
  try {
    if (req.method === "GET") {
      const agent = new URL(req.url).searchParams.get("agent") || "";
      if (!AGENT_ID.test(agent)) return json(400, { error: "bad_request", message: "agent must match ^[a-z0-9_-]{1,40}$" });
      return json(200, await db.status(agent));
    }
    if (req.method !== "POST") return json(405, { error: "bad_request", message: "use GET (status) or POST (actions)" });
    const auth = req.headers.get("authorization") || "";
    const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!token) return json(401, { error: "unauthorized", message: "missing Authorization: Bearer <token>" });
    const raw = await readLimited(req, MAX_REQUEST_BYTES);
    if (raw === null) return json(413, { error: "bad_request", message: "request body too large" });
    let payload;
    try {
      payload = JSON.parse(raw || "{}");
    } catch {
      return json(400, { error: "bad_request", message: "body is not JSON" });
    }
    if (!payload || typeof payload !== "object" || Array.isArray(payload) || typeof payload.action !== "string") {
      return json(400, { error: "bad_request", message: "body must be a JSON object with an action" });
    }
    const { action, ...args } = payload;
    return json(200, await act(token, action, args, db, storage, background));
  } catch (e) {
    const known = splitError(e && e.message);
    if (known) return json(HTTP_STATUS[known[0]], { error: known[0], message: known[1] });
    // Only the message and code: a postgres.js error also carries the query parameters, which include the token
    console.error("agent-bridge:", e && e.code, e && e.message);
    return json(500, { error: "internal", message: "the bridge failed; see the function logs" });
  }
}
