import pytest

from asr.extract_fields import (
    EXTRACTED,
    MISSING,
    UNCERTAIN,
    extract_crop_and_market,
    extract_fields,
)
from asr.lexicon import parse_digit_token, parse_number_text
from db import seed, store
from textnorm import fold_homophones, normalize_name, tokenize


@pytest.fixture(scope="module")
def maps(tmp_path_factory):
    conn = store.connect(tmp_path_factory.mktemp("lex") / "lex.db")
    store.init_db(conn)
    seed.seed_reference(conn)
    result = store.crop_alias_map(conn), store.market_alias_map(conn)
    conn.close()
    return result


def run(text, maps):
    return extract_fields(text, *maps).fields


# ------------------------------------------------------------------ normalisation


def test_homophones_are_folded():
    assert fold_homophones("ሐ") == "ሀ" and fold_homophones("ሠ") == "ሰ"
    assert fold_homophones("ዐ") == "አ" and fold_homophones("ፀ") == "ጸ"
    assert normalize_name("ሠላሳ") == normalize_name("ሰላሳ")


def test_tokenize_keeps_number_separators_but_trims_punctuation():
    assert tokenize("Price: 9,500 birr, 2.5 kg.") == ["price", "9,500", "birr", "2.5", "kg"]
    assert tokenize("ነጭ ጤፍ፣ 5 ኩንታል።") == ["ነጭ", "ጤፍ", "5", "ኩንታል"]


# ------------------------------------------------------------------ numbers


@pytest.mark.parametrize("text,expected", [
    ("20", 20), ("9,500", 9500), ("2.5", 2.5),
    ("አንድ", 1), ("አምስት", 5), ("አስር", 10), ("አስራ አንድ", 11), ("አስራ አምስት", 15),
    ("ሃያ", 20), ("ሃያ አምስት", 25), ("ሰላሳ", 30), ("ሠላሳ", 30), ("ዘጠና ዘጠኝ", 99),
    ("መቶ", 100), ("መቶ ሃያ", 120), ("ሁለት መቶ", 200), ("ሁለት መቶ ሃምሳ", 250),
    ("ሺህ", 1000), ("ሁለት ሺህ", 2000), ("ዘጠኝ ሺህ አምስት መቶ", 9500),
    ("አምስት ሺህ", 5000),
])
def test_number_parsing(text, expected):
    assert parse_number_text(text) == expected


@pytest.mark.parametrize("text", ["አምስት ሰባት", "አስራ", "ሃያ ሃያ", "መቶ መቶ", "ሺህ ሺህ", "hello", "", "1,5"])
def test_invalid_numbers_are_rejected_not_guessed(text):
    assert parse_number_text(text) is None


def test_digit_token_parsing():
    assert parse_digit_token("12") == 12 and parse_digit_token("1,234,567") == 1234567
    assert parse_digit_token("12a") is None


# ------------------------------------------------------------------ full examples


def test_english_brief_example(maps):
    f = run("I have 20 quintals of maize for sale in Hawassa.", maps)
    assert (f["crop"].value, f["quantity"].value, f["unit"].value, f["market"].value) == (
        "maize", 20, "quintal", "hawassa")
    assert f["asking_price"].status == MISSING and f["listing_date"].status == MISSING
    assert all(f[n].status == EXTRACTED for n in ("crop", "quantity", "unit", "market"))


def test_amharic_prototype_example(maps):
    f = run("ነጭ ጤፍ 5 ኩንታል አዳማ ገበያ 9500 ብር", maps)
    assert f["crop"].value == "teff" and f["market"].value == "adama"
    assert (f["quantity"].value, f["unit"].value, f["asking_price"].value) == (5, "quintal", 9500)


def test_amharic_number_words(maps):
    f = run("ሃያ ኩንታል በቆሎ ሀዋሳ", maps)
    assert (f["crop"].value, f["quantity"].value, f["unit"].value, f["market"].value) == (
        "maize", 20, "quintal", "hawassa")


def test_amharic_price_in_words_and_attached_prefix(maps):
    f = run("አምስት ኩንታል ጤፍ በአዳማ ዘጠኝ ሺህ አምስት መቶ ብር", maps)
    assert f["market"].value == "adama" and f["quantity"].value == 5
    assert f["asking_price"].value == 9500


def test_homophone_spelling_variants_still_match(maps):
    assert run("ሐዋሳ በቆሎ 10 ኩንታል", maps)["market"].value == "hawassa"
    assert run("ሠላሳ ኩንታል ጤፍ አዳማ", maps)["quantity"].value == 30


