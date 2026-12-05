#!/usr/bin/env python3
"""kb-context: index, search and freshness tracking for a Markdown knowledge base (KB).

What it does:
- adds freshness frontmatter (last_reviewed / review_after / status) to every .md in the KB, idempotently
- builds a SQLite FTS5 (trigram) index and searches it; search reads only the index, never the KB
- semantic recall with Gemini embeddings, fused with the keyword results (kb_semantic.py)
- lists documents whose review date has passed, minus the patterns in hygiene_exclude.txt
- marks a document reviewed (frontmatter update)
- moves a stale document to Archive/ (move + one line in INDEX.md + index cleanup)

The KB's files are the user's. Only inject-frontmatter, mark-reviewed and archive write to it, and they change the
frontmatter only (archive also adds one row to INDEX.md's history table). Every file is copied to the backup folder
before its first write, and an existing backup is never overwritten. archive moves, it never deletes.

Index, backups and the exclude file live in <data>/kb-context/. <data> is $CLAUDE_PLUGIN_DATA when it names this
plugin's own directory (`personal-knowledge-<marketplace>` or `personal-knowledge-inline`), else
~/.claude/state/personal-knowledge: a command run through Bash may carry another plugin's value, or none.
"""

from __future__ import annotations

import sys

# The sibling import below would otherwise write scripts/__pycache__ into the installed plugin
sys.dont_write_bytecode = True

import argparse  # noqa: E402
import fnmatch  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import sqlite3  # noqa: E402
import unicodedata  # noqa: E402
from datetime import date, datetime, timedelta  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import kb_semantic as semantic  # noqa: E402

PLUGIN = "personal-knowledge"
FEATURE = "kb-context"
SCHEMA_VERSION = "1"
REF_KIND = "kb_doc"  # namespaces this skill's rows in the embeddings table
REVIEW_INTERVAL_DAYS = 180
MANAGED_KEYS = ("last_reviewed", "review_after", "status")
ARCHIVE_DIR_NAME = "Archive"
INDEX_FILENAME = "INDEX.md"
EXCLUDE_FILENAME = "hygiene_exclude.txt"
# History headings archive looks for in INDEX.md (compared case-insensitively, without the leading "## ")
INDEX_HISTORY_HEADINGS = ("changelog", "change log", "history", "update history", "更新履歴")
INDEX_TABLE_SEP_RE = re.compile(r"^\|\s*:?-+:?\s*\|")
DATE_PREFIX_RE = re.compile(r"^(\d{8})[_-]")
FM_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):")
BODY_COL_INDEX = 7  # position of body in the docs table, for snippet()


# ---------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------


def unset(value: str | None) -> bool:
    """Empty, or a ${...} placeholder Claude Code did not substitute."""
    value = (value or "").strip()
    return not value or value.startswith("${")


