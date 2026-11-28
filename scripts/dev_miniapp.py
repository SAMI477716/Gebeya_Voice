"""Preview the Mini App in an ordinary browser, without Telegram.

    python -m scripts.dev_miniapp              # real speech model for voice
    python -m scripts.dev_miniapp --fake-voice # canned transcript, no model needed

This uses a throwaway database, a made-up bot token and a made-up signed user, and listens on
127.0.0.1 only. It is a convenience for looking at the screens; it is NOT how the real bot
serves the Mini App (the real server never exposes sign-in data to the page).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import tempfile
import time
from pathlib import Path

from asr.transcribe import TranscriptionResult
from config import Settings, load_settings
from db import seed, store
from logging_config import setup_logging
from miniapp.auth import sign_init_data
from miniapp.server import start_server
from services.runtime import Runtime

PREVIEW_TOKEN = "000000:PREVIEW-ONLY-token-not-a-real-bot-xxxxxxxx"
CANNED = "20 quintal maize in Adama 3800 birr per quintal"


class CannedTranscriber:
    model_id = "preview/canned"

    def transcribe(self, chunks):
        seconds = sum(len(c.samples) for c in chunks) / 16000
        return TranscriptionResult(CANNED, (CANNED,), self.model_id, None, seconds, 0.1)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8750)
    parser.add_argument("--fake-voice", action="store_true", help="answer voice notes with a canned transcript")
    parser.add_argument("--no-submit", action="store_true", help="preview a user who may not submit listings")
    args = parser.parse_args()

    real = load_settings()
    setup_logging("INFO", real.secrets())
    db_path = Path(tempfile.mkdtemp(prefix="gebeya-preview-")) / "preview.db"
    user_id = 424242
    settings = Settings(
        telegram_bot_token=PREVIEW_TOKEN, hf_token=real.hf_token, database_path=db_path,
        asr_model_id=real.asr_model_id, asr_dtype=real.asr_dtype, miniapp_host="127.0.0.1",
        miniapp_port=args.port, demo_allowed_telegram_ids=frozenset({1}) if args.no_submit else frozenset(),
    )
    with store.open_db(db_path) as conn:
        seed.seed_reference(conn)
        seed.seed_demo(conn)
    factory = (lambda: CannedTranscriber()) if args.fake_voice else None
    init_data = sign_init_data({
        "auth_date": str(int(time.time())), "user": json.dumps({"id": user_id, "first_name": "Preview Farmer"}),
    }, PREVIEW_TOKEN)
    runner = await start_server(Runtime(settings, factory), dev_init_data=init_data)
    print(f"\nMini App preview: http://127.0.0.1:{args.port}/   (Ctrl+C to stop)")
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
