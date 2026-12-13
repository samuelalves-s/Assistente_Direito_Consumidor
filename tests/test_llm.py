import httpx2
import pytest

from busca import llm


def test_log_mostra_a_etapa_e_o_modelo(monkeypatch, capsys):
    # Sem API: a chamada ao modelo devolve um texto fixo
    monkeypatch.setattr(llm, "_chamar", lambda modelo, prompt, config: "ok")

    llm.gerar("p", etapa="reescrita")

    assert f"[llm] reescrita: {llm.MODELOS[0]}" in capsys.readouterr().err


# ----- timeout: o Gemini às vezes não responde e a chamada ficava presa para sempre -----


class ClienteFalso:
    """Imita genai.Client: cada chamada consome o próximo item de `roteiro`."""

    def __init__(self, roteiro):
        self.roteiro = list(roteiro)
        self.modelos_chamados = []
        self.models = self

    def generate_content(self, model, contents, config):
        self.modelos_chamados.append(model)
        item = self.roteiro.pop(0)
        if isinstance(item, Exception):
            raise item
        return type("R", (), {"text": item})()


@pytest.fixture
def sem_espera(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_cliente_tem_timeout(monkeypatch):
    capturado = {}
    monkeypatch.setattr(llm.genai, "Client", lambda **kw: capturado.update(kw) or object())
    llm.cliente.cache_clear()
    try:
        llm.cliente()
    finally:
        llm.cliente.cache_clear()
    assert capturado["http_options"].timeout == llm.TIMEOUT_SEGUNDOS * 1000


def test_timeout_tenta_de_novo_o_mesmo_modelo(monkeypatch, sem_espera):
    falso = ClienteFalso([httpx2.ReadTimeout("t"), "ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    assert llm.gerar("p", reserva=False) == "ok"
    assert falso.modelos_chamados == [llm.MODELOS[0]] * 2


def test_timeout_persistente_passa_para_o_reserva(monkeypatch, sem_espera):
    tentativas = llm.TENTATIVAS_503 + 1
    falso = ClienteFalso([httpx2.ReadTimeout("t")] * tentativas + ["ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    assert llm.gerar("p") == "ok"
    assert falso.modelos_chamados[-1] == llm.MODELOS[1]


def test_timeout_persistente_sem_reserva_levanta_erro(monkeypatch, sem_espera):
    tentativas = llm.TENTATIVAS_503 + 1
    monkeypatch.setattr(llm, "cliente", lambda: ClienteFalso([httpx2.ReadTimeout("t")] * tentativas))
    with pytest.raises(Exception, match="não respondeu"):
        llm.gerar("p", reserva=False)


def erro_api(codigo: int) -> Exception:
    return llm.errors.APIError(codigo, {"error": {"code": codigo, "message": "x", "status": "x"}})


def test_504_tenta_de_novo_como_503(monkeypatch, sem_espera):
    falso = ClienteFalso([erro_api(504), "ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    assert llm.gerar("p", reserva=False) == "ok"
    assert falso.modelos_chamados == [llm.MODELOS[0]] * 2


def test_504_persistente_passa_para_o_reserva(monkeypatch, sem_espera):
    falso = ClienteFalso([erro_api(504)] * (llm.TENTATIVAS_503 + 1) + ["ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    assert llm.gerar("p") == "ok"
    assert falso.modelos_chamados[-1] == llm.MODELOS[1]


# ----- modelo escolhido pelo usuário: só ele responde, sem passar para outro -----


def test_modelo_escolhido_e_usado(monkeypatch):
    falso = ClienteFalso(["ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    assert llm.gerar("p", modelo=llm.MODELOS[2]) == "ok"
    assert falso.modelos_chamados == [llm.MODELOS[2]]
    assert llm.modelo_ativo == llm.MODELOS[2]


def test_modelo_escolhido_sem_cota_levanta_erro_sem_trocar(monkeypatch):
    falso = ClienteFalso([erro_api(429), "ok"])
    monkeypatch.setattr(llm, "cliente", lambda: falso)
    with pytest.raises(llm.errors.APIError):
        llm.gerar("p", modelo=llm.MODELOS[2])
    assert falso.modelos_chamados == [llm.MODELOS[2]]


def test_modelo_desconhecido_levanta_erro(monkeypatch):
    monkeypatch.setattr(llm, "cliente", lambda: ClienteFalso(["ok"]))
    with pytest.raises(ValueError, match="gpt-qualquer"):
        llm.gerar("p", modelo="gpt-qualquer")
