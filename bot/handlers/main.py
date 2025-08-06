import asyncio

from aiogram import Router, types, F, Bot
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.orm import sessionmaker

from bot.db.requests import create_user, get_user, delete_user, get_user_perm
from bot.db.schemas.users import UserAddDB
from bot.handlers.chat_GPT import client
from bot.handlers.google_sheet_api import add_new_user, delete_user_from_sheet
from bot.handlers.strategy_storage import save_user_strategy, get_user_strategy, update_user_strategy
from bot.structures.fsm_groups import CreateUserFSM
from bot.translations import _

router = Router()


@router.message(Command('clear_user'))
async def cmd_clear(message: types.Message, session_maker: sessionmaker, bot: Bot):
    msg = await message.answer(
        "очистка..."
    )
    await delete_user(message.chat.id, session_maker)
    await delete_user_from_sheet(message.chat.id)
    try:
        # Все сообщения, начиная с текущего и до первого (message_id = 0)
        for i in range(message.message_id, 0, -1):
            await bot.delete_message(
                chat_id=message.chat.id, message_id=i)
    except TelegramBadRequest as ex:
        # Если сообщение не найдено (уже удалено или не существует),
        # код ошибки будет "Bad Request: message to delete not found"
        if ex.message == "Bad Request: message to delete not found":
            print("Все сообщения удалены")
    # await message.answer(
    #     "очистка завершена! Для начала введите команду /start"
    # )
    await msg.delete()


@router.message(CommandStart())
async def cmd_start(message: types.Message, session_maker: sessionmaker, state: FSMContext) -> None:
    perm = await get_user_perm(message.from_user.username, session_maker)
    print(perm)
    if not perm:
        await message.answer(
            "У вас нет доступа!"
        )
        return
    user = await get_user(message.chat.id, session_maker)
    if user is None:
        await message.answer(
            await _("START_MESSAGE", message.chat.id, session_maker)
        )
        await message.answer(
            await _("MSG_QUESTION_NAME", message.chat.id, session_maker)
        )
        await state.set_state(CreateUserFSM.name)
    else:
        await message.answer(
            "Вы уже зарегистрированы!"
        )
        await state.set_state(CreateUserFSM.finish)


@router.message(CreateUserFSM.name)
async def name_user(message: types.Message, state: FSMContext, session_maker: sessionmaker) -> None:
    await state.update_data(name=message.text)
    await state.set_state(CreateUserFSM.gender)
    gender_markup = InlineKeyboardBuilder()
    gender_markup.row(
        types.InlineKeyboardButton(
            text=await _("MAN", message.chat.id, session_maker),
            callback_data="gender_MAN"
        )
    )
    gender_markup.row(
        types.InlineKeyboardButton(
            text=await _("WOMEN", message.chat.id, session_maker),
            callback_data="gender_WOMEN"
        )
    )
    await message.answer(
        await _("MSG_QUESTION_GENDER", message.chat.id, session_maker),
        reply_markup=gender_markup.as_markup()
    )


@router.callback_query(F.data.startswith("gender_"), CreateUserFSM.gender)
async def gender_user(call: types.CallbackQuery, state: FSMContext, session_maker: sessionmaker) -> None:
    gender = call.data[7:]
    await state.update_data(gender=gender)
    await state.set_state(CreateUserFSM.city)
    await call.message.edit_text(
        await _("MSG_QUESTION_GENDER", call.message.chat.id, session_maker) + " " +
        await _(gender, call.message.chat.id, session_maker)
    )
    data = await state.get_data()
    await call.message.answer(
        (await _("GREETING", call.message.chat.id, session_maker)).format(data["name"])
    )
    await asyncio.sleep(2)
    await call.message.answer(
        await _("MSG_QUESTION_CITY", call.message.chat.id, session_maker)
    )


