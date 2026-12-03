"""Тести автоматичної розвідки даних (EDA)."""
import pandas as pd
import pytest

from eda import explore_table


@pytest.fixture
def mixed_table():
    """Таблиця з колонками всіх видів: ідентифікатор, два числа, дата й текст."""
    return pd.DataFrame({
        # повторюється, тому за значеннями не схожа на ключ, але має id у назві
        "parcel_id": pd.array([1, 1, 2, 2], dtype="Int64"),
        "length": [1.0, 2.0, 3.0, 4.0],
        "weight": [2.0, 4.0, 6.0, 8.0],   # рівно вдвічі більше за length
        "shipped": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"]),
        "colour": ["red", "blue", "red", "red"],
    })


def test_explore_table_counts_rows(mixed_table):
    """Звіт містить кількість рядків таблиці."""
    report = explore_table(mixed_table)

    assert report["rows"] == 4


@pytest.mark.parametrize(
    "column_name, expected_kind",
    [
        ("parcel_id", "id"),
        ("length", "number"),
        ("shipped", "date"),
        ("colour", "text"),
    ],
    ids=["id_by_name", "number", "date", "text"],
)
def test_explore_table_detects_column_kind(mixed_table, column_name, expected_kind):
    """Кожна колонка отримує правильний вид."""
    report = explore_table(mixed_table)

    assert report["columns"][column_name]["kind"] == expected_kind


def test_explore_table_finds_perfect_correlation(mixed_table):
    """weight = 2 * length, тому між ними кореляція 1.0."""
    report = explore_table(mixed_table)

    assert report["strongest_correlations"] == [{"columns": ("length", "weight"), "correlation": 1.0}]
