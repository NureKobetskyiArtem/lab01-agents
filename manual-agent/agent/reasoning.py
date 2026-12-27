"""Компонент прийняття рішень: LLM як політика policy(state) -> action."""

import json
import os

import httpx2
from dotenv import load_dotenv

from .errors import CriticalModelError, DecisionError, TransientModelError

load_dotenv()

MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
API_BASE = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
# Однакові параметри має й ADK-агент, інакше порівняння буде нечесним
OPTIONS = {"temperature": 0, "num_ctx": 8192}

AGENT_INSTRUCTION = """
You are the decision component of a small reference agent for HTTP status codes.
You do not chat. On every call you choose exactly one action.

Available actions:
1. lookup_http_status
   Use it when verified information about one status code is needed.
   Arguments: {"code": string}   e.g. "404"
2. list_status_class
   Use it when the goal is about a whole class and the codes are not named.
   Arguments: {"status_class": string}   one of "1xx", "2xx", "3xx", "4xx", "5xx"
3. finish
   Use it when the verified observations are enough to reach the goal, when the
   environment reported that the information does not exist, or when the goal is
   a general question that names no code and no class.
   Arguments: {"answer": string}   final answer in Ukrainian

Return valid JSON only:
{"action": "lookup_http_status | list_status_class | finish",
 "arguments": {...},
 "decision_summary": "one short sentence: why this action"}

Rules:
- Look up every code named in the goal, one code per step.
- In the final answer about codes use only facts from VERIFIED OBSERVATIONS.
- If an observation starts with NOT_FOUND, say the information is missing; do not invent it.
- If an observation starts with ERROR, fix your previous decision.
- Do not repeat an action that is already present in the observations.
- decision_summary is one sentence; do not reveal hidden chain-of-thought.
"""

# Токени кожного успішного виклику моделі, потрібні для порівняння вартості
token_log: list[int] = []


def call_model(contents: str, system: str | None = None, as_json: bool = False) -> str:
    """Один виклик локальної моделі через REST API Ollama."""
    messages = [{"role": "user", "content": contents}]
    if system:
        messages.insert(0, {"role": "system", "content": system})
    body = {
        "model": MODEL,
        "messages": messages,
        "options": OPTIONS,
        "think": False,
        "stream": False,
    }
    if as_json:
        body["format"] = "json"
    try:
        response = httpx2.post(f"{API_BASE}/api/chat", json=body, timeout=900)
    except httpx2.ConnectError as exc:
        raise CriticalModelError(f"Ollama не відповідає за адресою {API_BASE}") from exc
    except httpx2.TransportError as exc:
        raise TransientModelError(f"збій з'єднання: {type(exc).__name__}") from exc
    if response.status_code != 200:
        kind = TransientModelError if response.status_code >= 500 else CriticalModelError
        raise kind(f"Ollama {response.status_code}: {response.text[:200]}")
    data = response.json()
    token_log.append(data.get("prompt_eval_count", 0) + data.get("eval_count", 0))
    return data["message"]["content"]


def build_observation(goal: str, observations: list[str], step: int, max_steps: int) -> str:
    """OBSERVE: формує те, що бачить модель на поточному кроці."""
    known = "\n".join(f"- {item}" for item in observations) or "None yet."
    return (
        f"GOAL:\n{goal}\n\n"
        f"CURRENT STEP: {step} of {max_steps}\n\n"
        f"VERIFIED OBSERVATIONS:\n{known}\n\n"
        "AVAILABLE ACTIONS: lookup_http_status, list_status_class, finish\n"
        "Choose the next action."
    )


def parse_decision(text: str | None) -> dict:
    """Перетворює текст відповіді моделі на словник або піднімає DecisionError."""
    try:
        decision = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise DecisionError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(decision, dict):
        raise DecisionError("decision must be a JSON object")
    return decision


def get_decision(
    goal: str,
    observations: list[str],
    step: int,
    max_steps: int,
) -> dict:
    """REASON: один виклик LLM повертає одне структуроване рішення."""
    prompt = build_observation(goal, observations, step, max_steps)
    return parse_decision(call_model(prompt, system=AGENT_INSTRUCTION, as_json=True))
