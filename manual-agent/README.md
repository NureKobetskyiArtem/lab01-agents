# manual-agent

Агент без фреймворку: сам веде цикл Observe, Reason, Act, Evaluate і відповідає про коди стану HTTP.

```bash
ollama pull qwen3.5:9b
cp .env.example .env
uv sync
uv run python main.py "Коли повертати 400, 401 чи 403?"
uv run python main.py "Що таке код стану HTTP?" --mode oneshot
uv run python failure_demo.py max_steps
uv run pytest -q
```

Журнали запусків зберігаються в `traces/`.
