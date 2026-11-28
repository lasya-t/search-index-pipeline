"""Needs Postgres: set TEST_DATABASE_URL."""
import os

import pytest

from searchsync.corpus import QUERIES, TOPICS, articles
from searchsync.index import full_reindex, incremental, open_index, reconcile, search
from searchsync.source import connect, edit, hard_delete, reset, soft_delete

DSN = os.getenv("TEST_DATABASE_URL")


def test_corpus_and_queries_line_up():
    rows = articles(5)
    assert len(rows) == 5 * len(TOPICS)
    for _, t in QUERIES:
        assert all(x in TOPICS for x in ((t,) if isinstance(t, str) else t))


def test_search_or_matches_any_word():
    ix = open_index()
    ix.execute("insert into docs (rowid, title, body) values (1, 'alpha', 'x'), (2, 'beta', 'y')")
    assert set(search(ix, "alpha beta")) == {1, 2}
    assert search(ix, "!!!") == []


@pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")
class TestSync:
    @pytest.fixture
    def setup(self):
        src = connect(DSN)
        reset(src, articles(10))
        ix = open_index()
        full_reindex(src, ix)
        yield src, ix
        src.close()

    def test_incremental_reads_only_changes(self, setup):
        src, ix = setup
        edit(src, 3, title="quokka")
        assert incremental(src, ix)["rows_read"] == 1
        assert search(ix, "quokka") == [3]

    def test_late_commit_needs_lookback(self, setup):
        src, ix = setup
        edit(src, 4, title="first")
        incremental(src, ix)
        edit(src, 5, title="wombat", at_seconds_ago=20)
        incremental(src, ix)
        assert search(ix, "wombat") == []
        incremental(src, ix, lookback_s=60)
        assert search(ix, "wombat") == [5]

    def test_deletes(self, setup):
        src, ix = setup
        soft_delete(src, 6)
        hard_delete(src, 7)
        incremental(src, ix)
        ids = {r[0] for r in ix.execute("select rowid from docs")}
        assert 6 not in ids and 7 in ids
        assert reconcile(src, ix) == 1
        assert 7 not in {r[0] for r in ix.execute("select rowid from docs")}
