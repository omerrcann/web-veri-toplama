"""Smoke test for the Streamlit app, without touching the network."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).parents[1] / "streamlit_app.py"


def test_app_renders_sample_data(monkeypatch):
    import scraper.books

    # The app lists categories from the live site; keep the test offline.
    monkeypatch.setattr(scraper.books, "list_categories", lambda fetcher: [("Travel", "https://example/travel")])
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception, at.exception
    assert at.metric[0].value == "1000"
    assert "1000 kitap" in at.info[0].value
