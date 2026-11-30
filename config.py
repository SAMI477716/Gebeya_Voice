"""Central configuration for Gebeya Voice.

All settings come from environment variables (optionally loaded from a local
.env file). Secrets are never hard-coded and never printed in full.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent

DEFAULT_ASR_MODEL_ID = "BuzzASR/amharic"
DEFAULT_ASR_DTYPE = "bfloat16"
DEFAULT_DATABASE_PATH = "data/gebeya.db"
DEFAULT_MINIAPP_HOST = "127.0.0.1"
DEFAULT_MINIAPP_PORT = 8742
DEFAULT_STALE_AFTER_DAYS = 14


class ConfigError(ValueError):
    """Raised when an environment variable has an invalid value."""


def _parse_int(name: str, raw: str | None, default: int, minimum: int = 0) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def _parse_id_list(name: str, raw: str | None) -> frozenset[int]:
    if raw is None or raw.strip() == "":
        return frozenset()
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError as exc:
            raise ConfigError(f"{name} must be comma-separated integers, got {part!r}") from exc
    return frozenset(ids)


def mask_secret(value: str | None) -> str:
    """Return a safe representation of a secret for display."""
    if not value:
        return "<not set>"
    return f"<set, {len(value)} chars>"


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str | None = field(default=None, repr=False)
    hf_token: str | None = field(default=None, repr=False)
    leyu_api_key: str | None = field(default=None, repr=False)
    dashboard_password: str | None = field(default=None, repr=False)
    dashboard_seed_demo: bool = False
    asr_model_id: str = DEFAULT_ASR_MODEL_ID
    asr_dtype: str = DEFAULT_ASR_DTYPE
    asr_remote_url: str | None = None
    asr_remote_token: str | None = field(default=None, repr=False)
    database_path: Path = PROJECT_ROOT / DEFAULT_DATABASE_PATH
    miniapp_public_url: str | None = None
    miniapp_host: str = DEFAULT_MINIAPP_HOST
    miniapp_port: int = DEFAULT_MINIAPP_PORT
    demo_allowed_telegram_ids: frozenset[int] = frozenset()
    price_stale_after_days: int = DEFAULT_STALE_AFTER_DAYS
    log_level: str = "INFO"

    def secrets(self) -> list[str]:
        """Secret values that must be redacted from logs."""
        return [s for s in (
            self.telegram_bot_token, self.hf_token, self.leyu_api_key,
            self.dashboard_password, self.asr_remote_token,
        ) if s]

    def describe(self) -> dict[str, str]:
        """Human-readable summary that never reveals secret values."""
        return {
            "telegram_bot_token": mask_secret(self.telegram_bot_token),
            "hf_token": mask_secret(self.hf_token),
            "leyu_api_key": mask_secret(self.leyu_api_key),
            "dashboard_password": mask_secret(self.dashboard_password),
            "dashboard_seed_demo": str(self.dashboard_seed_demo).lower(),
            "asr_model_id": self.asr_model_id,
            "asr_dtype": self.asr_dtype,
            "asr_remote_url": self.asr_remote_url or "<not set>",
            "asr_remote_token": mask_secret(self.asr_remote_token),
            "database_path": str(self.database_path),
            "miniapp_public_url": self.miniapp_public_url or "<not set>",
            "miniapp_bind": f"{self.miniapp_host}:{self.miniapp_port}",
            "demo_allowlist_size": str(len(self.demo_allowed_telegram_ids)),
            "price_stale_after_days": str(self.price_stale_after_days),
            "log_level": self.log_level,
        }


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def load_settings(env_file: Path | None = None) -> Settings:
    """Load settings from the environment, reading .env first if present."""
    load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)

    on_render = (_clean(os.getenv("RENDER")) or "").lower() == "true"

    db_raw = _clean(os.getenv("DATABASE_PATH"))
    if not db_raw:
        # Render's disk is mounted at /var/data. Without DATABASE_PATH the file would sit on
        # the ephemeral disk and disappear on every deploy.
        db_raw = "/var/data/gebeya.db" if on_render else DEFAULT_DATABASE_PATH
    db_path = Path(db_raw)
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path

    log_level = (_clean(os.getenv("LOG_LEVEL")) or "INFO").upper()
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ConfigError(f"LOG_LEVEL is not a valid level: {log_level!r}")

    # Render sends traffic to $PORT (default 10000) on 0.0.0.0. A local .env that sets
    # MINIAPP_PORT / MINIAPP_HOST keeps winning, so this machine is unchanged.
    port_raw = os.getenv("MINIAPP_PORT")
    port_name = "MINIAPP_PORT"
    if port_raw is None or port_raw.strip() == "":
        port_raw = os.getenv("PORT") if on_render else None
        port_name = "PORT"
    port = _parse_int(port_name, port_raw, 10000 if on_render else DEFAULT_MINIAPP_PORT, minimum=1)
    if port > 65535:
        raise ConfigError(f"{port_name} must be <= 65535, got {port}")

    public_url = _clean(os.getenv("MINIAPP_PUBLIC_URL"))
    if not public_url and on_render:
        public_url = _clean(os.getenv("RENDER_EXTERNAL_URL"))
    if public_url:
        public_url = public_url.rstrip("/")
    if public_url and not public_url.startswith("https://"):
        raise ConfigError("MINIAPP_PUBLIC_URL must start with https:// (Telegram requires HTTPS)")

    asr_dtype = (_clean(os.getenv("ASR_DTYPE")) or DEFAULT_ASR_DTYPE).lower()
    if asr_dtype not in ("float32", "bfloat16"):
        raise ConfigError("ASR_DTYPE must be float32 or bfloat16")

    asr_remote_url = _clean(os.getenv("ASR_REMOTE_URL"))
    if asr_remote_url:
        asr_remote_url = asr_remote_url.rstrip("/")
    if asr_remote_url and not asr_remote_url.startswith("https://"):
        raise ConfigError("ASR_REMOTE_URL must start with https://")
    asr_remote_token = _clean(os.getenv("ASR_REMOTE_TOKEN"))
    if asr_remote_url and not asr_remote_token:
        raise ConfigError("ASR_REMOTE_TOKEN is required when ASR_REMOTE_URL is set")

    return Settings(
        telegram_bot_token=_clean(os.getenv("TELEGRAM_BOT_TOKEN")),
        hf_token=_clean(os.getenv("HF_TOKEN")),
        leyu_api_key=_clean(os.getenv("LEYU_API_KEY")),
        dashboard_password=_clean(os.getenv("DASHBOARD_PASSWORD")),
        dashboard_seed_demo=(_clean(os.getenv("DASHBOARD_SEED_DEMO")) or "").lower() in ("1", "true", "yes", "on"),
        asr_model_id=_clean(os.getenv("ASR_MODEL_ID")) or DEFAULT_ASR_MODEL_ID,
        asr_dtype=asr_dtype,
        asr_remote_url=asr_remote_url,
        asr_remote_token=asr_remote_token,
        database_path=db_path,
        miniapp_public_url=public_url,
        miniapp_host=_clean(os.getenv("MINIAPP_HOST")) or ("0.0.0.0" if on_render else DEFAULT_MINIAPP_HOST),
        miniapp_port=port,
        demo_allowed_telegram_ids=_parse_id_list(
            "DEMO_ALLOWED_TELEGRAM_IDS", os.getenv("DEMO_ALLOWED_TELEGRAM_IDS")
        ),
        price_stale_after_days=_parse_int(
            "PRICE_STALE_AFTER_DAYS",
            os.getenv("PRICE_STALE_AFTER_DAYS"),
            DEFAULT_STALE_AFTER_DAYS,
            minimum=1,
        ),
        log_level=log_level,
    )
