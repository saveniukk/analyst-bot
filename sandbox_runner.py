"""Запускається в ОКРЕМОМУ процесі. Виконує код від моделі й записує результат у result.json."""
import builtins
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

MAX_ROWS_IN_RESULT = 200

# Код моделі бачить лише ці вбудовані функції (немає open, eval, __import__ та інших)
ALLOWED_BUILTINS = [
    "len", "range", "sum", "min", "max", "abs", "round", "sorted", "list", "dict", "set", "tuple",
    "str", "int", "float", "bool", "enumerate", "zip", "any", "all", "isinstance", "map", "filter",
    "reversed", "True", "False", "None",
]

# Замість справжніх pd і np код моделі отримує урізані версії лише з потрібними функціями.
# Через справжній модуль можна було б дістатися до pd.io, os та іншого небезпечного.
ALLOWED_PANDAS = [
    "DataFrame", "Series", "Timestamp", "Timedelta", "Period", "NA", "NaT", "to_datetime", "to_numeric",
    "to_timedelta", "concat", "merge", "cut", "qcut", "isna", "notna", "crosstab", "pivot_table",
    "date_range", "period_range", "get_dummies", "unique", "Categorical",
]
ALLOWED_NUMPY = [
    "nan", "inf", "where", "select", "mean", "median", "std", "var", "sum", "min", "max", "abs", "round",
    "sqrt", "log", "log1p", "log10", "exp", "percentile", "quantile", "isnan", "arange", "array", "clip",
    "floor", "ceil", "cumsum", "diff", "corrcoef",
]


def make_namespace(tables):
    namespace = {
        "__builtins__": {name: getattr(builtins, name) for name in ALLOWED_BUILTINS},
        "pd": SimpleNamespace(**{name: getattr(pd, name) for name in ALLOWED_PANDAS}),
        "np": SimpleNamespace(**{name: getattr(np, name) for name in ALLOWED_NUMPY}),
    }
    namespace.update(tables)
    return namespace


def move_index_into_columns(table):
    """Осмислений індекс (результат groupby, value_counts) стає колонкою, службові номери рядків відкидаються."""
    if isinstance(table.index, pd.RangeIndex):
        return table

    has_name = any(name is not None for name in table.index.names)
    if has_name or not pd.api.types.is_integer_dtype(table.index):
        return table.reset_index()
    return table.reset_index(drop=True)   # безіменний числовий індекс: лишки сортування чи фільтрації


def format_dates_as_text(table):
    """Дати стають рядками: '2026-01-07', а якщо є час, то '2026-01-07 10:30:00'."""
    table = table.copy()
    for column in table.columns:
        if not pd.api.types.is_datetime64_any_dtype(table[column]):
            continue
        dates = table[column].dropna()
        has_time = (dates != dates.dt.normalize()).any()
        table[column] = table[column].dt.strftime("%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d")
    return table


def part_as_text(value):
    """Одна частина словника-результату як текст: таблиця без службових номерів рядків або значення."""
    if isinstance(value, pd.Series):
        value = value.to_frame(name=value.name if value.name is not None else "value")

    if isinstance(value, pd.DataFrame):
        table = move_index_into_columns(value)
        shown = format_dates_as_text(table.head(MAX_ROWS_IN_RESULT))
        text = shown.to_string(index=False)
        if len(table) > len(shown):
            text += f"\n... показано {len(shown)} з {len(table)} рядків"
        return text

    if isinstance(value, (np.integer, np.floating)):
        value = value.item()
    return str(value)


def dict_as_text(result):
    """Словник (модель інколи повертає кілька відповідей разом) як читабельний текст.

    Кожен ключ стає заголовком, під ним його значення: число в тому ж рядку, таблиця з нового рядка.
    Без цього словник показувався б як текст Python: np.float64(...), Name: count, dtype: int64.
    """
    blocks = []
    for key, value in result.items():
        text = part_as_text(value)
        if "\n" in text:
            blocks.append(f"{key}:\n{text}")
        else:
            blocks.append(f"{key}: {text}")
    return "\n\n".join(blocks)


def describe_result(result):
    """Перетворює результат на прості дані (JSON), які безпечно передати назад."""
    if isinstance(result, dict):
        return {"type": "value", "value": dict_as_text(result)}

    if isinstance(result, pd.Series):
        result = result.to_frame(name=result.name if result.name is not None else "value")

    if isinstance(result, pd.DataFrame):
        result = move_index_into_columns(result)
        shown = format_dates_as_text(result.head(MAX_ROWS_IN_RESULT))
        as_json = json.loads(shown.to_json(orient="split", index=False))
        return {"type": "table", "columns": as_json["columns"], "rows": as_json["data"],
                "total_rows": len(result)}

    if isinstance(result, (np.integer, np.floating)):
        result = result.item()
    if isinstance(result, (bool, int, float)):
        return {"type": "value", "value": result}
    return {"type": "value", "value": str(result)}


def main():
    folder = Path(sys.argv[1])
    try:
        tables = {}
        for path in folder.glob("table_*.pkl"):
            tables[path.stem.removeprefix("table_")] = pd.read_pickle(path)

        code = (folder / "code.py").read_text(encoding="utf-8")
        namespace = make_namespace(tables)
        exec(compile(code, "<generated>", "exec"), namespace)

        output = describe_result(namespace["result"])
    except BaseException as error:
        output = {"type": "error", "message": f"{type(error).__name__}: {error}"}

    (folder / "result.json").write_text(json.dumps(output, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()