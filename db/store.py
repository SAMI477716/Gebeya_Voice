"""SQLite data access for Gebeya Voice.

Every function takes an open ``sqlite3.Connection`` (see ``open_db``). Functions that
write use ``with conn:`` so each call is one atomic transaction. This module stores
and retrieves data; business rules (extraction, validation, wording) live in services/.

Logging never includes user text, transcripts or Telegram IDs.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from db.models import (
    CHANNELS,
    INPUT_TYPES,
    UNITS,
    USER_ROLES,
    AliasSet,
    AsrRun,
    Crop,
    Draft,
    ListingView,
    Market,
    NewListing,
    NewPriceObservation,
    PriceObservationView,
    User,
)
from textnorm import normalize_name

logger = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


class StoreError(Exception):
    """A database operation failed. The message is safe to show to users."""


class NotFoundError(StoreError):
    """The requested record does not exist."""


class InvalidStateError(StoreError):
    """The record is not in a state that allows the requested change."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")



# --------------------------------------------------------------------------- connection


def connect(path: Path | str) -> sqlite3.Connection:
    """Open a connection with foreign keys on and safe defaults for two processes."""
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    try:
        conn = sqlite3.connect(str(path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        if str(path) != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL")
    except sqlite3.Error as exc:
        logger.error("Could not open database: %s", exc)
        raise StoreError("The database could not be opened.") from exc
    return conn


@contextmanager
def open_db(path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open, initialise (if new) and always close a connection."""
    conn = connect(path)
    try:
        init_db(conn)
        yield conn
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    """Create the schema on a new database; do nothing if it is already current."""
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return
    if version != 0:
        raise StoreError(f"Unsupported database schema version {version}.")
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    except (sqlite3.Error, OSError) as exc:
        logger.error("Schema creation failed: %s", exc)
        raise StoreError("The database could not be initialised.") from exc
    logger.info("Database schema version %d created", SCHEMA_VERSION)


def _integrity(exc: sqlite3.IntegrityError, what: str) -> StoreError:
    logger.warning("Integrity error while saving %s: %s", what, exc)
    return StoreError(f"The {what} could not be saved because some values are not valid.")


# --------------------------------------------------------------------------- crops and markets


def _upsert_named(conn: sqlite3.Connection, table: str, alias_table: str, fk: str, item: AliasSet) -> int:
    """Insert or update a crop/market and its aliases. Table names are internal constants."""
    with conn:
        conn.execute(
            f"INSERT INTO {table} (key, name_en, name_am) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET name_en = excluded.name_en, name_am = excluded.name_am",
            (item.key, item.name_en, item.name_am),
        )
        row_id = conn.execute(f"SELECT id FROM {table} WHERE key = ?", (item.key,)).fetchone()["id"]
        names = {item.key, item.name_en, item.name_am, *item.aliases}
        for name in names:
            norm = normalize_name(name)
            if norm:
                conn.execute(
                    f"INSERT OR IGNORE INTO {alias_table} ({fk}, alias_norm) VALUES (?, ?)",
                    (row_id, norm),
                )
    return row_id


def upsert_crop(conn: sqlite3.Connection, item: AliasSet) -> int:
    return _upsert_named(conn, "crops", "crop_aliases", "crop_id", item)


def upsert_market(conn: sqlite3.Connection, item: AliasSet) -> int:
    return _upsert_named(conn, "markets", "market_aliases", "market_id", item)


def _crop(row: sqlite3.Row | None) -> Crop | None:
    return Crop(row["id"], row["key"], row["name_en"], row["name_am"]) if row else None


def _market(row: sqlite3.Row | None) -> Market | None:
    return Market(row["id"], row["key"], row["name_en"], row["name_am"]) if row else None


def get_crop_by_key(conn: sqlite3.Connection, key: str) -> Crop | None:
    return _crop(conn.execute("SELECT * FROM crops WHERE key = ?", (key,)).fetchone())


def get_market_by_key(conn: sqlite3.Connection, key: str) -> Market | None:
    return _market(conn.execute("SELECT * FROM markets WHERE key = ?", (key,)).fetchone())


def find_crop(conn: sqlite3.Connection, text: str) -> Crop | None:
    """Exact alias match (after normalisation). Returns None if unknown; never guesses."""
    row = conn.execute(
        "SELECT c.* FROM crops c JOIN crop_aliases a ON a.crop_id = c.id WHERE a.alias_norm = ?",
        (normalize_name(text),),
    ).fetchone()
    return _crop(row)


def find_market(conn: sqlite3.Connection, text: str) -> Market | None:
    row = conn.execute(
        "SELECT m.* FROM markets m JOIN market_aliases a ON a.market_id = m.id WHERE a.alias_norm = ?",
        (normalize_name(text),),
    ).fetchone()
    return _market(row)


def crop_alias_map(conn: sqlite3.Connection) -> dict[str, str]:
    """Normalised alias -> crop key, for the extractor."""
    rows = conn.execute(
        "SELECT a.alias_norm, c.key FROM crop_aliases a JOIN crops c ON c.id = a.crop_id"
    )
    return {r[0]: r[1] for r in rows}


def market_alias_map(conn: sqlite3.Connection) -> dict[str, str]:
    """Normalised alias -> market key, for the extractor."""
    rows = conn.execute(
        "SELECT a.alias_norm, m.key FROM market_aliases a JOIN markets m ON m.id = a.market_id"
    )
    return {r[0]: r[1] for r in rows}


def list_crops(conn: sqlite3.Connection) -> list[Crop]:
    return [_crop(r) for r in conn.execute("SELECT * FROM crops ORDER BY name_en")]  # type: ignore[misc]


def list_markets(conn: sqlite3.Connection) -> list[Market]:
    return [_market(r) for r in conn.execute("SELECT * FROM markets ORDER BY name_en")]  # type: ignore[misc]


# --------------------------------------------------------------------------- users


def _user(row: sqlite3.Row) -> User:
    return User(row["id"], row["telegram_id"], row["display_name"], row["role"],
                bool(row["is_allowed"]), row["created_at"])


def get_or_create_user(
    conn: sqlite3.Connection,
    telegram_id: int | None,
    display_name: str | None = None,
    role: str = "seller",
    is_allowed: bool = True,
) -> User:
    """Return the user for a Telegram ID, creating them on first contact.

    ``telegram_id=None`` always creates a new user (used for demo and dashboard users).
    """
    if role not in USER_ROLES:
        raise StoreError("Unknown user role.")
    if telegram_id is not None:
        row = conn.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)).fetchone()
        if row:
            return _user(row)
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO users (telegram_id, display_name, role, is_allowed, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (telegram_id, display_name, role, int(is_allowed), utc_now()),
            )
    except sqlite3.IntegrityError as exc:
        raise _integrity(exc, "user") from exc
    return get_user(conn, cur.lastrowid)  # type: ignore[arg-type]


def get_user(conn: sqlite3.Connection, user_id: int) -> User:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise NotFoundError("User not found.")
    return _user(row)


# --------------------------------------------------------------------------- drafts


def _draft(row: sqlite3.Row) -> Draft:
    return Draft(
        id=row["id"], user_id=row["user_id"], channel=row["channel"], input_type=row["input_type"],
        transcript=row["transcript"], audio_path=row["audio_path"],
        fields=json.loads(row["fields_json"]), status=row["status"],
        created_at=row["created_at"], updated_at=row["updated_at"],
    )


def create_draft(
    conn: sqlite3.Connection,
    user_id: int,
    channel: str,
    input_type: str,
    transcript: str | None = None,
    audio_path: str | None = None,
    fields: dict[str, Any] | None = None,
) -> Draft:
    if channel not in CHANNELS or input_type not in INPUT_TYPES:
        raise StoreError("Unknown channel or input type.")
    now = utc_now()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO drafts (user_id, channel, input_type, transcript, audio_path, "
                "fields_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, channel, input_type, transcript, audio_path,
                 json.dumps(fields or {}, ensure_ascii=False), now, now),
            )
    except sqlite3.IntegrityError as exc:
        raise _integrity(exc, "draft") from exc
    return get_draft(conn, cur.lastrowid)  # type: ignore[arg-type]


def get_draft(conn: sqlite3.Connection, draft_id: int) -> Draft:
    row = conn.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    if not row:
        raise NotFoundError("Draft not found.")
    return _draft(row)


def update_draft(
    conn: sqlite3.Connection,
    draft_id: int,
    *,
    transcript: str | None = None,
    fields: dict[str, Any] | None = None,
) -> Draft:
    """Edit a draft that is still awaiting review (transcript and/or fields)."""
    draft = get_draft(conn, draft_id)
    if draft.status != "pending_review":
        raise InvalidStateError("This draft is no longer open for editing.")
    with conn:
        conn.execute(
            "UPDATE drafts SET transcript = ?, fields_json = ?, updated_at = ? WHERE id = ?",
            (
                draft.transcript if transcript is None else transcript,
                json.dumps(draft.fields if fields is None else fields, ensure_ascii=False),
                utc_now(),
                draft_id,
            ),
        )
    return get_draft(conn, draft_id)


def cancel_draft(conn: sqlite3.Connection, draft_id: int) -> Draft:
    draft = get_draft(conn, draft_id)
    if draft.status != "pending_review":
        raise InvalidStateError("This draft is no longer open.")
    with conn:
        conn.execute(
            "UPDATE drafts SET status = 'cancelled', updated_at = ? WHERE id = ?",
            (utc_now(), draft_id),
        )
    return get_draft(conn, draft_id)


def list_drafts(conn: sqlite3.Connection, status: str | None = None, limit: int = 50) -> list[Draft]:
    sql, params = "SELECT * FROM drafts", []  # type: ignore[var-annotated]
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    params.append(limit)
    return [_draft(r) for r in conn.execute(sql, params)]


# --------------------------------------------------------------------------- listings

_LISTING_SELECT = """
    SELECT l.*, c.key AS crop_key, c.name_en AS crop_name_en, c.name_am AS crop_name_am,
           m.key AS market_key, m.name_en AS market_name_en, m.name_am AS market_name_am,
           u.display_name AS seller_display_name
    FROM listings l
    JOIN crops c ON c.id = l.crop_id
    JOIN markets m ON m.id = l.market_id
    JOIN users u ON u.id = l.seller_id
"""


def _listing(row: sqlite3.Row) -> ListingView:
    return ListingView(
        id=row["id"], status=row["status"], crop_key=row["crop_key"],
        crop_name_en=row["crop_name_en"], crop_name_am=row["crop_name_am"],
        market_key=row["market_key"], market_name_en=row["market_name_en"],
        market_name_am=row["market_name_am"], quantity=row["quantity"], unit=row["unit"],
        asking_price=row["asking_price"], currency=row["currency"],
        listing_date=row["listing_date"], notes=row["notes"], source_type=row["source_type"],
        seller_display_name=row["seller_display_name"], confirmed_at=row["confirmed_at"],
        is_demo=bool(row["is_demo"]),
    )


def create_listing(
    conn: sqlite3.Connection, new: NewListing, draft_id: int | None = None
) -> ListingView:
    """Store a listing the user has explicitly confirmed.

    If ``draft_id`` is given, the draft must still be open; it is marked confirmed in the
    same transaction, so a draft can never produce two listings.
    """
    if new.unit not in UNITS:
        raise StoreError(f"Unit must be one of: {', '.join(UNITS)}.")
    now = utc_now()
    try:
        with conn:
            if draft_id is not None:
                updated = conn.execute(
                    "UPDATE drafts SET status = 'confirmed', updated_at = ? "
                    "WHERE id = ? AND status = 'pending_review'",
                    (now, draft_id),
                )
                if updated.rowcount != 1:
                    raise InvalidStateError("This draft is not open for confirmation.")
            cur = conn.execute(
                "INSERT INTO listings (draft_id, seller_id, crop_id, quantity, unit, market_id, "
                "asking_price, listing_date, notes, source_type, confirmed_at, created_at, is_demo) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (draft_id, new.seller_id, new.crop_id, new.quantity, new.unit, new.market_id,
                 new.asking_price, new.listing_date, new.notes, new.source_type, now, now,
                 int(new.is_demo)),
            )
    except sqlite3.IntegrityError as exc:
        raise _integrity(exc, "listing") from exc
    logger.info("Listing %s created", cur.lastrowid)
    return get_listing(conn, cur.lastrowid)  # type: ignore[arg-type]


def get_listing(conn: sqlite3.Connection, listing_id: int) -> ListingView:
    row = conn.execute(_LISTING_SELECT + " WHERE l.id = ?", (listing_id,)).fetchone()
    if not row:
        raise NotFoundError("Listing not found.")
    return _listing(row)


def search_listings(
    conn: sqlite3.Connection,
    crop_id: int | None = None,
    market_id: int | None = None,
    limit: int = 20,
) -> list[ListingView]:
    """Published listings only, newest first. ``None`` means "any" for that filter."""
    sql, params = _LISTING_SELECT + " WHERE l.status = 'published'", []  # type: ignore[var-annotated]
    if crop_id is not None:
        sql += " AND l.crop_id = ?"
        params.append(crop_id)
    if market_id is not None:
        sql += " AND l.market_id = ?"
        params.append(market_id)
    sql += " ORDER BY l.confirmed_at DESC, l.id DESC LIMIT ?"
    params.append(limit)
    return [_listing(r) for r in conn.execute(sql, params)]


def list_listings_by_seller(conn: sqlite3.Connection, seller_id: int, limit: int = 50) -> list[ListingView]:
    """All of a seller's own listings, including withdrawn ones."""
    rows = conn.execute(
        _LISTING_SELECT + " WHERE l.seller_id = ? ORDER BY l.confirmed_at DESC, l.id DESC LIMIT ?",
        (seller_id, limit),
    )
    return [_listing(r) for r in rows]


def withdraw_listing(conn: sqlite3.Connection, listing_id: int, seller_id: int) -> ListingView:
    """Hide a listing from search. Only its own seller may do this."""
    with conn:
        updated = conn.execute(
            "UPDATE listings SET status = 'withdrawn' "
            "WHERE id = ? AND seller_id = ? AND status = 'published'",
            (listing_id, seller_id),
        )
    if updated.rowcount != 1:
        raise NotFoundError("No published listing of yours matches that request.")
    return get_listing(conn, listing_id)


# --------------------------------------------------------------------------- price observations

_PRICE_SELECT = """
    SELECT p.*, c.key AS crop_key, c.name_en AS crop_name_en, c.name_am AS crop_name_am,
           m.key AS market_key, m.name_en AS market_name_en, m.name_am AS market_name_am
    FROM price_observations p
    JOIN crops c ON c.id = p.crop_id
    JOIN markets m ON m.id = p.market_id
"""


def _price(row: sqlite3.Row) -> PriceObservationView:
    return PriceObservationView(
        id=row["id"], status=row["status"], crop_key=row["crop_key"],
        crop_name_en=row["crop_name_en"], crop_name_am=row["crop_name_am"],
        market_key=row["market_key"], market_name_en=row["market_name_en"],
        market_name_am=row["market_name_am"], price=row["price"], currency=row["currency"],
        unit=row["unit"], observed_on=row["observed_on"], source_name=row["source_name"],
        source_type=row["source_type"], confirmed_at=row["confirmed_at"],
        is_demo=bool(row["is_demo"]),
    )


def add_price_observation(
    conn: sqlite3.Connection, new: NewPriceObservation, confirmed: bool = False
) -> PriceObservationView:
    """Store a price observation. It starts as pending_review unless already confirmed."""
    if new.unit not in UNITS:
        raise StoreError(f"Unit must be one of: {', '.join(UNITS)}.")
    try:
        datetime.strptime(new.observed_on, "%Y-%m-%d")
    except ValueError as exc:
        raise StoreError("Observation date must be in YYYY-MM-DD format.") from exc
    now = utc_now()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO price_observations (crop_id, market_id, price, unit, observed_on, "
                "source_name, source_type, status, entered_by, confirmed_at, created_at, is_demo) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (new.crop_id, new.market_id, new.price, new.unit, new.observed_on,
                 new.source_name, new.source_type,
                 "confirmed" if confirmed else "pending_review", new.entered_by,
                 now if confirmed else None, now, int(new.is_demo)),
            )
    except sqlite3.IntegrityError as exc:
        raise _integrity(exc, "price observation") from exc
    return get_price_observation(conn, cur.lastrowid)  # type: ignore[arg-type]


def get_price_observation(conn: sqlite3.Connection, observation_id: int) -> PriceObservationView:
    row = conn.execute(_PRICE_SELECT + " WHERE p.id = ?", (observation_id,)).fetchone()
    if not row:
        raise NotFoundError("Price observation not found.")
    return _price(row)


def _review_price(conn: sqlite3.Connection, observation_id: int, new_status: str) -> PriceObservationView:
    with conn:
        updated = conn.execute(
            "UPDATE price_observations SET status = ?, confirmed_at = ? "
            "WHERE id = ? AND status = 'pending_review'",
            (new_status, utc_now() if new_status == "confirmed" else None, observation_id),
        )
    if updated.rowcount != 1:
        raise InvalidStateError("This price observation is not awaiting review.")
    return get_price_observation(conn, observation_id)


def confirm_price_observation(conn: sqlite3.Connection, observation_id: int) -> PriceObservationView:
    return _review_price(conn, observation_id, "confirmed")


def reject_price_observation(conn: sqlite3.Connection, observation_id: int) -> PriceObservationView:
    return _review_price(conn, observation_id, "rejected")


def get_latest_price_observation(
    conn: sqlite3.Connection, crop_id: int, market_id: int | None = None
) -> PriceObservationView | None:
    """Most recent *confirmed* observation by observation date, or None.

    It returns the observation even if it is old; deciding whether it is stale, and how
    to word that, is the job of services/prices.py.
    """
    sql, params = _PRICE_SELECT + " WHERE p.status = 'confirmed' AND p.crop_id = ?", [crop_id]  # type: ignore[var-annotated]
    if market_id is not None:
        sql += " AND p.market_id = ?"
        params.append(market_id)
    sql += " ORDER BY p.observed_on DESC, p.confirmed_at DESC, p.id DESC LIMIT 1"
    row = conn.execute(sql, params).fetchone()
    return _price(row) if row else None


def list_price_observations(
    conn: sqlite3.Connection, status: str | None = None, limit: int = 100
) -> list[PriceObservationView]:
    sql, params = _PRICE_SELECT, []  # type: ignore[var-annotated]
    if status:
        sql += " WHERE p.status = ?"
        params.append(status)
    sql += " ORDER BY p.observed_on DESC, p.id DESC LIMIT ?"
    params.append(limit)
    return [_price(r) for r in conn.execute(sql, params)]


# --------------------------------------------------------------------------- ASR evaluation


def add_asr_run(
    conn: sqlite3.Connection,
    model_id: str,
    clip_ref: str,
    reference_text: str,
    hypothesis: str,
    wer: float,
    cer: float,
    runtime_s: float | None = None,
    model_revision: str | None = None,
) -> int:
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO asr_runs (model_id, model_revision, clip_ref, reference_text, "
                "hypothesis, wer, cer, runtime_s, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (model_id, model_revision, clip_ref, reference_text, hypothesis, wer, cer,
                 runtime_s, utc_now()),
            )
    except sqlite3.IntegrityError as exc:
        raise _integrity(exc, "evaluation result") from exc
    return cur.lastrowid  # type: ignore[return-value]


def list_asr_runs(conn: sqlite3.Connection, model_id: str | None = None, limit: int = 500) -> list[AsrRun]:
    sql, params = "SELECT * FROM asr_runs", []  # type: ignore[var-annotated]
    if model_id:
        sql += " WHERE model_id = ?"
        params.append(model_id)
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    params.append(limit)
    return [
        AsrRun(r["id"], r["model_id"], r["model_revision"], r["clip_ref"], r["reference_text"],
               r["hypothesis"], r["wer"], r["cer"], r["runtime_s"], r["created_at"])
        for r in conn.execute(sql, params)
    ]
