"""Testa se reescrever a pergunta com um LLM melhora a busca.

Para cada pergunta de teste, busca duas vezes no Qdrant: com a pergunta
original e com a versão reescrita pelo LLM (busca/reescrita.py). Só a
pergunta muda; coleção, buscas e fusão são as mesmas do busca_qdrant.py.

Rodar da raiz do projeto: python -m experiments.busca_reescrita
"""

from busca import llm
from busca.reescrita import reescrever
from experiments.busca_qdrant import PERGUNTAS, buscar, mostrar_top, posicao
from indexacao.bm25 import tokenizar
from indexacao.embeddings import Embedder
from indexacao.qdrant import conectar


def main() -> None:
    client = conectar()
    embedder = Embedder()

    resultados = []
    for pergunta, esperado in PERGUNTAS:
        # Só o modelo principal: se ele falhar, o experimento para em vez de
        # misturar reescritas de modelos diferentes na mesma tabela
        reescrita = reescrever(pergunta, reserva=False)
        modelo = llm.modelo_ativo

        print(f"\nOriginal:  {pergunta}")
        print(f"Reescrita: {reescrita}")
        print(f"    Modelo: {modelo}")
        print(f"    Palavras do BM25 (reescrita): {tokenizar(reescrita)}")

        posicoes = {}
        for versao, texto in [("original", pergunta), ("reescrita", reescrita)]:
            rankings = buscar(client, embedder, texto)
            print(f"  {versao}:")
            for nome, ranking in zip(["densa", "BM25", "híbrida"], rankings):
                mostrar_top(nome, ranking)
            posicoes[versao] = [posicao(r, esperado) for r in rankings]

        resultados.append((pergunta, modelo, posicoes))

    print("\n===== Posição do artigo esperado: original → reescrita =====")
    print(f"{'Pergunta':<45}{'densa':>12}{'BM25':>12}{'híbrida':>12}   modelo")
    for pergunta, modelo, posicoes in resultados:
        colunas = [
            f"{o} → {r}" for o, r in zip(posicoes["original"], posicoes["reescrita"])
        ]
        print(f"{pergunta[:43]:<45}" + "".join(f"{c:>12}" for c in colunas) + f"   {modelo}")


if __name__ == "__main__":
    main()
