"""Product discovery: search confirmed, published listings by crop and market."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from asr.extract_fields import UNCERTAIN, extract_crop_and_market
from db import store
from db.models import Crop, ListingView, Market
from services.display import Message, format_number, unit_am, unit_en

OK = "ok"
NO_MATCH = "no_match"
NOT_UNDERSTOOD = "not_understood"
AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class DiscoveryResult:
    status: str
    crop: Crop | None
    market: Market | None
    listings: tuple[ListingView, ...]
    messages: tuple[Message, ...]

    @property
    def includes_demo(self) -> bool:
        return any(listing.is_demo for listing in self.listings)


_DEMO_NOTE = Message(
    "Some of these listings are demo data, not real sellers.",
    "ከእነዚህ ዝርዝሮች መካከል የናሙና (ዴሞ) መረጃ አሉ፤ እውነተኛ ሻጮች አይደሉም።",
)


def _search(
    conn: sqlite3.Connection, crop: Crop | None, market: Market | None, limit: int
) -> DiscoveryResult:
    notes: list[Message] = []
    if crop is None:
        notes.append(Message("No crop was recognised, so all crops are shown.",
                             "ሰብል አልተለየም፤ ስለዚህ ሁሉም ሰብሎች ይታያሉ።"))
    if market is None:
        notes.append(Message("No market was recognised, so listings from all markets are shown.",
                             "የገበያ ቦታ አልተለየም፤ ስለዚህ ከሁሉም ገበያዎች የተመዘገቡ ዝርዝሮች ይታያሉ።"))
    found = store.search_listings(
        conn, crop_id=crop.id if crop else None, market_id=market.id if market else None,
        limit=limit,
    )
    if not found:
        what_en = " ".join(filter(None, [crop.name_en if crop else None,
                                         f"in {market.name_en}" if market else None]))
        what_am = " ".join(filter(None, [crop.name_am if crop else None,
                                         f"{market.name_am}" if market else None]))
        notes.insert(0, Message(
            f"No matching listing is currently recorded ({what_en or 'all products'}). "
            "This does not mean the product is unavailable in the real market.",
            f"በዚህ ፍለጋ የተመዘገበ ዝርዝር የለም ({what_am or 'ሁሉም ምርቶች'})። "
            "ይህ ማለት ምርቱ በገበያ የለም ማለት አይደለም።",
        ))
        return DiscoveryResult(NO_MATCH, crop, market, (), tuple(notes))
    notes.insert(0, Message(f"{len(found)} confirmed listing(s) found.",
                            f"{len(found)} የተረጋገጡ ዝርዝሮች ተገኝተዋል።"))
    result = DiscoveryResult(OK, crop, market, tuple(found), tuple(notes))
    if result.includes_demo:
        result = DiscoveryResult(OK, crop, market, tuple(found), (*notes, _DEMO_NOTE))
    return result


def find_listings(
    conn: sqlite3.Connection, crop_key: str | None = None, market_key: str | None = None,
    limit: int = 20,
) -> DiscoveryResult:
    """Structured search (for filters in Streamlit or the Mini App). Unknown keys find nothing."""
    crop = store.get_crop_by_key(conn, crop_key) if crop_key else None
    market = store.get_market_by_key(conn, market_key) if market_key else None
    if (crop_key and crop is None) or (market_key and market is None):
        return DiscoveryResult(NOT_UNDERSTOOD, crop, market, (), (Message(
            "That crop or market is not known.", "ይህ ሰብል ወይም የገበያ ቦታ አይታወቅም።"),))
    return _search(conn, crop, market, limit)


def discover(conn: sqlite3.Connection, question: str, limit: int = 20) -> DiscoveryResult:
    """Answer a free-text question such as "Where can I find maize in Hawassa?"."""
    crop_field, market_field = extract_crop_and_market(
        question, store.crop_alias_map(conn), store.market_alias_map(conn))
    if UNCERTAIN in (crop_field.status, market_field.status):
        return DiscoveryResult(AMBIGUOUS, None, None, (), (Message(
            "More than one crop or market was mentioned. Please ask about one at a time.",
            "ከአንድ በላይ ሰብል ወይም ገበያ ተጠቅሷል። እባክዎ አንድ በአንድ ይጠይቁ።"),))
    crop = store.get_crop_by_key(conn, crop_field.value) if crop_field.value else None
    market = store.get_market_by_key(conn, market_field.value) if market_field.value else None
    if crop is None and market is None:
        return DiscoveryResult(NOT_UNDERSTOOD, None, None, (), (Message(
            "I could not recognise a crop or market in your question. Try: \"maize in Hawassa\".",
            "በጥያቄዎ ውስጥ ሰብል ወይም የገበያ ቦታ አልተለየም። ለምሳሌ፦ «በቆሎ ሀዋሳ»።"),))
    return _search(conn, crop, market, limit)


def format_listing(listing: ListingView) -> Message:
    """One-listing summary. The price is always labelled as the seller's asking price."""
    qty = format_number(listing.quantity)
    date = listing.confirmed_at[:10]
    if listing.asking_price is not None:
        price = format_number(listing.asking_price)
        price_en = f"Seller's asking price: {price} ETB per {unit_en(listing.unit)} (not a market price)"
        price_am = f"የሻጭ መጠየቂያ ዋጋ፦ {price} ብር / {unit_am(listing.unit)} (የገበያ ዋጋ አይደለም)"
    else:
        price_en, price_am = "Asking price not stated", "ዋጋ አልተጠቀሰም"
    demo_en, demo_am = (" [DEMO DATA]", " [የናሙና መረጃ]") if listing.is_demo else ("", "")
    return Message(
        f"{qty} {unit_en(listing.unit)} {listing.crop_name_en} in {listing.market_name_en}. "
        f"{price_en}. Recorded {date}.{demo_en}",
        f"{listing.crop_name_am} {qty} {unit_am(listing.unit)} · {listing.market_name_am} · "
        f"{price_am} · የተመዘገበው {date}{demo_am}",
    )
