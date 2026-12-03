"""Спільні допоміжні функції й фікстури для тестів.

Усі дані в тестах штучні й створюються прямо в тестах. Тести не звертаються до Gemini чи Telegram.
"""
import pytest

import llm


class FakeModel:
    """Підроблена модель: замість запиту до Gemini повертає заздалегідь задані відповіді по черзі.

    Має ту саму сигнатуру, що й llm.ask_json(prompt, schema_class), тому її можна передати
    в параметр ask. Усі отримані промпти зберігаються в self.prompts, щоб тест міг їх перевірити.
    """

    def __init__(self, answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt, schema_class):
        self.prompts.append(prompt)
        return self.answers.pop(0)


@pytest.fixture
def fake_model():
    """Повертає функцію, що створює FakeModel з переданих відповідей: fake_model(answer1, answer2)."""
    def make(*answers):
        return FakeModel(answers)
    return make


@pytest.fixture
def write_csv(tmp_path):
    """Повертає функцію, що записує CSV-текст у файл у tmp_path і повертає шлях до нього.

    write_csv("a;b\\n1;2\\n", encoding="cp1251", name="data.csv")
    """
    def write(text, encoding="utf-8", name="data.csv"):
        path = tmp_path / name
        path.write_text(text, encoding=encoding)
        return path
    return write


@pytest.fixture(autouse=True)
def clear_resting_models():
    """Очищає llm.resting_until перед кожним тестом і після нього.

    Інакше модель, яку один тест «відправив на відпочинок» (помилка 429), пропускалась би в іншому.
    """
    llm.resting_until.clear()
    yield
    llm.resting_until.clear()
