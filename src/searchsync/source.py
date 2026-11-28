"""The source of truth: an `articles` table in Postgres that support staff edit during the day."""
from __future__ import annotations

import os

import psycopg

DEFAULT_DSN = "postgresql://postgres@/postgres?host=/tmp/pg&port=5433"


def connect(dsn: str | None = None) -> psycopg.Connection:
    return psycopg.connect(dsn or os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL") or DEFAULT_DSN,
                           autocommit=True)


def reset(con, rows: list[dict]) -> None:
    con.execute("drop table if exists articles")
    con.execute("""create table articles (
        id int primary key, title text not null, body text not null, topic text not null,
        deleted boolean not null default false,
        updated_at timestamptz not null default clock_timestamp())""")
    with con.cursor() as cur:
        # last edited some time in the past month, so today's edits are the only recent rows
        cur.executemany("insert into articles (id, title, body, topic, updated_at) values (%(id)s, %(title)s, "
                        "%(body)s, %(topic)s, now() - interval '1 day' - random() * interval '30 days')",
                        rows)


def edit(con, article_id: int, title: str | None = None, body: str | None = None, at_seconds_ago: float = 0.0):
    """An edit. `at_seconds_ago` stamps updated_at in the past, as happens when a long transaction started
    earlier and commits now: its timestamp is older than rows that are already visible."""
    con.execute("""update articles set title = coalesce(%s, title), body = coalesce(%s, body),
                   updated_at = clock_timestamp() - make_interval(secs => %s) where id = %s""",
                [title, body, at_seconds_ago, article_id])


def soft_delete(con, article_id: int):
    con.execute("update articles set deleted = true, updated_at = clock_timestamp() where id = %s", [article_id])


def hard_delete(con, article_id: int):
    con.execute("delete from articles where id = %s", [article_id])
