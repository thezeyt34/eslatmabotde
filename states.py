from aiogram.fsm.state import State, StatesGroup


class SaveState(StatesGroup):
    waiting_keyword = State()
    waiting_category = State()


class ReminderState(StatesGroup):
    choosing_mode = State()
    waiting_minutes = State()
    waiting_datetime = State()


class EditReminderState(StatesGroup):
    choosing_mode = State()
    waiting_minutes = State()
    waiting_datetime = State()