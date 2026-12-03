"""Гіпотези: що варто перевірити далі.

Модель пропонує гіпотези на основі фактів і формулює питання, яким її можна перевірити.
Python перевіряє числа в тексті гіпотез (як у підсумку), а саму гіпотезу перевіряє окремий запит до даних.
"""
from pydantic import BaseModel

from llm import ask_json
from facts import collect_facts, format_facts
from summary import find_problems


class Hypothesis(BaseModel):
    statement: str          # сама гіпотеза: можливе пояснення або закономірність
    fact_ids: list[str]     # на які факти вона спирається
    check_question: str     # питання до даних, відповідь на яке підтвердить або спростує гіпотезу


class HypothesisList(BaseModel):
    hypotheses: list[Hypothesis]


PROMPT_TEMPLATE = """You are a data analyst. Below are verified facts computed from the data. Each fact has an ID.

Facts:
{facts}

Propose 5 to 7 hypotheses worth testing next: possible explanations for patterns in the facts,
or relationships that the facts hint at.

Rules:
- A hypothesis is a POSSIBLE explanation, not a conclusion. Phrase it cautiously.
- Use ONLY the facts above. Every hypothesis must list the IDs of the facts it relies on in "fact_ids".
- Numbers in "statement" must be copied EXACTLY from the cited facts. Do not calculate new numbers.
- "check_question" must be a question that can be answered by pandas calculations on the tables mentioned
  in the facts, using only their columns. Its answer should support or refute the hypothesis.
  Make it specific and self-contained (name the table and columns).
- Do not propose hypotheses about causes that cannot be tested with these tables.
- Write "statement" and "check_question" in {language}."""


def make_hypotheses(tables, ask=ask_json, language="Ukrainian"):
    """Факти -> модель -> перевірка чисел. Повертає hypotheses (перевірені), rejected і facts."""
    facts = collect_facts(tables)
    facts_by_id = {fact["id"]: fact for fact in facts}

    prompt = PROMPT_TEMPLATE.format(facts=format_facts(facts), language=language)
    proposal = ask(prompt, HypothesisList)

    verified, rejected = [], []
    for hypothesis in proposal.hypotheses:
        problems = find_problems(hypothesis.statement, hypothesis.fact_ids, facts_by_id)
        if not hypothesis.check_question.strip():
            problems.append("немає питання для перевірки")

        if problems:
            rejected.append({"text": hypothesis.statement, "problems": problems})
        else:
            verified.append(hypothesis.model_dump())
    return {"hypotheses": verified, "rejected": rejected, "facts": facts}


def format_hypotheses(result):
    lines = []
    for number, hypothesis in enumerate(result["hypotheses"], start=1):
        lines.append(f"{number}. {hypothesis['statement']} [{', '.join(hypothesis['fact_ids'])}]")
        lines.append(f"   Як перевірити: {hypothesis['check_question']}")
        lines.append("")
    if not result["hypotheses"]:
        lines.append("Жодна гіпотеза не пройшла перевірку чисел. Спробуйте ще раз.")
    if result["rejected"]:
        lines.append(f"Перевірка відхилила гіпотез: {len(result['rejected'])}.")
    return "\n".join(lines).strip()