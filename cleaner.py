"""Чистить пробіли, null-подібні рядки, дублікати, різні написання одного значення"""
import pandas as pd
from profiler import NULL_LIKE


def remove_duplicate_rows(df):
    rows_before = len(df)
    df = df.drop_duplicates()
    df = df.reset_index(drop=True)   # нумеруємо рядки заново, без "дірок" після видалених
    return df, rows_before - len(df)


def clean_basic(df):
    df = df.copy()
    log = {}

    text_cols = []
    for col in df.columns:
        if str(df[col].dtype) in ("object", "str", "string"):
            text_cols.append(col)

    # 1. зайві пробіли по краях: ' organic ' -> 'organic'
    fixed = 0
    for col in text_cols:
        old_values = df[col]
        new_values = old_values.str.strip()

        value_is_present = old_values.notna()         # True там, де це не пропуск
        value_changed = old_values != new_values      # True там, де strip щось змінив
        was_fixed = value_is_present & value_changed  # змінене І не пропуск

        fixed = fixed + was_fixed.sum()
        df[col] = new_values
    log["пробілів прибрано"] = int(fixed)

    # 2. 'null', 'NULL', 'none', '-' ... -> справжній пропуск
    replaced = 0
    for col in text_cols:
        lowercase_values = df[col].str.lower()
        is_null_like = lowercase_values.isin(NULL_LIKE)

        replaced = replaced + is_null_like.sum()
        df.loc[is_null_like, col] = pd.NA
    log["null-рядків замінено на пропуск"] = int(replaced)

    # 3. повні дублікати (після кроків 1-2, бо ' iOS' і 'iOS' тепер однакові)
    df, removed = remove_duplicate_rows(df)
    log["дублікатів видалено"] = removed

    return df, log


def merge_spelling_variants(df, table_report):
    """Об'єднує різні написання одного значення: 'ios', 'IOS' -> 'iOS'"""
    df = df.copy()
    merges = {}

    for column, report in table_report["columns"].items():
        for spellings in report.get("spelling_variants", []):
            counts = df[column].value_counts()
            main_spelling = max(spellings, key=lambda spelling: counts[spelling])

            for spelling in spellings:
                if spelling != main_spelling:
                    merges.setdefault(column, {})[spelling] = main_spelling

    for column, replacements in merges.items():
        df[column] = df[column].replace(replacements)

    return df, merges