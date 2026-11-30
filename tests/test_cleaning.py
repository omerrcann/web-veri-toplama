import pytest

from scraper.cleaning import clean_books, parse_price, parse_rating


@pytest.mark.parametrize(
    "text, expected",
    [
        ("£51.77", 51.77),
        ("Â£51.77", 51.77),  # mojibake from a wrong charset
        ("£1,234.50", 1234.5),
        ("1.234,50 TL", 1234.5),
        ("299 TL", 299.0),
        ("149,90 TL", 149.9),
        ("", None),
        (None, None),
        ("free", None),
    ],
)
def test_parse_price(text, expected):
    assert parse_price(text) == expected


def test_parse_rating():
    assert parse_rating("Three") == 3
    assert parse_rating(" five ") == 5
    assert parse_rating("Zero") is None


def _raw(**overrides):
    row = {
        "title": "  A   Book ",
        "url": "https://x/a",
        "price": "£10.00",
        "rating": "Four",
        "availability": "In stock",
        "category": " Travel ",
    }
    row.update(overrides)
    return row


def test_clean_books_types_and_dedup():
    df = clean_books(
        [
            _raw(),
            _raw(),  # duplicate URL
            _raw(url="https://x/b", price="n/a"),  # unparseable price -> dropped
            _raw(url="https://x/c", availability="Out of stock", rating="One"),
        ]
    )
    assert list(df["url"]) == ["https://x/a", "https://x/c"]
    assert df.loc[0, "title"] == "A Book"
    assert df.loc[0, "category"] == "Travel"
    assert df.loc[0, "price"] == 10.0
    assert df.loc[0, "rating"] == 4
    assert bool(df.loc[0, "in_stock"]) is True
    assert bool(df.loc[1, "in_stock"]) is False
    assert df.attrs["dropped_rows"] == 2


def test_clean_books_empty():
    assert clean_books([]).empty
