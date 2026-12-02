"""Medição manual dos tradutores nas 30 perguntas (decisão W5; FORA da suíte).

Corre as perguntas de `perguntas.json` contra o Ollama local e, com
``--grok``, contra o Grok (precisa de `XAI_API_KEY`; ~US$5 de crédito
chega para muitas medições). Imprime a tabela de acertos por modelo:
exato / divergente / invalido. A decisão de modelo toma-se com esta
tabela, não antes.

Uso (a partir da raiz do repositório, PowerShell):

    $env:PYTHONPATH="packages\carcore;services\api"
    python services/api/avaliacao/medir.py [--grok]

Pré-requisitos: Ollama a correr com o modelo (defeito `qwen2.5:14b`,
configurável em `TERRALENS_OLLAMA_MODELO`). Este script acede à rede
(localhost ou xAI) de propósito; os testes automáticos, nunca.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from app.tradutor import (
    GrokTradutor,
    OllamaTradutor,
    Tradutor,
    TradutorIndisponivel,
    comparar_traducao,
)


def medir(nome: str, tradutor: Tradutor, perguntas: list[dict]) -> Counter:
    contagem: Counter = Counter()
    for i, item in enumerate(perguntas, 1):
        try:
            bruto = tradutor.traduzir(item["pergunta"])
            classe = comparar_traducao(item["filtro_esperado"], bruto)
        except TradutorIndisponivel as exc:
            classe = "indisponivel"
            print(f"  {i:2d}. {classe}: {exc}")
            contagem[classe] += 1
            continue
        contagem[classe] += 1
        if classe != "exato":
            print(f"  {i:2d}. {classe}: {item['pergunta']}")
    total = sum(contagem.values())
    print(
        f"{nome}: {contagem['exato']}/{total} exatos, "
        f"{contagem['divergente']} divergentes, {contagem['invalido']} inválidos"
    )
    return contagem


def main() -> int:
    caminho = Path(__file__).resolve().parent / "perguntas.json"
    perguntas = json.loads(caminho.read_text(encoding="utf-8"))["perguntas"]
    medir("Ollama (local)", OllamaTradutor(), perguntas)
    if "--grok" in sys.argv:
        medir("Grok (xAI)", GrokTradutor(), perguntas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
