"""Start the operator dashboard on this computer only.

    python -m scripts.dashboard

It listens on 127.0.0.1:8743, so only this computer can open it. The shared `.streamlit/config.toml` deliberately
sets no address or port: a hosting platform such as Streamlit Community Cloud expects the defaults, and a fixed port
there makes its health check fail. Override with DASHBOARD_HOST / DASHBOARD_PORT if you must.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8743


def build_command(host: str | None = None, port: str | int | None = None) -> list[str]:
    host = host or os.getenv("DASHBOARD_HOST") or DEFAULT_HOST
    port = str(port or os.getenv("DASHBOARD_PORT") or DEFAULT_PORT)
    return [sys.executable, "-m", "streamlit", "run", str(ROOT / "app" / "main.py"),
            "--server.address", host, "--server.port", port]


def main() -> None:
    try:
        raise SystemExit(subprocess.call(build_command(), cwd=ROOT))
    except KeyboardInterrupt:
        raise SystemExit(0)


if __name__ == "__main__":
    main()
