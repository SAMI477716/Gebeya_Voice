"""Rule-based extraction of listing fields from a transcript or typed text.

Principles:
  * Only values that are actually stated are extracted. Anything else is "missing".
  * If the text is unclear or contradicts itself the field is "uncertain": its value is
    None and the possible readings are listed in ``candidates`` so a person can choose.
  * The output is a PROPOSAL. Nothing here saves or publishes anything.

The function is pure (no database, no network): crop and market spellings are passed in.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from asr import lexicon
from textnorm import normalize_name, tokenize

FIELD_NAMES = ("crop", "quantity", "unit", "market", "asking_price", "listing_date")
REQUIRED_FIELDS = ("crop", "quantity", "unit", "market")

EXTRACTED = "extracted"
MISSING = "missing"
UNCERTAIN = "uncertain"
USER_PROVIDED = "user_provided"

_NAME_PREFIXES = ("በ", "ከ", "ለ", "የ", "ወደ")
# Accusative ን is written on the end of a name ("ቦሎቄን", "ጤፍን") and is not part of the name.
_NAME_SUFFIX = "ን"


@dataclass(frozen=True)
class FieldResult:
    value: Any = None
    status: str = MISSING
    evidence: str | None = None
    note: str | None = None
    candidates: tuple[Any, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {"value": self.value, "status": self.status, "evidence": self.evidence,
                "note": self.note, "candidates": list(self.candidates)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FieldResult:
        return cls(data.get("value"), data.get("status", MISSING), data.get("evidence"),
                   data.get("note"), tuple(data.get("candidates", ())))


@dataclass(frozen=True)
class ExtractionResult:
    fields: dict[str, FieldResult]

    def to_dict(self) -> dict[str, dict[str, Any]]:
        return {name: result.to_dict() for name, result in self.fields.items()}


def fields_from_dict(data: dict[str, Any]) -> dict[str, FieldResult]:
    """Rebuild FieldResults from stored draft JSON; unknown or absent fields are missing."""
    return {name: FieldResult.from_dict(data[name]) if name in data else FieldResult()
            for name in FIELD_NAMES}


# --------------------------------------------------------------------------- name matching


def _alias(alias_map: dict[str, str], parts: list[str]) -> str | None:
    return alias_map.get(normalize_name(" ".join(parts)))


def _lookup(alias_map: dict[str, str], tokens: list[str], start: int, size: int) -> str | None:
    parts = tokens[start:start + size]
    key = _alias(alias_map, parts)
    if key:
        return key
    variants = [parts]
    first = parts[0]
    for prefix in _NAME_PREFIXES:
        if first.startswith(prefix) and len(first) > len(prefix):
            variants.append([first[len(prefix):], *parts[1:]])
    for variant in tuple(variants):
        head = variant[0]
        if head.endswith(_NAME_SUFFIX) and len(head) > len(_NAME_SUFFIX):
            variants.append([head[:-len(_NAME_SUFFIX)], *variant[1:]])
    for variant in variants[1:]:
        key = _alias(alias_map, variant)
        if key:
            return key
    return None


def _match_names(alias_map: dict[str, str], tokens: list[str]) -> list[tuple[int, int, str]]:
    """Longest-first, non-overlapping alias matches as (start, end, key)."""
    used: set[int] = set()
    found: list[tuple[int, int, str]] = []
    for size in (3, 2, 1):
        for start in range(len(tokens) - size + 1):
            span = set(range(start, start + size))
            if span & used:
                continue
            key = _lookup(alias_map, tokens, start, size)
            if key:
                found.append((start, start + size, key))
                used |= span
    return sorted(found)


def _name_field(alias_map: dict[str, str], tokens: list[str], what: str) -> FieldResult:
    matches = _match_names(alias_map, tokens)
    keys = list(dict.fromkeys(key for _, _, key in matches))
    if not keys:
        return FieldResult()
    start, end, _ = matches[0]
    evidence = " ".join(tokens[start:end])
    if len(keys) == 1:
        return FieldResult(keys[0], EXTRACTED, evidence)
    return FieldResult(None, UNCERTAIN, None, f"More than one {what} was mentioned.", tuple(keys))


def extract_crop_and_market(
    text: str, crop_aliases: dict[str, str], market_aliases: dict[str, str]
) -> tuple[FieldResult, FieldResult]:
    """Used for questions such as "where can I find maize in Hawassa?"."""
    tokens = tokenize(text)
    return _name_field(crop_aliases, tokens, "crop"), _name_field(market_aliases, tokens, "market")


# --------------------------------------------------------------------------- numbers and units


@dataclass(frozen=True)
class _NumberRun:
    start: int
    end: int
    value: float | None


def _number_runs(tokens: list[str]) -> list[_NumberRun]:
    runs: list[_NumberRun] = []
    i = 0
    while i < len(tokens):
        digits = lexicon.parse_digit_token(tokens[i])
        if digits is not None:
            runs.append(_NumberRun(i, i + 1, digits))
            i += 1
        elif tokens[i] in lexicon.NUMBER_WORDS:
            j = i
            while j < len(tokens) and tokens[j] in lexicon.NUMBER_WORDS:
                j += 1
            runs.append(_NumberRun(i, j, lexicon.parse_number_words(tokens[i:j])))
            i = j
        else:
            i += 1
    return runs


def _unit_at(tokens: list[str], index: int) -> tuple[str, bool] | None:
    """(unit, is_per) if the token is a unit word; "በኩንታል" and "per quintal" are per-units."""
    token = tokens[index]
    unit = lexicon.UNIT_ALIASES.get(token)
    if unit:
        is_per = index > 0 and tokens[index - 1] in lexicon.PER_WORDS
        return unit, is_per
    for prefix in lexicon.PER_PREFIXES:
        if token.startswith(prefix):
            unit = lexicon.UNIT_ALIASES.get(token[len(prefix):])
            if unit:
                return unit, True
    if token.startswith("/") and lexicon.UNIT_ALIASES.get(token[1:]):
        return lexicon.UNIT_ALIASES[token[1:]], True
    return None


def _quantity_unit_price(tokens: list[str]) -> tuple[FieldResult, FieldResult, FieldResult]:
    runs = _number_runs(tokens)
    units = {i: u for i in range(len(tokens)) if (u := _unit_at(tokens, i))}

    quantities: list[tuple[float, str, str]] = []
    prices: list[tuple[float, str]] = []
    loose_numbers: list[float] = []
    unreadable = False

    for run in runs:
        phrase = " ".join(tokens[run.start:run.end])
        if run.value is None:
            unreadable = True
            continue
        next_token = tokens[run.end] if run.end < len(tokens) else None
        prev_token = tokens[run.start - 1] if run.start > 0 else None
        next_unit = units.get(run.end)
        if next_token in lexicon.PRICE_WORDS:
            prices.append((run.value, f"{phrase} {next_token}"))
        elif next_unit and not next_unit[1]:
            quantities.append((run.value, next_unit[0], f"{phrase} {next_token}"))
        elif prev_token in lexicon.PRICE_WORDS:
            prices.append((run.value, f"{prev_token} {phrase}"))
        else:
            loose_numbers.append(run.value)

    # ---- quantity and unit
    stated_units = list(dict.fromkeys(u for u, per in units.values() if not per))
    distinct_pairs = list(dict.fromkeys((q, u) for q, u, _ in quantities))
    if len(distinct_pairs) == 1:
        q, u, evidence = quantities[0]
        quantity = FieldResult(q, EXTRACTED, evidence)
        unit = FieldResult(u, EXTRACTED, evidence)
    elif len(distinct_pairs) > 1:
        note = "More than one quantity was mentioned."
        quantity = FieldResult(None, UNCERTAIN, None, note, tuple(q for q, _ in distinct_pairs))
        unit = FieldResult(None, UNCERTAIN, None, note, tuple(dict.fromkeys(u for _, u in distinct_pairs)))
    else:
        if loose_numbers:
            quantity = FieldResult(None, UNCERTAIN, None, "A number was given without a unit.",
                                   tuple(dict.fromkeys(loose_numbers)))
        elif unreadable:
            quantity = FieldResult(None, UNCERTAIN, None, "A number was spoken but could not be read.")
        else:
            quantity = FieldResult()
        if len(stated_units) == 1:
            unit = FieldResult(stated_units[0], EXTRACTED)
        elif len(stated_units) > 1:
            unit = FieldResult(None, UNCERTAIN, None, "More than one unit was mentioned.",
                               tuple(stated_units))
        else:
            unit = FieldResult()

    # ---- asking price (must be tied to a price word such as ብር / birr)
    distinct_prices = list(dict.fromkeys(p for p, _ in prices))
    if len(distinct_prices) == 1:
        price = FieldResult(distinct_prices[0], EXTRACTED, prices[0][1])
        per_units = list(dict.fromkeys(u for u, per in units.values() if per))
        if per_units and unit.value and per_units[0] != unit.value:
            price = FieldResult(
                None, UNCERTAIN, prices[0][1],
                f"The price was given per {per_units[0]} but the listing is in {unit.value}.",
                (distinct_prices[0],),
            )
    elif len(distinct_prices) > 1:
        price = FieldResult(None, UNCERTAIN, None, "More than one price was mentioned.",
                            tuple(distinct_prices))
    else:
        price = FieldResult()
    return quantity, unit, price


def _listing_date(tokens: list[str]) -> FieldResult:
    """Only an explicit ISO date (YYYY-MM-DD) is read. Spoken or Ethiopian-calendar dates
    are not guessed at: that ambiguity is left for the person to resolve."""
    for token in tokens:
        parts = token.split("-")
        if len(parts) == 3 and all(p.isdigit() for p in parts) and len(parts[0]) == 4:
            try:
                return FieldResult(date.fromisoformat(token).isoformat(), EXTRACTED, token)
            except ValueError:
                return FieldResult(None, UNCERTAIN, token, "That date is not valid.")
    return FieldResult()


# --------------------------------------------------------------------------- entry point


def extract_fields(
    text: str, crop_aliases: dict[str, str], market_aliases: dict[str, str]
) -> ExtractionResult:
    tokens = tokenize(text)
    crop = _name_field(crop_aliases, tokens, "crop")
    market = _name_field(market_aliases, tokens, "market")
    quantity, unit, price = _quantity_unit_price(tokens)
    return ExtractionResult({
        "crop": crop, "quantity": quantity, "unit": unit, "market": market,
        "asking_price": price, "listing_date": _listing_date(tokens),
    })
