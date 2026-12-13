"""Testes do loop do chat, com leitura e resposta falsas (sem modelo, sem API)."""

from busca.chat import conversar


def rodar_chat(entradas, primeira=None, falhar_em=()):
    """Roda o chat com as entradas dadas. Devolve (perguntas respondidas, saída)."""
    fila = list(entradas)
    respondidas, saida = [], []

    def ler(_prompt: str) -> str:
        item = fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def responder(pergunta: str) -> str:
        if pergunta in falhar_em:
            raise RuntimeError("sem cota")
        respondidas.append(pergunta)
        return f"resposta para {pergunta}"

    conversar(ler, saida.append, responder, primeira=primeira)
    return respondidas, "\n".join(saida)


def test_responde_ate_sair():
    respondidas, saida = rodar_chat(["p1", "p2", "sair"])
    assert respondidas == ["p1", "p2"]
    assert "resposta para p2" in saida


def test_sair_ignora_maiusculas_e_espacos():
    assert rodar_chat(["p1", "  SAIR  "])[0] == ["p1"]


def test_linha_vazia_ignorada():
    assert rodar_chat(["", "   ", "p1", "exit"])[0] == ["p1"]


def test_ctrl_d_e_ctrl_c_encerram():
    assert rodar_chat(["p1", EOFError()])[0] == ["p1"]
    assert rodar_chat(["p1", KeyboardInterrupt()])[0] == ["p1"]


def test_erro_nao_derruba_o_chat():
    respondidas, saida = rodar_chat(["ruim", "boa", "sair"], falhar_em={"ruim"})
    assert respondidas == ["boa"]
    assert "Erro" in saida and "sem cota" in saida


def test_primeira_pergunta_do_argumento():
    assert rodar_chat(["p2", "sair"], primeira="p1")[0] == ["p1", "p2"]
