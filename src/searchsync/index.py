"""A SQLite FTS5 search index kept in step with the Postgres table."""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def open_index(path: str = ":memory:", tokenizer: str = "porter unicode61") -> sqlite3.Connection:
    ix = sqlite3.connect(path)
    ix.execute(f"create virtual table if not exists docs using fts5(title, body, tokenize = '{tokenizer}')")
    ix.execute("create table if not exists sync_state (k text primary key, watermark text)")
    return ix


def _upsert(ix, rows) -> int:
    n = 0
    for r in rows:
        ix.execute("delete from docs where rowid = ?", [r[0]])
        if not r[3]:  # not soft-deleted
            ix.execute("insert into docs (rowid, title, body) values (?, ?, ?)", [r[0], r[1], r[2]])
        n += 1
    return n


def full_reindex(src, ix) -> int:
    ix.execute("delete from docs")
    rows = src.execute("select id, title, body, deleted, updated_at from articles").fetchall()
    _upsert(ix, rows)
    wm = max((r[4] for r in rows), default=EPOCH)
    ix.execute("insert or replace into sync_state values ('articles', ?)", [wm.isoformat()])
    ix.commit()
    return len(rows)


def watermark(ix) -> datetime:
    r = ix.execute("select watermark from sync_state where k = 'articles'").fetchone()
    return datetime.fromisoformat(r[0]) if r else EPOCH


def incremental(src, ix, lookback_s: float = 0.0) -> dict:
    """Re-read rows changed since the watermark. With lookback, also re-read a window before it: a row whose
    transaction started earlier can commit with an older timestamp after the last sync ran."""
    since = watermark(ix) - timedelta(seconds=lookback_s)
    rows = src.execute("select id, title, body, deleted, updated_at from articles where updated_at > %s",
                       [since]).fetchall()
    n = _upsert(ix, rows)
    if rows:
        wm = max(max(r[4] for r in rows), watermark(ix))
        ix.execute("insert or replace into sync_state values ('articles', ?)", [wm.isoformat()])
    ix.commit()
    return {"rows_read": n}


def reconcile(src, ix) -> int:
    """Hard deletes leave no row to read, so compare ids now and then and drop what's gone."""
    live = {r[0] for r in src.execute("select id from articles where not deleted").fetchall()}
    indexed = {r[0] for r in ix.execute("select rowid from docs").fetchall()}
    gone = indexed - live
    ix.executemany("delete from docs where rowid = ?", [(g,) for g in gone])
    ix.commit()
    return len(gone)


def search(ix, query: str, k: int = 5, title_weight: float = 1.0) -> list[int]:
    """Words are OR-ed so a long natural question still matches; bm25 ranks (lower is better)."""
    words = re.findall(r"[A-Za-z0-9]+", query.lower())
    if not words:
        return []
    expr = " OR ".join(f'"{w}"' for w in words)
    return [r[0] for r in ix.execute(
        f"select rowid from docs where docs match ? order by bm25(docs, {title_weight}, 1.0) limit ?",
        [expr, k]).fetchall()]