def plugin_data() -> str | None:
    """$CLAUDE_PLUGIN_DATA when it is this plugin's directory, else None."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA", "")
    if unset(data):
        return None
    name = os.path.basename(os.path.normpath(data))
    return data if name == PLUGIN or name.startswith(PLUGIN + "-") else None


_noted: list = []


def data_root() -> Path:
    data = plugin_data()
    if data:
        return Path(data)
    fallback = Path(os.path.expanduser(os.path.join("~", ".claude", "state", PLUGIN)))
    if not _noted:
        print(f"note: CLAUDE_PLUGIN_DATA is not this plugin's data directory; using {fallback}", file=sys.stderr)
        _noted.append(True)
    return fallback


def state_dir() -> Path:
    return data_root() / FEATURE


def db_path(raw: str | None) -> Path:
    """kb_sqlite_path: empty means <data>/kb-context/kb-index.sqlite3; ~ is expanded; relative means under <data>."""
    if unset(raw):
        return state_dir() / "kb-index.sqlite3"
    path = Path(os.path.expanduser(raw.strip()))
    return path if path.is_absolute() else data_root() / path


def kb_root(raw: str | None) -> Path:
    if unset(raw):
        raise SystemExit("kb_dir is not set: set the plugin's kb_dir option to your knowledge base folder, "
                         "then run /reload-plugins")
    path = Path(os.path.expanduser(raw.strip()))
    if not path.is_dir():
        raise SystemExit(f"kb_dir is not a folder: {path}")
    return path.resolve()


def configured_kb_root(raw: str | None) -> str | None:
    """kb_dir as the index stores it, or None when unset or not a folder (search works without one)."""
    if unset(raw):
        return None
    path = Path(os.path.expanduser(raw.strip()))
    return str(path.resolve()) if path.is_dir() else None


def kb_id(root: Path) -> str:
    """Short stable name for a KB root, so two KBs never share backups."""
    return hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:12]


def backup_dir(root: Path) -> Path:
    return state_dir() / "backup" / kb_id(root)


def today() -> date:
    return datetime.now().date()


def iso(d: date) -> str:
    return d.isoformat()


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def iter_md_files(root: Path):
    """Live .md files of the KB. Archive/ is skipped: that is what keeps an archived document out of the index.
    A symlink (to a file or through a folder) that resolves outside the KB is skipped too, so nothing outside
    the KB is read, written or sent for embedding. `root` is already resolved."""
    for path in sorted(root.rglob("*.md")):
        if not path.is_file():
            continue
        if path.relative_to(root).parts[0] == ARCHIVE_DIR_NAME:
            continue
        if not resolves_inside(path, root):
            continue
        yield path


def resolves_inside(path: Path, root: Path) -> bool:
    """Whether path, with every symlink in it followed (the last part may not exist yet), stays inside root."""
    try:
        path.resolve().relative_to(root)
    except ValueError:
        return False
    return True


def dept_of(path: Path, root: Path) -> str:
    parts = path.relative_to(root).parts
    return parts[0] if len(parts) > 1 else "(root)"


def rel_str(path: Path, root: Path) -> str:
    """The index key of a file. Always NFC.

    macOS returns file names in NFD while paths typed on a command line come in NFC; the two never compare equal, so
    without this a Japanese file name would miss its own index row (archive would move the file and leave a ghost row
    that keeps showing in search). Every write and lookup goes through here.
    """
    return unicodedata.normalize("NFC", str(path.relative_to(root)))


def last_reviewed_for(path: Path) -> str:
    """The YYYYMMDD at the start of the file name if there is one, else the file's mtime date."""
    m = DATE_PREFIX_RE.match(path.name)
    if m:
        raw = m.group(1)
        try:
            return iso(date(int(raw[:4]), int(raw[4:6]), int(raw[6:8])))
        except ValueError:
            pass
    return iso(datetime.fromtimestamp(path.stat().st_mtime).date())


# ---------------------------------------------------------------------------
# frontmatter (the body is never changed)
# ---------------------------------------------------------------------------


