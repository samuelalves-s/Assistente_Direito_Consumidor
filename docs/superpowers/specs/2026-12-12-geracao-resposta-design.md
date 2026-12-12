# Geração da resposta com citação das fontes

## Por quê
Último passo do RAG: transformar os artigos encontrados numa resposta em linguagem simples. Como o assistente fala de direitos, toda informação precisa dizer de onde veio (lei, artigo e, quando for o caso, parágrafo ou inciso), para a pessoa poder conferir.

## Objetivos
- Responder em linguagem simples, usando só os artigos que a busca trouxe.
- Toda afirmação cita a fonte, descendo até o parágrafo ou inciso quando a informação vem de um deles. Exemplo: "(Art. 43, § 2º, do CDC)".
- O código confere as citações e avisa quando alguma não bate.

## Não objetivos
- Conferir se o artigo realmente diz o que a frase afirma (fica para a etapa de avaliação).
- API e interface: por enquanto o uso é pela linha de comando.

## Anti-objetivos
- Uma citação inventada (artigo que a busca não trouxe, ou parágrafo que não existe no artigo) chegar ao usuário sem aviso.
- Uma resposta que chuta quando os artigos não respondem à pergunta.

## Abordagens consideradas
- **A. Texto livre + conferência por regex** (escolhida). Uma chamada ao LLM e uma resposta natural. O código acha as citações, que seguem um formato fixo exigido no prompt, e confere cada uma.
- **B. Saída estruturada (JSON)**. A conferência é exata, mas o texto fica duro, e uma frase com mais de uma fonte fica difícil de representar.
- **C. Segunda chamada ao LLM para verificar**. É a única opção que confere o sentido da citação, mas dobra o custo e a latência, com a cota já apertada. Pode voltar na avaliação.

## Design
Fluxo: pergunta → `reescrever()` → busca híbrida no Qdrant → 5 primeiros artigos → prompt → Gemini → conferência das citações → saída.

- **Contexto:** os 5 primeiros artigos da híbrida, cada um identificado com a lei e o artigo, com o texto completo (payload `texto`). Mesmo quando o artigo certo vem em 1º, os vizinhos costumam completar a resposta (Art. 18 + prazos do Art. 26).
- **Prompt, com estas regras:**
  - usar só os artigos enviados;
  - cada afirmação termina com a citação no formato fixo `(Art. N[, § Nº | , inciso X][, do CDC | , do Decreto 7.962/2013])`;
  - nunca citar artigo fora da lista;
  - se os artigos não responderem, dizer isso e não chutar;
  - linguagem simples, sem juridiquês.
- **Conferência (código):** extrai as citações com regex. Para cada uma, confere duas coisas: (1) se o artigo está entre os enviados; (2) se o parágrafo ou inciso aparece no texto daquele artigo. Uma resposta sem nenhuma citação também é sinalizada. Problemas viram avisos na saída, e a resposta não é bloqueada.
- **Saída:** a resposta, depois a lista de "Fontes" (artigos enviados) e o aviso "Informativo, não substitui orientação jurídica". A lista e o aviso são montados pelo código, não pelo LLM.
- **Uso:** `python -m busca.resposta "pergunta"`. Com `reserva=True`: no uso real, é melhor responder com o modelo reserva do que não responder.
- **Experimento:** `experiments/resposta.py` roda as 6 perguntas de teste e mostra a resposta e a conferência de cada uma (com `reserva=False`).

## Fica a critério de quem implementar
- O texto exato do prompt e da regex, desde que sigam as regras acima.
- Como separar busca, prompt e conferência em funções, para dar para testar a conferência sem chamar a API.
