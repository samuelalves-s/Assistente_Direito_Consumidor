"""Baixa as fontes do corpus (leis) e salva o HTML bruto em data/raw/."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

# Este arquivo fica em scripts/, então a raiz do projeto é a pasta "de cima"
RAIZ = Path(__file__).resolve().parent.parent
PASTA_RAW = RAIZ / "data" / "raw"

FONTES = [
    {
        "id": "cdc",
        "nome": "Código de Defesa do Consumidor (Lei 8.078/1990), versão compilada",
        "url": "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm",
    },
    {
        "id": "decreto_7962",
        "nome": "Decreto 7.962/2013 (comércio eletrônico)",
        "url": "https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/decreto/d7962.htm",
    },
]

# O site do Planalto não responde a requisições sem User-Agent de navegador
CABECALHOS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}
TIMEOUT_SEGUNDOS = 30


def baixar(url: str) -> bytes:
    """Baixa a URL e devolve o conteúdo em bytes. Lança exceção se falhar."""
    resposta = requests.get(url, headers=CABECALHOS, timeout=TIMEOUT_SEGUNDOS)
    resposta.raise_for_status()  # erro se o status não for de sucesso (ex.: 404, 500)
    return resposta.content


def main() -> None:
    PASTA_RAW.mkdir(parents=True, exist_ok=True)

    metadados = []
    falhas = []

    for fonte in FONTES:
        print(f"Baixando {fonte['id']}...")
        try:
            conteudo = baixar(fonte["url"])
        except requests.exceptions.RequestException as erro:
            print(f"  Falhou: {type(erro).__name__} - {erro}")
            falhas.append(fonte["id"])
            continue  # pula para a próxima fonte

        arquivo = PASTA_RAW / f"{fonte['id']}.html"
        arquivo.write_bytes(conteudo)
        print(f"  Salvo em {arquivo.relative_to(RAIZ)} ({len(conteudo) / 1024:.0f} KB)")

        metadados.append(
            {
                **fonte,
                "arquivo": arquivo.name,
                "baixado_em": datetime.now(timezone.utc).isoformat(),
                "tamanho_bytes": len(conteudo),
            }
        )

    caminho_metadados = PASTA_RAW / "fontes.json"
    caminho_metadados.write_text(
        json.dumps(metadados, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Metadados salvos em {caminho_metadados.relative_to(RAIZ)}")

    if falhas:
        print(f"Atenção: {len(falhas)} fonte(s) falharam: {', '.join(falhas)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
