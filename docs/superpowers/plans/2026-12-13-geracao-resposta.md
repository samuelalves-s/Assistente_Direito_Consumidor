# Geração da resposta com citação das fontes: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Objetivo:** responder à pergunta do consumidor em linguagem simples, com base nos artigos encontrados, citando a fonte de cada afirmação (até o parágrafo ou inciso). O código confere cada citação.

**Arquitetura:** a pergunta passa por `reescrever()`, depois pela busca híbrida no Qdrant, que devolve os 5 primeiros artigos (payloads). Os artigos vão para o prompt, o Gemini responde em texto livre e `conferir()` extrai as citações com regex e compara com os artigos enviados. A conferência é código puro (`busca/citacoes.py`), testável sem API.

**Tecnologias:** Python 3, qdrant-client, google-genai (via `busca/llm.py`), pytest (novo).

**Design:** `docs/superpowers/specs/2026-12-12-geracao-resposta-design.md`

## Restrições globais

- Formato da citação: `(Art. N[, § Nº | , parágrafo único][, inciso X], do CDC)` ou `..., do Decreto 7.962/2013)`. Várias citações no mesmo parêntese são separadas por `;`.
- Artigos no contexto: os **5** primeiros da busca híbrida.
- A lista de fontes e o aviso "⚠️ Informativo, não substitui orientação jurídica." são montados pelo código, nunca pelo LLM.
- Um problema na conferência vira aviso, e a resposta **não** é bloqueada.
- `responder()` usa `reserva=True` por padrão; o experimento usa `reserva=False`.
- Código de produção (`busca/`) não importa de `experiments/`.
- Comentários e nomes em português, no estilo do projeto.

## Pontos de atenção na revisão

1. Ordinal escrito de vários jeitos no texto da lei (`§ 1°`, `§ 1º`, `§1°`, `§ 1 º`, `§ 3 o`, `§ 5.`): citar "§ 5º" não pode dar falso alarme. → teste na Tarefa 1.
2. Artigo com letra (`104-B`, `54-F`): o número precisa casar com o id `cdc-art-104-B`. → teste na Tarefa 1.
3. Mesmo número nas duas leis (Art. 5 do CDC × Art. 5º do Decreto): a lei faz parte da comparação. → teste na Tarefa 1.
4. Várias citações num parêntese só (`(Art. 18, § 1º, do CDC; Art. 26, do CDC)`): cada uma é conferida. → teste na Tarefa 1.
5. Resposta "não encontrei": não pode gerar o aviso de "nenhuma citação". → teste na Tarefa 1.

---

### Task 1: Extração e conferência das citações

**Arquivos:**
- Criar: `busca/citacoes.py`
- Criar: `tests/__init__.py` (vazio), `tests/test_citacoes.py`
- Modificar: `requirements.txt` (adicionar `pytest`)

**Interfaces:**
- Produz:
  - `@dataclass(frozen=True) class Citacao: lei: str; artigo: str; paragrafo: str | None; inciso: str | None`. `lei` é `"cdc"` ou `"decreto_7962"` (o mesmo valor do campo `lei` do payload). `artigo` é como no payload (`"43"`, `"104-B"`). `paragrafo` é `"2"` ou `"único"`. `inciso` é o romano (`"IV"`).
  - `SEM_RESPOSTA = "Não encontrei nos artigos consultados"`: frase com que o LLM começa a resposta quando os artigos não respondem.
  - `extrair_citacoes(texto: str) -> list[Citacao]`
  - `conferir(resposta: str, artigos: list[dict]) -> list[str]`: devolve avisos (lista vazia = tudo certo). `artigos` são payloads do Qdrant (`id`, `lei`, `artigo`, `texto`).

- [ ] **Passo 1: Escrever os testes que devem falhar**

