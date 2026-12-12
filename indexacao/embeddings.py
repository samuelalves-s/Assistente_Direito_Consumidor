"""Embeddings densos com o BGE-M3."""

import numpy as np
from sentence_transformers import SentenceTransformer

NOME_MODELO = "BAAI/bge-m3"
DIMENSOES = 1024  # tamanho do vetor do BGE-M3; usado ao criar a coleção no Qdrant


class Embedder:
    """Guarda o modelo carregado (é uma classe porque carregar o modelo é caro: faz uma vez só)."""

    def __init__(self, nome_modelo: str = NOME_MODELO) -> None:
        self.modelo = SentenceTransformer(nome_modelo)

    def documentos(self, textos: list[str]) -> np.ndarray:
        return self.modelo.encode(textos, normalize_embeddings=True, show_progress_bar=True)

    def consulta(self, pergunta: str) -> np.ndarray:
        return self.modelo.encode(pergunta, normalize_embeddings=True)
