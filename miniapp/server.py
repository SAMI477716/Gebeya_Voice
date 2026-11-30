"""Build and run the Mini App web server (JSON API plus the static page)."""

from __future__ import annotations

import logging
from pathlib import Path

from aiohttp import web

from audio.preprocess import MAX_UPLOAD_BYTES
from miniapp.api import DEV_INIT_DATA, RUNTIME, add_security_headers, auth_middleware, errors_middleware, routes
from services.runtime import Runtime

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Browsers refuse module scripts that are not served as JavaScript, and on Windows the system
# registry can map .js to text/plain (aiohttp reads it). Set the types explicitly instead.
STATIC_TYPES = {
    ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
    ".html": "text/html", ".svg": "image/svg+xml", ".json": "application/json",
}


async def set_static_types(request: web.Request, response: web.StreamResponse) -> None:
    if not isinstance(response, web.FileResponse):
        return
    content_type = STATIC_TYPES.get(Path(request.path).suffix.lower()) if request.path != "/" else "text/html"
    if content_type:
        charset = "; charset=utf-8" if content_type.startswith("text/") else ""
        response.headers["Content-Type"] = content_type + charset
        response.headers["Cache-Control"] = "no-cache"


async def index(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC_DIR / "index.html")


def create_app(runtime: Runtime, dev_init_data: str | None = None) -> web.Application:
    """``dev_init_data`` is only for the local preview script; the real bot never passes it."""
    app = web.Application(
        middlewares=[errors_middleware, auth_middleware],
        client_max_size=MAX_UPLOAD_BYTES + 64 * 1024,
    )
    app[RUNTIME] = runtime
    if dev_init_data:
        app[DEV_INIT_DATA] = dev_init_data
    app.on_response_prepare.append(add_security_headers)
    app.on_response_prepare.append(set_static_types)
    app.add_routes(routes)
    app.router.add_get("/", index)
    app.router.add_static("/static/", STATIC_DIR, follow_symlinks=False, show_index=False)
    return app


async def start_server(runtime: Runtime, dev_init_data: str | None = None) -> web.AppRunner:
    """Start serving and return the runner (call ``runner.cleanup()`` to stop)."""
    settings = runtime.settings
    runner = web.AppRunner(create_app(runtime, dev_init_data), access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, settings.miniapp_host, settings.miniapp_port)
    await site.start()
    logger.info("Mini App server listening on %s:%s", settings.miniapp_host, settings.miniapp_port)
    return runner
