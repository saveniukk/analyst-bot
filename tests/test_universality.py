"""Повний шлях на таблиці з зовсім іншими (зокрема кириличними) колонками.

Доказ того, що інструмент не прив'язаний до конкретних таблиць: жодна назва колонки
ніде в коді не записана заздалегідь.
"""
import pandas as pd
import pytest

from eda import explore_table
from facts import collect_facts, format_facts
from pipeline import prepare_table
from summary import ExecutiveSummary, SummaryPoint, make_summary

# Брудні дані: пробіли, «N/A», десяткові коми, дати день.місяць.рік і повний дублікат останнього рядка
ORDERS_CSV = (
    "Номер id;Місто;Сума;Дата замовлення\n"
    "1;Київ;120,50;03.01.2026\n"
    "2; Львів ;80;04.01.2026\n"
    "3;Київ;N/A;05.01.2026\n"
    "4;Одеса;200,25;06.01.2026\n"
    "5;Львів;95;17.01.2026\n"
    "6;Київ;150;18.01.2026\n"
    "6;Київ;150;18.01.2026\n"
)


@pytest.fixture
def orders_table(write_csv):
    """Очищена таблиця замовлень після prepare_table (файл у cp1251, як часто буває у Windows)."""
    path = write_csv(ORDERS_CSV, encoding="cp1251", name="Замовлення.csv")
    return prepare_table(path)["table"]


def test_prepare_table_handles_cyrillic_columns(orders_table):
    """Таблиця з кириличними колонками читається й чиститься: 7 рядків -> 6 (дублікат видалено)."""
    assert list(orders_table.columns) == ["Номер id", "Місто", "Сума", "Дата замовлення"]
    assert len(orders_table) == 6


@pytest.mark.parametrize(
    "column_name, expected_kind",
    [
        ("Номер id", "id"),
        ("Місто", "text"),
        ("Сума", "number"),
        ("Дата замовлення", "date"),
    ],
    ids=["id", "city_text", "amount_number", "order_date"],
)
def test_explore_table_detects_kinds_of_cyrillic_columns(orders_table, column_name, expected_kind):
    """Після очищення кожна кирилична колонка має правильний вид."""
    report = explore_table(orders_table)

    assert report["columns"][column_name]["kind"] == expected_kind


def test_collect_facts_mentions_cyrillic_columns(orders_table):
    """Факти згадують пропуск у колонці «Сума»."""
    facts_text = format_facts(collect_facts({"Замовлення": orders_table}))

    assert "«Замовлення.Сума»: 1 порожніх значень (16.7% рядків)." in facts_text


def test_make_summary_works_with_cyrillic_columns(orders_table, fake_model):
    """Підсумок з підробленою моделлю проходить перевірку чисел за фактами."""
    # F1: «Таблиця «Замовлення»: 6 рядків, 4 колонок.»
    point = SummaryPoint(text="У таблиці 6 замовлень.", fact_ids=["F1"])
    ask = fake_model(ExecutiveSummary(headline="Огляд замовлень", points=[point]))

    result = make_summary({"Замовлення": orders_table}, ask=ask)

    assert result["points"] == [{"text": "У таблиці 6 замовлень.", "fact_ids": ["F1"]}]
    assert result["rejected"] == []
