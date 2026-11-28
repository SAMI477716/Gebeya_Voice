from datetime import date, timedelta

import pytest

from db import seed, store
from db.store import InvalidStateError
from services import drafts, listings, prices
from services.errors import PermissionDenied, ValidationError

TODAY = date(2026, 11, 28)


@pytest.fixture
def conn(tmp_path):
    connection = store.connect(tmp_path / "svc.db")
    store.init_db(connection)
    seed.seed_reference(connection)
    yield connection
    connection.close()


@pytest.fixture
def demo(conn):
    seed.seed_demo(conn, TODAY)
    return conn


@pytest.fixture
def farmer(conn):
    return drafts.get_submitter(conn, 7001, "Farmer One")


def field(review, name):
    return next(f for f in review.fields if f.name == name)


# ----------------------------------------------------------------------- listing workflow


def test_full_text_workflow_propose_review_confirm_discover(conn, farmer):
    review = drafts.create_draft(conn, farmer, "I have 20 quintals of maize for sale in Hawassa.")
    assert review.can_confirm and review.status == "pending_review"
    assert field(review, "crop").display_en == "Maize" and field(review, "market").display_am == "ሀዋሳ"
    assert field(review, "asking_price").value is None

    # A proposal is not a listing: buyers cannot find it yet.
    assert listings.discover(conn, "maize in Hawassa").status == listings.NO_MATCH

    listing = drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert listing.status == "published" and listing.asking_price is None
    assert listing.quantity == 20 and listing.unit == "quintal" and listing.source_type == "text"

    found = listings.discover(conn, "Where can I find maize in Hawassa?")
    assert found.status == listings.OK and [x.id for x in found.listings] == [listing.id]
    assert store.get_draft(conn, review.draft_id).status == "confirmed"
    with pytest.raises(InvalidStateError):
        drafts.confirm_draft(conn, review.draft_id, farmer.id)


def test_amharic_workflow_with_price(conn, farmer):
    review = drafts.create_draft(conn, farmer, "ነጭ ጤፍ 5 ኩንታል አዳማ ገበያ 9500 ብር")
    listing = drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert (listing.crop_key, listing.market_key, listing.asking_price) == ("teff", "adama", 9500)
    assert listings.discover(conn, "አዳማ ጤፍ").listings[0].id == listing.id


def test_voice_transcript_uses_same_path_and_records_source(conn, farmer):
    review = drafts.create_draft(conn, farmer, "ሃያ ኩንታል በቆሎ ሀዋሳ", channel="telegram",
                                 input_type="voice", audio_path="data/audio/x.wav")
    assert review.input_type == "voice" and review.can_confirm
    assert drafts.confirm_draft(conn, review.draft_id, farmer.id).source_type == "voice"


def test_missing_required_fields_block_confirmation(conn, farmer):
    review = drafts.create_draft(conn, farmer, "I want to sell maize")
    assert not review.can_confirm
    assert set(review.missing_required) == {"quantity", "unit", "market"}
    with pytest.raises(ValidationError) as err:
        drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert set(err.value.problems) == {"quantity", "unit", "market"}
    assert store.search_listings(conn) == []
    assert store.get_draft(conn, review.draft_id).status == "pending_review"


def test_corrections_fill_gaps_then_confirm(conn, farmer):
    review = drafts.create_draft(conn, farmer, "I want to sell maize")
    review = drafts.correct_draft(conn, review.draft_id, farmer.id,
                                  {"quantity": "ሃያ አምስት", "unit": "ኩንታል", "market": "Hawassa"})
    assert review.can_confirm and field(review, "quantity").value == 25
    assert field(review, "quantity").status == "user_provided"
    listing = drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert (listing.quantity, listing.unit, listing.market_key) == (25, "quintal", "hawassa")


