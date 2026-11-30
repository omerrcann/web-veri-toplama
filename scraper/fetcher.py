"""HTTP layer that respects robots.txt, rate limits itself and retries on failure."""

from __future__ import annotations

import logging
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

DEFAULT_USER_AGENT = "web-veri-toplama/0.1 (educational scraper)"


class RobotsDisallowed(Exception):
    """Raised when robots.txt forbids fetching a URL."""


class PoliteFetcher:
    """A small wrapper around ``requests.Session``.

    * checks ``robots.txt`` once per host before any request,
    * waits at least ``delay`` seconds between requests (or the site's Crawl-delay),
    * retries transient errors (429/5xx) with exponential backoff.
    """

    def __init__(
        self,
        delay: float = 1.0,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 15.0,
        session: requests.Session | None = None,
    ) -> None:
        self.delay = delay
        self.user_agent = user_agent
        self.timeout = timeout
        self.session = session or self._build_session(user_agent)
        self._robots: dict[str, RobotFileParser] = {}
        self._last_request = 0.0

    @staticmethod
    def _build_session(user_agent: str) -> requests.Session:
        session = requests.Session()
        session.headers["User-Agent"] = user_agent
        retry = Retry(
            total=3,
            backoff_factor=1.0,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def _robots_for(self, url: str) -> RobotFileParser:
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            parser = RobotFileParser()
            robots_url = urljoin(base, "/robots.txt")
            try:
                resp = self.session.get(robots_url, timeout=self.timeout)
                if resp.status_code >= 400:
                    # No robots.txt (or not readable): everything is allowed.
                    parser.parse([])
                else:
                    parser.parse(resp.text.splitlines())
            except requests.RequestException as exc:
                log.warning("Could not read %s (%s); assuming allowed", robots_url, exc)
                parser.parse([])
            self._robots[base] = parser
            crawl_delay = parser.crawl_delay(self.user_agent)
            if crawl_delay and float(crawl_delay) > self.delay:
                log.info("Using Crawl-delay %s s from robots.txt", crawl_delay)
                self.delay = float(crawl_delay)
        return self._robots[base]

    def can_fetch(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.user_agent, url)

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request = time.monotonic()

    def get(self, url: str) -> str:
        """Return the decoded HTML of ``url``."""
        if not self.can_fetch(url):
            raise RobotsDisallowed(url)
        self._wait()
        log.debug("GET %s", url)
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        # Many servers omit the charset; requests then falls back to ISO-8859-1
        # and "£" turns into "Â£". Trust the content instead.
        if resp.encoding is None or resp.encoding.lower() == "iso-8859-1":
            resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
