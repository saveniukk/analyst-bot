"""Тести кнопок перевірки гіпотез: номер на кнопці, по три в ряд."""
import pytest

import bot


def button_rows_as_text(markup):
    """Підписи кнопок по рядах, наприклад [["1", "2", "3"], ["4"]]."""
    rows = []
    for row in markup.inline_keyboard:
        rows.append([button.text for button in row])
    return rows


@pytest.mark.parametrize(
    "count, expected_rows",
    [
        (2, [["1", "2"]]),
        (3, [["1", "2", "3"]]),
        (6, [["1", "2", "3"], ["4", "5", "6"]]),
        (7, [["1", "2", "3"], ["4", "5", "6"], ["7"]]),
    ],
    ids=["two", "three", "six", "seven"],
)
def test_hypothesis_buttons_put_three_numbers_per_row(count, expected_rows):
    """На кнопках лише номери гіпотез, не більше трьох кнопок у ряду."""
    markup = bot.hypothesis_buttons(count)

    assert button_rows_as_text(markup) == expected_rows


def test_hypothesis_buttons_point_to_hypothesis_index():
    """Кнопка «4» відкриває гіпотезу з індексом 3 (нумерація у списку з нуля)."""
    markup = bot.hypothesis_buttons(6)

    fourth_button = markup.inline_keyboard[1][0]

    assert fourth_button.callback_data == "hyp:3"
