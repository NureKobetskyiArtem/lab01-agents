"""Детерміновані перевірки ADK-агента: модель не потрібна."""

from pathlib import Path

import pytest

from app.agent import INSTRUCTION, app, root_agent
from app.environment import NOT_FOUND, list_status_class, lookup_http_status


def test_known_and_unknown_codes() -> None:
    assert lookup_http_status("HTTP 404").startswith("404 Not Found:")
    assert lookup_http_status("418").startswith(NOT_FOUND)


def test_status_class() -> None:
    assert "301 Moved Permanently" in list_status_class("3xx")


def test_tools_are_registered() -> None:
    assert root_agent.tools == [lookup_http_status, list_status_class]
    assert app.name == "app"


@pytest.mark.parametrize(
    "section", ["ROLE:", "PURPOSE:", "LANGUAGE:", "BEHAVIOR RULES:", "LIMITATIONS:"]
)
def test_instruction_sections(section: str) -> None:
    assert section in INSTRUCTION


def test_environment_is_shared_with_manual_agent() -> None:
    root = Path(__file__).parents[3]
    own = root / "adk-agent" / "app" / "environment.py"
    source = root / "manual-agent" / "agent" / "environment.py"
    assert own.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
