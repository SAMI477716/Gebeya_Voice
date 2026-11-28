"""Voice messages. What happens depends on the mode: sell (default), find or price."""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from audio.preprocess import MAX_DURATION_S, MAX_UPLOAD_BYTES
from bot import texts
from bot.browse import answer_find, answer_price
from bot.common import EXPECTED, sender, user_text
from bot.sell import send_new_draft
from bot.states import Edit, Mode
from services.runtime import Runtime

logger = logging.getLogger(__name__)


async def _download(bot: Bot, file_id: str) -> bytes:
    file = await bot.get_file(file_id)
    buffer = await bot.download_file(file.file_path) if file.file_path else None
    return buffer.read() if buffer else b""


async def on_voice(message: Message, state: FSMContext, rt: Runtime, bot: Bot) -> None:
    mode = await state.get_state()
    if mode == Edit.value.state:
        await message.answer(texts.TYPE_ONLY.both())
        return
    note = message.voice
    assert note is not None
    if note.duration > MAX_DURATION_S or (note.file_size or 0) > MAX_UPLOAD_BYTES:
        await message.answer(texts.VOICE_TOO_LONG.both())
        return
    user = sender(message)
    selling = mode in (None, Mode.sell.state)
    status = await message.answer(texts.LISTENING.both())
    try:
        if selling:  # fail fast for users who may not submit, before any speech processing
            with rt.db() as conn:
                rt.submitter(conn, user.id, user.full_name)
        try:
            audio = await _download(bot, note.file_id)
        except TelegramAPIError:
            logger.warning("Could not download a voice message")
            await message.answer(texts.VOICE_FAILED.both())
            return
        result = await rt.transcribe(audio, user.id)
        if selling:
            await send_new_draft(message, rt, result.text, input_type="voice")
            return
        await message.answer(f"{texts.HEARD.am} {texts.HEARD.en}\n\"{result.text}\"")
        if mode == Mode.find.state:
            await answer_find(message, rt, result.text)
        else:
            await answer_price(message, rt, result.text)
    except EXPECTED as exc:
        await message.answer(user_text(exc))
    finally:
        try:
            await status.delete()
        except TelegramAPIError:
            pass


def create_router() -> Router:
    router = Router(name="voice")
    router.message.filter(F.chat.type == "private")
    router.message.register(on_voice, F.voice)
    return router
