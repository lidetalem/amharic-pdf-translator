"""Storage: Postgres (Neon or Supabase) when DATABASE_URL is set, otherwise local SQLite."""
import os
from contextlib import closing
from pathlib import Path

CACHE_FILE = Path("cache/translations.db")
SCHEMA = (
    "create table if not exists cache (k text primary key, v text)",
    "create table if not exists docs (id text primary key, name text, data {blob}, created double precision)",
    "create table if not exists jobs (id text primary key, status text, done int, total int, "
    "error text, failed text, result {blob}, created double precision)",
)


def query(sql: str, args: tuple = ()) -> list:
    """Run one statement in its own transaction. Use ? for parameters."""
    url = os.getenv("DATABASE_URL", "")
    if url:
        import psycopg
        connection = psycopg.connect(url, prepare_threshold=None)
        sql = sql.replace("?", "%s")
    else:
        import sqlite3
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(CACHE_FILE)
    with closing(connection) as db, db:
        for statement in SCHEMA:
            db.execute(statement.format(blob="bytea" if url else "blob"))
        cursor = db.execute(sql, args)
        return cursor.fetchall() if cursor.description else []
