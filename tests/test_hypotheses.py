"""Тести гіпотез: перевірка чисел і питань для перевірки."""
import pandas as pd
import pytest

from hypotheses import Hypothesis, HypothesisList, format_hypotheses, make_hypotheses


@pytest.fixture
def hypotheses_result(fake_model):
    """Результат make_hypotheses, коли модель повертає одну добру й дві погані гіпотези."""
    # F1 для цієї таблиці: «Таблиця «garden»: 3 рядків, 1 колонок.»
    garden_table = pd.DataFrame({"plant": ["rose", "tulip", "lily"]})
    good = Hypothesis(statement="3 рядки замало для висновків.", fact_ids=["F1"],
                      check_question="Скільки рядків у таблиці garden?")
    invented_number = Hypothesis(statement="Троянд, можливо, 42.", fact_ids=["F1"],
                                 check_question="Скільки троянд у garden?")
    empty_question = Hypothesis(statement="Таблиця може бути неповною.", fact_ids=["F1"],
                                check_question="  ")
    ask = fake_model(HypothesisList(hypotheses=[good, invented_number, empty_question]))

    return make_hypotheses({"garden": garden_table}, ask=ask)


def test_make_hypotheses_keeps_only_valid_hypothesis(hypotheses_result):
    """Лишається тільки гіпотеза з підтвердженим числом і питанням для перевірки."""
    kept_statements = [hypothesis["statement"] for hypothesis in hypotheses_result["hypotheses"]]

    assert kept_statements == ["3 рядки замало для висновків."]


def test_make_hypotheses_rejects_with_reasons(hypotheses_result):
    """Дві погані гіпотези відхилено, і для кожної вказано причину."""
    rejected = hypotheses_result["rejected"]

    assert rejected == [
        {"text": "Троянд, можливо, 42.", "problems": ["число 42 не підтверджене фактами F1"]},
        {"text": "Таблиця може бути неповною.", "problems": ["немає питання для перевірки"]},
    ]


def test_format_hypotheses_explains_empty_result():
    """Якщо жодна гіпотеза не пройшла перевірку, користувач бачить зрозуміле повідомлення."""
    empty_result = {"hypotheses": [], "rejected": [], "facts": []}

    text = format_hypotheses(empty_result)

    assert text == "Жодна гіпотеза не пройшла перевірку чисел. Спробуйте ще раз."
