"""Telegram-бот: приймає CSV-файли, чистить їх автоматично й відповідає на питання про дані."""
import asyncio
import html
import itertools
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

from commands import COMMANDS, format_command_list
from pipeline import prepare_table, table_name_from_filename
from eda import explore_table, format_eda
from nl_query import ask_question, format_output
from ai_cleaner import suggest_value_merges, apply_value_merges
from report import describe_preparation
from summary import make_summary, format_summary
from facts import collect_facts, format_facts
from hypotheses import make_hypotheses, format_hypotheses

load_dotenv()

BUTTONS_PER_ROW = 3       # кнопки перевірки гіпотез: скільки в одному ряду
MAX_CHUNK_LENGTH = 3000   # ліміт Telegram 4096 символів; беремо з запасом, бо екранування HTML подовжує текст

# Кожна пропозиція злиття отримує свій номер, щоб кнопки різних файлів не плутались
merge_offer_numbers = itertools.count(1)

WELCOME = (
    "Привіт! Я помічник з аналізу даних.\n\n"
    "1. Надішліть мені файл CSV (можна кілька).\n"
    "2. Я сам його прочитаю, очищу й покажу, що знайшов.\n"
    "3. Потім питайте про дані звичайними словами, наприклад: «яка середня сума за платформою?». "
    "Я покажу код, який написав, і результат.\n\n"
    "Команди:\n" + format_command_list()
)


def split_into_chunks(text, limit=MAX_CHUNK_LENGTH):
    """Ділить довгий текст на шматки по рядках, щоб кожен вмістився в одне повідомлення."""
    chunks, current = [], ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > limit:
            chunks.append(current)
            current = ""
        current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks


async def reply(update, text, as_code=False, buttons=None):
    """Надсилає текст; as_code=True показує його моноширинним шрифтом (для коду й таблиць).

    Довгий текст ділиться на кілька повідомлень, а кнопки (buttons) додаються лише до останнього.
    """
    message = update.effective_message
    chunks = split_into_chunks(text)
    for number, chunk in enumerate(chunks, start=1):
        body = html.escape(chunk)
        if as_code:
            body = f"<pre>{body}</pre>"
        is_last = number == len(chunks)
        await message.reply_text(body, parse_mode=ParseMode.HTML, reply_markup=buttons if is_last else None)


def print_rejected(function_name, rejected_items):
    """Виводить у термінал, що саме відхилила перевірка чисел. Користувач у Telegram цього не бачить."""
    for item in rejected_items:
        print(f"  [{function_name}] відхилено: {item['text']}")
        print(f"             причини: {item['problems']}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await reply(update, WELCOME)


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await reply(update, "Готово, завантажені файли забуто.")


async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    document = update.message.document
    if not document.file_name.lower().endswith(".csv"):
        await reply(update, "Поки що я приймаю лише файли .csv")
        return

    await reply(update, "Файл отримано, обробляю...")
    telegram_file = await document.get_file()

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "upload.csv"
        await telegram_file.download_to_drive(path)
        try:
            # обробка таблиці може тривати, тому виконуємо її окремо, щоб бот не "завис" для інших
            result = await asyncio.to_thread(prepare_table, path)
        except Exception as error:
            await reply(update, f"Не вдалося обробити файл: {error}")
            return

    table_name = table_name_from_filename(document.file_name)
    context.user_data.setdefault("tables", {})[table_name] = result["table"]
    await reply(update, describe_preparation(table_name, document.file_name, result))

    await offer_value_merges(update, context, table_name)


async def offer_value_merges(update, context, table_name):
    """Просить модель знайти значення-синоніми й показує пропозицію з кнопками. Нічого не змінює."""
    table = context.user_data["tables"][table_name]
    await reply(update, "Шукаю значення, що означають одне й те саме (наприклад, UA і Україна). "
                        "Для цього модель отримає лише списки різних значень колонок, а не рядки таблиці.")
    try:
        suggestions = await asyncio.to_thread(suggest_value_merges, table)
    except Exception as error:
        await reply(update, f"AI-підказка зараз недоступна ({error}). Цей крок пропущено.")
        return

    suggestions = {column: s for column, s in suggestions.items() if s["replacements"]}
    if not suggestions:
        await reply(update, "Модель не знайшла значень, які варто об'єднати.")
        return

    lines = [f"Модель пропонує об'єднати значення в таблиці «{table_name}»:"]
    for column, suggestion in suggestions.items():
        changes = ", ".join(f"{old} -> {new}" for old, new in suggestion["replacements"].items())
        lines.append(f"  «{column}»: {changes}")
    lines.append("\nЦе лише пропозиція. Перевірте, що це справді те саме значення. Застосувати?")

    # Пропозицій може бути кілька (по одній на файл), тому зберігаємо їх під номерами
    offer_number = next(merge_offer_numbers)
    context.user_data.setdefault("pending_merges", {})[offer_number] = (table_name, suggestions)
    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton("Застосувати", callback_data=f"merge:yes:{offer_number}"),
        InlineKeyboardButton("Пропустити", callback_data=f"merge:no:{offer_number}"),
    ]])
    await reply(update, "\n".join(lines), buttons=buttons)


