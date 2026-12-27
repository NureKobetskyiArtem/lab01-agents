"""Guardrail: модель пропонує, програма вирішує."""

from .errors import DecisionError

# Білий список дій і обов'язкових аргументів (action space)
ALLOWED_ACTIONS: dict[str, set[str]] = {
    "lookup_http_status": {"code"},
    "list_status_class": {"status_class"},
    "finish": {"answer"},
}


def validate_decision(decision: dict) -> None:
    """Піднімає DecisionError, якщо рішення не можна передати диспетчеру."""
    action = decision.get("action")
    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        raise DecisionError(f"unknown action: {action!r}")

    arguments = decision.get("arguments")
    if not isinstance(arguments, dict):
        raise DecisionError("arguments must be a JSON object")

    expected = ALLOWED_ACTIONS[action]
    if missing := expected - arguments.keys():
        raise DecisionError(f"missing arguments for {action}: {sorted(missing)}")
    if extra := arguments.keys() - expected:
        raise DecisionError(f"unexpected arguments for {action}: {sorted(extra)}")

    for key in expected:
        value = arguments[key]
        if not isinstance(value, str) or not value.strip():
            raise DecisionError(f"argument {key!r} must be a non-empty string")
