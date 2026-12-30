"""Tests for cleaning and normalising raw posts."""

from datetime import timedelta

from crashnews.collect.normalise import (
    article_id,
    canonical_url,
    detect_language,
    html_to_text,
    to_nepal_time,
    unmask,
)


def test_detect_language() -> None:
    """Script share decides the language; text without letters keeps the default."""
    assert detect_language("काठमाडौंमा बस दुर्घटना भएको छ", "en") == "ne"
    assert detect_language("A bus crashed in Kathmandu", "ne") == "en"
    assert detect_language("काठमाडौंमा दुर्घटना Kathmandu accident", "en") == "mixed"
    assert detect_language("", "ne") == "ne"
    assert detect_language("2026 । 12", "en") == "en"


def test_query_and_fragment_do_not_change_id() -> None:
    """The same article reached by different links has one identifier."""
    plain = "https://www.onlinekhabar.com/2026/11/123/news"
    tracked = "HTTPS://WWW.OnlineKhabar.com/2026/11/123/news?utm_source=x#top"
    assert canonical_url(tracked) == plain
    assert article_id(tracked) == article_id(plain)
    assert len(article_id(plain)) == 40


def test_html_to_text() -> None:
    """Tags and scripts go, entities are decoded."""
    markup = "<p>Bus &amp; jeep</p><script>alert(1)</script><style>p {}</style><p>crash</p>"
    assert html_to_text(markup) == "Bus & jeep\ncrash"


def test_to_nepal_time() -> None:
    """GMT timestamps move forward by five hours and forty-five minutes."""
    local = to_nepal_time("2026-11-20T10:00:00")
    assert (local.hour, local.minute) == (15, 45)
    assert local.utcoffset() == timedelta(hours=5, minutes=45)


def test_inline_tags_do_not_split_sentences() -> None:
    """Only block elements and line breaks start a new line."""
    markup = (
        "<p>A <a href='x'>link</a> inside <strong>one</strong> sentence.<br>New line</p>"
        "<p>Next</p>"
    )
    assert html_to_text(markup) == "A link inside one sentence.\nNew line\nNext"


def test_unmask() -> None:
    """Asterisks inside Devanagari words go; others stay."""
    assert unmask("मृ*त्यु") == "मृत्यु"
    assert unmask("5 * 3") == "5 * 3"
