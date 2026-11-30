"""Send a recording to this project's own speech service and return the transcript.

Used when the bot runs on a host that cannot load the model (the Render $7 plan).
The audio is posted to ASR_REMOTE_URL, which is the speech service on the demo machine.
It is not sent to a commercial speech API, and this module does not write it to disk.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from asr.transcribe import TranscriptionResult
from audio.preprocess import MAX_UPLOAD_BYTES
from services.display import Message
from services.voice import ASR_UNAVAILABLE, TOO_LARGE, VoiceError

TIMEOUT_S = 180


def transcribe_remote(audio: bytes, url: str, token: str) -> TranscriptionResult:
    """Post the original recording. Raises ``VoiceError`` with a message safe to show."""
    if len(audio) > MAX_UPLOAD_BYTES:
        raise VoiceError(TOO_LARGE)
    request = urllib.request.Request(
        f"{url.rstrip('/')}/transcribe",
        data=audio,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        message = _error_message(exc)
        raise VoiceError(message) from exc
    except Exception as exc:  # noqa: BLE001 - the speech service being down is one outcome
        raise VoiceError(ASR_UNAVAILABLE) from exc
    text = str(payload.get("text") or "")
    if not text.strip():
        raise VoiceError(ASR_UNAVAILABLE)
    chunks = payload.get("chunk_texts") or (text,)
    return TranscriptionResult(
        text=text,
        chunk_texts=tuple(str(part) for part in chunks),
        model_id=str(payload.get("model_id") or ""),
        model_revision=payload.get("model_revision"),
        audio_seconds=float(payload.get("audio_seconds") or 0),
        runtime_s=float(payload.get("runtime_s") or 0),
        device=str(payload.get("device") or "remote"),
    )


def _error_message(exc: urllib.error.HTTPError) -> Message:
    try:
        payload = json.loads(exc.read().decode("utf-8"))
        english, amharic = payload.get("en"), payload.get("am")
        if english and amharic:
            return Message(str(english), str(amharic))
    except Exception:  # noqa: BLE001 - fall back to the generic message
        pass
    return ASR_UNAVAILABLE
