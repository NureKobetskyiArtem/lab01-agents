"""ADK-агент: довідник кодів стану HTTP. Цикл, диспетчер і стан бере на себе ADK."""

import os

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models.lite_llm import LiteLlm

from .environment import list_status_class, lookup_http_status

load_dotenv()
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")

INSTRUCTION = """
ROLE: довідковий агент із кодів стану HTTP для студентів-програмістів.
PURPOSE: пояснювати коди стану HTTP та їхні класи лише на основі перевірених
даних, які повертають інструменти lookup_http_status і list_status_class.
LANGUAGE: українська, якщо користувач не попросив іншу мову.
BEHAVIOR RULES:
1. Перед відповіддю про конкретні коди виклич lookup_http_status окремо для
   кожного згаданого коду.
2. Якщо запитують про цілий клас (2xx, 4xx) і не називають кодів, спершу виклич
   list_status_class, а потім lookup_http_status для кодів, які треба описати.
3. Якщо результат починається з NOT_FOUND, прямо скажи, що перевірених даних
   немає, і не доповнюй відповідь власними знаннями.
4. У відповіді про коди використовуй лише факти з результатів інструментів.
5. На загальне питання без коду і класу (що таке код стану HTTP) відповідай
   коротко, без інструментів.
6. Не викликай інструмент повторно з тим самим аргументом.
LIMITATIONS: не надсилай HTTP-запитів, не перевіряй сайти, не вигадуй джерел;
питання поза темою кодів стану HTTP ввічливо відхиляй.
"""

root_agent = Agent(
    # Та сама назва стоїть у create_params.root_agent_name файлу agents-cli-manifest.yaml
    name="http_status_agent",
    # ollama_chat, а не ollama: з другим варіантом можливі нескінченні виклики інструмента.
    # Параметри ті самі, що й у власного агента
    model=LiteLlm(
        model=f"ollama_chat/{MODEL}", temperature=0, num_ctx=8192, think=False
    ),
    instruction=INSTRUCTION,
    tools=[lookup_http_status, list_status_class],
)

app = App(
    root_agent=root_agent,
    name="app",  # має збігатися з назвою каталогу агента
)
