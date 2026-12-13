# Script do pipeline completo (`pipeline.sh`)

## Por quê
Rodar o projeto do início ao fim com um comando só, vendo no terminal, a cada momento, qual etapa está rodando.

## Objetivos
- Um script bash na raiz que roda as 4 etapas: download → chunking → indexação → resposta.
- A cada etapa, mostra o horário, o nome da etapa e, no fim, a duração. A saída do Python aparece ao vivo.
- Pergunta ao usuário o que refazer, e cada resposta decide o que roda depois.

## Não objetivos
- Rodar os experimentos (`experiments/`).
- Opções de linha de comando para responder às perguntas.

## Anti-objetivos
- Baixar as leis de novo sem o usuário pedir (elas são versionadas em `data/raw/` e são a base de todos os experimentos).
- Deixar os chunks ou o índice desatualizados em relação ao que veio antes deles.

## Regras das perguntas (decididas pelo usuário)
1. "Deseja baixar as leis de novo?" Se sim: baixa, e o chunking e a indexação rodam obrigatoriamente.
2. Se não: "Deseja refazer o chunking?" Se sim: refaz o chunking e reindexa obrigatoriamente.
3. Se não: "Deseja reindexar no Qdrant?" (proposta aceita). Se não, vai direto para a resposta.

## Decisões de quem implementa (aceitas)
- "Não" é o padrão (`[s/N]`): Enter não refaz nada caro.
- O script decide sozinho, e avisa, quando a pergunta não faz sentido:
  - `data/raw/fontes.json` não existe → baixa;
  - `data/processed/chunks_por_artigo.jsonl` não existe → faz o chunking;
  - a coleção não existe no Qdrant → indexa.
- Fora de um terminal (stdin não é TTY), assume "não" em todas as perguntas e avisa.
- `set -euo pipefail`; na falha, diz em qual etapa parou.
- A pergunta ao assistente vai como argumento e é opcional; sem ela, a etapa 4 é pulada.
- Antes de tudo, confere se o `.venv` e o `.env` existem.
- O Python usado é `.venv/bin/python`, que pode ser trocado pela variável `PYTHON` (é assim que os testes trocam o Python por um falso).
- Documentado no README, em "Como rodar".

## Abordagens
Bash puro com `read` (escolhida, porque o usuário pediu bash). Um orquestrador em Python ou um Makefile foram descartados: o pedido foi um script bash, e o Makefile não pergunta nada ao usuário.

## Adendo: chat no terminal (aprovado)
A etapa 4 vira um chat: "O que deseja saber?" → resposta com fontes → nova pergunta, até `sair`.
- O loop fica em Python (`busca/chat.py`, `python -m busca.chat [pergunta]`), para carregar o BGE-M3 e conectar ao Qdrant uma vez só.
- Para sair: `sair`, `exit`, `Ctrl+D` ou `Ctrl+C`. Linha vazia é ignorada.
- Se uma pergunta der erro, ele é mostrado e o chat continua.
- A pergunta passada como argumento vira a primeira do chat.
- Sem terminal: responde só a pergunta do argumento e encerra. Sem terminal e sem pergunta, a etapa 4 é pulada.
