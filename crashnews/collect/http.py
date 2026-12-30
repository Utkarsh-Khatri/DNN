"""Rate-limited HTTP access with retries and robots.txt checks."""

import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from crashnews import config


class PoliteSession:
    """A requests session that identifies itself, waits between requests and retries."""

    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers["User-Agent"] = config.USER_AGENT
        # Back off on rate limits and temporary server errors, honouring Retry-After.
        retry = Retry(
            total=config.HTTP_MAX_RETRIES,
            backoff_factor=2,
            status_forcelist=[429, 500, 502, 503, 504],
            respect_retry_after_header=True,
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)
        self._last_request: float | None = None

    def _wait(self) -> None:
        """Sleep until the minimum delay since the previous request has passed."""
        if self._last_request is None:
            return
        remaining = config.REQUEST_DELAY_SECONDS - (time.monotonic() - self._last_request)
        if remaining > 0:
            time.sleep(remaining)

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        """Send a GET request and raise an error for unsuccessful responses."""
        self._wait()
        try:
            response = self._session.get(url, params=params, timeout=config.HTTP_TIMEOUT_SECONDS)
        finally:
            # Failed requests also reach the server, so they count towards the delay.
            self._last_request = time.monotonic()
        response.raise_for_status()
        return response


# Parsed robots.txt files, keyed by scheme and host, so each is fetched only once.
_ROBOTS_CACHE: dict[str, RobotFileParser] = {}


def _load_robots(origin: str, session: PoliteSession) -> RobotFileParser:
    """Download and parse the robots.txt file of one site."""
    parser = RobotFileParser()
    try:
        response = session.get(f"{origin}/robots.txt")
    except requests.HTTPError as error:
        status = error.response.status_code
        # A missing file permits everything; a refused or failing one permits nothing.
        if status in (401, 403) or status >= 500:
            parser.disallow_all = True
        else:
            parser.allow_all = True
    else:
        parser.parse(response.text.splitlines())
    return parser


def robots_allows(url: str, user_agent: str, session: PoliteSession | None = None) -> bool:
    """Return True if the site's robots.txt lets this user-agent fetch the URL."""
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in _ROBOTS_CACHE:
        _ROBOTS_CACHE[origin] = _load_robots(origin, session or PoliteSession())
    return _ROBOTS_CACHE[origin].can_fetch(user_agent, url)
