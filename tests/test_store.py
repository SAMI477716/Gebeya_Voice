import sqlite3
from datetime import date, timedelta

import pytest

from db import seed, store
from db.models import NewListing, NewPriceObservation
from db.store import InvalidStateError, NotFoundError, StoreError


@pytest.fixture
def conn(tmp_path):
    connection = store.connect(tmp_path / "test.db")
    store.init_db(connection)
    seed.seed_reference(connection)
    yield connection
    connection.close()


@pytest.fixture
def ids(conn):
    seller = store.get_or_create_user(conn, 1001, "Test seller")
    return {
        "seller": seller.id,
        "maize": store.get_crop_by_key(conn, "maize").id,
        "teff": store.get_crop_by_key(conn, "teff").id,
        "adama": store.get_market_by_key(conn, "adama").id,
        "hawassa": store.get_market_by_key(conn, "hawassa").id,
    }


def new_listing(ids, **overrides):
    values = dict(seller_id=ids["seller"], crop_id=ids["maize"], quantity=20, unit="quintal",
                  market_id=ids["hawassa"], source_type="text")
    values.update(overrides)
    return NewListing(**values)


# ----------------------------------------------------------------------- setup


def test_init_is_idempotent_and_sets_version(conn):
    store.init_db(conn)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == store.SCHEMA_VERSION
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_unknown_schema_version_is_refused(tmp_path):
    connection = store.connect(tmp_path / "v.db")
    connection.execute("PRAGMA user_version = 99")
    with pytest.raises(StoreError):
        store.init_db(connection)


def test_open_db_creates_parent_folder(tmp_path):
    with store.open_db(tmp_path / "nested" / "dir" / "g.db") as c:
        assert c.execute("SELECT count(*) FROM users").fetchone()[0] == 0


# ----------------------------------------------------------------------- reference data


def test_reference_seed_is_idempotent(conn):
    before = (len(store.list_crops(conn)), len(store.list_markets(conn)))
    seed.seed_reference(conn)
    assert (len(store.list_crops(conn)), len(store.list_markets(conn))) == before


@pytest.mark.parametrize("text,key", [
    ("maize", "maize"), ("  MAIZE ", "maize"), ("በቆሎ", "maize"), ("ቢጫ በቆሎ", "maize"),
    ("ነጭ ጤፍ", "teff"), ("Red Onion", "onion"),
])
def test_find_crop_resolves_aliases(conn, text, key):
    assert store.find_crop(conn, text).key == key


@pytest.mark.parametrize("text,key", [
    ("አዳማ ገበያ", "adama"), ("Shashemene", "shashamene"), ("hawassa", "hawassa"),
    ("ሀዋሳ", "hawassa"), ("Awassa!", "hawassa"),
])
def test_find_market_resolves_aliases(conn, text, key):
    assert store.find_market(conn, text).key == key


def test_unknown_names_return_none_not_a_guess(conn):
    assert store.find_crop(conn, "dragonfruit") is None
    assert store.find_market(conn, "Atlantis") is None
    assert store.find_crop(conn, "") is None


# ----------------------------------------------------------------------- users


def test_get_or_create_user_reuses_telegram_id(conn):
    a = store.get_or_create_user(conn, 555, "A")
    b = store.get_or_create_user(conn, 555, "Different name")
    assert a.id == b.id and b.display_name == "A"


def test_users_without_telegram_id_are_distinct(conn):
    assert store.get_or_create_user(conn, None, "X").id != store.get_or_create_user(conn, None, "X").id


def test_invalid_role_rejected(conn):
    with pytest.raises(StoreError):
        store.get_or_create_user(conn, 1, role="admin")


# ----------------------------------------------------------------------- drafts


