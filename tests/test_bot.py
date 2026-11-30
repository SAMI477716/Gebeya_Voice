import pytest
from aiogram import Bot

from asr.transcribe import ASRError
from bot import texts
from bot.callbacks import DraftAction
from bot.main import build_dispatcher, prepare_database
from config import Settings
from db import seed, store
from services import listings
from services.runtime import Runtime
from tests.bot_harness import Chat, FakeSession
from tests.helpers import BOT_TOKEN, FakeTranscriber, wav_bytes

SELL_TEXT = "20 quintal maize in Adama"


class Env:
    def __init__(self, tmp_path, transcriber, allowed=frozenset(), public_url=None):
        self.settings = Settings(telegram_bot_token=BOT_TOKEN, database_path=tmp_path / "bot.db",
                                 demo_allowed_telegram_ids=allowed, miniapp_public_url=public_url)
        with store.open_db(self.settings.database_path) as conn:
            seed.seed_reference(conn)
            seed.seed_demo(conn)
        self.runtime = Runtime(self.settings, lambda: transcriber)
        self.session = FakeSession()
        self.bot = Bot(BOT_TOKEN, session=self.session)
        self.dp = build_dispatcher(self.runtime)

    def user(self, user_id=1, name="Abebe") -> Chat:
        return Chat(self.dp, self.bot, self.session, user_id, name)

    def listings(self, crop="maize", market="adama"):
        with self.runtime.db() as conn:
            crop_row, market_row = store.get_crop_by_key(conn, crop), store.get_market_by_key(conn, market)
            return store.search_listings(conn, crop_row.id, market_row.id)


def test_startup_loads_the_crop_photos_reference(tmp_path):
    runtime = Runtime(Settings(database_path=tmp_path / "fresh.db"))
    prepare_database(runtime)
    with runtime.db() as conn:
        keys = {crop.key for crop in store.list_crops(conn)}
    assert {"teff", "maize", "onion", "coffee", "beloke", "wheat", "berbere", "garlic", "lentils", "ginger"} <= keys
    with runtime.db() as conn:
        garlic = store.get_crop_by_key(conn, "garlic")
        beloke = store.get_crop_by_key(conn, "beloke")
        price = store.get_latest_price_observation(conn, garlic.id)
    assert price is not None and price.is_demo and price.unit == "kg"
    assert beloke is not None and beloke.name_am == "ቦሎቄ"
    with runtime.db() as conn:
        found = listings.discover(conn, "ቦሎቄ ሀዋሳ")
        suffixed = listings.discover(conn, "ቦሎቄን")
    assert found.status == "ok" and found.listings[0].is_demo and found.listings[0].crop_key == "beloke"
    assert suffixed.listings and suffixed.listings[0].crop_key == "beloke"


@pytest.fixture
def transcriber():
    return FakeTranscriber("20 quintal maize in Adama 3800 birr per quintal")


@pytest.fixture
def env(tmp_path, transcriber):
    return Env(tmp_path, transcriber)


def data_with(env: Env, action: str) -> str:
    return next(d for d in env.session.button_data() if d.startswith("d:" + action))


# --------------------------------------------------------------------------- menu


async def test_start_shows_welcome_and_menu(env):
    chat = env.user()
    await chat.say("/start")
    assert "ገበያ ድምፅ" in env.session.last_text() and "Nothing is saved until you confirm" in env.session.last_text()
    labels = [b.text for row in env.session.last_markup().keyboard for b in row]
    assert labels == [texts.BTN_SELL, texts.BTN_FIND, texts.BTN_PRICE, texts.BTN_MINE]
    assert labels[0] == "ምርት ለመሸጥ · Sell"
    assert env.session.last_markup().is_persistent is True
    assert env.session.last_markup().resize_keyboard is True


def test_old_sell_label_is_gone_from_user_facing_amharic():
    from bot.main import COMMANDS

    everything = " ".join([texts.BTN_SELL, texts.HELP.am, texts.NO_LISTINGS.am] + [c.description for c in COMMANDS])
    assert "ልሸጥ" not in everything
    assert "ምርት ለመሸጥ" in texts.HELP.am and "(በButton)" in texts.HELP.am
    assert next(c for c in COMMANDS if c.command == "sell").description == "Sell / ምርት ለመሸጥ"


async def test_configure_bot_sets_the_launch_menu_button_and_commands(tmp_path, transcriber):
    from aiogram.methods import SetChatMenuButton, SetMyCommands
    from bot.main import configure_bot

    env = Env(tmp_path, transcriber, public_url="https://example.trycloudflare.com")
    await configure_bot(env.bot, env.settings)
    button = env.session.sent(SetChatMenuButton)[0].menu_button
    assert button.text == "Launch the Gebeya Mini-app"
    assert button.web_app.url == "https://example.trycloudflare.com"
    assert len(env.session.sent(SetMyCommands)) == 2


