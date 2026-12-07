"""Transforma os artigos extraídos em chunks prontos para gerar embeddings.

Duas estratégias, para comparar nos evals:

1. chunks_por_artigo: 1 chunk = 1 artigo (caput + parágrafos + incisos).
2. chunks_dividindo_longos: igual à 1, mas artigos longos são divididos em
   2 ou 3 partes, sempre entre dispositivos (de preferência antes de um §),
   nunca no meio de uma frase. O caput é repetido em todas as partes, porque
   um parágrafo sozinho muitas vezes não faz sentido sem ele.

Cada chunk recebe um cabeçalho com a lei e a posição do artigo na estrutura
(título, capítulo, seção), porque o texto do artigo sozinho às vezes não diz
do que se trata. Ex.: "Art. 47. As cláusulas contratuais serão interpretadas..."
fica mais fácil de encontrar com "Da Proteção Contratual" junto.
"""

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from indexacao.extracao import Artigo, extrair_artigos

RAIZ = Path(__file__).resolve().parent.parent
PASTA_RAW = RAIZ / "data" / "raw"
PASTA_PROCESSED = RAIZ / "data" / "processed"

# Artigos com texto maior que isso (sem contar o cabeçalho) são divididos
LIMITE_CARACTERES = 1300
MAX_PARTES = 3


@dataclass
class Chunk:
    id: str  # ex.: "cdc-art-49"; usado nos evals para saber se a busca acertou
    lei: str
    nome_lei: str
    artigo: str
    titulo: str
    capitulo: str
    secao: str
    texto: str  # cabeçalho de contexto + texto do artigo (é o que vira embedding)


def montar_cabecalho(nome_lei: str, artigo: Artigo) -> str:
    partes = [nome_lei, artigo.titulo, artigo.capitulo, artigo.secao]
    return " > ".join(p for p in partes if p)  # ignora níveis vazios


def chunks_por_artigo(artigos: list[Artigo], nome_lei: str) -> list[Chunk]:
    chunks = []
    for artigo in artigos:
        cabecalho = montar_cabecalho(nome_lei, artigo)
        chunks.append(
            Chunk(
                id=f"{artigo.lei}-art-{artigo.numero}",
                lei=artigo.lei,
                nome_lei=nome_lei,
                artigo=artigo.numero,
                titulo=artigo.titulo,
                capitulo=artigo.capitulo,
                secao=artigo.secao,
                texto=f"{cabecalho}\n\n{artigo.texto}",
            )
        )
    return chunks


def cortes_equilibrados(
    linhas: list[str], n_partes: int, candidatos: list[int]
) -> list[int]:
    """Entre os candidatos, escolhe os cortes que deixam as partes com tamanhos parecidos.

    Devolve os índices das linhas que começam cada nova parte.
    """
    # Tamanho acumulado do texto antes de cada linha
    acumulado = [0]
    for linha in linhas:
        acumulado.append(acumulado[-1] + len(linha))
    total = acumulado[-1]

    cortes: list[int] = []
    for k in range(1, n_partes):
        alvo = total * k / n_partes  # ex.: para 2 partes, corta perto da metade
        restantes = [c for c in candidatos if not cortes or c > cortes[-1]]
        if not restantes:
            break
        cortes.append(min(restantes, key=lambda c: abs(acumulado[c] - alvo)))
    return cortes


def maior_parte(linhas: list[str], cortes: list[int]) -> int:
    limites = [0] + cortes + [len(linhas)]
    return max(
        sum(len(linha) for linha in linhas[inicio:fim])
        for inicio, fim in zip(limites, limites[1:])
    )


def escolher_cortes(linhas: list[str], n_partes: int) -> list[int]:
    """Decide onde dividir um artigo longo.

    Preferência: cortar antes de um parágrafo (§ / Parágrafo único), porque o
    parágrafo é uma unidade de sentido completa. Se isso deixar uma parte ainda
    grande demais (ex.: caput com muitos incisos, como o Art. 51), corta antes
    de qualquer dispositivo, inclusive entre incisos.
    """
    so_paragrafos = [
        i for i in range(1, len(linhas)) if linhas[i].startswith(("§", "Parágrafo único"))
    ]
    cortes = cortes_equilibrados(linhas, n_partes, so_paragrafos)

    if len(cortes) < n_partes - 1 or maior_parte(linhas, cortes) > LIMITE_CARACTERES:
        qualquer_dispositivo = list(range(1, len(linhas)))
        cortes = cortes_equilibrados(linhas, n_partes, qualquer_dispositivo)
    return cortes


def chunks_dividindo_longos(artigos: list[Artigo], nome_lei: str) -> list[Chunk]:
    chunks = []
    for artigo in artigos:
        if len(artigo.texto) <= LIMITE_CARACTERES:
            chunks.extend(chunks_por_artigo([artigo], nome_lei))
            continue

        linhas = artigo.texto.split("\n")
        caput = linhas[0]
        n_partes = min(MAX_PARTES, math.ceil(len(artigo.texto) / LIMITE_CARACTERES))
        cortes = escolher_cortes(linhas, n_partes)

        inicios = [0] + cortes
        fins = cortes + [len(linhas)]
        cabecalho = montar_cabecalho(nome_lei, artigo)

        for numero_parte, (inicio, fim) in enumerate(zip(inicios, fins), start=1):
            trecho = linhas[inicio:fim]
            if inicio > 0:  # a partir da 2ª parte, repete o caput no começo
                trecho = [caput, "(...)"] + trecho
            chunks.append(
                Chunk(
                    id=f"{artigo.lei}-art-{artigo.numero}-parte{numero_parte}",
                    lei=artigo.lei,
                    nome_lei=nome_lei,
                    artigo=artigo.numero,  # nos evals, qualquer parte conta como o artigo
                    titulo=artigo.titulo,
                    capitulo=artigo.capitulo,
                    secao=artigo.secao,
                    texto=f"{cabecalho}\n\n" + "\n".join(trecho),
                )
            )
    return chunks


def salvar_jsonl(chunks: list[Chunk], caminho: Path) -> None:
    """Salva um chunk por linha (formato JSON Lines)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8") as arquivo:
        for chunk in chunks:
            arquivo.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")


def main() -> None:
    # As fontes vêm do fontes.json gerado pelo script de download:
    # assim a lista de leis fica num lugar só
    fontes = json.loads((PASTA_RAW / "fontes.json").read_text(encoding="utf-8"))

    estrategias = {
        "chunks_por_artigo.jsonl": chunks_por_artigo,
        "chunks_dividindo_longos.jsonl": chunks_dividindo_longos,
    }

    for nome_arquivo, estrategia in estrategias.items():
        todos_chunks: list[Chunk] = []
        for fonte in fontes:
            artigos = extrair_artigos(PASTA_RAW / fonte["arquivo"], lei=fonte["id"])
            todos_chunks.extend(estrategia(artigos, nome_lei=fonte["nome"]))

        destino = PASTA_PROCESSED / nome_arquivo
        salvar_jsonl(todos_chunks, destino)
        print(f"{len(todos_chunks)} chunks salvos em {destino.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
