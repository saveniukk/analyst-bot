"""Повний шлях від файлу до очищеної таблиці зі звітами. Це те, що викликає бот"""
from loader import load_csv
from profiler import profile_table
from cleaner import clean_basic, merge_spelling_variants, remove_duplicate_rows
from converter import convert_types
from checker import find_suspicious_values
import re
from pathlib import Path


def prepare_table(path):
    """Читає CSV, чистить, об'єднує варіанти написання, перетворює типи, шукає підозріле.

    Повертає словник:
      table – очищена таблиця (DataFrame)
      problems_found – що знайшов профайлер у сирому файлі
      cleaning_log – що виправила базова чистка
      merged_spellings які написання були об'єднані – {колонка: {старе: основне}}
      conversion_log – які колонки стали числами й датами
      suspicious – підозрілі значення, які НЕ змінювались (рішення за користувачем)
    """
    raw_table = load_csv(path)
    problems_found = profile_table(raw_table)

    cleaned_table, cleaning_log = clean_basic(raw_table)

    # звіт будуємо знову: після чистки таблиця виглядає інакше
    profile_after_cleaning = profile_table(cleaned_table)
    merged_table, merged_spellings = merge_spelling_variants(cleaned_table, profile_after_cleaning)

    # після об'єднання написань деякі рядки могли стати однаковими
    merged_table, new_duplicates = remove_duplicate_rows(merged_table)
    cleaning_log["дублікатів після об'єднання написань"] = new_duplicates

    profile_after_merging = profile_table(merged_table)
    typed_table, conversion_log = convert_types(merged_table, profile_after_merging)

    suspicious = find_suspicious_values(typed_table)

    return {
        "table": typed_table,
        "problems_found": problems_found,
        "cleaning_log": cleaning_log,
        "merged_spellings": merged_spellings,
        "conversion_log": conversion_log,
        "suspicious": suspicious,
    }

def table_name_from_filename(filename):
    """'My orders 2026.csv' -> 'My_orders_2026': зручне ім'я змінної для коду, який пише модель."""
    stem = Path(filename).stem
    name = re.sub(r"\W+", "_", stem).strip("_")
    if not name or name[0].isdigit():
        name = "table_" + name
    return name