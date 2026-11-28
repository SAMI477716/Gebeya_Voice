"""Shared text normalisation, so database aliases and extraction agree.

Amharic has letters that sound the same and are used interchangeably in everyday
writing (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ). Speech-recognition output and typed text vary between
them, so both sides are folded to one form before comparing. Published Amharic ASR work
reports that this folding improves measured error rates.
"""

from __future__ import annotations

import re
import unicodedata

# Each Ethiopic letter family occupies 8 consecutive code points (one per vowel order).
_FOLD_SOURCE_TO_TARGET = {
    0x1210: 0x1200,  # ሐ -> ሀ
    0x1280: 0x1200,  # ኀ -> ሀ
    0x1220: 0x1230,  # ሠ -> ሰ
    0x12D0: 0x12A0,  # ዐ -> አ
    0x1340: 0x1338,  # ፀ -> ጸ
}
_FOLD_TABLE = {
    source + i: target + i
    for source, target in _FOLD_SOURCE_TO_TARGET.items()
    for i in range(8)
}

_PUNCTUATION = re.compile(r"[\s።፣፤፥፦፧!?.,;:()\[\]\"'\u200b-\u200d]+")
TOKEN_STRIP = "።፣፤፥፦፧!?.,;:()[]\"'"


def fold_homophones(text: str) -> str:
    return text.translate(_FOLD_TABLE)


def clean_text(text: str) -> str:
    """NFKC, case-fold and homophone-fold. Keeps punctuation (numbers need it)."""
    return fold_homophones(unicodedata.normalize("NFKC", text).casefold())


def normalize_name(text: str) -> str:
    """Normalised form of a crop/market name: folded, punctuation removed, spaces collapsed."""
    return _PUNCTUATION.sub(" ", clean_text(text)).strip()


def tokenize(text: str) -> list[str]:
    """Split cleaned text into tokens, trimming surrounding punctuation but keeping the
    commas and dots inside numbers such as ``9,500`` or ``2.5``."""
    tokens = (token.strip(TOKEN_STRIP) for token in clean_text(text).split())
    return [token for token in tokens if token]
