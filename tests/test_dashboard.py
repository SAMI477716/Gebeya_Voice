"""Dashboard tests, run with Streamlit's headless AppTest."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from streamlit.testing.v1 import AppTest

from app import data
from app.auth import password_ok
from db import seed, store
from db.models import NewPriceObservation
from services import prices

from pathlib import Path

MAIN = str(Path(__file__).resolve().parents[1] / "app" / "main.py")
OVERVIEW = "Overview · አጠቃላይ"
LISTINGS = "Listings · ዝርዝሮች"
PRICES = "Market prices · ዋጋዎች"
SPEECH = "Speech evaluation · ግምገማ"


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    monkeypatch.setenv("DASHBOARD_PASSWORD", "")  # an empty value beats any password in a local .env file
    monkeypatch.chdir(__import__("pathlib").Path(__file__).resolve().parents[1])
    return path


def seeded(path, demo=True):
    with store.open_db(path) as conn:
        seed.seed_reference(conn)
        if demo:
            seed.seed_demo(conn)


def run(page=OVERVIEW):
    at = AppTest.from_file(MAIN, default_timeout=30)
    at.run()
    if page != OVERVIEW:
        at.sidebar.radio[0].set_value(page).run()
    return at


def text_of(at):
    parts = [m.value for m in at.markdown] + [i.value for i in at.info] + [w.value for w in at.warning]
    parts += [h.value for h in at.header] + [s.value for s in at.subheader]
    return "\n".join(parts)


def test_empty_database_tells_the_user_how_to_seed(db_path):
    at = run()
    assert not at.exception
    assert "db.seed" in text_of(at)


def test_overview_counts_and_no_drafts_message(db_path):
    seeded(db_path)
    at = run()
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert int(labels["Published listings"]) >= 1
    assert labels["Published listings"] == labels["of which demo data"]
    assert "No drafts yet" in text_of(at)


def test_listings_page_labels_asking_price_and_demo(db_path):
    seeded(db_path)
    at = run(LISTINGS)
    assert not at.exception
    assert "seller's asking price" in text_of(at)
    frame = at.dataframe[0].value
    assert "Seller asking price (ETB)" in frame.columns
    assert set(frame["Demo data"]) == {"DEMO"}


def test_listing_filter_by_status_shows_empty_state(db_path):
    seeded(db_path)
    at = run(LISTINGS)
    at.selectbox[2].set_value("withdrawn").run()
    assert not at.exception
    assert len(at.dataframe) == 0
    assert "No listings match" in text_of(at)


def test_prices_page_labels_recorded_not_live_and_flags_outdated(db_path):
    seeded(db_path)
    with store.open_db(db_path) as conn:
        crop, market = store.find_crop(conn, "maize"), store.find_market(conn, "Adama")
        old = (date.today() - timedelta(days=40)).isoformat()
        store.add_price_observation(conn, NewPriceObservation(
            crop_id=crop.id, market_id=market.id, price=3000, unit="quintal", observed_on=old,
            source_name="Old note", source_type="partner"), confirmed=True)
    at = run(PRICES)
    assert not at.exception
    assert "never presented as live" in text_of(at)
    frame = at.dataframe[0].value
    assert "Outdated" in set(frame["Freshness"])


def test_prices_page_without_observations_says_unavailable(db_path):
    seeded(db_path, demo=False)
    at = run(PRICES)
    assert not at.exception
    assert "unavailable" in text_of(at)


def test_recorded_price_is_pending_until_confirmed(db_path):
    seeded(db_path, demo=False)
    at = run(PRICES)
    at.number_input[0].set_value(4200.0)
    at.text_input[0].set_value("Enumerator visit, Adama")
    [b for b in at.button if b.label == "Save as pending"][0].click()
    at.run()
    assert not at.exception
    with store.open_db(db_path) as conn:
        pending = store.list_price_observations(conn, status="pending_review")
        assert len(pending) == 1 and pending[0].confirmed_at is None
        assert store.list_price_observations(conn, status="confirmed") == []

    at = run(PRICES)
    [b for b in at.button if b.label == "Confirm"][0].click()
    at.run()
    assert not at.exception
    with store.open_db(db_path) as conn:
        done = store.list_price_observations(conn, status="confirmed")
        assert len(done) == 1 and done[0].confirmed_at is not None


def test_rejecting_a_price_never_publishes_it(db_path):
    seeded(db_path, demo=False)
    at = run(PRICES)
    at.number_input[0].set_value(4200.0)
    at.text_input[0].set_value("Someone said so")
    [b for b in at.button if b.label == "Save as pending"][0].click()
    at.run()
    at = run(PRICES)
    [b for b in at.button if b.label == "Reject"][0].click()
    at.run()
    with store.open_db(db_path) as conn:
        assert store.list_price_observations(conn, status="confirmed") == []
        assert len(store.list_price_observations(conn, status="rejected")) == 1


def test_price_form_rejects_missing_source_and_zero_price(db_path):
    seeded(db_path, demo=False)
    at = run(PRICES)
    [b for b in at.button if b.label == "Save as pending"][0].click()
    at.run()
    assert not at.exception
    assert any("Not saved" in e.value for e in at.error)
    with store.open_db(db_path) as conn:
        assert store.list_price_observations(conn) == []


def test_speech_page_without_results_explains_how_to_create_them(db_path, monkeypatch, tmp_path):
    seeded(db_path, demo=False)
    monkeypatch.setattr(data, "EVAL_DIR", tmp_path / "none")
    at = run(SPEECH)
    assert not at.exception
    assert "run_asr_eval" in text_of(at)


def test_speech_page_shows_results_and_caveat(db_path, monkeypatch, tmp_path):
    seeded(db_path, demo=False)
    folder = tmp_path / "eval"
    folder.mkdir()
    result = {
        "model_id": "x/model", "created_utc": "2026-01-01T00:00:00+00:00",
        "sample": {"dtype": "bfloat16", "chunk_seconds": 30.0},
        "summary": {"overall": {"folded": {"wer": 0.5, "cer": 0.25, "n_clips": 1, "n_ref_words": 5}},
                    "real_time_factor": 0.2, "peak_rss_mb": 100.0},
        "clips": [{"dialect": "shewa", "gender": "f", "audio_seconds": 5.0, "wer": 0.5, "cer": 0.25,
                   "reference": "ሰላም", "hypothesis": "ሰላም"}],
        "data_attribution": "test",
    }
    (folder / "ok.json").write_text(json.dumps(result), encoding="utf-8")
    (folder / "broken.json").write_text("{not json", encoding="utf-8")
    (folder / "other.json").write_text(json.dumps({"hello": 1}), encoding="utf-8")
    monkeypatch.setattr(data, "EVAL_DIR", folder)
    at = run(SPEECH)
    assert not at.exception
    assert "not as the accuracy" in text_of(at)
    assert at.dataframe[0].value["WER"].iloc[0] == "50.0%"
    assert at.dataframe[0].value["Chunk (s)"].iloc[0] == "30"
    assert len(at.dataframe[0].value) == 1


def test_password_gate_blocks_until_correct(db_path, monkeypatch):
    seeded(db_path)
    monkeypatch.setenv("DASHBOARD_PASSWORD", "open-sesame")
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not at.exception
    assert len(at.metric) == 0 and len(at.sidebar.radio) == 0
    at.text_input[0].set_value("wrong").run()
    assert any("Wrong password" in e.value for e in at.error)
    assert len(at.metric) == 0
    at.text_input[0].set_value("open-sesame").run()
    assert len(at.metric) > 0


def test_password_check_is_exact():
    assert password_ok("anything", None)
    assert password_ok("abc", "abc")
    assert not password_ok("abd", "abc")
    assert not password_ok("", "abc")


def test_operator_user_is_reused(db_path):
    with store.open_db(db_path) as conn:
        a, b = data.operator_user(conn), data.operator_user(conn)
        assert a.id == b.id and a.role == "operator" and a.telegram_id is None


def test_price_label_boundaries():
    today = date(2026, 6, 30)
    assert data.price_label("2026-06-17", 14, today) == "Recent"
    assert data.price_label("2026-06-16", 14, today) == "Outdated"
    assert "future" in data.price_label("2026-07-01", 14, today)


def test_dashboard_password_is_secret(monkeypatch):
    from config import load_settings
    monkeypatch.setenv("DASHBOARD_PASSWORD", "hunter2-xyz")
    s = load_settings()
    assert "hunter2-xyz" in s.secrets()
    assert "hunter2-xyz" not in repr(s)
    assert "hunter2-xyz" not in str(s.describe())


def test_overview_shows_confirmation_rate_and_latest_listings(db_path):
    seeded(db_path)
    at = run()
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert labels["Confirmation rate"] == "n/a"
    assert "Latest confirmed listings" in text_of(at)
    assert len(at.table) == 1 and len(at.dataframe) == 0


def test_listings_search_narrows_the_table_and_reports_no_match(db_path):
    seeded(db_path)
    at = run(LISTINGS)
    total = len(at.dataframe[0].value)
    at.text_input[0].set_value("adama").run()
    assert not at.exception
    assert 0 < len(at.dataframe[0].value) < total
    assert all("Adama" in m for m in at.dataframe[0].value["Market"])
    at.text_input[0].set_value("no-such-thing").run()
    assert len(at.dataframe) == 0 and "No listings match" in text_of(at)


def test_prices_page_summarises_counts(db_path):
    seeded(db_path)
    at = run(PRICES)
    assert not at.exception
    labels = {m.label: m.value for m in at.metric}
    assert int(labels["Confirmed observations"]) == len(at.dataframe[0].value)
    assert int(labels["Waiting for confirmation"]) == 0


def test_sign_out_returns_to_the_password_screen(db_path, monkeypatch):
    seeded(db_path)
    monkeypatch.setenv("DASHBOARD_PASSWORD", "open-sesame")
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    at.text_input[0].set_value("open-sesame").run()
    assert len(at.metric) > 0
    next(b for b in at.sidebar.button if b.label.startswith("Sign out")).click().run()
    assert len(at.metric) == 0 and len(at.text_input) == 1


def test_chart_labels_are_friendly():
    from app.style import CHANNEL_NAMES, pretty

    assert pretty({"miniapp": 2, "telegram": 1, "odd_key": 3}, CHANNEL_NAMES) == {
        "Mini App": 2, "Telegram bot": 1, "Odd Key": 3}


def test_hosted_demo_database_is_filled_only_when_asked(db_path, monkeypatch):
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert "db.seed" in text_of(at)
    monkeypatch.setenv("DASHBOARD_SEED_DEMO", "1")
    at = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not at.exception
    assert int({m.label: m.value for m in at.metric}["Published listings"]) >= 1
    with store.open_db(db_path) as conn:
        assert store.list_crops(conn)
        assert conn.execute("SELECT COUNT(*) FROM listings WHERE is_demo = 0").fetchone()[0] == 0


def test_dashboard_has_its_own_slim_requirements():
    reqs = (Path(MAIN).parent / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "streamlit" in reqs and "pandas" in reqs
    for heavy in ("torch", "transformers", "aiogram", "librosa"):
        assert heavy not in reqs


def test_shared_streamlit_config_sets_no_server_address_or_port():
    import tomllib

    config = tomllib.loads((Path(MAIN).parents[1] / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    server = config.get("server", {})
    assert "port" not in server and "address" not in server  # a fixed port breaks Streamlit Cloud's health check


def test_dashboard_launcher_stays_on_this_computer_by_default(monkeypatch):
    from scripts import dashboard

    monkeypatch.delenv("DASHBOARD_HOST", raising=False)
    monkeypatch.delenv("DASHBOARD_PORT", raising=False)
    cmd = dashboard.build_command()
    assert cmd[cmd.index("--server.address") + 1] == "127.0.0.1"
    assert cmd[cmd.index("--server.port") + 1] == "8743"
    assert cmd[cmd.index("run") + 1].replace("\\", "/").endswith("app/main.py")


def test_open_dashboard_without_password_shows_a_warning(db_path):
    seeded(db_path)
    at = run()
    assert any("No DASHBOARD_PASSWORD" in w.value for w in at.warning)


def test_overview_cards_use_the_short_labels(db_path):
    seeded(db_path)
    labels = {m.label for m in run().metric}
    assert {"Waiting for review", "Confirmed", "Cancelled", "Confirmation rate"} <= labels
    assert "Waiting for the seller to review" not in labels


def test_sidebar_shows_the_signed_in_username(db_path, monkeypatch):
    seeded(db_path)
    monkeypatch.delenv("DASHBOARD_USERNAME", raising=False)
    at = run()
    assert any("Dashboard operator" in m.value and "Signed in as" in m.value for m in at.sidebar.markdown)
    monkeypatch.setenv("DASHBOARD_USERNAME", "Sami <b>x</b>")
    at = run()
    chip = next(m.value for m in at.sidebar.markdown if "Signed in as" in m.value)
    assert "Sami &lt;b&gt;x&lt;/b&gt;" in chip and "<b>x</b>" not in chip
    assert ">S<" in chip


def test_username_is_a_plain_label_not_a_secret(monkeypatch):
    from config import load_settings

    monkeypatch.setenv("DASHBOARD_USERNAME", "Sami")
    s = load_settings()
    assert s.dashboard_username == "Sami" and "Sami" not in s.secrets()
