import pandas as pd

from scraper import storage
from scraper.analysis import category_summary, detect_price_outliers, rating_price_correlation, write_report


def _df(prices):
    return pd.DataFrame(
        {
            "title": [f"Book {i}" for i in range(len(prices))],
            "url": [f"https://x/{i}" for i in range(len(prices))],
            "category": ["A"] * len(prices),
            "price": prices,
            "rating": [1, 2, 3, 4, 5][: len(prices)],
            "in_stock": [True] * len(prices),
        }
    )


def test_price_history_and_changes():
    conn = storage.connect(":memory:")
    storage.save_run(conn, _df([10.0, 20.0, 30.0]), "test", "2026-01-01T00:00:00")
    assert storage.price_changes(conn).empty  # only one run

    storage.save_run(conn, _df([10.0, 25.0, 27.0]), "test", "2026-01-02T00:00:00")
    changes = storage.price_changes(conn)
    assert list(changes["title"]) == ["Book 1", "Book 2"]  # sorted by |diff|
    assert list(changes["diff"]) == [5.0, -3.0]
    assert changes.loc[0, "pct_change"] == 25.0

    # Products are not duplicated across runs; snapshots are.
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 6
    latest = storage.latest_snapshot(conn)
    assert sorted(latest["price"]) == [10.0, 25.0, 27.0]


def test_statistics():
    df = _df([10.0, 20.0, 30.0, 40.0, 50.0])
    s = category_summary(df)
    assert s.loc["A", "count"] == 5 and s.loc["A", "median"] == 30.0
    assert rating_price_correlation(df)["spearman_rho"] == 1.0


def test_outliers_iqr():
    prices = [10, 11, 12, 12, 13, 13, 14, 15, 100]
    df = pd.DataFrame({"category": ["A"] * 9, "price": prices, "title": list("abcdefghi")})
    out = detect_price_outliers(df)
    assert list(out["price"]) == [100]


def test_write_report(tmp_path):
    df = _df([10.0, 20.0, 30.0, 40.0, 50.0])
    path = write_report(df, pd.DataFrame(), tmp_path)
    text = path.read_text(encoding="utf-8")
    assert "Ürün sayısı: **5**" in text
    assert (tmp_path / "price_distribution.png").exists()
