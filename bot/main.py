"""Start the Telegram bot (long polling) together with the Mini App server."""

from __future__ import annotations

import argparse
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, ErrorEvent, MenuButtonWebApp, WebAppInfo

from bot import browse, fallback, menu, sell, texts, voice
from config import ConfigError, Settings, load_settings
from db import seed
from logging_config import setup_logging
from miniapp.server import start_server
from services.runtime import Runtime

logger = logging.getLogger(__name__)

MENU_BUTTON_TEXT = "Launch the Gebeya Mini-app"
COMMANDS = [
    BotCommand(command="start", description="Start / ጀምር"),
    BotCommand(command="sell", description="Sell / ምርት ለመሸጥ"),
    BotCommand(command="find", description="Find products / ምርት ፈልግ"),
    BotCommand(command="price", description="Prices / ዋጋ"),
    BotCommand(command="mylistings", description="My listings / የእኔ ዝርዝሮች"),
    BotCommand(command="app", description="Mini App / ሚኒ አፕ"),
    BotCommand(command="help", description="Help / እርዳታ"),
    BotCommand(command="cancel", description="Stop / አቁም"),
]


COMMANDS_AM = [
    BotCommand(command="start", description="ገበያ ድምፅን ጀምር"),
    BotCommand(command="sell", description="ምርትዎን በድምፅ ወይም በጽሑፍ ይመዝግቡ"),
    BotCommand(command="find", description="የተመዘገቡ ምርቶችን ይፈልጉ"),
    BotCommand(command="price", description="የተመዘገበ የገበያ ዋጋ ይመልከቱ"),
    BotCommand(command="mylistings", description="የእኔ ዝርዝሮች"),
    BotCommand(command="app", description="ሚኒ አፕን ይክፈቱ"),
    BotCommand(command="help", description="እርዳታ"),
    BotCommand(command="cancel", description="የሚያደርጉትን ያቁሙ"),
]


def build_dispatcher(runtime: Runtime) -> Dispatcher:
    """Routers are ordered: commands and menu buttons first, catch-all last."""
    dp = Dispatcher(rt=runtime, settings=runtime.settings)
    dp.include_routers(*(module.create_router() for module in (menu, sell, browse, voice, fallback)))

    @dp.errors()
    async def on_error(event: ErrorEvent) -> bool:
        logger.error("Unhandled error while handling an update", exc_info=event.exception)
        message = event.update.message or (event.update.callback_query.message if event.update.callback_query else None)
        if message is not None and hasattr(message, "answer"):
            try:
                await message.answer(texts.SOMETHING_WRONG.both())
            except TelegramAPIError:
                pass
        return True

    return dp


async def configure_bot(bot: Bot, settings: Settings) -> None:
    await bot.set_my_commands(COMMANDS)
    await bot.set_my_commands(COMMANDS_AM, language_code="am")
    if settings.miniapp_public_url:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
            text=MENU_BUTTON_TEXT, web_app=WebAppInfo(url=settings.miniapp_public_url)))


def prepare_database(runtime: Runtime) -> None:
    """Open the database and load the pilot crops and markets. Safe on every start."""
    with runtime.db() as conn:
        seed.seed_reference(conn)
        seed.ensure_demo_prices(conn)
        seed.ensure_demo_listings(conn)


async def run(settings: Settings, with_miniapp: bool = True) -> None:
    if not settings.telegram_bot_token:
        raise ConfigError("TELEGRAM_BOT_TOKEN is not set. Add it to your .env file (see .env.example).")
    runtime = Runtime(settings)
    prepare_database(runtime)
    bot = Bot(settings.telegram_bot_token)
    runner = await start_server(runtime) if with_miniapp else None
    try:
        await configure_bot(bot, settings)
        me = await bot.get_me()
        logger.info("Bot @%s is running (Mini App server: %s)", me.username, "on" if runner else "off")
        await build_dispatcher(runtime).start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        if runner:
            await runner.cleanup()
        await bot.session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Gebeya Voice Telegram bot")
    parser.add_argument("--no-miniapp", action="store_true", help="do not start the Mini App server")
    args = parser.parse_args()
    settings = load_settings()
    setup_logging(settings.log_level, settings.secrets())
    try:
        asyncio.run(run(settings, with_miniapp=not args.no_miniapp))
    except ConfigError as exc:
        raise SystemExit(str(exc)) from exc
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
