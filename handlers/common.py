import time

from aiogram import Router, F, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from keyboards import (
    main_menu_keyboard,
    choose_action_keyboard,
    reminder_mode_keyboard,
    categories_keyboard,
    saved_keywords_keyboard,
    saved_item_actions_keyboard,
    reminders_keyboard,
    reminder_item_actions_keyboard,
    SAVE_BUTTON_TEXT,
    REMINDERS_BUTTON_TEXT,
)
from states import SaveState, ReminderState, EditReminderState
from utils import (
    extract_message_content,
    send_saved_content_to_chat,
    build_album_content,
    parse_user_datetime,
    datetime_to_timestamp,
    timestamp_to_text,
    tz_now,
)
from database import (
    save_item,
    get_saved_categories,
    get_saved_items,
    get_saved_item_by_id,
    delete_saved_item,
    create_reminder,
    get_user_pending_reminders,
    get_reminder_by_id,
    delete_reminder,
    update_reminder_time,
)
from scheduler import get_scheduler_instance
from album_manager import AlbumCollector


router = Router()
album_collector = AlbumCollector()
dp_instance: Dispatcher | None = None


def set_dispatcher(dp: Dispatcher):
    global dp_instance
    dp_instance = dp


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    text = (
        "Привет 👋\n\n"
        "Отправь мне текст, фото, видео, голосовое, video_note, документ, аудио, стикер "
        "или альбом из нескольких фото.\n\n"
        "После этого я покажу 2 кнопки:\n"
        "1) просто сохранить\n"
        "2) сделать напоминание\n\n"
        "У сохранённых есть категории.\n"
        "У напоминаний можно менять время, удалять и смотреть активные."
    )
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.callback_query(F.data == "save_now")
async def callback_save_now(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    pending = data.get("pending_content")

    if not pending:
        await callback.answer("Сначала отправь сообщение", show_alert=True)
        return

    await state.set_state(SaveState.waiting_keyword)
    await callback.message.answer(
        "Введи ключевое слово для сохранения.\n\n"
        "Например:\n"
        "покупки\n"
        "idea\n"
        "voice1"
    )
    await callback.answer()


@router.callback_query(F.data == "remind_now")
async def callback_remind_now(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    pending = data.get("pending_content")

    if not pending:
        await callback.answer("Сначала отправь сообщение", show_alert=True)
        return

    await state.set_state(ReminderState.choosing_mode)
    await callback.message.answer(
        "Как поставить напоминание?",
        reply_markup=reminder_mode_keyboard("new")
    )
    await callback.answer()


@router.message(SaveState.waiting_keyword)
async def process_keyword(message: Message, state: FSMContext):
    keyword = (message.text or "").strip()

    if not keyword:
        await message.answer("Ключевое слово не должно быть пустым.")
        return

    await state.update_data(save_keyword=keyword)
    await state.set_state(SaveState.waiting_category)
    await message.answer(
        "Теперь введи категорию.\n\n"
        "Например:\n"
        "Учёба\n"
        "Работа\n"
        "Личное\n"
        "Идеи"
    )


@router.message(SaveState.waiting_category)
async def process_category(message: Message, state: FSMContext):
    category = (message.text or "").strip()

    if not category:
        await message.answer("Категория не должна быть пустой.")
        return

    data = await state.get_data()
    pending = data.get("pending_content")
    keyword = data.get("save_keyword")

    if not pending or not keyword:
        await state.clear()
        await message.answer("Ошибка. Сначала отправь контент заново.")
        return

    save_item(
        user_id=message.from_user.id,
        keyword=keyword,
        category=category,
        content_type=pending["content_type"],
        content_value=pending["content_value"],
        caption=pending["caption"],
        preview=pending["preview"],
    )

    await state.clear()
    await message.answer(
        f"✅ Сохранено\nКлюч: {keyword}\nКатегория: {category}",
        reply_markup=main_menu_keyboard()
    )


@router.callback_query(F.data == "new_minutes")
async def new_reminder_minutes_mode(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ReminderState.waiting_minutes)
    await callback.message.answer(
        "Введи через сколько минут напомнить.\nНапример: 15"
    )
    await callback.answer()


@router.callback_query(F.data == "new_datetime")
async def new_reminder_datetime_mode(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ReminderState.waiting_datetime)
    await callback.message.answer(
        "Введи дату и время в формате:\n"
        "ДД.ММ.ГГГГ ЧЧ:ММ\n\n"
        "Например:\n"
        "06.04.2026 18:30"
    )
    await callback.answer()


@router.message(ReminderState.waiting_minutes)
async def process_minutes(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if not text.isdigit():
        await message.answer("Введи число минут. Например: 10")
        return

    minutes = int(text)

    if minutes <= 0:
        await message.answer("Число должно быть больше 0.")
        return

    data = await state.get_data()
    pending = data.get("pending_content")

    if not pending:
        await state.clear()
        await message.answer("Нечего ставить на напоминание. Сначала отправь сообщение.")
        return

    remind_at = int(time.time()) + minutes * 60

    reminder_id = create_reminder(
        user_id=message.from_user.id,
        content_type=pending["content_type"],
        content_value=pending["content_value"],
        caption=pending["caption"],
        preview=pending["preview"],
        remind_at=remind_at,
    )

    scheduler = get_scheduler_instance()
    if scheduler:
        reminder = get_reminder_by_id(message.from_user.id, reminder_id)
        if reminder:
            await scheduler.schedule_reminder(reminder)

    await state.clear()
    await message.answer(
        f"✅ Напоминание создано. Я напомню через {minutes} мин.",
        reply_markup=main_menu_keyboard()
    )


@router.message(ReminderState.waiting_datetime)
async def process_datetime(message: Message, state: FSMContext):
    dt = parse_user_datetime(message.text or "")

    if not dt:
        await message.answer(
            "Неверный формат.\nИспользуй так:\n06.04.2026 18:30"
        )
        return

    if dt <= tz_now():
        await message.answer("Эта дата уже прошла. Введи будущую дату.")
        return

    data = await state.get_data()
    pending = data.get("pending_content")

    if not pending:
        await state.clear()
        await message.answer("Нечего ставить на напоминание. Сначала отправь сообщение.")
        return

    remind_at = datetime_to_timestamp(dt)

    reminder_id = create_reminder(
        user_id=message.from_user.id,
        content_type=pending["content_type"],
        content_value=pending["content_value"],
        caption=pending["caption"],
        preview=pending["preview"],
        remind_at=remind_at,
    )

    scheduler = get_scheduler_instance()
    if scheduler:
        reminder = get_reminder_by_id(message.from_user.id, reminder_id)
        if reminder:
            await scheduler.schedule_reminder(reminder)

    await state.clear()
    await message.answer(
        f"✅ Напоминание создано на {dt.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=main_menu_keyboard()
    )


@router.message(F.text == SAVE_BUTTON_TEXT)
async def my_saved_items(message: Message):
    categories = get_saved_categories(message.from_user.id)

    if not categories:
        await message.answer("У тебя пока нет сохранённых заметок.")
        return

    await message.answer(
        "Выбери категорию:",
        reply_markup=categories_keyboard(categories)
    )


@router.callback_query(F.data == "back_to_categories")
async def back_to_categories(callback: CallbackQuery):
    categories = get_saved_categories(callback.from_user.id)

    if not categories:
        await callback.message.answer("У тебя пока нет сохранённых заметок.")
        await callback.answer()
        return

    await callback.message.answer(
        "Выбери категорию:",
        reply_markup=categories_keyboard(categories)
    )
    await callback.answer()


@router.callback_query(F.data == "category_all")
async def show_all_saved(callback: CallbackQuery):
    items = get_saved_items(callback.from_user.id)

    if not items:
        await callback.message.answer("У тебя пока нет сохранённых заметок.")
        await callback.answer()
        return

    await callback.message.answer(
        "Вот все сохранённые заметки:",
        reply_markup=saved_keywords_keyboard(items)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("category_"))
async def show_category_items(callback: CallbackQuery):
    category = callback.data.replace("category_", "", 1)
    items = get_saved_items(callback.from_user.id, category)

    if not items:
        await callback.message.answer("В этой категории пока пусто.")
        await callback.answer()
        return

    await callback.message.answer(
        f"Категория: {category}",
        reply_markup=saved_keywords_keyboard(items, category=category)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("saved_"))
async def saved_item_menu(callback: CallbackQuery):
    item_id = int(callback.data.split("_")[1])
    item = get_saved_item_by_id(callback.from_user.id, item_id)

    if not item:
        await callback.answer("Не найдено", show_alert=True)
        return

    text = (
        f"Ключевое слово: {item['keyword']}\n"
        f"Категория: {item['category']}\n"
        f"Тип: {item['content_type']}\n"
        f"Превью: {item['preview']}"
    )

    await callback.message.answer(
        text,
        reply_markup=saved_item_actions_keyboard(item_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("open_saved_"))
async def open_saved_item(callback: CallbackQuery):
    item_id = int(callback.data.split("_")[2])
    item = get_saved_item_by_id(callback.from_user.id, item_id)

    if not item:
        await callback.answer("Не найдено", show_alert=True)
        return

    await send_saved_content_to_chat(
        bot=callback.bot,
        chat_id=callback.from_user.id,
        content_type=item["content_type"],
        content_value=item["content_value"],
        caption=item["caption"],
        header=f"📦 Ключ: {item['keyword']}\n📁 Категория: {item['category']}"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("delete_saved_"))
async def remove_saved_item(callback: CallbackQuery):
    item_id = int(callback.data.split("_")[2])
    ok = delete_saved_item(callback.from_user.id, item_id)

    if ok:
        await callback.message.answer("🗑 Заметка удалена.")
    else:
        await callback.message.answer("Не удалось удалить заметку.")

    await callback.answer()


@router.message(F.text == REMINDERS_BUTTON_TEXT)
async def my_reminders(message: Message):
    items = get_user_pending_reminders(message.from_user.id)

    if not items:
        await message.answer("У тебя пока нет активных напоминаний.")
        return

    for item in items:
        item["when_text"] = timestamp_to_text(item["remind_at"])

    await message.answer(
        "Вот твои активные напоминания:",
        reply_markup=reminders_keyboard(items)
    )


@router.callback_query(F.data.startswith("reminder_"))
async def reminder_item_menu(callback: CallbackQuery):
    reminder_id = int(callback.data.split("_")[1])
    reminder = get_reminder_by_id(callback.from_user.id, reminder_id)

    if not reminder or reminder["is_done"] == 1:
        await callback.answer("Напоминание не найдено или уже завершено.", show_alert=True)
        return

    text = (
        f"⏰ Напоминание\n"
        f"Когда: {timestamp_to_text(reminder['remind_at'])}\n"
        f"Тип: {reminder['content_type']}\n"
        f"Превью: {reminder['preview']}"
    )

    await callback.message.answer(
        text,
        reply_markup=reminder_item_actions_keyboard(reminder_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("open_reminder_"))
async def open_reminder_item(callback: CallbackQuery):
    reminder_id = int(callback.data.split("_")[2])
    reminder = get_reminder_by_id(callback.from_user.id, reminder_id)

    if not reminder or reminder["is_done"] == 1:
        await callback.answer("Это напоминание уже завершено или не найдено.", show_alert=True)
        return

    await send_saved_content_to_chat(
        bot=callback.bot,
        chat_id=callback.from_user.id,
        content_type=reminder["content_type"],
        content_value=reminder["content_value"],
        caption=reminder["caption"],
        header=f"⏰ Напоминание на {timestamp_to_text(reminder['remind_at'])}"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("delete_reminder_"))
async def delete_reminder_item(callback: CallbackQuery):
    reminder_id = int(callback.data.split("_")[2])

    scheduler = get_scheduler_instance()
    if scheduler:
        scheduler.cancel_reminder(reminder_id)

    ok = delete_reminder(callback.from_user.id, reminder_id)

    if ok:
        await callback.message.answer("🗑 Напоминание удалено.")
    else:
        await callback.message.answer("Не удалось удалить напоминание.")

    await callback.answer()


@router.callback_query(F.data.startswith("edit_reminder_"))
async def edit_reminder_item(callback: CallbackQuery, state: FSMContext):
    reminder_id = int(callback.data.split("_")[2])
    reminder = get_reminder_by_id(callback.from_user.id, reminder_id)

    if not reminder or reminder["is_done"] == 1:
        await callback.answer("Напоминание не найдено.", show_alert=True)
        return

    await state.update_data(edit_reminder_id=reminder_id)
    await state.set_state(EditReminderState.choosing_mode)

    await callback.message.answer(
        "Как изменить время напоминания?",
        reply_markup=reminder_mode_keyboard("edit")
    )
    await callback.answer()


@router.callback_query(F.data == "edit_minutes")
async def edit_reminder_minutes_mode(callback: CallbackQuery, state: FSMContext):
    await state.set_state(EditReminderState.waiting_minutes)
    await callback.message.answer("Введи новое количество минут. Например: 25")
    await callback.answer()


@router.callback_query(F.data == "edit_datetime")
async def edit_reminder_datetime_mode(callback: CallbackQuery, state: FSMContext):
    await state.set_state(EditReminderState.waiting_datetime)
    await callback.message.answer(
        "Введи новую дату и время в формате:\n"
        "ДД.ММ.ГГГГ ЧЧ:ММ\n\n"
        "Например:\n"
        "06.04.2026 21:00"
    )
    await callback.answer()


@router.message(EditReminderState.waiting_minutes)
async def process_edit_minutes(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if not text.isdigit():
        await message.answer("Введи число минут. Например: 10")
        return

    minutes = int(text)
    if minutes <= 0:
        await message.answer("Число должно быть больше 0.")
        return

    data = await state.get_data()
    reminder_id = data.get("edit_reminder_id")

    if not reminder_id:
        await state.clear()
        await message.answer("Ошибка. Попробуй снова.")
        return

    remind_at = int(time.time()) + minutes * 60
    ok = update_reminder_time(message.from_user.id, reminder_id, remind_at)

    if not ok:
        await state.clear()
        await message.answer("Не удалось обновить напоминание.")
        return

    scheduler = get_scheduler_instance()
    if scheduler:
        reminder = get_reminder_by_id(message.from_user.id, reminder_id)
        if reminder:
            await scheduler.schedule_reminder(reminder)

    await state.clear()
    await message.answer(
        f"✅ Время напоминания обновлено. Теперь через {minutes} мин.",
        reply_markup=main_menu_keyboard()
    )


@router.message(EditReminderState.waiting_datetime)
async def process_edit_datetime(message: Message, state: FSMContext):
    dt = parse_user_datetime(message.text or "")

    if not dt:
        await message.answer("Неверный формат. Пример: 06.04.2026 21:00")
        return

    if dt <= tz_now():
        await message.answer("Эта дата уже прошла. Введи будущую дату.")
        return

    data = await state.get_data()
    reminder_id = data.get("edit_reminder_id")

    if not reminder_id:
        await state.clear()
        await message.answer("Ошибка. Попробуй снова.")
        return

    remind_at = datetime_to_timestamp(dt)
    ok = update_reminder_time(message.from_user.id, reminder_id, remind_at)

    if not ok:
        await state.clear()
        await message.answer("Не удалось обновить напоминание.")
        return

    scheduler = get_scheduler_instance()
    if scheduler:
        reminder = get_reminder_by_id(message.from_user.id, reminder_id)
        if reminder:
            await scheduler.schedule_reminder(reminder)

    await state.clear()
    await message.answer(
        f"✅ Время напоминания обновлено на {dt.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=main_menu_keyboard()
    )


async def process_album(messages: list[Message]):
    if not messages:
        return

    first_message = messages[0]

    if dp_instance is None:
        await first_message.answer("Ошибка: dispatcher не инициализирован.")
        return

    state = await dp_instance.fsm.get_context(
        bot=first_message.bot,
        chat_id=first_message.chat.id,
        user_id=first_message.from_user.id,
    )

    content = build_album_content(messages)
    if not content:
        return

    await state.clear()
    await state.update_data(pending_content=content)

    await first_message.answer(
        "Получил альбом из нескольких фото.\nЧто сделать с этим альбомом?",
        reply_markup=choose_action_keyboard()
    )


@router.message(F.media_group_id)
async def catch_album_messages(message: Message):
    if not message.photo:
        return
    await album_collector.add_message(message, process_album)


@router.message()
async def catch_user_content(message: Message, state: FSMContext):
    if message.media_group_id:
        return

    content = extract_message_content(message)

    if not content:
        await message.answer(
            "Я пока поддерживаю:\n"
            "текст, фото, альбом фото, видео, голосовые, video_note, аудио, документы и стикеры."
        )
        return

    await state.clear()
    await state.update_data(pending_content=content)

    await message.answer(
        "Что сделать с этим сообщением?",
        reply_markup=choose_action_keyboard()
    )