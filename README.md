# search-index-pipeline

Keeping a search index in step with a Postgres table of support articles, and checking that search returns
the right ones. The index is SQLite FTS5 with BM25 ranking. The tracker listed OpenSearch; FTS5 runs in-process
with no service to manage, and every sync problem below is the same with either.

## How it works

- **Source:** an `articles` table in Postgres with `updated_at` and a soft-delete flag.
- **Full rebuild:** reread everything.
- **Incremental sync:** reread rows with `updated_at` after the last watermark, upsert them, remove soft-deleted
  ones, and move the watermark. Optionally reread a *lookback* window before the watermark too.
- **Reconcile:** compare the ids in the index with the ids in Postgres and drop the ones that are gone.
- **Search:** query words are OR-ed together (FTS5 defaults to AND, which fails long natural questions), ranked
  by BM25, optionally with the title weighted higher.

The corpus is 480 templated articles over 8 topics (roaming, eSIM, porting, billing and so on), each with a
"see also" line naming another topic's keywords. 22 queries are written the way customers type, each with its
right topic.

## Results

`python -m searchsync` (with `DATABASE_URL` set).

**What each sync sees**

| lookback | ordinary edit | edit committed late | soft delete | hard delete | hard delete after reconcile |
|---|---|---|---|---|---|
| none | ✓ | **missed** | ✓ | **still in the index** | ✓ |
| 60 s | ✓ | ✓ | ✓ | still in the index | ✓ |

- **The late-commit gap.** A transaction that started before the last sync but committed after it carries an
  `updated_at` *older* than the watermark. A sync that only reads `updated_at > watermark` never sees it, and the
  article stays stale until someone edits it again. Rereading a short window before the watermark closes the gap.
  Upserts are idempotent, so reading some rows twice is harmless.
- **Hard deletes leave nothing to read.** No row means no change for the sync to notice. Either soft-delete in
  the source, or reconcile ids now and then.

**Cost** (20,000 articles, 200 edits): a full rebuild read 20,000 rows in 0.38 s; the incremental sync with a
60-second lookback read 201 rows in 0.011 s. The one extra row came from the lookback window.

**Relevance on the 22 judged queries**

| tokenizer | title weight | precision@5 | MRR | queries with nothing right in the top 5 |
|---|---|---|---|---|
| unicode61 | 1 | **1.000** | **1.000** | 0 |
| unicode61 | 5 | 0.991 | 1.000 | 0 |
| porter (stemming) | 1 | 0.945 | 0.938 | 1 |
| porter (stemming) | 5 | 0.945 | 0.938 | 1 |

I expected stemming to help. It made things worse. "set up autopay" matched "**Setting** up an eSIM" once
*setting* became *set*, and all five results were eSIM articles. "someone took my phone" pulled in a 5G article.
Stemming widens every match, including the common words. Weighting the title higher changed nothing useful
here. One query ("transfer phone number to a new phone") counts both eSIM and porting as right, because it
honestly means either.

Templated articles share a lot of wording, so these numbers flatter search. The point is the method: keep a set
of judged queries next to the index and rerun it whenever the tokenizer, the weights or the query parsing change.

## Layout

```
src/searchsync/corpus.py       articles and judged queries
src/searchsync/source.py       the Postgres table, edits and deletes
src/searchsync/index.py        FTS5 index, full and incremental sync, reconcile, search
src/searchsync/experiments.py  the tables above
tests/                         pytest (the sync tests need TEST_DATABASE_URL)
```

## Run

```
pip install -r requirements.txt
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
PYTHONPATH=src python -m searchsync
TEST_DATABASE_URL=$DATABASE_URL pytest -q
```
