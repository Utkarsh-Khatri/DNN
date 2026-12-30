"""Keyword filter that picks out likely crash reports, favouring recall.

A candidate needs at least one event term and at least one harm or vehicle term. Nepali event
terms match at the start of a word with any ending, because verbs inflect heavily. Nepali harm
and vehicle nouns must be whole words, optionally with a case ending or plural, so that कार
("car") is not found inside सरकार ("government"). English terms match whole words only.
"""

import re

from loguru import logger
import pandas as pd

from crashnews import config

# Stems that begin verb and noun forms, e.g. ठोक्किँदा or दुर्घटनामा.
NE_EVENT = ["दुर्घटना", "ठक्कर", "पल्टि", "किचि", "ठोक्कि", "ठोकि", "खसेर", "खस्दा"]
NE_HARM_VEHICLE = [
    "घाइते",
    "मृत्यु",
    "ज्यान गुमा",
    "बस",
    "जीप",
    "जिप",
    "मोटरसाइकल",
    "मोटरसाइकिल",
    "ट्रक",
    "टिपर",
    "स्कुटर",
    "कार",
    "ट्याक्टर",
    "ट्र्याक्टर",
    "माइक्रोबस",
]

# English terms match whole words only, so "scar" is not read as "car".
EN_EVENT = [
    "accident",
    "accidents",
    "crash",
    "crashes",
    "crashed",
    "collision",
    "collisions",
    "collide",
    "collides",
    "collided",
    "overturn",
    "overturns",
    "overturned",
    "skid",
    "skids",
    "skidded",
    "plunge",
    "plunges",
    "plunged",
    "rammed",
    "run over",
    "hit by",
]
EN_HARM_VEHICLE = [
    "killed",
    "kills",
    "dead",
    "died",
    "death",
    "deaths",
    "injured",
    "injuries",
    "bus",
    "buses",
    "jeep",
    "jeeps",
    "motorcycle",
    "motorcycles",
    "motorcyclist",
    "motorcyclists",
    "motorbike",
    "motorbikes",
    "bike",
    "bikes",
    "truck",
    "trucks",
    "tipper",
    "tippers",
    "tractor",
    "tractors",
    "scooter",
    "scooters",
    "car",
    "cars",
    "microbus",
    "pedestrian",
    "pedestrians",
]

# Devanagari characters that can form part of a word. The danda, double danda, digits and
# abbreviation sign are left out, so मृत्यु। still ends a word.
_LETTER = "[\u0900-\u0963\u0971-\u097f]"

# Longer endings come first so that they win over shorter ones.
_CASE_ENDINGS = "द्वारा|भित्र|माथि|सँग|संग|तिर|बाट|लाई|मा|को|का|की|ले"
# A plural (with or without a case ending) or a case ending on its own.
_NOUN_SUFFIX = f"(?:हर[ूु](?:{_CASE_ENDINGS})?|{_CASE_ENDINGS})?"

# Zero-width joiner and non-joiner, which Nepali sites sometimes put inside words.
_ZERO_WIDTH = str.maketrans("", "", "\u200c\u200d")


def _event_pattern(stem: str) -> re.Pattern[str]:
    """Pattern for a Nepali stem at the start of a word, with any continuation."""
    return re.compile(f"(?<!{_LETTER}){stem}")


def _noun_pattern(noun: str) -> re.Pattern[str]:
    """Pattern for a whole Nepali noun, optionally plural or with a case ending."""
    return re.compile(f"(?<!{_LETTER}){noun}{_NOUN_SUFFIX}(?!{_LETTER})")


def _word_pattern(term: str) -> re.Pattern[str]:
    """Case-insensitive whole-word pattern; spaces in a phrase may also be line breaks."""
    words = r"\s+".join(re.escape(word) for word in term.split())
    return re.compile(rf"\b{words}\b", re.IGNORECASE)


# All patterns are compiled once, when the module is imported.
_PATTERNS = {term: _event_pattern(term) for term in NE_EVENT}
_PATTERNS.update({term: _noun_pattern(term) for term in NE_HARM_VEHICLE})
# "Lost life" is a phrase whose verb inflects (गुमाए, गुमाएका), so its end is left open.
_PATTERNS["ज्यान गुमा"] = re.compile(rf"(?<!{_LETTER})ज्यान\s+गुमा")
_PATTERNS.update({term: _word_pattern(term) for term in EN_EVENT + EN_HARM_VEHICLE})

_EVENT_TERMS = set(NE_EVENT + EN_EVENT)
_HARM_VEHICLE_TERMS = set(NE_HARM_VEHICLE + EN_HARM_VEHICLE)


def match_keywords(text: str) -> list[str]:
    """All Nepali and English terms that occur in the text."""
    text = text.translate(_ZERO_WIDTH)  # for matching only; stored text is unchanged
    return [term for term, pattern in _PATTERNS.items() if pattern.search(text)]


def _meets_rule(terms: list[str]) -> bool:
    """True if the terms include both an event and a harm or vehicle term."""
    return not _EVENT_TERMS.isdisjoint(terms) and not _HARM_VEHICLE_TERMS.isdisjoint(terms)


def is_candidate(text: str) -> bool:
    """Decide whether a text is a likely crash report."""
    return _meets_rule(match_keywords(text))


def filter_candidates() -> pd.DataFrame:
    """Keep the likely crash reports from the article table and save them."""
    articles = pd.read_parquet(config.ARTICLES_FILE)
    text = articles["title"] + "\n" + articles["body"]
    articles["matched_keywords"] = text.map(match_keywords)
    candidates = articles[articles["matched_keywords"].map(_meets_rule)].reset_index(drop=True)

    config.CANDIDATES_FILE.parent.mkdir(parents=True, exist_ok=True)
    candidates.to_parquet(config.CANDIDATES_FILE, engine="pyarrow", index=False)

    logger.info(f"{len(candidates)} of {len(articles)} articles are crash candidates")
    totals = articles["outlet"].value_counts()
    kept = candidates["outlet"].value_counts()
    for outlet, total in totals.items():
        count = kept.get(outlet, 0)
        logger.info(f"{outlet}: kept {count} of {total} ({count / total:.1%})")
    return candidates
