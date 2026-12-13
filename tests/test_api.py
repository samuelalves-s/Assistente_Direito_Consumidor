"""Testes da API, com um RAG falso (sem modelo, sem Qdrant, sem Gemini)."""

import pytest
from fastapi.testclient import TestClient

from api.main import criar_app
from busca.llm import MODELOS
from busca.resposta import Resposta
from tests.artigos import ART43, DEC5

RESPOSTA_FALSA = Resposta(
    pergunta="p",
    reescrita="r",
    texto="Avise (Art. 43, § 2º, do CDC).",
    artigos=[ART43, DEC5],
    avisos=[],
    modelo="m",
)


class RagFalso:
    def __init__(self, erro: Exception | None = None):
        self.chamadas = []
        self.modelos = []
        self.erro = erro

    def __call__(self, pergunta: str, modelo: str | None = None) -> Resposta:
        self.chamadas.append(pergunta)
        self.modelos.append(modelo)
        if self.erro:
            raise self.erro
        return RESPOSTA_FALSA


def cliente_com(rag: RagFalso) -> TestClient:
    # O "with" roda o lifespan, onde o RAG é carregado
    return TestClient(criar_app(lambda: rag))


@pytest.fixture
def cliente():
    with cliente_com(RagFalso()) as c:
        yield c


def test_saude(cliente):
    assert cliente.get("/api/saude").json() == {"ok": True}


def test_perguntar_formato(cliente):
    dados = cliente.post("/api/perguntar", json={"pergunta": "spc"}).json()
    assert dados["texto"] == RESPOSTA_FALSA.texto
    assert dados["modelo"] == "m"
    assert dados["avisos"] == []
    assert [f["rotulo"] for f in dados["fontes"]] == ["CDC, Art. 43", "Decreto 7.962/2013, Art. 5"]
    assert dados["fontes"][0]["id"] == "cdc-art-43"
    assert dados["fontes"][0]["texto"] == ART43["texto"]

    (c,) = dados["citacoes"]
    assert dados["texto"][c["inicio"] : c["fim"]] == "Art. 43, § 2º, do CDC"
    assert c["artigo_id"] == "cdc-art-43"
    assert c["paragrafo"] == "2" and c["inciso"] is None
    assert c["problema"] is None
    assert ART43["texto"][c["trecho_inicio"] : c["trecho_fim"]].startswith("§ 2°")


def test_pergunta_vazia_422():
    rag = RagFalso()
    with cliente_com(rag) as cliente:
        resposta = cliente.post("/api/perguntar", json={"pergunta": "   "})
    assert resposta.status_code == 422
    assert rag.chamadas == []


def test_erro_do_rag_vira_503():
    with cliente_com(RagFalso(erro=RuntimeError("sem cota"))) as cliente:
        resposta = cliente.post("/api/perguntar", json={"pergunta": "spc"})
    assert resposta.status_code == 503
    assert "sem cota" in resposta.json()["detail"]


def test_lista_de_modelos(cliente):
    assert cliente.get("/api/modelos").json() == {"modelos": MODELOS}


def test_modelo_escolhido_vai_para_o_rag():
    rag = RagFalso()
    with cliente_com(rag) as cliente:
        cliente.post("/api/perguntar", json={"pergunta": "spc", "modelo": MODELOS[1]})
        cliente.post("/api/perguntar", json={"pergunta": "spc"})
    assert rag.modelos == [MODELOS[1], None]


def test_modelo_desconhecido_422():
    rag = RagFalso()
    with cliente_com(rag) as cliente:
        resposta = cliente.post("/api/perguntar", json={"pergunta": "spc", "modelo": "gpt-qualquer"})
    assert resposta.status_code == 422
    assert rag.chamadas == []
