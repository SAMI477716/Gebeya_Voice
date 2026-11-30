"""Shared runtime for the long-running frontends (Telegram bot and Mini App API).

One process owns the speech model, so loading it once serves both frontends. Speech
recognition is CPU heavy and blocking: it runs in a worker thread, one recording at a time,
so the event loop (and every other user's buttons) stays responsive.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from asr.transcribe import Transcriber, TranscriptionResult, get_transcriber
from config import Settings
from db import store
from db.models import User
from services import drafts, voice
from services.errors import ServiceError
from services.ratelimit import RateLimiter

logger = logging.getLogger(__name__)

VOICE_LIMIT_PER_MINUTE = 6


class RateLimited(ServiceError):
    """The user is sending requests too quickly."""


class Runtime:
    def __init__(self, settings: Settings, transcriber_factory: Callable[[], Transcriber] | None = None) -> None:
        self.settings = settings
        self._transcriber_factory = transcriber_factory or (
            lambda: get_transcriber(settings.asr_model_id, settings.hf_token, settings.asr_dtype))
        self._asr_lock = asyncio.Lock()
        self._voice_limiter = RateLimiter(VOICE_LIMIT_PER_MINUTE, 60.0)

    @contextmanager
    def db(self) -> Iterator[sqlite3.Connection]:
        """A short-lived connection; SQLite work here is quick, so it runs inline."""
        with store.open_db(self.settings.database_path) as conn:
            yield conn

    def submitter(self, conn: sqlite3.Connection, telegram_id: int, display_name: str | None) -> User:
        return drafts.get_submitter(conn, telegram_id, display_name, self.settings.demo_allowed_telegram_ids)

    async def transcribe(self, audio: bytes, telegram_id: int) -> TranscriptionResult:
        """Transcribe a recording off the event loop. Raises ``VoiceError`` or ``RateLimited``."""
        if not self._voice_limiter.allow(telegram_id):
            raise RateLimited("Too many voice messages. Please wait a minute and try again.")
        async with self._asr_lock:
            return await asyncio.to_thread(self._transcribe_blocking, audio)

    def _transcribe_blocking(self, audio: bytes) -> TranscriptionResult:
        url = self.settings.asr_remote_url
        if url:
            from services.remote_asr import transcribe_remote

            return transcribe_remote(audio, url, self.settings.asr_remote_token or "")
        return voice.transcribe_audio(audio, self._transcriber_factory())
