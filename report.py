"""Тексти для користувача: що знайшов і виправив інструмент. Без Telegram, лише рядки."""

from commands import format_command_list

def describe_preparation(table_name, file_name, result):
    """Короткий звіт про обробку файлу з результату prepare_table."""
    rows_before = result["problems_found"]["rows"]
    rows_after = len(result["table"])
    lines = [f"Файл {file_name} прочитано як таблицю «{table_name}».",
             f"Рядків: {rows_before} -> {rows_after}", "", "Виправлено автоматично:"]

    fixes = []
    for what, count in result["cleaning_log"].items():
        if count:
            fixes.append(f"{what}: {count}")
    for column, replacements in result["merged_spellings"].items():
        examples = ", ".join(f"{old} -> {new}" for old, new in list(replacements.items())[:4])
        fixes.append(f"об'єднано написання в «{column}»: {examples}")
    if result["conversion_log"]["числа"]:
        fixes.append("текст перетворено на числа: " + ", ".join(result["conversion_log"]["числа"]))
    if result["conversion_log"]["дати"]:
        fixes.append("текст перетворено на дати: " + ", ".join(result["conversion_log"]["дати"]))
    lines += [f"  - {fix}" for fix in fixes] or ["  - нічого не потрібно було виправляти"]

    warnings = list(result["conversion_log"]["попередження"])
    suspicious = result["suspicious"]
    for column, info in suspicious["dates_outside_period"].items():
        first, last = info["main_period"]
        outside = info["before_period"] + info["after_period"]
        warnings.append(f"«{column}»: {outside} дат поза основним періодом {first} .. {last}")
    for column, counts in suspicious["zero_or_negative"].items():
        warnings.append(f"«{column}»: від'ємних значень {counts['negative']}, нульових {counts['zero']}")
    for column, repeated in suspicious["duplicate_keys"].items():
        warnings.append(f"«{column}»: схожа на ключ, але {repeated} значень повторюються")

    if warnings:
        lines += ["", "Підозріле (я нічого не змінював, рішення за вами):"]
        lines += [f"  - {warning}" for warning in warnings]

    lines += ["", "Тепер можна поставити питання про дані звичайним повідомленням.",
              "Або скористайтеся командами:", format_command_list()]
    return "\n".join(lines)