"""Command line interface.

    python -m scraper books   [--max-categories N] [--max-pages N] [--delay S]
    python -m scraper quotes  [--max-pages N] [--browser chrome|edge|firefox]
    python -m scraper report
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from . import storage
from .analysis import write_report
from .books import crawl_books
from .cleaning import clean_books
from .fetcher import PoliteFetcher

DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "books.db"
REPORT_DIR = Path("reports")

log = logging.getLogger("scraper")


def cmd_books(args: argparse.Namespace) -> int:
    fetcher = PoliteFetcher(delay=args.delay)
    raw = [b.to_dict() for b in crawl_books(fetcher, args.max_categories, args.max_pages)]
    df = clean_books(raw)
    log.info("Scraped %d rows, kept %d after cleaning", len(raw), len(df))

    with storage.connect(args.db) as conn:
        run_id = storage.save_run(conn, df, source="books.toscrape.com")
        changes = storage.price_changes(conn)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = storage.export_csv(df, DATA_DIR / f"books_{stamp}.csv")
    log.info("Run #%d saved to %s and %s", run_id, args.db, csv_path)
    if len(changes):
        log.info("%d price changes since the previous run", len(changes))
    return 0


def cmd_quotes(args: argparse.Namespace) -> int:
    import pandas as pd

    from .dynamic import crawl_quotes_js

    quotes = crawl_quotes_js(max_pages=args.max_pages, browser=args.browser)
    path = storage.export_csv(pd.DataFrame(quotes), DATA_DIR / "quotes_js.csv")
    log.info("Saved %d quotes to %s", len(quotes), path)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    if not Path(args.db).exists():
        log.error("No database at %s. Run `python -m scraper books` first.", args.db)
        return 1
    with storage.connect(args.db) as conn:
        df = storage.latest_snapshot(conn)
        changes = storage.price_changes(conn)
    if df.empty:
        log.error("Database is empty.")
        return 1
    path = write_report(df, changes, args.out)
    log.info("Report written to %s", path)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scraper", description="Polite web data collection pipeline")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("books", help="scrape books.toscrape.com into SQLite + CSV")
    b.add_argument("--max-categories", type=int, default=None)
    b.add_argument("--max-pages", type=int, default=None, help="pages per category")
    b.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    b.add_argument("--db", default=str(DB_PATH))
    b.set_defaults(func=cmd_books)

    q = sub.add_parser("quotes", help="scrape a JavaScript-rendered page with Selenium")
    q.add_argument("--max-pages", type=int, default=3)
    q.add_argument("--browser", choices=["chrome", "edge", "firefox"], default="chrome")
    q.set_defaults(func=cmd_quotes)

    r = sub.add_parser("report", help="statistics + charts from the latest run")
    r.add_argument("--db", default=str(DB_PATH))
    r.add_argument("--out", default=str(REPORT_DIR))
    r.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
