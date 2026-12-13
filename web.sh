#!/usr/bin/env bash
# Sobe a interface web do assistente, localmente:
#   - API FastAPI (api/main.py) em http://localhost:8000
#   - frontend React (frontend/) em http://localhost:5173
#
# Uso: ./web.sh        (Ctrl+C encerra os dois)
#
# Antes, o Qdrant precisa ter a coleção indexada (./pipeline.sh faz isso).

set -euo pipefail

# Roda sempre a partir da raiz do projeto (a pasta deste script)
cd "$(dirname "$0")"

PYTHON="${PYTHON:-.venv/bin/python}"

if [ ! -x "$PYTHON" ]; then
    echo "Python não encontrado em $PYTHON. Crie o ambiente: python -m venv .venv && pip install -r requirements.txt"
    exit 1
fi
if [ ! -f .env ]; then
    echo "Arquivo .env não encontrado: ele precisa de QDRANT_URL, QDRANT_API_KEY e STUDIO_API_KEY (veja o readme)."
    exit 1
fi
if [ ! -d frontend/node_modules ]; then
    echo "▶ Instalando as dependências do frontend (npm install)..."
    npm --prefix frontend install
fi

# Ao sair (Ctrl+C ou erro), encerra os processos que este script abriu
PIDS=()
encerrar() {
    trap - INT TERM EXIT
    echo
    echo "Encerrando a API e o frontend..."
    for pid in "${PIDS[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
}
trap encerrar INT TERM EXIT

echo "▶ Subindo a API em http://localhost:8000 (carrega o modelo de embedding e conecta ao Qdrant)..."
"$PYTHON" -m uvicorn api.main:app --port 8000 &
PIDS+=($!)
API_PID=$!

# O frontend só sobe com a API pronta: antes disso, o proxy do Vite responde 502
echo "  Esperando a API ficar pronta..."
until curl -sf http://localhost:8000/api/saude >/dev/null 2>&1; do
    if ! kill -0 "$API_PID" 2>/dev/null; then
        echo "A API parou antes de ficar pronta. Veja o erro acima."
        exit 1
    fi
    sleep 1
done
echo "✓ API pronta."

echo "▶ Subindo o frontend em http://localhost:5173..."
npm --prefix frontend run dev -- --port 5173 --strictPort &
PIDS+=($!)

echo
echo "Abra http://localhost:5173 no navegador. Ctrl+C encerra."
wait
