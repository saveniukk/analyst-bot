"""Executive summary: короткий підсумок по даних.

Python рахує факти (facts.py), модель переказує їх словами, Python перевіряє кожне число в її тексті.
Пункти, у яких є число без підтвердження фактами, відхиляються й користувачу не показуються.
"""
import re
from pydantic import BaseModel

from llm import ask_json
from facts import collect_facts, format_facts


class SummaryPoint(BaseModel):
    text: str
    fact_ids: list[str]    # на які факти спирається цей пункт


class ExecutiveSummary(BaseModel):
    headline: str
    points: list[SummaryPoint]


PROMPT_TEMPLATE = """You are a data analyst writing an executive summary for a non-technical manager.
Below are verified facts computed from the data. Each fact has an ID.

Facts:
{facts}

Write a summary: one short headline and 3 to 5 key points.

Rules:
- Use ONLY the facts above. Do not add anything from your own knowledge.
- Every point must list the IDs of the facts it relies on in "fact_ids".
- Copy numbers EXACTLY as they appear in the facts. Do not calculate new numbers (no sums, differences, ratios).
- The headline must not contain digits.
- Do not state causes as certain. Use cautious words ("may", "suggests") when a fact only shows a difference.
- Mention data-quality problems (missing values, suspicious dates) if the facts show them.
- Write in {language}. Keep each point to one or two sentences."""

# розбір чисел у тексті

DATE_LIKE = re.compile(r"\b\d{4}-\d{2}(-\d{2})?\b|\b(19|20)\d{2}\b")
FACT_REFERENCE = re.compile(r"\bF\d+\b")
THOUSANDS_SPACE = re.compile(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def extract_numbers(text):
    """Повертає список (значення, кількість знаків після коми) для всіх чисел у тексті.

    Дати, роки й посилання на факти (F3) не вважаються числами.
    """
    text = text.replace("\u2212", "-")
    text = FACT_REFERENCE.sub(" ", text)
    text = DATE_LIKE.sub(" ", text)
    text = THOUSANDS_SPACE.sub("", text)

    found = []
    for match in NUMBER.findall(text):
        normalized = match.replace(",", ".")
        decimals = len(normalized.split(".")[1]) if "." in normalized else 0
        found.append((float(normalized), decimals))
    return found


def number_is_supported(number, decimals, allowed_values):
    """Число підтверджене, якщо воно збігається з одним із фактичних значень з точністю до округлення.

    Скільки знаків після коми в тексті, така й точність: 51,4 має збігатись майже точно, а 51 може бути округленням 51.4.
    Знак ігнорується: "втрата 79.99" відповідає значенню -79.99.
    """
    tolerance = 0.5 * 10 ** (-decimals)
    return any(abs(number - abs(value)) <= tolerance for value in allowed_values)


def find_problems(text, fact_ids, facts_by_id):
    """Список проблем у пункті: вигадані посилання, відсутність посилань, числа без підтвердження."""
    problems = []
    unknown = [fact_id for fact_id in fact_ids if fact_id not in facts_by_id]
    if unknown:
        problems.append("посилання на неіснуючі факти: " + ", ".join(unknown))
    known = [fact_id for fact_id in fact_ids if fact_id in facts_by_id]
    if not known:
        problems.append("немає жодного посилання на факти")

    allowed_values = [value for fact_id in known for value in facts_by_id[fact_id]["values"]]
    for number, decimals in extract_numbers(text):
        if not number_is_supported(number, decimals, allowed_values):
            shown = int(number) if decimals == 0 else number
            problems.append(f"число {shown} не підтверджене фактами {', '.join(known) or '-'}")
    return problems


def verify_summary(summary, facts):
    """Розділяє пункти на підтверджені й відхилені. Заголовок перевіряється за всіма фактами."""
    facts_by_id = {fact["id"]: fact for fact in facts}

    headline = summary.headline
    all_ids = list(facts_by_id)
    if find_problems(headline, all_ids, facts_by_id):
        headline = "Підсумок по даних"

    verified, rejected = [], []
    for point in summary.points:
        problems = find_problems(point.text, point.fact_ids, facts_by_id)
        if problems:
            rejected.append({"text": point.text, "problems": problems})
        else:
            verified.append({"text": point.text, "fact_ids": point.fact_ids})
    return {"headline": headline, "points": verified, "rejected": rejected}


def make_summary(tables, ask=ask_json, language="Ukrainian"):
    """Повний шлях: факти -> модель -> перевірка. Повертає headline, points, rejected і facts."""
    facts = collect_facts(tables)
    prompt = PROMPT_TEMPLATE.format(facts=format_facts(facts), language=language)
    summary = ask(prompt, ExecutiveSummary)

    result = verify_summary(summary, facts)
    result["facts"] = facts
    return result


def format_summary(result):
    lines = [result["headline"], ""]
    for point in result["points"]:
        lines.append(f"- {point['text']} [{', '.join(point['fact_ids'])}]")
    if not result["points"]:
        lines.append("Жоден пункт не пройшов перевірку чисел. Спробуйте ще раз.")
    if result["rejected"]:
        lines.append(f"\nПеревірка відхилила пунктів: {len(result['rejected'])} (числа не збіглися з фактами).")
    lines.append("\nУ дужках номери фактів. Усі факти: /facts")
    return "\n".join(lines)