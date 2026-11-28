"""Shared test helpers: synthetic audio, a fake speech model and signed Mini App requests."""

import io
import json
import time

import numpy as np
import soundfile as sf

from asr.transcribe import TranscriptionResult
from miniapp.auth import sign_init_data

SR = 16_000


def wav_bytes(seconds: float, amplitude: float = 0.3) -> bytes:
    t = np.arange(int(seconds * SR)) / SR
    samples = (amplitude * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    buffer = io.BytesIO()
    sf.write(buffer, samples, SR, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class FakeTranscriber:
    model_id = "fake/model"

    def __init__(self, text="", error=None):
        self.text, self.error, self.calls = text, error, []

    def transcribe(self, chunks):
        self.calls.append(chunks)
        if self.error:
            raise self.error
        return TranscriptionResult(self.text, (self.text,), self.model_id, None,
                                   chunks[-1].end_s, 0.1)


BOT_TOKEN = "123456:TEST-TOKEN-not-real"


def tma_header(user_id: int = 9001, name: str = "Test Farmer", token: str = BOT_TOKEN, auth_date: int | None = None) -> dict:
    data = sign_init_data({
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "user": json.dumps({"id": user_id, "first_name": name}),
    }, token)
    return {"Authorization": f"tma {data}"}
