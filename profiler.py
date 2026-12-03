"""Універсальний профайлер таблиці: знаходить проблеми в будь-якому DataFrame.

Профайлер лише діагностує: нічого не виправляє, тільки складає звіт.
"""
import re
import pandas as pd

# Значення, які означають "пропуск"
NULL_LIKE = {"", "null", "none", "nan", "n/a", "na", "-"}

# Якщо така частка значень колонки схожа на число, вважаємо колонку числовою
NUMERIC_SHARE = 0.9
# Дат у колонці має бути небагато різних шаблонів, інакше це не дата
MAX_DATE_PATTERNS = 6
# Варіанти написання шукаємо лише в колонках з обмеженим набором значень
MAX_UNIQUE_FOR_VARIANTS = 60


def digit_pattern(value):
    """Замінює кожну цифру у даті на 0, наприклад '2026-03-07' -> '0000-00-00'. Так видно формат дати."""
    return re.sub(r"\d", "0", str(value))


def is_text_column(column):
    return str(column.dtype) in ("object", "str", "string")

def count_null_like(stripped):
    return int(stripped.str.lower().isin(NULL_LIKE).sum())


def count_extra_spaces(text, stripped):
    return int((text != stripped).sum())


def find_numbers_written_as_text(stripped):
    with_dot = stripped.str.replace(",", ".", regex=False)
    as_numbers = pd.to_numeric(with_dot, errors="coerce")

    if len(stripped) == 0 or as_numbers.notna().mean() <= NUMERIC_SHARE:
        return None

    return {
        "numeric_as_text": True,
        "decimal_comma": int(stripped.str.contains(",", regex=False).sum()),
        "negative": int((as_numbers < 0).sum()),
    }


def find_date_formats(stripped):
    patterns = stripped.map(digit_pattern).value_counts()

    if len(patterns) == 0 or len(patterns) > MAX_DATE_PATTERNS:
        return None

    looks_like_date = patterns.index.str.contains(r"0000.*[-./]|[-./].*0000").any()
    return patterns.to_dict() if looks_like_date else None


def find_spelling_variants(text, stripped):
    same_value_key = stripped.str.lower().str.replace(r"[\s\-]+", "_", regex=True)
    spellings_by_key = text.groupby(same_value_key).agg(lambda values: sorted(set(values)))
    return [spellings for spellings in spellings_by_key if len(spellings) > 1]


# збірка звіту

def profile_column(column):
    report = {
        "dtype": str(column.dtype),
        "missing": int(column.isna().sum()),
        "unique": int(column.nunique()),
    }

    if not is_text_column(column):
        return report  # числа й дати перевіряємо окремо

    text = column.dropna().astype(str)
    stripped = text.str.strip()

    null_like = count_null_like(stripped)
    if null_like:
        report["null_like_strings"] = null_like

    extra_spaces = count_extra_spaces(text, stripped)
    if extra_spaces:
        report["extra_spaces"] = extra_spaces

    numbers = find_numbers_written_as_text(stripped)
    if numbers:
        report.update(numbers)

    date_formats = find_date_formats(stripped)
    if date_formats:
        report["date_formats"] = date_formats

    if report["unique"] <= MAX_UNIQUE_FOR_VARIANTS:
        variants = find_spelling_variants(text, stripped)
        if variants:
            report["spelling_variants"] = variants

    return report


def profile_table(df):
    return {
        "rows": len(df),
        "duplicate_rows": int(df.duplicated().sum()),
        "columns": {name: profile_column(df[name]) for name in df.columns},
    }


def print_profile(name, table_report):
    print(f"\n=== {name}: {table_report['rows']} рядків, "
          f"повних дублікатів: {table_report['duplicate_rows']}")

    for column_name, report in table_report["columns"].items():
        problems = {key: value for key, value in report.items()
                    if key not in ("dtype", "unique")}
        print(f"  {column_name:<20} {report['dtype']:<8} "
              f"унікальних: {report['unique']:<6} {problems if problems else ''}")