Fixtures com payloads mínimos (só `id`, `lei`, `artigo`, `texto`) copiados do formato real:
`ART43` = lei cdc, artigo "43", texto com linhas `"Art. 43. ..."`, `"§ 1° ..."`, `"§ 2° A abertura de cadastro..."`.
`ART104B` = cdc, "104-B", linhas `"§ 1º ..."`, `"§ 5. ..."`.
`ART18` = cdc, "18", linhas `"§ 1° ..."`, `"I - a substituição..."`, `"II - a restituição..."`.
`ART26` = cdc, "26", sem parágrafos.
`DEC5` = decreto_7962, "5", linhas `"§ 3º ..."`, `"I - ..."`.
`ART49` = cdc, "49", linha `"Parágrafo único. ..."`.

```python
def test_extrai_citacao_completa():
    assert extrair_citacoes("Avise antes (Art. 18, § 1º, inciso II, do CDC).") == [
        Citacao("cdc", "18", "1", "II")]

def test_extrai_varias_no_mesmo_parentese():
    c = extrair_citacoes("Prazo (Art. 18, § 1º, do CDC; Art. 26, do CDC).")
    assert [x.artigo for x in c] == ["18", "26"]

def test_extrai_decreto_e_artigo_com_letra():
    c = extrair_citacoes("(Art. 5º, do Decreto 7.962/2013) e (Art. 104-B, § 5º, do CDC)")
    assert c == [Citacao("decreto_7962", "5", None, None), Citacao("cdc", "104-B", "5", None)]

def test_extrai_paragrafo_unico():
    assert extrair_citacoes("(Art. 49, parágrafo único, do CDC)") == [
        Citacao("cdc", "49", "único", None)]

def test_citacoes_corretas_nao_geram_aviso():
    r = "A (Art. 43, § 2º, do CDC). B (Art. 104-B, § 5º, do CDC). C (Art. 18, § 1º, inciso II, do CDC; Art. 26, do CDC). D (Art. 49, parágrafo único, do CDC)."
    assert conferir(r, [ART43, ART104B, ART18, ART26, ART49]) == []

def test_artigo_fora_da_busca_gera_aviso():
    avisos = conferir("X (Art. 42, do CDC).", [ART43])
    assert len(avisos) == 1 and "Art. 42" in avisos[0]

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
```

- [ ] **Passo 2: Instalar o pytest e rodar os testes para ver que falham**

Rodar: `pip install pytest && python -m pytest tests/test_citacoes.py -v`
Esperado: erro de import (`busca.citacoes` não existe).

- [ ] **Passo 3: Implementar `busca/citacoes.py`**

- Regex de uma citação (dentro ou fora de parênteses): `Art\. (\d+(?:-[A-Z])?)\s*[º°]?(?:, (?:§ (\d+)\s*[º°]?|(parágrafo único)))?(?:, inciso ([IVXLC]+))?,? do (CDC|Decreto 7\.962/2013)`. Mapear `CDC → "cdc"`, `Decreto 7.962/2013 → "decreto_7962"`.
- Existência no texto do artigo, por linha: parágrafo N ↔ `^§\s*N\b` (aceita `°`, `º`, ` º`, ` o`, `.` depois); único ↔ `^Parágrafo único`; inciso X ↔ `^X\s*-`. O inciso é procurado no artigo inteiro, não dentro do parágrafo (simplificação aceita).
- "Fora do formato": `[Aa]rt\.` aparece mais vezes do que o número de citações reconhecidas → um aviso `"Citação fora do formato: ..."`.
- Sem nenhuma citação e sem começar com `SEM_RESPOSTA` → aviso `"A resposta não cita nenhuma fonte"`.
- Texto dos avisos: cite a citação como escrita, por exemplo `"Art. 42 do CDC não estava entre os artigos consultados"`.

- [ ] **Passo 4: Rodar os testes**

Rodar: `python -m pytest tests/test_citacoes.py -v`
Esperado: 12 passed.

- [ ] **Passo 5: Commit**

