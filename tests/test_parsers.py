from pathlib import Path

from scraper.dynamic import parse_quotes
from scraper.parsers import next_page_url, parse_book_list, parse_categories

FIXTURES = Path(__file__).parent / "fixtures"
HOME = (FIXTURES / "home_page.html").read_text(encoding="utf-8")
TRAVEL = (FIXTURES / "category_page.html").read_text(encoding="utf-8")
TRAVEL_URL = "https://books.toscrape.com/catalogue/category/books/travel_2/index.html"


def test_categories_are_absolute_urls():
    cats = parse_categories(HOME, "https://books.toscrape.com/")
    assert len(cats) == 50
    assert cats[0] == ("Travel", TRAVEL_URL)


def test_book_list_fields():
    books = parse_book_list(TRAVEL, TRAVEL_URL)
    assert len(books) == 11
    first = books[0]
    assert first.title == "It's Only the Himalayas"
    assert first.category == "Travel"  # read from <h1> when not given
    assert first.rating == "Two"
    assert first.price.endswith("45.17")
    assert first.availability == "In stock"
    assert first.url == "https://books.toscrape.com/catalogue/its-only-the-himalayas_981/index.html"


def test_pagination():
    assert next_page_url(HOME, "https://books.toscrape.com/") == "https://books.toscrape.com/catalogue/page-2.html"
    assert next_page_url(TRAVEL, TRAVEL_URL) is None


def test_parse_quotes():
    html = """
    <div class="quote"><span class="text">“Be yourself.”</span>
      <small class="author">Oscar Wilde</small>
      <a class="tag">life</a><a class="tag">self</a></div>"""
    assert parse_quotes(html) == [{"text": "Be yourself.", "author": "Oscar Wilde", "tags": "life, self"}]
