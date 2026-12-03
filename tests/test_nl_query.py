"""Тести питань природною мовою: модель пише код, Python його перевіряє й виконує."""
import pandas as pd
import pytest

from nl_query import CodeAnswer, ask_question, describe_tables

GOOD_CODE = "result = shop['kilos'].sum()"
# import заборонено, тому цей код відхиляється перевіркою ще до запуску
BAD_CODE = "import os\nresult = 1"


@pytest.fixture
def shop_tables():
    """Одна маленька таблиця «shop» з текстовою колонкою, числовою й ідентифікатором."""
    shop = pd.DataFrame({
        "order_id": pd.array([50101, 50102, 50103, 50104], dtype="Int64"),
        "fruit": ["apple", "pear", "apple", "plum"],
        "kilos": [1.5, 2.5, 3.0, 3.0],   # дробові й з повтором, тому це число, а не id
    })
    return {"shop": shop}


def test_describe_tables_contains_table_columns_and_kinds(shop_tables):
    """Опис містить назву таблиці, назви колонок і їх види."""
    description = describe_tables(shop_tables)

    assert "Table `shop` (4 rows):" in description
    assert "  - order_id (id, dtype Int64)" in description
    assert "  - kilos (number, dtype float64, from 1.5 to 3.0)" in description


def test_describe_tables_does_not_contain_data_rows(shop_tables):
    """Значення ідентифікаторів (тобто окремі рядки даних) в опис не потрапляють."""
    description = describe_tables(shop_tables)

    assert "50102" not in description


def test_ask_question_returns_code_and_result(shop_tables, fake_model):
    """Правильний код з першої спроби дає результат, код і attempts = 1."""
    ask = fake_model(CodeAnswer(code=GOOD_CODE, explanation="Сума кілограмів."))

    answer = ask_question("Скільки кілограмів усього?", shop_tables, ask=ask)

    assert answer == {"code": GOOD_CODE, "explanation": "Сума кілограмів.",
                      "output": {"type": "value", "value": 10.0}, "attempts": 1}


def test_ask_question_succeeds_on_second_attempt(shop_tables, fake_model):
    """Перший код поганий, другий виправлений: відповідь отримано за 2 спроби."""
    ask = fake_model(
        CodeAnswer(code=BAD_CODE, explanation="Спроба 1."),
        CodeAnswer(code=GOOD_CODE, explanation="Спроба 2."),
    )

    answer = ask_question("Скільки кілограмів усього?", shop_tables, ask=ask)

    assert answer["attempts"] == 2
    assert answer["output"] == {"type": "value", "value": 10.0}


def test_ask_question_gives_error_after_two_bad_attempts(shop_tables, fake_model):
    """Обидві спроби погані: результату немає, є помилка й attempts = 2."""
    ask = fake_model(
        CodeAnswer(code=BAD_CODE, explanation="Спроба 1."),
        CodeAnswer(code=BAD_CODE, explanation="Спроба 2."),
    )

    answer = ask_question("Скільки кілограмів усього?", shop_tables, ask=ask)

    assert answer == {"code": BAD_CODE, "error": "Заборонена конструкція: Import", "attempts": 2}


def test_ask_question_retry_prompt_contains_previous_error(shop_tables, fake_model):
    """Другий промпт містить текст помилки першої спроби, щоб модель могла її виправити."""
    ask = fake_model(
        CodeAnswer(code=BAD_CODE, explanation="Спроба 1."),
        CodeAnswer(code=GOOD_CODE, explanation="Спроба 2."),
    )

    ask_question("Скільки кілограмів усього?", shop_tables, ask=ask)

    assert "Заборонена конструкція: Import" in ask.prompts[1]