@router.message(CreateUserFSM.city)
async def city_user(message: types.Message, state: FSMContext, session_maker: sessionmaker) -> None:
    city = message.text
    await state.update_data(city=city)
    await state.set_state(CreateUserFSM.where_practicing)
    where_practicing_markup = InlineKeyboardBuilder()
    where_practicing_markup.row(
        types.InlineKeyboardButton(
            text=await _("HOUSE", message.chat.id, session_maker),
            callback_data="where_practicing_HOUSE"
        )
    )
    where_practicing_markup.row(
        types.InlineKeyboardButton(
            text=await _("DEPARTURE", message.chat.id, session_maker),
            callback_data="where_practicing_DEPARTURE"
        )
    )
    where_practicing_markup.row(
        types.InlineKeyboardButton(
            text=await _("OFFICE", message.chat.id, session_maker),
            callback_data="where_practicing_OFFICE"
        )
    )
    where_practicing_markup.row(
        types.InlineKeyboardButton(
            text=await _("NOWHERE", message.chat.id, session_maker),
            callback_data="where_practicing_NOWHERE"
        )
    )
    await message.answer(
        await _("MSG_PRACTICE", message.chat.id, session_maker),
        reply_markup=where_practicing_markup.as_markup()
    )


@router.callback_query(F.data.startswith("where_practicing_"), CreateUserFSM.where_practicing)
async def where_practicing_user(call: types.CallbackQuery, state: FSMContext, session_maker: sessionmaker) -> None:
    where_practicing = call.data[17:]
    await state.update_data(where_practicing=where_practicing)
    await state.set_state(CreateUserFSM.were_clients)
    await call.message.edit_text(
        await _("MSG_PRACTICE", call.message.chat.id, session_maker) + "\n" +
        await _(where_practicing, call.message.chat.id, session_maker),
    )
    were_clients_markup = InlineKeyboardBuilder()
    were_clients_markup.row(
        types.InlineKeyboardButton(
            text=await _("NO", call.message.chat.id, session_maker),
            callback_data="were_clients_NO"
        )
    )
    were_clients_markup.row(
        types.InlineKeyboardButton(
            text=await _("WERE_1-2", call.message.chat.id, session_maker),
            callback_data="were_clients_WERE_1-2"
        )
    )
    were_clients_markup.row(
        types.InlineKeyboardButton(
            text=await _("NO_REGULARLY", call.message.chat.id, session_maker),
            callback_data="were_clients_NO_REGULARLY"
        )
    )
    were_clients_markup.row(
        types.InlineKeyboardButton(
            text=await _("REGULARLY", call.message.chat.id, session_maker),
            callback_data="were_clients_REGULARLY"
        )
    )
    await call.message.answer(
        await _("MSG_QUESTION_CLIENTS", call.message.chat.id, session_maker),
        reply_markup=were_clients_markup.as_markup()
    )


@router.callback_query(F.data.startswith("were_clients_"), CreateUserFSM.were_clients)
async def were_clients_user(call: types.CallbackQuery, state: FSMContext, session_maker: sessionmaker) -> None:
    were_clients = call.data[13:]
    await state.update_data(were_clients=were_clients)
    await state.set_state(CreateUserFSM.massage_technique)
    await call.message.edit_text(
        await _("MSG_QUESTION_CLIENTS", call.message.chat.id, session_maker) + "\n" +
        await _(were_clients, call.message.chat.id, session_maker),
    )
    massage_technique_markup = InlineKeyboardBuilder()
    massage_technique_markup.row(
        types.InlineKeyboardButton(
            text=await _("FACE", call.message.chat.id, session_maker),
            callback_data="massage_technique_FACE"
        )
    )
    massage_technique_markup.row(
        types.InlineKeyboardButton(
            text=await _("BODY", call.message.chat.id, session_maker),
            callback_data="massage_technique_BODY"
        )
    )
    massage_technique_markup.row(
        types.InlineKeyboardButton(
            text=await _("FOOT", call.message.chat.id, session_maker),
            callback_data="massage_technique_FOOT"
        )
    )
    massage_technique_markup.row(
        types.InlineKeyboardButton(
            text=await _("LYMPHATIC", call.message.chat.id, session_maker),
            callback_data="massage_technique_LYMPHATIC"
        )
    )
    await call.message.answer(
        await _("MSG_QUESTION_TECHNIQUE", call.message.chat.id, session_maker),
        reply_markup=massage_technique_markup.as_markup()
    )