```bash
git add busca/citacoes.py tests/__init__.py tests/test_citacoes.py requirements.txt
git commit -m "feat: extrai e confere as citações da resposta"
```

### Task 2: Busca híbrida como função de produção

**Arquivos:**
- Criar: `busca/hibrida.py`
- Modificar: `experiments/busca_qdrant.py` (passa a importar de `busca/hibrida.py`)

**Interfaces:**
- Produz:
  - `vetor_esparso(texto: str) -> models.SparseVector` (movido de `experiments/busca_qdrant.py`)
  - `buscar_hibrida(client, embedder: Embedder, texto: str, limite: int) -> list[dict]`: payloads em ordem de RRF, com o mesmo prefetch denso + BM25 do experimento (`limit=limite` nos dois prefetch e na fusão).
- O experimento continua com `buscar()` devolvendo `[densa, BM25, híbrida]`; a parte híbrida passa a usar `buscar_hibrida()`, e só os `id` são extraídos.

- [ ] **Passo 1: Mover `vetor_esparso` e criar `buscar_hibrida` em `busca/hibrida.py`; ajustar `experiments/busca_qdrant.py`**

- [ ] **Passo 2: Verificar que nada mudou**

Rodar: `python -m experiments.busca_qdrant`
Esperado: a mesma tabela de antes (densa/BM25/híbrida): SPC `18º  —  26º`, defeito `2º  11º  3º`.

- [ ] **Passo 3: Commit**

```bash
git add busca/hibrida.py experiments/busca_qdrant.py
git commit -m "refactor: move a busca híbrida para busca/hibrida.py"
```

### Task 3: Montar o prompt, responder e formatar

**Arquivos:**
- Criar: `busca/resposta.py`
- Criar: `tests/test_resposta.py`

**Interfaces:**
- Consome: `reescrever(pergunta, reserva)`, `gerar(prompt, instrucoes, temperatura, reserva)`, `buscar_hibrida(...)`, `conferir(...)`, `SEM_RESPOSTA`, `conectar()`, `Embedder`.
- Produz:
  - `K_ARTIGOS = 5`
  - `rotulo(artigo: dict) -> str`: `"CDC, Art. 43"` / `"Decreto 7.962/2013, Art. 5"`
  - `INSTRUCOES: str` (prompt de sistema)
  - `montar_prompt(pergunta: str, artigos: list[dict]) -> str`
  - `@dataclass class Resposta: pergunta: str; reescrita: str; texto: str; artigos: list[dict]; avisos: list[str]; modelo: str | None`
  - `responder(pergunta: str, client, embedder, reserva: bool = True) -> Resposta`
  - `formatar(resposta: Resposta) -> str`

- [ ] **Passo 1: Escrever os testes que devem falhar**

```python
def test_rotulo():
    assert rotulo(ART43) == "CDC, Art. 43"
    assert rotulo(DEC5) == "Decreto 7.962/2013, Art. 5"

def test_prompt_tem_pergunta_original_e_artigos_rotulados():
    p = montar_prompt("Meu nome no SPC", [ART43, DEC5])
    assert "Meu nome no SPC" in p
    assert "[CDC, Art. 43]" in p and "[Decreto 7.962/2013, Art. 5]" in p
    assert ART43["texto"] in p

def test_instrucoes_exigem_citacao_e_sem_resposta():
    assert "do CDC)" in INSTRUCOES and "do Decreto 7.962/2013)" in INSTRUCOES
    assert SEM_RESPOSTA in INSTRUCOES

def test_formatar_tem_fontes_avisos_e_aviso_juridico():
    r = Resposta("p", "r", "Texto (Art. 43, § 2º, do CDC).", [ART43, DEC5], ["Art. 42 do CDC não estava..."], "m")
    s = formatar(r)
    assert s.startswith("Texto (Art. 43")
    assert "Fontes:" in s and "CDC, Art. 43" in s and "Decreto 7.962/2013, Art. 5" in s
    assert "Art. 42 do CDC não estava" in s
    assert "⚠️ Informativo, não substitui orientação jurídica." in s
```

