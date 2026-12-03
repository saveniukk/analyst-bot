"""Перетворює типи: числа, записані текстом -> числа; дати в різних форматах -> одна дата.

Працює за звітом профайлера: перетворює лише те, що профайлер визнав числом або датою.
"""
import pandas as pd
from profiler import digit_pattern


# числа

def convert_to_numbers(column):
    """'8,99' -> 8.99. Якщо після цього всі числа цілі, повертає цілі ('4000' -> 4000)."""
    with_dot = column.str.strip().str.replace(",", ".", regex=False)
    numbers = pd.to_numeric(with_dot, errors="coerce")

    all_whole = (numbers.dropna() % 1 == 0).all()
    if all_whole:
        numbers = numbers.astype("Int64")   # ціле число, яке допускає пропуски
    return numbers


# дати

def guess_day_first(values, separator):
    """Для '07.03.2026' визначає, що йде першим: день чи місяць.

    Повертає (day_first, is_sure). Впевнені, коли хоч одне число більше 12.
    """
    parts = values.str.split(separator, regex=False)
    first_numbers = parts.str[0].astype(int)
    second_numbers = parts.str[1].astype(int)

    if (first_numbers > 12).any():
        return True, True      # 25.03.2026: перше число не може бути місяцем
    if (second_numbers > 12).any():
        return False, True     # 03.25.2026: друге число не може бути місяцем
    return True, False         # усі числа <= 12: невідомо, припускаємо "день першим"


def build_date_format(pattern, values):
    """Перетворює шаблон з цифр на формат для pandas.

    '0000-00-00 00:00' -> ('%Y-%m-%d %H:%M', True)
    Друге значення: чи впевнені ми в порядку дня й місяця.
    """
    date_part, _, time_part = pattern.partition(" ")
    separator = next(char for char in date_part if char != "0")

    is_sure = True
    if date_part.startswith("0000"):
        date_format = f"%Y{separator}%m{separator}%d"            # рік першим: 2026-03-07
    else:
        date_values = values.str.split(" ").str[0]
        day_first, is_sure = guess_day_first(date_values, separator)
        day, month = ("%d", "%m") if day_first else ("%m", "%d")
        date_format = f"{day}{separator}{month}{separator}%Y"    # рік останнім: 07.03.2026

    if not time_part:
        return date_format, is_sure

    time_codes = ["%H", "%M", "%S"][: len(time_part.split(":"))]
    return f"{date_format} {':'.join(time_codes)}", is_sure


def convert_to_dates(column, date_formats, notes):
    """Розбирає кожен формат окремо й збирає все в одну колонку дат."""
    patterns_of_values = column.map(digit_pattern)
    result = pd.Series(pd.NaT, index=column.index, dtype="datetime64[ns]")

    for pattern in date_formats:
        values = column[patterns_of_values == pattern].str.strip()
        date_format, is_sure = build_date_format(pattern, values)
        result.loc[values.index] = pd.to_datetime(values, format=date_format, errors="coerce")

        if not is_sure:
            notes.append(f"формат {pattern}: незрозуміло, день чи місяць іде першим (припустили день)")
    return result


# збірка

def convert_types(df, table_report):
    """Повертає (таблиця з правильними типами, журнал). Потрібен звіт профайлера."""
    df = df.copy()
    log = {"числа": [], "дати": [], "попередження": []}

    for name, report in table_report["columns"].items():
        if report.get("numeric_as_text"):
            df[name] = convert_to_numbers(df[name])
            log["числа"].append(name)

        elif "date_formats" in report:
            df[name] = convert_to_dates(df[name], report["date_formats"], log["попередження"])
            log["дати"].append(name)

            not_parsed = int(df[name].isna().sum() - report["missing"])
            if not_parsed > 0:
                log["попередження"].append(f"{name}: {not_parsed} значень не вдалось розібрати як дату")

    return df, log