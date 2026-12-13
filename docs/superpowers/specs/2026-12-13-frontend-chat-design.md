# Interface web do chat (React + API)

## Por quê
O RAG já funciona no terminal (`busca/resposta.py`, `busca/chat.py`). Agora ele ganha uma interface web, para quem abrir o projeto do portfólio ver o assistente funcionando e conferir as fontes de cada resposta.

## Objetivos
- Uma página de chat: a pessoa escreve a dúvida e recebe a resposta em linguagem simples, com as citações.
- **Citações clicáveis:** clicar em "(Art. 43, § 2º, do CDC)" abre um painel lateral com o texto do artigo.
- A resposta também mostra a lista de fontes (os 5 artigos enviados ao LLM), os avisos da conferência das citações (quando houver) e o aviso jurídico.
- Indicador de espera durante a resposta, que leva uns 10 s (reescrita + busca + geração).
- Mensagem de erro clara quando a resposta falha (ex.: Gemini sem cota), sem quebrar o chat.
- O visual é refinado com o **Impeccable** depois que a versão básica funcionar.

## Não objetivos
- Publicar na internet: roda **só localmente**.
- Streaming da resposta (ela chega de uma vez).
- Memória da conversa: cada pergunta é independente, e o LLM não vê as perguntas anteriores (igual ao chat do terminal). O histórico só aparece na tela e se perde ao recarregar a página.
- Login, contas, persistência.

## Anti-objetivos
- Uma citação que parece clicável e abre o artigo errado, ou nada.
- Esconder os avisos da conferência das citações: eles são parte da confiabilidade da resposta.
- Duplicar no frontend a lógica de achar as citações (fica só no Python, em `busca/citacoes.py`).

## Restrições
- O RAG continua em Python. O frontend só fala com a API.
- Tudo em português (interface, código e comentários), no estilo do projeto.
- O modelo BGE-M3 (~2 GB) e a conexão com o Qdrant são carregados uma vez, quando a API sobe.
- Node 26 / npm 11 disponíveis; Python no `.venv`.

## Abordagens
- **A. FastAPI + React (Vite, TypeScript)**, escolhida pelo usuário. A API chama `responder()`, e o React é só a interface.
- B. Next.js: descartada, porque o RAG é Python e seria preciso uma API de qualquer jeito; o Next acrescentaria uma camada sem ganho.
- C. Streamlit/Gradio: descartada, porque o pedido é React.
- Entrega da resposta: de uma vez (escolhida); o streaming fica para depois.

## Design

### API (`api/`)
- FastAPI + uvicorn. No `lifespan`, cria `conectar()` e `Embedder()` uma vez.
- `POST /api/perguntar` com `{"pergunta": str}`. Responde com:
  ```json
  {
    "texto": "...resposta do LLM...",
    "citacoes": [{"inicio": 120, "fim": 143, "artigo_id": "cdc-art-43", "paragrafo": "2", "inciso": null,
                  "trecho_inicio": 310, "trecho_fim": 455, "problema": null}],
    "fontes": [{"id": "cdc-art-43", "rotulo": "CDC, Art. 43", "texto": "...texto do artigo..."}],
    "avisos": ["..."],
    "modelo": "gemini-4-hydrogen"
  }
  ```
  - `citacoes`: a posição de cada citação dentro de `texto` (offsets em caracteres Python, compatíveis com índices de string JS para o texto em português do projeto), para o frontend transformar o trecho em link.
  - `trecho_inicio`/`trecho_fim`: posição, no texto do artigo, do parágrafo citado (ou `null` sem parágrafo). Calculada no Python, com a mesma lógica da conferência; o frontend só destaca esse intervalo. *(Decisão de quem desenha, após a revisão.)*
  - `problema`: `null` quando a citação confere; senão, o aviso dela. Se o artigo não está nas fontes, `artigo_id` é `null` e o link não abre nada. Se o artigo existe, mas o parágrafo ou o inciso não, o link abre o artigo e mostra o aviso. *(Decisão de quem desenha, após a revisão.)*
  - Para isso, `busca/citacoes.py` passa a ter uma conferência por citação (estruturada), da qual `conferir()` continua derivando a lista de avisos de texto.
  - Pergunta vazia (só espaços) → 422. Falha do LLM ou do Qdrant → 503 com `{"detail": "<mensagem legível>"}`.