@router.callback_query(F.data.startswith("massage_technique_"), CreateUserFSM.massage_technique)
async def massage_technique_user(call: types.CallbackQuery, state: FSMContext, session_maker: sessionmaker) -> None:
    massage_technique = call.data[18:]
    await state.update_data(massage_technique=massage_technique)
    await state.set_state(CreateUserFSM.using_social)
    await call.message.edit_text(
        await _("MSG_QUESTION_TECHNIQUE", call.message.chat.id, session_maker) + "\n" +
        await _(massage_technique, call.message.chat.id, session_maker),
    )
    using_social_markup = InlineKeyboardBuilder()
    using_social_markup.row(
        types.InlineKeyboardButton(
            text=await _("GOOD", call.message.chat.id, session_maker),
            callback_data="using_social_GOOD"
        )
    )
    using_social_markup.row(
        types.InlineKeyboardButton(
            text=await _("LITTLE_BIG", call.message.chat.id, session_maker),
            callback_data="using_social_LITTLE_BIG"
        )
    )
    using_social_markup.row(
        types.InlineKeyboardButton(
            text=await _("WITHOUT_THEM", call.message.chat.id, session_maker),
            callback_data="using_social_WITHOUT_THEM"
        )
    )
    await call.message.answer(
        await _("MSG_QUESTION_SNW", call.message.chat.id, session_maker),
        reply_markup=using_social_markup.as_markup()
    )


@router.callback_query(F.data.startswith("using_social_"), CreateUserFSM.using_social)
async def using_social_user(call: types.CallbackQuery, state: FSMContext, session_maker: sessionmaker):
    using_social = call.data[13:]
    await state.update_data(using_social=using_social)
    await state.set_state(CreateUserFSM.is_easy_to_communicate_with_people)
    await call.message.edit_text(
        await _("MSG_QUESTION_SNW", call.message.chat.id, session_maker) + "\n" +
        await _(using_social, call.message.chat.id, session_maker),
    )

    using_people_communicate_markup = InlineKeyboardBuilder()
    using_people_communicate_markup.row(
        types.InlineKeyboardButton(
            text=await _("EASY", call.message.chat.id, session_maker),
            callback_data="is_easy_to_communicate_with_people_EASY"
        )
    )
    using_people_communicate_markup.row(
        types.InlineKeyboardButton(
            text=await _("NORMAL", call.message.chat.id, session_maker),
            callback_data="is_easy_to_communicate_with_people_NORMAL"
        )
    )
    using_people_communicate_markup.row(
        types.InlineKeyboardButton(
            text=await _("HARD", call.message.chat.id, session_maker),
            callback_data="is_easy_to_communicate_with_people_HARD"
        )
    )
    await call.message.answer(
        await _("MSG_IS_EASY_TO_COMMUNICATE_WITH_PEOPLE", call.message.chat.id, session_maker),
        reply_markup=using_people_communicate_markup.as_markup()
    )


@router.callback_query(F.data.startswith("is_easy_to_communicate_with_people_"),
                       CreateUserFSM.is_easy_to_communicate_with_people)
