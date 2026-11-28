"""Data access for the dashboard. Everything goes through db.store and services."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from db import store
from db.models import User

OPERATOR_NAME = "Dashboard operator"
EVAL_DIR = Path("data") / "eval"


def operator_user(conn: sqlite3.Connection) -> User:
    """The single local operator the dashboard acts as (created on first use)."""
    row = conn.execute(
        "SELECT id FROM users WHERE role = 'operator' AND telegram_id IS NULL AND display_name = ?",
        (OPERATOR_NAME,),
    ).fetchone()
    if row:
        return store.get_user(conn, row["id"])
    return store.get_or_create_user(conn, None, OPERATOR_NAME, role="operator")


def counts(conn: sqlite3.Connection) -> dict[str, dict[str, int]]:
    def grouped(sql: str) -> dict[str, int]:
        return {str(r[0]): int(r[1]) for r in conn.execute(sql)}

    return {
        "listings": grouped("SELECT status, COUNT(*) FROM listings GROUP BY status"),
        "listings_demo": grouped("SELECT is_demo, COUNT(*) FROM listings WHERE status='published' GROUP BY is_demo"),
        "drafts": grouped("SELECT status, COUNT(*) FROM drafts GROUP BY status"),
        "drafts_channel": grouped("SELECT channel, COUNT(*) FROM drafts GROUP BY channel"),
        "drafts_input": grouped("SELECT input_type, COUNT(*) FROM drafts GROUP BY input_type"),
        "prices": grouped("SELECT status, COUNT(*) FROM price_observations GROUP BY status"),
    }


def price_age(observed_on: str, today: date | None = None) -> int:
    return ((today or date.today()) - date.fromisoformat(observed_on)).days


def price_label(observed_on: str, stale_after_days: int, today: date | None = None) -> str:
    age = price_age(observed_on, today)
    if age < 0:
        return "Date in the future (unusable)"
    return "Outdated" if age >= stale_after_days else "Recent"


@dataclass(frozen=True)
class EvalFile:
    name: str
    data: dict


def load_eval_files(directory: Path | None = None) -> list[EvalFile]:
    """Result files written by ``python -m eval.run_asr_eval``. Unreadable files are skipped."""
    directory = directory or EVAL_DIR
    files: list[EvalFile] = []
    for path in sorted(directory.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "summary" in data and "clips" in data:
            files.append(EvalFile(path.name, data))
    return files
