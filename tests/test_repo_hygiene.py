"""Guards that keep secrets and large private files out of the repository."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_PATTERNS = (
    re.compile(r"hf_[A-Za-z0-9]{30,}"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
)
BINARY = {".png", ".jpg", ".jpeg", ".pdf", ".docx", ".gif", ".ico", ".svg"}


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=False)
    if out.returncode != 0:
        return []
    return [ROOT / line for line in out.stdout.splitlines() if line]


def test_no_tokens_in_tracked_text_files():
    offenders = []
    for path in tracked_files():
        if path.suffix.lower() in BINARY or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in TOKEN_PATTERNS:
            if pattern.search(text):
                offenders.append(f"{path.relative_to(ROOT)} matches {pattern.pattern}")
    assert not offenders, offenders


def test_no_secret_data_or_model_files_are_tracked():
    bad_suffixes = {".env", ".db", ".sqlite", ".safetensors", ".bin", ".pt", ".ckpt", ".wav", ".mp3", ".webm", ".ogg", ".m4a"}
    names = [p.relative_to(ROOT).as_posix() for p in tracked_files()]
    offenders = [n for n in names if (n == ".env" or Path(n).suffix.lower() in bad_suffixes)]
    assert not offenders, offenders


def test_the_example_env_has_only_placeholders():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "your-telegram-bot-token-here" in text and "your-huggingface-read-token-here" in text
    for pattern in TOKEN_PATTERNS:
        assert not pattern.search(text)


def test_launcher_page_links_to_the_bot_and_loads_only_local_assets():
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert "https://t.me/GebeyaVoiceBot" in html
    for reference in re.findall(r'(?:src|href)="([^"]+)"', html):
        if reference.startswith(("http", "data:", "#")):
            continue
        assert (ROOT / "site" / reference).is_file(), reference
    assert "<script" not in html


def test_mini_app_asks_telegram_to_confirm_before_closing():
    js = (ROOT / "miniapp" / "static" / "js" / "main.js").read_text(encoding="utf-8")
    assert "enableClosingConfirmation" in js
    assert "disableClosingConfirmation" not in js


def test_app_overview_is_linked_and_states_the_start_point():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    overview = (ROOT / "docs" / "APP_OVERVIEW.md").read_text(encoding="utf-8")
    assert "docs/APP_OVERVIEW.md" in readme
    assert "@GebeyaVoiceBot" in overview and "not the Vercel link" in overview
    assert "hosts **no bot logic, no Mini App and no data**" in overview
    assert "## The operator dashboard (Streamlit)" in overview and "DASHBOARD_PASSWORD" in overview


def test_render_requirements_stay_small_enough_for_the_starter_plan():
    lines = [
        line.lower() for line in (ROOT / "telegram" / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    text = "\n".join(lines)
    for banned in ("torch", "transformers", "streamlit", "pytest"):
        assert banned not in text
    assert "aiogram" in text


def test_architecture_diagram_is_shipped_and_linked():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    overview = (ROOT / "docs" / "APP_OVERVIEW.md").read_text(encoding="utf-8")
    assert "docs/architecture.png" in readme and "architecture.png" in overview
    png = (ROOT / "docs" / "architecture.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 1_500_000
    assert (ROOT / "docs" / "architecture.svg").read_text(encoding="utf-8").lstrip().startswith("<svg")
