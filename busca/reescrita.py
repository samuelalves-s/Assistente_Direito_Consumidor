"""Reescreve a pergunta do usuário com o vocabulário da lei, antes da busca.

O problema que isso tenta resolver: o usuário escreve "colocaram meu nome no
SPC sem me avisar", e o artigo que responde (Art. 43) fala em "abertura de
cadastro" e "comunicada por escrito". Nenhuma palavra em comum, então o BM25
não acha o artigo e a busca densa o deixa em 18º.
"""

from busca.llm import gerar

INSTRUCOES = """\
Você reescreve perguntas de consumidores para buscar artigos no Código de Defesa \
do Consumidor (Lei 8.078/1990) e no Decreto 7.962/2013 (comércio eletrônico).

Reescreva a pergunta usando os termos jurídicos que a própria lei usaria. Por exemplo:
- "loja", "empresa", "operadora" → fornecedor
- "propaganda" → publicidade
- "taxa escondida" → informação clara sobre o preço

Regras:
- Deixe claro qual DIREITO do consumidor está em questão. A pessoa quer saber o \
que pode exigir, não quer saber de crimes ou penas.
- Não cite números de artigos: a busca precisa encontrar o artigo pelo conteúdo.
- Não responda à pergunta. Só reescreva.
- Devolva apenas a pergunta reescrita, em uma ou duas frases, sem explicações."""


def reescrever(pergunta: str, reserva: bool = True) -> str:
    """reserva=False: usa só o modelo principal (para experimentos comparáveis)."""
    return gerar(pergunta, instrucoes=INSTRUCOES, reserva=reserva, etapa="reescrita")


if __name__ == "__main__":
    # Teste rápido: python -m busca.reescrita
    exemplo = "A loja colocou meu nome no SPC sem me avisar"
    from busca import llm

    print(f"Original:   {exemplo}")
    print(f"Reescrita:  {reescrever(exemplo)}")
    print(f"Modelo:     {llm.modelo_ativo}")