def parse_frontmatter(text: str) -> dict[str, Any] | None:
    """Split a leading `---` ... `---` block. None when there is none (or it is never closed)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r\n") == "---":
            fm_lines = lines[1:i]
            keys: dict[str, str] = {}
            for line in fm_lines:
                mm = FM_KEY_RE.match(line)
                if mm:
                    keys[mm.group(1)] = line.split(":", 1)[1].strip()
            return {
                "open_line": lines[0],
                "fm_lines": fm_lines,
                "close_line": lines[i],
                "body_lines": lines[i + 1:],
                "keys": keys,
                "nl": "\r\n" if lines[0].endswith("\r\n") else "\n",
            }
    return None


def managed_values(path: Path, keys: dict[str, str] | None = None) -> dict[str, str]:
    """Defaults for the managed keys. A valid last_reviewed already in the frontmatter (`keys`) is the base of
    review_after, so a note edited today keeps the deadline its own date gives."""
    existing = (keys or {}).get("last_reviewed")
    lr = existing if existing and parse_iso_date(existing) else last_reviewed_for(path)
    lr_date = parse_iso_date(lr) or today()
    return {
        "last_reviewed": lr,
        "review_after": iso(lr_date + timedelta(days=REVIEW_INTERVAL_DAYS)),
        "status": "active",
    }


def build_injection(path: Path, text: str) -> tuple[str | None, list[str]]:
    """Text with the missing managed keys added, and the keys added. (None, []) when nothing is missing."""
    fm = parse_frontmatter(text)
    values = managed_values(path, fm["keys"] if fm else None)
    if fm is None:
        nl = "\r\n" if "\r\n" in text[:512] else "\n"
        block = f"---{nl}" + "".join(f"{k}: {values[k]}{nl}" for k in MANAGED_KEYS) + f"---{nl}"
        return block + text, list(MANAGED_KEYS)
    missing = [k for k in MANAGED_KEYS if k not in fm["keys"]]
    if not missing:
        return None, []
    nl = fm["nl"]
    added = "".join(f"{k}: {values[k]}{nl}" for k in missing)
    return (fm["open_line"] + "".join(fm["fm_lines"]) + added + fm["close_line"] + "".join(fm["body_lines"]),
            missing)


def apply_frontmatter_updates(path: Path, text: str, updates: dict[str, str]) -> str:
    """Replace the given keys in place (new keys go last); create the block when there is none."""
    fm = parse_frontmatter(text)
    if fm is None:
        base = managed_values(path)
        base.update(updates)
        nl = "\r\n" if "\r\n" in text[:512] else "\n"
        keys = list(MANAGED_KEYS) + [k for k in updates if k not in MANAGED_KEYS]
        return f"---{nl}" + "".join(f"{k}: {base[k]}{nl}" for k in keys) + f"---{nl}" + text
    nl = fm["nl"]
    new_fm_lines: list[str] = []
    remaining = dict(updates)
    for line in fm["fm_lines"]:
        mm = FM_KEY_RE.match(line)
        if mm and mm.group(1) in remaining:
            key = mm.group(1)
            new_fm_lines.append(f"{key}: {remaining.pop(key)}{nl}")
        else:
            new_fm_lines.append(line)
    for key, val in remaining.items():
        new_fm_lines.append(f"{key}: {val}{nl}")
    return fm["open_line"] + "".join(new_fm_lines) + fm["close_line"] + "".join(fm["body_lines"])


def resolve_kb_path(raw: str, root: Path) -> Path:
    """A path given by the user, inside the KB (existence not checked). Anything outside the KB is refused."""
    target = Path(raw)
    if not target.is_absolute():
        target = root / raw
    target = target.resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise SystemExit(f"path is outside kb_dir: {target}")
    found = on_disk_form(target, root)
    # The entry picked by name may itself be a link out of the KB (where NFC and NFD names differ)
    if not resolves_inside(found, root):
        raise SystemExit(f"path is outside kb_dir: {found.resolve()}")
    return found


def on_disk_form(target: Path, root: Path) -> Path:
    """The existing file whose name matches target up to Unicode normalization.

    The index prints NFC paths. macOS finds an NFD file by its NFC name, but Linux file systems do not, so a path
    copied from search output would be "not found" there. Walk the parts and pick the entry whose NFC form matches.
    """
    if target.exists():
        return target
    cur = root
    for part in target.relative_to(root).parts:
        nxt = cur / part
        if not nxt.exists() and cur.is_dir():
            want = unicodedata.normalize("NFC", part)
            nxt = next((c for c in cur.iterdir() if unicodedata.normalize("NFC", c.name) == want), nxt)
        cur = nxt
    return cur


def backup_once(path: Path, root: Path) -> Path | None:
    """Copy the file before its first write. An existing backup is kept: it holds the original."""
    dest = backup_dir(root) / rel_str(path, root)
    if dest.exists():
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)
    return dest


# ---------------------------------------------------------------------------
# INDEX.md history (the KB's own change log; archive records the move there too)
# ---------------------------------------------------------------------------


def history_marker(rel: str, dest_rel: str, when: date) -> str:
    """Identifies one archive of one document on one day. A retry the same day matches it; a re-archive after a
    restore on a later day gets its own row."""
    return f"| {iso(when)} | Moved {rel} to {dest_rel}"


def history_row(rel: str, dest_rel: str, reason: str, when: date) -> str:
    # The reason is user input: a raw `|` would split the table cell
    safe_reason = reason.replace("|", "\\|").replace("\n", " ").strip()
    return f"{history_marker(rel, dest_rel, when)} ({safe_reason}; kb-context archive) |"


def is_history_heading(line: str) -> bool:
    s = line.strip()
    return s.startswith("## ") and s[3:].strip().lower() in INDEX_HISTORY_HEADINGS


def insert_history_row(index_text: str, row: str, marker: str) -> str | None:
    """Insert row at the top of the history table (newest first). None when already there, or no table is found."""
    if marker in index_text:
        return None
    lines = index_text.splitlines(keepends=True)
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    for i, line in enumerate(lines):
        if not is_history_heading(line):
            continue
        # The separator row under the heading; stop at the next heading so the row never lands in a later table
        for j in range(i + 1, len(lines)):
            stripped = lines[j].strip()
            if stripped.startswith("## "):
                return None
            if INDEX_TABLE_SEP_RE.match(stripped):
                lines.insert(j + 1, row + nl)
                return "".join(lines)
        break
    return None


def update_index_for_archive(root: Path, rel: str, dest_rel: str, reason: str) -> dict[str, Any]:
    """Record the archive in INDEX.md when it has a history table. Best effort: a miss never undoes the move."""
    index_path = root / INDEX_FILENAME
    if not index_path.exists():
        return {"updated": False, "reason": f"{INDEX_FILENAME} not found"}
    if not resolves_inside(index_path, root):
        return {"updated": False, "reason": f"{INDEX_FILENAME} is a link outside kb_dir; not read or written"}
    text = read_text(index_path)
    if text is None:
        return {"updated": False, "reason": f"cannot read {INDEX_FILENAME} as utf-8"}
    when = today()
    marker = history_marker(rel, dest_rel, when)
    new_text = insert_history_row(text, history_row(rel, dest_rel, reason, when), marker)
    if new_text is None:
        if marker in text:
            return {"updated": False, "reason": "already recorded"}
        return {"updated": False, "reason": "no history table (a '## Changelog' or '## History' heading with a table)"}
    backup_once(index_path, root)
    write_text(index_path, new_text)
    return {"updated": True, "reason": None}


def strip_frontmatter_for_index(text: str) -> str:
    fm = parse_frontmatter(text)
    return text if fm is None else "".join(fm["body_lines"])


def extract_title(body: str, path: Path) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip() or path.stem
        return stripped
    return path.stem


def read_text(path: Path) -> str | None:
    """The file as written: newline="" keeps CRLF, so a frontmatter edit leaves the body's bytes as they were."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except (UnicodeDecodeError, OSError):
        return None


