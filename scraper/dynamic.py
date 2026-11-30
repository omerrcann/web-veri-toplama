"""Selenium scraper for JavaScript-rendered pages.

https://quotes.toscrape.com/js/ builds its content in the browser, so a plain
``requests.get`` sees an empty page. A headless browser runs the JavaScript first.
Selenium Manager (bundled with Selenium 4.6+) finds a matching driver automatically.
"""

from __future__ import annotations

import logging

from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

QUOTES_JS_URL = "https://quotes.toscrape.com/js/"


def parse_quotes(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    quotes = []
    for div in soup.select("div.quote"):
        quotes.append(
            {
                "text": div.select_one("span.text").get_text(strip=True).strip("“”\""),
                "author": div.select_one("small.author").get_text(strip=True),
                "tags": ", ".join(t.get_text(strip=True) for t in div.select("a.tag")),
            }
        )
    return quotes


def _make_driver(browser: str = "chrome"):
    from selenium import webdriver

    if browser == "firefox":
        opts = webdriver.FirefoxOptions()
        opts.add_argument("-headless")
        return webdriver.Firefox(options=opts)
    if browser == "edge":
        opts = webdriver.EdgeOptions()
        opts.add_argument("--headless=new")
        return webdriver.Edge(options=opts)
    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    return webdriver.Chrome(options=opts)


def crawl_quotes_js(max_pages: int = 3, browser: str = "chrome", delay: float = 1.0) -> list[dict]:
    """Render each page in a headless browser and parse the resulting DOM."""
    import time

    from selenium.common.exceptions import NoSuchElementException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    driver = _make_driver(browser)
    results: list[dict] = []
    try:
        driver.get(QUOTES_JS_URL)
        for page in range(1, max_pages + 1):
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.quote")))
            quotes = parse_quotes(driver.page_source)
            log.info("JS page %d: %d quotes", page, len(quotes))
            results.extend(quotes)
            try:
                driver.find_element(By.CSS_SELECTOR, "li.next a").click()
            except NoSuchElementException:
                break
            time.sleep(delay)
    finally:
        driver.quit()
    return results