def test_draft_lifecycle(conn, ids):
    draft = store.create_draft(conn, ids["seller"], "telegram", "voice",
                               transcript="ሃያ ኩንታል በቆሎ", fields={"crop": "maize"})
    assert draft.status == "pending_review" and draft.fields == {"crop": "maize"}
    edited = store.update_draft(conn, draft.id, fields={"crop": "maize", "quantity": 25})
    assert edited.fields["quantity"] == 25 and edited.transcript == "ሃያ ኩንታል በቆሎ"
    assert store.cancel_draft(conn, draft.id).status == "cancelled"
    with pytest.raises(InvalidStateError):
        store.update_draft(conn, draft.id, fields={})


def test_draft_rejects_unknown_channel(conn, ids):
    with pytest.raises(StoreError):
        store.create_draft(conn, ids["seller"], "fax", "text")


def test_missing_draft(conn):
    with pytest.raises(NotFoundError):
        store.get_draft(conn, 12345)


# ----------------------------------------------------------------------- listings


def test_confirming_draft_creates_listing_and_closes_draft(conn, ids):
    draft = store.create_draft(conn, ids["seller"], "telegram", "text")
    listing = store.create_listing(conn, new_listing(ids), draft_id=draft.id)
    assert listing.status == "published" and listing.confirmed_at
    assert store.get_draft(conn, draft.id).status == "confirmed"


def test_draft_cannot_produce_two_listings(conn, ids):
    draft = store.create_draft(conn, ids["seller"], "telegram", "text")
    store.create_listing(conn, new_listing(ids), draft_id=draft.id)
    with pytest.raises(InvalidStateError):
        store.create_listing(conn, new_listing(ids), draft_id=draft.id)
    assert conn.execute("SELECT count(*) FROM listings").fetchone()[0] == 1


def test_cancelled_draft_cannot_be_confirmed(conn, ids):
    draft = store.create_draft(conn, ids["seller"], "telegram", "text")
    store.cancel_draft(conn, draft.id)
    with pytest.raises(InvalidStateError):
        store.create_listing(conn, new_listing(ids), draft_id=draft.id)
    assert conn.execute("SELECT count(*) FROM listings").fetchone()[0] == 0


def test_failed_listing_rolls_back_draft_confirmation(conn, ids):
    draft = store.create_draft(conn, ids["seller"], "telegram", "text")
    with pytest.raises(StoreError):
        store.create_listing(conn, new_listing(ids, quantity=-5), draft_id=draft.id)
    assert store.get_draft(conn, draft.id).status == "pending_review"


def test_missing_price_and_date_stay_null(conn, ids):
    listing = store.create_listing(conn, new_listing(ids))
    assert listing.asking_price is None and listing.listing_date is None and listing.notes is None


@pytest.mark.parametrize("overrides", [
    {"quantity": 0}, {"quantity": -1}, {"unit": "ton"}, {"asking_price": 0},
    {"asking_price": -10}, {"market_id": 99999}, {"crop_id": 99999}, {"source_type": "fax"},
])
def test_invalid_listing_values_rejected(conn, ids, overrides):
    with pytest.raises(StoreError):
        store.create_listing(conn, new_listing(ids, **overrides))


def test_withdraw_only_by_owner(conn, ids):
    listing = store.create_listing(conn, new_listing(ids))
    other = store.get_or_create_user(conn, 2002, "Other")
    with pytest.raises(NotFoundError):
        store.withdraw_listing(conn, listing.id, other.id)
    assert store.withdraw_listing(conn, listing.id, ids["seller"]).status == "withdrawn"


def test_buyer_view_does_not_expose_telegram_id(conn, ids):
    listing = store.create_listing(conn, new_listing(ids))
    assert not hasattr(listing, "telegram_id")
    assert "1001" not in repr(listing)


# ----------------------------------------------------------------------- search


