"""Extrai os artigos de uma lei do Planalto (HTML) para uma lista de Artigo.

No HTML do Planalto, cada dispositivo (caput, parágrafo, inciso, alínea) é um <p>
separado. Não existe uma tag que envolva o artigo inteiro. Por isso a lógica é:
percorrer os <p> em ordem e ir juntando as linhas até aparecer o próximo "Art. N".
Os títulos, capítulos e seções também são <p>, e servem para saber onde cada
artigo está na estrutura da lei.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup


@dataclass
class Artigo:
    lei: str  # id da fonte, ex.: "cdc"
    numero: str  # ex.: "49", "104-A"
    titulo: str  # ex.: "TÍTULO I Dos Direitos do Consumidor" (vazio se não houver)
    capitulo: str
    secao: str
    texto: str  # caput + parágrafos + incisos, um por linha


# "Art. 49." / "Art. 1º" / "Art. 104-A." no começo do parágrafo
RE_ARTIGO = re.compile(r"^Art\.\s*(\d+(?:-[A-Z]+)?)")

# Cabeçalhos da estrutura da lei
RE_CABECALHO = re.compile(r"^(TÍTULO|CAPÍTULO|SEÇÃO)\s+[IVXLC]+(?:-[A-Z])?\b")

# Notas de alteração que não fazem parte do texto da lei
RE_NOTA = re.compile(
    r"\((?:Redação dada|Incluíd[oa]|Vide|Vigência|Renumerad[oa])[^)]*\)"
)

# Dispositivo vetado inteiro, ex.: "V - (Vetado);", "§ 3° (Vetado).", "Art. 45. (Vetado)."
RE_VETADO = re.compile(r"^.{0,25}\(vetado\)\s*[.;]?$", re.IGNORECASE)

# A assinatura marca o fim do texto da lei
RE_FIM = re.compile(r"^Brasília,")


def limpar(texto: str) -> str:
    """Remove notas de alteração e normaliza os espaços."""
    texto = RE_NOTA.sub("", texto)
    texto = re.sub(r"\s+", " ", texto)  # quebras de linha e &nbsp; viram um espaço
    texto = re.sub(r"\s+([.,;:])", r"\1", texto)  # "texto ." -> "texto."
    return texto.strip()


def ler_paragrafos(caminho: Path) -> list[str]:
    """Lê o HTML e devolve o texto limpo de cada <p>, na ordem do documento."""
    # As páginas do Planalto estão em Windows-1252 (não em UTF-8)
    html = caminho.read_bytes()
    soup = BeautifulSoup(html, "html.parser", from_encoding="cp1252")
    textos = [limpar(p.get_text(" ")) for p in soup.find_all("p")]
    return [t for t in textos if t]  # descarta parágrafos vazios


def extrair_artigos(caminho: Path, lei: str) -> list[Artigo]:
    paragrafos = ler_paragrafos(caminho)

    artigos: list[Artigo] = []
    estrutura = {"TÍTULO": "", "CAPÍTULO": "", "SEÇÃO": ""}
    atual: dict | None = None  # artigo que está sendo montado
    cabecalho_sem_nome: str | None = None  # ex.: "CAPÍTULO V", com o nome no próximo <p>

    def fechar_artigo_atual() -> None:
        if atual and atual["linhas"]:
            artigos.append(
                Artigo(
                    lei=lei,
                    numero=atual["numero"],
                    titulo=atual["titulo"],
                    capitulo=atual["capitulo"],
                    secao=atual["secao"],
                    texto="\n".join(atual["linhas"]),
                )
            )

    for texto in paragrafos:
        if RE_FIM.match(texto):
            break

        # Nome de um cabeçalho que veio sozinho no <p> anterior
        if cabecalho_sem_nome:
            tipo = cabecalho_sem_nome.split()[0]
            estrutura[tipo] = f"{cabecalho_sem_nome} {texto}"
            cabecalho_sem_nome = None
            continue

        cabecalho = RE_CABECALHO.match(texto)
        if cabecalho:
            tipo = cabecalho.group(1)
            # Um título novo zera capítulo e seção; um capítulo novo zera a seção
            if tipo == "TÍTULO":
                estrutura.update({"CAPÍTULO": "", "SEÇÃO": ""})
            elif tipo == "CAPÍTULO":
                estrutura["SEÇÃO"] = ""
            if texto == cabecalho.group(0):  # só "CAPÍTULO V", sem o nome
                cabecalho_sem_nome = texto
            else:
                estrutura[tipo] = texto
            continue

        novo_artigo = RE_ARTIGO.match(texto)
        if novo_artigo:
            fechar_artigo_atual()
            atual = {
                "numero": novo_artigo.group(1),
                "titulo": estrutura["TÍTULO"],
                "capitulo": estrutura["CAPÍTULO"],
                "secao": estrutura["SEÇÃO"],
                "linhas": [],
            }

        if atual is None:  # ainda no preâmbulo, antes do Art. 1º
            continue

        if RE_VETADO.match(texto):  # dispositivo vetado não tem conteúdo
            continue

        atual["linhas"].append(texto)

    fechar_artigo_atual()
    return artigos


if __name__ == "__main__":
    # Teste rápido: python -m indexacao.extracao
    raiz = Path(__file__).resolve().parent.parent
    artigos = extrair_artigos(raiz / "data" / "raw" / "cdc.html", lei="cdc")
    print(f"{len(artigos)} artigos extraídos\n")
    art49 = next(a for a in artigos if a.numero == "49")
    print(art49)
