from aiogram.fsm.state import State, StatesGroup


class RefundForm(StatesGroup):
    waiting_reason = State()


class ReviewForm(StatesGroup):
    waiting_text = State()
