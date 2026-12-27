"""Тести циклу без звернень до API: рішення моделі підміняє сценарій."""

from agent.errors import CriticalModelError, TransientModelError
from agent.loop import run_agent

FINISH = {"action": "finish", "arguments": {"answer": "ok"}}
LOOKUP = {"action": "lookup_http_status", "arguments": {"code": "404"}}


def scripted(items):
    """Повертає рішення по черзі; винятки зі списку піднімає."""
    queue = iter(items)

    def decide(goal, observations, step, max_steps):
        item = next(queue)
        if isinstance(item, Exception):
            raise item
        return item

    return decide


def test_lookup_then_finish():
    state = run_agent("Що означає 404?", decide=scripted([LOOKUP, FINISH]))
    assert state.stop_reason == "finish"
    assert state.final_answer == "ok"
    assert state.llm_calls == 2
    assert state.observations[0].startswith("404 Not Found:")


def test_stops_at_max_steps():
    state = run_agent("Зациклитися", decide=lambda *args: LOOKUP, max_steps=4)
    assert state.stop_reason == "max_steps"
    assert state.step == state.llm_calls == 4


def test_unknown_action_becomes_observation():
    bad = {"action": "rm_rf", "arguments": {}}
    state = run_agent("Тест", decide=scripted([bad, FINISH]))
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.trace[0]["rejected"] == bad
    assert state.stop_reason == "finish"


def test_two_actions_in_one_run():
    by_class = {"action": "list_status_class", "arguments": {"status_class": "3xx"}}
    state = run_agent("Клас 3xx", decide=scripted([by_class, LOOKUP, FINISH]))
    assert [r["action"] for r in state.trace] == [
        "list_status_class",
        "lookup_http_status",
        "finish",
    ]


def test_transient_error_costs_a_call_but_not_a_step():
    decide = scripted([TransientModelError("503"), FINISH])
    state = run_agent("Тест", decide=decide, retry_pause=0)
    assert (state.step, state.llm_calls) == (1, 2)
    assert state.stop_reason == "finish"


def test_stops_at_max_llm_calls():
    decide = scripted([TransientModelError("503")] * 9)
    state = run_agent("Тест", decide=decide, max_llm_calls=3, retry_pause=0)
    assert state.stop_reason == "max_llm_calls"
    assert (state.step, state.llm_calls) == (1, 3)


def test_critical_error_stops_at_once():
    state = run_agent("Тест", decide=scripted([CriticalModelError("404")]))
    assert state.stop_reason == "critical_error"
    assert state.llm_calls == 1