def write_text(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


# ---------------------------------------------------------------------------
# SQLite index
# ---------------------------------------------------------------------------


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    try:
        conn.executescript(
            """
            create table if not exists meta (key text primary key, value text not null);
            create virtual table if not exists docs using fts5(
              path unindexed, dept unindexed, title, last_reviewed unindexed, review_after unindexed,
              status unindexed, mtime unindexed, body, tokenize='trigram'
            );
            """
        )
    except sqlite3.OperationalError as exc:
        raise SystemExit(f"this Python's SQLite ({sqlite3.sqlite_version}) lacks FTS5 with the trigram tokenizer "
                         f"(needs SQLite 3.34 or later): {exc}")
    set_meta(conn, "schema_version", SCHEMA_VERSION)
    semantic.create_embeddings_schema(conn)
    conn.commit()


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("insert into meta(key, value) values(?, ?) on conflict(key) do update set value=excluded.value",
                 (key, value))


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("select value from meta where key = ?", (key,)).fetchone()
    return row["value"] if row else None


def require_same_kb(conn: sqlite3.Connection, root: Path) -> None:
    """Refuse to write index rows of one KB into an index built from another."""
    indexed = get_meta(conn, "kb_root")
    if indexed and indexed != str(root):
        raise SystemExit(f"the index was built from another kb_dir ({indexed}); run 'reindex' first")
    if not indexed:
        set_meta(conn, "kb_root", str(root))  # the first write binds the index, committed with that write


def index_row_for(path: Path, root: Path) -> dict[str, Any]:
    # mtime first: if the file changes while it is read, the stored mtime is older than the file, so the next
    # incremental reindex reads it again
    mtime = path.stat().st_mtime
    text = read_text(path) or ""
    fm = parse_frontmatter(text)
    keys = fm["keys"] if fm else {}
    values = managed_values(path, keys)
    body = strip_frontmatter_for_index(text)
    return {
        "path": rel_str(path, root),
        "dept": dept_of(path, root),
        "title": extract_title(body, path),
        "last_reviewed": keys.get("last_reviewed", values["last_reviewed"]),
        "review_after": keys.get("review_after", values["review_after"]),
        "status": keys.get("status", values["status"]),
        "mtime": mtime,
        "body": body,
    }


def upsert_doc(conn: sqlite3.Connection, row: dict[str, Any]) -> None:
    # A vector of an older text would rank this path by content it no longer has; drop it until 'embed' redoes it
    digest = semantic.content_hash(semantic.document_text(row["title"], row["body"]))
    conn.execute("delete from embeddings where ref_kind = ? and ref_id = ? and content_hash != ?",
                 (REF_KIND, row["path"], digest))
    conn.execute("delete from docs where path = ?", (row["path"],))
    conn.execute(
        "insert into docs(path,dept,title,last_reviewed,review_after,status,mtime,body) "
        "values(:path,:dept,:title,:last_reviewed,:review_after,:status,:mtime,:body)",
        row,
    )


def drop_doc(conn: sqlite3.Connection, rel: str) -> tuple[int, int]:
    docs = conn.execute("delete from docs where path = ?", (rel,)).rowcount
    vecs = conn.execute("delete from embeddings where ref_kind = ? and ref_id = ?", (REF_KIND, rel)).rowcount
    return docs, vecs


# ---------------------------------------------------------------------------
# semantic (reads the index only, never the KB)
# ---------------------------------------------------------------------------


def embed_docs(conn: sqlite3.Connection, backend, reembed: bool = False) -> dict:
    """One vector per indexed document; unchanged documents are skipped by content hash."""
    records = [
        (r["path"], r["last_reviewed"] or "", semantic.document_text(r["title"], r["body"]))
        for r in conn.execute("select path, title, last_reviewed, body from docs order by path")
    ]
    return semantic.embed_records(conn, backend, REF_KIND, records, reembed=reembed)


def _doc_rows_by_path(conn: sqlite3.Connection, paths: list[str]) -> dict[str, dict]:
    if not paths:
        return {}
    placeholders = ",".join("?" * len(paths))
    out: dict[str, dict] = {}
    for r in conn.execute(
            f"select path, dept, title, last_reviewed, review_after, status, body from docs where path in ({placeholders})",
            paths):
        row = dict(r)
        body = row.pop("body") or ""
        row["snippet"] = re.sub(r"\s+", " ", body)[:240].strip()
        out[row["path"]] = row
    return out


def _fts_search(conn: sqlite3.Connection, query: str, dept: str | None, limit: int) -> list[dict]:
    clauses = ["docs match ?"]
    # Quote each word as an FTS5 string, so punctuation (-, :, ") is text, not query syntax; words are ANDed
    params: list[Any] = [" ".join('"' + w.replace('"', '""') + '"' for w in query.split())]
    if dept:
        clauses.append("dept = ?")
        params.append(dept)
    sql = (
        "select path, dept, title, last_reviewed, review_after, status, "
        f"snippet(docs, {BODY_COL_INDEX}, '[', ']', '…', 12) as snippet, bm25(docs) as rank "
        f"from docs where {' and '.join(clauses)} order by rank limit ?"
    )
    params.append(limit)
    return [{**dict(r), "kind": REF_KIND, "id": r["path"]} for r in conn.execute(sql, params)]


def _embedded_count(conn: sqlite3.Connection) -> int:
    return conn.execute("select count(*) c from embeddings where ref_kind = ?", (REF_KIND,)).fetchone()["c"]


def _semantic_search(conn: sqlite3.Connection, query: str, dept: str | None, limit: int) -> tuple[list[dict], dict]:
    backend = semantic.SemanticBackend.create()
    # With a dept filter, rank every vector and filter afterwards: cutting at limit first would drop a dept's hits
    # whenever other depts fill the top
    scan_limit = max(_embedded_count(conn), 1) if dept else limit
    found, error = semantic.semantic_search(conn, backend, query, scan_limit, ref_kind=REF_KIND)
    if error:
        return [], {"enabled": False, "reason": error}
    meta = _doc_rows_by_path(conn, [row["id"] for row in found])
    rows: list[dict] = []
    for row in found:
        doc = meta.get(row["id"])
        if doc is None or (dept and doc["dept"] != dept):
            continue
        rows.append({**doc, "kind": row["kind"], "id": row["id"], "score": row["score"]})
    rows = rows[:limit]
    return rows, {"enabled": True, "reason": None, "hits": len(rows)}


# ---------------------------------------------------------------------------
# hygiene (freshness review)
# ---------------------------------------------------------------------------


def load_hygiene_excludes(path: Path | None = None) -> list[str]:
    """Patterns from <data>/kb-context/hygiene_exclude.txt; no file means no exclusions.

    Normalized to NFC like rel_str: a pattern pasted from a file listing may be NFD, and an NFD kana never matches its
    NFC form, so the pattern would silently do nothing.
    """
    src = path or state_dir() / EXCLUDE_FILENAME
    if not src.exists():
        return []
    patterns: list[str] = []
    for raw in src.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):  # only a leading # is a comment; a # inside a path stays
            continue
        patterns.append(unicodedata.normalize("NFC", line))
    return patterns


