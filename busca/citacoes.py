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


def _criar_citacao(artigo: str, paragrafo: str, unico: str, inciso: str, lei: str) -> Citacao:
    # Grupos opcionais que não casaram vêm como "" ou None: normaliza para None
    return Citacao(
        lei=LEIS[lei],
        artigo=artigo,
        paragrafo="único" if unico else (paragrafo or None),
        inciso=inciso or None,
    )


def localizar_citacoes(texto: str) -> list[tuple[int, int, Citacao]]:
    """Cada citação com o início e o fim dela no texto (índices Python)."""
    return [(m.start(), m.end(), _criar_citacao(*m.groups())) for m in CITACAO.finditer(texto)]


def extrair_citacoes(texto: str) -> list[Citacao]:
    return [citacao for _, _, citacao in localizar_citacoes(texto)]


def _inicio_paragrafo(texto: str, paragrafo: str) -> re.Match | None:
    """Acha a linha onde o parágrafo começa (None se ele não existe)."""
    if paragrafo == "único":
        return re.search(r"^Parágrafo único", texto, re.MULTILINE)
    # No HTML do Planalto o ordinal varia: "§ 1°", "§ 1º", "§1°", "§ 1 º", "§ 5."
    return re.search(rf"^§\s*{paragrafo}(?!\d)", texto, re.MULTILINE)


def _fim_do_trecho(texto: str, comeco: int) -> int:
    """Onde termina o trecho que começa em `comeco`: no próximo parágrafo ou no fim."""
    proximo = INICIO_PARAGRAFO.search(texto, comeco)
    return proximo.start() if proximo else len(texto)


def _trecho(texto: str, inicio: re.Match | None) -> str:
    """Texto do parágrafo que começa em `inicio`; sem parágrafo, o caput.

    O trecho vai até o próximo parágrafo. Assim o inciso é procurado só onde
    foi citado: o Art. 26 tem incisos I e II no caput, e I e III no § 2º.
    """
    comeco = inicio.end() if inicio else 0
    return texto[comeco : _fim_do_trecho(texto, comeco)]


def _tem_inciso(trecho: str, inciso: str) -> bool:
    # Incisos são linhas como "II - a restituição...". O HTML às vezes separa
    # as letras do romano ("I I -" no Art. 4º do Decreto), então aceita espaços.
    romano = r"\s*".join(inciso)
    return re.search(rf"^{romano}\s*-", trecho, re.MULTILINE) is not None


def _utf16(texto: str, indice: int) -> int:
    """Converte um índice Python no índice de string do JavaScript (unidades UTF-16).

    São diferentes quando há caracteres fora do BMP (ex.: emoji) antes do índice.
    """
    return len(texto[:indice].encode("utf-16-le")) // 2


@dataclass(frozen=True)
class Verificacao:
    """Resultado da conferência de uma citação, com posições para a interface web."""

    inicio: int  # posição da citação na resposta (UTF-16)
    fim: int
    citacao: Citacao
    artigo_id: str | None  # None quando o artigo não estava entre as fontes
    trecho: tuple[int, int] | None  # parágrafo citado no texto do artigo (UTF-16)
    problema: str | None  # None quando a citação confere


def _verificar(citacao: Citacao, artigo: dict | None) -> tuple[tuple[int, int] | None, str | None]:
    """Devolve (trecho do parágrafo citado, problema) de uma citação."""
    if artigo is None:
        return None, f"{citacao} não estava entre os artigos consultados"

    texto = artigo["texto"]
    inicio = None
    trecho = None
    if citacao.paragrafo:
        inicio = _inicio_paragrafo(texto, citacao.paragrafo)
        if inicio is None:
            return None, f"{citacao}: o parágrafo não existe no artigo"
        trecho = (_utf16(texto, inicio.start()), _utf16(texto, _fim_do_trecho(texto, inicio.end())))

    if citacao.inciso and not _tem_inciso(_trecho(texto, inicio), citacao.inciso):
        local = "nesse parágrafo" if citacao.paragrafo else "no caput"
        return trecho, f"{citacao}: o inciso não existe {local}"
    return trecho, None


def verificar_citacoes(resposta: str, artigos: list[dict]) -> list[Verificacao]:
    """Confere cada citação da resposta contra os artigos enviados ao LLM."""
    por_artigo = {(a["lei"], a["artigo"]): a for a in artigos}
    verificacoes = []
    for inicio, fim, citacao in localizar_citacoes(resposta):
        artigo = por_artigo.get((citacao.lei, citacao.artigo))
        trecho, problema = _verificar(citacao, artigo)
        verificacoes.append(
            Verificacao(
                inicio=_utf16(resposta, inicio),
                fim=_utf16(resposta, fim),
                citacao=citacao,
                artigo_id=artigo["id"] if artigo else None,
                trecho=trecho,
                problema=problema,
            )
        )
    return verificacoes


def conferir(resposta: str, artigos: list[dict]) -> list[str]:
    """Devolve a lista de avisos (vazia quando todas as citações conferem)."""
    verificacoes = verificar_citacoes(resposta, artigos)
    avisos = []

    if not verificacoes and not resposta.startswith(SEM_RESPOSTA):
        avisos.append("A resposta não cita nenhuma fonte")

    mencoes = len(MENCAO.findall(resposta))
    if mencoes > len(verificacoes):
        avisos.append(
            f"Citação fora do formato: {mencoes} menções a artigos, "
            f"{len(verificacoes)} reconhecidas"
        )

    avisos += [v.problema for v in verificacoes if v.problema]
    return avisos
