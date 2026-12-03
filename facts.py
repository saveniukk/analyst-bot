"""Факти про таблиці: перевірені числа, на які спираються AI-функції (підсумок, гіпотези, аномалії).

Кожен факт має номер (F1, F2...), текст і список чисел, які в ньому згадані.
Усе тут рахує Python. Модель лише переказує ці факти, а перевірка потім звіряє її числа з ними.
"""
import pandas as pd
from eda import explore_table
from checker import find_dates_outside_main_period

MAX_MISSING_FACTS = 5             # скільки колонок із найбільшою часткою пропусків показувати
MAX_GROUP_FACTS = 3               # скільки найсильніших порівнянь "число за категоріями" показувати
MAX_CATEGORIES_FOR_GROUPING = 10  # категоріальна колонка для порівняння груп: не більше стільки значень
MIN_GROUP_SIZE = 5                # групи менші за це в порівняння не беремо
MIN_MONTHS_FOR_TREND = 4          # менше місяців: тенденцію по місяцях не описуємо
# Групи, що пояснюють менше 1% розкиду, вважаємо нехтовними
MIN_EXPLAINED_SHARE = 0.01


def add_fact(facts, text, values):
    facts.append({"id": f"F{len(facts) + 1}", "text": text, "values": values})


def add_size_fact(facts, table_name, report):
    columns = len(report["columns"])
    add_fact(facts, f"Таблиця «{table_name}»: {report['rows']} рядків, {columns} колонок.",
             [report["rows"], columns])


def add_missing_facts(facts, table_name, report):
    rows = report["rows"]
    with_missing = [(name, info["missing"]) for name, info in report["columns"].items() if info["missing"]]
    with_missing.sort(key=lambda item: item[1], reverse=True)

    for name, missing in with_missing[:MAX_MISSING_FACTS]:
        percent = round(100 * missing / rows, 1)
        add_fact(facts, f"«{table_name}.{name}»: {missing} порожніх значень ({percent}% рядків).",
                 [missing, percent])


def add_number_facts(facts, table_name, report):
    for name, info in report["columns"].items():
        if info["kind"] != "number":
            continue
        add_fact(facts, f"«{table_name}.{name}»: від {info['min']} до {info['max']}, "
                        f"середнє {info['mean']}, медіана {info['median']}.",
                 [info["min"], info["max"], info["mean"], info["median"]])


def add_category_facts(facts, table_name, report):
    for name, info in report["columns"].items():
        if info["kind"] != "text" or not info["top_values"]:
            continue
        top = info["top_values"][:3]
        shown = ", ".join(f"{item['value']} {item['share_percent']}%" for item in top)
        values = [item["share_percent"] for item in top] + [info["unique"]]
        add_fact(facts, f"«{table_name}.{name}»: найчастіші значення: {shown} "
                        f"(частки серед непорожніх значень; різних значень: {info['unique']}).", values)


def add_date_facts(facts, table_name, table, report):
    for name, info in report["columns"].items():
        if info["kind"] != "date":
            continue

        dates = table[name].dropna()
        outside = find_dates_outside_main_period(table[name])
        if outside:
            first, last = outside["main_period"]
            count = outside["before_period"] + outside["after_period"]
            add_fact(facts, f"«{table_name}.{name}»: основний період даних {first} .. {last}, "
                            f"а {count} дат виглядають відірваними від основного масиву (евристика, можливе хибне "
                            f"спрацювання; у підсумки по місяцях не враховано).", [count])
            dates = dates[(dates.dt.date >= first) & (dates.dt.date <= last)]
        else:
            add_fact(facts, f"«{table_name}.{name}»: дати від {info['first']} до {info['last']}.", [])

        per_month = dates.dt.to_period("M").value_counts().sort_index()
        full_months = per_month.iloc[1:-1]   # перший і останній місяць можуть бути неповними
        if len(per_month) >= MIN_MONTHS_FOR_TREND:
            busiest_month = str(full_months.idxmax())
            busiest_count = int(full_months.max())
            typical_count = int(full_months.median())
            add_fact(facts, f"«{table_name}.{name}»: типовий місяць має близько {typical_count} записів, "
                            f"найактивніший місяць {busiest_month} має {busiest_count} "
                            f"(крайні місяці, які можуть бути неповними, не враховано).",
                     [typical_count, busiest_count])


def add_correlation_facts(facts, table_name, report):
    for pair in report["strongest_correlations"]:
        first, second = pair["columns"]
        add_fact(facts, f"«{table_name}»: кореляція між «{first}» і «{second}» дорівнює {pair['correlation']} "
                        f"(це зв'язок, а не доказ причини).", [pair["correlation"]])


def find_group_comparisons(table, report):
    """Для кожної пари (числова колонка, категоріальна колонка) рахує, яку частку розкиду числа
    пояснює розбиття за категоріями (eta-квадрат). Повертає пари від найсильнішої."""
    number_columns = [n for n, info in report["columns"].items() if info["kind"] == "number"]
    category_columns = [n for n, info in report["columns"].items()
                        if info["kind"] == "text" and 2 <= info["unique"] <= MAX_CATEGORIES_FOR_GROUPING]

    comparisons = []
    for number_column in number_columns:
        for category_column in category_columns:
            data = table[[number_column, category_column]].dropna()
            data[number_column] = data[number_column].astype("float64")

            overall_mean = data[number_column].mean()
            total_spread = ((data[number_column] - overall_mean) ** 2).sum()
            if total_spread == 0:
                continue

            groups = data.groupby(category_column)[number_column].agg(["mean", "count"])
            groups = groups[groups["count"] >= MIN_GROUP_SIZE]
            if len(groups) < 2:
                continue

            between_spread = (groups["count"] * (groups["mean"] - overall_mean) ** 2).sum()
            comparisons.append({"number": number_column, "category": category_column,
                                "share": between_spread / total_spread, "means": groups["mean"]})

    comparisons = [item for item in comparisons if item["share"] >= MIN_EXPLAINED_SHARE]
    comparisons.sort(key=lambda item: item["share"], reverse=True)
    return comparisons


def add_group_facts(facts, table_name, table, report):
    for item in find_group_comparisons(table, report)[:MAX_GROUP_FACTS]:
        means = item["means"].sort_values(ascending=False).head(6).round(2)
        shown = ", ".join(f"{group} {mean}" for group, mean in means.items())
        percent = round(100 * item["share"])
        add_fact(facts, f"«{table_name}.{item['number']}» в середньому за групами «{item['category']}»: {shown}. "
                        f"Розбиття на ці групи пояснює близько {percent}% розкиду значень "
                        f"(це різниця між групами, а не доказ причини).",
                 [*means.tolist(), percent])


def collect_facts(tables):
    """tables: {ім'я: DataFrame}. Повертає список фактів по всіх таблицях."""
    facts = []
    for table_name, table in tables.items():
        report = explore_table(table)
        add_size_fact(facts, table_name, report)
        add_missing_facts(facts, table_name, report)
        add_number_facts(facts, table_name, report)
        add_category_facts(facts, table_name, report)
        add_date_facts(facts, table_name, table, report)
        add_correlation_facts(facts, table_name, report)
        add_group_facts(facts, table_name, table, report)
    return facts


def format_facts(facts):
    return "\n".join(f"{fact['id']}: {fact['text']}" for fact in facts)