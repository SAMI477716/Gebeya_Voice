"""Typed callback data for inline buttons (Telegram limits it to 64 bytes)."""

from aiogram.filters.callback_data import CallbackData


class DraftAction(CallbackData, prefix="d"):
    action: str  # confirm | cancel | pick | set | clear
    draft_id: int
    field: str = ""
    value: str = ""


class ListingAction(CallbackData, prefix="l"):
    action: str  # ask | do | keep
    listing_id: int
