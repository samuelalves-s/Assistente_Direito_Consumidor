"""Testes do pipeline.sh.

O script roda numa cópia mínima do projeto (tmp_path), com um Python falso
que só anota as chamadas. Assim dá para conferir quais etapas rodaram sem
baixar nada, sem gastar cota do Gemini e sem mexer no Qdrant.
"""

import os
import pty
import re
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

BAIXAR = "script/scraping.py"
CHUNK = "-m indexacao.chunking"
INDEX = "-m indexacao.qdrant"
RESP = "-m busca.chat P"

# Python falso: anota os argumentos. "-c" é a conferência da coleção:
# não é anotado (o código tem várias linhas) e responde conforme COLECAO_EXISTE.
FAKEPY = """#!/bin/bash
if [ "$1" = "-c" ]; then exit "${COLECAO_EXISTE:-0}"; fi
echo "$*" >> "$LOG"
if [ -n "${FALHAR:-}" ] && [[ "$*" == *"$FALHAR"* ]]; then exit 1; fi
exit 0
"""


@pytest.fixture
def projeto(tmp_path: Path) -> Path:
    pasta = tmp_path / "projeto"
    (pasta / ".venv").mkdir(parents=True)
    (pasta / "data" / "raw").mkdir(parents=True)
    (pasta / "data" / "processed").mkdir(parents=True)
    (pasta / ".env").write_text("STUDIO_API_KEY=x\n")
    (pasta / "data" / "raw" / "fontes.json").write_text("[]")
    (pasta / "data" / "processed" / "chunks_por_artigo.jsonl").write_text("")
    shutil.copy(RAIZ / "pipeline.sh", pasta / "pipeline.sh")

    fakepy = tmp_path / "fakepy"
    fakepy.write_text(FAKEPY)
    fakepy.chmod(0o755)
    return pasta


def rodar(projeto: Path, respostas, args=("P",), cwd=None, **env):
    """Roda o script e devolve (código de saída, saída, chamadas ao Python).

    respostas=None: sem terminal. Lista: digita cada resposta num pty.
    """
    log = projeto.parent / "chamadas.log"
    ambiente = {
        **os.environ,
        "PYTHON": str(projeto.parent / "fakepy"),
        "LOG": str(log),
        **env,
    }
    comando = ["bash", str(projeto / "pipeline.sh"), *args]

    if respostas is None:
        processo = subprocess.run(
            comando, cwd=cwd or projeto, env=ambiente, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20,
        )
        codigo, saida = processo.returncode, processo.stdout.decode()
    else:
        mestre, escravo = pty.openpty()
        processo = subprocess.Popen(
            comando, cwd=cwd or projeto, env=ambiente, stdin=escravo,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        os.close(escravo)
        for resposta in respostas:
            os.write(mestre, f"{resposta}\n".encode())
        partes = []
        limite = time.time() + 20
        while time.time() < limite:
            prontos, _, _ = select.select([processo.stdout], [], [], 0.1)
            if prontos:
                pedaco = os.read(processo.stdout.fileno(), 4096)
                if not pedaco:
                    break
                partes.append(pedaco)
            elif processo.poll() is not None:
                break
        else:
            processo.kill()
            pytest.fail("pipeline.sh ficou esperando (faltou resposta?)")
        codigo = processo.wait()
        os.close(mestre)
        saida = b"".join(partes).decode()

    chamadas = log.read_text().splitlines() if log.exists() else []
    return codigo, saida, chamadas


def test_baixar_sim_roda_tudo(projeto):
    codigo, saida, chamadas = rodar(projeto, ["s"])
    assert codigo == 0
    assert chamadas == [BAIXAR, CHUNK, INDEX, RESP]
    assert "refazer o chunking" not in saida


def test_chunking_sim_reindexa(projeto):
    _, saida, chamadas = rodar(projeto, ["n", "s"])
    assert chamadas == [CHUNK, INDEX, RESP]
    assert "reindexar" not in saida


def test_reindexar_sim(projeto):
    assert rodar(projeto, ["n", "n", "s"])[2] == [INDEX, RESP]


def test_tudo_nao_so_responde(projeto):
    assert rodar(projeto, ["n", "n", "n"])[2] == [RESP]


def test_enter_vale_nao(projeto):
    assert rodar(projeto, ["", "", ""])[2] == [RESP]


def test_aceita_sim_maiusculo(projeto):
    assert rodar(projeto, ["SIM"])[2][0] == BAIXAR


def test_sem_terminal_assume_nao(projeto):
    codigo, saida, chamadas = rodar(projeto, None)
    assert codigo == 0
    assert chamadas == [RESP]
    assert "terminal" in saida


def test_sem_leis_baixa_sem_perguntar(projeto):
    (projeto / "data" / "raw" / "fontes.json").unlink()
    _, saida, chamadas = rodar(projeto, [])
    assert chamadas == [BAIXAR, CHUNK, INDEX, RESP]
    assert "baixar as leis de novo" not in saida


def test_sem_chunks_faz_chunking_sem_perguntar(projeto):
    (projeto / "data" / "processed" / "chunks_por_artigo.jsonl").unlink()
    assert rodar(projeto, ["n"])[2] == [CHUNK, INDEX, RESP]


def test_colecao_inexistente_indexa_sem_perguntar(projeto):
    _, saida, chamadas = rodar(projeto, ["n", "n"], COLECAO_EXISTE="1")
    assert chamadas == [INDEX, RESP]
    assert "reindexar" not in saida


def test_sem_pergunta_abre_o_chat(projeto):
    assert rodar(projeto, ["n", "n", "n"], args=())[2] == ["-m busca.chat"]


def test_sem_terminal_e_sem_pergunta_pula_o_chat(projeto):
    _, saida, chamadas = rodar(projeto, None, args=())
    assert chamadas == []
    assert "pulada" in saida


def test_pergunta_com_espacos(projeto):
    chamadas = rodar(projeto, ["n", "n", "n"], args=("Meu nome", "no SPC"))[2]
    assert chamadas[-1] == "-m busca.chat Meu nome no SPC"


def test_falha_para_e_diz_etapa(projeto):
    codigo, saida, chamadas = rodar(projeto, ["n", "s"], FALHAR="indexacao.chunking")
    assert codigo != 0
    assert chamadas == [CHUNK]
    ultima = [linha for linha in saida.splitlines() if linha.strip()][-1]
    assert "Etapa 2/4" in ultima


def test_sem_env_para_antes(projeto):
    (projeto / ".env").unlink()
    codigo, saida, chamadas = rodar(projeto, [])
    assert codigo != 0
    assert chamadas == []
    assert ".env" in saida


def test_mostra_etapas_com_horario(projeto):
    saida = rodar(projeto, ["n", "s"])[1]
    assert re.search(r"\[\d\d:\d\d:\d\d\] ▶ Etapa 2/4", saida)
    assert "✔ Etapa 2/4 concluída em" in saida


def test_roda_de_outra_pasta(projeto, tmp_path):
    assert rodar(projeto, ["n", "n", "n"], cwd=tmp_path.parent)[2] == [RESP]
