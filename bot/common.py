"""Shared helpers for bot handlers."""

from __future__ import annotations

import logging

from aiogram.types import CallbackQuery, Message, User

from bot import texts
from bot.render import label
from db.store import StoreError
from services.errors import PermissionDenied, ServiceError, SubmissionNotAllowed, ValidationError
from services.runtime import RateLimited
from services.voice import VoiceError

logger = logging.getLogger(__name__)


def user_text(exc: Exception) -> str:
    """Friendly bilingual text for an expected failure."""
    if isinstance(exc, VoiceError):
        return exc.message.both()
    if isinstance(exc, RateLimited):
        return texts.TOO_FAST.both()
    if isinstance(exc, SubmissionNotAllowed):
        return texts.NOT_ALLOWED.both()
    if isinstance(exc, ValidationError):
        lines = [texts.FIX_VALUES.both()]
        for name, why in exc.problems.items():
            lines.append(f"- {label(name) if name in texts.FIELD_LABELS else name}: {why}")
        return "\n".join(lines)
    if isinstance(exc, (PermissionDenied, StoreError)):
        return texts.ALREADY_DONE.both()
    if isinstance(exc, ServiceError):
        return texts.SOMETHING_WRONG.both()
    raise exc


EXPECTED = (ServiceError, StoreError)


def sender(message: Message) -> User:
    assert message.from_user is not None  # private chat messages always have a sender
    return message.from_user


def accessible(callback: CallbackQuery) -> Message | None:
    return callback.message if isinstance(callback.message, Message) else None


async def alert(callback: CallbackQuery, text: str) -> None:
    """Show a pop-up (Telegram allows at most 200 characters)."""
    await callback.answer(text[:200], show_alert=True)
