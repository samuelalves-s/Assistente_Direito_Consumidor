"""Transforma os artigos extraídos em chunks prontos para gerar embeddings.

Estratégia estrutural: 1 chunk = 1 artigo (caput + parágrafos + incisos).
Cada chunk recebe um cabeçalho com a lei e a posição do artigo na estrutura
(título, capítulo, seção), porque o texto do artigo sozinho às vezes não diz
do que se trata. Ex.: "Art. 47. As cláusulas contratuais serão interpretadas..."
fica mais fácil de encontrar com "Da Proteção Contratual" junto.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from indexacao.extracao import Artigo, extrair_artigos

RAIZ = Path(__file__).resolve().parent.parent
PASTA_RAW = RAIZ / "data" / "raw"
PASTA_PROCESSED = RAIZ / "data" / "processed"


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

    todos_chunks: list[Chunk] = []
    for fonte in fontes:
        artigos = extrair_artigos(PASTA_RAW / fonte["arquivo"], lei=fonte["id"])
        chunks = chunks_por_artigo(artigos, nome_lei=fonte["nome"])
        print(f"{fonte['id']}: {len(chunks)} chunks")
        todos_chunks.extend(chunks)

    destino = PASTA_PROCESSED / "chunks_por_artigo.jsonl"
    salvar_jsonl(todos_chunks, destino)
    print(f"Total: {len(todos_chunks)} chunks salvos em {destino.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
