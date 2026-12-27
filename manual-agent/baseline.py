"""Базова лінія: один виклик LLM без циклу, дій і середовища."""

from agent.reasoning import call_model


def one_shot_answer(goal: str) -> str:
    return call_model(goal)
