import pytest

from agent.errors import DecisionError
from agent.reasoning import parse_decision
from agent.validator import validate_decision


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "lookup_http_status", "arguments": {"code": "404"}},
        {"action": "list_status_class", "arguments": {"status_class": "4xx"}},
        {"action": "finish", "arguments": {"answer": "Готово."}},
    ],
)
def test_valid_decisions(decision):
    validate_decision(decision)


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "delete_files", "arguments": {}},  # дії немає в білому списку
        {"action": ["finish"], "arguments": {}},  # назва дії не рядок
        {"action": "lookup_http_status", "arguments": {}},  # бракує аргументу
        {"action": "lookup_http_status", "arguments": {"code": 404}},  # хибний тип
        {"action": "lookup_http_status", "arguments": {"code": "404", "x": "1"}},  # зайвий аргумент
        {"action": "finish"},  # немає arguments
    ],
)
def test_invalid_decisions(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)


@pytest.mark.parametrize("text", ["Мабуть, варто пошукати 404", '{"action": ', "[]", None])
def test_invalid_json(text):
    with pytest.raises(DecisionError):
        parse_decision(text)
