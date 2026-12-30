"""Turn raw WordPress posts into one clean, de-duplicated article table."""

from datetime import UTC, datetime
import gzip
import hashlib
import html
import json
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from bs4 import BeautifulSoup
from loguru import logger
import pandas as pd

from crashnews import config
from crashnews.collect.outlets import get_outlet

COLUMNS = [
    "article_id",
    "outlet",
    "wp_id",
    "url",
    "published_at",
    "language",
    "title",
    "body",
    "categories",
    "tags",
    "scraped_at",
]


# Elements that start and end a line of text; all other tags are treated as inline.
_BLOCK_TAGS = [
    "p",
    "div",
    "li",
    "ul",
    "ol",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "table",
    "tr",
    "figure",
    "figcaption",
    "section",
    "article",
    "header",
    "footer",
    "pre",
    "hr",
]

# An asterisk between two Devanagari characters, as in the masked spelling मृ*त्यु.
_MASK = re.compile(r"(?<=[\u0900-\u097F])\*(?=[\u0900-\u097F])")


def canonical_url(url: str) -> str:
    """Normalise a URL so that tracking parameters do not create new articles."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, "", ""))


def article_id(url: str) -> str:
    """A stable identifier for an article, derived from its canonical URL."""
    return hashlib.sha1(canonical_url(url).encode("utf-8")).hexdigest()


def html_to_text(markup: str) -> str:
    """Strip HTML tags and scripts, leaving one line of plain text per block."""
    soup = BeautifulSoup(markup, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for tag in soup("br"):
        tag.replace_with("\n")
    for tag in soup(_BLOCK_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")

    # No separator, so links and bold words stay inside their sentence.
    text = soup.get_text("").replace("\xa0", " ")
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def unmask(text: str) -> str:
    """Remove the asterisk that some sites put inside sensitive Devanagari words."""
    return _MASK.sub("", text)


def to_nepal_time(date_gmt: str) -> datetime:
    """Convert a WordPress GMT timestamp to Nepal time."""
    return datetime.fromisoformat(date_gmt).replace(tzinfo=UTC).astimezone(config.NEPAL_TZ)


def detect_language(text: str, default: str) -> str:
    """Label text as "ne", "en" or "mixed" from the share of Devanagari letters."""
    # Vowel signs are Unicode marks (M), so count them with the letters; skip digits and danda.
    devanagari = sum(
        1
        for char in text
        if "\u0900" <= char <= "\u097f" and unicodedata.category(char)[0] in "LM"
    )
    latin = sum(1 for char in text if char.isascii() and char.isalpha())
    if devanagari + latin == 0:
        return default
    ratio = devanagari / (devanagari + latin)
    if ratio > 0.6:
        return "ne"
    if ratio < 0.1:
        return "en"
    return "mixed"


def _to_row(post: dict, outlet_name: str) -> dict:
    """Build one article row from a raw post."""
    # Titles are a single line, and some carry entities that were encoded twice.
    title = html.unescape(html_to_text(post["title"]["rendered"])).replace("\n", " ")
    title = unmask(title)
    body = unmask(html_to_text(post["content"]["rendered"]))
    return {
        "article_id": article_id(post["link"]),
        "outlet": outlet_name,
        "wp_id": post["id"],
        "url": canonical_url(post["link"]),
        "published_at": to_nepal_time(post["date_gmt"]),
        "language": detect_language(f"{title}\n{body}", get_outlet(outlet_name).language),
        "title": title,
        "body": body,
        "categories": post.get("categories", []),
        "tags": post.get("tags", []),
        "scraped_at": post["_scraped_at"],
    }


def normalise_all() -> pd.DataFrame:
    """Read every raw file, drop duplicate articles and write the article table."""
    rows = []
    # Sorted so that "keep the first duplicate" gives the same result on every run.
    for path in sorted(config.RAW_DATA_DIR.glob("*/*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as file:
            # The folder name is the outlet the file was collected from.
            rows.extend(_to_row(json.loads(line), path.parent.name) for line in file)
    if not rows:
        raise FileNotFoundError(f"No raw articles found in {config.RAW_DATA_DIR}")

    frame = pd.DataFrame(rows, columns=COLUMNS)
    unique = frame.drop_duplicates(subset="article_id", keep="first").reset_index(drop=True)
    config.ARTICLES_FILE.parent.mkdir(parents=True, exist_ok=True)
    unique.to_parquet(config.ARTICLES_FILE, engine="pyarrow", index=False)
    logger.info(f"{len(frame)} posts read, {len(unique)} articles after removing duplicates")
    return unique
