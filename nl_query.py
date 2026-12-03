"""Питання природною мовою -> код pandas -> безпечне виконання -> відповідь.

Модель пише лише КОД. Усі числа в відповіді рахує Python, а користувач бачить код.
"""
import pandas as pd
from pydantic import BaseModel

from llm import ask_json
from eda import explore_table
from sandbox import run_code, UnsafeCode, CodeError

MAX_ATTEMPTS = 2   # перша спроба + одна спроба виправити помилку


class CodeAnswer(BaseModel):
    code: str           # код pandas, що записує відповідь у змінну result
    explanation: str    # одне речення: що робить цей код


PROMPT_TEMPLATE = """You are a data analyst. Write Python (pandas) code that answers the user's question.

Available tables (each is a pandas DataFrame that is already cleaned):
{schema}

Rules:
- Use only the tables and columns listed above. Never invent columns or values.
- `pd` (pandas) and `np` (numpy) are already imported. Do not write import statements.
- Do not read or write files, do not plot, do not print.
- Do not modify the tables; work on copies if needed.
- Store the final answer in a variable named `result`. It must be a number, a string, a Series or a DataFrame.
- Keep the code short and readable, with a short comment before each step.
- Missing values are NaN/NA; take them into account when it matters.
- Write column values exactly as shown in the schema (same spelling and letter case).
- When counting or grouping, do not silently drop rows with missing values: use dropna=False so that
  missing values appear as their own group, unless the question says to ignore them.
- Write the code comments and the `explanation` in the same language as the user's question.

Question: {question}
{previous_attempt}"""

RETRY_TEMPLATE = """
Your previous code failed.
Previous code:
{code}
Error:
{error}
Fix the problem and return corrected code."""


def describe_tables(tables):
    """Короткий опис таблиць для промпту: назви колонок, типи й приклади значень."""
    blocks = []
    for table_name, table in tables.items():
        report = explore_table(table)
        lines = [f"Table `{table_name}` ({report['rows']} rows):"]

        for column_name, info in report["columns"].items():
            details = f"{info['kind']}, dtype {table[column_name].dtype}"
            if info["kind"] == "number":
                details += f", from {info['min']} to {info['max']}"
            elif info["kind"] == "date":
                details += f", from {info['first']} to {info['last']}"
            elif info["kind"] == "text":
                examples = ", ".join(repr(item["value"]) for item in info["top_values"])
                details += f", {info['unique']} distinct values, most common: {examples}"
            lines.append(f"  - {column_name} ({details})")

        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_prompt(question, tables, previous_code=None, previous_error=None):
    previous_attempt = ""
    if previous_code is not None:
        previous_attempt = RETRY_TEMPLATE.format(code=previous_code, error=previous_error)
    return PROMPT_TEMPLATE.format(schema=describe_tables(tables), question=question,
                                  previous_attempt=previous_attempt)


def ask_question(question, tables, ask=ask_json):
    """Повертає словник: code, explanation, output (результат) і attempts. Або error, якщо не вийшло.

    Параметр ask дозволяє підставити іншу функцію замість справжньої моделі (для тестів).
    """
    previous_code = None
    previous_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        prompt = build_prompt(question, tables, previous_code, previous_error)
        answer = ask(prompt, CodeAnswer)

        try:
            output = run_code(answer.code, tables)
            return {"code": answer.code, "explanation": answer.explanation,
                    "output": output, "attempts": attempt}
        except (UnsafeCode, CodeError) as error:
            previous_code = answer.code
            previous_error = str(error)

    return {"code": previous_code, "error": previous_error, "attempts": MAX_ATTEMPTS}


def format_output(output):
    """Перетворює результат (з sandbox) на текст для людини."""
    if output["type"] == "value":
        return str(output["value"])

    table = pd.DataFrame(output["rows"], columns=output["columns"])
    text = table.to_string(index=False)
    if output["total_rows"] > len(table):
        text += f"\n... показано {len(table)} з {output['total_rows']} рядків"
    return text