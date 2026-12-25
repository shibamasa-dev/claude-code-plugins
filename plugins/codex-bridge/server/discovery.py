"""Remember which apps and tools were seen, to report new ones. Never used to decide what may run."""
from contextlib import closing
import sqlite3
from datetime import datetime, timezone


def observe(root, kind, items):
    """Return new IDs in this filtered page. No removals inferred from missing rows."""
    if not items:
        return {}
    try:
        with closing(sqlite3.connect(root / "discovery.sqlite3", timeout=2)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS seen (
                kind TEXT NOT NULL, connector TEXT NOT NULL, name TEXT NOT NULL,
                first_seen TEXT NOT NULL, initial INTEGER NOT NULL,
                PRIMARY KEY(kind, connector, name))""")
            initial = not db.execute("SELECT 1 FROM seen WHERE kind=? LIMIT 1", (kind,)).fetchone()
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            added = []
            for connector, name in items:
                result = db.execute("INSERT OR IGNORE INTO seen VALUES (?, ?, ?, ?, ?)",
                                    (kind, connector, name, now, initial))
                if result.rowcount and not initial:
                    item = {"connectorId": connector}
                    if kind == "tool":
                        item["tool"] = name
                    added.append(item)
            if initial:
                return {"baseline": True}
            return {"firstSeen": added} if added else {}
    except (sqlite3.Error, OSError):
        # Never turn an already completed external action into a retryable error.
        return {"warning": "Discovery log unavailable"}
