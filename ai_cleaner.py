"""AI-підказки: які значення в колонці означають одне й те саме.

Модель лише ПРОПОНУЄ. Python перевіряє пропозицію за даними й відкидає все, чого нема в колонці.
Нічого не змінюється, доки людина не підтвердить
"""
from pydantic import BaseModel
from llm import ask_json
from profiler import MAX_UNIQUE_FOR_VARIANTS, is_text_column
from cleaner import remove_duplicate_rows


class MergeGroup(BaseModel):
    canonical: str          # значення, на яке замінюємо
    variants: list[str]     # значення, які означають те саме


class MergeProposal(BaseModel):
    groups: list[MergeGroup]


PROMPT_TEMPLATE = """You are helping to clean a data table.
Below are all distinct values of the column "{column}", each with the number of rows that have it.

Find groups of values that mean EXACTLY the same thing and should be merged into one:
abbreviations, translations, symbols, typos (for example "kg" / "kilogram" / "kilograms").

Rules:
- Merge only when you are sure the values are the same thing.
- Do NOT merge values that are merely related or similar in topic.
- "canonical" must be one of the listed values, written exactly as listed.
- Every item in "variants" must also be one of the listed values, written exactly as listed.
- If nothing should be merged, return an empty list of groups.

Values:
{values}
"""


def build_prompt(column_name, value_counts):
    lines = [f"- {value} ({count} rows)" for value, count in value_counts.items()]
    return PROMPT_TEMPLATE.format(column=column_name, values="\n".join(lines))


def verify_proposal(proposal, existing_values):
    replacements = {}
    rejected = []

    for group in proposal.groups:
        if group.canonical not in existing_values:
            rejected.append(f"'{group.canonical}': такого значення нема в колонці")
            continue

        for variant in group.variants:
            if variant == group.canonical:
                continue
            if variant not in existing_values:
                rejected.append(f"'{variant}': такого значення нема в колонці")
            elif variant in replacements:
                rejected.append(f"'{variant}': вже віднесено до іншої групи")
            else:
                replacements[variant] = group.canonical

    # ланцюжки на кшталт A -> B і B -> C відхиляємо: результат був би неоднозначним
    for variant, target in list(replacements.items()):
        if target in replacements:
            rejected.append(f"'{variant}': її цільове значення '{target}' саме замінюється")
            del replacements[variant]

    return replacements, rejected


def suggest_value_merges(df, ask=ask_json):
    suggestions = {}

    for column in df.columns:
        if not is_text_column(df[column]):
            continue

        value_counts = df[column].value_counts()
        if len(value_counts) < 2 or len(value_counts) > MAX_UNIQUE_FOR_VARIANTS:
            continue

        # до моделі йдуть лише різні значення й їх кількість, самі рядки таблиці не передаються
        proposal = ask(build_prompt(column, value_counts), MergeProposal)
        replacements, rejected = verify_proposal(proposal, set(value_counts.index))

        if replacements or rejected:
            suggestions[column] = {"replacements": replacements, "rejected": rejected}

    return suggestions


def apply_value_merges(df, suggestions):
    df = df.copy()
    for column, suggestion in suggestions.items():
        df[column] = df[column].replace(suggestion["replacements"])
    return remove_duplicate_rows(df)