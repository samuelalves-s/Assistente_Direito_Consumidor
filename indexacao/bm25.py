"""Busca por palavras (BM25) no formato de vetores esparsos, para o Qdrant.

Um vetor esparso é uma lista de pares (índice, valor) só para as palavras que
aparecem no texto: em vez de um vetor com dezenas de milhares de posições quase
todas zeradas, guardamos só as posições diferentes de zero.

Como fica a conta do BM25 com o Qdrant:
- Aqui calculamos a parte do BM25 que depende do documento (frequência da
  palavra no chunk, ajustada pelo tamanho do chunk).
- O Qdrant calcula a parte que depende da coleção inteira (o IDF: palavras raras
  valem mais), porque a coleção é configurada com modifier=IDF.
- Na consulta, cada palavra da pergunta vale 1.
"""

import re
import unicodedata
import zlib
from collections import Counter

import snowballstemmer

# Parâmetros padrão do BM25
K1 = 1.2  # quanto repetir a mesma palavra continua ajudando (satura depois de algumas vezes)
B = 0.75  # quanto o tamanho do chunk penaliza (chunks longos têm mais palavras "de graça")

STOPWORDS = set(
    "a o as os um uma uns umas de da do das dos em na no nas nos por pela pelo pelas pelos "
    "para com sem e ou que se ao aos à às é foi ser são meu minha meus minhas seu sua seus "
    "suas eu me mim lhe ele ela eles elas isso este esta esse essa como mais não sim já "
    "quando onde qual quais posso pode faço".split()
)

STEMMER = snowballstemmer.stemmer("portuguese")


def sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


STOPWORDS_SEM_ACENTO = {sem_acento(p) for p in STOPWORDS}


def tokenizar(texto: str) -> list[str]:
    """Quebra o texto em radicais de palavras: minúsculas, sem acento, sem stopwords, com stemming."""
    palavras = re.findall(r"\w+", sem_acento(texto.lower()))
    palavras = [p for p in palavras if p not in STOPWORDS_SEM_ACENTO and len(p) > 1]
    return STEMMER.stemWords(palavras)


def indice_da_palavra(palavra: str) -> int:
    """Transforma a palavra num número fixo, que vira a "posição" dela no vetor esparso.

    Usa um hash (crc32): a mesma palavra sempre dá o mesmo número, na indexação e
    na consulta, sem precisar guardar um dicionário de palavras.
    """
    return zlib.crc32(palavra.encode("utf-8"))


def vetores_documentos(textos: list[str]) -> list[dict[int, float]]:
    """Vetor esparso de cada chunk, com o peso BM25 de cada palavra (sem o IDF)."""
    tokens_por_texto = [tokenizar(texto) for texto in textos]
    tamanho_medio = sum(len(t) for t in tokens_por_texto) / len(tokens_por_texto)

    vetores = []
    for tokens in tokens_por_texto:
        ajuste_tamanho = K1 * (1 - B + B * len(tokens) / tamanho_medio)
        vetor = {}
        for palavra, frequencia in Counter(tokens).items():
            peso = frequencia * (K1 + 1) / (frequencia + ajuste_tamanho)
            vetor[indice_da_palavra(palavra)] = peso
        vetores.append(vetor)
    return vetores


def vetor_consulta(pergunta: str) -> dict[int, float]:
    """Vetor esparso da pergunta: cada palavra (radical) vale 1."""
    return {indice_da_palavra(palavra): 1.0 for palavra in set(tokenizar(pergunta))}
