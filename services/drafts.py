"""Draft listings: propose -> review -> correct -> confirm (or cancel).

This is the single path from user input (typed text now, a voice transcript later) to a
published listing, and it is shared by Telegram, the Mini App and Streamlit. A listing is
created ONLY by ``confirm_draft``, which a frontend must call after an explicit user action.
"""

from __future__ import annotations

import logging
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any

from asr import lexicon
from asr.extract_fields import (
    FIELD_NAMES,
    MISSING,
    REQUIRED_FIELDS,
    USER_PROVIDED,
    FieldResult,
    extract_fields,
    fields_from_dict,
)
from db import store
from db.models import CHANNELS, UNITS, Draft, ListingView, NewListing, User
from services.display import format_number, unit_am, unit_en
from services.errors import PermissionDenied, SubmissionNotAllowed, ValidationError
from textnorm import clean_text

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 2000


# --------------------------------------------------------------------------- submitters


def get_submitter(
    conn: sqlite3.Connection,
    telegram_id: int | None,
    display_name: str | None = None,
    allowed_ids: frozenset[int] = frozenset(),
) -> User:
    """Find or create the user, enforcing the optional demo allowlist.

    The allowlist is access control for the demo only. It does NOT verify that someone
    is a real farmer or merchant.
    """
    if allowed_ids and telegram_id not in allowed_ids:
        raise SubmissionNotAllowed("Listing submission is limited to pre-authorised demo users.")
    user = store.get_or_create_user(conn, telegram_id, display_name)
    if not user.is_allowed:
        raise SubmissionNotAllowed("This account is not allowed to submit listings.")
    return user


# --------------------------------------------------------------------------- review model


@dataclass(frozen=True)
class ReviewField:
    name: str
    required: bool
    value: Any
    display_en: str | None
    display_am: str | None
    status: str
    evidence: str | None
    note: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True)
class DraftReview:
    draft_id: int
    status: str
    input_type: str
    transcript: str | None
    fields: tuple[ReviewField, ...]
    missing_required: tuple[str, ...]

    @property
    def can_confirm(self) -> bool:
        return self.status == "pending_review" and not self.missing_required


def _clean_input_text(text: Any) -> str:
    if not isinstance(text, str):
        raise ValidationError({"text": "Text is required."})
    cleaned = "".join(
        ch for ch in unicodedata.normalize("NFC", text)
        if ch in "\n\t " or unicodedata.category(ch)[0] != "C"
    ).strip()
    if not cleaned:
        raise ValidationError({"text": "Text is empty."})
    if len(cleaned) > MAX_TEXT_LENGTH:
        raise ValidationError({"text": f"Text is too long (maximum {MAX_TEXT_LENGTH} characters)."})
    return cleaned


def _display_value(conn: sqlite3.Connection, name: str, value: Any) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    if name == "crop":
        crop = store.get_crop_by_key(conn, value)
        return (crop.name_en, crop.name_am) if crop else (str(value), str(value))
    if name == "market":
        market = store.get_market_by_key(conn, value)
        return (market.name_en, market.name_am) if market else (str(value), str(value))
    if name == "unit":
        return unit_en(value), unit_am(value)
    if name in ("quantity", "asking_price"):
        return format_number(value), format_number(value)
    return str(value), str(value)


def _display_candidates(conn: sqlite3.Connection, name: str, candidates: tuple[Any, ...]) -> tuple[str, ...]:
    shown = []
    for candidate in candidates:
        en, am = _display_value(conn, name, candidate)
        shown.append(en if en == am else f"{en} / {am}")
    return tuple(shown)


def _build_review(conn: sqlite3.Connection, draft: Draft) -> DraftReview:
    fields = fields_from_dict(draft.fields)
    review_fields = []
    missing_required = []
    for name in FIELD_NAMES:
        result = fields[name]
        required = name in REQUIRED_FIELDS
        if required and result.value is None:
            missing_required.append(name)
        en, am = _display_value(conn, name, result.value)
        review_fields.append(ReviewField(
            name, required, result.value, en, am, result.status, result.evidence, result.note,
            _display_candidates(conn, name, result.candidates),
        ))
    return DraftReview(draft.id, draft.status, draft.input_type, draft.transcript,
                       tuple(review_fields), tuple(missing_required))


def review_draft(conn: sqlite3.Connection, draft_id: int) -> DraftReview:
    return _build_review(conn, store.get_draft(conn, draft_id))


def review_own_draft(conn: sqlite3.Connection, draft_id: int, user_id: int) -> DraftReview:
    """Like ``review_draft`` but refuses a draft that belongs to someone else."""
    return _build_review(conn, _own_draft(conn, draft_id, user_id))


# --------------------------------------------------------------------------- create


def create_draft(
    conn: sqlite3.Connection,
    user: User,
    text: str,
    channel: str = "telegram",
    input_type: str = "text",
    audio_path: str | None = None,
) -> DraftReview:
    """Turn typed text (or a voice transcript) into a draft proposal for review.

    Nothing is published. The extracted fields are only suggestions until the user
    reviews them and ``confirm_draft`` is called.
    """
    if channel not in CHANNELS:
        raise ValidationError({"channel": "Unknown channel."})
    cleaned = _clean_input_text(text)
    extraction = extract_fields(cleaned, store.crop_alias_map(conn), store.market_alias_map(conn))
    draft = store.create_draft(
        conn, user.id, channel, input_type, transcript=cleaned, audio_path=audio_path,
        fields=extraction.to_dict(),
    )
    logger.info("Draft %s created (%s via %s)", draft.id, input_type, channel)
    return _build_review(conn, draft)


