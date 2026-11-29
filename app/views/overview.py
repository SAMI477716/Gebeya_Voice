"""Overview: how much is in the system and how the confirm step is being used."""

from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from app import data
from app.style import CHANNEL_NAMES, INPUT_NAMES, hero, pretty
from db import store


def render(conn: sqlite3.Connection, settings) -> None:
    c = data.counts(conn)
    st.markdown(hero("አጠቃላይ እይታ · Overview",
                     "Counts come straight from the database. Nothing here is a live market figure."),
                unsafe_allow_html=True)

    published = c["listings"].get("published", 0)
    withdrawn = c["listings"].get("withdrawn", 0)
    demo = c["listings_demo"].get("1", 0)
    cols = st.columns(4)
    cols[0].metric("Published listings", published)
    cols[1].metric("of which demo data", demo)
    cols[2].metric("Withdrawn listings", withdrawn)
    cols[3].metric("Confirmed prices", c["prices"].get("confirmed", 0))

    st.subheader("Draft → confirmation")
    pending = c["drafts"].get("pending_review", 0)
    confirmed = c["drafts"].get("confirmed", 0)
    cancelled = c["drafts"].get("cancelled", 0)
    decided = confirmed + cancelled
    cols = st.columns(4)
    cols[0].metric("Waiting for review", pending, help="Drafts the seller has not yet confirmed or cancelled.")
    cols[1].metric("Confirmed", confirmed, help="Drafts the seller confirmed. Only these become listings.")
    cols[2].metric("Cancelled", cancelled, help="Drafts the seller cancelled.")
    cols[3].metric("Confirmation rate", f"{confirmed / decided:.0%}" if decided else "n/a",
                   help="Confirmed drafts divided by drafts the seller has decided (confirmed or cancelled).")
    st.markdown(
        '<div class="gv-note">A listing is only created after the seller confirms their draft. '
        "Pending drafts are never shown to buyers.</div>",
        unsafe_allow_html=True,
    )
    total = pending + confirmed + cancelled
    if total == 0:
        st.info("No drafts yet. Drafts appear here once someone uses the Telegram bot or the Mini App.")
    else:
        left, right = st.columns(2)
        with left:
            st.caption("Drafts by channel")
            st.bar_chart(pretty(c["drafts_channel"], CHANNEL_NAMES), color="#2d6a4f")
        with right:
            st.caption("Drafts by input type")
            st.bar_chart(pretty(c["drafts_input"], INPUT_NAMES), color="#e07a1f")

    st.subheader("Latest confirmed listings")
    rows = conn.execute("SELECT id FROM listings ORDER BY confirmed_at DESC, id DESC LIMIT 5").fetchall()
    if not rows:
        st.info("No listings yet.")
        return
    items = [store.get_listing(conn, r["id"]) for r in rows]
    # A small static table: the front page then never depends on the browser lazy-loading the grid component.
    st.table(pd.DataFrame([{
        "ID": i.id,
        "Crop": f"{i.crop_name_am} · {i.crop_name_en}",
        "Quantity": f"{i.quantity:g} {i.unit}",
        "Market": f"{i.market_name_am} · {i.market_name_en}",
        "Asking price (ETB)": f"{i.asking_price:g}" if i.asking_price is not None else "not given",
        "Status": i.status,
        "Confirmed at": (i.confirmed_at or "")[:16].replace("T", " "),
        "Demo data": "DEMO" if i.is_demo else "",
    } for i in items]).set_index("ID"))