- `GET /api/saude` → `{"ok": true}`, para o frontend saber se a API está de pé.
- O endpoint é síncrono (`def`): o FastAPI roda em thread, e o uso é local, de uma pessoa.
- Usa sempre `reserva=True` (no uso real, é melhor responder com o modelo reserva).

### Mudança em `busca/citacoes.py`
- Nova `localizar_citacoes(texto) -> list[tuple[int, int, Citacao]]`: a mesma regex de `extrair_citacoes`, devolvendo também o início e o fim de cada citação. `extrair_citacoes` passa a usá-la, para manter uma regex só.

### Frontend (`frontend/`)
- Vite + React + TypeScript. Em desenvolvimento, o Vite faz proxy de `/api` para `http://localhost:8000` (não precisa de CORS).
- Tela inicial: título, uma frase sobre o que o assistente faz e 4 perguntas de exemplo clicáveis:
  - "Comprei um celular pela internet e me arrependi, posso devolver?"
  - "Minha geladeira parou de funcionar depois de 2 meses, quanto tempo eu tenho pra reclamar?"
  - "A loja colocou meu nome no SPC sem me avisar"
  - "A academia não quer cancelar meu plano e fica cobrando no cartão"
- Chat: as mensagens do usuário e as respostas em sequência, com a caixa de texto fixa embaixo. Enter envia, e Shift+Enter quebra a linha. Enquanto espera uma resposta, o envio fica desabilitado.
- Resposta: o texto com as citações como links. Abaixo, "Fontes" (os rótulos, também clicáveis), os avisos da conferência (se houver) e o aviso jurídico "⚠️ Informativo, não substitui orientação jurídica." O aviso jurídico é fixo no frontend, como no terminal, onde vem do código e não do LLM.
- Painel lateral: rótulo e texto do artigo, com o trecho `trecho_inicio..trecho_fim` destacado e rolado para a vista; o aviso da citação aparece no topo, se houver. Fecha com um X ou Esc.
- Estados: "Buscando nos artigos..." durante a espera; erro (503, ou API fora do ar) mostrado no lugar da resposta, com a mensagem da API.

### Rodar
- `./web.sh` na raiz sobe a API (uvicorn, porta 8000) e o frontend (Vite, porta 5173), e encerra os dois com Ctrl+C. O README ganha a seção.
- Dependências novas: `fastapi`, `uvicorn` e `httpx` (para o TestClient) no `requirements.txt`; o `frontend/package.json` com React, Vite, TypeScript, Vitest e Testing Library.

### Testes
- API: pytest com `TestClient`, trocando `responder` por um falso (sem modelo, sem Qdrant, sem Gemini). Cobre o formato da resposta, os offsets das citações, o 422 e o 503.
- `localizar_citacoes`: offsets corretos, incluindo várias citações num parêntese só.
- Frontend: Vitest + Testing Library. Cobre as citações virarem links, o clique abrir o painel com o artigo certo e o trecho destacado, uma citação sem artigo não ser clicável, uma citação com problema mostrar o aviso, o estado de espera, a mensagem de erro e os exemplos enviarem a pergunta.

### Impeccable
- Instalar com `npx impeccable install` (autorizado pelo usuário), só para este projeto.
- Depois que a versão básica funcionar e os testes passarem, quem implementa roda os comandos de revisão e polimento do Impeccable (hierarquia, tipografia, cores, espaçamento, estados) e entrega o resultado final, sem um ponto de aprovação no meio (decisão do usuário). Contexto para ele: assistente jurídico para leigos, em português, que precisa passar confiança e clareza, não "legal-tech" corporativo.
- O polimento não pode quebrar os testes do frontend: eles rodam de novo no fim.
- Os arquivos que o Impeccable instala (`.claude/`, `.agents/`, `skills-lock.json`) **ficam fora do git** (decisão do usuário).

## Fica a critério de quem implementar
- A organização dos componentes React e o CSS da versão básica (o Impeccable refina depois).
- Como destacar o parágrafo no painel, desde que fique claro qual trecho foi citado.
- A porta, se a 8000 ou a 5173 estiverem ocupadas.
