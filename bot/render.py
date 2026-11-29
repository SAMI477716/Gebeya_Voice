"""Turn service results into Telegram text and keyboards. Plain text only (no parse mode), so
user-supplied words can never be interpreted as markup."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot import texts
from bot.callbacks import DraftAction, ListingAction
from db.models import ListingView
from services import drafts, listings
from services.display import Message

FREE_TEXT_FIELDS = ("quantity", "asking_price", "listing_date")
CLEARABLE_FIELDS = ("asking_price", "listing_date")
MAX_MESSAGE_CHARS = 3800


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=texts.BTN_SELL), KeyboardButton(text=texts.BTN_FIND)],
                  [KeyboardButton(text=texts.BTN_PRICE), KeyboardButton(text=texts.BTN_MINE)]],
        resize_keyboard=True,
        is_persistent=True,
    )


def label(field: str) -> str:
    message = texts.FIELD_LABELS[field]
    return f"{message.am} · {message.en}"


def _shown(field: drafts.ReviewField) -> str:
    if field.value is None:
        if field.status == "uncertain":
            maybe = f" ({texts.MAYBE.am}/{texts.MAYBE.en}: {', '.join(field.candidates)})" if field.candidates else ""
            return f"{texts.UNCLEAR.am} / {texts.UNCLEAR.en}{maybe}"
        return f"{texts.NOT_STATED.am} / {texts.NOT_STATED.en}"
    if field.display_am and field.display_en != field.display_am:
        return f"{field.display_en} / {field.display_am}"
    return field.display_en or ""


def review_text(review: drafts.DraftReview) -> str:
    lines = [texts.CHECK.both(), ""]
    if review.input_type == "voice" and review.transcript:
        lines += [f"{texts.HEARD.am} {texts.HEARD.en}", f"\"{review.transcript}\"", ""]
    for field in review.fields:
        star = " *" if field.required and field.value is None else ""
        lines.append(f"{label(field.name)}: {_shown(field)}{star}")
    if review.missing_required:
        needed = ", ".join(texts.FIELD_LABELS[n].am + "/" + texts.FIELD_LABELS[n].en for n in review.missing_required)
        lines += ["", f"{texts.STILL_NEEDED.am} {texts.STILL_NEEDED.en} {needed}"]
    return "\n".join(lines)


def review_keyboard(review: drafts.DraftReview) -> InlineKeyboardMarkup | None:
    if review.status != "pending_review":
        return None
    rows: list[list[InlineKeyboardButton]] = []
    if review.can_confirm:
        rows.append([InlineKeyboardButton(
            text=texts.BTN_CONFIRM, callback_data=DraftAction(action="confirm", draft_id=review.draft_id).pack())])
    edit = [InlineKeyboardButton(text=label(f.name), callback_data=DraftAction(
        action="pick", draft_id=review.draft_id, field=f.name).pack()) for f in review.fields]
    rows += [edit[i:i + 2] for i in range(0, len(edit), 2)]
    rows.append([InlineKeyboardButton(
        text=texts.BTN_CANCEL, callback_data=DraftAction(action="cancel", draft_id=review.draft_id).pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def options_keyboard(draft_id: int, field: str, options: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    """``options`` are (key, label) pairs for a crop, market or unit."""
    buttons = [InlineKeyboardButton(text=text, callback_data=DraftAction(
        action="set", draft_id=draft_id, field=field, value=key).pack()) for key, text in options]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    if field in CLEARABLE_FIELDS:
        rows.append([InlineKeyboardButton(text=texts.BTN_CLEAR, callback_data=DraftAction(
            action="clear", draft_id=draft_id, field=field).pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def free_text_keyboard(draft_id: int, field: str) -> InlineKeyboardMarkup | None:
    if field not in CLEARABLE_FIELDS:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=texts.BTN_CLEAR, callback_data=DraftAction(action="clear", draft_id=draft_id, field=field).pack())]])


def listing_lines(items: list[ListingView] | tuple[ListingView, ...], limit: int = 5) -> str:
    blocks = [listings.format_listing(item).both() for item in items[:limit]]
    text = "\n\n".join(blocks)
    return text[:MAX_MESSAGE_CHARS]


def my_listing_text(item: ListingView) -> str:
    status = "" if item.status == "published" else f"[{item.status}] "
    return status + listings.format_listing(item).both()


def my_listing_keyboard(item: ListingView) -> InlineKeyboardMarkup | None:
    if item.status != "published":
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=texts.BTN_WITHDRAW, callback_data=ListingAction(action="ask", listing_id=item.id).pack())]])


def withdraw_keyboard(listing_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=texts.BTN_YES, callback_data=ListingAction(action="do", listing_id=listing_id).pack()),
        InlineKeyboardButton(text=texts.BTN_NO, callback_data=ListingAction(action="keep", listing_id=listing_id).pack()),
    ]])


def join(*messages: Message) -> str:
    return "\n\n".join(m.both() for m in messages)
