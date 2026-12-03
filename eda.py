"""Автоматична розвідка даних (EDA): що за колонки, які в них значення, що з чим пов'язано.

Рахує лише Python. Ці числа потім можна передати AI, щоб він розповів про них словами.
"""
import re
import pandas as pd
from checker import KEY_UNIQUE_SHARE

TOP_VALUES_COUNT = 5          # скільки найчастіших значень показувати для текстових колонок
TOP_CORRELATIONS_COUNT = 3    # скільки найсильніших зв'язків між числовими колонками показувати


def has_id_in_name(name):
    return re.search(r"(^|[^a-zа-яіїєґ])(id|ід)($|[^a-zа-яіїєґ])", str(name).lower()) is not None


def kind_of_column(column):
    if pd.api.types.is_datetime64_any_dtype(column):
        return "date"

    if pd.api.types.is_numeric_dtype(column):
        values = column.dropna()
        is_integer = pd.api.types.is_integer_dtype(column)
        is_nearly_unique = len(values) > 0 and values.nunique() / len(values) >= KEY_UNIQUE_SHARE

        if is_integer and (is_nearly_unique or has_id_in_name(column.name)):
            return "id"
        return "number"

    return "text"


def describe_number_column(column):
    values = column.dropna().astype("float64")
    return {
        "min": round(float(values.min()), 2),
        "max": round(float(values.max()), 2),
        "mean": round(float(values.mean()), 2),
        "median": round(float(values.median()), 2),
    }


def describe_date_column(column):
    values = column.dropna()
    records_per_month = values.dt.to_period("M").value_counts().sort_index()
    return {
        "first": str(values.min().date()),
        "last": str(values.max().date()),
        "records_per_month": {str(month): int(count) for month, count in records_per_month.items()},
    }


def describe_text_column(column):
    values = column.dropna()
    top_counts = values.value_counts().head(TOP_VALUES_COUNT)
    return {
        "top_values": [
            {"value": value, "count": int(count), "share_percent": round(100 * count / len(values), 1)}
            for value, count in top_counts.items()
        ],
    }


def describe_column(column):
    kind = kind_of_column(column)
    description = {
        "kind": kind,
        "missing": int(column.isna().sum()),
        "unique": int(column.nunique()),
    }

    if kind == "number":
        description.update(describe_number_column(column))
    elif kind == "date":
        description.update(describe_date_column(column))
    elif kind == "text":
        description.update(describe_text_column(column))
    return description


def find_strongest_correlations(df, descriptions):
    number_columns = [name for name, info in descriptions.items() if info["kind"] == "number"]
    if len(number_columns) < 2:
        return []

    correlation_table = df[number_columns].astype("float64").corr()

    pairs = []
    for i, first in enumerate(number_columns):
        for second in number_columns[i + 1:]:
            value = correlation_table.loc[first, second]
            if pd.notna(value):
                pairs.append({"columns": (first, second), "correlation": round(float(value), 2)})

    pairs.sort(key=lambda pair: abs(pair["correlation"]), reverse=True)
    return pairs[:TOP_CORRELATIONS_COUNT]


def explore_table(df):
    descriptions = {name: describe_column(df[name]) for name in df.columns}
    return {
        "rows": len(df),
        "columns": descriptions,
        "strongest_correlations": find_strongest_correlations(df, descriptions),
    }


def format_eda(report):
    lines = [f"Рядків: {report['rows']}, колонок: {len(report['columns'])}", ""]

    for name, info in report["columns"].items():
        missing = f", пропусків: {info['missing']}" if info["missing"] else ""
        lines.append(f"{name} [{info['kind']}], унікальних: {info['unique']}{missing}")

        if info["kind"] == "number":
            lines.append(f"    від {info['min']} до {info['max']}, середнє {info['mean']}, медіана {info['median']}")
        elif info["kind"] == "date":
            lines.append(f"    з {info['first']} по {info['last']}")
        elif info["kind"] == "text":
            top = ", ".join(f"{item['value']} ({item['share_percent']}%)" for item in info["top_values"])
            lines.append(f"    найчастіше: {top}")

    if report["strongest_correlations"]:
        lines.append("")
        lines.append("Найсильніші зв'язки між числовими колонками:")
        for pair in report["strongest_correlations"]:
            lines.append(f"    {pair['columns'][0]} і {pair['columns'][1]}: {pair['correlation']}")

    return "\n".join(lines)