async def handle_merge_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()   # прибирає "годинник" на кнопці

    _, choice, offer_number_text = query.data.split(":")
    pending_merges = context.user_data.get("pending_merges", {})
    pending = pending_merges.pop(int(offer_number_text), None)
    if pending is None:
        await reply(update, "Ці пропозиції вже неактуальні.")
        return
    await query.edit_message_reply_markup(reply_markup=None)   # прибираємо кнопки, щоб не натиснули двічі

    if choice == "no":
        await reply(update, "Добре, залишаю значення як є.")
        return

    table_name, suggestions = pending
    tables = context.user_data["tables"]
    old_table = tables[table_name]
    new_table, new_duplicates = apply_value_merges(old_table, suggestions)
    tables[table_name] = new_table

    lines = [f"Застосовано в таблиці «{table_name}»:"]
    for column in suggestions:
        lines.append(f"  «{column}»: різних значень було {old_table[column].nunique()}, "
                     f"стало {new_table[column].nunique()}")
    if new_duplicates:
        lines.append(f"  Після об'єднання з'явилось {new_duplicates} дублікатів, їх видалено.")
    await reply(update, "\n".join(lines))


async def show_eda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tables = context.user_data.get("tables")
    if not tables:
        await reply(update, "Спершу надішліть файл CSV.")
        return

    for table_name, table in tables.items():
        await reply(update, f"Таблиця «{table_name}»\n\n" + format_eda(explore_table(table)), as_code=True)


async def show_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tables = context.user_data.get("tables")
    if not tables:
        await reply(update, "Спершу надішліть файл CSV.")
        return

    await reply(update, "Готую підсумок. Спершу Python рахує факти, потім модель їх переказує, "
                        "а я перевіряю кожне число...")
    try:
        result = await asyncio.to_thread(make_summary, tables)
    except Exception as error:
        await reply(update, f"Модель зараз недоступна: {error}")
        return

    print_rejected("підсумок", result["rejected"])

    context.user_data["last_facts"] = result["facts"]
    await reply(update, format_summary(result))


async def show_facts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    facts = context.user_data.get("last_facts")
    if facts is None:
        tables = context.user_data.get("tables")
        if not tables:
            await reply(update, "Спершу надішліть файл CSV.")
            return
        facts = collect_facts(tables)

    await reply(update, format_facts(facts), as_code=True)


async def answer_question(update, context, question):
    """Питає модель про дані, виконує код і показує код та результат. Спільна для питань і перевірки гіпотез."""
    tables = context.user_data.get("tables")
    if not tables:
        await reply(update, "Спершу надішліть файл CSV, потім питайте.")
        return

    await reply(update, "Думаю...")
    try:
        answer = await asyncio.to_thread(ask_question, question, tables)
    except Exception as error:
        await reply(update, f"Модель зараз недоступна: {error}")
        return

    if "error" in answer:
        await reply(update, f"Не вдалося відповісти навіть після {answer['attempts']} спроб. "
                            f"Остання помилка: {answer['error']}")
        return

    await reply(update, "Код, який я написав:")
    await reply(update, answer["code"], as_code=True)
    await reply(update, answer["explanation"])
    await reply(update, "Результат:")
    await reply(update, format_output(answer["output"]), as_code=True)


async def handle_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await answer_question(update, context, update.message.text)


async def show_hypotheses(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tables = context.user_data.get("tables")
    if not tables:
        await reply(update, "Спершу надішліть файл CSV.")
        return

    await reply(update, "Формулюю гіпотези на основі фактів про ваші дані...")
    try:
        result = await asyncio.to_thread(make_hypotheses, tables)
    except Exception as error:
        await reply(update, f"Модель зараз недоступна: {error}")
        return

    print_rejected("гіпотези", result["rejected"])

    context.user_data["last_facts"] = result["facts"]
    context.user_data["hypotheses"] = result["hypotheses"]

    text = format_hypotheses(result)
    buttons = None
    if result["hypotheses"]:
        text += "\n\nНатисніть номер гіпотези, щоб перевірити її на даних."
        buttons = hypothesis_buttons(len(result["hypotheses"]))
    await reply(update, text, buttons=buttons)


def hypothesis_buttons(count):
    """Кнопки перевірки гіпотез: на кнопці лише номер гіпотези, по BUTTONS_PER_ROW кнопок у ряд.

    Довгі підписи на кшталт «Перевірити 6» Telegram скорочує до «Пере…», і номер стає не видно.
    """
    buttons = []
    for number in range(1, count + 1):
        buttons.append(InlineKeyboardButton(str(number), callback_data=f"hyp:{number - 1}"))

    rows = []
    for start in range(0, len(buttons), BUTTONS_PER_ROW):
        rows.append(buttons[start:start + BUTTONS_PER_ROW])
    return InlineKeyboardMarkup(rows)


async def check_hypothesis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    index = int(query.data.split(":")[1])
    hypotheses = context.user_data.get("hypotheses", [])
    if index >= len(hypotheses):
        await reply(update, "Ці гіпотези вже неактуальні. Надішліть /hypotheses ще раз.")
        return

    question = hypotheses[index]["check_question"]
    await reply(update, f"Перевіряю гіпотезу {index + 1}: {question}")
    await answer_question(update, context, question)


async def publish_command_menu(app):
    """Показує команди в меню Telegram (кнопка «/» біля поля вводу). Виконується один раз при запуску."""
    menu = []
    for name, description in COMMANDS:
        menu.append(BotCommand(name, description))
    await app.bot.set_my_commands(menu)


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Не знайдено TELEGRAM_BOT_TOKEN. Додайте його у файл .env")

    app = ApplicationBuilder().token(token).post_init(publish_command_menu).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("clear", clear))
    app.add_handler(CommandHandler("eda", show_eda))
    app.add_handler(CommandHandler("summary", show_summary))
    app.add_handler(CommandHandler("facts", show_facts))
    app.add_handler(CommandHandler("hypotheses", show_hypotheses))
    app.add_handler(CallbackQueryHandler(check_hypothesis, pattern="^hyp:"))
    app.add_handler(CallbackQueryHandler(handle_merge_choice, pattern="^merge:"))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_question))

    print("Бот запущено. Зупинити: Ctrl+C")
    app.run_polling()


if __name__ == "__main__":
    main()
