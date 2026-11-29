"""Try the text workflow in the terminal (no Telegram needed).

Run from the project root:
    python -m scripts.text_cli --demo

It uses the same services as the Telegram bot, Mini App and dashboard will use.
"""

from __future__ import annotations

import argparse
import sys

from config import load_settings
from db import seed, store
from services import drafts, listings, prices
from services.errors import ServiceError
from db.store import StoreError

STATUS_MARK = {"extracted": "proposed", "user_provided": "set by you", "uncertain": "UNCLEAR",
               "missing": "not stated"}


def show_review(review: drafts.DraftReview) -> None:
    print(f'\nTranscript / text: "{review.transcript}"')
    print("Proposed details (please check them):")
    for f in review.fields:
        shown = f"{f.display_en} / {f.display_am}" if f.display_en != f.display_am else f.display_en
        shown = shown or "-"
        flag = " *required*" if f.required and f.value is None else ""
        print(f"  {f.name:13} {shown:32} [{STATUS_MARK.get(f.status, f.status)}]{flag}")
        if f.note:
            print(f"                {f.note}")
        if f.candidates:
            print(f"                possible values: {', '.join(f.candidates)}")
    if review.missing_required:
        print(f"Cannot confirm yet. Please provide: {', '.join(review.missing_required)}")


def sell(conn, user) -> None:
    text = input("Describe what you want to sell (voice transcript or text): ").strip()
    try:
        review = drafts.create_draft(conn, user, text, channel="streamlit")
    except ServiceError as exc:
        print(f"! {exc}")
        return
    while True:
        show_review(review)
        choice = input("\n[c] confirm and save   [e] edit a field   [x] cancel > ").strip().lower()
        try:
            if choice == "c":
                listing = drafts.confirm_draft(conn, review.draft_id, user.id)
                print(f"\nSaved listing #{listing.id}:\n{listings.format_listing(listing).both()}")
                return
            if choice == "x":
                drafts.cancel_draft(conn, review.draft_id, user.id)
                print("Cancelled. Nothing was saved.")
                return
            if choice == "e":
                name = input("  field (crop, quantity, unit, market, asking_price, listing_date): ").strip()
                value = input("  new value (empty to clear): ")
                review = drafts.correct_draft(conn, review.draft_id, user.id, {name: value})
        except (ServiceError, StoreError) as exc:
            print(f"! {exc}")


def find(conn) -> None:
    result = listings.discover(conn, input("Ask (e.g. 'Where can I find maize in Shashamene?'): "))
    for message in result.messages:
        print(message.both())
    for listing in result.listings:
        print("-", listings.format_listing(listing).both())


def price(conn, stale_after_days: int) -> None:
    result = prices.lookup_price_from_text(
        conn, input("Ask (e.g. 'latest maize price'): "), stale_after_days=stale_after_days)
    print(f"[{result.status}]\n{result.message.both()}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")  # Amharic when output is redirected on Windows
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="add labelled demo data first")
    args = parser.parse_args()
    settings = load_settings()
    with store.open_db(settings.database_path) as conn:
        seed.seed_reference(conn)
        if args.demo:
            seed.seed_demo(conn)
        user = drafts.get_submitter(conn, None, "CLI user")
        while True:
            choice = input("\n1) Sell  2) Find products  3) Price  q) Quit > ").strip().lower()
            if choice == "1":
                sell(conn, user)
            elif choice == "2":
                find(conn)
            elif choice == "3":
                price(conn, settings.price_stale_after_days)
            elif choice == "q":
                return


if __name__ == "__main__":
    main()
