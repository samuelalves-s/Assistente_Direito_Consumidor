# Assistente de Direitos do Consumidor

Assistente que responde dúvidas sobre direitos do consumidor em linguagem simples, citando o artigo da lei que fundamenta a resposta. Construído com RAG (Retrieval-Augmented Generation) sobre o Código de Defesa do Consumidor.

> 🚧 Projeto em construção. Até aqui: coleta dos dados, extração dos artigos, chunking, indexação no Qdrant, experimentos de busca, reescrita da pergunta com LLM e geração da resposta com citação das fontes. Próximos passos: API e avaliação com um conjunto de perguntas de teste.

> ⚠️ As respostas do assistente são informativas e não substituem orientação jurídica.

## Fontes

- [Código de Defesa do Consumidor (Lei 8.078/1990)](https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm), versão compilada
- [Decreto 7.962/2013](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/decreto/d7962.htm), que regulamenta o comércio eletrônico

Os HTMLs são baixados uma vez e versionados em `data/raw/`, junto com a URL e a data do download (`data/raw/fontes.json`). Assim, todos os experimentos usam exatamente a mesma versão da lei.

## Como funciona (até agora)

```
download do HTML → extração dos artigos → chunking → embeddings → Qdrant
pergunta → reescrita com LLM → busca híbrida no Qdrant → resposta com citações → conferência
interface web (React) → API (FastAPI) → o mesmo fluxo acima
```

1. **Download** (`script/scraping.py`): baixa as páginas do Planalto e salva o HTML bruto.
2. **Extração** (`indexacao/extracao.py`): percorre o HTML e monta cada artigo com caput, parágrafos e incisos, sabendo a que título, capítulo e seção ele pertence. Remove notas de alteração ("Redação dada pela Lei...") e dispositivos vetados.
3. **Chunking** (`indexacao/chunking.py`): um chunk por artigo, com um cabeçalho de contexto (lei > título > capítulo > seção). Resultado: 127 chunks (118 artigos do CDC e 9 do decreto).
4. **Embeddings e busca** (`experiments/`): embeddings com o modelo BGE-M3 e comparação entre busca densa, BM25 e busca híbrida.
5. **Indexação** (`indexacao/qdrant.py`): grava cada chunk no Qdrant com dois vetores, o denso (BGE-M3) e o esparso (BM25). Assim, a busca híbrida é feita pelo próprio Qdrant.
6. **Reescrita** (`busca/reescrita.py`): antes da busca, um LLM reescreve a pergunta com o vocabulário da lei (veja os resultados abaixo).
7. **Resposta** (`busca/resposta.py`): os 5 primeiros artigos da busca vão para o prompt, e o LLM responde em linguagem simples. Cada afirmação precisa citar de onde veio, até o parágrafo ou inciso, por exemplo "(Art. 43, § 2º, do CDC)".
8. **Conferência das citações** (`busca/citacoes.py`): o código acha cada citação na resposta e confere se o artigo estava entre os que a busca trouxe e se o parágrafo ou inciso existe nele. Quando algo não bate, a resposta sai com um aviso. A lista de fontes e o aviso jurídico são montados pelo código, não pelo LLM.

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

./pipeline.sh                             # roda o pipeline completo e abre o chat
```

O `pipeline.sh` mostra no terminal qual etapa está rodando (download → chunking → indexação → chat), com horário e duração. Antes das etapas caras, ele pergunta o que refazer:
- baixar as leis de novo: refaz também o chunking e a indexação;
- refazer o chunking: refaz também a indexação;
- reindexar no Qdrant: só a indexação.

Enter vale "não". Quando falta algo (leis, chunks ou a coleção no Qdrant), a etapa roda sem perguntar. No fim, abre um chat ("O que deseja saber?") que responde com as fontes até você digitar `sair`. Uma pergunta passada como argumento (`./pipeline.sh "sua pergunta"`) vira a primeira do chat.

### Interface web

```bash
./web.sh                                  # sobe a API (porta 8000) e o frontend (porta 5173)
```

Abra http://localhost:5173. A interface é em React (`frontend/`) e conversa com uma API FastAPI (`api/main.py`), que carrega o modelo e conecta ao Qdrant uma vez só, quando sobe. Clique numa citação, como "(Art. 43, § 2º, do CDC)", para ler o artigo com o parágrafo citado destacado. Acima da caixa de pergunta dá para escolher o modelo do Gemini que escreve a resposta (a reescrita da pergunta continua com o modelo principal); se o modelo escolhido falhar, a tela mostra o erro em vez de trocar de modelo. Antes, a coleção precisa estar indexada no Qdrant (o `./pipeline.sh` faz isso). Os testes do frontend rodam com `npm --prefix frontend test`.

Cada etapa também roda separada:

```bash
python script/scraping.py                 # baixa as fontes para data/raw/
python -m indexacao.chunking              # gera os chunks em data/processed/
python experiments/busca_hibrida.py       # compara busca densa, BM25 e híbrida

python -m indexacao.qdrant                # grava os chunks no Qdrant
python -m experiments.busca_reescrita     # compara a busca com e sem reescrita da pergunta

