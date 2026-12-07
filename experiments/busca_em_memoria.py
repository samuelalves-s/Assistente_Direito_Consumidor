import json

import numpy as np
from sentence_transformers import SentenceTransformer

modelo = SentenceTransformer("BAAI/bge-m3")

ESTRATEGIAS = {
    "por artigo": "data/processed/chunks_por_artigo.jsonl",
    "dividindo longos": "data/processed/chunks_dividindo_longos.jsonl",
}

PERGUNTAS = [
    ("Comprei um produto pela internet e me arrependi. Posso devolver?", "cdc-art-49"),
    ("O produto veio com defeito, o que eu faço?", "cdc-art-18"),
    ("A loja colocou meu nome no SPC sem me avisar", "cdc-art-43"),
    ("Meu nome foi incluído em cadastro de inadimplentes sem comunicação prévia", "cdc-art-43"),
]


def artigo_do_chunk(chunk: dict) -> str:
    """Id do artigo, sem a parte: 'cdc-art-43-parte2' e 'cdc-art-43' viram 'cdc-art-43'."""
    return f"{chunk['lei']}-art-{chunk['artigo']}"


def carregar(caminho: str) -> tuple[list[dict], np.ndarray]:
    with open(caminho, encoding="utf-8") as arquivo:
        chunks = [json.loads(linha) for linha in arquivo]
    textos = [chunk["texto"] for chunk in chunks]
    vetores = modelo.encode(textos, normalize_embeddings=True, show_progress_bar=True)
    return chunks, vetores


def buscar(pergunta: str, chunks: list[dict], vetores: np.ndarray, esperado: str, k: int = 5) -> int:
    vetor_pergunta = modelo.encode(pergunta, normalize_embeddings=True)
    similaridades = vetores @ vetor_pergunta
    ordem = np.argsort(similaridades)[::-1]

    print(f"\n  Pergunta: {pergunta}")
    for posicao, indice in enumerate(ordem[:k], start=1):
        print(f"    {posicao}. {chunks[indice]['id']:<24} similaridade {similaridades[indice]:.3f}")

    # Posição do artigo esperado: vale a primeira parte dele que aparecer
    artigos_em_ordem = [artigo_do_chunk(chunks[i]) for i in ordem]
    posicao = artigos_em_ordem.index(esperado) + 1
    print(f"    -> {esperado} ficou em {posicao}º")
    return posicao


resumo = {}
for nome, caminho in ESTRATEGIAS.items():
    print(f"\n===== Estratégia: {nome} =====")
    chunks, vetores = carregar(caminho)
    resumo[nome] = [buscar(pergunta, chunks, vetores, esperado) for pergunta, esperado in PERGUNTAS]

print("\n===== Resumo: posição do artigo esperado =====")
print(f"{'Pergunta':<45}" + "".join(f"{nome:>20}" for nome in ESTRATEGIAS))
for i, (pergunta, _) in enumerate(PERGUNTAS):
    print(f"{pergunta[:43]:<45}" + "".join(f"{resumo[nome][i]:>19}º" for nome in ESTRATEGIAS))
