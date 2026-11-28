"""Optional password gate for the dashboard."""

from __future__ import annotations

import hmac


def password_ok(entered: str, expected: str | None) -> bool:
    """With no password configured the dashboard is open (it only listens on localhost)."""
    if not expected:
        return True
    return hmac.compare_digest(entered.encode(), expected.encode())
