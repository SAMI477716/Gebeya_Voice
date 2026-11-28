"""Verify Telegram Mini App ``initData`` (HMAC-SHA256 with a key derived from the bot token).

The browser sends the string Telegram gave the Mini App; this module proves it was signed by
Telegram for our bot, so the user ID inside can be trusted. Nothing else identifies a user.
See https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

MAX_INIT_DATA_LENGTH = 4096
MAX_AGE_SECONDS = 24 * 3600
CLOCK_SKEW_SECONDS = 60


class InitDataError(Exception):
    """The initData is missing, malformed, forged or too old. Detail is for logs only."""


@dataclass(frozen=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str | None
    username: str | None
    language_code: str | None

    @property
    def display_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part)[:100]


def _signature(init_pairs: dict[str, str], bot_token: str) -> str:
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(init_pairs.items()) if k != "hash")
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    return hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()


def verify_init_data(
    init_data: str, bot_token: str, now: float | None = None, max_age: int = MAX_AGE_SECONDS
) -> TelegramUser:
    """Return the signed-in user, or raise ``InitDataError``."""
    if not init_data or len(init_data) > MAX_INIT_DATA_LENGTH:
        raise InitDataError("missing or oversized initData")
    if not bot_token:
        raise InitDataError("bot token not configured")
    try:
        pairs_list = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InitDataError("malformed initData") from exc
    pairs = dict(pairs_list)
    if len(pairs) != len(pairs_list):
        raise InitDataError("duplicate fields")
    received = pairs.get("hash", "")
    if not hmac.compare_digest(received, _signature(pairs, bot_token)):
        raise InitDataError("bad signature")

    try:
        auth_date = int(pairs["auth_date"])
    except (KeyError, ValueError) as exc:
        raise InitDataError("missing auth_date") from exc
    current = time.time() if now is None else now
    if auth_date > current + CLOCK_SKEW_SECONDS or current - auth_date > max_age:
        raise InitDataError("expired initData")

    try:
        raw = json.loads(pairs["user"])
        user_id = raw["id"]
        first_name = raw.get("first_name") or ""
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise InitDataError("missing user") from exc
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        raise InitDataError("invalid user id")
    return TelegramUser(
        user_id, str(first_name), _optional_str(raw.get("last_name")),
        _optional_str(raw.get("username")), _optional_str(raw.get("language_code")),
    )


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def sign_init_data(fields: dict[str, str], bot_token: str) -> str:
    """Build a valid initData string. Used by tests and local tooling, never by the server."""
    from urllib.parse import urlencode

    return urlencode({**fields, "hash": _signature(fields, bot_token)})
