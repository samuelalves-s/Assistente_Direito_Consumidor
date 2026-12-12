"""Repete a comparação do busca_hibrida.py, agora buscando na coleção do Qdrant.

Serve para conferir se a indexação deu certo: as posições deveriam ficar
parecidas com as do experimento em memória (tabela do readme).

Rodar da raiz do projeto: python -m experiments.busca_qdrant
"""

from qdrant_client import models

from indexacao.bm25 import tokenizar, vetor_consulta
from indexacao.embeddings import Embedder
from indexacao.qdrant import NOME_COLECAO, VETOR_DENSO, VETOR_ESPARSO, conectar

PERGUNTAS = [
    ("Comprei um produto pela internet e me arrependi. Posso devolver?", "cdc-art-49"),
    ("O produto veio com defeito, o que eu faço?", "cdc-art-18"),
    ("A loja colocou meu nome no SPC sem me avisar", "cdc-art-43"),
    ("Meu nome foi incluído em cadastro de inadimplentes sem comunicação prévia", "cdc-art-43"),
    ("A operadora pode encerrar meu plano quando quiser, mas eu não posso sair sem pagar multa?", "cdc-art-51"),
    ("Cláusula que autoriza o fornecedor a cancelar o contrato unilateralmente", "cdc-art-51"),
]

# Alto o bastante para trazer a coleção inteira e ver a posição do artigo esperado
LIMITE = 127


def vetor_esparso(pergunta: str) -> models.SparseVector:
    """O bm25.py devolve {índice: peso}; o Qdrant quer as duas listas separadas."""
    pesos = vetor_consulta(pergunta)
    return models.SparseVector(indices=list(pesos.keys()), values=list(pesos.values()))


def ids(resposta) -> list[str]:
    return [ponto.payload["id"] for ponto in resposta.points]


def posicao(ranking: list[str], esperado: str) -> str:
    if esperado not in ranking:
        return "—"  # o Qdrant não devolveu o artigo
    return f"{ranking.index(esperado) + 1}º"


def mostrar_top(nome: str, ranking: list[str], k: int = 5) -> None:
    print(f"    {nome:<8} {', '.join(i.replace('cdc-art-', 'art. ') for i in ranking[:k])}")


def buscar(client, embedder: Embedder, texto: str) -> list[list[str]]:
    """Faz as três buscas e devolve os rankings (ids dos chunks): [densa, BM25, híbrida]."""
    denso = embedder.consulta(texto).tolist()
    esparso = vetor_esparso(texto)

    busca_densa = client.query_points(
        NOME_COLECAO, query=denso, using=VETOR_DENSO, limit=LIMITE
    )
    busca_bm25 = client.query_points(
        NOME_COLECAO, query=esparso, using=VETOR_ESPARSO, limit=LIMITE
    )
    # Híbrida: o Qdrant faz as duas buscas (prefetch) e funde as listas com RRF
    busca_hibrida = client.query_points(
        NOME_COLECAO,
        prefetch=[
            models.Prefetch(query=denso, using=VETOR_DENSO, limit=LIMITE),
            models.Prefetch(query=esparso, using=VETOR_ESPARSO, limit=LIMITE),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=LIMITE,
    )
    return [ids(busca_densa), ids(busca_bm25), ids(busca_hibrida)]


def main() -> None:
    client = conectar()
    embedder = Embedder()

    resultados = []
    for pergunta, esperado in PERGUNTAS:
        rankings = buscar(client, embedder, pergunta)

        print(f"\nPergunta: {pergunta}")
        print(f"    Palavras usadas pelo BM25: {tokenizar(pergunta)}")
        print(f"    Resultados do BM25: {len(rankings[1])} de {LIMITE}")
        for nome, ranking in zip(["densa", "BM25", "híbrida"], rankings):
            mostrar_top(nome, ranking)

        resultados.append([posicao(r, esperado) for r in rankings])

    print("\n===== Posição do artigo esperado (Qdrant) =====")
    print(f"{'Pergunta':<45}{'densa':>8}{'BM25':>8}{'híbrida':>9}")
    for (pergunta, _), (d, e, h) in zip(PERGUNTAS, resultados):
        print(f"{pergunta[:43]:<45}{d:>8}{e:>8}{h:>9}")


if __name__ == "__main__":
    main()
