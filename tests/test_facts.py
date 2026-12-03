"""Тести збору фактів, на які спираються підсумок і гіпотези."""
import pandas as pd
import pytest

from facts import collect_facts, format_facts


@pytest.fixture
def garden_table():
    """Маленька таблиця: одна текстова колонка, одна числова й колонка з пропусками."""
    return pd.DataFrame({
        "plant": ["rose", "tulip", "rose", "lily"],
        "height": [30.0, 20.0, 40.0, 50.0],
        "note": ["ok", None, None, "ok"],
    })


def test_collect_facts_gives_sequential_unique_ids(garden_table):
    """Факти мають номери F1, F2, ... без пропусків і повторів."""
    facts = collect_facts({"garden": garden_table})
    fact_ids = [fact["id"] for fact in facts]

    # розмір, пропуски в note, height, частоти plant, частоти note
    assert fact_ids == ["F1", "F2", "F3", "F4", "F5"]


def test_collect_facts_reports_missing_values(garden_table):
    """Колонка з двома пропусками з чотирьох потрапляє у факти."""
    facts_text = format_facts(collect_facts({"garden": garden_table}))

    assert "«garden.note»: 2 порожніх значень (50.0% рядків)." in facts_text


def test_collect_facts_skips_too_small_groups():
    """Групу з 2 рядків не порівнюють: лишається одна достатня група, тож порівняння немає."""
    # група big має 6 рядків, група small лише 2 (менше за MIN_GROUP_SIZE = 5)
    table_with_small_group = pd.DataFrame({
        "size_class": ["big", "big", "big", "big", "big", "big", "small", "small"],
        "price": [1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 90.0, 95.0],
    })

    facts_text = format_facts(collect_facts({"shop": table_with_small_group}))

    assert "в середньому за групами" not in facts_text


@pytest.mark.parametrize("fact_id", ["F1", "F2", "F3", "F4", "F5"])
def test_format_facts_contains_every_id(garden_table, fact_id):
    """Текст для моделі містить кожен номер факту."""
    facts_text = format_facts(collect_facts({"garden": garden_table}))

    assert f"{fact_id}: " in facts_text