async def is_easy_to_communicate_with_people(call: types.CallbackQuery, state: FSMContext,
                                             session_maker: sessionmaker) -> None:
    easy_to_communicate_with_people = call.data[35:]
    await state.update_data(is_easy_to_communicate_with_people=easy_to_communicate_with_people)

    await call.message.edit_text(
        await _("MSG_IS_EASY_TO_COMMUNICATE_WITH_PEOPLE", call.message.chat.id, session_maker) + "\n" +
        await _(easy_to_communicate_with_people, call.message.chat.id, session_maker),
    )

    await call.bot.send_chat_action(call.message.chat.id, ChatAction.TYPING)
    await asyncio.sleep(1)

    data = await state.get_data()
    results = [
        call.message.chat.id,
        data.get("name"),
        await _(data.get("gender"), call.message.chat.id, session_maker),
        data.get("city"),
        await _(data.get("where_practicing"), call.message.chat.id, session_maker),
        await _(data.get("were_clients"), call.message.chat.id, session_maker),
        await _(data.get("massage_technique"), call.message.chat.id, session_maker),
        await _(data.get("using_social"), call.message.chat.id, session_maker),
        await _(easy_to_communicate_with_people, call.message.chat.id, session_maker)
    ]
    row = await add_new_user(results)
    new_user = UserAddDB(
        chat_id=results[0],
        username=results[1],
        gender=results[2],
        city=results[3],
        where_practicing=results[4],
        were_clients=results[5],
        massage_technique=results[6],
        using_social=results[7],
        is_easy_to_communicate_with_people=results[8],
        row_sheet=row
    )
    await create_user(new_user, session_maker)

    await call.message.answer(
        "✅ Анкета соханена. Теперь вместе сформируем стратегию продвижения за 5 ходов."
    )
    await call.bot.send_chat_action(call.message.chat.id, ChatAction.TYPING)
    await asyncio.sleep(1)

    await state.update_data(strategy_step=0, strategy_answers={})
    await state.set_state(CreateUserFSM.strategy_question)
    await ask_next_strategy_question(call.message, state, session_maker)


STRATEGY_STEPS = [
    "Боль клиента",
    "Целевая аудитория",
    "Канал трафика",
    "Конвертер",
    "Уникальное торговое предложение"
]


async def ask_next_strategy_question(message: types.Message, state: FSMContext, session_maker: sessionmaker):
    data = await state.get_data()
    step = data.get("strategy_step", 0)
    answers = data.get("strategy_answers", {})

    if step >= len(STRATEGY_STEPS):
        await message.answer("Составляю стратегию...")
        await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
        await state.set_state(CreateUserFSM.finish)
        await generate_and_send_plan(message, state)
        return

    current_block = STRATEGY_STEPS[step]

    prompt = (
            "Ты — <b>Telegram-помощник по продвижению массажиста</b>. "
            "Работаешь пошагово, помогая выстроить стратегию привлечения клиентов на основе анкеты.\n\n"

            "📋 <b>Анкета массажиста</b>:\n"
            f"- Имя: {data.get('name')}\n"
            f"- Пол: {data.get('gender')}\n"
            f"- Город: {data.get('city')}\n"
            f"- Техника массажа: {data.get('massage_technique')}\n"
            f"- Где принимает клиентов: {data.get('where_practicing')}\n"
            f"- Цифровые навыки: {data.get('using_social')}\n"
            f"- Отношение к соцсетям: {data.get('social_attitude')}\n"
            f"- Есть ли клиенты: {data.get('were_clients')}\n\n"
            f"- Легко ли взаимодействовать с людьми: {data.get('is_easy_to_communicate_with_people')}\n\n"

            "📌 <b>Подтверждённые шаги стратегии</b>:\n" +
            "\n".join([f"- {k}: {v}" for k, v in answers.items()]) + "\n\n" +

            f"🔄 <b>Текущий шаг</b>: {current_block}\n\n"

            "🎯 Построй стратегию по 5 шагам:\n"
            "1. Определи <b>боль клиента</b>, с которой массажист помогает\n"
            "2. Сформулируй <b>целевую аудиторию</b>\n"
            "3. Подбери <b>3 места, где искать заявки</b> на массаж от этой аудитории (не включай соцсети, если пользователь против)\n"
            "4. Подбери <b>5 сильных конвертеров</b> — то есть конкретных способов превратить интерес (заявку, лайк, вопрос в чате, просмотр профиля) в запись и оплату. Это могут быть:"
                "– быстрые триггеры («анализ по фото», «диагностика», «пробный сеанс»)"
                "– бонусы или временные предложения (скидки, подарки, акции)"
                "– нестандартные фишки, которые отличают массажиста от других"
                "– действия, которые повышают доверие клиента (обратная связь, до/после, опросы)"
            "Важно: выбирай предложения, которые действительно подталкивают человека к решению записаться. Избегай общих фраз — нужны именно крючки, выгоды и поводы.\n"
            "5. Сформулируй <b>уникальное торговое предложение</b> — в 1 фразе с упором на технику массажа, без рекламных клише\n\n"

            "⚠️ <b>Ограничения</b>:\n"
            "- Не упоминай соцсети, если в анкете указано, что массажист не хочет их использовать\n"
            "- Не предлагай ТЦ, если приём ведётся на дому\n"
            "- Если выбрано 'лучше без соцсетей' обязательно предложи как вариант Avito.ru"
            "- Если техника — массаж лица, акценты на внешность, тревожность, стресс, но не боль в спине\n"
            "- Избегай слов: 'в будущем', 'можно потом', 'попробуйте когда-нибудь' — только настоящее время\n\n"

            "📝 <b>Формат ответа</b>:\n"
            "- Telegram-сообщение в HTML\n"
            "- Используй только теги: <b>, <i>, <u>, <s>, <a href='...'>\n"
            "- <b> — для акцентов\n"
            "- Не пиши приветствий\n"
            "- Не используй тег pre\n"
            "- Можно обращаться по имени\n"
            "- Объясни, зачем нужен шаг\n"
            "- Сформулируй вопрос\n"
            "- Дай 3–6 релевантных примеров\n"
            "- В конце скажи что необходимо выбрать один, чтобы не распылять училия и выбрать сильное позиционирование или предложи ввести свой\n"
            "- Отобрази предыдущие шаги и фразой «Переходим дальше...» переведи к следующему\n"
    )

    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )

    text = completion.choices[0].message.content.strip()
    await state.update_data(current_question=text, current_options=[])

    await asyncio.sleep(1)
    await message.answer(text, parse_mode="HTML")


