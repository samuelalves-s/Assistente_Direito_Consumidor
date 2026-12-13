from busca.citacoes import SEM_RESPOSTA, Citacao, conferir, extrair_citacoes
from tests.artigos import ART18, ART26, ART43, ART49, ART104B, DEC5


# ----- extração -----

def test_extrai_citacao_completa():
    assert extrair_citacoes("Avise antes (Art. 18, § 1º, inciso II, do CDC).") == [
        Citacao("cdc", "18", "1", "II")
    ]


def test_extrai_varias_no_mesmo_parentese():
    citacoes = extrair_citacoes("Prazo (Art. 18, § 1º, do CDC; Art. 26, do CDC).")
    assert [c.artigo for c in citacoes] == ["18", "26"]


def test_extrai_decreto_e_artigo_com_letra():
    citacoes = extrair_citacoes("(Art. 5º, do Decreto 7.962/2013) e (Art. 104-B, § 5º, do CDC)")
    assert citacoes == [
        Citacao("decreto_7962", "5", None, None),
        Citacao("cdc", "104-B", "5", None),
    ]


def test_extrai_paragrafo_unico():
    assert extrair_citacoes("(Art. 49, parágrafo único, do CDC)") == [
        Citacao("cdc", "49", "único", None)
    ]


# ----- conferência -----

def test_citacoes_corretas_nao_geram_aviso():
    resposta = (
        "A (Art. 43, § 2º, do CDC). "
        "B (Art. 104-B, § 5º, do CDC). "
        "C (Art. 18, § 1º, inciso II, do CDC; Art. 26, do CDC). "
        "D (Art. 49, parágrafo único, do CDC)."
    )
    assert conferir(resposta, [ART43, ART104B, ART18, ART26, ART49]) == []


def test_artigo_fora_da_busca_gera_aviso():
    avisos = conferir("X (Art. 42, do CDC).", [ART43])
    assert len(avisos) == 1
    assert "Art. 42" in avisos[0]


def test_mesmo_numero_em_outra_lei_gera_aviso():
    assert len(conferir("X (Art. 5º, do CDC).", [DEC5])) == 1


def test_paragrafo_inexistente_gera_aviso():
    assert len(conferir("X (Art. 43, § 9º, do CDC).", [ART43])) == 1


def test_inciso_inexistente_gera_aviso():
    assert len(conferir("X (Art. 18, § 1º, inciso IX, do CDC).", [ART18])) == 1


def test_resposta_sem_citacao_gera_aviso():
    assert len(conferir("Você pode devolver o produto.", [ART43])) == 1


def test_sem_resposta_nao_gera_aviso():
    assert conferir(f"{SEM_RESPOSTA} uma resposta para isso.", [ART43]) == []


def test_citacao_fora_do_formato_gera_aviso():
    avisos = conferir("A (Art. 43, § 2º, do CDC), nos termos do art. 86.", [ART43])
    assert len(avisos) == 1
