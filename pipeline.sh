#!/usr/bin/env bash
# Roda o pipeline completo do assistente:
#   1. download das leis  →  2. extração e chunking  →  3. indexação no Qdrant  →  4. chat
#
# Uso (da raiz ou de qualquer pasta):
#   ./pipeline.sh                  # termina num chat: "O que deseja saber?" até digitar "sair"
#   ./pipeline.sh "pergunta"       # essa pergunta é a primeira do chat
#
# Antes de cada etapa cara, o script pergunta se deve refazê-la:
#   - baixar de novo   → refaz também o chunking e a indexação (documentos novos)
#   - refazer chunking → refaz também a indexação (chunks novos)
#   - reindexar        → só a indexação
# Enter vale "não". Sem terminal (ex.: rodando dentro de outro script), tudo vale "não".
#
# Variável opcional: PYTHON (padrão: .venv/bin/python)

set -euo pipefail

# Roda sempre a partir da raiz do projeto (a pasta deste script)
cd "$(dirname "$0")"

PYTHON="${PYTHON:-.venv/bin/python}"
export PYTHONUNBUFFERED=1  # mostra a saída do Python na hora, sem esperar a etapa acabar

LEIS="data/raw/fontes.json"
CHUNKS="data/processed/chunks_por_artigo.jsonl"

ETAPA_ATUAL=""
INICIO_ETAPA=0

# ----- funções de saída -----

hora() { date +%H:%M:%S; }

duracao() {
    local segundos=$1
    if [ "$segundos" -ge 60 ]; then
        echo "$((segundos / 60))min$((segundos % 60))s"
    else
        echo "${segundos}s"
    fi
}

etapa() {
    ETAPA_ATUAL="Etapa $1/4: $2"
    INICIO_ETAPA=$SECONDS
    echo
    echo "[$(hora)] ▶ $ETAPA_ATUAL"
}

concluida() {
    echo "[$(hora)] ✔ ${ETAPA_ATUAL%%:*} concluída em $(duracao $((SECONDS - INICIO_ETAPA)))"
}

pulada() {
    echo "  – pulada: $1"
}

aviso() {
    echo "  ⚠️  $1"
}

# Pergunta sim/não. Devolve 0 (sim) só se a resposta começar com s ou S.
perguntar() {
    local resposta=""
    [ -t 0 ] || return 1  # sem terminal não há quem responda: vale "não"
    printf "  %s [s/N] " "$1"
    read -r resposta || true
    case "$resposta" in
        [sS]*) return 0 ;;
        *) return 1 ;;
    esac
}

# Se algum comando falhar, diz em qual etapa o pipeline parou
falhou() {
    echo
    echo "[$(hora)] ✘ O pipeline parou na ${ETAPA_ATUAL:-preparação}"
}
trap falhou ERR

# ----- preparação -----

if [ ! -x "$PYTHON" ]; then
    echo "Python não encontrado em $PYTHON. Crie o ambiente: python -m venv .venv && pip install -r requirements.txt"
    exit 1
fi
if [ ! -f .env ]; then
    echo "Arquivo .env não encontrado: ele precisa de QDRANT_URL, QDRANT_API_KEY e STUDIO_API_KEY (veja o readme)."
    exit 1
fi
if [ ! -t 0 ]; then
    aviso "Sem terminal para responder às perguntas: todas valem \"não\"."
fi

INICIO_PIPELINE=$SECONDS
REFAZER_CHUNKING=false
REINDEXAR=false

# ----- etapa 1: download -----

etapa 1 "download das leis (Planalto)"
BAIXAR=false
if [ ! -f "$LEIS" ]; then
    aviso "$LEIS não existe: baixando."
    BAIXAR=true
elif perguntar "Deseja baixar as leis de novo?"; then
    BAIXAR=true
fi

if $BAIXAR; then
    "$PYTHON" script/scraping.py
    concluida
    REFAZER_CHUNKING=true  # documentos novos: chunking e indexação rodam de novo
else
    pulada "usando as leis já baixadas em data/raw/"
fi

# ----- etapa 2: extração e chunking -----

etapa 2 "extração dos artigos e chunking"
if $REFAZER_CHUNKING; then
    echo "  obrigatória: as leis foram baixadas de novo"
elif [ ! -f "$CHUNKS" ]; then
    aviso "$CHUNKS não existe: gerando."
    REFAZER_CHUNKING=true
elif perguntar "Deseja refazer o chunking?"; then
    REFAZER_CHUNKING=true
fi

if $REFAZER_CHUNKING; then
    "$PYTHON" -m indexacao.chunking
    concluida
    REINDEXAR=true  # chunks novos: a indexação roda de novo
else
    pulada "usando os chunks já gerados em data/processed/"
fi

# ----- etapa 3: indexação no Qdrant -----

etapa 3 "indexação no Qdrant (embeddings BGE-M3 + BM25)"
if $REINDEXAR; then
    echo "  obrigatória: os chunks foram gerados de novo"
elif ! "$PYTHON" -c '
import sys
from indexacao.qdrant import NOME_COLECAO, conectar
sys.exit(0 if conectar().collection_exists(NOME_COLECAO) else 1)
'; then
    aviso "a coleção não existe no Qdrant: indexando."
    REINDEXAR=true
elif perguntar "Deseja reindexar no Qdrant?"; then
    REINDEXAR=true
fi

if $REINDEXAR; then
    "$PYTHON" -m indexacao.qdrant
    concluida
else
    pulada "usando a coleção que já está no Qdrant"
fi

# ----- etapa 4: resposta -----

# O loop do chat fica em Python (busca/chat.py): assim o modelo de embedding
# é carregado uma vez só, e não a cada pergunta.
etapa 4 "chat com o assistente (reescrita → busca híbrida → LLM → conferência das citações)"
if [ $# -gt 0 ]; then
    "$PYTHON" -m busca.chat "$*"  # a pergunta do argumento é a primeira do chat
    concluida
elif [ -t 0 ]; then
    "$PYTHON" -m busca.chat
    concluida
else
    pulada "sem terminal e sem pergunta (uso: ./pipeline.sh \"sua pergunta\")"
fi

echo
echo "[$(hora)] ✔ Pipeline concluído em $(duracao $((SECONDS - INICIO_PIPELINE)))"
