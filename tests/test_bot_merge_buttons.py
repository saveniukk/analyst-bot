"""Тести кнопок «Застосувати» / «Пропустити» для злиття значень, без справжнього Telegram.

Замість об'єктів Telegram використовуються прості підроблені класи, які лише запам'ятовують,
що бот надіслав. Модель теж підроблена (bot.suggest_value_merges).
"""
import asyncio

import pandas as pd
import pytest

import bot


class FakeMessage:
    """Повідомлення, на яке бот відповідає. Запам'ятовує тексти й кнопки відповідей."""

    def __init__(self):
        self.replies = []

    async def reply_text(self, text, parse_mode=None, reply_markup=None):
        self.replies.append({"text": text, "buttons": reply_markup})


class FakeQuery:
    """Натискання кнопки: містить callback_data цієї кнопки."""

    def __init__(self, data):
        self.data = data

    async def answer(self):
        pass

    async def edit_message_reply_markup(self, reply_markup=None):
        pass


class FakeUpdate:
    def __init__(self, message, query=None):
        self.effective_message = message
        self.callback_query = query


class FakeContext:
    def __init__(self):
        self.user_data = {}


def merge_suggestion(old_value, new_value):
    """Пропозиція злиття для колонки «country» у форматі suggest_value_merges."""
    return {"homeland": {"replacements": {old_value: new_value}, "rejected": []}}


def button_data(reply, position):
    """callback_data кнопки з відповіді бота: position 0 це «Застосувати», 1 це «Пропустити»."""
    return reply["buttons"].inline_keyboard[0][position].callback_data


def press(context, data):
    """Імітує натискання кнопки й повертає повідомлення з відповідями бота."""
    message = FakeMessage()
    asyncio.run(bot.handle_merge_choice(FakeUpdate(message, FakeQuery(data)), context))
    return message


@pytest.fixture
def two_offers(monkeypatch):
    """Дві таблиці й по одній пропозиції злиття для кожної. Повертає (context, перша, друга відповідь)."""
    suggestions_by_first_value = {
        "Україна": merge_suggestion("Україна", "UA"),
        "Polska": merge_suggestion("Polska", "PL"),
    }

    def fake_suggest(table):
        return suggestions_by_first_value[table["homeland"].iloc[0]]

    monkeypatch.setattr(bot, "suggest_value_merges", fake_suggest)

    context = FakeContext()
    context.user_data["tables"] = {
        "north": pd.DataFrame({"homeland": ["Україна", "UA"]}),
        "south": pd.DataFrame({"homeland": ["Polska", "PL"]}),
    }
    north_message = FakeMessage()
    south_message = FakeMessage()
    asyncio.run(bot.offer_value_merges(FakeUpdate(north_message), context, "north"))
    asyncio.run(bot.offer_value_merges(FakeUpdate(south_message), context, "south"))

    # остання відповідь у кожному повідомленні містить кнопки
    return context, north_message.replies[-1], south_message.replies[-1]


def test_two_offers_have_different_numbers(two_offers):
    """Пропозиції для двох таблиць мають різні номери в callback_data."""
    context, north_offer, south_offer = two_offers

    north_apply = button_data(north_offer, 0)
    south_apply = button_data(south_offer, 0)

    assert north_apply.startswith("merge:yes:")
    assert south_apply.startswith("merge:yes:")
    assert north_apply != south_apply


def test_apply_changes_only_its_own_table(two_offers):
    """«Застосувати» для першої пропозиції змінює лише першу таблицю."""
    context, north_offer, south_offer = two_offers

    press(context, button_data(north_offer, 0))

    assert context.user_data["tables"]["north"]["homeland"].tolist() == ["UA"]
    assert context.user_data["tables"]["south"]["homeland"].tolist() == ["Polska", "PL"]


def test_skip_changes_nothing(two_offers):
    """«Пропустити» залишає таблицю без змін."""
    context, north_offer, south_offer = two_offers

    press(context, button_data(north_offer, 1))

    assert context.user_data["tables"]["north"]["homeland"].tolist() == ["Україна", "UA"]


def test_second_press_says_offer_is_outdated(two_offers):
    """Повторне натискання тієї самої кнопки дає повідомлення, що пропозиція неактуальна."""
    context, north_offer, south_offer = two_offers
    press(context, button_data(north_offer, 0))

    second_press = press(context, button_data(north_offer, 0))

    assert second_press.replies[-1]["text"] == "Ці пропозиції вже неактуальні."
