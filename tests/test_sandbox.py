"""Тести безпечного виконання коду, який пише модель."""
import pandas as pd
import pytest

from sandbox import CodeError, UnsafeCode, check_code, run_code


@pytest.mark.parametrize(
    "unsafe_code",
    [
        "import os\nresult = 1",
        "result = open('secret.txt')",
        "result = eval('1 + 1')",
        "result = shop.__class__",
        "shop.to_csv('copy.csv')\nresult = 1",
        "result = pd.read_csv('other.csv')",
        "def helper():\n    return 1\nresult = helper()",
        "class Helper:\n    pass\nresult = 1",
        "with shop:\n    pass\nresult = 1",
    ],
    ids=["import", "open", "eval", "dunder_attribute", "to_csv", "read_csv", "def", "class", "with"],
)
def test_check_code_rejects_unsafe_code(unsafe_code):
    """Небезпечна конструкція відхиляється ще до запуску."""
    with pytest.raises(UnsafeCode):
        check_code(unsafe_code)


def test_check_code_accepts_simple_groupby():
    """Звичайний groupby з записом у result проходить перевірку без помилок."""
    safe_code = "result = shop.groupby('fruit')['kilos'].sum()"

    check_code(safe_code)


def test_run_code_returns_expected_table():
    """Сума за групами повертається як таблиця з потрібними рядками."""
    shop = pd.DataFrame({"fruit": ["apple", "pear", "apple"], "kilos": [1, 2, 3]})

    output = run_code("result = shop.groupby('fruit')['kilos'].sum()", {"shop": shop})

    assert output == {"type": "table", "columns": ["fruit", "kilos"],
                      "rows": [["apple", 4], ["pear", 2]], "total_rows": 2}


def test_run_code_shows_dict_result_as_readable_text():
    """Словник з числом і Series показується по частинах, без np.float64(...) і dtype."""
    shop = pd.DataFrame({"fruit": ["apple", "pear", "apple", "apple"], "kilos": [-1, 2, 3, 4]})
    code = "result = {'negative_share': (shop['kilos'] < 0).mean(), 'by_fruit': shop['fruit'].value_counts()}"

    output = run_code(code, {"shop": shop})

    # одне від'ємне значення з чотирьох дає 0.25; apple зустрічається тричі, pear один раз
    expected_text = (
        "negative_share: 0.25\n"
        "\n"
        "by_fruit:\n"
        "fruit  count\n"
        "apple      3\n"
        " pear      1"
    )
    assert output == {"type": "value", "value": expected_text}


def test_run_code_does_not_change_original_table():
    """Код змінює колонку у своїй копії, але вихідна таблиця лишається як була."""
    shop = pd.DataFrame({"fruit": ["apple", "pear"], "kilos": [1, 2]})

    run_code("shop['kilos'] = 0\nresult = 1", {"shop": shop})

    assert shop["kilos"].tolist() == [1, 2]


def test_run_code_stops_infinite_loop_by_timeout():
    """Нескінченний цикл зупиняється за таймаутом і дає CodeError."""
    endless_code = "result = 0\nwhile True:\n    result = result + 1"

    with pytest.raises(CodeError):
        run_code(endless_code, {}, timeout=1)
