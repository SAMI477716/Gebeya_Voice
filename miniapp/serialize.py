"""Convert service results into JSON-safe dictionaries for the Mini App.

Nothing here reveals a Telegram ID or any other private identifier.
"""

from __future__ import annotations

from typing import Any

from db.models import ListingView, PriceObservationView
from services import drafts, listings
from services.display import Message
from services.listings import DiscoveryResult
from services.prices import PriceResult


def message(m: Message) -> dict[str, str]:
    return {"en": m.en, "am": m.am}


def review(r: drafts.DraftReview) -> dict[str, Any]:
    return {
        "draft_id": r.draft_id,
        "status": r.status,
        "input_type": r.input_type,
        "transcript": r.transcript,
        "can_confirm": r.can_confirm,
        "missing_required": list(r.missing_required),
        "fields": [
            {
                "name": f.name, "required": f.required, "value": f.value,
                "display_en": f.display_en, "display_am": f.display_am, "status": f.status,
                "evidence": f.evidence, "note": f.note, "candidates": list(f.candidates),
            }
            for f in r.fields
        ],
    }


def listing(item: ListingView) -> dict[str, Any]:
    return {
        "id": item.id, "status": item.status,
        "crop": {"key": item.crop_key, "en": item.crop_name_en, "am": item.crop_name_am},
        "market": {"key": item.market_key, "en": item.market_name_en, "am": item.market_name_am},
        "quantity": item.quantity, "unit": item.unit,
        "asking_price": item.asking_price, "currency": item.currency,
        "listing_date": item.listing_date, "confirmed_at": item.confirmed_at,
        "seller_display_name": item.seller_display_name, "is_demo": item.is_demo,
        "summary": message(listings.format_listing(item)),
    }


def discovery(result: DiscoveryResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "messages": [message(m) for m in result.messages],
        "listings": [listing(i) for i in result.listings],
        "includes_demo": result.includes_demo,
    }


def observation(obs: PriceObservationView) -> dict[str, Any]:
    return {
        "crop": {"key": obs.crop_key, "en": obs.crop_name_en, "am": obs.crop_name_am},
        "market": {"key": obs.market_key, "en": obs.market_name_en, "am": obs.market_name_am},
        "price": obs.price, "currency": obs.currency, "unit": obs.unit,
        "observed_on": obs.observed_on, "source_name": obs.source_name,
        "source_type": obs.source_type, "is_demo": obs.is_demo,
    }


def price(result: PriceResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "message": message(result.message),
        "age_days": result.age_days,
        "observation": observation(result.observation) if result.observation else None,
    }
