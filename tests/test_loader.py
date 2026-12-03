"""Тести читання CSV: кодування, роздільник, усе як текст."""
import pytest

from loader import load_csv


def test_load_csv_utf8_with_bom_reads_clean_header(write_csv):
    """Файл UTF-8 з BOM: перша назва колонки не містить службового символу BOM."""
    path = write_csv("Назва,Ціна\nЛампа,10\n", encoding="utf-8-sig")

    table = load_csv(path)

    assert list(table.columns) == ["Назва", "Ціна"]


def test_load_csv_cp1251_reads_cyrillic_values(write_csv):
    """Файл у кодуванні cp1251 (типове для Windows) читається з правильною кирилицею."""
    path = write_csv("Місто,Кількість\nКиїв,3\nЛьвів,5\n", encoding="cp1251")

    table = load_csv(path)

    assert table["Місто"].tolist() == ["Київ", "Львів"]


def test_load_csv_detects_semicolon_separator(write_csv):
    """Роздільник «;» визначається автоматично, без підказки."""
    path = write_csv("colour;weight\nred;1\nblue;2\n")

    table = load_csv(path)

    assert list(table.columns) == ["colour", "weight"]


def test_load_csv_keeps_leading_zeros_as_text(write_csv):
    """Усе читається як текст, тому код «007» не перетворюється на число 7."""
    path = write_csv("agent_code,name\n007,Bond\n010,Moneypenny\n")

    table = load_csv(path)

    assert table["agent_code"].tolist() == ["007", "010"]


def test_load_csv_undecodable_file_raises_value_error(tmp_path):
    """Файл, який не читається ні як UTF-8, ні як cp1251, дає ValueError."""
    # байт 0x98 недопустимий і в UTF-8 (на початку символу), і в cp1251
    path = tmp_path / "broken.csv"
    path.write_bytes(b"a,b\n\x98\x98,1\n")

    with pytest.raises(ValueError):
        load_csv(path)