def test_correcting_a_wrong_extraction(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    review = drafts.correct_draft(conn, review.draft_id, farmer.id,
                                  {"quantity": 25, "asking_price": "3,800"})
    listing = drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert listing.quantity == 25 and listing.asking_price == 3800


def test_invalid_correction_changes_nothing(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    with pytest.raises(ValidationError) as err:
        drafts.correct_draft(conn, review.draft_id, farmer.id,
                             {"quantity": 30, "crop": "dragonfruit", "unit": "tonne", "nope": 1})
    assert set(err.value.problems) == {"crop", "unit", "nope"}
    assert field(drafts.review_draft(conn, review.draft_id), "quantity").value == 20


@pytest.mark.parametrize("bad", ["0", "-5", "abc", True, float("inf")])
def test_quantity_correction_must_be_positive_number(conn, farmer, bad):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    with pytest.raises(ValidationError):
        drafts.correct_draft(conn, review.draft_id, farmer.id, {"quantity": bad})


def test_clearing_a_required_field_blocks_confirmation(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    review = drafts.correct_draft(conn, review.draft_id, farmer.id, {"market": ""})
    assert review.missing_required == ("market",)


def test_unclear_price_is_saved_as_unknown_not_guessed(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa 50 birr per kg")
    price = field(review, "asking_price")
    assert price.status == "uncertain" and price.value is None and price.note
    listing = drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert listing.asking_price is None


def test_ambiguous_extraction_is_shown_as_choices(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals teff and maize in Adama")
    crop = field(review, "crop")
    assert crop.value is None and len(crop.candidates) == 2 and "crop" in review.missing_required


def test_cancelled_draft_cannot_be_confirmed(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    assert drafts.cancel_draft(conn, review.draft_id, farmer.id).status == "cancelled"
    with pytest.raises(InvalidStateError):
        drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert store.search_listings(conn) == []


def test_user_cannot_touch_another_users_draft(conn, farmer):
    other = drafts.get_submitter(conn, 7002, "Other")
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa")
    for action in (
        lambda: drafts.confirm_draft(conn, review.draft_id, other.id),
        lambda: drafts.cancel_draft(conn, review.draft_id, other.id),
        lambda: drafts.correct_draft(conn, review.draft_id, other.id, {"quantity": 1}),
    ):
        with pytest.raises(PermissionDenied):
            action()
    assert store.search_listings(conn) == []


# ----------------------------------------------------------------------- input validation


@pytest.mark.parametrize("bad", ["", "   ", None, 123, "x" * 2001])
def test_bad_text_is_rejected(conn, farmer, bad):
    with pytest.raises(ValidationError):
        drafts.create_draft(conn, farmer, bad)


def test_control_characters_are_stripped(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals\x00 maize\x07 Hawassa")
    assert "\x00" not in review.transcript and review.can_confirm


def test_unknown_channel_rejected(conn, farmer):
    with pytest.raises(ValidationError):
        drafts.create_draft(conn, farmer, "20 quintals maize Hawassa", channel="sms")


def test_allowlist_limits_submitters(conn):
    allowed = frozenset({1, 2})
    assert drafts.get_submitter(conn, 1, "ok", allowed).telegram_id == 1
    with pytest.raises(PermissionDenied):
        drafts.get_submitter(conn, 3, "nope", allowed)
    assert drafts.get_submitter(conn, 3, "anyone").telegram_id == 3


def test_disabled_user_cannot_submit(conn):
    store.get_or_create_user(conn, 9, "Blocked", is_allowed=False)
    with pytest.raises(PermissionDenied):
        drafts.get_submitter(conn, 9)


# ----------------------------------------------------------------------- discovery


def test_no_match_says_not_recorded_not_nonexistent(demo):
    result = listings.discover(demo, "teff in Hawassa")
    assert result.status == listings.NO_MATCH and result.listings == ()
    assert "does not mean" in result.messages[0].en and "ዝርዝር የለም" in result.messages[0].am


def test_discovery_finds_demo_listing_and_labels_it(demo):
    result = listings.discover(demo, "maize in Shashamene")
    assert result.status == listings.OK and result.includes_demo
    summary = listings.format_listing(result.listings[0])
    assert "DEMO" in summary.en and "Asking price not stated" in summary.en


def test_asking_price_is_labelled_as_not_a_market_price(demo):
    teff = listings.discover(demo, "teff Adama").listings[0]
    assert "asking price" in listings.format_listing(teff).en.lower()
    assert "not a market price" in listings.format_listing(teff).en


def test_unrecognised_market_is_disclosed_not_silently_widened(demo):
    result = listings.discover(demo, "maize in Bahir Dar")
    assert result.market is None and result.status == listings.OK
    assert any("No market was recognised" in m.en for m in result.messages)


def test_question_without_crop_or_market(demo):
    assert listings.discover(demo, "hello there").status == listings.NOT_UNDERSTOOD


def test_ambiguous_question(demo):
    assert listings.discover(demo, "teff or maize in Adama").status == listings.AMBIGUOUS


def test_find_listings_by_key_and_unknown_key(demo):
    assert listings.find_listings(demo, "onion", "meki").status == listings.OK
    assert listings.find_listings(demo, "onion", "hawassa").status == listings.NO_MATCH
    assert listings.find_listings(demo, "nothing").status == listings.NOT_UNDERSTOOD


# ----------------------------------------------------------------------- prices


def test_fresh_price_has_source_date_unit_market_and_disclaimer(demo):
    result = prices.lookup_price_from_text(demo, "What is the latest teff price in Adama?", TODAY)
    assert result.status == prices.FRESH and result.age_days == 3
    text = result.message.en
    for expected in ("Teff", "9,400", "quintal", "Adama", "2026-11-25", "Demo data", "not a live"):
        assert expected in text
    assert "የቀጥታ የገበያ ዋጋ አይደለም" in result.message.am


def test_stale_price_is_labelled_outdated_not_current(demo):
    result = prices.lookup_price_from_text(demo, "onion price", TODAY)
    assert result.status == prices.STALE and result.age_days == 30
    assert "OUTDATED" in result.message.en and "2026-10-29" in result.message.en
    assert "not a live" not in result.message.en and "may not reflect" in result.message.en


def test_maize_price_lookup_without_market(demo):
    result = prices.lookup_price_from_text(demo, "ምን ያህል ነው የበቆሎ ዋጋ", TODAY)
    assert result.status == prices.FRESH and result.observation.market_key == "shashamene"


def test_stale_threshold_boundary(demo):
    just_fresh = prices.lookup_price(demo, "teff", "adama", TODAY + timedelta(days=10), 14)
    just_stale = prices.lookup_price(demo, "teff", "adama", TODAY + timedelta(days=11), 14)
    assert just_fresh.status == prices.FRESH and just_stale.status == prices.STALE


def test_no_observation_says_unavailable_and_never_invents(demo):
    result = prices.lookup_price(demo, "coffee", "jimma", TODAY)
    assert result.status == prices.UNAVAILABLE and result.observation is None
    assert "unavailable" in result.message.en and "ዋጋ አልተገኘም" in result.message.am
    assert prices.lookup_price(demo, "maize", "hawassa", TODAY).status == prices.UNAVAILABLE


def test_seller_asking_price_is_never_reported_as_market_price(conn, farmer):
    review = drafts.create_draft(conn, farmer, "20 quintals maize Hawassa 3800 birr")
    drafts.confirm_draft(conn, review.draft_id, farmer.id)
    assert prices.lookup_price(conn, "maize", "hawassa", TODAY).status == prices.UNAVAILABLE


def test_need_crop_and_ambiguous_questions(demo):
    assert prices.lookup_price_from_text(demo, "what is the price?", TODAY).status == prices.NEED_CROP
    assert prices.lookup_price_from_text(demo, "teff or maize price", TODAY).status == prices.AMBIGUOUS


def test_future_dated_observation_is_not_used(conn):
    crop, market = store.get_crop_by_key(conn, "maize"), store.get_market_by_key(conn, "adama")
    from db.models import NewPriceObservation
    store.add_price_observation(conn, NewPriceObservation(
        crop.id, market.id, 100, "quintal", "2030-01-01", "Test", "partner"), confirmed=True)
    assert prices.lookup_price(conn, "maize", "adama", TODAY).status == prices.UNAVAILABLE


# ----------------------------------------------------------------------- recording prices


@pytest.fixture
def enumerator(conn):
    return store.get_or_create_user(conn, 8001, "Enumerator", role="enumerator")


def test_price_recording_requires_review_before_it_is_visible(conn, enumerator):
    obs = prices.propose_price_observation(
        conn, enumerator.id, "maize", "Hawassa", 3900, "quintal", "2026-11-27", "Field visit", TODAY)
    assert obs.status == "pending_review" and obs.source_type == "enumerator"
    assert prices.lookup_price(conn, "maize", "hawassa", TODAY).status == prices.UNAVAILABLE
    prices.confirm_price_observation(conn, obs.id, enumerator.id)
    result = prices.lookup_price(conn, "maize", "hawassa", TODAY)
    assert result.status == prices.FRESH and result.observation.source_name == "Field visit"


def test_rejected_price_is_never_shown(conn, enumerator):
    obs = prices.propose_price_observation(
        conn, enumerator.id, "maize", "Hawassa", 3900, "quintal", "2026-11-27", "Field visit", TODAY)
    prices.reject_price_observation(conn, obs.id, enumerator.id)
    assert prices.lookup_price(conn, "maize", "hawassa", TODAY).status == prices.UNAVAILABLE


def test_sellers_cannot_record_or_confirm_market_prices(conn, farmer, enumerator):
    with pytest.raises(PermissionDenied):
        prices.propose_price_observation(
            conn, farmer.id, "maize", "Hawassa", 1, "quintal", "2026-11-27", "x", TODAY)
    obs = prices.propose_price_observation(
        conn, enumerator.id, "maize", "Hawassa", 3900, "quintal", "2026-11-27", "Field", TODAY)
    with pytest.raises(PermissionDenied):
        prices.confirm_price_observation(conn, obs.id, farmer.id)


@pytest.mark.parametrize("overrides,bad_field", [
    ({"crop_text": "dragonfruit"}, "crop"), ({"market_text": "Atlantis"}, "market"),
    ({"price": 0}, "price"), ({"price": -3}, "price"), ({"observed_on": "2026-12-25"}, "observed_on"),
    ({"observed_on": "yesterday"}, "observed_on"), ({"source_name": "  "}, "source_name"),
])
def test_invalid_price_proposals_are_rejected(conn, enumerator, overrides, bad_field):
    args = dict(crop_text="maize", market_text="Hawassa", price=3900, unit="quintal",
                observed_on="2026-11-27", source_name="Field", today=TODAY)
    args.update(overrides)
    with pytest.raises(ValidationError) as err:
        prices.propose_price_observation(conn, enumerator.id, **args)
    assert bad_field in err.value.problems


def test_review_own_draft_refuses_other_users(conn, farmer):
    other = drafts.get_submitter(conn, 7002, "Other")
    review = drafts.create_draft(conn, farmer, "20 quintal maize Adama")
    assert drafts.review_own_draft(conn, review.draft_id, farmer.id).draft_id == review.draft_id
    with pytest.raises(PermissionDenied):
        drafts.review_own_draft(conn, review.draft_id, other.id)
