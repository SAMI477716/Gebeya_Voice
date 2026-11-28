"""Plain data records passed between the database layer and the services."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

UNITS = ("quintal", "kg", "sack")
CURRENCY = "ETB"
CHANNELS = ("telegram", "miniapp", "streamlit")
INPUT_TYPES = ("voice", "text")
USER_ROLES = ("seller", "buyer", "enumerator", "operator")
PRICE_SOURCE_TYPES = ("demo_seed", "enumerator", "partner")


@dataclass(frozen=True)
class Crop:
    id: int
    key: str
    name_en: str
    name_am: str


@dataclass(frozen=True)
class Market:
    id: int
    key: str
    name_en: str
    name_am: str


@dataclass(frozen=True)
class User:
    id: int
    telegram_id: int | None
    display_name: str | None
    role: str
    is_allowed: bool
    created_at: str


@dataclass(frozen=True)
class Draft:
    id: int
    user_id: int
    channel: str
    input_type: str
    transcript: str | None
    audio_path: str | None
    fields: dict[str, Any]
    status: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class NewListing:
    """Everything needed to store a listing the seller has already confirmed."""

    seller_id: int
    crop_id: int
    quantity: float
    unit: str
    market_id: int
    source_type: str
    asking_price: float | None = None
    listing_date: str | None = None
    notes: str | None = None
    is_demo: bool = False


@dataclass(frozen=True)
class ListingView:
    """A listing joined with names, safe to show to buyers (no Telegram ID)."""

    id: int
    status: str
    crop_key: str
    crop_name_en: str
    crop_name_am: str
    market_key: str
    market_name_en: str
    market_name_am: str
    quantity: float
    unit: str
    asking_price: float | None
    currency: str
    listing_date: str | None
    notes: str | None
    source_type: str
    seller_display_name: str | None
    confirmed_at: str
    is_demo: bool


@dataclass(frozen=True)
class NewPriceObservation:
    crop_id: int
    market_id: int
    price: float
    unit: str
    observed_on: str
    source_name: str
    source_type: str
    entered_by: int | None = None
    is_demo: bool = False


@dataclass(frozen=True)
class PriceObservationView:
    id: int
    status: str
    crop_key: str
    crop_name_en: str
    crop_name_am: str
    market_key: str
    market_name_en: str
    market_name_am: str
    price: float
    currency: str
    unit: str
    observed_on: str
    source_name: str
    source_type: str
    confirmed_at: str | None
    is_demo: bool


@dataclass(frozen=True)
class AsrRun:
    id: int
    model_id: str
    model_revision: str | None
    clip_ref: str
    reference_text: str
    hypothesis: str
    wer: float
    cer: float
    runtime_s: float | None
    created_at: str


@dataclass(frozen=True)
class AliasSet:
    """A canonical name with the spellings that should resolve to it."""

    key: str
    name_en: str
    name_am: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
