"""Speech service for the hosted bot.

Runs on the demo machine, where the BuzzASR model fits in memory. The Render service
posts each recording here and receives only the transcript. Audio is not written to disk.

    python -m scripts.asr_server

Set ASR_REMOTE_TOKEN in the environment (the same value as on Render). Listens on
127.0.0.1:8755. Expose it with a tunnel only; do not open the port on the public internet
without the token check, which is already required.
"""

from __future__ import annotations

import asyncio
import hmac
import logging

from aiohttp import web

from asr.transcribe import get_transcriber
from audio.preprocess import MAX_UPLOAD_BYTES
from config import load_settings
from logging_config import setup_logging
from services.voice import VoiceError, transcribe_audio

logger = logging.getLogger(__name__)

HOST = "127.0.0.1"
PORT = 8755


def _authorized(header: str, token: str) -> bool:
    expected = f"Bearer {token}"
    if len(header) != len(expected):
        return False
    return hmac.compare_digest(header, expected)


def create_app(transcriber, token: str) -> web.Application:
    app = web.Application(client_max_size=MAX_UPLOAD_BYTES + 64 * 1024)
    app["transcriber"] = transcriber
    app["token"] = token

    async def health(_request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "model": transcriber.model_id})

    async def transcribe(request: web.Request) -> web.Response:
        if not _authorized(request.headers.get("Authorization", ""), app["token"]):
            raise web.HTTPUnauthorized(text="unauthorized")
        audio = await request.read()
        try:
            result = await asyncio.to_thread(transcribe_audio, audio, app["transcriber"])
        except VoiceError as exc:
            return web.json_response({"en": exc.message.en, "am": exc.message.am}, status=422)
        return web.json_response({
            "text": result.text,
            "chunk_texts": list(result.chunk_texts),
            "model_id": result.model_id,
            "model_revision": result.model_revision,
            "audio_seconds": result.audio_seconds,
            "runtime_s": result.runtime_s,
            "device": result.device,
        })

    app.router.add_get("/health", health)
    app.router.add_post("/transcribe", transcribe)
    return app


def main() -> None:
    settings = load_settings()
    setup_logging(settings.log_level, settings.secrets())
    if not settings.asr_remote_token:
        raise SystemExit("ASR_REMOTE_TOKEN is not set. The speech service refuses to start without it.")
    transcriber = get_transcriber(settings.asr_model_id, settings.hf_token, settings.asr_dtype)
    logger.info("Loading speech model %s (%s). This can take a minute.", settings.asr_model_id, settings.asr_dtype)
    transcriber.load()
    logger.info("Speech model is ready.")
    web.run_app(create_app(transcriber, settings.asr_remote_token), host=HOST, port=PORT, access_log=None)


if __name__ == "__main__":
    main()