(Fixtures `ART43`/`DEC5` com o campo `texto`; podem vir de um `tests/conftest.py` compartilhado com a Tarefa 1.)

- [ ] **Passo 2: Rodar para ver que falham**

Rodar: `python -m pytest tests/test_resposta.py -v`
Esperado: erro de import.

- [ ] **Passo 3: Implementar `busca/resposta.py`**

- `INSTRUCOES`, com as regras do design:
  - usar só os artigos enviados;
  - toda afirmação termina com a citação no formato das Restrições globais (com dois exemplos);
  - nunca citar artigo fora da lista;
  - se os artigos não responderem, começar com `SEM_RESPOSTA` e não chutar;
  - linguagem simples, sem juridiquês;
  - não incluir lista de fontes nem aviso jurídico (o código adiciona).
- `montar_prompt`: a pergunta **original** do usuário e cada artigo como `[rótulo]` + `texto`.
- `responder`: `reescrever(pergunta, reserva)` → `buscar_hibrida(..., limite=K_ARTIGOS)` → `gerar(montar_prompt(...), INSTRUCOES, reserva=reserva)` → `conferir`. `modelo = llm.modelo_ativo`.
- `formatar`: texto, linha em branco, `Fontes:` com os rótulos separados por `  |  `, depois os avisos (cada um com `⚠️ ` na frente, sob `Conferência das citações:`), e por fim o aviso jurídico.
- `if __name__ == "__main__":` lê a pergunta de `sys.argv[1:]`, conecta e imprime `formatar(responder(...))`.

- [ ] **Passo 4: Rodar os testes**

Rodar: `python -m pytest tests -v`
Esperado: 16 passed.

- [ ] **Passo 5: Rodar de verdade uma vez**

Rodar: `python -m busca.resposta "A loja colocou meu nome no SPC sem me avisar"`
Esperado: resposta citando `Art. 43, § 2º, do CDC`, lista de fontes e aviso jurídico, sem avisos de conferência.

- [ ] **Passo 6: Commit**

```bash
git add busca/resposta.py tests/test_resposta.py tests/conftest.py tests/test_citacoes.py
git commit -m "feat: gera a resposta citando os artigos e confere as citações"
```

### Task 4: Experimento com as 6 perguntas e README

**Arquivos:**
- Criar: `experiments/resposta.py`
- Modificar: `readme.md` (diagrama, "Como rodar", estrutura, `tests/`)

**Interfaces:**
- Consome: `responder(..., reserva=False)`, `formatar`, `PERGUNTAS` de `experiments/busca_qdrant.py`.

- [ ] **Passo 1: Escrever `experiments/resposta.py`**

Para cada pergunta: imprime a pergunta, a reescrita, `formatar(resposta)` e se o artigo esperado estava entre os 5 enviados. No fim, um resumo por pergunta: `artigo esperado nos 5? | nº de citações | nº de avisos | modelo`.

- [ ] **Passo 2: Rodar**

Rodar: `python -m experiments.resposta`
Esperado: 6 respostas, todas do `gemini-4-hydrogen`; o resumo mostra o artigo esperado nos 5 em todas.

- [ ] **Passo 3: Atualizar o README**

- Diagrama: `... → busca híbrida no Qdrant → resposta com citações → conferência`.
- "Como rodar": `python -m busca.resposta "pergunta"`, `python -m experiments.resposta` e `python -m pytest`.
- Estrutura: `tests/`.
- O resultado do experimento entra em "Problemas e aprendizados" **depois** que o usuário olhar a saída.

- [ ] **Passo 4: Commit**

```bash
git add experiments/resposta.py readme.md
git commit -m "feat: adiciona experimento de geração de resposta com as perguntas de teste"
```
