#!/usr/bin/env python3
"""Semantic recall for kb-context: Gemini embeddings stored next to the FTS index.

Each indexed document is embedded once with Gemini `gemini-embedding-2` and stored as a normalized float32 blob in an
`embeddings` table of the same SQLite file as the FTS index. Search embeds the query, ranks the stored vectors by
cosine, and `rrf_merge` fuses that ranking with the keyword rows.

Rules this module keeps:
- Search never fails because of semantic. With GEMINI_API_KEY unset, or when the API call fails or times out, semantic
  is skipped with a reason and the caller keeps the keyword result.
- The key comes from the environment only and goes in the `x-goog-api-key` header, never in a URL or an error message.
- Standard library only: the REST call uses urllib and the vector math uses array/math (a few hundred vectors).
- Incremental: a record is embedded again when its content hash, the model or the dimension changed.
- One text per request: sending several texts in one embedContent request returns one vector for all of them.
"""

from __future__ import annotations

import array
import hashlib
import json
import math
import os
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

EMBED_MODEL = "gemini-embedding-2"
# Stored per row. Search ranks only vectors whose model matches; embed re-embeds rows whose model or dim differs.
DEFAULT_DIM = 768
# gemini-embedding-2 takes 8192 input tokens; Japanese can reach about one token per character, so 1800 characters
# stays well inside it. One vector per document: the title and the start of the body are what get embedded.
EMBED_MAX_CHARS = 1800
REQUEST_TIMEOUT_S = 20
ENV_KEY = "GEMINI_API_KEY"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent"


def log(msg: str) -> None:
    print(f"[semantic] {msg}", file=sys.stderr)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def document_text(title: str, body: str) -> str:
    """gemini-embedding-2 takes no task_type; the task goes in a text prefix (documents: `title: ... | text: ...`)."""
    return f"title: {title or 'none'} | text: {body}"


def query_text(query: str) -> str:
    return f"task: search result | query: {query}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize(values) -> list:
    vals = [float(v) for v in values]
    norm = math.sqrt(sum(v * v for v in vals))
    return [v / norm for v in vals] if norm > 0 else vals


def _blob_from_values(values) -> bytes:
    return array.array("f", _normalize(values)).tobytes()


def _values_from_blob(blob: bytes) -> array.array:
    vec = array.array("f")
    vec.frombytes(blob)
    return vec


def create_embeddings_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        create table if not exists embeddings (
          ref_kind text not null,
          ref_id text not null,
          date text not null,
          model text not null,
          dim integer not null,
          content_hash text not null,
          vec blob not null,
          embedded_at text not null,
          primary key (ref_kind, ref_id)
        )
        """
    )


def _api_error(exc: urllib.error.HTTPError) -> str:
    """HTTP status plus the API's message and quota details (quotaId, retryDelay), so a 429 says which limit it hit."""
    try:
        err = json.loads(exc.read().decode("utf-8", "replace")).get("error", {})
    except Exception:
        return f"HTTP {exc.code}"
    parts = [f"HTTP {exc.code}", str(err.get("status") or ""), str(err.get("message") or "")[:300]]
    for detail in err.get("details") or []:
        for v in detail.get("violations") or []:
            if v.get("quotaId"):
                parts.append(f"quotaId={v['quotaId']}")
        if detail.get("retryDelay"):
            parts.append(f"retryDelay={detail['retryDelay']}")
    return " ".join(p for p in parts if p)


class SemanticBackend:
    """Gemini embeddings over REST. `available` is False, with `disabled_reason`, when the key is unset."""

    def __init__(self, key=None, disabled_reason=None, model=EMBED_MODEL, dim=DEFAULT_DIM):
        self._key = key
        self.disabled_reason = disabled_reason
        self.model = model
        self.dim = dim

    @classmethod
    def create(cls) -> "SemanticBackend":
        key = os.environ.get(ENV_KEY, "").strip()
        if not key:
            return cls(disabled_reason="no key (GEMINI_API_KEY is not set)")
        return cls(key=key)

    @property
    def available(self) -> bool:
        return self.disabled_reason is None

    def _embed_one(self, text: str) -> list:
        body = json.dumps({
            "model": f"models/{self.model}",
            "content": {"parts": [{"text": text[:EMBED_MAX_CHARS]}]},
            "output_dimensionality": self.dim,
        }).encode("utf-8")
        req = urllib.request.Request(
            API_URL.format(model=self.model), data=body, method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self._key},
        )
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(_api_error(exc)) from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise RuntimeError(f"request failed: {type(exc).__name__}: {getattr(exc, 'reason', exc)}") from None
        values = (data.get("embedding") or {}).get("values")
        if not values:
            raise RuntimeError("response has no embedding.values")
        return values

    def embed_documents(self, texts: list) -> list:
        """One normalized float32 blob per text, one request per text. May raise."""
        return [_blob_from_values(self._embed_one(t)) for t in texts]

    def embed_query(self, text: str) -> list:
        return _normalize(self._embed_one(query_text(text)))