python -m busca.resposta "A loja colocou meu nome no SPC sem me avisar"   # responde a uma pergunta
python -m busca.chat                       # chat no terminal, sem rodar o pipeline
python -m experiments.resposta            # responde às perguntas de teste e confere as citações
python -m pytest                          # testes (citações, prompt, chat e pipeline.sh)
```

As chaves ficam no arquivo `.env`:
- `QDRANT_URL` e `QDRANT_API_KEY`: o projeto usa o Qdrant Cloud. Para rodar local, suba com `docker compose up -d` e use `QDRANT_URL=http://localhost:6333`.
- `STUDIO_API_KEY`: chave do Google AI Studio, usada pelo Gemini na reescrita e na resposta.

Na primeira execução, o modelo de embedding (BGE-M3, ~2 GB) é baixado automaticamente.

## Decisões técnicas

| Decisão | Motivo |
|---|---|
| Chunking estrutural (1 artigo = 1 chunk) | O artigo é a unidade de sentido da lei: cortar no meio pode separar uma regra da sua exceção. E a resposta cita artigos. |
| Cabeçalho de contexto em cada chunk | Um artigo curto, como "As cláusulas contratuais serão interpretadas de maneira mais favorável ao consumidor", fica mais fácil de encontrar quando carrega "Da Proteção Contratual" junto. |
| Modelo de embedding BGE-M3 | O maior chunk (Art. 51) tem 756 tokens. Um modelo de 512 tokens cortaria pelo menos 5 artigos; o BGE-M3 aceita 8.192. Também é multilíngue e gera vetores esparsos, úteis para busca híbrida. |
| Notas de alteração removidas | "(Incluído pela Lei nº 14.181, de 2021)" não é texto da lei e só adiciona ruído ao embedding. |

## Problemas e aprendizados

### O site do Planalto não respondia ao script
O download travava sem erro. Com `timeout`, apareceu um `ReadTimeout`: a conexão acontecia, mas o servidor nunca respondia. Testando uma variável por vez, descobri que o servidor segura requisições que se identificam como `python-requests`. Com um `User-Agent` de navegador, a resposta veio na hora.
**Aprendi:** sempre usar `timeout`, ler o nome da exceção (`ConnectTimeout` e `ReadTimeout` apontam para causas diferentes) e mudar uma coisa por teste.

### O HTML não tem uma tag por artigo
Cada dispositivo (caput, parágrafo, inciso) é um `<p>` separado, e a página está em Windows-1252, não em UTF-8. A extração percorre os `<p>` em ordem e abre um artigo novo quando o texto **começa** com "Art. N". A âncora no início evita confundir com citações ("nos termos do art. 84") ou com artigos de outras leis citados entre aspas.

### A busca não encontrava o artigo certo para "A loja colocou meu nome no SPC sem me avisar"
O artigo certo é o 43 (cadastros de consumidores; o § 2º exige comunicação prévia). A busca semântica o colocou em **18º**. Na frente vieram os artigos 63 a 73, que tratam de cadastros, mas como **crimes**.

Testei três hipóteses, uma de cada vez:

| Hipótese | Teste | Posição do Art. 43 | Conclusão |
|---|---|---|---|
| Linguagem do usuário ≠ linguagem da lei ("SPC" não aparece na lei) | Reescrever a pergunta com o vocabulário da lei | 18º → 16º | Influencia, mas não explica tudo |
| Chunk longo dilui a informação | Dividir artigos longos em 2 ou 3 partes, sem cortar dispositivos | 18º → 19º | Não confirmada. Ainda criou competição entre partes do mesmo artigo |
| Falta busca por palavras exatas | Busca híbrida: densa + BM25, fundidas com RRF | 18º → **7º** | Ajuda, mas não resolve sozinha |

Resultado das três buscas nas perguntas de teste (posição do artigo esperado):

| Pergunta | Densa | BM25 | Híbrida |
|---|---|---|---|
| Comprei pela internet e me arrependi | 1º | 1º | 1º |
| O produto veio com defeito | 2º | 11º | 3º |
| Meu nome no SPC sem aviso | 18º | 16º | 7º |
| Cadastro de inadimplentes sem comunicação prévia | 16º | 4º | 6º |

No BM25, o pré-processamento fez toda a diferença. Sem **stemming**, "arrependi" e "arrependimento" contavam como palavras diferentes, e o Art. 49 ficava em 27º. Reduzindo as palavras ao radical ("arrepend"), ele foi para 1º.

**Aprendi:**
- Testar uma hipótese por vez e medir antes de mudar o sistema. Descartar uma hipótese com dados também é resultado.
- O Art. 43 subiu na busca híbrida porque foi mediano nas duas buscas, enquanto os líderes de cada uma iam mal na outra. O RRF premia a concordância, mas isso não significa que alguma busca entendeu que ele responde à pergunta.
- O problema de fundo é que os artigos penais são de fato parecidos com a pergunta. Falta algo que perceba que o usuário quer um **direito**, não um **crime**. Próximos testes: reranking e reescrita da pergunta com LLM.
- Com só 4 perguntas é fácil otimizar um caso e piorar outro. As decisões finais vão ser tomadas com um conjunto de avaliação maior.

