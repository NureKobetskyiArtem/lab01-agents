"""Експеримент (МВ, розділ 8): one-shot і власний агент на запитах A-F.

Запуск: uv run python experiment.py [--repeats 3] [--types ABCDEF]
Результати дописуються в ../experiment/manual.json, тому після збою скрипт
можна запустити ще раз: виконані прогони він пропускає. Код виходу 1 означає,
що частина прогонів не виконана, 2 - що модель недоступна.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from agent.errors import CriticalModelError, TransientModelError
from agent.loop import run_agent
from agent.reasoning import MODEL, token_log
from baseline import one_shot_answer
from main import save_trace

FOLDER = Path(__file__).parent.parent / "experiment"
OUTPUT = FOLDER / "manual.json"


def one_shot(query: str) -> dict:
    return {
        "answer": one_shot_answer(query),
        "llm_calls": 1,
        "actions": [],
        "stop_reason": "single_call",
    }


def manual(query: str, name: str) -> dict:
    state = run_agent(query)
    save_trace(state, name)
    if state.stop_reason == "critical_error":
        raise CriticalModelError(state.final_answer)
    if state.stop_reason == "max_llm_calls":
        raise TransientModelError(state.final_answer)
    return {
        "answer": state.final_answer,
        "llm_calls": state.llm_calls,
        "actions": [
            {"name": r["action"], "arguments": r["arguments"], "result": r["observation"]}
            for r in state.trace
            if r["action"] != "finish"
        ],
        "stop_reason": state.stop_reason,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--types", default="ABCDEF")
    args = parser.parse_args()
    queries = json.loads((FOLDER / "queries.json").read_text(encoding="utf-8"))
    rows = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else []
    done = {(r["type"], r["system"], r["repeat"]) for r in rows}
    skipped = 0

    try:
        one_shot_answer("Привіт")  # завантажує модель у пам'ять, щоб перший замір був чесним
    except (TransientModelError, CriticalModelError) as exc:
        print(f"Зупинка: {exc}")
        sys.exit(2)

    for repeat in range(1, args.repeats + 1):
        for kind, query in queries.items():
            if kind not in args.types:
                continue
            for system in ("one-shot", "manual"):
                if (kind, system, repeat) in done or (system == "one-shot" and repeat > 1):
                    continue
                print(f"\n=== {kind} | {system} | прогін {repeat}: {query}")
                tokens, started = sum(token_log), time.perf_counter()
                try:
                    if system == "one-shot":
                        result = one_shot(query)
                    else:
                        result = manual(query, f"exp_{kind}{repeat}")
                except TransientModelError as exc:
                    print(f"Пропущено: {exc}")
                    skipped += 1
                    continue
                except CriticalModelError as exc:
                    print(f"Зупинка: {exc}")
                    sys.exit(2)
                rows.append(
                    {
                        "type": kind,
                        "system": system,
                        "repeat": repeat,
                        "query": query,
                        "model": MODEL,
                        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "seconds": round(time.perf_counter() - started, 2),
                        "tokens": sum(token_log) - tokens,
                        **result,
                    }
                )
                OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nВиконано прогонів: {len(rows)}, залишилося: {skipped}")
    sys.exit(1 if skipped else 0)


if __name__ == "__main__":
    main()
