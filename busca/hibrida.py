"""Busca híbrida no Qdrant: densa (BGE-M3) + BM25, fundidas com RRF."""

from qdrant_client import QdrantClient, models

from indexacao.bm25 import vetor_consulta
from indexacao.embeddings import Embedder
from indexacao.qdrant import NOME_COLECAO, VETOR_DENSO, VETOR_ESPARSO


def vetor_esparso(texto: str) -> models.SparseVector:
    """O bm25.py devolve {índice: peso}; o Qdrant quer as duas listas separadas."""
    pesos = vetor_consulta(texto)
    return models.SparseVector(indices=list(pesos.keys()), values=list(pesos.values()))


def buscar_hibrida(
    client: QdrantClient, embedder: Embedder, texto: str, limite: int
) -> list[dict]:
    """Devolve os payloads dos `limite` primeiros artigos, na ordem do RRF."""
    # O Qdrant faz as duas buscas (prefetch) e funde as listas com RRF
    resposta = client.query_points(
        NOME_COLECAO,
        prefetch=[
            models.Prefetch(
                query=embedder.consulta(texto).tolist(), using=VETOR_DENSO, limit=limite
            ),
            models.Prefetch(query=vetor_esparso(texto), using=VETOR_ESPARSO, limit=limite),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limite,
    )
    return [ponto.payload for ponto in resposta.points]
