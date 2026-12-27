"""Експеримент (МВ, розділ 8): ADK-агент на тих самих запитах A-F.

Запуск: uv run python experiment.py [--repeats 3] [--types ABCDEF]
Виклики моделі та інструментів рахуються за подіями сесії ADK. Виконані
прогони скрипт пропускає. Код виходу 1 означає, що частина прогонів ще не
виконана.
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import MODEL, root_agent

FOLDER = Path(__file__).parent.parent / "experiment"
OUTPUT = FOLDER / "adk.json"
MAX_LLM_CALLS = 8


def ask(query: str) -> dict:
    """Один запуск агента в новій сесії."""
    sessions = InMemorySessionService()
    session = sessions.create_session_sync(user_id="lab", app_name="lab01")
    runner = Runner(agent=root_agent, session_service=sessions, app_name="lab01")
    calls: list[dict] = []
    answer, llm_calls, tokens = "", 0, 0
    for event in runner.run(
        user_id="lab",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=query)]),
        run_config=RunConfig(max_llm_calls=MAX_LLM_CALLS),
    ):
        if event.error_code:
            raise RuntimeError(f"{event.error_code}: {event.error_message}")
        if event.usage_metadata:  # відповідь моделі, а не результат інструмента
            llm_calls += 1
            tokens += event.usage_metadata.total_token_count or 0
        for call in event.get_function_calls():
            calls.append({"name": call.name, "arguments": call.args, "id": call.id})
        for reply in event.get_function_responses():
            for item in calls:
                if item.get("id") == reply.id:
                    item["result"] = (reply.response or {}).get("result")
        if event.is_final_response() and event.content and event.content.parts:
            answer = "".join(p.text or "" for p in event.content.parts if not p.thought)
    for item in calls:
        item.pop("id", None)
    return {
        "answer": answer,
        "llm_calls": llm_calls,
        "tokens": tokens,
        "actions": calls,
        "stop_reason": "final_response",
    }


def main() -> None:
    logging.disable(logging.CRITICAL)  # помилки моделі скрипт друкує сам, одним рядком
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--types", default="ABCDEF")
    args = parser.parse_args()
    queries = json.loads((FOLDER / "queries.json").read_text(encoding="utf-8"))
    rows = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else []
    done = {(r["type"], r["repeat"]) for r in rows}
    skipped = 0

    ask("Привіт")  # завантажує модель у пам'ять, щоб перший замір був чесним
    for repeat in range(1, args.repeats + 1):
        for kind, query in queries.items():
            if kind not in args.types or (kind, repeat) in done:
                continue
            print(f"\n=== {kind} | adk | прогін {repeat}: {query}")
            started = time.perf_counter()
            try:
                result = ask(query)
            except Exception as exc:  # LiteLLM має власну ієрархію помилок
                print(f"Пропущено: {str(exc)[:200]}")
                skipped += 1
                continue
            seconds = round(time.perf_counter() - started, 2)
            for action in result["actions"]:
                print(f"  TOOL {action['name']} {action['arguments']}")
            print(result["answer"])
            rows.append(
                {
                    "type": kind,
                    "system": "adk",
                    "repeat": repeat,
                    "query": query,
                    "model": MODEL,
                    "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "seconds": seconds,
                    **result,
                }
            )
            OUTPUT.write_text(
                json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    print(f"\nВиконано прогонів: {len(rows)}, залишилося: {skipped}")
    sys.exit(1 if skipped else 0)


if __name__ == "__main__":
    main()
