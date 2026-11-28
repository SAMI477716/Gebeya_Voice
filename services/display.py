"""Bilingual wording shared by all frontends.

All Amharic wording here was written by an AI assistant (reusing phrases from the UI
prototype where possible) and MUST be reviewed by a fluent Amharic speaker.
"""

from __future__ import annotations

from dataclasses import dataclass

UNIT_NAMES: dict[str, tuple[str, str]] = {
    "quintal": ("quintal", "ኩንታል"),
    "kg": ("kg", "ኪሎ"),
    "sack": ("sack", "ጆንያ"),
}


@dataclass(frozen=True)
class Message:
    en: str
    am: str

    def text(self, lang: str = "am") -> str:
        return self.am if lang == "am" else self.en

    def both(self) -> str:
        return f"{self.am}\n{self.en}"


def format_number(value: float) -> str:
    if value == int(value):
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def unit_en(unit: str) -> str:
    return UNIT_NAMES.get(unit, (unit, unit))[0]


def unit_am(unit: str) -> str:
    return UNIT_NAMES.get(unit, (unit, unit))[1]