### Reescrever a pergunta com um LLM resolveu o caso do SPC
Na primeira tentativa, eu mesmo reescrevi a pergunta com o vocabulário da lei, e o Art. 43 só foi de 18º para 16º. Desta vez, quem reescreve é um LLM (Gemini, temperatura 0, em `busca/reescrita.py`), seguindo estas instruções: usar os termos da lei, deixar claro qual **direito** do consumidor está em questão, não citar números de artigos e não responder à pergunta.

Exemplo:
> **Original:** A loja colocou meu nome no SPC sem me avisar
> **Reescrita:** Qual é o direito do consumidor à comunicação prévia por escrito antes da abertura de cadastro ou inclusão de seus dados em banco de dados de consumidores [...]?

"Comunicação", "escrito", "abertura" e "cadastro" são as palavras do § 2º do Art. 43. Ele vai para 1º nas três buscas, e os artigos penais (63 a 73) saem do topo.

Posição do artigo esperado, antes e depois da reescrita. A busca foi no Qdrant (`experiments/busca_reescrita.py`), e todas as reescritas vieram do mesmo modelo, o `gemini-4-hydrogen`:

| Pergunta | Densa | BM25 | Híbrida |
|---|---|---|---|
| Comprei pela internet e me arrependi | 1º → 2º | 1º → 1º | 1º → 1º |
| O produto veio com defeito | 2º → 1º | 11º → 1º | 3º → 1º |
| Meu nome no SPC sem aviso | 18º → 1º | — → 1º | 26º → 1º |
| Cadastro de inadimplentes sem comunicação prévia | 16º → 1º | 4º → 1º | 7º → 1º |
| A operadora pode encerrar o plano, eu não posso sair sem multa | 20º → 1º | 35º → 1º | 29º → 1º |
| Cláusula que permite ao fornecedor cancelar unilateralmente | 1º → 1º | 1º → 1º | 1º → 1º |

"—" quer dizer que o artigo não tem nenhuma palavra em comum com a pergunta, então a busca BM25 do Qdrant nem o devolve.

Na híbrida, as 6 perguntas ficam em 1º. A única queda é na busca densa do arrependimento (1º → 2º). Quem passou à frente foi o Art. 5º do Decreto 7.962, que trata do direito de arrependimento no comércio eletrônico, então também é uma boa resposta.

**Aprendi:**
- Minha reescrita manual só trocava o vocabulário. A do LLM também transforma a pergunta numa pergunta sobre um direito ("o que ele pode exigir"). Provavelmente é isso que afasta os artigos penais, que eram o problema de fundo.
- Isso tem custo: uma chamada ao LLM a mais em cada pergunta, o que acrescenta latência e consome cota.
- Na primeira execução, o modelo principal deu erro 503 e o código passou na hora para o modelo reserva. Com isso, uma linha da tabela saiu de outro modelo. Agora, quando dá 503, o código espera e tenta de novo o mesmo modelo, e os experimentos usam só o modelo principal (`reserva=False`). Se ele não responder, o experimento falha em vez de misturar modelos.
- Temperatura 0 não garante a mesma resposta. Com o mesmo modelo e o mesmo prompt, a reescrita do arrependimento mudou de uma execução para outra, e a posição na híbrida foi de 2º para 1º. Para comparar duas versões do prompt, vale rodar cada uma mais de uma vez.
- A reescrita também carrega o que o LLM sabe sobre a lei. "Vício de qualidade [...] o prazo para sanar o vício, a substituição do produto, a restituição da quantia paga ou o abatimento proporcional do preço" é quase o texto do Art. 18. Isso ajuda, mas se o LLM entender a pergunta errado, a busca vai junto para o lugar errado. O conjunto de avaliação precisa ter perguntas ambíguas.
- Seis perguntas, com um prompt escrito pensando no caso do SPC: o resultado ainda precisa ser confirmado num conjunto de avaliação maior.
- Ponto em aberto: sem reescrita, a híbrida no Qdrant deixa o Art. 43 em 26º, mas o mesmo experimento em memória o deixava em 7º. As duas versões deveriam dar resultados parecidos, então preciso investigar de onde vem a diferença.

## Estrutura do repositório

```
├── data/
│   ├── raw/           # HTML das leis + fontes.json (versionados)
│   └── processed/     # chunks gerados (JSON Lines)
├── indexacao/         # extração, chunking, embeddings, BM25 e Qdrant
├── api/               # API FastAPI da interface web
├── busca/             # LLM, reescrita, busca híbrida, resposta, conferência das citações e chat
├── tests/             # testes com pytest
├── frontend/          # interface React (Vite + TypeScript)
├── experiments/       # testes de embedding e de busca
├── script/            # download das fontes
├── pipeline.sh        # roda o pipeline completo e abre o chat
├── web.sh             # sobe a API e o frontend
└── requirements.txt
```
