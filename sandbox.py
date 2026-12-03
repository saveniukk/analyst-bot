"""Безпечне виконання коду pandas, який написала модель.

Код від моделі НІКОЛИ не виконується "як є". Захист у три шари:
  1. check_code: перевірка тексту коду ще до запуску (заборонені імпорти, файли, небезпечні назви).
  2. Урізане середовище (див. sandbox_runner.py): код бачить лише таблиці, pd, np та кілька функцій.
  3. Окремий процес із таймаутом: код, що завис, буде зупинено.
"""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RUNNER_PATH = Path(__file__).with_name("sandbox_runner.py")
TIMEOUT_SECONDS = 15
MAX_CODE_LENGTH = 3000

FORBIDDEN_NAMES = {
    "eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "delattr", "globals",
    "locals", "vars", "input", "breakpoint", "exit", "quit", "help", "dir", "type", "super", "object",
}
# Методи на кшталт to_csv, read_csv, to_pickle пишуть чи читають файли. Дозволені лише безпечні "to_".
ALLOWED_TO_METHODS = {
    "to_datetime", "to_numeric", "to_timedelta", "to_frame", "to_period", "to_timestamp",
    "to_list", "to_numpy", "to_dict", "to_string",
}
FORBIDDEN_ATTRIBUTES = {
    "eval", "query", "system", "popen", "plot", "hist", "boxplot", "show", "savefig",
    "save", "load", "tofile", "dump", "dumps", "style",
}
FORBIDDEN_STATEMENTS = (
    ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.ClassDef, ast.FunctionDef,
    ast.AsyncFunctionDef, ast.Await, ast.Yield, ast.YieldFrom, ast.Delete, ast.With,
    ast.AsyncWith, ast.AsyncFor, ast.Raise,
)


class UnsafeCode(ValueError):
    """Код не пройшов перевірку ще до виконання."""


class CodeError(RuntimeError):
    """Код пройшов перевірку, але впав під час виконання або був зупинений за таймаутом."""


def check_code(code):
    """Кидає UnsafeCode, якщо код небезпечний або не записує відповідь у змінну result."""
    if len(code) > MAX_CODE_LENGTH:
        raise UnsafeCode("Код задовгий.")

    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        raise UnsafeCode(f"Синтаксична помилка: {error}") from error

    assigns_result = False
    for node in ast.walk(tree):
        if isinstance(node, FORBIDDEN_STATEMENTS):
            raise UnsafeCode(f"Заборонена конструкція: {type(node).__name__}")

        if isinstance(node, ast.Name):
            if node.id in FORBIDDEN_NAMES or node.id.startswith("__"):
                raise UnsafeCode(f"Заборонене ім'я: {node.id}")
            if node.id == "result" and isinstance(node.ctx, ast.Store):
                assigns_result = True

        if isinstance(node, ast.Attribute):
            name = node.attr
            if name.startswith("_"):
                raise UnsafeCode(f"Заборонений атрибут: .{name}")
            if name in FORBIDDEN_ATTRIBUTES:
                raise UnsafeCode(f"Заборонений метод: .{name}")
            if name.startswith(("to_", "read_")) and name not in ALLOWED_TO_METHODS:
                raise UnsafeCode(f"Заборонений метод (читання чи запис файлів): .{name}")

        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise UnsafeCode("Підозрілий рядок із '__'.")

    if not assigns_result:
        raise UnsafeCode("Код має записати відповідь у змінну result.")


def run_code(code, tables, timeout=TIMEOUT_SECONDS):
    """Перевіряє й виконує код в окремому процесі. tables: {ім'я: DataFrame}.

    Повертає {"type": "table"|"value", ...}. Кидає UnsafeCode або CodeError.
    """
    check_code(code)

    with tempfile.TemporaryDirectory() as folder_name:
        folder = Path(folder_name)
        for name, table in tables.items():
            table.to_pickle(folder / f"table_{name}.pkl")
        (folder / "code.py").write_text(code, encoding="utf-8")

        try:
            subprocess.run([sys.executable, "-I", str(RUNNER_PATH), str(folder)],
                           capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise CodeError(f"Код працював довше {timeout} с і був зупинений.") from None

        result_file = folder / "result.json"
        if not result_file.exists():
            raise CodeError("Код аварійно завершився без результату.")
        output = json.loads(result_file.read_text(encoding="utf-8"))

    if output["type"] == "error":
        raise CodeError(output["message"])
    return output