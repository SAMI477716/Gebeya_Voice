"""Market prices: recorded observations, with a record-then-confirm workflow."""

from __future__ import annotations

import sqlite3
from datetime import date

import pandas as pd
import streamlit as st

from app import data
from db import store
from services import prices
from db.store import StoreError
from services.errors import ServiceError, ValidationError

UNITS = ("quintal", "kg", "sack")


def _table(items, stale_after_days):
    return pd.DataFrame([{
        "ID": p.id,
        "Crop": f"{p.crop_name_am} · {p.crop_name_en}",
        "Market": f"{p.market_name_am} · {p.market_name_en}",
        "Price (ETB)": p.price,
        "Unit": p.unit,
        "Observed on": p.observed_on,
        "Freshness": data.price_label(p.observed_on, stale_after_days) if p.status == "confirmed" else "-",
        "Source": p.source_name,
        "Status": p.status,
        "Demo data": "DEMO" if p.is_demo else "",
    } for p in items])


def _record_form(conn, operator_id):
    crops, markets = store.list_crops(conn), store.list_markets(conn)
    with st.form("record_price", clear_on_submit=False):
        st.subheader("Record an observed price")
        st.caption("It is saved as pending. It is not shown to anyone until it is confirmed below.")
        c1, c2 = st.columns(2)
        crop = c1.selectbox("Crop", [c.name_en for c in crops])
        market = c2.selectbox("Market", [m.name_en for m in markets])
        c3, c4, c5 = st.columns(3)
        price = c3.number_input("Price (ETB)", min_value=0.0, step=10.0, format="%.2f")
        unit = c4.selectbox("Unit", UNITS)
        observed_on = c5.date_input("Observed on", value=date.today(), max_value=date.today())
        source = st.text_input("Source (who saw or reported this price)",
                               placeholder="e.g. Enumerator visit, Meki market")
        submitted = st.form_submit_button("Save as pending", type="primary")
    if not submitted:
        return
    try:
        obs = prices.propose_price_observation(
            conn, operator_id, crop, market, price, unit, observed_on.isoformat(), source)
    except ValidationError as exc:
        st.error("Not saved: " + "; ".join(f"{k}: {v}" for k, v in exc.problems.items()))
    except (ServiceError, StoreError) as exc:
        st.error(str(exc))
    else:
        st.success(f"Saved as pending (ID {obs.id}). Review it in the queue below.")


def _review_queue(conn, operator_id):
    st.subheader("Waiting for confirmation")
    pending = store.list_price_observations(conn, status="pending_review", limit=50)
    if not pending:
        st.info("Nothing is waiting.")
        return
    for p in pending:
        with st.container(border=True):
            left, right = st.columns([4, 2])
            left.markdown(
                f"**{p.crop_name_am} · {p.crop_name_en}** at **{p.market_name_en}**: "
                f"**{p.price:g} ETB / {p.unit}**  \nObserved {p.observed_on}. Source: {p.source_name}")
            ok = right.button("Confirm", key=f"ok{p.id}", type="primary")
            no = right.button("Reject", key=f"no{p.id}")
            if ok or no:
                try:
                    (prices.confirm_price_observation if ok else prices.reject_price_observation)(
                        conn, p.id, operator_id)
                except (ServiceError, StoreError) as exc:
                    st.error(str(exc))
                else:
                    st.rerun()


def render(conn: sqlite3.Connection, settings) -> None:
    st.header("የገበያ ዋጋዎች · Market prices")
    st.markdown(
        '<div class="gv-note">These are <b>recorded observations</b> with a source and a date. '
        "They are never presented as live prices, and they are separate from sellers' asking prices.</div>",
        unsafe_allow_html=True,
    )
    operator = data.operator_user(conn)

    confirmed = store.list_price_observations(conn, status="confirmed", limit=300)
    st.subheader("Confirmed observations")
    if confirmed:
        st.dataframe(_table(confirmed, settings.price_stale_after_days), hide_index=True, width="stretch")
        st.caption(f"Observations {settings.price_stale_after_days} days old or more are labelled Outdated.")
    else:
        st.info("No confirmed observations yet. Price information is unavailable until one is recorded.")

    _review_queue(conn, operator.id)
    _record_form(conn, operator.id)
