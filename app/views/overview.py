"""Overview: how much is in the system and how the confirm step is being used."""

from __future__ import annotations

import sqlite3

import streamlit as st

from app import data


def render(conn: sqlite3.Connection, settings) -> None:
    c = data.counts(conn)
    st.header("አጠቃላይ እይታ · Overview")
    st.caption("Counts come straight from the database. Nothing here is a live market figure.")

    published = c["listings"].get("published", 0)
    withdrawn = c["listings"].get("withdrawn", 0)
    demo = c["listings_demo"].get("1", 0)
    cols = st.columns(4)
    cols[0].metric("Published listings", published)
    cols[1].metric("of which demo data", demo)
    cols[2].metric("Withdrawn listings", withdrawn)
    cols[3].metric("Price observations (confirmed)", c["prices"].get("confirmed", 0))

    st.subheader("Draft → confirmation")
    pending = c["drafts"].get("pending_review", 0)
    confirmed = c["drafts"].get("confirmed", 0)
    cancelled = c["drafts"].get("cancelled", 0)
    cols = st.columns(3)
    cols[0].metric("Waiting for the seller to review", pending)
    cols[1].metric("Confirmed by the seller", confirmed)
    cols[2].metric("Cancelled by the seller", cancelled)
    st.markdown(
        '<div class="gv-note">A listing is only created after the seller confirms their draft. '
        "Pending drafts are never shown to buyers.</div>",
        unsafe_allow_html=True,
    )
    total = pending + confirmed + cancelled
    if total == 0:
        st.info("No drafts yet. Drafts appear here once someone uses the Telegram bot or the Mini App.")
        return
    left, right = st.columns(2)
    with left:
        st.caption("Drafts by channel")
        st.bar_chart(c["drafts_channel"])
    with right:
        st.caption("Drafts by input type")
        st.bar_chart(c["drafts_input"])
