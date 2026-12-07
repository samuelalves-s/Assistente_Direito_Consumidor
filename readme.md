# Assistente de Direitos do Consumidor

Assistente que responde dúvidas sobre direitos do consumidor em linguagem simples, citando o artigo da lei que fundamenta a resposta. Construído com RAG (Retrieval-Augmented Generation) sobre o Código de Defesa do Consumidor.

> 🚧 Projeto em construção. Até aqui: coleta dos dados, extração dos artigos, chunking e experimentos de busca. Próximos passos: banco vetorial (Qdrant), geração da resposta com LLM, API e avaliação com um conjunto de perguntas de teste.

> ⚠️ As respostas do assistente são informativas e não substituem orientação jurídica.

## Fontes

- [Código de Defesa do Consumidor (Lei 8.078/1990)](https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm), versão compilada
- [Decreto 7.962/2013](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/decreto/d7962.htm), que regulamenta o comércio eletrônico

Os HTMLs são baixados uma vez e versionados em `data/raw/`, junto com a URL e a data do download (`data/raw/fontes.json`). Assim, todos os experimentos usam exatamente a mesma versão da lei.

## Como funciona (até agora)

```
download do HTML → extração dos artigos → chunking → embeddings → busca
```

1. **Download** (`script/scraping.py`): baixa as páginas do Planalto e salva o HTML bruto.
2. **Extração** (`indexacao/extracao.py`): percorre o HTML e monta cada artigo com caput, parágrafos e incisos, sabendo a que título, capítulo e seção ele pertence. Remove notas de alteração ("Redação dada pela Lei...") e dispositivos vetados.
3. **Chunking** (`indexacao/chunking.py`): um chunk por artigo, com um cabeçalho de contexto (lei > título > capítulo > seção). Resultado: 127 chunks (118 artigos do CDC e 9 do decreto).
4. **Embeddings e busca** (`experiments/`): embeddings com o modelo BGE-M3 e comparação entre busca densa, BM25 e busca híbrida.

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python script/scraping.py                 # baixa as fontes para data/raw/
python -m indexacao.chunking              # gera os chunks em data/processed/
python experiments/busca_hibrida.py       # compara busca densa, BM25 e híbrida
```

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

## Estrutura do repositório

```
├── data/
│   ├── raw/           # HTML das leis + fontes.json (versionados)
│   └── processed/     # chunks gerados (JSON Lines)
├── indexacao/         # extração dos artigos e chunking
├── experiments/       # testes de embedding e de busca
├── script/            # download das fontes
└── requirements.txt
```
