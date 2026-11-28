"""A fake Telegram session: records everything the bot sends and replays updates through the
real dispatcher, so handlers, filters, state and keyboards are all exercised."""

from __future__ import annotations

import time
from typing import Any

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery, DeleteMessage, EditMessageReplyMarkup, EditMessageText, GetFile, GetMe,
    SendChatAction, SendMessage, SetChatMenuButton, SetMyCommands,
)
from aiogram.types import File, Message, User

from tests.helpers import BOT_TOKEN

BOT_ID = int(BOT_TOKEN.split(":")[0])


class FakeSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[Any] = []
        self.audio_by_path: dict[str, bytes] = {}
        self._next_id = 1000

    async def close(self) -> None:
        return None

    def _bot_message(self, bot: Bot, chat_id: int, text: str | None) -> Message:
        self._next_id += 1
        return Message.model_validate({
            "message_id": self._next_id, "date": int(time.time()),
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": BOT_ID, "is_bot": True, "first_name": "Gebeya"},
            "text": text,
        }).as_(bot)

    async def make_request(self, bot: Bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, SendMessage):
            return self._bot_message(bot, int(method.chat_id), method.text)
        if isinstance(method, EditMessageText):
            return self._bot_message(bot, int(method.chat_id or 0), method.text)
        if isinstance(method, GetFile):
            return File(file_id=method.file_id, file_unique_id="u" + method.file_id, file_path=f"voice/{method.file_id}.oga")
        if isinstance(method, GetMe):
            return User(id=BOT_ID, is_bot=True, first_name="Gebeya", username="gebeya_test_bot")
        if isinstance(method, (AnswerCallbackQuery, DeleteMessage, EditMessageReplyMarkup, SendChatAction,
                               SetChatMenuButton, SetMyCommands)):
            return True
        raise AssertionError(f"Unexpected Telegram call: {type(method).__name__}")

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536, raise_for_status=True):
        for path, data in self.audio_by_path.items():
            if url.endswith(path):
                yield data
                return
        raise AssertionError(f"No audio registered for {url}")

    # -- inspection helpers -------------------------------------------------------------

    def sent(self, kind=SendMessage) -> list[Any]:
        return [c for c in self.calls if isinstance(c, kind)]

    def texts(self) -> list[str]:
        return [c.text for c in self.sent() if c.text]

    def last_text(self) -> str:
        return self.texts()[-1]

    def last_markup(self):
        return self.sent()[-1].reply_markup

    def button_data(self, call_index: int = -1) -> list[str]:
        markup = self.sent()[call_index].reply_markup
        rows = getattr(markup, "inline_keyboard", None) or []
        return [b.callback_data for row in rows for b in row if b.callback_data]

    def button_texts(self, call_index: int = -1) -> list[str]:
        markup = self.sent()[call_index].reply_markup
        rows = getattr(markup, "inline_keyboard", None) or []
        return [b.text for row in rows for b in row]

    def clear(self) -> None:
        self.calls.clear()


class Chat:
    """One simulated Telegram user talking to the bot."""

    def __init__(self, dp, bot: Bot, session: FakeSession, user_id: int, name: str = "Tester") -> None:
        self.dp, self.bot, self.session = dp, bot, session
        self.user_id, self.name = user_id, name
        self._update_id = 0

    def _from(self) -> dict:
        return {"id": self.user_id, "is_bot": False, "first_name": self.name}

    def _message(self, **fields) -> dict:
        self._update_id += 1
        return {
            "message_id": self._update_id, "date": int(time.time()),
            "chat": {"id": self.user_id, "type": "private"}, "from": self._from(), **fields,
        }

    async def _feed(self, **update) -> None:
        self._update_id += 1
        await self.dp.feed_raw_update(self.bot, {"update_id": self._update_id, **update})

    async def say(self, text: str) -> None:
        await self._feed(message=self._message(text=text))

    async def send_voice(self, audio: bytes, duration: int = 3, file_size: int | None = None) -> None:
        file_id = f"voice{self._update_id}"
        self.session.audio_by_path[f"{file_id}.oga"] = audio
        await self._feed(message=self._message(voice={
            "file_id": file_id, "file_unique_id": "u" + file_id, "duration": duration,
            "file_size": file_size if file_size is not None else len(audio), "mime_type": "audio/ogg"}))

    async def press(self, data: str) -> None:
        self._update_id += 1
        await self._feed(callback_query={
            "id": f"cb{self._update_id}", "from": self._from(), "chat_instance": "ci", "data": data,
            "message": {"message_id": 1, "date": int(time.time()), "chat": {"id": self.user_id, "type": "private"},
                        "from": {"id": BOT_ID, "is_bot": True, "first_name": "Gebeya"}, "text": "x"},
        })

    async def say_in_group(self, text: str) -> None:
        self._update_id += 1
        await self._feed(message={
            "message_id": self._update_id, "date": int(time.time()),
            "chat": {"id": -100123, "type": "supergroup", "title": "g"}, "from": self._from(), "text": text})
