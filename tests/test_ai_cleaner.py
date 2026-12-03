"""Тести AI-підказок про значення-синоніми: Python перевіряє все, що пропонує модель."""
import pandas as pd

from ai_cleaner import MergeGroup, MergeProposal, apply_value_merges, suggest_value_merges, verify_proposal

EXISTING_VALUES = {"UA", "Україна", "Ukr", "PL"}


def test_verify_proposal_rejects_value_missing_from_column():
    """Значення Ukraine немає в колонці, тому його не приймають."""
    proposal = MergeProposal(groups=[MergeGroup(canonical="UA", variants=["Ukraine"])])

    replacements, rejected = verify_proposal(proposal, EXISTING_VALUES)

    assert replacements == {}
    assert rejected == ["'Ukraine': такого значення нема в колонці"]


def test_verify_proposal_rejects_chain():
    """Ланцюжок Ukr -> Україна, Україна -> UA відхиляє перший крок, бо його ціль сама замінюється."""
    proposal = MergeProposal(groups=[
        MergeGroup(canonical="Україна", variants=["Ukr"]),
        MergeGroup(canonical="UA", variants=["Україна"]),
    ])

    replacements, rejected = verify_proposal(proposal, EXISTING_VALUES)

    assert replacements == {"Україна": "UA"}
    assert rejected == ["'Ukr': її цільове значення 'Україна' саме замінюється"]


def test_verify_proposal_rejects_double_assignment():
    """Значення, віднесене до двох груп, лишається лише в першій."""
    proposal = MergeProposal(groups=[
        MergeGroup(canonical="UA", variants=["Ukr"]),
        MergeGroup(canonical="PL", variants=["Ukr"]),
    ])

    replacements, rejected = verify_proposal(proposal, EXISTING_VALUES)

    assert replacements == {"Ukr": "UA"}
    assert rejected == ["'Ukr': вже віднесено до іншої групи"]


def test_verify_proposal_accepts_correct_proposal():
    """Коректна пропозиція приймається повністю й без зауважень."""
    proposal = MergeProposal(groups=[MergeGroup(canonical="UA", variants=["Україна", "Ukr"])])

    replacements, rejected = verify_proposal(proposal, EXISTING_VALUES)

    assert replacements == {"Україна": "UA", "Ukr": "UA"}
    assert rejected == []


def test_suggest_value_merges_returns_verified_replacements(fake_model):
    """Модель викликається для текстової колонки, а її пропозиція повертається як заміни."""
    table = pd.DataFrame({"homeland": ["UA", "Україна", "PL"], "parcels": [1, 2, 3]})
    ask = fake_model(MergeProposal(groups=[MergeGroup(canonical="UA", variants=["Україна"])]))

    suggestions = suggest_value_merges(table, ask=ask)

    assert suggestions == {"homeland": {"replacements": {"Україна": "UA"}, "rejected": []}}


def test_apply_value_merges_replaces_values():
    """Після злиття замість Україна стоїть UA."""
    table = pd.DataFrame({"homeland": ["UA", "Україна", "PL"], "parcels": [1, 2, 3]})
    suggestions = {"homeland": {"replacements": {"Україна": "UA"}, "rejected": []}}

    merged_table, removed_duplicates = apply_value_merges(table, suggestions)

    assert merged_table["homeland"].tolist() == ["UA", "UA", "PL"]


def test_apply_value_merges_removes_new_duplicates():
    """Рядки UA,1 і Україна,1 після злиття однакові: один видаляється й рахується."""
    table = pd.DataFrame({"homeland": ["UA", "Україна", "PL"], "parcels": [1, 1, 3]})
    suggestions = {"homeland": {"replacements": {"Україна": "UA"}, "rejected": []}}

    merged_table, removed_duplicates = apply_value_merges(table, suggestions)

    assert removed_duplicates == 1
    assert len(merged_table) == 2