def test_search_filters_by_crop_and_market(conn, ids):
    store.create_listing(conn, new_listing(ids))
    store.create_listing(conn, new_listing(ids, crop_id=ids["teff"], market_id=ids["adama"]))
    assert len(store.search_listings(conn)) == 2
    assert len(store.search_listings(conn, crop_id=ids["maize"])) == 1
    assert len(store.search_listings(conn, market_id=ids["adama"])) == 1
    hits = store.search_listings(conn, crop_id=ids["maize"], market_id=ids["hawassa"])
    assert [h.crop_key for h in hits] == ["maize"]


def test_search_no_match_returns_empty_list(conn, ids):
    store.create_listing(conn, new_listing(ids))
    assert store.search_listings(conn, crop_id=ids["teff"], market_id=ids["hawassa"]) == []


def test_search_excludes_withdrawn_but_my_listings_include_them(conn, ids):
    listing = store.create_listing(conn, new_listing(ids))
    store.withdraw_listing(conn, listing.id, ids["seller"])
    assert store.search_listings(conn) == []
    assert [x.status for x in store.list_listings_by_seller(conn, ids["seller"])] == ["withdrawn"]


def test_search_newest_first(conn, ids):
    first = store.create_listing(conn, new_listing(ids, quantity=1))
    second = store.create_listing(conn, new_listing(ids, quantity=2))
    assert [h.id for h in store.search_listings(conn)] == [second.id, first.id]


def test_search_never_returns_unconfirmed_drafts(conn, ids):
    store.create_draft(conn, ids["seller"], "telegram", "text", fields={"crop": "maize"})
    assert store.search_listings(conn) == []


# ----------------------------------------------------------------------- price observations


def obs(ids, **overrides):
    values = dict(crop_id=ids["maize"], market_id=ids["adama"], price=3800, unit="quintal",
                  observed_on="2026-11-20", source_name="Test source", source_type="enumerator")
    values.update(overrides)
    return NewPriceObservation(**values)


def test_pending_observation_is_not_returned_until_confirmed(conn, ids):
    pending = store.add_price_observation(conn, obs(ids))
    assert pending.status == "pending_review" and pending.confirmed_at is None
    assert store.get_latest_price_observation(conn, ids["maize"], ids["adama"]) is None
    confirmed = store.confirm_price_observation(conn, pending.id)
    assert confirmed.confirmed_at
    assert store.get_latest_price_observation(conn, ids["maize"], ids["adama"]).id == pending.id


def test_rejected_observation_is_never_returned(conn, ids):
    pending = store.add_price_observation(conn, obs(ids))
    store.reject_price_observation(conn, pending.id)
    assert store.get_latest_price_observation(conn, ids["maize"]) is None
    with pytest.raises(InvalidStateError):
        store.confirm_price_observation(conn, pending.id)


def test_latest_is_by_observation_date_not_insert_order(conn, ids):
    store.add_price_observation(conn, obs(ids, observed_on="2026-11-25", price=4000), confirmed=True)
    store.add_price_observation(conn, obs(ids, observed_on="2026-10-01", price=3000), confirmed=True)
    assert store.get_latest_price_observation(conn, ids["maize"], ids["adama"]).price == 4000


def test_old_observation_is_returned_with_its_date(conn, ids):
    store.add_price_observation(conn, obs(ids, observed_on="2024-10-12"), confirmed=True)
    latest = store.get_latest_price_observation(conn, ids["maize"], ids["adama"])
    assert latest.observed_on == "2024-10-12"


def test_no_observation_returns_none(conn, ids):
    assert store.get_latest_price_observation(conn, ids["teff"], ids["adama"]) is None


def test_listing_asking_price_is_never_a_market_price(conn, ids):
    store.create_listing(conn, new_listing(ids, asking_price=9999))
    assert store.get_latest_price_observation(conn, ids["maize"], ids["hawassa"]) is None


@pytest.mark.parametrize("overrides", [
    {"price": 0}, {"price": -1}, {"unit": "ton"}, {"source_name": "   "},
    {"source_type": "guess"}, {"observed_on": "12/11/2026"}, {"market_id": 99999},
])
def test_invalid_observation_rejected(conn, ids, overrides):
    with pytest.raises(StoreError):
        store.add_price_observation(conn, obs(ids, **overrides))


