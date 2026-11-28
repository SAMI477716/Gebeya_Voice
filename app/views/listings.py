"""Listings: confirmed seller listings. The price shown is the seller's asking price."""

from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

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
    st.header("ዝርዝሮች · Listings")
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
    if not items:
        st.info("No listings match. Listings appear after a seller confirms a draft.")
        return
    st.dataframe(
        pd.DataFrame([{
            "ID": i.id,
            "Crop": f"{i.crop_name_am} · {i.crop_name_en}",
            "Quantity": f"{i.quantity:g} {i.unit}",
            "Market": f"{i.market_name_am} · {i.market_name_en}",
            "Seller asking price (ETB)": i.asking_price if i.asking_price is not None else "not given",
            "Status": i.status,
            "Source": i.source_type,
            "Confirmed at": i.confirmed_at,
            "Demo data": "DEMO" if i.is_demo else "",
        } for i in items]),
        hide_index=True, width="stretch",
    )
    st.caption(f"{len(items)} listing(s) shown (most recent first, up to 500).")
