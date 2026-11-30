import logging

import pytest

from config import ConfigError, load_settings, mask_secret
from logging_config import REDACTED, RedactingFilter

ENV_VARS = [
    "TELEGRAM_BOT_TOKEN", "HF_TOKEN", "LEYU_API_KEY", "ASR_MODEL_ID", "ASR_DTYPE", "DATABASE_PATH",
    "MINIAPP_PUBLIC_URL", "MINIAPP_HOST", "MINIAPP_PORT", "DEMO_ALLOWED_TELEGRAM_IDS",
    "PRICE_STALE_AFTER_DAYS", "LOG_LEVEL", "RENDER", "PORT", "RENDER_EXTERNAL_URL",
    "ASR_REMOTE_URL", "ASR_REMOTE_TOKEN",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    return tmp_path / "missing.env"


def test_defaults(clean_env):
    s = load_settings(clean_env)
    assert s.asr_model_id == "BuzzASR/amharic" and s.asr_dtype == "bfloat16"
    assert s.database_path.name == "gebeya.db"
    assert s.miniapp_port == 8742
    assert s.demo_allowed_telegram_ids == frozenset()
    assert s.price_stale_after_days == 14


def test_allowlist_and_values(monkeypatch, clean_env):
    monkeypatch.setenv("DEMO_ALLOWED_TELEGRAM_IDS", "1, 2,3")
    monkeypatch.setenv("MINIAPP_PUBLIC_URL", "https://example.test")
    s = load_settings(clean_env)
    assert s.demo_allowed_telegram_ids == frozenset({1, 2, 3})
    assert s.miniapp_public_url == "https://example.test"


@pytest.mark.parametrize(
    "name,value",
    [
        ("MINIAPP_PORT", "abc"),
        ("MINIAPP_PORT", "70000"),
        ("DEMO_ALLOWED_TELEGRAM_IDS", "1,x"),
        ("MINIAPP_PUBLIC_URL", "http://insecure.test"),
        ("LOG_LEVEL", "LOUD"),
        ("PRICE_STALE_AFTER_DAYS", "0"),
    ],
)
def test_invalid_values_raise(monkeypatch, clean_env, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigError):
        load_settings(clean_env)


def test_secrets_never_in_describe_or_repr(monkeypatch, clean_env):
    secret = "hf_" + "a" * 30
    monkeypatch.setenv("HF_TOKEN", secret)
    s = load_settings(clean_env)
    assert secret not in str(s.describe())
    assert secret not in repr(s)
    assert secret in s.secrets()
    assert mask_secret(None) == "<not set>"


def test_log_filter_redacts_secrets():
    record = logging.LogRecord("t", logging.INFO, "x", 1, "token=%s", ("my-secret-value",), None)
    RedactingFilter(["my-secret-value"]).filter(record)
    assert "my-secret-value" not in record.getMessage()
    assert REDACTED in record.getMessage()


def test_log_filter_redacts_token_shapes():
    msg = "bot 123456789:" + "A" * 35 + " and hf_" + "b" * 25
    record = logging.LogRecord("t", logging.INFO, "x", 1, msg, (), None)
    RedactingFilter().filter(record)
    assert "AAAA" not in record.getMessage() and "hf_b" not in record.getMessage()


def test_render_binds_the_public_port_and_keeps_the_database(monkeypatch, clean_env):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://gebeya-voice.onrender.com/")
    s = load_settings(clean_env)
    assert s.miniapp_host == "0.0.0.0"
    assert s.miniapp_port == 10000
    assert s.miniapp_public_url == "https://gebeya-voice.onrender.com"
    assert s.database_path.as_posix() == "/var/data/gebeya.db"


def test_explicit_miniapp_settings_win_over_render(monkeypatch, clean_env):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.setenv("MINIAPP_HOST", "127.0.0.1")
    monkeypatch.setenv("MINIAPP_PORT", "8742")
    monkeypatch.setenv("MINIAPP_PUBLIC_URL", "https://tunnel.example")
    monkeypatch.setenv("DATABASE_PATH", "data/gebeya.db")
    s = load_settings(clean_env)
    assert (s.miniapp_host, s.miniapp_port) == ("127.0.0.1", 8742)
    assert s.miniapp_public_url == "https://tunnel.example"
    assert s.database_path.name == "gebeya.db"


def test_remote_speech_url_requires_https_and_a_token(monkeypatch, clean_env):
    monkeypatch.setenv("ASR_REMOTE_URL", "http://insecure.example")
    with pytest.raises(ConfigError):
        load_settings(clean_env)
    monkeypatch.setenv("ASR_REMOTE_URL", "https://speech.example")
    with pytest.raises(ConfigError):
        load_settings(clean_env)
    monkeypatch.setenv("ASR_REMOTE_TOKEN", "s" * 20)
    s = load_settings(clean_env)
    assert s.asr_remote_url == "https://speech.example"
    assert "s" * 20 not in str(s.describe())
    assert "s" * 20 in s.secrets()


def test_asr_dtype_is_validated(monkeypatch):
    monkeypatch.setenv("ASR_DTYPE", "BFloat16")
    assert load_settings().asr_dtype == "bfloat16"
    monkeypatch.setenv("ASR_DTYPE", "int4")
    with pytest.raises(ConfigError):
        load_settings()


def test_tracebacks_are_redacted_too():
    import io
    import logging

    from logging_config import RedactingFormatter

    secret = "123456789:ABCdefGHIjklMNOpqrSTUvwxYZ0123456789"
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(RedactingFormatter("%(message)s", [secret]))
    logger = logging.getLogger("redaction-test")
    logger.addHandler(handler)
    logger.propagate = False
    try:
        raise RuntimeError(f"GET https://api.telegram.org/bot{secret}/getMe failed")
    except RuntimeError:
        logger.exception("network problem")
    assert secret not in stream.getvalue() and REDACTED in stream.getvalue()
    assert "network problem" in stream.getvalue()
