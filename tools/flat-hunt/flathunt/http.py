"""A polite HTTP client: one session, a delay between requests to the same host, retries."""
from __future__ import annotations

import random
import time
from urllib.parse import urlparse

import requests

BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)
API_UA = "flat-hunt/0.1 (personal flat search script)"


class Client:
    def __init__(self, min_delay: float = 2.5):
        self.s = requests.Session()
        self.s.headers.update({"Accept-Language": "de-DE,de;q=0.9,en;q=0.8"})
        self.min_delay = min_delay
        self._last: dict[str, float] = {}

    def _wait(self, host: str, delay: float):
        gap = time.monotonic() - self._last.get(host, 0)
        if gap < delay:
            time.sleep(delay - gap + random.uniform(0, 0.8))
        self._last[host] = time.monotonic()

    def get(self, url: str, *, api: bool = False, delay: float | None = None, timeout: int = 25, **kw):
        host = urlparse(url).netloc
        headers = kw.pop("headers", {})
        headers.setdefault("User-Agent", API_UA if api else BROWSER_UA)
        for attempt in range(3):
            self._wait(host, self.min_delay if delay is None else delay)
            try:
                r = self.s.get(url, headers=headers, timeout=timeout, **kw)
                if r.status_code in (429, 502, 503, 504):
                    time.sleep(5 * (attempt + 1))
                    continue
                return r
            except requests.RequestException:
                time.sleep(3 * (attempt + 1))
        return None
