"""Finding products, price lookups and the seller's own listings."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot import texts
from bot.callbacks import ListingAction
from bot.common import EXPECTED, accessible, alert, sender, user_text
from bot.render import (
    listing_lines, main_menu, my_listing_keyboard, my_listing_text, withdraw_keyboard,
)
from bot.states import Mode
from db import store
from services import listings, prices
from services.runtime import Runtime

FIND_LIMIT = 5


async def answer_find(message: Message, rt: Runtime, question: str) -> None:
    with rt.db() as conn:
        result = listings.discover(conn, question, limit=FIND_LIMIT)
    parts = [m.both() for m in result.messages]
    if result.listings:
        parts.append(listing_lines(result.listings, FIND_LIMIT))
    await message.answer("\n\n".join(parts))


async def answer_price(message: Message, rt: Runtime, question: str) -> None:
    with rt.db() as conn:
        result = prices.lookup_price_from_text(
            conn, question, stale_after_days=rt.settings.price_stale_after_days)
    await message.answer(result.message.both())


async def find_text(message: Message, rt: Runtime) -> None:
    await answer_find(message, rt, message.text or "")


async def price_text(message: Message, rt: Runtime) -> None:
    await answer_price(message, rt, message.text or "")


async def my_listings(message: Message, rt: Runtime) -> None:
    user = sender(message)
    try:
        with rt.db() as conn:
            items = store.list_listings_by_seller(conn, rt.submitter(conn, user.id, user.full_name).id, limit=10)
    except EXPECTED as exc:
        await message.answer(user_text(exc))
        return
    if not items:
        await message.answer(texts.NO_LISTINGS.both(), reply_markup=main_menu())
        return
    await message.answer(texts.YOUR_LISTINGS.both(), reply_markup=main_menu())
    for item in items:
        await message.answer(my_listing_text(item), reply_markup=my_listing_keyboard(item))


async def ask_withdraw(callback: CallbackQuery, callback_data: ListingAction) -> None:
    message = accessible(callback)
    if message is not None:
        await message.answer(texts.WITHDRAW_ASK.both(), reply_markup=withdraw_keyboard(callback_data.listing_id))
    await callback.answer()


async def keep_listing(callback: CallbackQuery) -> None:
    message = accessible(callback)
    if message is not None:
        await message.edit_reply_markup(reply_markup=None)
    await callback.answer()


async def do_withdraw(callback: CallbackQuery, callback_data: ListingAction, rt: Runtime) -> None:
    user = callback.from_user
    try:
        with rt.db() as conn:
            store.withdraw_listing(conn, callback_data.listing_id, rt.submitter(conn, user.id, user.full_name).id)
    except EXPECTED as exc:
        await alert(callback, user_text(exc))
        return
    message = accessible(callback)
    if message is not None:
        await message.edit_reply_markup(reply_markup=None)
        await message.answer(texts.WITHDRAWN.both())
    await callback.answer()


def create_router() -> Router:
    router = Router(name="browse")
    router.message.filter(F.chat.type == "private")
    router.message.register(find_text, Mode.find, F.text)
    router.message.register(price_text, Mode.price, F.text)
    for handler, action in ((ask_withdraw, "ask"), (keep_listing, "keep"), (do_withdraw, "do")):
        router.callback_query.register(handler, ListingAction.filter(F.action == action))
    return router
