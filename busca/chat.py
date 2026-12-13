"""Chat no terminal: pergunta, resposta com as fontes, nova pergunta... até "sair".

O modelo de embedding e a conexão com o Qdrant são carregados uma vez só, no
início. Por isso o loop fica aqui, em Python, e não no pipeline.sh: chamar
`python -m busca.resposta` a cada pergunta recarregaria o BGE-M3 toda vez.

Rodar da raiz do projeto: python -m busca.chat ["primeira pergunta"]
"""

import sys
from collections.abc import Callable

# Palavras que encerram o chat (sem diferenciar maiúsculas)
SAIR = {"sair", "exit", "quit"}

PROMPT = "\nO que deseja saber? "


def conversar(
    ler: Callable[[str], str],
    escrever: Callable[[str], None],
    responder: Callable[[str], str],
    primeira: str | None = None,
) -> None:
    """Loop do chat. Recebe as funções de entrada e saída para dar para testar sem terminal."""
    pergunta = primeira
    while True:
        if pergunta is None:
            try:
                pergunta = ler(PROMPT)
            except (EOFError, KeyboardInterrupt):  # Ctrl+D ou Ctrl+C
                break

        pergunta = pergunta.strip()
        if pergunta.lower() in SAIR:
            break
        if pergunta:
            escrever("  (buscando...)\n")
            try:
                escrever(responder(pergunta))
            except KeyboardInterrupt:  # Ctrl+C no meio da resposta também encerra
                break
            except Exception as erro:  # ex.: Gemini sem cota; o chat continua
                escrever(f"  ⚠️ Erro ao responder: {erro}")
        pergunta = None

    escrever("\nAté mais!")


def main() -> None:
    # Imports aqui: carregar o modelo e o Qdrant só quando o chat for usado de verdade
    from busca.resposta import formatar, responder
    from indexacao.embeddings import Embedder
    from indexacao.qdrant import conectar

    primeira = " ".join(sys.argv[1:]).strip() or None

    print("  Carregando o modelo e conectando ao Qdrant...")
    client, embedder = conectar(), Embedder()

    def responder_formatado(pergunta: str) -> str:
        return formatar(responder(pergunta, client, embedder))

    if not sys.stdin.isatty():
        # Sem terminal não há quem digite: responde só a pergunta do argumento
        if primeira:
            print(responder_formatado(primeira))
        return

    print('  Pronto! Escreva sua dúvida, ou "sair" para encerrar.')
    conversar(input, print, responder_formatado, primeira=primeira)


if __name__ == "__main__":
    main()
