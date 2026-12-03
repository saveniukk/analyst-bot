"""Тести надсилання відповіді: довгий текст ділиться на частини, кнопки лише під останньою."""
import asyncio

import bot


class FakeMessage:
    """Повідомлення, на яке бот відповідає. Запам'ятовує тексти й кнопки відповідей."""

    def __init__(self):
        self.replies = []

    async def reply_text(self, text, parse_mode=None, reply_markup=None):
        self.replies.append({"text": text, "buttons": reply_markup})


class FakeUpdate:
    def __init__(self, message):
        self.effective_message = message


# Два рядки по 2000 символів разом довші за ліміт MAX_CHUNK_LENGTH = 3000, тож вийде дві частини
LONG_TEXT = "a" * 2000 + "\n" + "b" * 2000
BUTTONS = "кнопки"   # бот лише передає це значення в reply_text, тож підійде будь-який об'єкт


def test_reply_splits_long_text_into_two_messages():
    """Текст, довший за ліміт, надсилається двома повідомленнями."""
    message = FakeMessage()

    asyncio.run(bot.reply(FakeUpdate(message), LONG_TEXT, buttons=BUTTONS))

    assert len(message.replies) == 2


def test_reply_attaches_buttons_only_to_last_message():
    """Кнопки є лише під останньою частиною, перша частина без кнопок."""
    message = FakeMessage()

    asyncio.run(bot.reply(FakeUpdate(message), LONG_TEXT, buttons=BUTTONS))

    assert message.replies[0]["buttons"] is None
    assert message.replies[1]["buttons"] == BUTTONS


def test_reply_short_text_keeps_buttons():
    """Короткий текст іде одним повідомленням разом із кнопками."""
    message = FakeMessage()

    asyncio.run(bot.reply(FakeUpdate(message), "Коротко", buttons=BUTTONS))

    assert message.replies == [{"text": "Коротко", "buttons": BUTTONS}]
