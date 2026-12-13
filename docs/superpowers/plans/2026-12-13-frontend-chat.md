# Interface web do chat: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Objetivo:** uma página React de chat que chama uma API FastAPI em torno do `responder()`, com citações clicáveis abrindo o artigo num painel lateral, polida com o Impeccable.

**Arquitetura:** `busca/citacoes.py` ganha uma conferência por citação, com posições. `api/main.py` expõe `POST /api/perguntar` e `GET /api/saude`, e carrega o modelo e o Qdrant uma vez (com o carregamento injetável, para os testes). `frontend/` (Vite + React + TS) consome a API pelo proxy do Vite. `web.sh` sobe os dois.

**Tecnologias:** FastAPI, uvicorn, httpx (TestClient), pytest; Vite, React, TypeScript, Vitest, Testing Library, jsdom; Impeccable.

**Design:** `docs/superpowers/specs/2026-12-13-frontend-chat-design.md`

## Restrições globais

- Só local. A API roda na porta 8000 e o Vite na 5173, com proxy `/api` → `http://localhost:8000`.
- Interface, código e comentários em português.
- **Offsets em unidades UTF-16** (o índice de string do JS), calculados no Python: `len(s[:i].encode("utf-16-le")) // 2`. Vale para `inicio`/`fim` na resposta e para `trecho_inicio`/`trecho_fim` no texto do artigo.
- Aviso jurídico fixo no frontend: `⚠️ Informativo, não substitui orientação jurídica.`
- Perguntas de exemplo (exatas):
  - "Comprei um celular pela internet e me arrependi, posso devolver?"
  - "Minha geladeira parou de funcionar depois de 2 meses, quanto tempo eu tenho pra reclamar?"
  - "A loja colocou meu nome no SPC sem me avisar"
  - "A academia não quer cancelar meu plano e fica cobrando no cartão"
- A API usa `reserva=True`.
- Os arquivos do Impeccable (`.claude/`, `.agents/`, `skills-lock.json`) **não** vão para o git. Commits sem coautor.

## Pontos de atenção na revisão

1. Emoji ou outro caractere fora do BMP antes de uma citação desloca os offsets se eles estiverem em code points. → `test_offsets_em_utf16_com_emoji` (Tarefa 1)
2. Duplo envio durante a espera. → `test_envio_desabilitado_durante_espera` (Tarefa 3)
3. API fora do ar (`fetch` rejeita). → `test_api_fora_do_ar_mostra_erro` (Tarefa 3)
4. Clicar noutra citação com o painel aberto troca o artigo, e Esc fecha. → `test_painel_troca_artigo_e_fecha_com_esc` (Tarefa 3)
5. Pergunta só com espaços na API → 422, sem chamar o RAG. → `test_pergunta_vazia_422` (Tarefa 2)

---

### Task 1: Conferência por citação, com posições

**Arquivos:**
- Modificar: `busca/citacoes.py`
- Testes: `tests/test_citacoes.py`

**Interfaces:**
- Produz:
  - `localizar_citacoes(texto: str) -> list[tuple[int, int, Citacao]]`: início e fim de cada citação, em índices Python. `extrair_citacoes` passa a usá-la.
  - `@dataclass(frozen=True) class Verificacao: inicio: int; fim: int; citacao: Citacao; artigo_id: str | None; trecho: tuple[int, int] | None; problema: str | None`
    - `inicio`/`fim` estão em UTF-16 dentro da resposta.
    - `trecho` está em UTF-16 dentro de `artigo["texto"]`: é o parágrafo citado, de `^§N`/`^Parágrafo único` até o próximo parágrafo ou o fim do texto. Fica `None` sem parágrafo ou quando o parágrafo não existe.
    - `artigo_id` fica `None` quando o artigo não está nas fontes.
    - `problema` usa os mesmos textos de aviso de hoje.
  - `verificar_citacoes(resposta: str, artigos: list[dict]) -> list[Verificacao]`
  - `conferir()` mantém a assinatura e o comportamento. Os avisos por citação passam a vir de `verificar_citacoes`. Os avisos globais ("não cita nenhuma fonte" e "fora do formato") continuam em `conferir`.

