from aiogram.fsm.state import State, StatesGroup


class Mode(StatesGroup):
    sell = State()
    find = State()
    price = State()


class Edit(StatesGroup):
    value = State()
