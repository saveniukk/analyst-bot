"""Виклики Gemini"""
import time
from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

# Моделі пробуємо по черзі: якщо перша недоступна, береться наступна
MODELS = ["gemini-4-hydrogen", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite"]

QUOTA_EXCEEDED_CODE = 429                # ліміт запитів для цієї моделі вичерпано
SERVER_PROBLEM_CODES = (500, 503, 504)   # проблеми на боці сервера: можливо, наступна спроба вдасться

ATTEMPTS_PER_MODEL = 3
FIRST_PAUSE_SECONDS = 2                  # пауза між спробами подвоюється: 2, 4, ...
QUOTA_COOLDOWN_SECONDS = 60              # скільки не чіпаємо модель після помилки 429

# Модель -> момент часу, до якого її не пробуємо (бо ліміт щойно вичерпано)
resting_until = {}


def model_is_resting(model):
    """True, якщо модель нещодавно відповіла помилкою 429 і ще «відпочиває»."""
    return time.time() < resting_until.get(model, 0)


def ask_model(model, prompt, schema_class, config):
    """Робить один запит до однієї моделі й повертає відповідь як об'єкт schema_class."""
    client = genai.Client()
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    return schema_class.model_validate_json(response.text)


def try_model(model, prompt, schema_class, config):
    """Питає одну модель, повторюючи запит при проблемах сервера.

    Повертає (відповідь, None) або (None, помилка), якщо від цієї моделі відповіді не буде.
    Помилки, які повторювати марно (поганий ключ тощо), передаються далі як є.
    """
    pause = FIRST_PAUSE_SECONDS
    last_error = None

    for attempt in range(1, ATTEMPTS_PER_MODEL + 1):
        try:
            return ask_model(model, prompt, schema_class, config), None

        except errors.APIError as error:
            code = getattr(error, "code", None)

            if code == QUOTA_EXCEEDED_CODE:
                # Повторювати за дві секунди марно: ліміт скидається не так швидко.
                # Тому одразу віддаємо модель на відпочинок і йдемо до наступної.
                resting_until[model] = time.time() + QUOTA_COOLDOWN_SECONDS
                print(f"  {model}: ліміт вичерпано (429), переходжу до іншої моделі")
                return None, error

            if code not in SERVER_PROBLEM_CODES:
                raise   # інша помилка (наприклад, поганий ключ): повторювати марно

            last_error = error
            print(f"  {model}: помилка {code}, спроба {attempt} з {ATTEMPTS_PER_MODEL}")
            if attempt < ATTEMPTS_PER_MODEL:
                time.sleep(pause)
                pause = pause * 2

    return None, last_error


def ask_json(prompt, schema_class):
    """Питає модель і повертає відповідь як об'єкт schema_class (клас Pydantic).

    Якщо модель не відповідає (ліміт або перевантаження), пробує наступну зі списку MODELS.
    """
    config = {
        "response_mime_type": "application/json",
        "response_json_schema": schema_class.model_json_schema(),
    }

    last_error = None
    for model in MODELS:
        if model_is_resting(model):
            continue

        answer, error = try_model(model, prompt, schema_class, config)
        if error is None:
            return answer
        last_error = error

    if last_error is None:
        raise RuntimeError("Ліміти всіх моделей щойно вичерпано. Спробуйте за хвилину.")
    raise RuntimeError(f"Жодна модель не відповіла. Остання помилка: {last_error}")