def is_hygiene_excluded(rel_path: str, patterns: list[str]) -> bool:
    """fnmatchcase: `*` crosses `/`, the same on every platform (PurePath.match would anchor right and stop at `/`)."""
    return any(fnmatch.fnmatchcase(rel_path, pat) for pat in patterns)


def hygiene_due_rows(conn: sqlite3.Connection, patterns: list[str]) -> tuple[list[dict], int]:
    """Overdue documents, oldest first, after exclusion; and how many were excluded.

    The single entry for hygiene-due and status, so both report the same count. The exclusion runs in Python, not SQL:
    a plain glob/like on an unindexed column of an FTS5 table returns no rows, and the limit must be applied after
    excluding, or excluded files would eat the slots.
    """
    t = today()
    sql = (
        "select path, dept, title, last_reviewed, review_after, status from docs "
        "where status != 'archived' "
        "  and ((review_after is not null and review_after <= ?) "
        "       or (review_after is null and last_reviewed is not null and last_reviewed <= ?)) "
        "order by last_reviewed asc, review_after asc"
    )
    rows = [dict(r) for r in conn.execute(sql, (iso(t), iso(t - timedelta(days=REVIEW_INTERVAL_DAYS))))]
    kept = [r for r in rows if not is_hygiene_excluded(r["path"], patterns)]
    return kept, len(rows) - len(kept)


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