- [ ] **Passo 1: Testes que falham** (em `tests/test_citacoes.py`)

```python
def test_localiza_posicoes():
    texto = "A (Art. 43, § 2º, do CDC; Art. 26, do CDC)."
    (i1, f1, c1), (i2, f2, c2) = localizar_citacoes(texto)
    assert texto[i1:f1] == "Art. 43, § 2º, do CDC" and c1.artigo == "43"
    assert texto[i2:f2] == "Art. 26, do CDC"

def test_verificacao_ok_tem_trecho_do_paragrafo():
    (v,) = verificar_citacoes("X (Art. 43, § 2º, do CDC).", [ART43])
    assert v.artigo_id == "cdc-art-43" and v.problema is None
    inicio, fim = v.trecho
    assert ART43["texto"][inicio:fim].startswith("§ 2°")   # sem caracteres fora do BMP no artigo
    assert "§ 1°" not in ART43["texto"][inicio:fim]

def test_verificacao_artigo_fora_das_fontes():
    (v,) = verificar_citacoes("X (Art. 42, do CDC).", [ART43])
    assert v.artigo_id is None and v.trecho is None and "Art. 42" in v.problema

def test_verificacao_paragrafo_inexistente_abre_artigo_com_problema():
    (v,) = verificar_citacoes("X (Art. 43, § 9º, do CDC).", [ART43])
    assert v.artigo_id == "cdc-art-43" and v.trecho is None and v.problema

def test_verificacao_sem_paragrafo_nao_tem_trecho():
    (v,) = verificar_citacoes("X (Art. 26, inciso II, do CDC).", [ART26])
    assert v.trecho is None and v.problema is None

def test_offsets_em_utf16_com_emoji():
    texto = "🙂 Veja (Art. 43, do CDC)."
    (v,) = verificar_citacoes(texto, [ART43])
    unidades = texto.encode("utf-16-le")
    assert unidades[v.inicio * 2 : v.fim * 2].decode("utf-16-le") == "Art. 43, do CDC"
```

- [ ] **Passo 2:** `python -m pytest tests/test_citacoes.py -q`. Esperado: os testes novos falham com ImportError.
- [ ] **Passo 3:** implementar. Reaproveitar `_inicio_paragrafo`, `_trecho` (o mesmo intervalo) e `_tem_inciso`. Um helper `_utf16(texto, i) -> int` converte os índices.
- [ ] **Passo 4:** `python -m pytest tests -q`. Esperado: tudo passa, incluindo os testes antigos de `conferir`.
- [ ] **Passo 5:** commit `feat: confere cada citação com sua posição no texto`.

### Task 2: API FastAPI

**Arquivos:**
- Criar: `api/__init__.py`, `api/main.py`
- Testes: `tests/test_api.py`
- Modificar: `requirements.txt` (`fastapi`, `uvicorn`, `httpx`)

**Interfaces:**
- Consome: `Resposta`, `rotulo`, `responder` (`busca/resposta.py`) e `verificar_citacoes` (Tarefa 1).
- Produz:
  - `resposta_para_json(resposta: Resposta) -> dict`, no formato do design: `texto`, `citacoes[]` (com `inicio`, `fim`, `artigo_id`, `paragrafo`, `inciso`, `trecho_inicio`, `trecho_fim`, `problema`), `fontes[]` (com `id`, `rotulo`, `texto`), `avisos`, `modelo`.
  - `criar_app(carregar: Callable[[], Callable[[str], Resposta]] = carregar_rag) -> FastAPI`. `carregar` roda no `lifespan` e devolve a função que responde a uma pergunta.
  - `carregar_rag()` faz `conectar()` e `Embedder()` uma vez e devolve `lambda p: responder(p, client, embedder)`.
  - `app = criar_app()`, para rodar com `uvicorn api.main:app`.
  - `POST /api/perguntar` com `{"pergunta": str}` → 200 com o JSON; 422 se a pergunta for vazia ou só espaços; 503 com `{"detail": str(erro)}` se o RAG lançar exceção.
  - `GET /api/saude` → `{"ok": true}`.

