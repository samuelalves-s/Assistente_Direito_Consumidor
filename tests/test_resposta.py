from busca.citacoes import SEM_RESPOSTA
from busca.resposta import INSTRUCOES, Resposta, formatar, montar_prompt, rotulo
from tests.artigos import ART43, DEC5


def test_rotulo():
    assert rotulo(ART43) == "CDC, Art. 43"
    assert rotulo(DEC5) == "Decreto 7.962/2013, Art. 5"


def test_prompt_tem_pergunta_original_e_artigos_rotulados():
    prompt = montar_prompt("Meu nome no SPC", [ART43, DEC5])
    assert "Meu nome no SPC" in prompt
    assert "[CDC, Art. 43]" in prompt
    assert "[Decreto 7.962/2013, Art. 5]" in prompt
    assert ART43["texto"] in prompt


def test_instrucoes_exigem_citacao_e_sem_resposta():
    assert "do CDC)" in INSTRUCOES
    assert "do Decreto 7.962/2013)" in INSTRUCOES
    assert SEM_RESPOSTA in INSTRUCOES


def test_instrucoes_pedem_responder_so_o_que_foi_perguntado():
    assert "somente o que foi perguntado" in INSTRUCOES


def test_formatar_tem_fontes_avisos_e_aviso_juridico():
    resposta = Resposta(
        pergunta="p",
        reescrita="r",
        texto="Texto (Art. 43, § 2º, do CDC).",
        artigos=[ART43, DEC5],
        avisos=["Art. 42, do CDC não estava entre os artigos consultados"],
        modelo="m",
    )
    saida = formatar(resposta)
    assert saida.startswith("Texto (Art. 43")
    assert "Fontes:" in saida
    assert "CDC, Art. 43" in saida
    assert "Decreto 7.962/2013, Art. 5" in saida
    assert "Art. 42, do CDC não estava" in saida
    assert "⚠️ Informativo, não substitui orientação jurídica." in saida
