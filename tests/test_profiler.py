"""Тести профайлера: що він знаходить у сирій таблиці."""
import pandas as pd

from profiler import profile_table


def profile_of_column(values):
    """Звіт профайлера для однієї колонки з назвою «sample»."""
    table = pd.DataFrame({"sample": values})
    return profile_table(table)["columns"]["sample"]


def test_profile_finds_null_like_strings():
    """null, N/A та «-» рахуються як null-подібні значення."""
    column_report = profile_of_column(["apple", "null", "N/A", "-"])

    assert column_report["null_like_strings"] == 3


def test_profile_finds_extra_spaces():
    """Значення з пробілами по краях рахуються."""
    column_report = profile_of_column([" apple", "pear ", "plum"])

    assert column_report["extra_spaces"] == 2


def test_profile_finds_numbers_written_as_text():
    """Колонка з текстом-числами позначається як числова, десяткові коми рахуються."""
    column_report = profile_of_column(["1", "2,5", "3"])

    assert column_report["numeric_as_text"] is True
    assert column_report["decimal_comma"] == 1


def test_profile_finds_different_date_formats():
    """Дати у двох різних форматах: профайлер показує обидва шаблони й скільки значень у кожному."""
    column_report = profile_of_column(["2026-01-05", "05.01.2026", "2026-02-01"])

    assert column_report["date_formats"] == {"0000-00-00": 2, "00.00.0000": 1}


def test_profile_finds_spelling_variants():
    """Kyiv, kyiv і KYIV розпізнаються як варіанти написання одного значення."""
    column_report = profile_of_column(["Kyiv", "kyiv", "KYIV", "Lviv"])

    assert column_report["spelling_variants"] == [["KYIV", "Kyiv", "kyiv"]]