- [ ] **Passo 1: Testes que falham.** `RESPOSTA_FALSA = Resposta(pergunta="p", reescrita="r", texto="Avise (Art. 43, § 2º, do CDC).", artigos=[ART43, DEC5], avisos=[], modelo="m")`. A fixture `cliente` usa `TestClient(criar_app(lambda: fake))` como context manager, para o lifespan rodar.

```python
def test_saude(cliente): assert cliente.get("/api/saude").json() == {"ok": True}

def test_perguntar_formato(cliente):
    dados = cliente.post("/api/perguntar", json={"pergunta": "spc"}).json()
    assert dados["texto"] == RESPOSTA_FALSA.texto and dados["modelo"] == "m"
    assert [f["rotulo"] for f in dados["fontes"]] == ["CDC, Art. 43", "Decreto 7.962/2013, Art. 5"]
    (c,) = dados["citacoes"]
    assert dados["texto"][c["inicio"]:c["fim"]] == "Art. 43, § 2º, do CDC"
    assert c["artigo_id"] == "cdc-art-43" and c["problema"] is None
    assert ART43["texto"][c["trecho_inicio"]:c["trecho_fim"]].startswith("§ 2°")

def test_pergunta_vazia_422(): ...   # o fake conta as chamadas: "   " → 422 e 0 chamadas
def test_erro_do_rag_vira_503(): ... # o fake lança RuntimeError("sem cota") → 503 e "sem cota" in detail
```

- [ ] **Passo 2:** `pip install fastapi uvicorn httpx && python -m pytest tests/test_api.py -q`. Esperado: falha com ImportError.
- [ ] **Passo 3:** implementar `api/main.py`. Endpoint síncrono (`def`). Pydantic `class Pergunta(BaseModel): pergunta: str`, com a validação de vazio retornando 422.
- [ ] **Passo 4:** `python -m pytest tests -q`. Esperado: tudo passa.
- [ ] **Passo 5:** commit `feat: adiciona API FastAPI do chat`.

### Task 3: Frontend React

**Arquivos:**
- Criar: `frontend/` com `npm create vite@latest frontend -- --template react-ts`, depois `npm i -D vitest @testing-library/react @testing-library/user-event @testing-library/jest-dom jsdom`.
- Componentes em `frontend/src/`:
  - `api.ts`: tipos `RespostaApi`, `CitacaoApi`, `FonteApi` e `perguntar(pergunta: string): Promise<RespostaApi>`, que lança `Error(detail)` quando a resposta não é ok;
  - `App.tsx`: estado das mensagens, envio, espera e erro;
  - `components/Exemplos.tsx`;
  - `components/Resposta.tsx`: texto com citações, fontes, avisos e aviso jurídico;
  - `components/TextoComCitacoes.tsx`: corta o texto pelos offsets;
  - `components/PainelArtigo.tsx`;
  - `components/CaixaPergunta.tsx`.
- Testes: `frontend/src/App.test.tsx`, com `fetch` falso via `vi.stubGlobal`. Remover o boilerplate do Vite.
- `vite.config.ts`: proxy `/api` e `test: { environment: "jsdom", setupFiles }`. Script `"test": "vitest run"`.

**Interfaces:**
- Consome: o JSON da Tarefa 2.

- [ ] **Passo 1: Testes que falham.** O JSON falso tem a citação `cdc-art-43` com o trecho do § 2º, uma citação com `artigo_id: null` e `problema: "Art. 42, do CDC não estava..."`, e uma citação do `cdc-art-26` com `problema: "...o inciso não existe no caput"`.