@router.callback_query(F.data == "strategy_done")
async def strategy_done(call: types.CallbackQuery, session_maker: sessionmaker):
    strat = get_user_strategy(call.message.chat.id)
    if not strat:
        await call.answer("План не найден.")
        return

    strat['history'].append("done")
    strat['day_number'] += 1
    update_user_strategy(call.message.chat.id, strat['day_number'], history=strat['history'])

    await call.bot.send_chat_action(call.message.chat.id, "typing")
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer("✅ Отлично! Жду вас завтра для следующего шага.")


@router.callback_query(F.data == "strategy_fail")
async def strategy_fail(call: types.CallbackQuery, session_maker: sessionmaker):
    await call.message.delete()

    strat = get_user_strategy(call.message.chat.id)
    if not strat:
        return

    previous_step = strat['plan'][strat['day_number']]

    await call.bot.send_chat_action(call.message.chat.id, "typing")

    prompt = (
        f"Это задание не удалось выполнить:\n"
        f"{previous_step}\n"
        f"Придумай более простой вариант этого задания для массажиста, коротко и понятно (1-2 предложения)."
    )

    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )
    easier = completion.choices[0].message.content.strip()

    if strat['day_number'] + 1 < len(strat['plan']):
        strat['plan'][strat['day_number'] + 1] = easier

    strat['history'].append("fail")
    strat['day_number'] += 1
    update_user_strategy(
        call.message.chat.id,
        day_number=strat['day_number'],
        plan=strat['plan'],
        history=strat['history']
    )
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(
        "Я учёл твой ответ. На завтра подготовлю более лёгкое задание!"
    )


