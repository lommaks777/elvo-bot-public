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
from bot.handlers.chat_GPT import write_response_gpt, generate_30_day_plan, client
from bot.handlers.strategy_storage import save_user_strategy, get_user_strategy, update_user_strategy
from bot.structures.fsm_groups import CreateUserFSM
from bot.translations import _

from bot.handlers.google_sheet_api import add_new_user, delete_user_from_sheet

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

    # Remove the prompt message with inline buttons and show typing indicator
    await call.message.delete()
    await call.bot.send_chat_action(call.message.chat.id, ChatAction.TYPING)
    await asyncio.sleep(1)

    # === Save the user in the DB and Google Sheet ===
    data = await state.get_data()
    results = [
        call.message.chat.id,
        data.get("name"),
        await _(data.get("gender"), call.message.chat.id, session_maker),
        data.get("city"),
        await _(data.get("where_practicing"), call.message.chat.id, session_maker),
        await _(data.get("were_clients"), call.message.chat.id, session_maker),
        await _(data.get("massage_technique"), call.message.chat.id, session_maker),
        await _(using_social, call.message.chat.id, session_maker)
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
        row_sheet=row
    )
    await create_user(new_user, session_maker)

    # Acknowledge saved questionnaire and indicate follow-up questions
    await call.message.answer("✅ Отлично! Анкета сохранена. Теперь задам несколько дополнительных вопросов для уточнения плана.")
    await call.bot.send_chat_action(call.message.chat.id, ChatAction.TYPING)

    # === GPT prompt for clarifying questions ===
    prompt = (
        "Я хочу составить максимально полезный 30-дневный план развития массажного бизнеса. "
        "Вот анкета пользователя:\n"
        f"Имя: {data.get('name')}\n"
        f"Пол: {data.get('gender')}\n"
        f"Город: {data.get('city')}\n"
        f"Где практикует: {data.get('where_practicing')}\n"
        f"Были клиенты: {data.get('were_clients')}\n"
        f"Техника: {data.get('massage_technique')}\n"
        f"Навыки в соцсетях: {using_social}\n"
        "Предложи список уточняющих вопросов для анкеты, чтобы на основе ответов можно было построить хорошую 30-дневную стратегию развития. "
        "Каждый вопрос сформулируй подробно (3-5 предложений), охватывая разные аспекты деятельности. "
        "Для каждого вопроса приведи 2-4 примера открытых ответов, каждый пример ответа сформулирован одним предложением. "
        "Каждый новый вопрос начинай со слова \"Вопрос:\" на новой строке и отделяй разные вопросы пустой строкой. "
        "Формат ответа строго:\n"
        "Вопрос: ...\n"
        "Варианты: пример1, пример2, пример3"
    )

    # Get completion from GPT
    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5
    )
    text = completion.choices[0].message.content

    # === Parse GPT response ===
    questions = []
    blocks = text.strip().split("\n\n")
    for block in blocks:
        lines = block.strip().split("\n")
        q = ""
        opts = []
        parsing_opts = False
        for line in lines:
            if line.lower().startswith("вопрос:"):
                q = line.split(":", 1)[1].strip()
                parsing_opts = False
            elif line.lower().startswith("варианты:"):
                opts_text = line.split(":", 1)[1].strip()
                if opts_text:
                    opts = [opt.strip("•- ").strip() for opt in opts_text.split(",") if opt.strip()]
                parsing_opts = True if not opts else False
            elif parsing_opts:
                if line.strip().startswith(("•", "-", "*")):
                    opts.append(line.strip("•-* ").strip())
                elif line.strip():
                    opts.append(line.strip())
        if q:
            questions.append({"question": q, "options": opts})

    # If parsing failed or no questions were generated
    if not questions:
        await call.message.answer("❗️ Ошибка: не удалось сгенерировать уточняющие вопросы. Попробуй позже.")
        return

    # Store the questions and prepare to ask them one by one
    await state.update_data(extra_questions=questions, extra_answers={})
    await state.set_state(CreateUserFSM.asking_extra)

    # === Send the first question with nice formatting ===
    first_data = questions[0]
    first_q = first_data.get("question", "").strip()
    first_opts = first_data.get("options", [])

    # Format example answers as bullet points (if any examples provided)
    if first_opts and any(first_opts):
        examples_text = "Например:\n" + "\n".join([f"• {opt}" for opt in first_opts if opt])
    else:
        examples_text = ""

    # Construct the message text for the first question
    text_to_send = f"📌 Доп. вопрос 1:\n{first_q}"
    if examples_text:
        text_to_send += "\n\n" + examples_text

    await call.message.answer(text_to_send)



