"""Crawler for https://books.toscrape.com — a sandbox site built for scraping practice."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator

from .fetcher import PoliteFetcher
from .parsers import RawBook, next_page_url, parse_book_list, parse_categories

log = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com/"

# (category index, category count, category name, page number, books on page)
ProgressCallback = Callable[[int, int, str, int, int], None]


def list_categories(fetcher: PoliteFetcher) -> list[tuple[str, str]]:
    return parse_categories(fetcher.get(BASE_URL), BASE_URL)


def crawl_books(
    fetcher: PoliteFetcher,
    max_categories: int | None = None,
    max_pages_per_category: int | None = None,
    categories: list[tuple[str, str]] | None = None,
    on_page: ProgressCallback | None = None,
) -> Iterator[RawBook]:
    """Walk category by category so each book gets its category label.

    ``categories`` lets the caller pass an explicit (name, url) list; otherwise
    every category on the home page is crawled.
    """
    if categories is None:
        categories = list_categories(fetcher)
    if max_categories:
        categories = categories[:max_categories]
    log.info("Crawling %d categories", len(categories))

    for i, (name, url) in enumerate(categories, start=1):
        page, page_url = 0, url
        while page_url:
            page += 1
            html = fetcher.get(page_url)
            books = parse_book_list(html, page_url, category=name)
            log.info("[%d/%d] %s page %d: %d books", i, len(categories), name, page, len(books))
            if on_page:
                on_page(i, len(categories), name, page, len(books))
            yield from books
            if max_pages_per_category and page >= max_pages_per_category:
                break
            page_url = next_page_url(html, page_url)
