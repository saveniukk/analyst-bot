"""Шукає підозрілі значення. Нічого не змінює й не видаляє, лише складає звіт.

Рішення, що робити з підозрілими значеннями, приймає людина.
"""
import pandas as pd

# Проміжок між датами вважаємо "розривом", якщо він у стільки разів більший за ТИПОВИЙ
GAP_FACTOR = 5
# Менше різних днів, ніж це, замало, щоб судити, який період нормальний
MIN_UNIQUE_DAYS = 10
# Колонка схожа на ключ (id), якщо майже всі її значення унікальні
KEY_UNIQUE_SHARE = 0.9


def find_zero_and_negative_numbers(df):
    found = {}
    for name in df.columns:
        if not pd.api.types.is_numeric_dtype(df[name]):
            continue

        negative = int((df[name] < 0).sum())
        zero = int((df[name] == 0).sum())
        if negative or zero:
            found[name] = {"negative": negative, "zero": zero}
    return found


def find_dates_outside_main_period(column):
    """Знаходить дати, відірвані від основного масиву даних.

    Ідея: дати утворюють "острівці", між якими є розриви. Розрив = проміжок, значно більший
    за типовий проміжок у цій самій колонці. Основний період = острівець з найбільшою
    кількістю записів. Усе поза ним підозріле.

    Поріг рахується з самої колонки, тому однаково працює для щоденних, тижневих
    і місячних даних. Повертає None, якщо підозрілих дат нема або днів замало.
    """
    days = column.dropna().dt.normalize()
    records_per_day = days.value_counts().sort_index()

    if len(records_per_day) < MIN_UNIQUE_DAYS:
        return None

    gaps_in_days = records_per_day.index.to_series().diff().dt.days
    gap_limit = GAP_FACTOR * gaps_in_days.median()

    island_of_day = (gaps_in_days > gap_limit).cumsum().to_numpy()   # номер острівця для кожного дня
    records_per_island = records_per_day.groupby(island_of_day).sum()
    main_island = records_per_island.idxmax()

    main_days = records_per_day.index[island_of_day == main_island]
    first_day, last_day = main_days.min(), main_days.max()

    before = int((days < first_day).sum())
    after = int((days > last_day).sum())
    if before == 0 and after == 0:
        return None

    return {
        "main_period": (first_day.date(), last_day.date()),
        "before_period": before,
        "after_period": after,
    }


def find_duplicate_keys(df):
    found = {}
    for name in df.columns:
        if not pd.api.types.is_integer_dtype(df[name]):
            continue

        values = df[name].dropna()
        if len(values) == 0 or values.nunique() / len(values) < KEY_UNIQUE_SHARE:
            continue   # значення повторюються самі по собі: це не ключ

        repeated = len(values) - values.nunique()
        if repeated:
            found[name] = repeated
    return found


def find_suspicious_values(df):
    date_problems = {}
    for name in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[name]):
            problem = find_dates_outside_main_period(df[name])
            if problem:
                date_problems[name] = problem

    return {
        "zero_or_negative": find_zero_and_negative_numbers(df),
        "dates_outside_period": date_problems,
        "duplicate_keys": find_duplicate_keys(df),
    }