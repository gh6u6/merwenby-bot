import asyncio
import os
import re
import time

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

TOKEN = os.environ["BOT_TOKEN"]            # токен от @BotFather
OWNER_ID = int(os.environ["OWNER_ID"])     # id того, кому приходят сообщения
APP_URL = os.getenv("APP_URL", "https://t.me/merwenbybot/app")

bot = Bot(TOKEN)
dp = Dispatcher()
last_sent: dict[int, float] = {}


def open_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="открыть", url=APP_URL)]]
    )


@dp.message(CommandStart())
async def start(m: Message):
    await m.answer(
        "цифровой след ♡︎\n\n"
        "можешь написать мне прямо здесь. "
        "сообщение придёт с твоим именем и ником в telegram.",
        reply_markup=open_kb(),
    )


# владелец отвечает реплаем на пришедшее сообщение, ответ уходит автору
@dp.message(F.chat.type == ChatType.PRIVATE, F.from_user.id == OWNER_ID, F.reply_to_message)
async def owner_reply(m: Message):
    src = m.reply_to_message
    found = re.search(r"id:(\d+)", src.text or src.caption or "")
    if not found:
        await m.answer("ответь реплаем на сообщение, которое пришло от человека")
        return
    try:
        await m.copy_to(int(found.group(1)))
    except Exception:
        await m.answer("не получилось отправить, возможно, человек заблокировал бота")


# сообщения от всех остальных уходят владельцу вместе с именем отправителя
@dp.message(F.chat.type == ChatType.PRIVATE, F.from_user.id != OWNER_ID)
async def incoming(m: Message):
    now = time.time()
    if now - last_sent.get(m.from_user.id, 0) < 3:  # защита от спама
        return
    last_sent[m.from_user.id] = now

    u = m.from_user
    handle = f"@{u.username}" if u.username else "без ника"
    header = f"от {u.full_name} ({handle}) id:{u.id}"

    if m.text:
        await bot.send_message(OWNER_ID, f"{header}\n\n{m.text}")
    else:
        try:
            await m.copy_to(OWNER_ID, caption=f"{header}\n\n{m.caption or ''}".strip())
        except Exception:
            await bot.send_message(OWNER_ID, header)
            await m.copy_to(OWNER_ID)

    await m.answer("отправлено ♡︎")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
