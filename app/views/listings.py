"""Listings: confirmed seller listings. The price shown is the seller's asking price."""

from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from app.style import hero
from db import store

ALL = "All"


def _rows(conn, crop_key, market_key, status):
    sql = ("SELECT l.id FROM listings l JOIN crops c ON c.id=l.crop_id JOIN markets m ON m.id=l.market_id "
           "WHERE 1=1")
    params: list = []
    if crop_key != ALL:
        sql += " AND c.key = ?"
        params.append(crop_key)
    if market_key != ALL:
        sql += " AND m.key = ?"
        params.append(market_key)
    if status != ALL:
        sql += " AND l.status = ?"
        params.append(status)
    sql += " ORDER BY l.confirmed_at DESC, l.id DESC LIMIT 500"
    return [store.get_listing(conn, r["id"]) for r in conn.execute(sql, params)]


def render(conn: sqlite3.Connection, settings) -> None:
    st.markdown(hero("ዝርዝሮች · Listings", "Confirmed seller listings, newest first"), unsafe_allow_html=True)
    st.markdown(
        '<div class="gv-note">The price column is the <b>seller\'s asking price</b>. '
        "It is not a market price.</div>",
        unsafe_allow_html=True,
    )
    crops, markets = store.list_crops(conn), store.list_markets(conn)
    c1, c2, c3 = st.columns(3)
    crop = c1.selectbox("Crop", [ALL] + [c.key for c in crops],
                        format_func=lambda k: k if k == ALL else next(f"{c.name_am} · {c.name_en}" for c in crops if c.key == k))
    market = c2.selectbox("Market", [ALL] + [m.key for m in markets],
                          format_func=lambda k: k if k == ALL else next(f"{m.name_am} · {m.name_en}" for m in markets if m.key == k))
    status = c3.selectbox("Status", [ALL, "published", "withdrawn"])

    items = _rows(conn, crop, market, status)
    search = st.text_input("Search", placeholder="Search by ID, crop, market or source (for example: Adama)").strip().lower()
    if search:
        items = [i for i in items if search in " ".join(str(v) for v in (
            i.id, i.crop_name_am, i.crop_name_en, i.market_name_am, i.market_name_en, i.source_type, i.status)).lower()]
    if not items:
        st.info("No listings match. Listings appear after a seller confirms a draft.")
        return
    published = sum(1 for i in items if i.status == "published")
    m1, m2, m3 = st.columns(3)
    m1.metric("Listings shown", len(items))
    m2.metric("Published (shown)", published)
    m3.metric("Withdrawn (shown)", len(items) - published)
    frame = (
        pd.DataFrame([{
            "ID": i.id,
            "Crop": f"{i.crop_name_am} · {i.crop_name_en}",
            "Quantity": f"{i.quantity:g} {i.unit}",
            "Market": f"{i.market_name_am} · {i.market_name_en}",
            "Seller asking price (ETB)": f"{i.asking_price:g}" if i.asking_price is not None else "not given",
            "Status": i.status,
            "Source": i.source_type,
            "Confirmed at": (i.confirmed_at or "")[:16].replace("T", " "),
            "Demo data": "DEMO" if i.is_demo else "",
        } for i in items])
    )
    st.dataframe(frame, hide_index=True, width="stretch")
    st.download_button("Download as CSV · አውርድ", frame.to_csv(index=False).encode("utf-8-sig"),
                       file_name="gebeya_listings.csv", mime="text/csv")
    st.caption(f"{len(items)} listing(s) shown (most recent first, up to 500).")
