# Script do pipeline completo: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Objetivo:** `pipeline.sh` roda download → chunking → indexação → resposta, perguntando o que refazer e mostrando cada etapa ao vivo.

**Arquitetura:** um script bash na raiz que chama os módulos Python que já existem. Os testes (pytest) rodam o script numa cópia mínima do projeto em `tmp_path`, com um Python falso (variável `PYTHON`) que só registra as chamadas. As respostas às perguntas são digitadas por um pseudo-terminal (`pty`).

**Tecnologias:** bash, pytest, `pty`/`subprocess` da biblioteca padrão.

**Design:** `docs/superpowers/specs/2026-12-13-pipeline-sh-design.md`

## Restrições globais

- Comandos de cada etapa, nesta ordem:
  - download: `$PYTHON script/scraping.py`
  - chunking: `$PYTHON -m indexacao.chunking`
  - indexação: `$PYTHON -m indexacao.qdrant`
  - resposta: `$PYTHON -m busca.resposta "<pergunta>"`
- Conferência da coleção: `$PYTHON -c '<código>'`, que sai com 0 se a coleção `NOME_COLECAO` existe no Qdrant e com outro código se não existe.
- `PYTHON` tem como padrão `.venv/bin/python`. O script roda a partir da própria pasta (`cd` para o diretório do script).
- Perguntas com `[s/N]`. Respostas que começam com `s` ou `S` valem sim; qualquer outra resposta, ou Enter, vale não.
- Linha de etapa: `[HH:MM:SS] ▶ Etapa N/4: <nome>`. Na conclusão: `[HH:MM:SS] ✔ Etapa N/4 concluída em <duração>`. Na falha: uma mensagem com `Etapa N/4` e saída com código diferente de 0.
- Texto e comentários em português, no estilo do projeto.
- `PYTHONUNBUFFERED=1` exportado, para a saída do Python aparecer ao vivo.

## Pontos de atenção na revisão

1. Resposta "SIM" ou "Sim" vale sim. → `test_aceita_sim_maiusculo`
2. Pergunta com várias palavras vira um argumento só. → `test_pergunta_com_espacos`
3. Script chamado de outra pasta. → `test_roda_de_outra_pasta`
4. Sem terminal, o script não pode travar esperando resposta. → `test_sem_terminal_assume_nao`
5. Falha numa etapa não deixa as próximas rodarem. → `test_falha_para_e_diz_etapa`

---

### Task 1: `pipeline.sh` com testes, e README

**Arquivos:**
- Criar: `pipeline.sh` (executável)
- Criar: `tests/test_pipeline.py`
- Modificar: `readme.md` ("Como rodar" e estrutura)

**Interfaces:**
- Produz: `./pipeline.sh [pergunta...]`; variável de ambiente `PYTHON`.

- [ ] **Passo 1: Escrever os testes**

Fixture `projeto(tmp_path)`: copia `pipeline.sh` e cria `.venv/`, `.env`, `data/raw/fontes.json` e `data/processed/chunks_por_artigo.jsonl`. O Python falso (`fakepy`) grava `"$*"` numa linha de `$LOG`. Se o primeiro argumento for `-c`, sai com `$COLECAO_EXISTE` (padrão 0). Se `"$*"` contiver `$FALHAR`, sai com 1.

Helper `rodar(projeto, respostas: list[str] | None, args=(), cwd=None, **env) -> tuple[int, str, list[str]]`:
- `respostas=None`: stdin é `DEVNULL` (sem terminal);
- com lista: stdin é um pty, e as respostas são escritas com `\n`;
- timeout de 20 s;
- devolve as chamadas sem as linhas `-c` (conferência da coleção).

Abreviações: `BAIXAR="script/scraping.py"`, `CHUNK="-m indexacao.chunking"`, `INDEX="-m indexacao.qdrant"`, `RESP="-m busca.resposta P"`.

