import json
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram.types import Message, InputMediaPhoto
from aiogram import Bot

from config import TIMEZONE, DATETIME_FORMAT


SUPPORTED_TYPES = {
    "text",
    "photo",
    "video",
    "voice",
    "video_note",
    "audio",
    "document",
    "sticker",
    "photo_album",
}


def tz_now():
    return datetime.now(ZoneInfo(TIMEZONE))


def parse_user_datetime(text: str) -> datetime | None:
    try:
        dt = datetime.strptime(text.strip(), DATETIME_FORMAT)
        return dt.replace(tzinfo=ZoneInfo(TIMEZONE))
    except ValueError:
        return None


def datetime_to_timestamp(dt: datetime) -> int:
    return int(dt.timestamp())


def timestamp_to_text(ts: int) -> str:
    dt = datetime.fromtimestamp(ts, ZoneInfo(TIMEZONE))
    return dt.strftime(DATETIME_FORMAT)


def make_preview(content_type: str, text_or_caption: str | None) -> str:
    if content_type == "text" and text_or_caption:
        preview = text_or_caption.strip().replace("\n", " ")
        return preview[:50] if len(preview) <= 50 else preview[:47] + "..."

    if text_or_caption:
        preview = text_or_caption.strip().replace("\n", " ")
        preview = preview[:40] if len(preview) <= 40 else preview[:37] + "..."
        return f"{content_type}: {preview}"

    return f"{content_type}"


def extract_message_content(message: Message) -> dict | None:
    if message.text and not message.text.startswith("/"):
        return {
            "content_type": "text",
            "content_value": message.text,
            "caption": None,
            "preview": make_preview("text", message.text),
        }

    if message.photo and not message.media_group_id:
        caption = message.caption or None
        return {
            "content_type": "photo",
            "content_value": message.photo[-1].file_id,
            "caption": caption,
            "preview": make_preview("photo", caption),
        }

    if message.video:
        caption = message.caption or None
        return {
            "content_type": "video",
            "content_value": message.video.file_id,
            "caption": caption,
            "preview": make_preview("video", caption),
        }

    if message.voice:
        caption = message.caption or None
        return {
            "content_type": "voice",
            "content_value": message.voice.file_id,
            "caption": caption,
            "preview": make_preview("voice", caption),
        }

    if message.video_note:
        return {
            "content_type": "video_note",
            "content_value": message.video_note.file_id,
            "caption": None,
            "preview": "video_note",
        }

    if message.audio:
        caption = message.caption or None
        return {
            "content_type": "audio",
            "content_value": message.audio.file_id,
            "caption": caption,
            "preview": make_preview("audio", caption),
        }

    if message.document:
        caption = message.caption or None
        return {
            "content_type": "document",
            "content_value": message.document.file_id,
            "caption": caption,
            "preview": make_preview("document", caption or message.document.file_name),
        }

    if message.sticker:
        return {
            "content_type": "sticker",
            "content_value": message.sticker.file_id,
            "caption": None,
            "preview": "sticker",
        }

    return None


def build_album_content(messages: list[Message]) -> dict | None:
    photos = []
    caption = None

    for msg in messages:
        if msg.photo:
            photos.append(msg.photo[-1].file_id)
            if msg.caption and not caption:
                caption = msg.caption

    if not photos:
        return None

    return {
        "content_type": "photo_album",
        "content_value": json.dumps(photos, ensure_ascii=False),
        "caption": caption,
        "preview": f"photo_album ({len(photos)} фото)",
    }


async def send_saved_content_to_chat(
    bot: Bot,
    chat_id: int,
    content_type: str,
    content_value: str,
    caption: str | None = None,
    header: str | None = None,
):
    if content_type == "text":
        text = content_value
        if header:
            text = f"{header}\n\n{text}"
        await bot.send_message(chat_id, text)
        return

    if header:
        await bot.send_message(chat_id, header)

    if content_type == "photo":
        await bot.send_photo(chat_id, photo=content_value, caption=caption)
    elif content_type == "photo_album":
        photo_ids = json.loads(content_value)
        media = []
        for i, file_id in enumerate(photo_ids):
            if i == 0:
                media.append(InputMediaPhoto(media=file_id, caption=caption or ""))
            else:
                media.append(InputMediaPhoto(media=file_id))
        await bot.send_media_group(chat_id, media=media)
    elif content_type == "video":
        await bot.send_video(chat_id, video=content_value, caption=caption)
    elif content_type == "voice":
        await bot.send_voice(chat_id, voice=content_value, caption=caption)
    elif content_type == "video_note":
        await bot.send_video_note(chat_id, video_note=content_value)
    elif content_type == "audio":
        await bot.send_audio(chat_id, audio=content_value, caption=caption)
    elif content_type == "document":
        await bot.send_document(chat_id, document=content_value, caption=caption)
    elif content_type == "sticker":
        await bot.send_sticker(chat_id, sticker=content_value)
    else:
        await bot.send_message(chat_id, "Не удалось отправить сохранённый контент.")