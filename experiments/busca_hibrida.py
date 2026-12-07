"""Compara busca densa, busca esparsa (BM25) e busca híbrida (as duas juntas com RRF)."""

import json
import re
import unicodedata

import numpy as np
import snowballstemmer
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

ARQUIVO_CHUNKS = "data/processed/chunks_por_artigo.jsonl"

PERGUNTAS = [
    ("Comprei um produto pela internet e me arrependi. Posso devolver?", "cdc-art-49"),
    ("O produto veio com defeito, o que eu faço?", "cdc-art-18"),
    ("A loja colocou meu nome no SPC sem me avisar", "cdc-art-43"),
    ("Meu nome foi incluído em cadastro de inadimplentes sem comunicação prévia", "cdc-art-43"),
]

# Palavras muito comuns que não ajudam a diferenciar um artigo de outro
STOPWORDS = set(
    "a o as os um uma uns umas de da do das dos em na no nas nos por pela pelo pelas pelos "
    "para com sem e ou que se ao aos à às é foi ser são meu minha meus minhas seu sua seus "
    "suas eu me mim lhe ele ela eles elas isso este esta esse essa como mais não sim já "
    "quando onde qual quais posso pode faço".split()
)


# ---------- Busca esparsa (BM25) ----------

STEMMER = snowballstemmer.stemmer("portuguese")


def sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


STOPWORDS_SEM_ACENTO = {sem_acento(p) for p in STOPWORDS}


def tokenizar(texto: str) -> list[str]:
    """Quebra o texto em radicais de palavras, para o BM25.

    1. Minúsculas e sem acento: "Comunicação" e "comunicacao" viram a mesma coisa.
    2. Tira as stopwords.
    3. Stemming: reduz cada palavra ao radical, para "cadastro" e "cadastros",
       ou "arrependi" e "arrependimento", contarem como a mesma palavra.
    """
    palavras = re.findall(r"\w+", sem_acento(texto.lower()))
    palavras = [p for p in palavras if p not in STOPWORDS_SEM_ACENTO and len(p) > 1]
    return STEMMER.stemWords(palavras)


def ranking_esparso(bm25: BM25Okapi, pergunta: str) -> list[int]:
    notas = bm25.get_scores(tokenizar(pergunta))
    return list(np.argsort(notas)[::-1])  # índices dos chunks, do melhor para o pior


# ---------- Busca densa (embeddings) ----------

def ranking_denso(modelo: SentenceTransformer, vetores: np.ndarray, pergunta: str) -> list[int]:
    vetor_pergunta = modelo.encode(pergunta, normalize_embeddings=True)
    similaridades = vetores @ vetor_pergunta
    return list(np.argsort(similaridades)[::-1])


# ---------- Fusão (RRF) ----------

def fusao_rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: cada lista dá 1 / (k + posição) pontos para cada chunk.

    Usa só as posições, não as notas. Por isso funciona mesmo com a busca densa
    (similaridade de 0 a 1) e o BM25 (notas sem limite) em escalas diferentes.
    O k = 60 é o valor padrão do artigo original; ele suaviza a diferença entre
    o 1º e o 2º lugar.
    """
    pontos: dict[int, float] = {}
    for ranking in rankings:
        for posicao, indice in enumerate(ranking, start=1):
            pontos[indice] = pontos.get(indice, 0.0) + 1 / (k + posicao)
    return sorted(pontos, key=pontos.get, reverse=True)


# ---------- Comparação ----------

def posicao_do_artigo(ranking: list[int], chunks: list[dict], esperado: str) -> int:
    ids = [chunks[i]["id"] for i in ranking]
    return ids.index(esperado) + 1


def mostrar_top(nome: str, ranking: list[int], chunks: list[dict], k: int = 5) -> None:
    ids = ", ".join(chunks[i]["id"].replace("cdc-art-", "art. ") for i in ranking[:k])
    print(f"    {nome:<8} {ids}")


def main() -> None:
    with open(ARQUIVO_CHUNKS, encoding="utf-8") as arquivo:
        chunks = [json.loads(linha) for linha in arquivo]

    # Índice esparso: cada chunk vira uma lista de palavras
    bm25 = BM25Okapi([tokenizar(chunk["texto"]) for chunk in chunks])

    # Índice denso: cada chunk vira um vetor
    modelo = SentenceTransformer("BAAI/bge-m3")
    vetores = modelo.encode(
        [chunk["texto"] for chunk in chunks], normalize_embeddings=True, show_progress_bar=True
    )

    resultados = []
    for pergunta, esperado in PERGUNTAS:
        denso = ranking_denso(modelo, vetores, pergunta)
        esparso = ranking_esparso(bm25, pergunta)
        hibrido = fusao_rrf([denso, esparso])

        print(f"\nPergunta: {pergunta}")
        print(f"    Palavras usadas pelo BM25: {tokenizar(pergunta)}")
        mostrar_top("densa", denso, chunks)
        mostrar_top("BM25", esparso, chunks)
        mostrar_top("híbrida", hibrido, chunks)

        resultados.append(
            [posicao_do_artigo(r, chunks, esperado) for r in (denso, esparso, hibrido)]
        )

    print("\n===== Posição do artigo esperado =====")
    print(f"{'Pergunta':<45}{'densa':>8}{'BM25':>8}{'híbrida':>9}")
    for (pergunta, _), (d, e, h) in zip(PERGUNTAS, resultados):
        print(f"{pergunta[:43]:<45}{d:>7}º{e:>7}º{h:>8}º")


if __name__ == "__main__":
    main()