@router.callback_query(F.data == "strategy_hint")
async def strategy_hint(call: types.CallbackQuery, session_maker: sessionmaker):
    await call.message.delete()

    strat = get_user_strategy(call.message.chat.id)
    if not strat:
        return

    current_step = strat['plan'][strat['day_number']]

    await call.bot.send_chat_action(call.message.chat.id, "typing")

    prompt = (
        f"Дай очень короткую (2-3 предложения) полезную подсказку массажисту "
        f"по выполнению этого задания:\n{current_step}"
    )

    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )
    hint = completion.choices[0].message.content.strip()

    strat['history'].append("hint")
    update_user_strategy(call.message.chat.id, history=strat['history'])

    await asyncio.sleep(2)

    markup = InlineKeyboardBuilder()
    markup.row(types.InlineKeyboardButton(text="✅ Сделал", callback_data="strategy_done"))
    markup.row(types.InlineKeyboardButton(text="❌ Не сделал", callback_data="strategy_fail"))
    markup.row(types.InlineKeyboardButton(text="🤔 Хочу подсказку", callback_data="strategy_hint"))

    await call.message.answer(
        f"Вот твоя короткая подсказка:\n\n{hint}",
        reply_markup=markup.as_markup()
    )


@router.message(CreateUserFSM.asking_extra)
async def ask_extra_question(message: types.Message, state: FSMContext, session_maker: sessionmaker):
    data = await state.get_data()
    questions = data.get("extra_questions", [])
    answers = data.get("extra_answers", {})

    answered_count = len(answers)

    if answered_count >= len(questions):
        await message.answer("❗️ Ошибка: вопросы закончились.")
        return

    # Берём текущий вопрос и сохраняем ответ пользователя
    current_data = questions[answered_count]
    current_question = current_data.get("question", "").strip()
    answers[current_question] = message.text.strip()
    await state.update_data(extra_answers=answers)

    answered_count += 1

    if answered_count >= len(questions):
        await message.answer("✅ Спасибо! Все ответы собраны. Генерирую план...")
        await state.set_state(CreateUserFSM.finish)
        await generate_and_send_plan(message, state)
    else:
        # Берём следующий вопрос с примерами ответов
        next_data = questions[answered_count]
        next_q = next_data.get("question", "").strip()
        next_opts = next_data.get("options", [])

        # Форматируем примеры ответов
        if next_opts and any(next_opts):
            examples_text = "Например:\n" + "\n".join([f"• {opt}" for opt in next_opts if opt])
        else:
            examples_text = ""

        # Формируем итоговый текст сообщения
        text_to_send = f"📌 Доп. вопрос {answered_count + 1}:\n{next_q}"
        if examples_text:
            text_to_send += "\n\n" + examples_text

        await message.answer(text_to_send)
        await state.set_state(CreateUserFSM.asking_extra)


