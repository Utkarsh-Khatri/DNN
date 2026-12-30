"""Month-by-month collection of posts through the WordPress REST API."""

import csv
from datetime import UTC, datetime, timedelta
import gzip
import json
import os
from pathlib import Path
import tempfile

from loguru import logger

from crashnews import config
from crashnews.collect.http import PoliteSession, robots_allows
from crashnews.collect.outlets import Outlet, get_outlet

# Ask only for the fields that are used, which keeps each response much smaller.
FIELDS = "id,date_gmt,link,title,content,excerpt,categories,tags"
PER_PAGE = 100  # largest page size WordPress accepts
LOG_COLUMNS = [
    "outlet",
    "month",
    "expected",
    "fetched",
    "pages",
    "started_at",
    "finished_at",
    "status",
]


def _utc_now() -> str:
    """Current time as a UTC ISO 8601 string."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def _next_month(year: int, month: int) -> tuple[int, int]:
    """The year and month that follow the given one."""
    return (year + 1, 1) if month == 12 else (year, month + 1)


def month_window(year: int, month: int) -> tuple[str, str]:
    """Return the `after` and `before` query values that select exactly one month.

    WordPress treats both bounds as exclusive and compares them in the site's local time, so
    `after` is the last second of the previous month and `before` the first of the next one.
    """
    after = datetime(year, month, 1) - timedelta(seconds=1)
    before = datetime(*_next_month(year, month), 1)
    return after.isoformat(), before.isoformat()


def fetch_month(
    session: PoliteSession, outlet: Outlet, year: int, month: int
) -> tuple[list[dict], int]:
    """Download one month of posts and return them with the total the site reports."""
    after, before = month_window(year, month)
    records: dict[int, dict] = {}  # keyed by post id to drop repeats across pages
    page, total_pages, expected = 1, 1, 0
    while page <= total_pages:
        params = {
            "after": after,
            "before": before,
            "per_page": PER_PAGE,
            "page": page,
            "orderby": "date",
            "order": "asc",
            "_fields": FIELDS,
        }
        response = session.get(outlet.posts_endpoint, params=params)
        if page == 1:
            expected = int(response.headers["X-WP-Total"])
            total_pages = int(response.headers["X-WP-TotalPages"])
        scraped_at = _utc_now()
        for post in response.json():
            records.setdefault(post["id"], {**post, "_scraped_at": scraped_at})
        logger.info(
            f"{outlet.name} {year:04d}-{month:02d}: page {page}/{total_pages}, "
            f"{len(records)}/{expected} posts"
        )
        page += 1
    return list(records.values()), expected


def save_month(records: list[dict], path: Path) -> None:
    """Write records as gzipped JSON lines, replacing any earlier file in one step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write beside the target first, so an interrupted run never leaves half a file.
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    os.close(handle)
    try:
        with gzip.open(temp_name, "wt", encoding="utf-8") as file:
            for record in records:
                file.write(json.dumps(record, ensure_ascii=False) + "\n")
        os.replace(temp_name, path)
    finally:
        Path(temp_name).unlink(missing_ok=True)


def _completed_months(outlet_name: str) -> set[str]:
    """Months of an outlet that the collection log records as complete."""
    if not config.COLLECTION_LOG.exists():
        return set()
    with config.COLLECTION_LOG.open(newline="", encoding="utf-8") as file:
        return {
            row["month"]
            for row in csv.DictReader(file)
            if row["outlet"] == outlet_name and row["status"] == "complete"
        }


def _append_log(row: dict) -> None:
    """Add one fetch to the collection log, writing the header for a new file."""
    config.COLLECTION_LOG.parent.mkdir(parents=True, exist_ok=True)
    is_new = not config.COLLECTION_LOG.exists()
    with config.COLLECTION_LOG.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=LOG_COLUMNS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def _month_status(year: int, month: int, expected: int, fetched: int) -> str:
    """Classify a fetch as complete, partial (month still running) or count_mismatch."""
    end = datetime(*_next_month(year, month), 1, tzinfo=config.NEPAL_TZ)
    if datetime.now(config.NEPAL_TZ) < end:
        return "partial"
    return "complete" if fetched == expected else "count_mismatch"


def _month_range(start: str, end: str) -> list[tuple[int, int]]:
    """All (year, month) pairs from start to end, both given as YYYY-MM and inclusive."""
    first = datetime.strptime(start, "%Y-%m")
    last = datetime.strptime(end, "%Y-%m")
    if first > last:
        raise ValueError(f"Start month {start} is after end month {end}")
    months = [(first.year, first.month)]
    while months[-1] < (last.year, last.month):
        months.append(_next_month(*months[-1]))
    return months


def collect(outlet_name: str, start: str, end: str, force: bool = False) -> None:
    """Collect every month in the range for one outlet, skipping completed months."""
    outlet = get_outlet(outlet_name)
    months = _month_range(start, end)
    session = PoliteSession()
    if not robots_allows(outlet.posts_endpoint, config.USER_AGENT, session):
        raise PermissionError(f"robots.txt does not allow collecting {outlet.posts_endpoint}")

    done = set() if force else _completed_months(outlet.name)
    for year, month in months:
        label = f"{year:04d}-{month:02d}"
        path = config.RAW_DATA_DIR / outlet.name / f"{label}.jsonl.gz"
        # A logged month is fetched again if its file has since been removed.
        if label in done and path.exists():
            logger.info(f"{outlet.name} {label}: already complete, skipping")
            continue
        started_at = _utc_now()
        records, expected = fetch_month(session, outlet, year, month)
        save_month(records, path)
        status = _month_status(year, month, expected, len(records))
        _append_log(
            {
                "outlet": outlet.name,
                "month": label,
                "expected": expected,
                "fetched": len(records),
                "pages": -(-expected // PER_PAGE),  # rounded up
                "started_at": started_at,
                "finished_at": _utc_now(),
                "status": status,
            }
        )
        logger.info(f"{outlet.name} {label}: saved {len(records)} posts ({status})")