| Teste | O que verifica |
|---|---|
| `test_exemplos_enviam_a_pergunta` | clicar num exemplo faz o `fetch` receber essa pergunta no corpo |
| `test_citacao_vira_link_e_abre_painel_com_trecho` | clicar em "Art. 43, § 2º, do CDC" abre o painel com "CDC, Art. 43", e o trecho do § 2º está dentro de um `<mark>` |
| `test_citacao_sem_artigo_nao_e_clicavel` | o trecho da citação do Art. 42 não é botão nem link e mostra o problema (`title` ou texto visível) |
| `test_citacao_com_problema_abre_com_aviso` | o painel do Art. 26 mostra o aviso no topo |
| `test_envio_desabilitado_durante_espera` | com o `fetch` pendente, aparece "Buscando nos artigos..." e o botão de enviar fica `disabled` |
| `test_erro_503_mostra_mensagem` | `fetch` responde 503 `{"detail":"sem cota"}` → a mensagem contém "sem cota", e dá para enviar de novo |
| `test_api_fora_do_ar_mostra_erro` | o `fetch` rejeita → aparece uma mensagem de erro que contém "API" |
| `test_painel_troca_artigo_e_fecha_com_esc` | clicar noutra fonte troca o rótulo do painel, e Esc fecha o painel |
| `test_aviso_juridico_em_cada_resposta` | o texto do aviso jurídico aparece na resposta |
| `test_enter_envia_shift_enter_quebra` | Enter envia, e Shift+Enter não envia |

- [ ] **Passo 2:** `cd frontend && npm test`. Esperado: os testes falham porque os componentes não existem.
- [ ] **Passo 3:** implementar os componentes, com CSS simples e limpo (o Impeccable refina na Tarefa 5).
- [ ] **Passo 4:** `npm test` (tudo passa) e `npm run build` (sem erros de tipo).
- [ ] **Passo 5:** commit `feat: adiciona interface React do chat`. Conferir que `frontend/node_modules` e `frontend/dist` estão no `.gitignore` do Vite.

### Task 4: `web.sh` e README

**Arquivos:**
- Criar: `web.sh` (executável)
- Modificar: `readme.md` ("Como rodar", estrutura e diagrama)

- [ ] **Passo 1:** `web.sh`:
  - `cd` para a pasta do script;
  - confere o `.venv`, o `.env` e o `frontend/node_modules`, e roda `npm install` se ele não existir;
  - sobe `.venv/bin/python -m uvicorn api.main:app --port 8000` em segundo plano;
  - sobe `npm --prefix frontend run dev` em segundo plano;
  - `trap` em `INT TERM EXIT` mata os dois;
  - imprime "Abra http://localhost:5173" e espera com `wait`.
- [ ] **Passo 2: Verificação real**
  - Rodar `./web.sh` em segundo plano.
  - `curl -s localhost:8000/api/saude` deve devolver `{"ok":true}` depois que o modelo carregar.
  - `curl -s -X POST localhost:8000/api/perguntar -H 'content-type: application/json' -d '{"pergunta":"A loja colocou meu nome no SPC sem me avisar"}'` deve devolver um JSON com `citacoes[0].artigo_id == "cdc-art-43"`.
  - `curl -s localhost:5173/api/saude` também deve devolver `{"ok":true}`, o que confere o proxy.
  - Encerrar o processo e conferir que as portas ficaram livres.
- [ ] **Passo 3:** README. "Como rodar" ganha a interface web (`./web.sh`), e a estrutura ganha `api/`, `frontend/` e `web.sh`.
- [ ] **Passo 4:** commit `feat: adiciona web.sh que sobe a API e o frontend`.

### Task 5: Polimento com o Impeccable

- [ ] **Passo 1:** `npx impeccable install`, escolhendo instalar só neste projeto. Conferir com `git status` que nenhum arquivo dele entra no commit.
- [ ] **Passo 2:** carregar a skill instalada e seguir o fluxo dela: dar o contexto de design (assistente jurídico para leigos, em português, confiança e clareza, sem cara de "legal-tech" corporativo), rodar a revisão e aplicar o polimento (hierarquia, tipografia, cores, espaçamento e os estados de espera, erro, painel e citação com problema).
- [ ] **Passo 3:** `cd frontend && npm test && npm run build`. Esperado: tudo passa. Se o polimento mudou textos ou papéis que os testes usam, ajustar o componente, não o teste.
- [ ] **Passo 4:** commit `feat: refina a interface com o Impeccable`, só com arquivos de `frontend/`.
