"""Тести пошуку підозрілих значень (нічого не змінюється, лише звіт)."""
import pandas as pd
import pytest

from checker import find_dates_outside_main_period, find_suspicious_values


def test_find_suspicious_values_reports_negative_and_zero_numbers():
    """Від'ємні й нульові числа рахуються окремо."""
    table_with_prices = pd.DataFrame({"price": [-1.0, 0.0, 5.0, 7.0]})

    suspicious = find_suspicious_values(table_with_prices)

    assert suspicious["zero_or_negative"] == {"price": {"negative": 1, "zero": 1}}


def test_find_suspicious_values_reports_repeated_key():
    """Колонка майже з унікальних цілих (схожа на ключ) має один повтор."""
    # 9 різних значень з 10: колонка схожа на ключ, але 18 повторюється
    table_with_tickets = pd.DataFrame({
        "ticket": pd.array([10, 11, 12, 13, 14, 15, 16, 17, 18, 18], dtype="Int64"),
    })

    suspicious = find_suspicious_values(table_with_tickets)

    assert suspicious["duplicate_keys"] == {"ticket": 1}


def test_find_dates_outside_main_period_flags_far_date_in_dense_series():
    """У щоденному ряду за січень 2026 дата з 2019 року позначається як відірвана."""
    january_days = pd.date_range("2026-01-01", "2026-01-12", freq="D")   # 12 днів поспіль
    far_date = pd.DatetimeIndex(["2019-05-01"])
    dates = pd.Series(january_days.append(far_date))

    problem = find_dates_outside_main_period(dates)

    assert problem["before_period"] == 1
    assert problem["after_period"] == 0


@pytest.mark.parametrize(
    "date_texts",
    [
        ["2026-01-01", "2026-01-02", "2019-01-01"],
        ["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01", "2026-05-01", "2026-06-01",
         "2026-07-01", "2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01", "2026-12-01"],
    ],
    ids=["too_short_series", "monthly_series"],
)
def test_find_dates_outside_main_period_no_false_alarm(date_texts):
    """Короткий ряд (замало днів) і рівномірний помісячний ряд не дають спрацювань."""
    dates = pd.Series(pd.to_datetime(date_texts))

    problem = find_dates_outside_main_period(dates)

    assert problem is None
