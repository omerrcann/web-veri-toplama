"""Crawler for https://books.toscrape.com — a sandbox site built for scraping practice."""

from __future__ import annotations

import logging
from collections.abc import Iterator

from .fetcher import PoliteFetcher
from .parsers import RawBook, next_page_url, parse_book_list, parse_categories

log = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com/"


def crawl_books(
    fetcher: PoliteFetcher,
    max_categories: int | None = None,
    max_pages_per_category: int | None = None,
) -> Iterator[RawBook]:
    """Walk category by category so each book gets its category label."""
    home = fetcher.get(BASE_URL)
    categories = parse_categories(home, BASE_URL)
    if max_categories:
        categories = categories[:max_categories]
    log.info("Found %d categories", len(categories))

    for i, (name, url) in enumerate(categories, start=1):
        page, page_url = 0, url
        while page_url:
            page += 1
            html = fetcher.get(page_url)
            books = parse_book_list(html, page_url, category=name)
            log.info("[%d/%d] %s page %d: %d books", i, len(categories), name, page, len(books))
            yield from books
            if max_pages_per_category and page >= max_pages_per_category:
                break
            page_url = next_page_url(html, page_url)
