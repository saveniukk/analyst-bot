"""Тести списку команд бота: що їх видно користувачу."""
import pytest

import bot
from commands import COMMANDS, format_command_list

COMMAND_IDS = [name for name, description in COMMANDS]


@pytest.mark.parametrize("name, description", COMMANDS, ids=COMMAND_IDS)
def test_command_is_listed_in_command_list(name, description):
    """Кожна команда є в тексті списку команд."""
    command_list = format_command_list()

    assert f"/{name}: {description}" in command_list


@pytest.mark.parametrize("name, description", COMMANDS, ids=COMMAND_IDS)
def test_command_is_listed_in_welcome(name, description):
    """Кожна команда є у вітальному повідомленні бота."""
    assert f"/{name}" in bot.WELCOME


@pytest.mark.parametrize("name, description", COMMANDS, ids=COMMAND_IDS)
def test_command_description_is_not_empty(name, description):
    """Опис кожної команди непорожній."""
    assert description.strip() != ""
