"""Gera a resposta completa para as perguntas de teste e confere as citações.

Usa só o modelo principal (reserva=False), para que todas as respostas da
tabela venham do mesmo modelo.

Rodar da raiz do projeto: python -m experiments.resposta
"""

from busca.citacoes import extrair_citacoes
from busca.resposta import formatar, responder
from experiments.busca_qdrant import PERGUNTAS
from indexacao.embeddings import Embedder
from indexacao.qdrant import conectar


def main() -> None:
    client = conectar()
    embedder = Embedder()

    resumo = []
    for pergunta, esperado in PERGUNTAS:
        resposta = responder(pergunta, client, embedder, reserva=False)
        encontrado = esperado in [artigo["id"] for artigo in resposta.artigos]

        print(f"\n{'=' * 80}\nPergunta:  {pergunta}")
        print(f"Reescrita: {resposta.reescrita}\n")
        print(formatar(resposta))

        resumo.append(
            (pergunta, encontrado, len(extrair_citacoes(resposta.texto)), len(resposta.avisos), resposta.modelo)
        )

    print(f"\n{'=' * 80}\n===== Resumo =====")
    print(f"{'Pergunta':<45}{'esperado nos 5':>16}{'citações':>10}{'avisos':>8}   modelo")
    for pergunta, encontrado, citacoes, avisos, modelo in resumo:
        print(f"{pergunta[:43]:<45}{'sim' if encontrado else 'NÃO':>16}{citacoes:>10}{avisos:>8}   {modelo}")


if __name__ == "__main__":
    main()
