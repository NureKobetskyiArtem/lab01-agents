"""Демонстрація двох відмов на справжній моделі (крок 16 завдання).

max_steps      - модель тимчасово не знає про дію finish, тож мета недосяжна;
unknown_action - перше рішення підмінено вигаданою дією, далі вирішує модель.
Файли агента при цьому не змінюються.
"""

import argparse
import sys

from agent.loop import run_agent
from agent.reasoning import (
    AGENT_INSTRUCTION,
    build_observation,
    call_model,
    get_decision,
    parse_decision,
)
from main import save_trace

# Заборони "не обирай finish" замало: модель її проігнорувала і завершила роботу
# (traces/failure_max_steps_20261227_174614.json), тому дію прибрано з інструкції зовсім
NO_FINISH = (
    AGENT_INSTRUCTION.split("3. finish")[0]
    + """
Return valid JSON only:
{"action": "lookup_http_status | list_status_class",
 "arguments": {...},
 "decision_summary": "one short sentence: why this action"}
"""
)


def never_finish(goal, observations, step, max_steps):
    prompt = build_observation(goal, observations, step, max_steps).replace(", finish", "")
    return parse_decision(call_model(prompt, system=NO_FINISH, as_json=True))


def fake_first_step(goal, observations, step, max_steps):
    if step == 1:
        return {"action": "search_google", "arguments": {"query": goal}}
    return get_decision(goal, observations, step, max_steps)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["max_steps", "unknown_action"])
    case = parser.parse_args().case
    if case == "max_steps":
        state = run_agent("Що означає код 404?", decide=never_finish, max_steps=4)
    else:
        state = run_agent("Що означає код 404?", decide=fake_first_step)
    if state.stop_reason in ("critical_error", "max_llm_calls"):
        print(state.final_answer)
        sys.exit(2 if state.stop_reason == "critical_error" else 1)
    print(f"\nFINAL ANSWER:\n{state.final_answer}")
    print(
        f"\n[{case}] steps: {state.step}, LLM calls: {state.llm_calls}, stop: {state.stop_reason}"
    )
    print(f"trace saved: {save_trace(state, 'failure_' + case).name}")


if __name__ == "__main__":
    main()
