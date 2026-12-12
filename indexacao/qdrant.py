"""Cria a coleção no Qdrant e indexa os chunks.

Cada ponto da coleção é um chunk (um artigo) com dois vetores:
- "denso": embedding do BGE-M3, para a busca por significado.
- "bm25": vetor esparso do BM25, para a busca por palavras exatas.

Os dois juntos permitem a busca híbrida: na consulta, o Qdrant busca nos dois
vetores e funde os resultados com RRF.
"""

import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

from indexacao.bm25 import vetores_documentos
from indexacao.embeddings import DIMENSOES, Embedder

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")  # caminho absoluto: funciona de qualquer pasta

ARQUIVO_CHUNKS = RAIZ / "data" / "processed" / "chunks_por_artigo.jsonl"
NOME_COLECAO = "cdc_por_artigo"

# Nomes dos vetores: usados na criação da coleção, no upsert e na busca
VETOR_DENSO = "denso"
VETOR_ESPARSO = "bm25"


def conectar() -> QdrantClient:
    """Conecta no Qdrant Cloud com a URL e a chave do .env."""
    client = QdrantClient(url=os.getenv("QDRANT_URL"), api_key=os.getenv("QDRANT_API_KEY"))
    colecoes = client.get_collections()  # health check: falha aqui se a URL ou a chave estiverem erradas
    print(f"Conectado ao Qdrant Cloud: {len(colecoes.collections)} coleções")
    return client


def criar_colecao(client: QdrantClient) -> None:
    """Cria a coleção do zero (apaga a anterior, se existir)."""
    if client.collection_exists(NOME_COLECAO):
        client.delete_collection(NOME_COLECAO)

    client.create_collection(
        collection_name=NOME_COLECAO,
        vectors_config={
            VETOR_DENSO: models.VectorParams(
                size=DIMENSOES,  # 1024, o tamanho do vetor do BGE-M3
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            # O bm25.py calcula só a parte do BM25 que depende do chunk;
            # o IDF (palavras raras valem mais) fica com o Qdrant
            VETOR_ESPARSO: models.SparseVectorParams(modifier=models.Modifier.IDF)
        },
    )
    print(f"Coleção '{NOME_COLECAO}' criada")


def ler_chunks(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as arquivo:
        return [json.loads(linha) for linha in arquivo]


def id_do_ponto(id_chunk: str) -> str:
    """O Qdrant só aceita inteiro ou UUID como id, e "cdc-art-49" não é nenhum dos dois.

    O uuid5 gera sempre o mesmo UUID para o mesmo texto: reindexar não muda os ids.
    """
    return str(uuid.uuid5(uuid.NAMESPACE_URL, id_chunk))


def montar_pontos(chunks: list[dict], embedder: Embedder) -> list[models.PointStruct]:
    textos = [chunk["texto"] for chunk in chunks]

    densos = embedder.documentos(textos)
    # Todos os textos de uma vez: o BM25 usa o tamanho médio dos chunks da coleção
    esparsos = vetores_documentos(textos)

    pontos = []
    for chunk, denso, esparso in zip(chunks, densos, esparsos):
        pontos.append(
            models.PointStruct(
                id=id_do_ponto(chunk["id"]),
                vector={
                    VETOR_DENSO: denso.tolist(),
                    # O bm25.py devolve {índice: peso}; o Qdrant quer as duas listas separadas
                    VETOR_ESPARSO: models.SparseVector(
                        indices=list(esparso.keys()), values=list(esparso.values())
                    ),
                },
                payload=chunk,  # id, lei, artigo, título... devolvidos na busca para citar o artigo
            )
        )
    return pontos


def main() -> None:
    chunks = ler_chunks(ARQUIVO_CHUNKS)
    print(f"{len(chunks)} chunks lidos de {ARQUIVO_CHUNKS.relative_to(RAIZ)}")

    pontos = montar_pontos(chunks, Embedder())

    client = conectar()
    criar_colecao(client)
    # upload_points manda em lotes (um pedido com tudo pode passar do limite de tamanho do Cloud)
    client.upload_points(NOME_COLECAO, points=pontos, batch_size=32, wait=True)

    total = client.count(NOME_COLECAO).count
    print(f"{total} pontos na coleção '{NOME_COLECAO}'")


if __name__ == "__main__":
    # Rodar da raiz do projeto: python -m indexacao.qdrant
    main()
