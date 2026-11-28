"""Verify the local environment is ready. Run: python scripts/check_env.py"""

from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CORE_MODULES = ["aiogram", "streamlit", "dotenv", "imageio_ffmpeg", "soundfile", "numpy",
                "huggingface_hub", "jiwer", "pytest"]
ASR_MODULES = ["torch", "transformers", "accelerate", "datasets"]


def check_module(name: str) -> tuple[bool, str]:
    try:
        module = importlib.import_module(name)
    except Exception as exc:  # noqa: BLE001 - report any import failure
        return False, f"{type(exc).__name__}: {exc}"
    return True, getattr(module, "__version__", "ok")


def check_ffmpeg() -> tuple[bool, str]:
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        exe = shutil.which("ffmpeg")
    if not exe:
        return False, "no ffmpeg found"
    out = subprocess.run([exe, "-version"], capture_output=True, text=True, check=False)
    return out.returncode == 0, out.stdout.splitlines()[0] if out.stdout else "no output"


def main() -> int:
    failures = 0
    py_ok = (3, 11) <= sys.version_info[:2] <= (3, 13)
    print(f"[{'OK' if py_ok else 'FAIL'}] Python {sys.version.split()[0]} (need 3.11-3.13)")
    failures += not py_ok

    for name in CORE_MODULES:
        ok, info = check_module(name)
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {info}")
        failures += not ok

    ok, info = check_ffmpeg()
    print(f"[{'OK' if ok else 'FAIL'}] ffmpeg: {info}")
    failures += not ok

    for name in ASR_MODULES:
        ok, info = check_module(name)
        print(f"[{'OK' if ok else 'WARN'}] (ASR, optional until Stage 4) {name}: {info}")

    from config import load_settings

    settings = load_settings()
    print("Configuration (secrets masked):")
    for key, value in settings.describe().items():
        print(f"  {key}: {value}")

    print("RESULT:", "ready" if failures == 0 else f"{failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