# --------------------------------------------------------------------------- correct


def _own_draft(conn: sqlite3.Connection, draft_id: int, user_id: int) -> Draft:
    draft = store.get_draft(conn, draft_id)
    if draft.user_id != user_id:
        raise PermissionDenied("This draft belongs to another user.")
    return draft


def _parse_positive_number(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        parsed = lexicon.parse_number_text(str(raw))
        if parsed is None:
            return None
        value = parsed
    return value if value > 0 and value != float("inf") else None


def _parse_correction(conn: sqlite3.Connection, name: str, raw: Any) -> Any:
    """Return the canonical value for a user-supplied correction, or raise ValueError."""
    if name == "crop":
        crop = store.find_crop(conn, str(raw))
        if not crop:
            known = ", ".join(c.name_en for c in store.list_crops(conn))
            raise ValueError(f"I do not recognise that crop. Known crops: {known}.")
        return crop.key
    if name == "market":
        market = store.find_market(conn, str(raw))
        if not market:
            known = ", ".join(m.name_en for m in store.list_markets(conn))
            raise ValueError(f"I do not recognise that market. Known markets: {known}.")
        return market.key
    if name == "unit":
        text = clean_text(str(raw)).strip()
        unit = text if text in UNITS else lexicon.UNIT_ALIASES.get(text)
        if not unit:
            raise ValueError(f"Unit must be one of: {', '.join(UNITS)}.")
        return unit
    if name in ("quantity", "asking_price"):
        value = _parse_positive_number(raw)
        if value is None:
            raise ValueError("Enter a number greater than zero.")
        return value
    if name == "listing_date":
        try:
            return date.fromisoformat(str(raw).strip()).isoformat()
        except ValueError as exc:
            raise ValueError("Enter the date as YYYY-MM-DD.") from exc
    raise ValueError("Unknown field.")


def correct_draft(
    conn: sqlite3.Connection, draft_id: int, user_id: int, corrections: dict[str, Any]
) -> DraftReview:
    """Apply the user's corrections. All-or-nothing: if any value is invalid nothing changes.

    A correction of ``None`` or ``""`` clears the field. Cleared required fields must be
    filled in again before the draft can be confirmed.
    """
    draft = _own_draft(conn, draft_id, user_id)
    if not corrections:
        raise ValidationError({"corrections": "Nothing to change."})
    fields = fields_from_dict(draft.fields)
    problems: dict[str, str] = {}
    for name, raw in corrections.items():
        if name not in FIELD_NAMES:
            problems[name] = "Unknown field."
            continue
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            fields[name] = FieldResult(None, MISSING, None, "Cleared by the user.")
            continue
        try:
            fields[name] = FieldResult(_parse_correction(conn, name, raw), USER_PROVIDED)
        except ValueError as exc:
            problems[name] = str(exc)
    if problems:
        raise ValidationError(problems)
    updated = store.update_draft(conn, draft_id, fields={n: r.to_dict() for n, r in fields.items()})
    return _build_review(conn, updated)


# --------------------------------------------------------------------------- confirm / cancel


def cancel_draft(conn: sqlite3.Connection, draft_id: int, user_id: int) -> DraftReview:
    _own_draft(conn, draft_id, user_id)
    return _build_review(conn, store.cancel_draft(conn, draft_id))


def confirm_draft(conn: sqlite3.Connection, draft_id: int, user_id: int) -> ListingView:
    """Publish the draft as a listing. Call ONLY after the user explicitly confirms.

    Required fields (crop, quantity, unit, market) must all have a value. An optional
    field the user left unclear (for example an ambiguous price) is saved as unknown.
    """
    draft = _own_draft(conn, draft_id, user_id)
    fields = fields_from_dict(draft.fields)
    problems = {
        name: "Missing or unclear. Please provide it."
        for name in REQUIRED_FIELDS if fields[name].value is None
    }
    if problems:
        raise ValidationError(problems)

    crop = store.get_crop_by_key(conn, fields["crop"].value)
    market = store.get_market_by_key(conn, fields["market"].value)
    if crop is None or market is None:
        raise ValidationError({"crop": "Unknown crop or market."})
    quantity = fields["quantity"].value
    if not isinstance(quantity, (int, float)) or quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})

    price = fields["asking_price"].value
    new = NewListing(
        seller_id=user_id, crop_id=crop.id, quantity=float(quantity), unit=fields["unit"].value,
        market_id=market.id, source_type=draft.input_type,
        asking_price=float(price) if price is not None else None,
        listing_date=fields["listing_date"].value,
    )
    return store.create_listing(conn, new, draft_id=draft_id)


__all__ = [
    "DraftReview", "ReviewField", "cancel_draft", "confirm_draft", "correct_draft",
    "create_draft", "get_submitter", "review_draft", "review_own_draft",
]
