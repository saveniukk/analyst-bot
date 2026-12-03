"""Тести повного шляху від брудного CSV до очищеної таблиці."""
import pandas as pd
import pytest

from pipeline import prepare_table, table_name_from_filename

# Пробіли навколо « Lamp », «null» у ціні, десяткова кома, дати день.місяць.рік і повний дублікат рядка 3
DIRTY_CSV = (
    "item_id;title;price;sold_on\n"
    "1; Lamp ;12,50;07.03.2026\n"
    "2;Chair;null;25.03.2026\n"
    "3;Desk;40;01.04.2026\n"
    "3;Desk;40;01.04.2026\n"
)


@pytest.fixture
def prepared(write_csv):
    """Результат prepare_table для брудного CSV."""
    return prepare_table(write_csv(DIRTY_CSV))


def test_prepare_table_removes_duplicate_row(prepared):
    """Повний дублікат видалено: з 4 рядків лишилось 3."""
    cleaned_table = prepared["table"]

    assert len(cleaned_table) == 3


def test_prepare_table_fills_cleaning_log(prepared):
    """Журнал чистки містить пробіли, null-рядки й дублікати."""
    cleaning_log = prepared["cleaning_log"]

    assert cleaning_log["пробілів прибрано"] == 1
    assert cleaning_log["null-рядків замінено на пропуск"] == 1
    assert cleaning_log["дублікатів видалено"] == 1


def test_prepare_table_converts_id_to_integer(prepared):
    """Колонка item_id стає цілим числом Int64."""
    cleaned_table = prepared["table"]

    assert str(cleaned_table["item_id"].dtype) == "Int64"


def test_prepare_table_converts_price_with_comma_to_float(prepared):
    """Ціна з десятковою комою стає дробовим числом, а null стає пропуском."""
    price = prepared["table"]["price"]

    assert price.iloc[0] == 12.5
    assert pd.isna(price.iloc[1])


def test_prepare_table_converts_dates(prepared):
    """Колонка sold_on стає датою."""
    sold_on = prepared["table"]["sold_on"]

    assert sold_on.iloc[1] == pd.Timestamp("2026-03-25")


def test_prepare_table_strips_spaces_in_text(prepared):
    """Текстова колонка лишається текстом, але без зайвих пробілів."""
    title = prepared["table"]["title"]

    assert title.tolist() == ["Lamp", "Chair", "Desk"]


@pytest.mark.parametrize(
    "filename, expected_name",
    [
        ("users (1).csv", "users_1"),
        ("2024 report.csv", "table_2024_report"),
        ("sales-data.CSV", "sales_data"),
    ],
    ids=["copy_number_in_brackets", "starts_with_digit", "dash_and_upper_extension"],
)
def test_table_name_from_filename_gives_valid_variable_name(filename, expected_name):
    """Ім'я файлу перетворюється на зручне ім'я змінної для коду."""
    table_name = table_name_from_filename(filename)

    assert table_name == expected_name
