"""Acha as citações na resposta do LLM e confere se elas existem.

O prompt exige um formato fixo de citação, por exemplo:
    (Art. 43, § 2º, do CDC)
    (Art. 18, § 1º, inciso II, do CDC; Art. 26, do CDC)
    (Art. 5º, do Decreto 7.962/2013)

Para cada citação, a conferência verifica:
1. se o artigo estava entre os que a busca trouxe (e foram para o prompt);
2. se o parágrafo citado existe nesse artigo, e se o inciso existe nesse
   parágrafo (ou no caput, quando a citação não tem parágrafo).

Isso pega citação inventada, mas não confere se o artigo diz mesmo o que a
frase afirma: essa verificação fica para a etapa de avaliação.
"""

import re
from dataclasses import dataclass

# Frase com que o LLM começa quando os artigos não respondem à pergunta.
# Nesse caso a resposta não precisa de citação.
SEM_RESPOSTA = "Não encontrei nos artigos consultados"

# Nome da lei na citação → valor do campo "lei" no payload
LEIS = {"CDC": "cdc", "Decreto 7.962/2013": "decreto_7962"}

CITACAO = re.compile(
    r"Art\. (\d+(?:-[A-Z])?)\s*[º°]?"  # artigo: 43, 5º, 104-B
    r"(?:, (?:§ ?(\d+)\s*[º°]?|(parágrafo único)))?"  # parágrafo (opcional)
    r"(?:, inciso ([IVXLC]+))?"  # inciso (opcional)
    r",? do (CDC|Decreto 7\.962/2013)"
)

# Qualquer menção a artigo, citação ou não: serve para achar citação fora do formato
# ("Art. 43", "art. 86", "Arts. 42 e 44", "artigo 42")
MENCAO = re.compile(r"\b[Aa]rt(?:s|igos?)?\.?\s*\d")

# Início de um parágrafo do artigo (fim do caput ou do parágrafo anterior)
INICIO_PARAGRAFO = re.compile(r"^(?:§|Parágrafo único)", re.MULTILINE)


@dataclass(frozen=True)
class Citacao:
    lei: str  # "cdc" ou "decreto_7962", como no payload
    artigo: str  # "43", "104-B"
    paragrafo: str | None  # "2", "único" ou None
    inciso: str | None  # "IV" ou None

    def __str__(self) -> str:
        partes = [f"Art. {self.artigo}"]
        if self.paragrafo == "único":
            partes.append("parágrafo único")
        elif self.paragrafo:
            partes.append(f"§ {self.paragrafo}º")
        if self.inciso:
            partes.append(f"inciso {self.inciso}")
        nome_lei = next(nome for nome, lei in LEIS.items() if lei == self.lei)
        return f"{', '.join(partes)}, do {nome_lei}"


def extrair_citacoes(texto: str) -> list[Citacao]:
    return [
        Citacao(
            lei=LEIS[lei],
            artigo=artigo,
            paragrafo="único" if unico else (paragrafo or None),
            inciso=inciso or None,
        )
        # findall devolve "" (não None) nos grupos opcionais que não casaram
        for artigo, paragrafo, unico, inciso, lei in CITACAO.findall(texto)
    ]


def _inicio_paragrafo(texto: str, paragrafo: str) -> re.Match | None:
    """Acha a linha onde o parágrafo começa (None se ele não existe)."""
    if paragrafo == "único":
        return re.search(r"^Parágrafo único", texto, re.MULTILINE)
    # No HTML do Planalto o ordinal varia: "§ 1°", "§ 1º", "§1°", "§ 1 º", "§ 5."
    return re.search(rf"^§\s*{paragrafo}(?!\d)", texto, re.MULTILINE)


def _trecho(texto: str, inicio: re.Match | None) -> str:
    """Texto do parágrafo que começa em `inicio`; sem parágrafo, o caput.

    O trecho vai até o próximo parágrafo. Assim o inciso é procurado só onde
    foi citado: o Art. 26 tem incisos I e II no caput, e I e III no § 2º.
    """
    comeco = inicio.end() if inicio else 0
    proximo = INICIO_PARAGRAFO.search(texto, comeco)
    return texto[comeco : proximo.start() if proximo else len(texto)]


def _tem_inciso(trecho: str, inciso: str) -> bool:
    # Incisos são linhas como "II - a restituição...". O HTML às vezes separa
    # as letras do romano ("I I -" no Art. 4º do Decreto), então aceita espaços.
    romano = r"\s*".join(inciso)
    return re.search(rf"^{romano}\s*-", trecho, re.MULTILINE) is not None


def conferir(resposta: str, artigos: list[dict]) -> list[str]:
    """Devolve a lista de avisos (vazia quando todas as citações conferem)."""
    citacoes = extrair_citacoes(resposta)
    avisos = []

    if not citacoes and not resposta.startswith(SEM_RESPOSTA):
        avisos.append("A resposta não cita nenhuma fonte")

    mencoes = len(MENCAO.findall(resposta))
    if mencoes > len(citacoes):
        avisos.append(
            f"Citação fora do formato: {mencoes} menções a artigos, "
            f"{len(citacoes)} reconhecidas"
        )

    por_artigo = {(a["lei"], a["artigo"]): a for a in artigos}
    for citacao in citacoes:
        artigo = por_artigo.get((citacao.lei, citacao.artigo))
        if artigo is None:
            avisos.append(f"{citacao} não estava entre os artigos consultados")
            continue
        inicio = None
        if citacao.paragrafo:
            inicio = _inicio_paragrafo(artigo["texto"], citacao.paragrafo)
            if inicio is None:
                avisos.append(f"{citacao}: o parágrafo não existe no artigo")
                continue
        if citacao.inciso and not _tem_inciso(_trecho(artigo["texto"], inicio), citacao.inciso):
            local = "nesse parágrafo" if citacao.paragrafo else "no caput"
            avisos.append(f"{citacao}: o inciso não existe {local}")

    return avisos
