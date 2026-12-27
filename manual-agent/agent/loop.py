"""Оркестрація: цикл Observe -> Reason -> Validate -> Act -> Update -> Evaluate."""

import time
from collections.abc import Callable

from .environment import list_status_class, lookup_http_status
from .errors import CriticalModelError, DecisionError, LLMBudgetError, TransientModelError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

# Порівняння трьох кодів: 3 пошуки + finish = 4 кроки. Ще один крок потрібен,
# якщо спершу запитано клас, і один лишається на виправлення помилки моделі.
MAX_STEPS = 6
# Крок може коштувати кілька викликів LLM: після збою зв'язку чи 5xx запит повторюють.
MAX_LLM_CALLS = 8
RETRY_PAUSE = 5.0

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM
DecideFn = Callable[[str, list[str], int, int], dict]


def execute_action(decision: dict, state: AgentState) -> str | None:
    """Dispatcher: перетворює перевірене рішення на виклик Python-функції."""
    action = decision["action"]
    args = decision["arguments"]
    if action == "lookup_http_status":
        return lookup_http_status(args["code"])
    if action == "list_status_class":
        return list_status_class(args["status_class"])
    if action == "finish":
        stop(state, "finish", args["answer"])
        return None
    raise DecisionError(f"no handler for action {action!r}")


def stop(state: AgentState, reason: str, answer: str) -> None:
    """Фіксує завершення: чому агент зупинився і що побачить користувач."""
    state.finished = True
    state.stop_reason = reason
    state.final_answer = answer


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION:      {record['action']} {record['arguments'] or ''}")
    if record["decision_summary"]:
        print(f"  DECISION:    {record['decision_summary']}")
    if record["observation"] is not None:
        print(f"  OBSERVATION: {record['observation']}")


def reason(
    state: AgentState, decide: DecideFn, max_steps: int, max_llm_calls: int, retry_pause: float
) -> dict:
    """REASON: отримує рішення моделі, після тимчасових відмов моделі повторює запит."""
    while state.llm_calls < max_llm_calls:
        state.llm_calls += 1
        try:
            return decide(state.goal, state.observations, state.step, max_steps)
        except TransientModelError as exc:
            print(f"  {exc}. Повтор через {retry_pause:.0f} с")
            time.sleep(retry_pause)
    raise LLMBudgetError(f"вичерпано ліміт викликів моделі ({max_llm_calls})")


def run_agent(
    goal: str,
    decide: DecideFn = get_decision,
    max_steps: int = MAX_STEPS,
    max_llm_calls: int = MAX_LLM_CALLS,
    retry_pause: float = RETRY_PAUSE,
) -> AgentState:
    """Веде агента від мети до зупинки і повертає його кінцевий стан."""
    state = AgentState(goal=goal)

    while not state.finished:
        # EVALUATE (бюджет): ліміт кроків перевіряють до нового виклику LLM
        if state.step >= max_steps:
            stop(state, "max_steps", f"Агент зупинився: вичерпано ліміт кроків ({max_steps}).")
            break

        state.step += 1
        record: dict = {"step": state.step}
        decision: dict | None = None
        started = time.perf_counter()
        try:
            decision = reason(state, decide, max_steps, max_llm_calls, retry_pause)
            validate_decision(decision)  # VALIDATE
            observation = execute_action(decision, state)  # ACT
            record.update(
                action=decision["action"],
                arguments=decision["arguments"],
                decision_summary=decision.get("decision_summary", ""),
            )
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(action="rejected", arguments=None, decision_summary="", rejected=decision)
        except (LLMBudgetError, CriticalModelError) as exc:
            # Наступний крок не допоможе: немає бюджету або самої моделі
            budget = isinstance(exc, LLMBudgetError)
            stop(state, "max_llm_calls" if budget else "critical_error", f"Агент зупинився: {exc}.")
            observation = f"ERROR: {exc}"
            record.update(action="stopped", arguments=None, decision_summary="")

        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)  # UPDATE STATE
        print_step(record)

    return state
