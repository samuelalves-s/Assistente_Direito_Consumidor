"""API do chat: recebe a pergunta e devolve a resposta com as citações conferidas.

O modelo de embedding e a conexão com o Qdrant são carregados uma vez, quando
a API sobe (lifespan). Roda só localmente.

Rodar da raiz do projeto: uvicorn api.main:app --port 8000
"""

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator

from busca.citacoes import verificar_citacoes
from busca.llm import MODELOS
from busca.resposta import Resposta, responder, rotulo

# Função que responde a uma pergunta (com o modelo do LLM escolhido, ou None
# para o padrão), já com o modelo de embedding e o Qdrant carregados
Rag = Callable[[str, str | None], Resposta]


def carregar_rag() -> Rag:
    """Carrega o modelo e conecta ao Qdrant uma vez; devolve a função que responde."""
    from indexacao.embeddings import Embedder
    from indexacao.qdrant import conectar

    client, embedder = conectar(), Embedder()
    return lambda pergunta, modelo: responder(pergunta, client, embedder, modelo=modelo)


class Pergunta(BaseModel):
    pergunta: str
    modelo: str | None = None  # None: o modelo principal, com os reservas

    @field_validator("pergunta")
    @classmethod
    def nao_vazia(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("a pergunta está vazia")
        return valor

    @field_validator("modelo")
    @classmethod
    def modelo_conhecido(cls, valor: str | None) -> str | None:
        if valor is not None and valor not in MODELOS:
            raise ValueError(f"modelo desconhecido: {valor}")
        return valor


def resposta_para_json(resposta: Resposta) -> dict:
    """Formato que o frontend espera (veja o design da interface web)."""
    citacoes = []
    for v in verificar_citacoes(resposta.texto, resposta.artigos):
        citacoes.append(
            {
                "inicio": v.inicio,
                "fim": v.fim,
                "artigo_id": v.artigo_id,
                "paragrafo": v.citacao.paragrafo,
                "inciso": v.citacao.inciso,
                "trecho_inicio": v.trecho[0] if v.trecho else None,
                "trecho_fim": v.trecho[1] if v.trecho else None,
                "problema": v.problema,
            }
        )
    return {
        "texto": resposta.texto,
        "citacoes": citacoes,
        "fontes": [
            {"id": a["id"], "rotulo": rotulo(a), "texto": a["texto"]} for a in resposta.artigos
        ],
        "avisos": resposta.avisos,
        "modelo": resposta.modelo,
    }


def criar_app(carregar: Callable[[], Rag] = carregar_rag) -> FastAPI:
    """`carregar` roda quando a API sobe; os testes passam um RAG falso."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.rag = carregar()
        yield

    app = FastAPI(title="Assistente de Direitos do Consumidor", lifespan=lifespan)

    @app.get("/api/saude")
    def saude() -> dict:
        return {"ok": True}

    @app.get("/api/modelos")
    def modelos() -> dict:
        # O primeiro é o padrão
        return {"modelos": MODELOS}

    # "def" (não "async def"): o FastAPI roda em uma thread, e o RAG é síncrono
    @app.post("/api/perguntar")
    def perguntar(corpo: Pergunta) -> dict:
        try:
            resposta = app.state.rag(corpo.pergunta, corpo.modelo)
        except Exception as erro:  # ex.: Gemini sem cota, Qdrant fora do ar
            raise HTTPException(status_code=503, detail=str(erro)) from erro
        return resposta_para_json(resposta)

    return app


app = criar_app()