async def generate_and_send_plan(message, state: FSMContext):
    print("[DEBUG] Запуск генерации плана")
    data = await state.get_data()

    user_text_block = (
        f"Имя: {data.get('name')}\n"
        f"Пол: {data.get('gender')}\n"
        f"Город: {data.get('city')}\n"
        f"Где практикует: {data.get('where_practicing')}\n"
        f"Были ли клиенты: {data.get('were_clients')}\n"
        f"Техника массажа: {data.get('massage_technique')}\n"
        f"Навыки в соцсетях: {data.get('using_social')}\n"
    )

    extra_answers = data.get("extra_answers", {})
    if extra_answers:
        user_text_block += "\nДополнительные ответы пользователя:\n"
        for question, answer in extra_answers.items():
            user_text_block += f"- {question}: {answer}\n"

    # Ответы на стратегические вопросы
    strategy_answers = data.get("strategy_answers", {})
    if strategy_answers:
        user_text_block += "\nОтветы на стратегические вопросы:\n"
        for block, answer in strategy_answers.items():
            user_text_block += f"- {block}: {answer}\n"

    # Промт
    prompt = (
        "Ты — профессиональный бизнес-консультант для массажистов.\n"
        "На основе всех данных пользователя (анкета, дополнительные вопросы и стратегические ответы), "
        "составь персональную стратегию продвижения на 30 дней.\n"
        "Каждое задание должно быть конкретным, понятным и применимым, без вводных и заключительных слов.\n\n"
        f"Вот все данные:\n{user_text_block}\n\n"
        f"Если юзер попросил без соцсетей, то не предлагать в стратегии соцсети вообще.\n"
        f"Задания должны быть понятными, но не больше 3 предложений"
        f"Задания должны занимать не более 20 минут в день"
        "Верни список из 30 заданий — одно на каждый день. Только список, без лишнего текста."
    )

    # Запрос к GPT
    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )

    # Парсинг результата
    text = completion.choices[0].message.content
    plan = [line.strip("-• ").strip() for line in text.strip().split("\n") if line.strip()]
    plan = plan[:30]

    save_user_strategy(message.chat.id, plan)

    preview_lines = plan[:7]
    preview_text = "\n".join(preview_lines)
    if len(plan) > 7:
        preview_text += "\n...\nи ещё задания на весь месяц!"

    await message.answer(
        f"✅ Вот твой персональный план на 30 дней!\n\n{preview_text}"
    )
    strat = get_user_strategy(message.chat.id)
    first_day_task = strat['plan'][0]

    markup = InlineKeyboardBuilder()
    markup.row(types.InlineKeyboardButton(text="✅ Сделал", callback_data="strategy_done"))
    markup.row(types.InlineKeyboardButton(text="❌ Не сделал", callback_data="strategy_fail"))
    markup.row(types.InlineKeyboardButton(text="🤔 Хочу подсказку", callback_data="strategy_hint"))

    await message.answer(
        f"📌 Задание на сегодня:\n\n{first_day_task}\n\nНапиши что у тебя получилось и я тебе помогу улучшить",
        reply_markup=markup.as_markup()
    )


@router.message(CreateUserFSM.strategy_question)
async def handle_strategy_answer(message: types.Message, state: FSMContext, session_maker: sessionmaker):
    user_answer = message.text.strip()
    data = await state.get_data()

    step = data.get("strategy_step", 0)
    answers = data.get("strategy_answers", {})
    current_block = STRATEGY_STEPS[step]
    current_question = data.get("current_question", "")
    options = data.get("current_options", [])
    options_text = "\n".join([f"{i + 1}. {opt}" for i, opt in enumerate(options)]) if options else ""

    prompt = (
        "Ты — Telegram-ассистент по продвижению массажиста. "
        "Проанализируй ответ пользователя на текущий стратегический вопрос и верни один из вариантов:\n\n"
        f"📌 Вопрос: {current_question}\n"
        f"Варианты:\n{options_text}\n"
        f"Ответ пользователя: {user_answer}\n\n"
        "🔎 Формат ответа:\n"
        "• Если пользователь ввёл цифру (например, «2»), подставь текст варианта и верни JSON ровно такого вида:\n"
        '{\"DIGITAL\": \"Текст ответа\", \"VALID\": \"Короткий, позитивный фидбек по выбору <i>Переходим дальше…</i>\"}\n\n'
        "• Если ответ адекватный текстом — верни строку:\n"
        "VALID: Короткий, позитивный фидбек по выбору <i>Переходим дальше…</i>\n\n"
        "• Если ответ не по теме — верни строку:\n"
        "INVALID: (кратко, по-дружески поясни, что непонятно, и переформулируй вопрос)\n\n"
        "⚠️ Только текст или JSON, никаких Markdown или комментариев. Используй HTML-теги Telegram: <b>, <i>, <u>, <s>, <a href='...'>, <pre>."
    )

    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4
    )

    text = completion.choices[0].message.content.strip()

    # === INVALID ===
    if text.startswith("INVALID:"):
        feedback = text.removeprefix("INVALID:").strip()
        example_block = "\n".join([f"• {x}" for x in options]) if options else ""
        await message.answer(feedback, parse_mode="HTML")
        await asyncio.sleep(1)
        await message.answer(f"Давай ещё раз:\n{current_question}\n\n{example_block}", parse_mode="HTML")
        return

    if text.startswith("{") and "DIGITAL" in text and "VALID" in text:
        import json
        try:
            parsed = json.loads(text)
            confirmed = parsed["DIGITAL"].strip()
            feedback = parsed["VALID"].strip()
        except Exception:
            await message.answer("⚠️ Ошибка разбора ответа. Попробуй ещё раз.")
            return
    else:
        confirmed = user_answer
        feedback = text.replace("VALID:", "").strip()

    answers[current_block] = confirmed
    await state.update_data(strategy_answers=answers)
    await state.update_data(strategy_step=step + 1)

    await message.answer(feedback, parse_mode="HTML")
    await ask_next_strategy_question(message, state, session_maker)


