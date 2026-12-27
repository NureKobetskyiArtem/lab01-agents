#!/usr/bin/env bash
# Виконує всю лабораторну на локальній моделі й збирає результати в lab01-results.zip.
# Запуск із кореня репозиторію: bash run_lab.sh
# Після збою можна запустити ще раз: виконані прогони та кроки пропускаються.
set -uo pipefail
cd "$(dirname "$0")"
# На Mac не даємо комп'ютеру заснути, поки триває експеримент
if command -v caffeinate >/dev/null && [ -z "${LAB_AWAKE:-}" ]; then
  LAB_AWAKE=1 exec caffeinate -i bash run_lab.sh
fi
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
API="http://localhost:11434"
mkdir -p logs

step() { echo; echo "######## $1"; }

# attempt <назва> <команда>: виконує крок один раз, після збою повторює до 3 разів
attempt() {
  local log="logs/$1.txt" i
  [ -f "logs/.$1.done" ] && { echo "$1: уже виконано"; return 0; }
  for i in 1 2 3; do
    bash -c "$2" 2>&1 | tee "$log"
    [ "${PIPESTATUS[0]}" -eq 0 ] && { touch "logs/.$1.done"; return 0; }
    echo "Спроба $i не вдалася"; sleep 5
  done
  echo "УВАГА: крок $1 не виконано"
}

step "1/6 Інструменти й модель"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
command -v agents-cli >/dev/null || uv tool install -q google-agents-cli
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
if ! curl -sf "$API/api/version" >/dev/null; then
  (ollama serve >/dev/null 2>&1 &)
  for _ in $(seq 1 30); do curl -sf "$API/api/version" >/dev/null && break; sleep 1; done
fi
curl -sf "$API/api/version" >/dev/null || { echo "Зупинка: Ollama не запустилася"; exit 1; }

if [ ! -f manual-agent/.env ]; then
  # 9b потребує близько 8 ГБ пам'яті, тому для комп'ютерів до 16 ГБ беремо 4b
  bytes=$(sysctl -n hw.memsize 2>/dev/null || awk '/MemTotal/{print $2 * 1024}' /proc/meminfo)
  model="qwen3.5:9b"
  [ "$bytes" -lt 16000000000 ] && model="qwen3.5:4b"
  printf 'OLLAMA_API_BASE="%s"\nOLLAMA_MODEL="%s"\n' "$API" "$model" > manual-agent/.env
  cp manual-agent/.env adk-agent/.env
fi
MODEL=$(sed -n 's/^OLLAMA_MODEL="\(.*\)"/\1/p' manual-agent/.env)
echo "Модель: $MODEL"
ollama pull "$MODEL" || { echo "Зупинка: модель не завантажено"; exit 1; }

step "2/6 Версії та залежності"
[ -d .git ] || git init -q
(cd manual-agent && uv sync -q) && (cd adk-agent && uv sync -q --extra lint) || exit 1
{
  uname -sr
  command -v sw_vers >/dev/null && sw_vers -productVersion
  command -v sw_vers >/dev/null && sysctl -n machdep.cpu.brand_string hw.memsize
  git --version; uv --version; uv python list 2>/dev/null | grep -m1 'cpython-3.12'
  agents-cli --version; ollama --version; ollama list | grep -F "$MODEL"
  git check-ignore -v .env
} | tee logs/versions.txt

step "3/6 Тести і lint"
(cd manual-agent && uv run pytest -q) 2>&1 | tee logs/pytest_manual.txt
(cd adk-agent && agents-cli lint) 2>&1 | tee logs/adk_lint.txt

step "4/6 Експеримент: 42 прогони"
for _ in 1 2 3; do
  (cd manual-agent && uv run python experiment.py) 2>&1 | tee -a logs/experiment_manual.txt
  manual=${PIPESTATUS[0]}
  (cd adk-agent && uv run python experiment.py) 2>&1 | tee -a logs/experiment_adk.txt
  adk=${PIPESTATUS[0]}
  [ "$manual" -eq 0 ] && [ "$adk" -eq 0 ] && break
done
[ "$manual" -eq 0 ] && [ "$adk" -eq 0 ] || echo "УВАГА: частину прогонів не виконано"

step "5/6 Дві відмови"
attempt failure_max_steps "cd manual-agent && uv run python failure_demo.py max_steps"
attempt failure_unknown_action "cd manual-agent && uv run python failure_demo.py unknown_action"

step "6/6 agents-cli run і тести ADK"
attempt agents_cli_run "cd adk-agent && agents-cli run 'Чим відрізняються коди 301 і 304?'"
attempt pytest_adk "cd adk-agent && uv run pytest tests/unit tests/integration -q"

uv run --no-project python - <<'PY'
import zipfile
from pathlib import Path
with zipfile.ZipFile("lab01-results.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for folder in ("logs", "experiment", "manual-agent/traces"):
        for path in sorted(Path(folder).rglob("*")):
            if path.is_file():
                archive.write(path)
PY
echo; echo "ГОТОВО: lab01-results.zip"
[ "$(uname)" = Darwin ] && open -R lab01-results.zip
exit 0
