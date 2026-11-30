"""HTML -> raw records. Parsers return strings exactly as they appear on the page;
type conversion happens in :mod:`scraper.cleaning`."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup


@dataclass
class RawBook:
    title: str
    url: str
    price: str  # e.g. "£51.77"
    rating: str  # e.g. "Three"
    availability: str  # e.g. "In stock"
    category: str

    def to_dict(self) -> dict:
        return asdict(self)


def parse_categories(html: str, base_url: str) -> list[tuple[str, str]]:
    """Return ``(name, absolute_url)`` for every category in the sidebar."""
    soup = BeautifulSoup(html, "lxml")
    links = soup.select("div.side_categories ul li ul li a")
    return [(a.get_text(strip=True), urljoin(base_url, a["href"])) for a in links]


def parse_book_list(html: str, page_url: str, category: str | None = None) -> list[RawBook]:
    """Parse every product card on a listing page."""
    soup = BeautifulSoup(html, "lxml")
    if category is None:
        h1 = soup.select_one("div.page-header h1")
        category = h1.get_text(strip=True) if h1 else ""

    books = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        rating_tag = card.select_one("p.star-rating")
        rating_classes = [c for c in (rating_tag.get("class", []) if rating_tag else []) if c != "star-rating"]
        books.append(
            RawBook(
                title=link.get("title") or link.get_text(strip=True),
                url=urljoin(page_url, link["href"]),
                price=card.select_one("p.price_color").get_text(strip=True),
                rating=rating_classes[0] if rating_classes else "",
                availability=card.select_one("p.availability").get_text(strip=True),
                category=category,
            )
        )
    return books


def next_page_url(html: str, page_url: str) -> str | None:
    """URL of the next listing page, or ``None`` on the last page."""
    soup = BeautifulSoup(html, "lxml")
    nxt = soup.select_one("li.next a")
    return urljoin(page_url, nxt["href"]) if nxt else None
