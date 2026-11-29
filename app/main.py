"""Gebeya Voice dashboard (Streamlit).

Run from the project folder:  python -m scripts.dashboard   (this computer only, http://127.0.0.1:8743)
Hosts such as Streamlit Community Cloud run `app/main.py` directly.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

# `streamlit run app/main.py` puts app/ on sys.path, not the project root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from app.auth import password_ok  # noqa: E402
from app.style import CSS, hero, user_chip  # noqa: E402
from app.views import asr_eval, listings, overview, prices  # noqa: E402
from config import load_settings  # noqa: E402
from db import seed, store  # noqa: E402

PAGES = {
    "Overview · አጠቃላይ": overview,
    "Listings · ዝርዝሮች": listings,
    "Market prices · ዋጋዎች": prices,
    "Speech evaluation · ግምገማ": asr_eval,
}


SPEECH_PAGE = "Speech evaluation · ግምገማ"


def _gate(settings) -> bool:
    if not settings.dashboard_password:
        return True
    if st.session_state.get("authed"):
        return True
    _, middle, _ = st.columns([1, 2, 1])
    with middle:
        st.markdown(hero("ገበያ ድምፅ · Gebeya Voice", "Operator dashboard · sign in to continue", "Pilot"),
                    unsafe_allow_html=True)
        entered = st.text_input("Dashboard password", type="password", placeholder="Enter the password and press Enter")
        if entered:
            if password_ok(entered, settings.dashboard_password):
                st.session_state["authed"] = True
                st.rerun()
            else:
                time.sleep(1)
                st.error("Wrong password.")
    return False


def main() -> None:
    st.set_page_config(page_title="Gebeya Voice dashboard", page_icon="🌾", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    settings = load_settings()
    if not _gate(settings):
        return
    if not settings.dashboard_password and st.get_option("server.address") not in ("127.0.0.1", "localhost"):
        st.warning("No DASHBOARD_PASSWORD is set and this dashboard may be reachable from other devices. "
                   "Anyone who can open this page can record prices. Set a password, or start it with "
                   "`python -m scripts.dashboard`.")

    st.sidebar.title("ገበያ ድምፅ")
    st.sidebar.caption("Gebeya Voice · pilot dashboard")
    st.sidebar.markdown(user_chip(settings.dashboard_username), unsafe_allow_html=True)
    page = st.sidebar.radio("Page", list(PAGES), label_visibility="collapsed")
    st.sidebar.divider()
    if st.sidebar.button("Refresh data · አድስ", width="stretch"):
        st.rerun()
    if settings.dashboard_password and st.sidebar.button("Sign out · ውጣ", width="stretch"):
        st.session_state.clear()
        st.rerun()
    st.sidebar.caption(f"Database: `{settings.database_path.name}`")
    st.sidebar.caption("Demo data is labelled DEMO. Nothing here is a live market figure.")

    with store.open_db(settings.database_path) as conn:
        if settings.dashboard_seed_demo and not store.list_crops(conn):
            # For a hosted demo with a fresh, empty database (see docs/APP_OVERVIEW.md). Rows are labelled DEMO.
            seed.seed_reference(conn)
            seed.seed_demo(conn)
        if page != SPEECH_PAGE and not store.list_crops(conn):
            st.warning("The database has no crops or markets yet. "
                       "Run `python -m db.seed --demo` in the project folder, then reload this page.")
            return
        PAGES[page].render(conn, settings)


main()
