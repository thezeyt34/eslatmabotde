from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


SAVE_BUTTON_TEXT = "📦 Мои сохранённые"
REMINDERS_BUTTON_TEXT = "⏰ Мои напоминания"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=SAVE_BUTTON_TEXT),
                KeyboardButton(text=REMINDERS_BUTTON_TEXT),
            ]
        ],
        resize_keyboard=True,
    )


def choose_action_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💾 Просто сохранить", callback_data="save_now"),
                InlineKeyboardButton(text="⏰ Сделать напоминание", callback_data="remind_now"),
            ]
        ]
    )


def reminder_mode_keyboard(prefix: str = "new") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Через минуты", callback_data=f"{prefix}_minutes"),
                InlineKeyboardButton(text="По дате и времени", callback_data=f"{prefix}_datetime"),
            ]
        ]
    )


def categories_keyboard(categories: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📂 Все категории", callback_data="category_all")

    for category in categories:
        builder.button(
            text=category,
            callback_data=f"category_{category}"
        )

    builder.adjust(1)
    return builder.as_markup()


def saved_keywords_keyboard(items: list[dict], category: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if category:
        builder.button(text="⬅️ Назад к категориям", callback_data="back_to_categories")

    for item in items:
        text = f"{item['keyword']}"
        if item.get("category"):
            text = f"{text} | {item['category']}"
        builder.button(
            text=text,
            callback_data=f"saved_{item['id']}"
        )

    builder.adjust(1)
    return builder.as_markup()


def saved_item_actions_keyboard(item_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📂 Открыть", callback_data=f"open_saved_{item_id}"),
                InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete_saved_{item_id}"),
            ]
        ]
    )


def reminders_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items:
        text = f"⏰ {item['when_text']} — {item['preview']}"
        if len(text) > 60:
            text = text[:57] + "..."
        builder.button(
            text=text,
            callback_data=f"reminder_{item['id']}"
        )

    builder.adjust(1)
    return builder.as_markup()


def reminder_item_actions_keyboard(reminder_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👁 Открыть", callback_data=f"open_reminder_{reminder_id}"),
            ],
            [
                InlineKeyboardButton(text="✏️ Изменить время", callback_data=f"edit_reminder_{reminder_id}"),
                InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete_reminder_{reminder_id}"),
            ],
        ]
    )