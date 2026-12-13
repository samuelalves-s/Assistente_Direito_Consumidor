"""Responde à pergunta do consumidor citando os artigos da lei.

Fluxo: pergunta → reescrita (vocabulário da lei) → busca híbrida no Qdrant →
5 primeiros artigos no prompt → resposta do LLM → conferência das citações.

A lista de fontes e o aviso jurídico são montados aqui, pelo código, para
aparecerem sempre, independente do que o LLM escrever.

Rodar da raiz do projeto: python -m busca.resposta "sua pergunta"
"""

import sys
from dataclasses import dataclass

from busca import llm
from busca.citacoes import SEM_RESPOSTA, conferir
from busca.hibrida import buscar_hibrida
from busca.reescrita import reescrever
from indexacao.embeddings import Embedder
from indexacao.qdrant import conectar

# Quantos artigos vão para o prompt. O artigo certo costuma vir em 1º, mas os
# vizinhos completam a resposta (ex.: Art. 18 + prazos do Art. 26).
K_ARTIGOS = 5

NOMES_LEIS = {"cdc": "CDC", "decreto_7962": "Decreto 7.962/2013"}

AVISO_JURIDICO = "⚠️ Informativo, não substitui orientação jurídica."

INSTRUCOES = f"""\
Você ajuda consumidores brasileiros a entender seus direitos. Responda à \
pergunta usando SOMENTE os artigos de lei fornecidos abaixo da pergunta.

Regras:
- Responda somente o que foi perguntado. Os artigos podem tratar de outros \
assuntos: ignore o que não ajuda a responder a pergunta.
- Escreva em linguagem simples, como se explicasse para alguém sem formação \
jurídica. Evite juridiquês; se precisar de um termo da lei, explique-o.
- Toda afirmação precisa dizer de onde foi tirada: termine a frase com a \
citação entre parênteses, neste formato exato:
  (Art. 43, § 2º, do CDC)
  (Art. 18, § 1º, inciso II, do CDC)
  (Art. 49, parágrafo único, do CDC)
  (Art. 5º, do Decreto 7.962/2013)
  Cite até o parágrafo ou inciso quando a informação vier de um deles. \
Para mais de uma fonte, separe com ponto e vírgula dentro do mesmo \
parêntese: (Art. 18, § 1º, do CDC; Art. 26, do CDC)
- Só cite artigos que estão na lista fornecida. Nunca cite um artigo de \
memória, nem mencione artigos fora desse formato.
- Se os artigos fornecidos não respondem à pergunta, comece a resposta \
exatamente com "{SEM_RESPOSTA}" e explique o que faltou. Não chute.
- Não inclua lista de fontes nem aviso jurídico no final: isso é \
adicionado depois."""


@dataclass
class Resposta:
    pergunta: str
    reescrita: str
    texto: str
    artigos: list[dict]  # payloads enviados ao LLM, na ordem da busca
    avisos: list[str]  # problemas encontrados na conferência das citações
    modelo: str | None


def rotulo(artigo: dict) -> str:
    return f"{NOMES_LEIS[artigo['lei']]}, Art. {artigo['artigo']}"


def montar_prompt(pergunta: str, artigos: list[dict]) -> str:
    blocos = [f"[{rotulo(artigo)}]\n{artigo['texto']}" for artigo in artigos]
    return f"Pergunta: {pergunta}\n\nArtigos:\n\n" + "\n\n".join(blocos)


def responder(
    pergunta: str, client, embedder: Embedder, reserva: bool = True, modelo: str | None = None
) -> Resposta:
    """modelo: escolhido pelo usuário, faz só a resposta (a reescrita usa o padrão)."""
    # A busca usa a pergunta reescrita; o LLM responde à pergunta original
    reescrita = reescrever(pergunta, reserva=reserva)
    artigos = buscar_hibrida(client, embedder, reescrita, limite=K_ARTIGOS)
    texto = llm.gerar(
        montar_prompt(pergunta, artigos), instrucoes=INSTRUCOES, reserva=reserva, etapa="resposta",
        modelo=modelo,
    )
    return Resposta(
        pergunta=pergunta,
        reescrita=reescrita,
        texto=texto,
        artigos=artigos,
        avisos=conferir(texto, artigos),
        modelo=llm.modelo_ativo,
    )


def formatar(resposta: Resposta) -> str:
    linhas = [resposta.texto, "", "Fontes:"]
    linhas.append("  " + "  |  ".join(rotulo(artigo) for artigo in resposta.artigos))
    if resposta.avisos:
        linhas += ["", "Conferência das citações:"]
        linhas += [f"  ⚠️ {aviso}" for aviso in resposta.avisos]
    linhas += ["", AVISO_JURIDICO]
    return "\n".join(linhas)


if __name__ == "__main__":
    pergunta = " ".join(sys.argv[1:])
    if not pergunta:
        sys.exit('Uso: python -m busca.resposta "sua pergunta"')
    print(formatar(responder(pergunta, conectar(), Embedder())))
