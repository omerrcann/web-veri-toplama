"""Turn raw scraped strings into a typed, validated DataFrame."""

from __future__ import annotations

import re

import pandas as pd

RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
_NUMBER = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def parse_price(text: str | None) -> float | None:
    """'£51.77' -> 51.77, '£1,234.50' -> 1234.5, '1.234,50 TL' -> 1234.5, garbage -> None.

    When both separators appear, the right-most one is the decimal separator.
    """
    if not text:
        return None
    s = re.sub(r"[^\d.,\-]", "", text)
    if "." in s and "," in s:
        thousands, decimal = (".", ",") if s.rfind(",") > s.rfind(".") else (",", ".")
        s = s.replace(thousands, "").replace(decimal, ".")
    else:
        s = s.replace(",", ".")
    match = _NUMBER.search(s)
    return float(match.group()) if match else None


def parse_rating(text: str | None) -> int | None:
    return RATING_WORDS.get((text or "").strip().title())


def clean_books(records: list[dict]) -> pd.DataFrame:
    """Typed columns, trimmed text, no duplicate URLs, invalid rows dropped."""
    columns = ["title", "url", "category", "price", "rating", "in_stock"]
    if not records:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(records)
    df["title"] = df["title"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    df["category"] = df["category"].astype(str).str.strip()
    df["price"] = df["price"].map(parse_price).astype("Float64")
    df["rating"] = df["rating"].map(parse_rating).astype("Int64")
    df["in_stock"] = df["availability"].astype(str).str.contains("in stock", case=False)

    before = len(df)
    df = df.dropna(subset=["title", "url", "price"])
    df = df[df["price"] >= 0]
    df = df.drop_duplicates(subset="url", keep="first")
    dropped = before - len(df)
    df.attrs["dropped_rows"] = dropped

    return df[columns].reset_index(drop=True)