def test_price_per_unit_same_as_listing_unit_is_accepted(maps):
    f = run("5 quintals teff Adama 9500 birr per quintal", maps)
    assert f["asking_price"].value == 9500 and f["asking_price"].status == EXTRACTED
    f = run("5 ኩንታል ጤፍ አዳማ 9500 ብር በኩንታል", maps)
    assert f["asking_price"].value == 9500 and f["quantity"].value == 5


def test_price_per_different_unit_is_flagged_not_converted(maps):
    f = run("20 quintals maize Hawassa 50 birr per kg", maps)
    price = f["asking_price"]
    assert price.status == UNCERTAIN and price.value is None and price.candidates == (50,)
    assert f["quantity"].value == 20 and f["unit"].value == "quintal"


# ------------------------------------------------------------------ never invent


def test_missing_everything_stays_missing(maps):
    f = run("hello, I want to sell something", maps)
    assert all(f[n].status == MISSING and f[n].value is None for n in f)


def test_price_not_invented_when_not_stated(maps):
    f = run("12 ኩንታል ቢጫ በቆሎ ሻሸመኔ", maps)
    assert f["asking_price"].value is None and f["asking_price"].status == MISSING
    assert f["listing_date"].value is None


def test_bare_number_is_not_assumed_to_be_a_quantity(maps):
    f = run("teff 5 Adama", maps)
    assert f["quantity"].value is None and f["quantity"].status == UNCERTAIN
    assert f["quantity"].candidates == (5,)
    assert f["unit"].status == MISSING


def test_quantity_not_confused_with_price(maps):
    f = run("teff Adama 9500 birr", maps)
    assert f["asking_price"].value == 9500
    assert f["quantity"].status == MISSING


def test_two_quantities_are_ambiguous(maps):
    f = run("20 quintals and 5 sacks of maize in Adama", maps)
    assert f["quantity"].status == UNCERTAIN and f["quantity"].value is None
    assert set(f["quantity"].candidates) == {20, 5}
    assert f["unit"].value is None and set(f["unit"].candidates) == {"quintal", "sack"}


def test_two_crops_are_ambiguous(maps):
    f = run("5 quintals teff and maize Adama", maps)
    assert f["crop"].status == UNCERTAIN and set(f["crop"].candidates) == {"teff", "maize"}


def test_two_markets_are_ambiguous(maps):
    f = run("5 quintals teff Adama Meki", maps)
    assert f["market"].status == UNCERTAIN and set(f["market"].candidates) == {"adama", "meki"}


def test_unreadable_number_words_are_flagged(maps):
    f = run("አምስት ሰባት ኩንታል ጤፍ አዳማ", maps)
    assert f["quantity"].value is None and f["quantity"].status == UNCERTAIN


def test_unknown_market_is_missing_not_guessed(maps):
    f = run("5 quintals teff in Bahir Dar", maps)
    assert f["market"].status == MISSING and f["market"].value is None


def test_explicit_iso_date_only(maps):
    assert run("5 quintals teff Adama 2026-11-20", maps)["listing_date"].value == "2026-11-20"
    bad = run("5 quintals teff Adama 2026-13-45", maps)["listing_date"]
    assert bad.status == UNCERTAIN and bad.value is None
    assert run("5 quintals teff Adama tomorrow", maps)["listing_date"].status == MISSING


def test_empty_text(maps):
    assert all(r.status == MISSING for r in run("", maps).values())


def test_accusative_suffix_is_not_part_of_the_name(maps):
    crop, market = extract_crop_and_market("ቦሎቄን ሀዋሳ", *maps)
    assert (crop.value, market.value) == ("beloke", "hawassa")
    crop, _ = extract_crop_and_market("የጤፍን ዋጋ", *maps)
    assert crop.value == "teff"


def test_crop_and_market_for_questions(maps):
    crop, market = extract_crop_and_market("Where can I find maize in Hawassa?", *maps)
    assert (crop.value, market.value) == ("maize", "hawassa")
    crop, market = extract_crop_and_market("ሀዋሳ ውስጥ በቆሎ የት ላገኝ እችላለሁ?", *maps)
    assert (crop.value, market.value) == ("maize", "hawassa")
    crop, market = extract_crop_and_market("what is the price of maize", *maps)
    assert crop.value == "maize" and market.status == MISSING
