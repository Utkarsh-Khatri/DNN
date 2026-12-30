"""Tests for WordPress collection, without network access."""

from requests.structures import CaseInsensitiveDict

from crashnews.collect.outlets import get_outlet
from crashnews.collect.wordpress import fetch_month, month_window


class FakeResponse:
    """The parts of a requests response that collection uses."""

    def __init__(self, posts: list[dict]) -> None:
        self._posts = posts
        # Lower-case names check that header lookup ignores case.
        self.headers = CaseInsensitiveDict({"x-wp-total": "3", "x-wp-totalpages": "2"})

    def json(self) -> list[dict]:
        """The posts on this page."""
        return self._posts


class FakeSession:
    """Serves two pages that share one post and records the requests made."""

    def __init__(self) -> None:
        self.pages = {1: [{"id": 1}, {"id": 2}], 2: [{"id": 2}, {"id": 3}]}
        self.requests: list[dict] = []

    def get(self, url: str, params: dict) -> FakeResponse:
        """Return the requested page."""
        self.requests.append(dict(params))
        return FakeResponse(self.pages[params["page"]])


def test_month_window() -> None:
    """Bounds roll over correctly at both ends of the year."""
    assert month_window(2026, 1) == ("2025-12-31T23:59:59", "2026-02-01T00:00:00")
    assert month_window(2026, 12) == ("2026-11-30T23:59:59", "2027-01-01T00:00:00")
    assert month_window(2024, 3) == ("2024-02-29T23:59:59", "2024-04-01T00:00:00")


def test_fetch_month_paginates_and_deduplicates() -> None:
    """All pages are read once and repeated posts are dropped."""
    session = FakeSession()
    records, expected = fetch_month(session, get_outlet("onlinekhabar_en"), 2026, 11)
    assert [request["page"] for request in session.requests] == [1, 2]
    assert [record["id"] for record in records] == [1, 2, 3]
    assert all(record["_scraped_at"] for record in records)
    assert expected == 3