async def test_plain_text_without_a_mode_points_to_the_menu_and_saves_nothing(env):
    chat = env.user()
    await chat.say(SELL_TEXT)
    assert texts.CHOOSE_ACTION.en in env.session.last_text()
    assert env.listings() == []
    with env.runtime.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 0


async def test_group_chats_are_ignored(env):
    await env.user().say_in_group("/start")
    assert env.session.sent() == []


async def test_cancel_clears_the_current_mode(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say("/cancel")
    await chat.say(SELL_TEXT)
    assert texts.CHOOSE_ACTION.en in env.session.last_text()


async def test_app_command_without_and_with_public_url(tmp_path, transcriber):
    plain = Env(tmp_path / "a", transcriber)
    await plain.user().say("/app")
    assert texts.NO_MINIAPP.en in plain.session.last_text()
    with_url = Env(tmp_path / "b", transcriber, public_url="https://example.trycloudflare.com")
    await with_url.user().say("/app")
    button = with_url.session.last_markup().inline_keyboard[0][0]
    assert button.web_app.url == "https://example.trycloudflare.com"


async def test_start_also_offers_the_mini_app_when_it_is_configured(tmp_path, transcriber):
    with_url = Env(tmp_path, transcriber, public_url="https://example.trycloudflare.com")
    await with_url.user().say("/start")
    button = with_url.session.last_markup().inline_keyboard[0][0]
    assert button.web_app.url == "https://example.trycloudflare.com"


async def test_start_without_a_mini_app_address_sends_only_the_welcome(env):
    await env.user().say("/start")
    assert len(env.session.sent()) == 1


def test_slash_command_menu_is_complete_and_has_an_amharic_version():
    from bot.main import COMMANDS, COMMANDS_AM

    names = [c.command for c in COMMANDS]
    assert names[0] == "start" and {"sell", "find", "price", "mylistings", "app", "help", "cancel"} <= set(names)
    assert [c.command for c in COMMANDS_AM] == names
    for command in COMMANDS + COMMANDS_AM:
        assert 3 <= len(command.description) <= 256
    assert all(any("\u1200" <= ch <= "\u137f" for ch in c.description) for c in COMMANDS_AM)


# --------------------------------------------------------------------------- selling (text)


async def test_sell_by_text_review_confirm_creates_the_listing(env):
    chat = env.user(1, "Abebe")
    await chat.say(texts.BTN_SELL)
    assert texts.HOW_TO_SELL.en in env.session.last_text()
    await chat.say(SELL_TEXT)
    review = env.session.last_text()
    assert "Nothing is saved until you confirm" in review and "Maize" in review and "20" in review
    assert env.listings() == []  # still just a draft
    assert any(d.startswith("d:confirm") for d in env.session.button_data())

    await chat.press(data_with(env, "confirm"))
    assert texts.SAVED.en in env.session.last_text()
    saved = env.listings()
    assert len(saved) == 1 and saved[0].quantity == 20 and saved[0].asking_price is None
    assert env.session.sent()[-1].reply_markup is not None


async def test_missing_required_detail_hides_confirm_and_names_what_is_needed(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say("I have some maize")
    assert not any(d.startswith("d:confirm") for d in env.session.button_data())
    text = env.session.last_text()
    assert texts.STILL_NEEDED.en in text and "Quantity" in text and "Market" in text


async def test_correcting_by_buttons_and_typing_then_confirming(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say("maize 20 quintal")  # no market stated
    await chat.press(next(d for d in env.session.button_data() if d.startswith("d:pick") and d.endswith(":market:")))
    options = env.session.button_data()
    assert any(o.endswith(":market:adama") for o in options)
    await chat.press(next(o for o in options if o.endswith(":market:adama")))
    assert any(d.startswith("d:confirm") for d in env.session.button_data())

    await chat.press(next(d for d in env.session.button_data() if d.startswith("d:pick") and ":asking_price:" in d))
    assert texts.TYPE_VALUE.en in env.session.last_text()
    await chat.say("3800")
    assert "3,800" in env.session.last_text() or "3800" in env.session.last_text()
    await chat.press(data_with(env, "confirm"))
    assert env.listings()[0].asking_price == 3800


async def test_bad_typed_value_keeps_asking_without_changing_the_draft(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    await chat.press(next(d for d in env.session.button_data() if d.startswith("d:pick") and ":quantity:" in d))
    await chat.say("lots")
    assert texts.FIX_VALUES.en in env.session.last_text()
    await chat.say("-4")
    assert texts.FIX_VALUES.en in env.session.last_text()
    await chat.say("25")
    assert "25" in env.session.last_text() and texts.FIX_VALUES.en not in env.session.last_text()


async def test_clear_button_removes_an_optional_price(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT + " 3800 birr")
    await chat.press(next(d for d in env.session.button_data() if d.startswith("d:pick") and ":asking_price:" in d))
    await chat.press(next(d for d in env.session.button_data() if d.startswith("d:clear")))
    await chat.press(data_with(env, "confirm"))
    assert env.listings()[0].asking_price is None


async def test_cancel_button_saves_nothing_and_old_buttons_stop_working(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    confirm, cancel = data_with(env, "confirm"), data_with(env, "cancel")
    await chat.press(cancel)
    assert texts.CANCELLED.en in env.session.last_text()
    env.session.clear()
    await chat.press(confirm)
    assert env.listings() == []
    answer = env.session.sent(__import__("aiogram.methods", fromlist=["AnswerCallbackQuery"]).AnswerCallbackQuery)[-1]
    assert answer.show_alert and texts.ALREADY_DONE.en in answer.text


async def test_double_confirm_creates_only_one_listing(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    confirm = data_with(env, "confirm")
    await chat.press(confirm)
    await chat.press(confirm)
    assert len(env.listings()) == 1


async def test_another_user_cannot_press_my_buttons(env):
    owner, intruder = env.user(1, "Owner"), env.user(2, "Intruder")
    await owner.say("/sell")
    await owner.say(SELL_TEXT)
    confirm = data_with(env, "confirm")
    await intruder.press(confirm)
    assert env.listings() == []
    await owner.press(confirm)
    assert len(env.listings()) == 1


async def test_user_text_is_never_interpreted_as_markup(env):
    chat = env.user(1, "<b>Bold</b>")
    await chat.say("/sell")
    await chat.say("<b>20</b> quintal maize Adama <script>alert(1)</script>")
    assert env.bot.default.parse_mode is None  # plain text: nothing the user types is parsed as markup


# --------------------------------------------------------------------------- demo allowlist


async def test_unlisted_users_can_browse_but_not_submit(tmp_path, transcriber):
    env = Env(tmp_path, transcriber, allowed=frozenset({1}))
    stranger = env.user(2, "Stranger")
    await stranger.say("/sell")
    await stranger.say(SELL_TEXT)
    assert texts.NOT_ALLOWED.en in env.session.last_text()
    await stranger.send_voice(wav_bytes(2.0))
    assert texts.NOT_ALLOWED.en in env.session.last_text()
    assert transcriber.calls == []  # no speech processing for a user who cannot submit
    await stranger.say("/find")
    await stranger.say("teff in Adama")
    assert "confirmed listing" in env.session.last_text()
    await env.user(1, "Allowed").say("/sell")
    allowed = env.user(1)
    await allowed.say(SELL_TEXT)
    assert "Please check" in env.session.last_text()


# --------------------------------------------------------------------------- voice


async def test_voice_note_becomes_a_reviewable_draft_with_the_transcript(env, transcriber):
    chat = env.user()
    await chat.send_voice(wav_bytes(2.5))
    review = env.session.last_text()
    assert "20 quintal maize in Adama 3800 birr per quintal" in review  # what was heard is shown
    assert texts.HEARD.en in review
    assert env.listings() == []
    await chat.press(data_with(env, "confirm"))
    saved = env.listings()[0]
    assert saved.source_type == "voice" and saved.asking_price == 3800
    from aiogram.methods import DeleteMessage
    assert env.session.sent(DeleteMessage)  # the "listening" status message is removed


async def test_voice_in_find_and_price_modes_answers_the_question(env, transcriber):
    chat = env.user()
    transcriber.text = "teff in Adama"
    await chat.say("/find")
    await chat.send_voice(wav_bytes(2.0))
    assert "teff in Adama" in env.session.texts()[-2] and "listing" in env.session.last_text()
    transcriber.text = "teff price in Adama"
    await chat.say("/price")
    await chat.send_voice(wav_bytes(2.0))
    assert "Latest recorded price" in env.session.last_text() and "DEMO" in env.session.last_text()


@pytest.mark.parametrize("kwargs", [{"duration": 400}, {"file_size": 50 * 1024 * 1024}])
async def test_too_long_or_too_big_voice_is_refused_without_downloading(env, transcriber, kwargs):
    from aiogram.methods import GetFile
    chat = env.user()
    await chat.send_voice(wav_bytes(1.0), **kwargs)
    assert texts.VOICE_TOO_LONG.en in env.session.last_text()
    assert not env.session.sent(GetFile) and transcriber.calls == []


async def test_unreadable_audio_gives_a_clear_message_and_creates_no_draft(env):
    chat = env.user()
    await chat.send_voice(b"this is not audio")
    assert "could not" in env.session.last_text().lower()
    with env.runtime.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 0


async def test_empty_transcript_and_model_failure_suggest_typing(tmp_path):
    silent = Env(tmp_path / "s", FakeTranscriber("  "))
    await silent.user().send_voice(wav_bytes(2.0))
    assert "could not make out" in silent.session.last_text()
    broken = Env(tmp_path / "b", FakeTranscriber(error=ASRError("/secret/model/path")))
    await broken.user().send_voice(wav_bytes(2.0))
    assert "type" in broken.session.last_text() and "/secret" not in broken.session.last_text()


async def test_voice_while_editing_asks_for_typed_value(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    await chat.press(next(d for d in env.session.button_data() if ":quantity:" in d and d.startswith("d:pick")))
    await chat.send_voice(wav_bytes(2.0))
    assert texts.TYPE_ONLY.en in env.session.last_text()


async def test_voice_is_rate_limited(env):
    chat = env.user()
    for _ in range(6):
        await chat.send_voice(wav_bytes(1.5))
    await chat.send_voice(wav_bytes(1.5))
    assert texts.TOO_FAST.en in env.session.last_text()


# --------------------------------------------------------------------------- browse


async def test_find_shows_listings_with_labelled_asking_price_and_demo_note(env):
    chat = env.user()
    await chat.say("/find")
    await chat.say("teff in Adama")
    text = env.session.last_text()
    assert "asking price" in text.lower() and "not a market price" in text and "DEMO" in text


async def test_find_with_no_match_says_so_honestly(env):
    chat = env.user()
    await chat.say("/find")
    await chat.say("coffee in Jimma")
    assert "does not mean the product is unavailable" in env.session.last_text()
    await chat.say("hello there")
    assert "could not recognise" in env.session.last_text()


async def test_prices_are_labelled_fresh_stale_unavailable(env):
    chat = env.user()
    await chat.say("/price")
    await chat.say("teff price in Adama")
    assert "Latest recorded price" in env.session.last_text() and "not a live market price" in env.session.last_text()
    await chat.say("onion price in Meki")
    assert "OUTDATED" in env.session.last_text()
    await chat.say("coffee price")
    assert "unavailable" in env.session.last_text().lower()


async def test_my_listings_and_withdraw_flow(env):
    chat = env.user(1)
    await chat.say(texts.BTN_MINE)
    assert texts.NO_LISTINGS.en in env.session.last_text()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    await chat.press(data_with(env, "confirm"))
    await chat.say(texts.BTN_MINE)
    withdraw = env.session.button_data()[0]
    assert withdraw.startswith("l:ask")
    await chat.press(withdraw)
    assert texts.WITHDRAW_ASK.en in env.session.last_text()
    await chat.press(next(d for d in env.session.button_data() if d.startswith("l:do")))
    assert texts.WITHDRAWN.en in env.session.last_text()
    assert [i for i in env.listings() if i.seller_display_name == "Abebe"] == []


async def test_menu_buttons_work_while_in_sell_mode_and_are_never_read_as_listings(env):
    chat = env.user()
    await chat.say("/sell")
    for button in (texts.BTN_MINE, texts.BTN_FIND, texts.BTN_PRICE, texts.BTN_SELL):
        await chat.say(button)
    with env.runtime.db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 0


async def test_nobody_else_can_withdraw_my_listing(env):
    owner, other = env.user(1, "Owner"), env.user(2, "Other")
    await owner.say("/sell")
    await owner.say(SELL_TEXT)
    await owner.press(data_with(env, "confirm"))
    listing_id = env.listings()[0].id
    await other.press(f"l:do:{listing_id}")
    assert len(env.listings()) == 1


# --------------------------------------------------------------------------- robustness


async def test_callback_data_stays_within_telegram_limit(env):
    chat = env.user()
    await chat.say("/sell")
    await chat.say(SELL_TEXT)
    pick = next(d for d in env.session.button_data() if d.startswith("d:pick") and ":crop:" in d)
    await chat.press(pick)
    for data in env.session.button_data():
        assert len(data.encode()) <= 64
    assert DraftAction.unpack(pick).field == "crop"


async def test_unexpected_errors_are_caught_politely(env, monkeypatch):
    chat = env.user()
    await chat.say("/sell")
    from services import drafts

    def boom(*args, **kwargs):
        raise RuntimeError("database exploded at /secret/path")

    monkeypatch.setattr(drafts, "create_draft", boom)
    await chat.say(SELL_TEXT)
    assert texts.SOMETHING_WRONG.en in env.session.last_text() and "/secret" not in env.session.last_text()


async def test_garbage_callbacks_and_other_message_types_do_not_crash(env):
    chat = env.user()
    await chat.press("d:confirm:notanumber")
    await chat.press("zzz")
    await chat.press("d:confirm:99999")
    await chat._feed(message=chat._message(sticker={"file_id": "s", "file_unique_id": "u", "type": "regular",
                                                    "width": 1, "height": 1, "is_animated": False, "is_video": False}))
    assert texts.CHOOSE_ACTION.en in env.session.last_text()
