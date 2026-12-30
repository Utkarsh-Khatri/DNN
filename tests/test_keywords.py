"""Tests for the crash keyword filter."""

import pytest

from crashnews.collect.keywords import is_candidate, match_keywords


def test_nepali_terms_match_with_suffixes() -> None:
    """Case endings attached to a term do not stop it matching."""
    text = "बस दुर्घटनामा दुई जनाको मृत्यु"
    assert {"दुर्घटना", "बस", "मृत्यु"} <= set(match_keywords(text))
    assert is_candidate(text)


def test_vehicle_substring_alone_is_not_enough() -> None:
    """बस inside बस्तीमा is not a crash without an event term."""
    assert not is_candidate("बस्तीमा खानेपानी पुग्यो")


def test_english_candidate() -> None:
    """A crash word and a vehicle word make a candidate, in any letter case."""
    assert is_candidate("Bus ACCIDENT kills two")
    assert "hit by" in match_keywords("Man hit\nby a truck")


def test_english_terms_match_whole_words() -> None:
    """Words that merely contain a term are ignored."""
    assert "car" not in match_keywords("The scar on his arm")


def test_event_without_harm_or_vehicle() -> None:
    """An event term by itself is not enough."""
    assert not is_candidate("The stock market crash worried investors")


@pytest.mark.parametrize("word", ["सरकार", "कारण", "प्रकार", "बसेको", "बस्ती"])
def test_nouns_inside_other_words_are_ignored(word: str) -> None:
    """कार and बस are not found inside longer words."""
    assert {"कार", "बस"}.isdisjoint(match_keywords(word))


@pytest.mark.parametrize(
    ("word", "term"),
    [
        ("कारमा", "कार"),
        ("बसको", "बस"),
        ("जिपमा", "जिप"),
        ("ट्रकहरूले", "ट्रक"),
        ("बसहरु", "बस"),
        ("मृत्यु।", "मृत्यु"),
        ("ज्यान गुमाएका", "ज्यान गुमा"),
    ],
)
def test_nouns_with_endings(word: str, term: str) -> None:
    """Case endings, plurals and a following danda still count as the noun."""
    assert term in match_keywords(word)


@pytest.mark.parametrize(
    ("word", "term"),
    [
        ("ठोक्किँदा", "ठोक्कि"),
        ("ठोकिँदा", "ठोकि"),
        ("खसेर", "खसेर"),
        ("ठोक्\u200dकिँदा", "ठोक्कि"),
    ],
)
def test_event_stems(word: str, term: str) -> None:
    """Inflected verbs match their stem, even with a zero-width joiner inside."""
    assert term in match_keywords(word)


@pytest.mark.parametrize(
    "title",
    [
        "पोखरामा रोकिराखेको जिपमा स्कुटर ठोक्किँदा दुई जनाको मृत्यु",
        "कैलालीमा खेत जोत्ने ट्याक्टरबाट खसेर ७ वर्षीय बालकको मृत्यु",
        "5 killed in road accidents in Kathmandu Valley during Tihar",
    ],
)
def test_reports_missed_by_earlier_rule(title: str) -> None:
    """Real headlines that the first version of the filter rejected."""
    assert is_candidate(title)


@pytest.mark.parametrize(
    "title",
    [
        "Car hit kills 2 pedestrians in Pokhara",
        "2 killed as tipper hits motorbike",
        "pickup truck falls into Dhanusha stream",
        "ट्याक्टरले किचेर एकको मृत्यु",
        "जिपले च्यापेर चालकको मृत्यु",
        "बसबाट खसे, चक्काले किच्दा मृत्यु",
    ],
)
def test_weak_event_with_vehicle(title: str) -> None:
    """A weak verb beside a vehicle is enough to make a candidate."""
    assert is_candidate(title)


@pytest.mark.parametrize(
    "title",
    [
        "Woman dies after falling off cliff in Gulmi",
        "Oil prices hit record high, killed demand",
        "भिरबाट खसेर एक विद्यार्थीको मृत्यु",
        "रुखबाट लडेर एक वृद्धको मृत्यु",
    ],
)
def test_weak_event_without_vehicle(title: str) -> None:
    """Falls and figurative hits are ignored when no vehicle is named."""
    assert not is_candidate(title)


@pytest.mark.parametrize(
    ("word", "term"),
    [
        ("किचेर", "किच"),
        ("किच्दा", "किच"),
        ("किचिएर", "किच"),
        ("च्यापिएर", "च्याप"),
        ("च्यापेर", "च्याप"),
    ],
)
def test_weak_event_stems(word: str, term: str) -> None:
    """The short stems cover the different forms of "run over" and "crushed"."""
    assert term in match_keywords(word)
