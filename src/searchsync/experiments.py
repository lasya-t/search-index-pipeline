from __future__ import annotations

import time

import pandas as pd

from searchsync.corpus import QUERIES, articles
from searchsync.index import full_reindex, incremental, open_index, reconcile, search
from searchsync.source import connect, edit, hard_delete, reset, soft_delete


def relevance(per_topic: int = 60) -> pd.DataFrame:
    """Precision@5 and mean reciprocal rank over the judged queries, for a few index settings."""
    src = connect()
    rows = articles(per_topic)
    reset(src, rows)
    topic = {r["id"]: r["topic"] for r in rows}
    out = []
    for tok in ("unicode61", "porter unicode61"):
        ix = open_index(tokenizer=tok)
        full_reindex(src, ix)
        for w in (1.0, 5.0):
            p5, rr = [], []
            for q, t in QUERIES:
                ok = {t} if isinstance(t, str) else set(t)
                hits = search(ix, q, k=20, title_weight=w)
                p5.append(sum(topic[h] in ok for h in hits[:5]) / 5)
                first = next((i for i, h in enumerate(hits) if topic[h] in ok), None)
                rr.append(0 if first is None else 1 / (first + 1))
            out.append({"tokenizer": tok, "title_weight": w, "precision_at_5": round(sum(p5) / len(p5), 3),
                        "mrr": round(sum(rr) / len(rr), 3),
                        "queries_with_no_right_answer_in_top_5": sum(p == 0 for p in p5)})
    return pd.DataFrame(out)


def stemming_examples() -> pd.DataFrame:
    """Queries where the two tokenizers disagree, with the topics of their top 5."""
    src = connect()
    rows = articles()
    reset(src, rows)
    topic = {r["id"]: r["topic"] for r in rows}
    ixs = {t: open_index(tokenizer=t) for t in ("unicode61", "porter unicode61")}
    for ix in ixs.values():
        full_reindex(src, ix)
    out = []
    for q, t in QUERIES:
        tops = {k: [topic[h] for h in search(ix, q)] for k, ix in ixs.items()}
        if tops["unicode61"] != tops["porter unicode61"]:
            out.append({"query": q, "right_topic": t if isinstance(t, str) else "/".join(t),
                        "unicode61_top5": ", ".join(tops["unicode61"]), "porter_top5": ", ".join(tops["porter unicode61"])})
    return pd.DataFrame(out)


def missed_updates() -> pd.DataFrame:
    """Edits that a sync by watermark can miss, and what catches them."""
    src = connect()
    reset(src, articles())
    rows = []
    for lookback in (0.0, 60.0):
        ix = open_index()
        full_reindex(src, ix)
        edit(src, 10, title="Roaming in Japan zzlate")                 # an ordinary edit
        incremental(src, ix, lookback)
        edit(src, 11, title="Roaming in Peru zzlate", at_seconds_ago=20)  # committed late, older timestamp
        soft_delete(src, 12)
        hard_delete(src, 13)
        incremental(src, ix, lookback)
        found = set(search(ix, "zzlate", k=10))
        indexed = {r[0] for r in ix.execute("select rowid from docs").fetchall()}
        before = {"ordinary edit visible": 10 in found, "late-committed edit visible": 11 in found,
                  "soft-deleted gone": 12 not in indexed, "hard-deleted gone": 13 not in indexed}
        reconcile(src, ix)
        indexed = {r[0] for r in ix.execute("select rowid from docs").fetchall()}
        rows.append({"lookback_s": lookback, **before, "hard-deleted gone after reconcile": 13 not in indexed})
        reset(src, articles())
    return pd.DataFrame(rows)


def sync_cost(per_topic: int = 2_500, edits: int = 200) -> pd.DataFrame:
    """Full rebuild against an incremental sync after a day's edits, on 20,000 articles."""
    src = connect()
    reset(src, articles(per_topic))
    ix = open_index()
    t = time.perf_counter()
    n = full_reindex(src, ix)
    full = time.perf_counter() - t
    for i in range(edits):
        edit(src, i * 97 % (per_topic * 8), body=f"updated body {i}")
    t = time.perf_counter()
    r = incremental(src, ix, lookback_s=60)
    inc = time.perf_counter() - t
    return pd.DataFrame([{"sync": "full rebuild", "rows_read": n, "seconds": round(full, 2)},
                         {"sync": "incremental (60 s lookback)", "rows_read": r["rows_read"], "seconds": round(inc, 3)}])