@router.callback_query(F.data.startswith("okey_DID_"))
async def did(call: types.CallbackQuery, session_maker: sessionmaker) -> None:
    DID = call.data[5:]
    await call.message.edit_text(
        await _("MSG_QUESTION_HINT", call.message.chat.id, session_maker) + "\n" +
        await _(DID, call.message.chat.id, session_maker)
    )
    msg = ""
    if DID == "DID_WOMEN" or "DID_MAN":
        msg = " Дай новое задание"
    await write_response_gpt(
        call.message,
        ((await _(DID, call.message.chat.id, session_maker)) + msg),
        session_maker
    )


@router.callback_query(F.data.startswith("hint_DID_NOT"))
async def did(call: types.CallbackQuery, session_maker: sessionmaker) -> None:
    hint = call.data[5:]
    await call.message.edit_text(
        await _("MSG_QUESTION_HINT", call.message.chat.id, session_maker) + "\n" +
        await _(hint, call.message.chat.id, session_maker)
    )
    await write_response_gpt(
        call.message,
        await _(hint, call.message.chat.id, session_maker),
        session_maker
    )


@router.callback_query(F.data.startswith("hint_WANT_HINT"))
async def did(call: types.CallbackQuery, session_maker: sessionmaker) -> None:
    hint = call.data[5:]
    await call.message.edit_text(
        await _("MSG_QUESTION_HINT", call.message.chat.id, session_maker) + "\n" +
        await _(hint, call.message.chat.id, session_maker)
    )
    # hint_markup = InlineKeyboardBuilder()
    # hint_markup.row(
    #     types.InlineKeyboardButton(
    #         text=await _("SCARY_SUGGEST", call.message.chat.id, session_maker),
    #         callback_data="problem_SCARY_SUGGEST"
    #     )
    # )
    # hint_markup.row(
    #     types.InlineKeyboardButton(
    #         text=await _("I_DO_NOT_WRITE", call.message.chat.id, session_maker),
    #         callback_data="problem_I_DO_NOT_WRITE"
    #     )
    # )
    # hint_markup.row(
    #     types.InlineKeyboardButton(
    #         text=await _("WANT_HINT", call.message.chat.id, session_maker),
    #         callback_data="problem_WANT_HINT"
    #     )
    # )
    # hint_markup.row(
    #     types.InlineKeyboardButton(
    #         text=await _("OTHER", call.message.chat.id, session_maker),
    #         callback_data="OTHER"
    #     )
    # )
    await write_response_gpt(
        call.message,
        await _(hint, call.message.chat.id, session_maker),
        session_maker
    )

@router.callback_query(F.data == "strategy_done")
async def strategy_done(call: types.CallbackQuery, session_maker: sessionmaker):
    await call.message.delete()

    strat = get_user_strategy(call.message.chat.id)
    if not strat:
        await call.answer("План не найден.")
        return

    strat['history'].append("done")
    strat['day_number'] += 1
    update_user_strategy(call.message.chat.id, strat['day_number'], history=strat['history'])

    await call.bot.send_chat_action(call.message.chat.id, "typing")
    await asyncio.sleep(2)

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

    # Сохраняем упрощённый вариант на следующий день,
    # но сейчас его не показываем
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

    await asyncio.sleep(2)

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

    # Проверяем, остались ли еще вопросы
    if answered_count >= len(questions):
        await message.answer("❗️ Ошибка: вопросы закончились.")
        return

    # Берём текущий вопрос и сохраняем ответ пользователя
    current_data = questions[answered_count]
    current_question = current_data.get("question", "").strip()
    answers[current_question] = message.text.strip()
    await state.update_data(extra_answers=answers)

    answered_count += 1

    # Если вопросов больше нет — переходим к генерации плана
    if answered_count >= len(questions):
        await message.answer("✅ Спасибо! Все ответы собраны. Генерирую план...")
        await state.set_state(CreateUserFSM.finish)
        await generate_and_send_plan(message, state, session_maker)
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


async def generate_and_send_plan(message, state: FSMContext, session_maker: sessionmaker):
    data = await state.get_data()

    user_text_block = (
        f"Имя: {data.get('name')}\n"
        f"Пол: {data.get('gender')}\n"
        f"Город: {data.get('city')}\n"
        f"Где практикует: {data.get('where_practicing')}\n"
        f"Были клиенты: {data.get('were_clients')}\n"
        f"Техника: {data.get('massage_technique')}\n"
        f"Навыки в соцсетях: {data.get('using_social')}\n"
    )
    extra_answers = data.get("extra_answers", {})
    for question, answer in extra_answers.items():
        user_text_block += f"{question}: {answer}\n"

    prompt = (
        "Ты профессиональный бизнес-консультант для массажистов. "
        "Составь персональный 30-дневный план заданий для развития массажного бизнеса. "
        "Каждое задание должно быть коротким и чётким, по шагам. "
        "Вот данные анкеты и уточнения:\n"
        f"{user_text_block}\n"
        "Верни список из 30 пунктов (по одному на каждый день) без лишнего текста."
    )

    completion = await client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )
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
