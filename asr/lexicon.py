"""Amharic and English vocabulary used by field extraction.

This is a rule-based starting point, NOT a verified lexicon. A fluent Amharic speaker
should review every list here before the system is shown to real users. Words are written
in natural spelling and folded with ``textnorm`` when the tables are built, so spelling
variants (ሃያ/ሀያ, ሶስት/ሦስት, ሰላሳ/ሠላሳ) all match.
"""

from __future__ import annotations

import re

from textnorm import clean_text

# ------------------------------------------------------------------ units

_UNIT_WORDS: dict[str, tuple[str, ...]] = {
    "quintal": ("ኩንታል", "ኩንታሎች", "ኩንታሉ", "quintal", "quintals", "qtl", "qt"),
    "kg": ("ኪሎ", "ኪሎግራም", "ኪሎዎች", "ኪ.ግ", "ኪግ", "kg", "kgs", "kilo", "kilos",
           "kilogram", "kilograms"),
    "sack": ("ጆንያ", "ጆንያዎች", "ጆንያው", "sack", "sacks", "bag", "bags"),
}
UNIT_ALIASES: dict[str, str] = {
    clean_text(word): unit for unit, words in _UNIT_WORDS.items() for word in words
}

# "በ" before a unit means "per" (በኩንታል = per quintal), not "a quantity of".
PER_PREFIXES = ("በ",)
PER_WORDS = ("per", "/")

# ------------------------------------------------------------------ price words

PRICE_WORDS = frozenset(clean_text(w) for w in ("ብር", "birr", "etb", "br"))

# ------------------------------------------------------------------ numbers

_ONES = {"አንድ": 1, "ሁለት": 2, "ሶስት": 3, "ሦስት": 3, "አራት": 4, "አምስት": 5, "ስድስት": 6,
         "ሰባት": 7, "ስምንት": 8, "ዘጠኝ": 9}
_TENS = {"ሃያ": 20, "ሀያ": 20, "ሰላሳ": 30, "ሠላሳ": 30, "አርባ": 40, "ሃምሳ": 50, "ሀምሳ": 50,
         "ስልሳ": 60, "ስድሳ": 60, "ሰባ": 70, "ሰማንያ": 80, "ዘጠና": 90}
_TEN = ("አስር", "አሥር", "አስሩ")
_TEEN_PREFIX = ("አስራ", "አሥራ")
_HUNDRED = ("መቶ",)
_THOUSAND = ("ሺህ", "ሺ")

# kind: one | ten | tens | teen | hundred | thousand
NUMBER_WORDS: dict[str, tuple[str, int]] = {}
for _word, _value in _ONES.items():
    NUMBER_WORDS[clean_text(_word)] = ("one", _value)
for _word, _value in _TENS.items():
    NUMBER_WORDS[clean_text(_word)] = ("tens", _value)
for _word in _TEN:
    NUMBER_WORDS[clean_text(_word)] = ("ten", 10)
for _word in _TEEN_PREFIX:
    NUMBER_WORDS[clean_text(_word)] = ("teen", 10)
for _word in _HUNDRED:
    NUMBER_WORDS[clean_text(_word)] = ("hundred", 100)
for _word in _THOUSAND:
    NUMBER_WORDS[clean_text(_word)] = ("thousand", 1000)

_DIGITS = re.compile(r"^\d+(\.\d+)?$")
_GROUPED_DIGITS = re.compile(r"^\d{1,3}(,\d{3})+(\.\d+)?$")


def parse_digit_token(token: str) -> float | None:
    """'20' -> 20.0, '9,500' -> 9500.0, '2.5' -> 2.5; anything else -> None."""
    if _DIGITS.match(token):
        return float(token)
    if _GROUPED_DIGITS.match(token):
        return float(token.replace(",", ""))
    return None


def parse_number_words(tokens: list[str]) -> float | None:
    """Parse a whole run of Amharic number words ('ሃያ አምስት' -> 25). None if invalid.

    Handles 1-9, 10, 11-19 (አስራ + one), the tens, hundreds (መቶ) and thousands (ሺህ).
    Rejects sequences that are not a valid number rather than guessing.
    """
    if not tokens:
        return None
    total = 0
    current = 0
    previous_kind = None
    for token in tokens:
        entry = NUMBER_WORDS.get(token)
        if entry is None:
            return None
        kind, value = entry
        if kind == "one":
            if previous_kind in ("one", "ten"):
                return None
            current += value
        elif kind in ("teen", "ten", "tens"):
            if previous_kind in ("one", "ten", "tens", "teen"):
                return None
            current += value
        elif kind == "hundred":
            if previous_kind == "hundred":
                return None
            current = (current or 1) * 100
        elif kind == "thousand":
            if previous_kind == "thousand":
                return None
            total += (current or 1) * 1000
            current = 0
        previous_kind = kind
    if previous_kind == "teen":
        return None
    return float(total + current)


def parse_number_text(text: str) -> float | None:
    """Parse a whole phrase that should be a single number (digits or words)."""
    tokens = clean_text(text).split()
    if len(tokens) == 1:
        digits = parse_digit_token(tokens[0].strip(".,"))
        if digits is not None:
            return digits
    return parse_number_words([t.strip(".,") for t in tokens])