def embed_records(conn, backend, ref_kind: str, records: list, reembed: bool = False) -> dict:
    """Embed `(ref_id, date, text)` records whose hash, model or dim changed. Never raises.

    A failed record is logged and counted in `errors`. Run again to converge: records already stored are skipped by
    hash, which is how a rate-limited backfill finishes over several runs.
    """
    create_embeddings_schema(conn)
    stats = {"available": backend.available, "disabled_reason": backend.disabled_reason,
             "candidates": 0, "embedded": 0, "skipped": 0, "errors": 0}
    if not backend.available:
        return stats
    existing = {
        r[0]: (r[1], r[2], r[3])
        for r in conn.execute(
            "select ref_id, content_hash, model, dim from embeddings where ref_kind = ?", (ref_kind,))
    }
    want = (backend.model, backend.dim)
    todo = []
    for ref_id, date_text, text in records:
        digest = content_hash(text)
        if reembed or existing.get(ref_id) != (digest, *want):
            todo.append((ref_id, date_text, text, digest))
    stats["candidates"] = len(todo)
    stats["skipped"] = len(records) - len(todo)
    for ref_id, date_text, text, digest in todo:
        # The API call and the write share the try: a record counts as embedded only once it is stored
        try:
            blobs = backend.embed_documents([text])
            if len(blobs) != 1:
                raise ValueError(f"expected 1 vector, got {len(blobs)}")
            with conn:
                conn.execute(
                    """
                    insert into embeddings (ref_kind, ref_id, date, model, dim, content_hash, vec, embedded_at)
                    values (?, ?, ?, ?, ?, ?, ?, ?)
                    on conflict(ref_kind, ref_id) do update set
                      date = excluded.date, model = excluded.model, dim = excluded.dim,
                      content_hash = excluded.content_hash, vec = excluded.vec, embedded_at = excluded.embedded_at
                    """,
                    (ref_kind, ref_id, date_text, backend.model, backend.dim, digest, blobs[0], _now_iso()),
                )
        except Exception as exc:
            log(f"embed failed for {ref_id}: {exc}")
            stats["errors"] += 1
            if stats["errors"] == 1:
                stats["first_error"] = str(exc)
            continue
        stats["embedded"] += 1
    return stats


def semantic_search(conn, backend, query: str, limit: int, ref_kind=None):
    """Cosine-rank stored vectors. Returns (rows, error); error is None only when semantic actually ran."""
    if not backend.available:
        return [], backend.disabled_reason
    try:
        create_embeddings_schema(conn)
        sql = "select ref_kind, ref_id, date, vec from embeddings where model = ?"
        params = [backend.model]
        if ref_kind is not None:
            sql += " and ref_kind = ?"
            params.append(ref_kind)
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.Error as exc:
        return [], f"embeddings read failed: {exc}"
    if not rows:
        return [], "no stored embeddings (run 'embed')"
    try:
        qvec = backend.embed_query(query)
    except Exception as exc:
        log(f"query embed failed: {exc}")
        return [], f"query embed failed: {exc}"
    scored = []
    for r in rows:
        vec = _values_from_blob(r[3])
        if len(vec) != len(qvec):  # a dim change under the same model; 'embed --reembed' rebuilds them
            continue
        scored.append((sum(a * b for a, b in zip(qvec, vec)), r))
    if not scored:
        return [], "no stored embeddings match the query dimension (run 'embed --reembed')"
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{"kind": r[0], "id": r[1], "date": r[2], "score": round(score, 4)} for score, r in scored[:limit]], None


def rrf_merge(fts_rows: list, sem_rows: list, limit: int, k: int = 60) -> list:
    """Reciprocal-rank fusion keyed by (kind, id): rows in one list still appear, rows in both rank higher."""
    scores = {}
    merged = {}
    for source, rows in (("fts", fts_rows), ("semantic", sem_rows)):
        for rank, row in enumerate(rows):
            key = (row["kind"], str(row["id"]))
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
            entry = merged.setdefault(key, {**row, "via": []})
            if source not in entry["via"]:
                entry["via"].append(source)
            if not entry.get("snippet") and row.get("snippet"):
                entry["snippet"] = row["snippet"]
            if row.get("score") is not None:
                entry["score"] = row["score"]
    ordered = sorted(merged, key=lambda key: scores[key], reverse=True)
    return [merged[key] for key in ordered[:limit]]
