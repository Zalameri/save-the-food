"""SQLite storage. Every query is parameterised; the schema is created idempotently."""
import sqlite3
from datetime import date

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  expires_on TEXT NOT NULL,
  added_on TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','eaten','shared','wasted')),
  closed_on TEXT,
  demo INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_items_status ON items(status, expires_on);
"""
CLOSED = ("eaten", "shared", "wasted")


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def add_item(db, name: str, expires_on: str, today: date, demo: bool = False) -> int:
    cur = db.execute(
        "INSERT INTO items (name, expires_on, added_on, demo) VALUES (?, ?, ?, ?)",
        (name, expires_on, today.isoformat(), 1 if demo else 0),
    )
    db.commit()
    return cur.lastrowid


def active_items(db) -> list[sqlite3.Row]:
    return db.execute(
        "SELECT * FROM items WHERE status = 'active' ORDER BY expires_on ASC, id ASC"
    ).fetchall()


def close_item(db, item_id: int, status: str, today: date) -> bool:
    if status not in CLOSED:
        raise ValueError("حالة غير معروفة")
    cur = db.execute(
        "UPDATE items SET status = ?, closed_on = ? WHERE id = ? AND status = 'active'",
        (status, today.isoformat(), item_id),
    )
    db.commit()
    return cur.rowcount == 1


def reopen_item(db, item_id: int) -> bool:
    """Undo a close (a mis-tap on "wasted"): put a closed item back on the shelf."""
    cur = db.execute(
        "UPDATE items SET status = 'active', closed_on = NULL WHERE id = ? AND status != 'active'",
        (item_id,),
    )
    db.commit()
    return cur.rowcount == 1


def set_expiry(db, item_id: int, expires_on: str) -> bool:
    cur = db.execute(
        "UPDATE items SET expires_on = ? WHERE id = ? AND status = 'active'",
        (expires_on, item_id),
    )
    db.commit()
    return cur.rowcount == 1


def counts(db) -> dict:
    out = {s: 0 for s in CLOSED}
    for row in db.execute("SELECT status, COUNT(*) AS n FROM items WHERE status != 'active' GROUP BY status"):
        out[row["status"]] = row["n"]
    return out


def counts_since(db, since: date) -> dict:
    """Closed items from `since` (inclusive) on, e.g. the last 7 days. Demo rows are left out."""
    out = {s: 0 for s in CLOSED}
    rows = db.execute(
        "SELECT status, COUNT(*) AS n FROM items "
        "WHERE status != 'active' AND closed_on >= ? AND demo = 0 GROUP BY status",
        (since.isoformat(),),
    )
    for row in rows:
        out[row["status"]] = row["n"]
    return out


def clear_demo(db) -> int:
    cur = db.execute("DELETE FROM items WHERE demo = ?", (1,))
    db.commit()
    return cur.rowcount