def test_database_itself_refuses_confirmed_without_timestamp(conn, ids):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO price_observations (crop_id, market_id, price, unit, observed_on, "
            "source_name, source_type, status, created_at) "
            "VALUES (?, ?, 1, 'kg', '2026-01-01', 's', 'partner', 'confirmed', 'now')",
            (ids["maize"], ids["adama"]),
        )


def test_database_itself_refuses_listing_without_confirmation_time(conn, ids):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO listings (seller_id, crop_id, quantity, unit, market_id, source_type, "
            "created_at) VALUES (?, ?, 1, 'kg', ?, 'text', 'now')",
            (ids["seller"], ids["maize"], ids["adama"]),
        )


# ----------------------------------------------------------------------- ASR runs


def test_asr_runs_roundtrip_and_validation(conn):
    store.add_asr_run(conn, "m1", "clip1", "ref", "hyp", 0.25, 0.1, runtime_s=1.5)
    store.add_asr_run(conn, "m2", "clip1", "ref", "hyp", 0.5, 0.2)
    assert len(store.list_asr_runs(conn)) == 2
    assert [r.model_id for r in store.list_asr_runs(conn, "m1")] == ["m1"]
    with pytest.raises(StoreError):
        store.add_asr_run(conn, "m1", "c", "r", "h", -0.1, 0.0)


# ----------------------------------------------------------------------- demo seed


def test_demo_seed_is_labelled_and_idempotent(conn):
    today = date(2026, 11, 28)
    assert seed.seed_demo(conn, today) is True
    assert seed.seed_demo(conn, today) is False
    listings = store.search_listings(conn)
    assert len(listings) == 3 and all(x.is_demo for x in listings)
    prices = store.list_price_observations(conn)
    assert len(prices) == 3
    assert all(p.is_demo and p.source_type == "demo_seed" and "Demo" in p.source_name for p in prices)


def test_demo_data_covers_fresh_stale_and_missing_prices(conn):
    today = date(2026, 11, 28)
    seed.seed_demo(conn, today)
    teff = store.get_latest_price_observation(conn, store.get_crop_by_key(conn, "teff").id)
    onion = store.get_latest_price_observation(conn, store.get_crop_by_key(conn, "onion").id)
    coffee = store.get_latest_price_observation(conn, store.get_crop_by_key(conn, "coffee").id)
    assert date.fromisoformat(teff.observed_on) >= today - timedelta(days=7)
    assert date.fromisoformat(onion.observed_on) <= today - timedelta(days=14)
    assert coffee is None


def test_demo_prices_do_not_leave_text_search_empty(conn):
    today = date(2026, 11, 28)
    seed.ensure_demo_prices(conn, today)
    assert seed.seed_demo(conn, today) is False
    added = seed.ensure_demo_listings(conn)
    assert added == len(seed.DEMO_LISTINGS)
    beloke = store.search_listings(conn, crop_id=store.get_crop_by_key(conn, "beloke").id)
    assert len(beloke) == 1 and beloke[0].is_demo and beloke[0].market_key == "hawassa"
    assert seed.ensure_demo_listings(conn) == 0


def test_ensure_listings_keeps_the_original_demo_rows(conn):
    seed.seed_demo(conn, date(2026, 11, 28))
    added = seed.ensure_demo_listings(conn)
    maize = store.search_listings(conn, crop_id=store.get_crop_by_key(conn, "maize").id)
    assert len(maize) == 1 and maize[0].asking_price is None
    assert added == len(seed.DEMO_LISTINGS) - 3


def test_demo_maize_listing_has_no_invented_price(conn):
    seed.seed_demo(conn)
    maize = store.search_listings(conn, crop_id=store.get_crop_by_key(conn, "maize").id)
    assert len(maize) == 1 and maize[0].asking_price is None
