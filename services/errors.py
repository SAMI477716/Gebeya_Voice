"""Errors raised by the services layer. Messages are safe to show to the user."""

from __future__ import annotations


class ServiceError(Exception):
    """Base class for expected, user-facing failures."""


class ValidationError(ServiceError):
    """Input was not acceptable. ``problems`` maps a field name to what is wrong."""

    def __init__(self, problems: dict[str, str]) -> None:
        self.problems = problems
        super().__init__("; ".join(f"{name}: {why}" for name, why in problems.items()))


class PermissionDenied(ServiceError):
    """The user is not allowed to do this."""


class SubmissionNotAllowed(PermissionDenied):
    """The user may browse but is not allowed to submit listings (demo allowlist)."""
