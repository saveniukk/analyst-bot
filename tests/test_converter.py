"""Тести перетворення типів: текст -> числа й дати."""
import pandas as pd

from converter import convert_types
from profiler import profile_table


def convert(table):
    """Перетворює типи так само, як у пайплайні: спершу звіт профайлера, потім convert_types."""
    converted_table, log = convert_types(table, profile_table(table))
    return converted_table


def test_convert_types_turns_text_with_decimal_comma_into_numbers():
    """«3,5» і «2,25» стають дробовими числами."""
    table_with_text_numbers = pd.DataFrame({"weight": ["3,5", "10", "2,25"]})

    converted_table = convert(table_with_text_numbers)

    assert converted_table["weight"].tolist() == [3.5, 10.0, 2.25]


def test_convert_types_turns_whole_numbers_into_int64():
    """Колонка-ідентифікатор з цілими числами стає типом Int64."""
    table_with_ids = pd.DataFrame({"parcel_id": ["101", "102", "103"]})

    converted_table = convert(table_with_ids)

    assert str(converted_table["parcel_id"].dtype) == "Int64"


def test_convert_types_parses_day_month_year_dates():
    """Дати у форматі день.місяць.рік розпізнаються (25 не може бути місяцем, тож день першим)."""
    table_with_dates = pd.DataFrame({"delivered": ["07.03.2026", "25.03.2026"]})

    converted_table = convert(table_with_dates)

    assert converted_table["delivered"].tolist() == [pd.Timestamp("2026-03-07"), pd.Timestamp("2026-03-25")]


def test_convert_types_parses_iso_dates():
    """Дати у форматі рік-місяць-день стають датами."""
    table_with_dates = pd.DataFrame({"delivered": ["2026-01-31", "2026-02-01"]})

    converted_table = convert(table_with_dates)

    assert pd.api.types.is_datetime64_any_dtype(converted_table["delivered"])


def test_convert_types_keeps_unrecognised_column_as_text():
    """Колонка зі словами не схожа ні на числа, ні на дати й лишається текстом."""
    table_with_words = pd.DataFrame({"colour": ["red", "green", "blue"]})

    converted_table = convert(table_with_words)

    assert pd.api.types.is_string_dtype(converted_table["colour"])
    assert converted_table["colour"].tolist() == ["red", "green", "blue"]
