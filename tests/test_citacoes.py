from busca.citacoes import (
    SEM_RESPOSTA,
    Citacao,
    conferir,
    extrair_citacoes,
    localizar_citacoes,
    verificar_citacoes,
)
from tests.artigos import ART18, ART26, ART43, ART49, ART104B, DEC4, DEC5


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


# ----- achados da revisão -----

def test_plural_arts_gera_aviso():
    avisos = conferir("A (Art. 43, § 2º, do CDC). B (Arts. 42 e 44 do CDC).", [ART43])
    assert any("fora do formato" in aviso for aviso in avisos)


def test_artigo_por_extenso_gera_aviso():
    avisos = conferir("A (Art. 43, § 2º, do CDC). Conforme o artigo 42 do CDC, você pode exigir.", [ART43])
    assert any("fora do formato" in aviso for aviso in avisos)


def test_inciso_so_existe_em_paragrafo_mas_citado_no_caput():
    # O caput do Art. 26 só tem I e II; o III está no § 2º
    assert len(conferir("X (Art. 26, inciso III, do CDC).", [ART26])) == 1


def test_inciso_citado_em_paragrafo_sem_incisos():
    assert len(conferir("X (Art. 26, § 1º, inciso I, do CDC).", [ART26])) == 1


def test_inciso_no_lugar_certo_nao_gera_aviso():
    assert conferir("A (Art. 26, § 2º, inciso III, do CDC). B (Art. 26, inciso II, do CDC).", [ART26]) == []


def test_inciso_com_espaco_no_texto_da_lei():
    assert conferir("X (Art. 4º, inciso II, do Decreto 7.962/2013).", [DEC4]) == []


# ----- conferência por citação, com posições (para a interface web) -----

def test_localiza_posicoes():
    texto = "A (Art. 43, § 2º, do CDC; Art. 26, do CDC)."
    (i1, f1, c1), (i2, f2, c2) = localizar_citacoes(texto)
    assert texto[i1:f1] == "Art. 43, § 2º, do CDC" and c1.artigo == "43"
    assert texto[i2:f2] == "Art. 26, do CDC"


def test_verificacao_ok_tem_trecho_do_paragrafo():
    (v,) = verificar_citacoes("X (Art. 43, § 2º, do CDC).", [ART43])
    assert v.artigo_id == "cdc-art-43" and v.problema is None
    inicio, fim = v.trecho
    assert ART43["texto"][inicio:fim].startswith("§ 2°")
    assert "§ 1°" not in ART43["texto"][inicio:fim]


def test_verificacao_artigo_fora_das_fontes():
    (v,) = verificar_citacoes("X (Art. 42, do CDC).", [ART43])
    assert v.artigo_id is None and v.trecho is None and "Art. 42" in v.problema


def test_verificacao_paragrafo_inexistente_abre_artigo_com_problema():
    (v,) = verificar_citacoes("X (Art. 43, § 9º, do CDC).", [ART43])
    assert v.artigo_id == "cdc-art-43" and v.trecho is None and v.problema


def test_verificacao_sem_paragrafo_nao_tem_trecho():
    (v,) = verificar_citacoes("X (Art. 26, inciso II, do CDC).", [ART26])
    assert v.trecho is None and v.problema is None


def test_offsets_em_utf16_com_emoji():
    texto = "🙂 Veja (Art. 43, do CDC)."
    (v,) = verificar_citacoes(texto, [ART43])
    unidades = texto.encode("utf-16-le")
    assert unidades[v.inicio * 2 : v.fim * 2].decode("utf-16-le") == "Art. 43, do CDC"
