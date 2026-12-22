#!/usr/bin/env python3
"""An in-memory stand-in for the bridge's Edge Function, for the MCP server and hook tests.

    fake_bridge.py PORTFILE

Listens on 127.0.0.1 (a free port, written to PORTFILE) and answers GET ?agent=<id> and POST {"action": ...}
with the response keys in fixtures/contract.json. Participants (all poll type) and their tokens come from
FAKE_BRIDGE_AGENTS, "id=token,id=token". FAKE_BRIDGE_DOWN=1 makes every request answer 503.
It also stands in for Storage: PUT and GET /storage/<file id> hold the bytes in memory.
  FAKE_BRIDGE_NO_FILES=1       a bridge from before files: the two file actions are unknown
  FAKE_BRIDGE_NO_URLS=1        the schema was updated but the function was not: file answers have no URL
  FAKE_STORAGE_HOST=<host>     the host the signed URLs name (default 127.0.0.1, the bridge's own)
  FAKE_STORAGE_TRUNCATE=1      downloads end after half of the bytes
  FAKE_FILE_NAME=<name>        the name file_url and inbox give for every file, whatever the sender said
"""
import json
import os
import sys
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

AGENTS = dict(p.split("=", 1) for p in os.environ.get("FAKE_BRIDGE_AGENTS", "").split(",") if "=" in p)
TOKENS = {tok: agent for agent, tok in AGENTS.items()}
MESSAGES = []
THREADS = {}
FILES = {}  # id -> {"owner", "message", "info", "bytes"}
LOCK = threading.Lock()
MAX_MESSAGES = 3  # small, so the hop limit is easy to reach in a test


class Fail(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def now():
    return datetime.now(timezone.utc).isoformat()


def info(fid):
    return dict(FILES[fid]["info"], id=fid, **({"name": os.environ["FAKE_FILE_NAME"]} if "FAKE_FILE_NAME" in os.environ else {}))


def storage_url(fid, port):
    return f"http://{os.environ.get('FAKE_STORAGE_HOST', '127.0.0.1')}:{port}/storage/{fid}"


def api(me, action, a, port):
    if action.startswith("file_") and os.environ.get("FAKE_BRIDGE_NO_FILES") == "1":
        raise Fail(400, "bad_request", f"unknown action {action}")
    if action == "file_upload":
        if a["size"] > 52428800:
            raise Fail(400, "bad_request", "a file can be at most 52428800 bytes (50 MB)")
        fid = str(uuid.uuid4())
        FILES[fid] = {"owner": me, "message": None, "bytes": None,
                      "info": {"name": a["name"], "size": a["size"], "content_type": a["content_type"], "expires_at": now()}}
        if os.environ.get("FAKE_BRIDGE_NO_URLS") == "1":
            return {"id": fid, "expires_at": now(), "object_path": "p"}
        return {"id": fid, "expires_at": now(), "upload_url": storage_url(fid, port)}
    if action == "file_url":
        f = FILES.get(a.get("id"))
        if not f or not f["message"] or me not in (f["message"]["from"], f["message"]["to"]):
            raise Fail(404, "not_found", "no such file")
        return dict(info(a["id"]), download_url=storage_url(a["id"], port))
    if action == "send":
        for fid in a.get("files", []):
            if FILES[fid]["bytes"] is None:
                raise Fail(400, "bad_request", f"file {fid} has not been uploaded")
        to, thread, body = a.get("to"), a.get("thread"), a.get("body")
        if not (to and thread and body):
            raise Fail(400, "bad_request", "send needs to, thread and body")
        if to not in AGENTS:
            raise Fail(400, "unknown_agent", f"no active participant {to}")
        THREADS.setdefault(thread, a.get("purpose", ""))
        if sum(1 for m in MESSAGES if m["thread"] == thread) >= MAX_MESSAGES:
            raise Fail(409, "hop_limit", f"thread {thread} already has {MAX_MESSAGES} messages")
        m = {"id": len(MESSAGES) + 1, "thread": thread, "from": me, "to": to, "body": body, "delivery": "poll",
             "created_at": now(), "claimed_at": None, "read_at": None}
        MESSAGES.append(m)
        m["files"] = a.get("files", [])
        for fid in m["files"]:
            FILES[fid]["message"] = m
        return {"id": m["id"], "thread": thread, "to": to, "delivery": "poll"}
    if action == "inbox":
        out = []
        for m in MESSAGES:
            if m["to"] == me and m["read_at"] is None and m["claimed_at"] is None:
                m["claimed_at"] = now()
                out.append({"id": m["id"], "thread": m["thread"], "from": m["from"], "purpose": THREADS[m["thread"]],
                            "body": m["body"], "created_at": m["created_at"],
                            **({"files": [info(fid) for fid in m["files"]]} if m["files"] else {})})
        return {"agent": me, "messages": out}
    if action == "ack":
        n = 0
        for m in MESSAGES:
            if m["to"] == me and m["read_at"] is None and m["id"] in a.get("ids", []):
                m["read_at"] = now()
                n += 1
        return {"acked": n}
    if action == "participants":
        return {"me": me, "participants": [{"agent_id": k, "display_name": k, "role": "", "capabilities": "",
                                            "wake": "poll"} for k in sorted(AGENTS)]}
    if action == "message":
        for m in MESSAGES:
            if m["id"] == a.get("id") and me in (m["from"], m["to"]):
                return {k: m[k] for k in ("id", "thread", "from", "to", "delivery", "claimed_at", "read_at")}
        raise Fail(404, "not_found", "no such message")
    raise Fail(400, "bad_request", f"unknown action {action}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, obj):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_PUT(self):
        FILES[self.path.rsplit("/", 1)[1]]["bytes"] = self.rfile.read(int(self.headers["Content-Length"]))
        self.reply(200, {})

    def do_GET(self):
        if os.environ.get("FAKE_BRIDGE_DOWN") == "1":
            return self.reply(503, {"error": "internal", "message": "down"})
        if self.path.startswith("/storage/"):
            data = FILES[self.path.rsplit("/", 1)[1]]["bytes"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data[:len(data) // 2] if os.environ.get("FAKE_STORAGE_TRUNCATE") == "1" else data)
            self.close_connection = True
            return
        agent = (parse_qs(urlparse(self.path).query).get("agent") or [""])[0]
        with LOCK:
            mine = [m for m in MESSAGES if m["to"] == agent]
            self.reply(200, {"agent": agent, "unread": sum(1 for m in mine if m["read_at"] is None),
                             "latest_id": max((m["id"] for m in mine), default=0)})

    def do_POST(self):
        if os.environ.get("FAKE_BRIDGE_DOWN") == "1":
            return self.reply(503, {"error": "internal", "message": "down"})
        if os.environ.get("FAKE_BRIDGE_REDIRECT") == "1":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        auth = self.headers.get("Authorization", "")
        me = TOKENS.get(auth[7:]) if auth.startswith("Bearer ") else None
        if not me:
            return self.reply(401, {"error": "unauthorized", "message": "the token does not match any participant"})
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        action = payload.pop("action", "")
        try:
            with LOCK:
                self.reply(200, api(me, action, payload, self.server.server_address[1]))
        except Fail as e:
            self.reply(e.status, {"error": e.code, "message": str(e)})


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    with open(sys.argv[1], "w") as f:
        f.write(str(srv.server_address[1]))
    srv.serve_forever()


if __name__ == "__main__":
    main()
