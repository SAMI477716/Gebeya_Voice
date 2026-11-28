"""Run only the Mini App server: ``python -m miniapp`` (the bot is not started)."""

import asyncio

from config import load_settings
from logging_config import setup_logging
from miniapp.server import start_server
from services.runtime import Runtime


async def main() -> None:
    settings = load_settings()
    setup_logging(settings.log_level, settings.secrets())
    runner = await start_server(Runtime(settings))
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
