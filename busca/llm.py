"""Chamada ao Gemini (Google AI Studio), com modelo reserva.

Tenta os modelos na ordem de MODELOS. Se um deles estiver sobrecarregado
(erro 503 ou 504, costuma passar em segundos), espera e tenta de novo o mesmo modelo
algumas vezes. Só passa para o próximo se o 503 continuar ou se a cota acabar
(erro 429, que não passa esperando alguns segundos).
Às vezes o Gemini simplesmente não responde: sem limite de tempo, a chamada
ficava presa para sempre. Por isso cada chamada tem um timeout, e estourar o
tempo é tratado como o 503 (tenta de novo; se continuar, passa para o próximo).
Qualquer outro erro (chave errada, nome de modelo errado...) é levantado na
hora, porque trocar de modelo não resolveria.

Nos experimentos, use reserva=False: modelos diferentes reescrevem de jeitos
diferentes, e misturar modelos numa mesma tabela estraga a comparação. É
melhor o experimento falhar e rodar de novo depois.
"""

import os
import sys
import time
from functools import cache
from pathlib import Path

import httpx2  # é o cliente HTTP que o google-genai usa: o timeout vem dele

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

# Em ordem de preferência. Confira os nomes exatos com client.models.list()
# Os mais antigos ficam no fim: costumam ter menos demanda quando os novos lotam
MODELOS = [
    "gemini-3.5-flash-lite",  # principal
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    # gemini-2.5-flash aparece no models.list(), mas dá 404 para contas novas
]

# Erros em que vale tentar o próximo modelo (o problema é do modelo, não da chamada)
TROCAR_MODELO = {
    429: "sem cota",  # RESOURCE_EXHAUSTED: limite por minuto/dia ou cota gratuita
    503: "sobrecarregado",  # UNAVAILABLE: alta demanda, costuma ser temporário
    504: "demorou demais",  # DEADLINE_EXCEEDED: o próprio Gemini desistiu; também é temporário
}

# Modelo que respondeu a última chamada (None antes da primeira).
# Leia como llm.modelo_ativo, não com "from busca.llm import modelo_ativo":
# o import copia o valor da hora do import e não vê as atualizações.
modelo_ativo: str | None = None


# Erros passageiros: vale esperar e tentar de novo o mesmo modelo antes de trocar
PASSAGEIROS = {503, 504}

# Tempo máximo esperando a resposta de uma chamada (as normais levam poucos segundos)
TIMEOUT_SEGUNDOS = 60


class SemResposta(Exception):
    """O modelo estourou o timeout em todas as tentativas."""


@cache
def cliente() -> genai.Client:
    """Cria o client uma vez só (e só quando for usado, não no import)."""
    return genai.Client(
        api_key=os.getenv("STUDIO_API_KEY"),
        http_options=types.HttpOptions(timeout=TIMEOUT_SEGUNDOS * 1000),  # em milissegundos
    )


# Quantas vezes repetir o mesmo modelo quando ele dá 503 ou timeout, e quanto esperar
# antes de cada nova tentativa (dobra a cada vez: 2s, 4s, 8s)
TENTATIVAS_503 = 3
ESPERA_INICIAL = 2.0


def _chamar(modelo: str, prompt: str, config: types.GenerateContentConfig) -> str:
    """Chama um modelo, repetindo com espera crescente enquanto ele der 503 ou timeout."""
    espera = ESPERA_INICIAL
    for tentativa in range(TENTATIVAS_503 + 1):
        ultima = tentativa == TENTATIVAS_503
        try:
            resposta = cliente().models.generate_content(
                model=modelo, contents=prompt, config=config
            )
            return resposta.text.strip()
        except errors.APIError as erro:
            if erro.code not in PASSAGEIROS or ultima:
                raise
            motivo = f"{TROCAR_MODELO[erro.code]} ({erro.code})"
        except httpx2.TimeoutException as erro:
            if ultima:
                raise SemResposta(
                    f"{modelo} não respondeu em {TIMEOUT_SEGUNDOS}s "
                    f"({TENTATIVAS_503 + 1} tentativas)"
                ) from erro
            motivo = f"sem resposta em {TIMEOUT_SEGUNDOS}s"
        print(f"[llm] {modelo} {motivo}, nova tentativa em {espera:.0f}s", file=sys.stderr)
        time.sleep(espera)
        espera *= 2
    raise AssertionError("inalcançável")


def gerar(
    prompt: str,
    instrucoes: str = "",
    temperatura: float = 0.0,
    reserva: bool = True,
    etapa: str = "resposta",
    modelo: str | None = None,
) -> str:
    """Manda o prompt para o primeiro modelo disponível e devolve o texto da resposta.

    temperatura=0 deixa a resposta o mais repetível possível: rodar o mesmo
    experimento duas vezes deve dar o mesmo resultado.
    reserva=False usa só o modelo principal (MODELOS[0]) e levanta o erro se
    ele não responder, em vez de passar para outro modelo.
    etapa: nome do passo que aparece no log ("[llm] reescrita: <modelo>").
    modelo: usa só esse modelo (escolhido pelo usuário) e levanta o erro se
    ele não responder, sem passar para outro.
    """
    if modelo is not None and modelo not in MODELOS:
        raise ValueError(f"Modelo desconhecido: {modelo}. Opções: {', '.join(MODELOS)}")
    if modelo is not None:
        reserva = False

    config = types.GenerateContentConfig(
        system_instruction=instrucoes or None,
        temperature=temperatura,
    )

    global modelo_ativo

    if modelo is not None:
        modelos = [modelo]
    else:
        modelos = MODELOS if reserva else MODELOS[:1]
    for modelo in modelos:
        try:
            texto = _chamar(modelo, prompt, config)
            modelo_ativo = modelo
            print(f"[llm] {etapa}: {modelo}", file=sys.stderr)
            return texto
        except errors.APIError as erro:
            if erro.code not in TROCAR_MODELO or not reserva:
                raise
            # Avisa no terminal, para saber que o resultado veio do modelo reserva
            motivo = TROCAR_MODELO[erro.code]
            print(f"[llm] {modelo} {motivo} ({erro.code}), tentando o próximo", file=sys.stderr)
        except SemResposta as erro:
            if not reserva:
                raise
            print(f"[llm] {erro}, tentando o próximo", file=sys.stderr)

    raise RuntimeError(f"Nenhum modelo disponível agora: {', '.join(modelos)}")