@router.message(F.text)
async def gpt_direct_chat(message: types.Message, state: FSMContext, session_maker: sessionmaker):
    user_text = message.text.strip()

    user = await get_user(message.chat.id, session_maker)
    if not user:
        await message.answer("⚠️ Пожалуйста, сначала пройдите анкету — используйте /start")
        return

    strat = get_user_strategy(message.chat.id)
    state_data = await state.get_data()

    # Блок анкеты
    user_block = (
        f"Имя: {user.username}\n"
        f"Пол: {user.gender}\n"
        f"Город: {user.city}\n"
        f"Где принимает клиентов: {user.where_practicing}\n"
        f"Есть ли клиенты: {user.were_clients}\n"
        f"Техника массажа: {user.massage_technique}\n"
        f"Навыки в соцсетях: {user.using_social}\n"
    )

    # Доп. ответы
    extra_block = ""
    if "extra_answers" in state_data:
        extra_block += "\nДополнительные ответы пользователя:\n"
        for q, a in state_data["extra_answers"].items():
            extra_block += f"- {q}: {a}\n"

    # Ответы на стратегические вопросы
    strat_block = ""
    if "strategy_answers" in state_data:
        strat_block += "\nОтветы на стратегические вопросы:\n"
        for k, v in state_data["strategy_answers"].items():
            strat_block += f"- {k}: {v}\n"

    # Активное задание
    active_task = ""
    if strat:
        day = strat.get("day_number", 0)
        plan = strat.get("plan", [])
        if day < len(plan):
            active_task = f"\nТекущее задание:\n{plan[day]}"

    prompt = (
            "Ты — умный и дружелюбный Telegram-ассистент, помогающий массажисту продвигать свои услуги.\n"
            "Отвечай на его вопросы как живой человек, но с опорой на маркетинг, логику и опыт в сфере массажа.\n\n"
            "Если вопрос не относится к массажу или продвижению массажиста — ответь вежливо, что ты не можешь с этим помочь, но с радостью ответишь на вопрос по теме массажа."
            "Вот вся информация о пользователе:\n" +
            user_block +
            extra_block +
            strat_block +
            active_task +
            f"\n\nТеперь его вопрос:\n{user_text}\n\n"
            "❗️Ответ верни ТОЛЬКО в виде обычного Telegram-сообщения с HTML-разметкой.\n"
            "❗️Не используй <code>, <br>, <ul>, <li>, <ol>, <span>, <div> или другие неподдерживаемые Telegram теги.\n"
            "❗️Если ты их используешь — бот не сможет отправить сообщение, и пользователь ничего не увидит.\n"
            "❗️Форматируй только с помощью: <b>, <i>, <u>, <s>, <a href='...'>, <pre>.\n"
            "Можно использовать <b> для акцентов и выделений, если уместно.\n\n"
    )

    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)

    try:
        completion = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        reply = completion.choices[0].message.content.strip()
        await message.answer(reply, parse_mode="HTML")
    except Exception as e:
        print(f"[GPT CHAT ERROR] {e}")
        await message.answer("⚠️ Ошибка при обращении. Попробуйте позже.")
