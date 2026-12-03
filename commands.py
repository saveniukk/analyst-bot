"""Список команд бота"""

COMMANDS = [
    ("eda", "огляд даних"),
    ("summary", "підсумок для керівника"),
    ("hypotheses", "гіпотези, які варто перевірити"),
    ("facts", "факти, на які спирається підсумок"),
    ("clear", "забути завантажені файли"),
]


def format_command_list():
    lines = []
    for name, description in COMMANDS:
        lines.append(f"/{name}: {description}")
    return "\n".join(lines)