"""Catch-all handlers. Registered last so every specific handler gets the first chance."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from bot import texts
from bot.render import main_menu


async def anything_else(message: Message) -> None:
    await message.answer(texts.CHOOSE_ACTION.both(), reply_markup=main_menu())


def create_router() -> Router:
    router = Router(name="fallback")
    router.message.filter(F.chat.type == "private")
    router.message.register(anything_else)
    return router
