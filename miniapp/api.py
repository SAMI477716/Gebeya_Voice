"""JSON API for the Telegram Mini App. A thin layer over ``services/``: no business rules here.

Every endpoint except ``/api/health`` requires ``Authorization: tma <initData>``, verified
against the bot token. The user is always taken from the verified data, never from the body.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from aiohttp import web

from asr.extract_fields import FIELD_NAMES, REQUIRED_FIELDS
from audio.preprocess import MAX_UPLOAD_BYTES
from db import store
from db.models import UNITS
from db.store import InvalidStateError, NotFoundError, StoreError
from miniapp import serialize
from miniapp.auth import InitDataError, TelegramUser, verify_init_data
from services import drafts, listings, prices
from services.display import unit_am, unit_en
from services.errors import PermissionDenied, ServiceError, ValidationError
from services.runtime import RateLimited, Runtime
from services.voice import VoiceError

logger = logging.getLogger(__name__)

RUNTIME = web.AppKey("runtime", Runtime)
TG_USER = web.RequestKey("tg_user", TelegramUser)
DEV_INIT_DATA = web.AppKey("dev_init_data", str)  # set only by the local preview script
MAX_JSON_BYTES = 16 * 1024
PUBLIC_PATHS = {"/api/health"}
ALLOWED_CORRECTION_TYPES = (str, int, float, type(None))

routes = web.RouteTableDef()


def runtime(request: web.Request) -> Runtime:
    return request.app[RUNTIME]


def current_user(request: web.Request) -> TelegramUser:
    return request[TG_USER]


def error_response(status: int, code: str, en: str, am: str, **extra: Any) -> web.Response:
    return web.json_response({"error": {"code": code, "message": {"en": en, "am": am}, **extra}}, status=status)


# --------------------------------------------------------------------------- middleware


@web.middleware
async def errors_middleware(request: web.Request, handler):
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except InitDataError as exc:
        logger.info("Rejected Mini App request: %s", exc)
        return error_response(401, "unauthorized", "Please open this page from the Telegram bot.",
                              "እባክዎ ይህን ገጽ ከቴሌግራም ቦት ይክፈቱ።")
    except ValidationError as exc:
        return error_response(422, "invalid", "Some values need fixing.", "አንዳንድ ዋጋዎች መስተካከል አለባቸው።",
                              problems=exc.problems)
    except VoiceError as exc:
        return error_response(422, "voice", exc.message.en, exc.message.am)
    except RateLimited:
        return error_response(429, "rate_limited", "Too many requests. Please wait a minute.",
                              "ብዙ ጥያቄዎች ቀርበዋል። እባክዎ ትንሽ ይጠብቁ።")
    except PermissionDenied as exc:
        return error_response(403, "forbidden", str(exc), "ይህን ማድረግ አይፈቀድም።")
    except NotFoundError as exc:
        return error_response(404, "not_found", str(exc), "አልተገኘም።")
    except InvalidStateError as exc:
        return error_response(409, "conflict", str(exc), "ይህ ድርጊት አሁን አይቻልም።")
    except (StoreError, ServiceError) as exc:
        return error_response(400, "bad_request", str(exc), "ጥያቄው ትክክል አይደለም።")
    except Exception:  # noqa: BLE001 - never leak internals to the browser
        logger.exception("Unhandled error in %s %s", request.method, request.path)
        return error_response(500, "server_error", "Something went wrong. Please try again.",
                              "ችግር ተፈጥሯል። እባክዎ እንደገና ይሞክሩ።")


@web.middleware
async def auth_middleware(request: web.Request, handler):
    if request.path.startswith("/api/") and request.path not in PUBLIC_PATHS:
        header = request.headers.get("Authorization", "")
        scheme, _, init_data = header.partition(" ")
        if scheme.lower() != "tma":
            raise InitDataError("missing Authorization header")
        token = runtime(request).settings.telegram_bot_token or ""
        request[TG_USER] = verify_init_data(init_data.strip(), token)
    return await handler(request)


async def add_security_headers(request: web.Request, response: web.StreamResponse) -> None:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' https://telegram.org; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
            "media-src 'self' blob:; base-uri 'none'; form-action 'none'",
        )


# --------------------------------------------------------------------------- input helpers


async def read_json(request: web.Request) -> dict[str, Any]:
    if request.content_length is None or request.content_length > MAX_JSON_BYTES:
        raise ValidationError({"body": "Request body is missing or too large."})
    try:
        body = json.loads(await request.read())
    except ValueError as exc:
        raise ValidationError({"body": "Request body must be valid JSON."}) from exc
    if not isinstance(body, dict):
        raise ValidationError({"body": "Request body must be a JSON object."})
    return body


async def read_audio(request: web.Request) -> bytes:
    if request.content_length is None or request.content_length == 0:
        raise ValidationError({"audio": "No recording was sent."})
    if request.content_length > MAX_UPLOAD_BYTES:
        raise ValidationError({"audio": "That recording is too large."})
    return await request.read()


def draft_id_from(request: web.Request) -> int:
    try:
        return int(request.match_info["draft_id"])
    except ValueError as exc:
        raise NotFoundError("Draft not found.") from exc


def query_key(request: web.Request, name: str) -> str | None:
    value = request.query.get(name, "").strip()
    return value[:64] or None


# --------------------------------------------------------------------------- endpoints


@routes.get("/api/health")
async def health(request: web.Request) -> web.Response:
    body: dict[str, Any] = {"ok": True}
    if DEV_INIT_DATA in request.app:
        body["dev_init_data"] = request.app[DEV_INIT_DATA]
    return web.json_response(body)


@routes.get("/api/me")
async def me(request: web.Request) -> web.Response:
    user = current_user(request)
    allowed = runtime(request).settings.demo_allowed_telegram_ids
    return web.json_response({
        "display_name": user.display_name,
        "language_code": user.language_code,
        "can_submit": not allowed or user.id in allowed,
    })


@routes.get("/api/reference")
async def reference(request: web.Request) -> web.Response:
    with runtime(request).db() as conn:
        return web.json_response({
            "crops": [{"key": c.key, "en": c.name_en, "am": c.name_am} for c in store.list_crops(conn)],
            "markets": [{"key": m.key, "en": m.name_en, "am": m.name_am} for m in store.list_markets(conn)],
            "units": [{"key": u, "en": unit_en(u), "am": unit_am(u)} for u in UNITS],
            "fields": list(FIELD_NAMES),
            "required_fields": list(REQUIRED_FIELDS),
            "price_stale_after_days": runtime(request).settings.price_stale_after_days,
        })


@routes.post("/api/drafts")
async def create_text_draft(request: web.Request) -> web.Response:
    user, body = current_user(request), await read_json(request)
    rt = runtime(request)
    with rt.db() as conn:
        submitter = rt.submitter(conn, user.id, user.display_name)
        review = drafts.create_draft(conn, submitter, body.get("text"), channel="miniapp")
    return web.json_response({"review": serialize.review(review)}, status=201)


@routes.post("/api/drafts/voice")
async def create_voice_draft(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    with rt.db() as conn:  # check access before spending CPU on speech recognition
        rt.submitter(conn, user.id, user.display_name)
    audio = await read_audio(request)
    result = await rt.transcribe(audio, user.id)
    with rt.db() as conn:
        submitter = rt.submitter(conn, user.id, user.display_name)
        review = drafts.create_draft(conn, submitter, result.text, channel="miniapp", input_type="voice")
    return web.json_response({"review": serialize.review(review)}, status=201)


@routes.post("/api/transcribe")
async def transcribe_only(request: web.Request) -> web.Response:
    """Voice for search and price questions: returns the text so the user can see it first."""
    user, rt = current_user(request), runtime(request)
    audio = await read_audio(request)
    result = await rt.transcribe(audio, user.id)
    return web.json_response({"text": result.text})


def _own(rt: Runtime, conn, user: TelegramUser):
    return rt.submitter(conn, user.id, user.display_name)


@routes.get("/api/drafts/{draft_id}")
async def get_draft(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    with rt.db() as conn:
        review = drafts.review_own_draft(conn, draft_id_from(request), _own(rt, conn, user).id)
    return web.json_response({"review": serialize.review(review)})


@routes.patch("/api/drafts/{draft_id}")
async def correct_draft(request: web.Request) -> web.Response:
    user, rt, body = current_user(request), runtime(request), await read_json(request)
    corrections = body.get("corrections")
    if not isinstance(corrections, dict) or not all(
        isinstance(k, str) and isinstance(v, ALLOWED_CORRECTION_TYPES) and not isinstance(v, bool)
        for k, v in corrections.items()
    ):
        raise ValidationError({"corrections": "Send an object of field names and new values."})
    with rt.db() as conn:
        review = drafts.correct_draft(conn, draft_id_from(request), _own(rt, conn, user).id, corrections)
    return web.json_response({"review": serialize.review(review)})


@routes.post("/api/drafts/{draft_id}/confirm")
async def confirm_draft(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    with rt.db() as conn:
        item = drafts.confirm_draft(conn, draft_id_from(request), _own(rt, conn, user).id)
    return web.json_response({"listing": serialize.listing(item)}, status=201)


@routes.post("/api/drafts/{draft_id}/cancel")
async def cancel_draft(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    with rt.db() as conn:
        review = drafts.cancel_draft(conn, draft_id_from(request), _own(rt, conn, user).id)
    return web.json_response({"review": serialize.review(review)})


@routes.get("/api/listings")
async def search_listings(request: web.Request) -> web.Response:
    rt = runtime(request)
    question = query_key(request, "q")
    with rt.db() as conn:
        if question:
            result = listings.discover(conn, question)
        else:
            result = listings.find_listings(conn, query_key(request, "crop"), query_key(request, "market"))
    return web.json_response(serialize.discovery(result))


@routes.get("/api/listings/mine")
async def my_listings(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    with rt.db() as conn:
        items = store.list_listings_by_seller(conn, _own(rt, conn, user).id)
    return web.json_response({"listings": [serialize.listing(i) for i in items]})


@routes.post("/api/listings/{listing_id}/withdraw")
async def withdraw_listing(request: web.Request) -> web.Response:
    user, rt = current_user(request), runtime(request)
    try:
        listing_id = int(request.match_info["listing_id"])
    except ValueError as exc:
        raise NotFoundError("Listing not found.") from exc
    with rt.db() as conn:
        item = store.withdraw_listing(conn, listing_id, _own(rt, conn, user).id)
    return web.json_response({"listing": serialize.listing(item)})


@routes.get("/api/prices")
async def price_lookup(request: web.Request) -> web.Response:
    rt = runtime(request)
    question = query_key(request, "q")
    stale = rt.settings.price_stale_after_days
    with rt.db() as conn:
        if question:
            result = prices.lookup_price_from_text(conn, question, stale_after_days=stale)
        else:
            result = prices.lookup_price(conn, query_key(request, "crop"), query_key(request, "market"),
                                         stale_after_days=stale)
    return web.json_response(serialize.price(result))

