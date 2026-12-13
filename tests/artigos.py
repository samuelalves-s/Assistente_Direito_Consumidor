"""Artigos de exemplo para os testes, no mesmo formato do payload do Qdrant.

Os textos são trechos dos artigos reais, com os jeitos diferentes de escrever
o ordinal que aparecem no HTML do Planalto (§ 1°, § 1º, § 5.).
"""


def artigo(lei: str, numero: str, *linhas: str) -> dict:
    return {
        "id": f"{lei}-art-{numero}",
        "lei": lei,
        "artigo": numero,
        "texto": "\n".join(linhas),
    }


ART43 = artigo(
    "cdc", "43",
    "Art. 43. O consumidor [...] terá acesso às informações existentes em cadastros.",
    "§ 1° Os cadastros e dados de consumidores devem ser objetivos, claros, verdadeiros.",
    "§ 2° A abertura de cadastro, ficha, registro e dados pessoais e de consumo deverá ser comunicada por escrito ao consumidor, quando não solicitada por ele.",
)

ART104B = artigo(
    "cdc", "104-B",
    "Art. 104-B. Se não houver êxito na conciliação [...]",
    "§ 1º Serão considerados no processo por superendividamento [...]",
    "§ 5. O plano judicial compulsório [...]",
)

ART18 = artigo(
    "cdc", "18",
    "Art. 18. Os fornecedores de produtos de consumo duráveis ou não duráveis respondem solidariamente pelos vícios de qualidade [...]",
    "§ 1° Não sendo o vício sanado no prazo máximo de trinta dias, pode o consumidor exigir, alternativamente e à sua escolha:",
    "I - a substituição do produto por outro da mesma espécie, em perfeitas condições de uso;",
    "II - a restituição imediata da quantia paga, monetariamente atualizada [...]",
)

# Texto real: incisos I e II no caput; o § 2º tem I e III (o II foi vetado)
ART26 = artigo(
    "cdc", "26",
    "Art. 26. O direito de reclamar pelos vícios aparentes ou de fácil constatação caduca em:",
    "I - trinta dias, tratando-se de fornecimento de serviço e de produtos não duráveis;",
    "II - noventa dias, tratando-se de fornecimento de serviço e de produtos duráveis.",
    "§ 1° Inicia-se a contagem do prazo decadencial a partir da entrega efetiva do produto [...]",
    "§ 2° Obstam a decadência:",
    "I - a reclamação comprovadamente formulada pelo consumidor perante o fornecedor [...]",
    "III - a instauração de inquérito civil, até seu encerramento.",
    "§ 3° Tratando-se de vício oculto, o prazo decadencial inicia-se no momento em que ficar evidenciado o defeito.",
)

# Texto real: o inciso II aparece como "I I -" no HTML do Planalto
DEC4 = artigo(
    "decreto_7962", "4",
    "Art. 4º Para garantir o atendimento facilitado ao consumidor no comércio eletrônico, o fornecedor deverá:",
    "I - apresentar sumário do contrato antes da contratação [...]",
    "I I - fornecer ferramentas eficazes ao consumidor para identificação e correção imediata de erros [...]",
    "III - confirmar imediatamente o recebimento da aceitação da oferta;",
    "Parágrafo único. A manifestação do fornecedor às demandas previstas no inciso V do caput será encaminhada em até cinco dias ao consumidor.",
)

DEC5 = artigo(
    "decreto_7962", "5",
    "Art. 5º O fornecedor deve informar, de forma clara e ostensiva, os meios adequados e eficazes para o exercício do direito de arrependimento pelo consumidor.",
    "§ 3º O exercício do direito de arrependimento será comunicado imediatamente pelo fornecedor à instituição financeira [...], para que:",
    "I - a transação não seja lançada na fatura do consumidor; ou",
)

ART49 = artigo(
    "cdc", "49",
    "Art. 49. O consumidor pode desistir do contrato, no prazo de 7 dias [...]",
    "Parágrafo único. Se o consumidor exercitar o direito de arrependimento [...]",
)