| Teste | Situação | Chamadas esperadas | Outras asserções |
|---|---|---|---|
| `test_baixar_sim_roda_tudo` | `["s"]`, args `["P"]` | `[BAIXAR, CHUNK, INDEX, RESP]` | `"refazer o chunking" not in saida` |
| `test_chunking_sim_reindexa` | `["n","s"]` | `[CHUNK, INDEX, RESP]` | `"reindexar" not in saida` |
| `test_reindexar_sim` | `["n","n","s"]` | `[INDEX, RESP]` | |
| `test_tudo_nao_so_responde` | `["n","n","n"]` | `[RESP]` | |
| `test_enter_vale_nao` | `["","",""]` | `[RESP]` | |
| `test_aceita_sim_maiusculo` | `["SIM"]` | começa com `BAIXAR` | |
| `test_sem_terminal_assume_nao` | `None` | `[RESP]` | `"terminal" in saida` |
| `test_sem_leis_baixa_sem_perguntar` | sem `fontes.json`, `[]` | `[BAIXAR, CHUNK, INDEX, RESP]` | `"baixar as leis de novo" not in saida` |
| `test_sem_chunks_faz_chunking_sem_perguntar` | sem chunks, `["n"]` | `[CHUNK, INDEX, RESP]` | |
| `test_colecao_inexistente_indexa_sem_perguntar` | `COLECAO_EXISTE=1`, `["n","n"]` | `[INDEX, RESP]` | `"reindexar" not in saida` |
| `test_sem_pergunta_pula_resposta` | `["n","n","n"]`, sem args | `[]` | `"pulada" in saida` |
| `test_pergunta_com_espacos` | args `["Meu nome", "no SPC"]` | último é `-m busca.resposta Meu nome no SPC` | |
| `test_falha_para_e_diz_etapa` | `FALHAR="indexacao.chunking"`, `["n","s"]` | `[CHUNK]` | `rc != 0`, `"Etapa 2/4" in` a última linha não vazia |
| `test_sem_env_para_antes` | sem `.env` | `[]` | `rc != 0`, `".env" in saida` |
| `test_mostra_etapas_com_horario` | `["n","s"]` | | regex `\[\d\d:\d\d:\d\d\] ▶ Etapa 2/4` e `✔ Etapa 2/4 concluída em` |
| `test_roda_de_outra_pasta` | `cwd=tmp_path.parent`, `["n","n","n"]` | `[RESP]` | |

O argumento `P` é usado em todos os casos, menos em `test_sem_pergunta_pula_resposta` e `test_pergunta_com_espacos`.

- [ ] **Passo 2: Rodar e ver falhar**

Rodar: `python -m pytest tests/test_pipeline.py -q`
Esperado: todos falham (o `pipeline.sh` não existe).

- [ ] **Passo 3: Escrever `pipeline.sh`**

Funções: `etapa N nome` (imprime o início e guarda a hora), `concluida` (imprime a duração), `perguntar "texto"` (devolve 0 se a resposta for sim; sem terminal, devolve 1 sem ler nada). Um `trap ... ERR` imprime a etapa em que o script parou. Duração no formato `42s` ou `1min42s`.

- [ ] **Passo 4: Rodar os testes**

Rodar: `python -m pytest tests -q`
Esperado: todos passam (os 23 de antes e os 16 novos).

- [ ] **Passo 5: Rodada real, sem terminal**

Rodar: `./pipeline.sh "A loja colocou meu nome no SPC sem me avisar" < /dev/null`
Esperado: o aviso de que não há terminal, as etapas 1 a 3 puladas e a etapa 4 com uma resposta citando o Art. 43.

- [ ] **Passo 6: README**

Em "Como rodar", o `./pipeline.sh` vem primeiro, com uma linha sobre as perguntas. Os comandos separados continuam lá.

- [ ] **Passo 7: Commit**

```bash
git add pipeline.sh tests/test_pipeline.py readme.md
git commit -m "feat: adiciona pipeline.sh que roda o pipeline completo"
```

### Task 2: chat no terminal (adendo do design)

**Arquivos:** criar `busca/chat.py` e `tests/test_chat.py`; modificar `pipeline.sh`, `tests/test_pipeline.py` e `readme.md`.

**Interfaces:**
- `SAIR = {"sair", "exit", "quit"}`
- `conversar(ler: Callable[[str], str], escrever: Callable[[str], None], responder: Callable[[str], str], primeira: str | None = None) -> None`
- `main()`: lê a primeira pergunta de `sys.argv[1:]`. Com terminal, chama `conversar(input, print, ...)`. Sem terminal, responde só a primeira pergunta.
- `pipeline.sh`, etapa 4: `"$PYTHON" -m busca.chat "$*"` (ou sem argumento). Sem terminal e sem pergunta, a etapa é pulada.

Testes de `conversar` (com `ler` e `responder` falsos):

| Teste | O que verifica |
|---|---|
| `test_responde_ate_sair` | responde a cada pergunta até receber `sair` |
| `test_sair_ignora_maiusculas_e_espacos` | `"  SAIR "` também encerra |
| `test_linha_vazia_ignorada` | uma linha vazia não gera resposta |
| `test_ctrl_d_e_ctrl_c_encerram` | `EOFError` e `KeyboardInterrupt` encerram o chat |
| `test_erro_nao_derruba_o_chat` | depois de um erro, o chat mostra `"Erro"` e segue para a próxima pergunta |
| `test_primeira_pergunta_do_argumento` | a pergunta do argumento é respondida antes da primeira leitura |

Nos testes do pipeline, `RESP` passa a ser `-m busca.chat P`. Sem pergunta e com terminal, o chat abre (`["-m busca.chat"]`). Sem terminal e sem pergunta, a etapa 4 é pulada.
