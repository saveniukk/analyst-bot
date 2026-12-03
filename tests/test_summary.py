"""Тести підсумку: розбір чисел у тексті й перевірка їх за фактами."""
import pandas as pd
import pytest

from summary import ExecutiveSummary, SummaryPoint, extract_numbers, find_problems, make_summary, number_is_supported

FACTS_BY_ID = {"F1": {"id": "F1", "text": "Частка повернень 51.4%.", "values": [51.4]}}


@pytest.mark.parametrize(
    "text",
    ["Дані з 2024 року", "Звіт від 2026-03-01", "Див. F3"],
    ids=["year", "date", "fact_reference"],
)
def test_extract_numbers_ignores_years_dates_and_fact_references(text):
    """Роки, дати й посилання на факти не вважаються числами."""
    numbers = extract_numbers(text)

    assert numbers == []


def test_extract_numbers_understands_decimal_comma():
    """«51,4» читається як 51.4 з одним знаком після коми."""
    numbers = extract_numbers("Частка 51,4%")

    assert numbers == [(51.4, 1)]


def test_extract_numbers_understands_space_as_thousands_separator():
    """«12 500» читається як одне число 12500, а не два."""
    numbers = extract_numbers("Усього 12 500 замовлень")

    assert numbers == [(12500.0, 0)]


@pytest.mark.parametrize(
    "number, decimals, expected",
    [
        (51.0, 0, True),
        (52.0, 0, False),
        (51.4, 1, True),
        (51.5, 1, False),
    ],
    ids=["51_is_rounded_51.4", "52_is_not", "exact_51.4", "51.5_is_not"],
)
def test_number_is_supported_respects_rounding(number, decimals, expected):
    """Ціле 51 може бути округленням 51.4, а 52 чи 51.5 ні."""
    supported = number_is_supported(number, decimals, [51.4])

    assert supported is expected


def test_number_is_supported_ignores_sign():
    """«Втрата 79.99» відповідає фактичному значенню -79.99."""
    supported = number_is_supported(79.99, 2, [-79.99])

    assert supported is True


def test_find_problems_catches_invented_fact_id():
    """Посилання на неіснуючий факт F9 є проблемою."""
    problems = find_problems("Частка 51,4%", ["F1", "F9"], FACTS_BY_ID)

    assert problems == ["посилання на неіснуючі факти: F9"]


def test_find_problems_catches_point_without_references():
    """Пункт без жодного посилання на факти є проблемою."""
    problems = find_problems("Усе добре", [], FACTS_BY_ID)

    assert problems == ["немає жодного посилання на факти"]


def test_find_problems_catches_number_missing_from_facts():
    """Число 60, якого немає у факті F1, є проблемою."""
    problems = find_problems("Частка 60%", ["F1"], FACTS_BY_ID)

    assert problems == ["число 60 не підтверджене фактами F1"]


def test_make_summary_keeps_good_points_and_rejects_bad_ones(fake_model):
    """Пункт із правильним числом лишається, пункт із вигаданим числом відхиляється."""
    # F1 для цієї таблиці: «Таблиця «garden»: 3 рядків, 1 колонок.»
    garden_table = pd.DataFrame({"plant": ["rose", "tulip", "lily"]})
    good_point = SummaryPoint(text="У таблиці 3 рядки.", fact_ids=["F1"])
    bad_point = SummaryPoint(text="У таблиці 999 рядків.", fact_ids=["F1"])
    model_answer = ExecutiveSummary(headline="Огляд саду", points=[good_point, bad_point])
    ask = fake_model(model_answer)

    result = make_summary({"garden": garden_table}, ask=ask)

    assert result["points"] == [{"text": "У таблиці 3 рядки.", "fact_ids": ["F1"]}]
    assert result["rejected"] == [{"text": "У таблиці 999 рядків.",
                                   "problems": ["число 999 не підтверджене фактами F1"]}]
