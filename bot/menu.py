"""Commands and menu buttons. Registered first so they work in every state."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from bot import texts
from bot.browse import my_listings
from bot.render import join, main_menu
from bot.states import Mode
from config import Settings


async def start(message: Message, state: FSMContext, settings: Settings) -> None:
    await state.clear()
    await message.answer(join(texts.WELCOME, texts.HELP), reply_markup=main_menu())
    if settings.miniapp_public_url:
        await open_app(message, settings)


async def help_(message: Message) -> None:
    await message.answer(texts.HELP.both(), reply_markup=main_menu())


async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.STOPPED.both(), reply_markup=main_menu())


async def open_app(message: Message, settings: Settings) -> None:
    if not settings.miniapp_public_url:
        await message.answer(texts.NO_MINIAPP.both())
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=texts.BTN_OPEN_APP, web_app=WebAppInfo(url=settings.miniapp_public_url))]])
    await message.answer(texts.OPEN_APP.both(), reply_markup=keyboard)


async def sell_mode(message: Message, state: FSMContext) -> None:
    await state.set_state(Mode.sell)
    await message.answer(texts.HOW_TO_SELL.both(), reply_markup=main_menu())


async def find_mode(message: Message, state: FSMContext) -> None:
    await state.set_state(Mode.find)
    await message.answer(texts.HOW_TO_FIND.both(), reply_markup=main_menu())


async def price_mode(message: Message, state: FSMContext) -> None:
    await state.set_state(Mode.price)
    await message.answer(texts.HOW_TO_PRICE.both(), reply_markup=main_menu())


def create_router() -> Router:
    router = Router(name="menu")
    router.message.filter(F.chat.type == "private")
    router.message.register(start, CommandStart())
    router.message.register(help_, Command("help"))
    router.message.register(cancel, Command("cancel"))
    router.message.register(open_app, Command("app"))
    router.message.register(my_listings, Command("mylistings"))
    router.message.register(my_listings, F.text == texts.BTN_MINE)
    for handler, command, button in ((sell_mode, "sell", texts.BTN_SELL), (find_mode, "find", texts.BTN_FIND),
                                     (price_mode, "price", texts.BTN_PRICE)):
        router.message.register(handler, Command(command))
        router.message.register(handler, F.text == button)
    return router
