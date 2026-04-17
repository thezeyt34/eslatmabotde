import asyncio
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import TOKEN
from database import init_db
from handlers.common import router, set_dispatcher
from scheduler import ReminderScheduler, set_scheduler_instance


async def main():
    init_db()

    bot = Bot(token=TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    set_dispatcher(dp)

    scheduler = ReminderScheduler(bot)
    set_scheduler_instance(scheduler)

    dp.include_router(router)

    await scheduler.restore_pending_reminders()
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot stopped")