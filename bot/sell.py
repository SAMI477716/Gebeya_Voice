"""Selling: text or voice -> draft -> review -> correct -> confirm. Nothing is saved before Confirm."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import texts
from bot.callbacks import DraftAction
from bot.common import EXPECTED, accessible, alert, sender, user_text
from bot.render import (
    FREE_TEXT_FIELDS, free_text_keyboard, label, main_menu, options_keyboard, review_keyboard, review_text,
)
from bot.states import Edit, Mode
from db import store
from db.models import UNITS
from services import drafts, listings
from services.display import unit_am, unit_en
from services.runtime import Runtime


async def send_new_draft(message: Message, rt: Runtime, text: str, input_type: str = "text") -> None:
    user = sender(message)
    with rt.db() as conn:
        submitter = rt.submitter(conn, user.id, user.full_name)
        review = drafts.create_draft(conn, submitter, text, channel="telegram", input_type=input_type)
    await message.answer(review_text(review), reply_markup=review_keyboard(review))


async def sell_text(message: Message, rt: Runtime) -> None:
    try:
        await send_new_draft(message, rt, message.text or "")
    except EXPECTED as exc:
        await message.answer(user_text(exc))


def _options(rt: Runtime, field: str) -> list[tuple[str, str]]:
    if field == "unit":
        return [(u, f"{unit_am(u)} · {unit_en(u)}") for u in UNITS]
    with rt.db() as conn:
        items = store.list_crops(conn) if field == "crop" else store.list_markets(conn)
    return [(i.key, f"{i.name_am} · {i.name_en}") for i in items]


async def pick_field(callback: CallbackQuery, callback_data: DraftAction, state: FSMContext, rt: Runtime) -> None:
    message = accessible(callback)
    if message is None:
        await callback.answer()
        return
    field = callback_data.field
    if field in FREE_TEXT_FIELDS:
        await state.set_state(Edit.value)
        await state.update_data(draft_id=callback_data.draft_id, field=field)
        hint = "YYYY-MM-DD" if field == "listing_date" else ""
        await message.answer(f"{label(field)}\n{texts.TYPE_VALUE.both()} {hint}".strip(),
                             reply_markup=free_text_keyboard(callback_data.draft_id, field))
    elif field in ("crop", "market", "unit"):
        await message.answer(f"{label(field)}\n{texts.PICK_VALUE.both()}",
                             reply_markup=options_keyboard(callback_data.draft_id, field, _options(rt, field)))
    await callback.answer()


async def _apply(callback: CallbackQuery, rt: Runtime, state: FSMContext, draft_id: int, field: str, value) -> None:
    message = accessible(callback)
    user = callback.from_user
    try:
        with rt.db() as conn:
            submitter = rt.submitter(conn, user.id, user.full_name)
            review = drafts.correct_draft(conn, draft_id, submitter.id, {field: value})
    except EXPECTED as exc:
        await alert(callback, user_text(exc))
        return
    await state.set_state(Mode.sell)
    if message is not None:
        await message.answer(review_text(review), reply_markup=review_keyboard(review))
    await callback.answer()


async def set_value(callback: CallbackQuery, callback_data: DraftAction, state: FSMContext, rt: Runtime) -> None:
    await _apply(callback, rt, state, callback_data.draft_id, callback_data.field, callback_data.value)


async def clear_value(callback: CallbackQuery, callback_data: DraftAction, state: FSMContext, rt: Runtime) -> None:
    await _apply(callback, rt, state, callback_data.draft_id, callback_data.field, None)


async def typed_value(message: Message, state: FSMContext, rt: Runtime) -> None:
    data = await state.get_data()
    user = sender(message)
    try:
        with rt.db() as conn:
            submitter = rt.submitter(conn, user.id, user.full_name)
            review = drafts.correct_draft(conn, data["draft_id"], submitter.id, {data["field"]: message.text})
    except EXPECTED as exc:
        await message.answer(user_text(exc))
        return
    await state.set_state(Mode.sell)
    await message.answer(review_text(review), reply_markup=review_keyboard(review))


async def confirm(callback: CallbackQuery, callback_data: DraftAction, rt: Runtime) -> None:
    user = callback.from_user
    try:
        with rt.db() as conn:
            submitter = rt.submitter(conn, user.id, user.full_name)
            listing = drafts.confirm_draft(conn, callback_data.draft_id, submitter.id)
    except EXPECTED as exc:
        await alert(callback, user_text(exc))
        return
    message = accessible(callback)
    if message is not None:
        await message.edit_reply_markup(reply_markup=None)
        await message.answer(f"{texts.SAVED.both()}\n\n{listings.format_listing(listing).both()}",
                             reply_markup=main_menu())
    await callback.answer()


async def cancel(callback: CallbackQuery, callback_data: DraftAction, state: FSMContext, rt: Runtime) -> None:
    user = callback.from_user
    try:
        with rt.db() as conn:
            submitter = rt.submitter(conn, user.id, user.full_name)
            drafts.cancel_draft(conn, callback_data.draft_id, submitter.id)
    except EXPECTED as exc:
        await alert(callback, user_text(exc))
        return
    await state.set_state(Mode.sell)
    message = accessible(callback)
    if message is not None:
        await message.edit_reply_markup(reply_markup=None)
        await message.answer(texts.CANCELLED.both())
    await callback.answer()


def create_router() -> Router:
    router = Router(name="sell")
    router.message.filter(F.chat.type == "private")
    router.message.register(sell_text, Mode.sell, F.text)
    router.message.register(typed_value, Edit.value, F.text)
    for handler, action in ((pick_field, "pick"), (set_value, "set"), (clear_value, "clear"),
                            (confirm, "confirm"), (cancel, "cancel")):
        router.callback_query.register(handler, DraftAction.filter(F.action == action))
    return router
