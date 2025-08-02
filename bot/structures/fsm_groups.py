from aiogram.fsm.state import StatesGroup, State


class CreateUserFSM(StatesGroup):
    name = State()
    gender = State()
    city = State()
    where_practicing = State()
    were_clients = State()
    massage_technique = State()
    using_social = State()
    finish = State()
    extra_questions = State()
    extra_answers = State()
    asking_extra = State()
    strategy_question = State()
    strategy_answers = State()
    is_easy_to_communicate_with_people = State()