def cmd_inject_frontmatter(args: argparse.Namespace) -> int:
    root = kb_root(args.kb_dir)
    injected = skipped = 0
    errors: list[str] = []
    samples: list[dict[str, Any]] = []
    for path in iter_md_files(root):
        text = read_text(path)
        if text is None:
            errors.append(rel_str(path, root))
            continue
        new_text, added = build_injection(path, text)
        if new_text is None:
            skipped += 1
            continue
        injected += 1
        if len(samples) < 15:
            samples.append({"path": rel_str(path, root), "added_keys": added})
        if not args.dry_run:
            backup_once(path, root)
            write_text(path, new_text)
    emit({"kb_root": str(root), "dry_run": args.dry_run, "injected": injected, "skipped": skipped,
          "errors": errors, "backup_dir": str(backup_dir(root)), "sample": samples})
    return 0


def cmd_reindex(args: argparse.Namespace) -> int:
    root = kb_root(args.kb_dir)
    path = db_path(args.db)
    with connect(path) as conn:
        create_schema(conn)
        indexed_root = get_meta(conn, "kb_root")
        incremental = args.incremental
        if indexed_root and indexed_root != str(root):
            # Another KB: its rows share relative paths with this one, so start over
            conn.execute("delete from docs")
            conn.execute("delete from embeddings where ref_kind = ?", (REF_KIND,))
            incremental = False
        existing: dict[str, float] = {}
        if incremental:
            existing = {r["path"]: r["mtime"] for r in conn.execute("select path, mtime from docs")}
        seen: set[str] = set()
        updated = unchanged = 0
        for md in iter_md_files(root):
            rel = rel_str(md, root)
            seen.add(rel)
            if incremental and rel in existing and existing[rel] >= md.stat().st_mtime:
                unchanged += 1
                continue
            upsert_doc(conn, index_row_for(md, root))
            updated += 1
        removed = 0
        for rel in [r["path"] for r in conn.execute("select path from docs")]:
            if rel not in seen:
                drop_doc(conn, rel)
                removed += 1
        now = datetime.now().isoformat(timespec="seconds")
        set_meta(conn, "kb_root", str(root))
        set_meta(conn, "last_reindex_at", now)
        set_meta(conn, "last_reindex_mode", "incremental" if incremental else "full")
        conn.commit()
        total = conn.execute("select count(*) c from docs").fetchone()["c"]
        # Keep semantic in step with the index; best effort, never fails the reindex
        embed_stats = None if args.no_embed else embed_docs(conn, semantic.SemanticBackend.create())
    emit({"db_path": str(path), "kb_root": str(root), "mode": "incremental" if incremental else "full",
          "updated": updated, "unchanged": unchanged, "removed": removed, "total_indexed": total,
          "last_reindex_at": now, "embed": embed_stats})
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Keyword (FTS5) plus semantic, fused by RRF; each row says where it came from in `via`."""
    query = args.query.strip()
    if len(query) < 3:
        raise SystemExit("query must be at least 3 characters (the index uses a trigram tokenizer)")
    with connect(db_path(args.db)) as conn:
        create_schema(conn)
        fts_rows = _fts_search(conn, query, args.dept, args.limit)
        sem_rows: list[dict] = []
        if args.no_semantic:
            sem_meta = {"enabled": False, "reason": "disabled by --no-semantic"}
        else:
            sem_rows, sem_meta = _semantic_search(conn, query, args.dept, args.limit)
        if sem_rows:
            results = semantic.rrf_merge(fts_rows, sem_rows, args.limit)
        else:
            results = [{**row, "via": ["fts"]} for row in fts_rows]
        indexed = conn.execute("select count(*) c from docs").fetchone()["c"]
        indexed_root = get_meta(conn, "kb_root")
    out: dict[str, Any] = {"query": query, "kb_root": indexed_root, "semantic": sem_meta, "results": results}
    if not indexed:
        out["note"] = "the index is empty: run 'reindex' first"
    configured = configured_kb_root(args.kb_dir)
    if indexed_root and configured and configured != indexed_root:
        out["kb_mismatch"] = (f"these results come from the index of {indexed_root}, not kb_dir {configured}: "
                              "run 'reindex' to index the configured folder")
    emit(out)
    return 0


def cmd_embed(args: argparse.Namespace) -> int:
    path = db_path(args.db)
    with connect(path) as conn:
        create_schema(conn)
        stats = embed_docs(conn, semantic.SemanticBackend.create(), reembed=args.reembed)
    stats["db_path"] = str(path)
    emit(stats)
    # A missing key is a setting, not a failure; API errors exit 1 so a rerun picks up the rest
    return 1 if stats.get("errors", 0) else 0


def cmd_hygiene_due(args: argparse.Namespace) -> int:
    with connect(db_path(args.db)) as conn:
        create_schema(conn)
        rows, _ = hygiene_due_rows(conn, load_hygiene_excludes())
    emit(rows[: args.limit])
    return 0


def cmd_mark_reviewed(args: argparse.Namespace) -> int:
    """Still valid: set the review clock to today. A stale document goes to archive instead."""
    root = kb_root(args.kb_dir)
    target = resolve_kb_path(args.path, root)
    if not target.is_file():
        raise SystemExit(f"file not found: {target}")
    rel = rel_str(target, root)
    if target.suffix.lower() != ".md":
        raise SystemExit(f"not a markdown file: {rel}")
    if Path(rel).parts[0] == ARCHIVE_DIR_NAME:
        # Indexing it again would bring an archived document back into search; move it out of Archive/ instead
        raise SystemExit(f"cannot mark-reviewed under {ARCHIVE_DIR_NAME}/: {rel} "
                         f"(move it out of {ARCHIVE_DIR_NAME}/ first to restore it)")
    text = read_text(target)
    if text is None:
        raise SystemExit(f"cannot read as utf-8: {target}")
    path = db_path(args.db)
    with connect(path) as conn:
        create_schema(conn)
        require_same_kb(conn, root)
        t = today()
        updates = {"last_reviewed": iso(t), "review_after": iso(t + timedelta(days=REVIEW_INTERVAL_DAYS)),
                   "status": "active"}
        new_text = apply_frontmatter_updates(target, text, updates)
        backup_once(target, root)
        write_text(target, new_text)
        upsert_doc(conn, index_row_for(target, root))
        conn.commit()
    emit({"path": rel, "applied": updates, "backup_dir": str(backup_dir(root))})
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    """Move a stale document to Archive/ and bring the index and INDEX.md in line.

    Written to converge, not as a one-way step: when the file has already moved, the index cleanup and the INDEX.md row
    still run, so rerunning a run that stopped halfway finishes the rest.
    """
    root = kb_root(args.kb_dir)
    target = resolve_kb_path(args.path, root)
    rel = rel_str(target, root)
    if Path(rel).parts[0] == ARCHIVE_DIR_NAME:
        raise SystemExit(f"already under {ARCHIVE_DIR_NAME}/: {rel}")
    if rel == INDEX_FILENAME:
        raise SystemExit(f"refusing to archive {INDEX_FILENAME}: archive writes its history there")
    if target.suffix.lower() != ".md" or target.is_dir():
        raise SystemExit(f"not a markdown file: {rel}")

    dest = on_disk_form(root / ARCHIVE_DIR_NAME / rel, root)
    if not resolves_inside(dest, root):
        raise SystemExit(f"archive destination resolves outside kb_dir: {dest.resolve()} "
                         f"({ARCHIVE_DIR_NAME}/ or a folder in it is a link)")
    dest_rel = rel_str(dest, root)
    src_exists = target.exists()
    dest_exists = dest.exists()
    if not src_exists and not dest_exists:
        raise SystemExit(f"file not found: {target}")
    if src_exists and dest_exists:
        raise SystemExit(f"archive destination already exists: {dest_rel} (check it by hand)")

    if args.dry_run:
        # stat only: the dry run never reads INDEX.md, which can be slow on a cloud-synced folder
        emit({"dry_run": True, "path": rel, "dest": dest_rel, "would_move": src_exists,
              "already_moved": dest_exists, "would_record_in_index": INDEX_FILENAME, "reason": args.reason})
        return 0

    path = db_path(args.db)
    with connect(path) as conn:
        create_schema(conn)
        require_same_kb(conn, root)
        moved = False
        if src_exists:
            text = read_text(target)
            if text is None:
                raise SystemExit(f"cannot read as utf-8: {target}")
            backup_once(target, root)
            write_text(target, apply_frontmatter_updates(
                target, text, {"status": "archived", "archived_from": rel, "archived_at": iso(today())}))
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(dest))
            moved = True
        index_result = update_index_for_archive(root, rel, dest_rel, args.reason)
        # Dropping the row is what removes it from search: search does not look at status
        removed_docs, removed_vecs = drop_doc(conn, rel)
        if index_result["updated"]:
            upsert_doc(conn, index_row_for(root / INDEX_FILENAME, root))
        conn.commit()
    emit({"path": rel, "dest": dest_rel, "moved": moved, "already_moved": dest_exists,
          "index_updated": index_result["updated"], "index_note": index_result["reason"],
          "removed_doc_rows": removed_docs, "removed_vectors": removed_vecs,
          "backup_dir": str(backup_dir(root)),
          "restore_hint": f"move '{dest_rel}' back to '{rel}', then run 'reindex --incremental'"})
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    path = db_path(args.db)
    with connect(path) as conn:
        create_schema(conn)
        total = conn.execute("select count(*) c from docs").fetchone()["c"]
        by_dept = {r["dept"]: r["c"] for r in conn.execute(
            "select dept, count(*) c from docs group by dept order by dept")}
        by_status = {r["status"]: r["c"] for r in conn.execute(
            "select status, count(*) c from docs group by status order by status")}
        due_rows, excluded = hygiene_due_rows(conn, load_hygiene_excludes())
        meta = {r["key"]: r["value"] for r in conn.execute("select key, value from meta")}
        # Coverage, not just "is the backend usable": search keeps answering from FTS when every embed failed
        embedded = _embedded_count(conn)
    emit({"db_path": str(path), "kb_root": meta.get("kb_root"), "schema_version": meta.get("schema_version"),
          "last_reindex_at": meta.get("last_reindex_at"), "last_reindex_mode": meta.get("last_reindex_mode"),
          "total_indexed": total, "semantic_embedded": embedded, "semantic_missing": total - embedded,
          "semantic_key_set": semantic.SemanticBackend.create().available,
          "by_dept": by_dept, "by_status": by_status, "hygiene_due": len(due_rows),
          "hygiene_excluded": excluded, "hygiene_exclude_file": str(state_dir() / EXCLUDE_FILENAME)})
    return 0


def emit(value: Any) -> None:
    """JSON as UTF-8 bytes, whatever the locale."""
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    out = getattr(sys.stdout, "buffer", None)
    if out is None:
        sys.stdout.write(data.decode("utf-8"))
    else:
        sys.stdout.flush()
        out.write(data)
        out.flush()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Index, search and freshness tracking for a Markdown knowledge base.")
    parser.add_argument("--kb-dir", default="", help="the knowledge base folder (the plugin's kb_dir option)")
    parser.add_argument("--db", default="", help="index file (the plugin's kb_sqlite_path option); "
                                                 "empty means <data>/kb-context/kb-index.sqlite3")
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("inject-frontmatter", help="add freshness frontmatter to every .md (idempotent)")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_inject_frontmatter)

    p = sub.add_parser("reindex", help="rebuild the FTS5 index, then embed changed documents")
    p.add_argument("--incremental", action="store_true", help="only files whose mtime is newer than the index")
    p.add_argument("--no-embed", action="store_true", help="skip embedding after the reindex")
    p.set_defaults(func=cmd_reindex)

    p = sub.add_parser("search", help="keyword + semantic search (reads the index only)")
    p.add_argument("query")
    p.add_argument("--dept", help="top-level folder to search in")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--no-semantic", action="store_true", help="keyword only (no Gemini call)")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("embed", help="embed indexed documents whose content changed")
    p.add_argument("--reembed", action="store_true", help="embed every document again")
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("hygiene-due", help="documents past their review date, oldest first")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_hygiene_due)

    p = sub.add_parser("mark-reviewed", help="still valid: set last_reviewed to today")
    p.add_argument("path")
    p.set_defaults(func=cmd_mark_reviewed)

    p = sub.add_parser("archive", help=f"stale: move to {ARCHIVE_DIR_NAME}/ and update the index and INDEX.md")
    p.add_argument("path")
    p.add_argument("--reason", default="stale", help="why, recorded in INDEX.md's history")
    p.add_argument("--dry-run", action="store_true", help="show the plan only")
    p.set_defaults(func=cmd_archive)

    p = sub.add_parser("status", help="index summary")
    p.set_defaults(func=cmd_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
