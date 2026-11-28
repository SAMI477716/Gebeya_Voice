"""Voice input: audio bytes -> transcript -> draft listing for review.

Shared by Telegram, the Mini App and Streamlit. Audio is processed in memory and is never
stored or sent to a third-party service; only the transcript is kept (in the draft). The
transcript is a machine guess, so the draft it produces is reviewed and confirmed by the
user exactly like a typed one.
"""

from __future__ import annotations

import logging
import sqlite3

from asr.transcribe import ASRError, Transcriber, TranscriptionResult
from audio.preprocess import MAX_UPLOAD_BYTES, AudioError, decode_audio, prepare_samples
from db.models import User
from services import drafts
from services.display import Message
from services.errors import ServiceError

logger = logging.getLogger(__name__)

NO_SPEECH = Message(
    "I could not make out any words. Please try again, speaking clearly and close to the phone.",
    "ምንም ቃል መለየት አልቻልኩም። እባክዎ ወደ ስልኩ ቀረብ ብለው በግልጽ ተናግረው እንደገና ይሞክሩ።",
)
TOO_LARGE = Message("That recording is too large.", "ይህ ቅጂ በጣም ትልቅ ነው።")
ASR_UNAVAILABLE = Message(
    "Voice recognition is not working right now. Please type your listing instead.",
    "የድምፅ ማወቂያ አሁን አይሰራም። እባክዎ በምትኩ ማስታወቂያዎን በጽሑፍ ይጻፉ።",
)
AUDIO_PROBLEMS = {
    "The recording is too short.": Message("The recording is too short.", "ቅጂው በጣም አጭር ነው።"),
    "The recording is silent.": Message(
        "I could not hear anything in the recording.", "በቅጂው ውስጥ ምንም ድምፅ አልተሰማም።"),
}


class VoiceError(ServiceError):
    """Voice input could not be used. ``message`` is safe to show in either language."""

    def __init__(self, message: Message) -> None:
        self.message = message
        super().__init__(message.en)


def transcribe_audio(audio: bytes, transcriber: Transcriber) -> TranscriptionResult:
    """Decode, chunk and transcribe a recording. Raises ``VoiceError`` for anything unusable."""
    if len(audio) > MAX_UPLOAD_BYTES:
        raise VoiceError(TOO_LARGE)
    try:
        prepared = prepare_samples(decode_audio(audio))
    except AudioError as exc:
        text = str(exc)
        raise VoiceError(AUDIO_PROBLEMS.get(text) or Message(
            text, "ቅጂው ሊነበብ አልቻለም። እባክዎ እንደገና ይቅረጹ ወይም በጽሑፍ ይጻፉ።")) from exc
    try:
        result = transcriber.transcribe(list(prepared.chunks))
    except ASRError as exc:
        logger.error("Speech recognition failed: %s", exc)
        raise VoiceError(ASR_UNAVAILABLE) from exc
    if not result.text.strip():
        raise VoiceError(NO_SPEECH)
    logger.info("Transcribed %.1f s of audio in %.1f s", result.audio_seconds, result.runtime_s)
    return result


def create_draft_from_voice(
    conn: sqlite3.Connection,
    user: User,
    audio: bytes,
    transcriber: Transcriber,
    channel: str = "telegram",
) -> tuple[drafts.DraftReview, TranscriptionResult]:
    """Transcribe a voice note and create a draft for the user to review and correct."""
    result = transcribe_audio(audio, transcriber)
    review = drafts.create_draft(conn, user, result.text, channel=channel, input_type="voice")
    return review, result
