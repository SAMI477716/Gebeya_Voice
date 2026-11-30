"""Load reference data and (optionally) clearly labelled demo data.

Usage (from the project root):
    python -m db.seed            # crops and markets only
    python -m db.seed --demo     # plus demo listings and price observations

Demo data is illustrative. It is flagged is_demo=1 and its source is labelled so the
interfaces can say so. Observation dates are relative to the day you seed, so the demo
shows one fresh price, one stale price and one product with no price at all.
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from datetime import date, timedelta

from config import load_settings
from db import store
from db.models import NewListing, NewPriceObservation
from db.reference_data import CROPS, MARKETS
from logging_config import setup_logging

logger = logging.getLogger(__name__)

DEMO_SOURCE = "Demo data (illustrative, not an official or live price)"
DEMO_SELLER_NAME = "Demo seller"


# Illustrative only. Each row is stored as demo data with a source label, not as a live price.
DEMO_PRICES = (
    ("wheat", "adama", 4800, "quintal", 4),
    ("berbere", "adama", 780, "kg", 2),
    ("garlic", "meki", 140, "kg", 5),
    ("lentils", "shashamene", 130, "kg", 6),
    ("ginger", "jimma", 160, "kg", 3),
    ("beloke", "hawassa", 200, "kg", 4),
)


def seed_reference(conn: sqlite3.Connection) -> None:
    """Idempotent: safe to run on every start."""
    for crop in CROPS:
        store.upsert_crop(conn, crop)
    for market in MARKETS:
        store.upsert_market(conn, market)


def seed_demo(conn: sqlite3.Connection, today: date | None = None) -> bool:
    """Add demo listings and prices once. Returns False if demo data already exists."""
    already = conn.execute(
        "SELECT 1 FROM listings WHERE is_demo = 1 UNION SELECT 1 FROM price_observations "
        "WHERE is_demo = 1 LIMIT 1"
    ).fetchone()
    if already:
        return False

    today = today or date.today()
    seller = store.get_or_create_user(conn, None, DEMO_SELLER_NAME, role="seller")
    enumerator = store.get_or_create_user(conn, None, "Demo enumerator", role="enumerator")

    def crop_id(key: str) -> int:
        return store.get_crop_by_key(conn, key).id  # type: ignore[union-attr]

    def market_id(key: str) -> int:
        return store.get_market_by_key(conn, key).id  # type: ignore[union-attr]

    listings = [
        NewListing(seller.id, crop_id("teff"), 5, "quintal", market_id("adama"), "text",
                   asking_price=9500, is_demo=True),
        NewListing(seller.id, crop_id("onion"), 10, "quintal", market_id("meki"), "text",
                   asking_price=4200, is_demo=True),
        NewListing(seller.id, crop_id("maize"), 12, "quintal", market_id("shashamene"), "text",
                   asking_price=None, is_demo=True),
    ]
    for listing in listings:
        store.create_listing(conn, listing)

    prices = [
        ("teff", "adama", 9400, today - timedelta(days=3)),
        ("maize", "shashamene", 3800, today - timedelta(days=5)),
        ("onion", "meki", 4100, today - timedelta(days=30)),
    ]
    for crop_key, market_key, price, observed in prices:
        store.add_price_observation(
            conn,
            NewPriceObservation(
                crop_id=crop_id(crop_key), market_id=market_id(market_key), price=price,
                unit="quintal", observed_on=observed.isoformat(), source_name=DEMO_SOURCE,
                source_type="demo_seed", entered_by=enumerator.id, is_demo=True,
            ),
            confirmed=True,
        )
    return True


def ensure_demo_prices(conn: sqlite3.Connection, today: date | None = None) -> int:
    """Add a labelled demo price for each new crop that does not have one yet."""
    today = today or date.today()
    enumerator = store.get_or_create_user(conn, None, "Demo enumerator", role="enumerator")
    added = 0
    for crop_key, market_key, price, unit, age_days in DEMO_PRICES:
        crop = store.get_crop_by_key(conn, crop_key)
        market = store.get_market_by_key(conn, market_key)
        if crop is None or market is None:
            continue
        if store.get_latest_price_observation(conn, crop.id, market.id) is not None:
            continue
        observed = today - timedelta(days=age_days)
        store.add_price_observation(
            conn,
            NewPriceObservation(
                crop_id=crop.id, market_id=market.id, price=price, unit=unit,
                observed_on=observed.isoformat(), source_name=DEMO_SOURCE,
                source_type="demo_seed", entered_by=enumerator.id, is_demo=True,
            ),
            confirmed=True,
        )
        added += 1
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Gebeya Voice database.")
    parser.add_argument("--demo", action="store_true", help="also add labelled demo data")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings.log_level, settings.secrets())
    with store.open_db(settings.database_path) as conn:
        seed_reference(conn)
        logger.info("Reference data loaded (%d crops, %d markets)", len(CROPS), len(MARKETS))
        if args.demo:
            added = seed_demo(conn)
            logger.info("Demo data %s", "added" if added else "already present, skipped")


if __name__ == "__main__":
    main()
