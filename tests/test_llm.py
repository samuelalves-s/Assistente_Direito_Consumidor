from busca import llm


def test_log_mostra_a_etapa_e_o_modelo(monkeypatch, capsys):
    # Sem API: a chamada ao modelo devolve um texto fixo
    monkeypatch.setattr(llm, "_chamar", lambda modelo, prompt, config: "ok")

    llm.gerar("p", etapa="reescrita")

    assert f"[llm] reescrita: {llm.MODELOS[0]}" in capsys.readouterr().err
