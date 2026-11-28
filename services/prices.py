"""Price information: recorded observations with source and date.

Rules enforced here:
  * Only confirmed observations are shown, and always with market, unit, date and source.
  * Age is computed from the observation date. An old observation is labelled stale and is
    never described as a current or live price.
  * Seller asking prices are never used here; they live in listings.
  * When nothing is recorded the answer says price information is unavailable.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from asr.extract_fields import UNCERTAIN, extract_crop_and_market
from db import store
from db.models import NewPriceObservation, PriceObservationView
from services.display import Message, format_number, unit_am, unit_en
from services.errors import PermissionDenied, ValidationError

FRESH = "fresh"
STALE = "stale"
UNAVAILABLE = "unavailable"
NEED_CROP = "need_crop"
AMBIGUOUS = "ambiguous"

REVIEWER_ROLES = ("enumerator", "operator")


@dataclass(frozen=True)
class PriceResult:
    status: str
    observation: PriceObservationView | None
    age_days: int | None
    message: Message
    notes: tuple[Message, ...] = ()


def _age_days(observed_on: str, today: date) -> int:
    return (today - date.fromisoformat(observed_on)).days


def _describe(obs: PriceObservationView, age: int, stale: bool) -> Message:
    price = format_number(obs.price)
    when = {0: "today", 1: "1 day ago"}.get(age, f"{age} days ago")
    when_am = {0: "ዛሬ", 1: "ከ1 ቀን በፊት"}.get(age, f"ከ{age} ቀናት በፊት")
    demo_en, demo_am = (" [DEMO DATA]", " [የናሙና መረጃ]") if obs.is_demo else ("", "")
    if stale:
        head_en = "OUTDATED recorded price"
        head_am = "ያረጀ የተመዘገበ ዋጋ"
        tail_en = "This observation is old and may not reflect the market now."
        tail_am = "ይህ ዘገባ ያረጀ ነው፤ የአሁኑን ገበያ ላያንጸባርቅ ይችላል።"
    else:
        head_en, head_am = "Latest recorded price", "የመጨረሻው የተመዘገበ ዋጋ"
        tail_en = "This is a recorded observation, not a live market price."
        tail_am = "ይህ የተመዘገበ ዘገባ ነው፤ የቀጥታ የገበያ ዋጋ አይደለም።"
    return Message(
        f"{head_en}: {obs.crop_name_en}, {price} ETB per {unit_en(obs.unit)} in "
        f"{obs.market_name_en}. Observed on {obs.observed_on} ({when}). Source: "
        f"{obs.source_name}.{demo_en} {tail_en}",
        f"{head_am}፦ {obs.crop_name_am}፣ {price} ብር / {unit_am(obs.unit)}፣ ገበያ፦ "
        f"{obs.market_name_am}። የተመዘገበበት ቀን፦ {obs.observed_on} ({when_am})። ምንጭ፦ "
        f"{obs.source_name}።{demo_am} {tail_am}",
    )


def lookup_price(
    conn: sqlite3.Connection,
    crop_key: str | None,
    market_key: str | None = None,
    today: date | None = None,
    stale_after_days: int = 14,
) -> PriceResult:
    today = today or date.today()
    crop = store.get_crop_by_key(conn, crop_key) if crop_key else None
    if crop is None:
        return PriceResult(NEED_CROP, None, None, Message(
            "Which crop do you want the price for? For example: \"maize price\".",
            "የየትኛው ሰብል ዋጋ ይፈልጋሉ? ለምሳሌ፦ «የበቆሎ ዋጋ»።"))
    market = store.get_market_by_key(conn, market_key) if market_key else None

    obs = store.get_latest_price_observation(conn, crop.id, market.id if market else None)
    if obs is None:
        where_en = f" in {market.name_en}" if market else ""
        where_am = f" በ{market.name_am}" if market else ""
        return PriceResult(UNAVAILABLE, None, None, Message(
            f"No price observation is recorded for {crop.name_en}{where_en}. "
            "Current price information is unavailable.",
            f"ለ{crop.name_am}{where_am} የተመዘገበ የዋጋ ዘገባ የለም። ዋጋ አልተገኘም፤ የአሁን የዋጋ መረጃ የለም።"))

    age = _age_days(obs.observed_on, today)
    if age < 0:
        return PriceResult(UNAVAILABLE, obs, age, Message(
            "The only recorded observation has a date in the future, so it cannot be used.",
            "የተመዘገበው ዘገባ የወደፊት ቀን ስላለው መጠቀም አይቻልም።"))
    stale = age >= stale_after_days
    return PriceResult(STALE if stale else FRESH, obs, age, _describe(obs, age, stale))


def lookup_price_from_text(
    conn: sqlite3.Connection, question: str, today: date | None = None, stale_after_days: int = 14
) -> PriceResult:
    """Answer a free-text question such as "What is the latest maize price?"."""
    crop, market = extract_crop_and_market(
        question, store.crop_alias_map(conn), store.market_alias_map(conn))
    if UNCERTAIN in (crop.status, market.status):
        return PriceResult(AMBIGUOUS, None, None, Message(
            "More than one crop or market was mentioned. Please ask about one at a time.",
            "ከአንድ በላይ ሰብል ወይም ገበያ ተጠቅሷል። እባክዎ አንድ በአንድ ይጠይቁ።"))
    return lookup_price(conn, crop.value, market.value, today, stale_after_days)


# --------------------------------------------------------------------------- recording prices


def _require_reviewer(user_role: str) -> None:
    if user_role not in REVIEWER_ROLES:
        raise PermissionDenied("Only enumerators or operators can record market prices.")


def propose_price_observation(
    conn: sqlite3.Connection,
    user_id: int,
    crop_text: str,
    market_text: str,
    price: float,
    unit: str,
    observed_on: str,
    source_name: str,
    today: date | None = None,
) -> PriceObservationView:
    """Record an observed market price as PENDING. It is not shown until it is confirmed."""
    user = store.get_user(conn, user_id)
    _require_reviewer(user.role)
    today = today or date.today()
    problems: dict[str, str] = {}
    crop = store.find_crop(conn, crop_text)
    market = store.find_market(conn, market_text)
    if crop is None:
        problems["crop"] = "Unknown crop."
    if market is None:
        problems["market"] = "Unknown market."
    if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
        problems["price"] = "Price must be greater than zero."
    try:
        observed = date.fromisoformat(observed_on)
        if observed > today:
            problems["observed_on"] = "The observation date cannot be in the future."
    except (ValueError, TypeError):
        problems["observed_on"] = "Enter the date as YYYY-MM-DD."
    source = (source_name or "").strip()
    if not source:
        problems["source_name"] = "A source is required."
    elif len(source) > 200:
        problems["source_name"] = "Source is too long."
    if problems:
        raise ValidationError(problems)
    return store.add_price_observation(conn, NewPriceObservation(
        crop_id=crop.id, market_id=market.id, price=float(price), unit=unit,  # type: ignore[union-attr]
        observed_on=observed_on, source_name=source, source_type="enumerator", entered_by=user_id,
    ))


def confirm_price_observation(conn: sqlite3.Connection, observation_id: int, user_id: int) -> PriceObservationView:
    """Mark a pending observation as confirmed. Call ONLY after explicit user confirmation."""
    _require_reviewer(store.get_user(conn, user_id).role)
    return store.confirm_price_observation(conn, observation_id)


def reject_price_observation(conn: sqlite3.Connection, observation_id: int, user_id: int) -> PriceObservationView:
    _require_reviewer(store.get_user(conn, user_id).role)
    return store.reject_price_observation(conn, observation_id)
