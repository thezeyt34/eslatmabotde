import asyncio
import time
from aiogram import Bot

from database import get_pending_reminders, mark_reminder_done
from utils import send_saved_content_to_chat


_scheduler_instance = None


def set_scheduler_instance(instance):
    global _scheduler_instance
    _scheduler_instance = instance


def get_scheduler_instance():
    return _scheduler_instance


class ReminderScheduler:
    def __init__(self, bot: Bot):
        self.bot = bot
        self.tasks: dict[int, asyncio.Task] = {}

    async def restore_pending_reminders(self):
        reminders = get_pending_reminders()
        for reminder in reminders:
            await self.schedule_reminder(reminder)

    async def schedule_reminder(self, reminder: dict):
        reminder_id = reminder["id"]

        self.cancel_reminder(reminder_id)

        now_ts = int(time.time())
        delay = max(0, reminder["remind_at"] - now_ts)

        task = asyncio.create_task(self._run_reminder(reminder, delay))
        self.tasks[reminder_id] = task

    def cancel_reminder(self, reminder_id: int):
        task = self.tasks.get(reminder_id)
        if task and not task.done():
            task.cancel()
        self.tasks.pop(reminder_id, None)

    async def _run_reminder(self, reminder: dict, delay: int):
        reminder_id = reminder["id"]

        try:
            await asyncio.sleep(delay)

            header = "⏰ Напоминание!"
            await send_saved_content_to_chat(
                bot=self.bot,
                chat_id=reminder["user_id"],
                content_type=reminder["content_type"],
                content_value=reminder["content_value"],
                caption=reminder["caption"],
                header=header,
            )

            mark_reminder_done(reminder_id)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            try:
                await self.bot.send_message(
                    reminder["user_id"],
                    f"Ошибка при отправке напоминания: {e}"
                )
            except Exception:
                pass
        finally:
            self.tasks.pop(reminder_id, None)