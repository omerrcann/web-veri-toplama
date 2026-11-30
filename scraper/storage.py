"""SQLite storage with price history.

Each scrape is a *run*; every product gets a *snapshot* per run. Keeping
snapshots (instead of overwriting prices) is what makes price tracking possible.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    item_count  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    url         TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    category    TEXT,
    rating      INTEGER,
    first_seen  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshots (
    run_id      INTEGER NOT NULL REFERENCES runs(id),
    product_id  INTEGER NOT NULL REFERENCES products(id),
    price       REAL NOT NULL,
    in_stock    INTEGER NOT NULL,
    PRIMARY KEY (run_id, product_id)
);
CREATE INDEX IF NOT EXISTS idx_snapshots_product ON snapshots(product_id);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def save_run(conn: sqlite3.Connection, df: pd.DataFrame, source: str, started_at: str | None = None) -> int:
    """Store one cleaned scrape. Returns the new run id."""
    started_at = started_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conn:
        run_id = conn.execute(
            "INSERT INTO runs (source, started_at, item_count) VALUES (?, ?, ?)",
            (source, started_at, len(df)),
        ).lastrowid
        for row in df.itertuples(index=False):
            rating = None if pd.isna(row.rating) else int(row.rating)
            conn.execute(
                """INSERT INTO products (url, title, category, rating, first_seen)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(url) DO UPDATE SET
                       title = excluded.title,
                       category = excluded.category,
                       rating = excluded.rating""",
                (row.url, row.title, row.category, rating, started_at),
            )
            product_id = conn.execute("SELECT id FROM products WHERE url = ?", (row.url,)).fetchone()[0]
            conn.execute(
                "INSERT OR REPLACE INTO snapshots (run_id, product_id, price, in_stock) VALUES (?, ?, ?, ?)",
                (run_id, product_id, float(row.price), int(bool(row.in_stock))),
            )
    return run_id


def latest_snapshot(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every product with its price from the most recent run."""
    return pd.read_sql_query(
        """SELECT p.title, p.category, p.rating, s.price, s.in_stock, p.url, r.started_at AS scraped_at
           FROM snapshots s
           JOIN products p ON p.id = s.product_id
           JOIN runs r ON r.id = s.run_id
           WHERE s.run_id = (SELECT MAX(id) FROM runs)
           ORDER BY p.category, p.title""",
        conn,
    )


def price_changes(conn: sqlite3.Connection) -> pd.DataFrame:
    """Products whose price differs between the last two runs."""
    return pd.read_sql_query(
        """WITH last_two AS (
               SELECT id FROM runs ORDER BY id DESC LIMIT 2
           ),
           cur AS (SELECT * FROM snapshots WHERE run_id = (SELECT MAX(id) FROM last_two)),
           prev AS (SELECT * FROM snapshots WHERE run_id = (SELECT MIN(id) FROM last_two))
           SELECT p.title, p.category, prev.price AS old_price, cur.price AS new_price,
                  ROUND(cur.price - prev.price, 2) AS diff,
                  ROUND(100.0 * (cur.price - prev.price) / prev.price, 2) AS pct_change
           FROM cur
           JOIN prev ON prev.product_id = cur.product_id
           JOIN products p ON p.id = cur.product_id
           WHERE (SELECT COUNT(*) FROM last_two) = 2 AND cur.price <> prev.price
           ORDER BY ABS(cur.price - prev.price) DESC""",
        conn,
    )


def export_csv(df: pd.DataFrame, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Excel opens Turkish/special characters correctly
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path
