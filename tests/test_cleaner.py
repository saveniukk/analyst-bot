"""Тести базової чистки й об'єднання варіантів написання."""
import pandas as pd

from cleaner import clean_basic, merge_spelling_variants
from profiler import profile_table


def test_clean_basic_strips_extra_spaces():
    """Пробіли на початку й у кінці значень прибираються."""
    table_with_spaces = pd.DataFrame({"fruit": [" apple", "pear ", "plum"]})

    cleaned_table, log = clean_basic(table_with_spaces)

    assert cleaned_table["fruit"].tolist() == ["apple", "pear", "plum"]


def test_clean_basic_counts_stripped_values():
    """У журналі записано, скільки значень мали зайві пробіли."""
    table_with_spaces = pd.DataFrame({"fruit": [" apple", "pear ", "plum"]})

    cleaned_table, log = clean_basic(table_with_spaces)

    assert log["пробілів прибрано"] == 2


def test_clean_basic_turns_null_like_strings_into_missing():
    """Рядки null, N/A та «-» стають справжніми пропусками."""
    # колонка box робить рядки різними, щоб пропуски не стали дублікатами
    table_with_nulls = pd.DataFrame({
        "fruit": ["apple", "null", "N/A", "-"],
        "box": ["A", "B", "C", "D"],
    })

    cleaned_table, log = clean_basic(table_with_nulls)

    assert cleaned_table["fruit"].isna().tolist() == [False, True, True, True]


def test_clean_basic_removes_full_duplicates_and_counts_them():
    """Повні дублікати видаляються, а їх кількість записується в журнал."""
    # другий рядок стане дублікатом першого після прибирання пробілу
    table_with_duplicates = pd.DataFrame({
        "fruit": ["apple", "apple ", "pear"],
        "box": ["A", "A", "B"],
    })

    cleaned_table, log = clean_basic(table_with_duplicates)

    assert len(cleaned_table) == 2
    assert log["дублікатів видалено"] == 1


def test_clean_basic_leaves_number_columns_unchanged():
    """Нетекстова (числова) колонка залишається такою самою."""
    table_with_numbers = pd.DataFrame({"fruit": ["apple", "pear"], "weight": [1.5, 2.5]})

    cleaned_table, log = clean_basic(table_with_numbers)

    assert cleaned_table["weight"].tolist() == [1.5, 2.5]
    assert str(cleaned_table["weight"].dtype) == "float64"


def test_merge_spelling_variants_uses_most_frequent_spelling():
    """ua, UA і Ua зводяться до найчастішого написання UA."""
    # UA зустрічається двічі, інші написання по одному разу
    table_with_variants = pd.DataFrame({"homeland": ["ua", "UA", "UA", "Ua", "pl"]})
    table_report = profile_table(table_with_variants)

    merged_table, merges = merge_spelling_variants(table_with_variants, table_report)

    assert merged_table["homeland"].tolist() == ["UA", "UA", "UA", "UA", "pl"]
    assert merges == {"homeland": {"ua": "UA", "Ua": "UA"}}
