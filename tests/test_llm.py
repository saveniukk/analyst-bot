"""Тести вибору моделі й повторів при помилках. Справжніх запитів до Gemini немає."""
import pytest
from google.genai import errors
from pydantic import BaseModel

import llm


class Answer(BaseModel):
    text: str


def api_error(code):
    """Помилка API з потрібним кодом, як її кидає бібліотека google-genai."""
    return errors.APIError(code, {"error": {"code": code, "message": "test", "status": "TEST"}})


class ScriptedModels:
    """Підроблена llm.ask_model: для кожної моделі по черзі повертає відповідь або кидає помилку.

    self.calls зберігає, які моделі викликались і в якому порядку.
    """

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    def __call__(self, model, prompt, schema_class, config):
        self.calls.append(model)
        outcome = self.outcomes[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture
def use_models(monkeypatch):
    """Підміняє ask_model, список моделей і паузи. Повертає функцію: use_models({модель: [результати]})."""
    monkeypatch.setattr(llm, "MODELS", ["model-a", "model-b"])
    monkeypatch.setattr(llm, "FIRST_PAUSE_SECONDS", 0)
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)

    def install(outcomes):
        scripted = ScriptedModels(outcomes)
        monkeypatch.setattr(llm, "ask_model", scripted)
        return scripted

    return install


def test_ask_json_moves_to_next_model_after_429(use_models):
    """Після 429 перша модель не повторюється: одразу відповідає друга."""
    scripted = use_models({"model-a": [api_error(429)], "model-b": [Answer(text="from b")]})

    answer = llm.ask_json("prompt", Answer)

    assert answer == Answer(text="from b")
    assert scripted.calls == ["model-a", "model-b"]


def test_ask_json_skips_resting_model_on_next_call(use_models):
    """Модель, що отримала 429, «відпочиває»: наступний виклик її пропускає."""
    scripted = use_models({
        "model-a": [api_error(429)],
        "model-b": [Answer(text="first"), Answer(text="second")],
    })
    llm.ask_json("prompt", Answer)

    llm.ask_json("prompt", Answer)

    assert scripted.calls == ["model-a", "model-b", "model-b"]


def test_ask_json_retries_503_and_then_succeeds(use_models):
    """503 двічі, потім успіх: та сама модель відповідає з третьої спроби."""
    scripted = use_models({"model-a": [api_error(503), api_error(503), Answer(text="ok")]})

    answer = llm.ask_json("prompt", Answer)

    assert answer == Answer(text="ok")
    assert scripted.calls == ["model-a", "model-a", "model-a"]


def test_ask_json_passes_400_without_retries(use_models):
    """Помилка 400 не повторюється й не переходить до іншої моделі, а передається далі."""
    scripted = use_models({"model-a": [api_error(400)]})

    with pytest.raises(errors.APIError):
        llm.ask_json("prompt", Answer)

    assert scripted.calls == ["model-a"]


def test_ask_json_raises_runtime_error_when_all_models_fail(use_models):
    """Обидві моделі тричі дають 503: RuntimeError з поясненням."""
    use_models({
        "model-a": [api_error(503), api_error(503), api_error(503)],
        "model-b": [api_error(503), api_error(503), api_error(503)],
    })

    with pytest.raises(RuntimeError, match="Жодна модель не відповіла"):
        llm.ask_json("prompt", Answer)


def test_ask_json_raises_runtime_error_when_all_models_rest(use_models):
    """Обидві моделі «відпочивають» після 429: RuntimeError з порадою спробувати пізніше."""
    use_models({"model-a": [], "model-b": []})
    llm.resting_until["model-a"] = llm.time.time() + 60
    llm.resting_until["model-b"] = llm.time.time() + 60

    with pytest.raises(RuntimeError, match="Спробуйте за хвилину"):
        llm.ask_json("prompt", Answer)
