from datetime import datetime

from aiogram import Bot, types
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.orm import sessionmaker

from bot.db.requests import get_all_user, update_user
from bot.db.schemas.users import UserPatch
from bot.translations import _, update_MSG_QUESTION_HINT


from bot.handlers.strategy_storage import get_user_strategy, update_user_strategy

async def send_message_cron(bot: Bot, session_maker: sessionmaker):
    users = await get_all_user(session_maker=session_maker)
    for user in users:
        strat = get_user_strategy(user.chat_id)
        if not strat:
            continue
        day = strat['day_number']
        if day >= len(strat['plan']):
            continue  # План закончился

        step = strat['plan'][day]
        markup = InlineKeyboardBuilder()
        markup.row(
            types.InlineKeyboardButton(text="✅ Сделал", callback_data="strategy_done")
        )
        markup.row(
            types.InlineKeyboardButton(text="❌ Не сделал", callback_data="strategy_fail")
        )
        markup.row(
            types.InlineKeyboardButton(text="🤔 Хочу подсказку", callback_data="strategy_hint")
        )

        try:
            await bot.send_message(
                user.chat_id,
                f"День {day+1} из 30:\n\n{step}\n\nНапиши что у тебя получилось и я тебе помогу улучшить",
                reply_markup=markup.as_markup()
            )
        except Exception as e:
            print(e)
            continue