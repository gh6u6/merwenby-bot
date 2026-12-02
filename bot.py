import asyncio
import os
import time
from collections import OrderedDict
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType, ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, ReactionTypeCustomEmoji, ReactionTypeEmoji, ReplyParameters

TOKEN = os.environ["BOT_TOKEN"]         # токен от @BotFather
OWNER_ID = int(os.environ["OWNER_ID"])  # id того, кому приходят сообщения

# id кастомных эмодзи (необязательно): задаются переменными окружения на хостинге
CHECK_EMOJI_ID = os.getenv("CHECK_EMOJI_ID", "5352543253939910669")        # галочка в «ответ отправлен» (по умолчанию ✔️)
REACTION_EMOJI_ID = os.getenv("REACTION_EMOJI_ID", "5255861796350224063")  # реакция на сообщение человека (по умолчанию 🖤)

bot = Bot(TOKEN)
dp = Dispatcher()
last_sent: dict[int, float] = {}

WELCOME_TEXT = (
    "цифровой след ♡︎\n\n"
    "все мои странички собраны здесь: жми «Open» внизу.\n"
    "а ещё можешь написать мне сюда, я прочитаю. "
    "сообщение придёт с твоим именем в telegram ♡︎"
)

# сообщение у владельца -> (чат автора, id исходного сообщения), чтобы ответ шёл реплаем
reply_map: "OrderedDict[int, tuple[int, int]]" = OrderedDict()
MAX_MAP = 5000


def remember(owner_msg_id: int, chat_id: int, orig_id: int):
    reply_map[owner_msg_id] = (chat_id, orig_id)
    while len(reply_map) > MAX_MAP:
        reply_map.popitem(last=False)


def header(u) -> str:
    # имя - ссылка на профиль (из неё бот берёт id после перезапуска), id в <code> копируется по нажатию
    return f'от <a href="tg://user?id={u.id}">{escape(u.full_name)}</a>\n<code>{u.id}</code>'


def sender_id(msg: Message):
    for ent in (msg.entities or msg.caption_entities or []):
        if ent.type == "text_mention" and ent.user:
            return ent.user.id
        if ent.type == "text_link" and ent.url and ent.url.startswith("tg://user?id="):
            return int(ent.url.split("=")[1])
    return None


async def confirm(m: Message):
    """«Ваш ответ отправлен успешно» реплаем на сообщение (и человеку, и владельцу)."""
    if CHECK_EMOJI_ID:
        try:
            await m.reply(
                f'<tg-emoji emoji-id="{CHECK_EMOJI_ID}">✔️</tg-emoji> Ваш ответ отправлен успешно',
                parse_mode=ParseMode.HTML,
            )
            return
        except Exception:
            pass
    await m.reply("✔️ Ваш ответ отправлен успешно")


async def react(m: Message):
    """Реакция на сообщение человека: кастомная, если получится, иначе 🖤, иначе ❤."""
    options = []
    if REACTION_EMOJI_ID:
        options.append(ReactionTypeCustomEmoji(custom_emoji_id=REACTION_EMOJI_ID))
    options.append(ReactionTypeEmoji(emoji="🖤"))
    options.append(ReactionTypeEmoji(emoji="❤"))  # запасной, если 🖤 не разрешён как реакция
    for r in options:
        try:
            await m.react([r])
            return
        except Exception:
            continue


@dp.message(CommandStart())
async def start(m: Message):
    await m.answer(WELCOME_TEXT)


# владелец отвечает реплаем на сообщение, ответ приходит автору тоже реплаем
@dp.message(F.chat.type == ChatType.PRIVATE, F.from_user.id == OWNER_ID, F.reply_to_message)
async def owner_reply(m: Message):
    src = m.reply_to_message
    chat_id, orig_id = reply_map.get(src.message_id) or (sender_id(src), None)
    if chat_id is None:
        await m.answer("ответь реплаем на сообщение от человека")
        return
    params = (
        ReplyParameters(message_id=orig_id, allow_sending_without_reply=True)
        if orig_id else None
    )
    try:
        await m.copy_to(chat_id, reply_parameters=params)
    except Exception:
        await m.answer("не получилось отправить, возможно, человек заблокировал бота")
        return
    await confirm(m)


# помощник: владелец присылает кастомные эмодзи, бот отвечает их id
@dp.message(F.chat.type == ChatType.PRIVATE, F.from_user.id == OWNER_ID, ~F.reply_to_message)
async def emoji_ids(m: Message):
    ids = [e.custom_emoji_id for e in (m.entities or []) if e.type == "custom_emoji"]
    if ids:
        await m.reply("\n".join(f"<code>{i}</code>" for i in ids), parse_mode=ParseMode.HTML)


# сообщения от всех остальных уходят владельцу вместе с именем отправителя
@dp.message(F.chat.type == ChatType.PRIVATE, F.from_user.id != OWNER_ID)
async def incoming(m: Message):
    now = time.time()
    if now - last_sent.get(m.from_user.id, 0) < 3:  # защита от спама
        return
    last_sent[m.from_user.id] = now

    head = header(m.from_user)
    if m.text:
        sent = await bot.send_message(
            OWNER_ID, f"{head}\n\n<blockquote>{escape(m.text)}</blockquote>", parse_mode=ParseMode.HTML
        )
        remember(sent.message_id, m.chat.id, m.message_id)
    else:
        caption = head + (f"\n\n<blockquote>{escape(m.caption)}</blockquote>" if m.caption else "")
        try:
            sent = await m.copy_to(OWNER_ID, caption=caption, parse_mode=ParseMode.HTML)
            remember(sent.message_id, m.chat.id, m.message_id)
        except Exception:
            first = await bot.send_message(OWNER_ID, head, parse_mode=ParseMode.HTML)
            sent = await m.copy_to(OWNER_ID)
            remember(first.message_id, m.chat.id, m.message_id)
            remember(sent.message_id, m.chat.id, m.message_id)

    await confirm(m)  # человеку: «Ваш ответ отправлен успешно»
    await react(m)


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
