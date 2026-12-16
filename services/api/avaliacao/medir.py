"""Medição manual dos tradutores nas 30 perguntas (decisão W5; FORA da suíte).

Corre as perguntas de `perguntas.json` contra os fornecedores pedidos:
sem argumentos, o Ollama local; ``--maritaca``, os três modelos da
Maritaca AI (chave lançada na área Administrativa, lida da
configuração do servidor — nunca mostrada); ``--grok``, o Grok
(precisa de `XAI_API_KEY`; ~US$5 de crédito chega para muitas
medições). Imprime por modelo os acertos (exato / divergente /
invalido), a latência média e os tokens consumidos. A decisão de
modelo toma-se com esta tabela, não antes.

Uso (a partir da raiz do repositório, PowerShell):

    $env:PYTHONPATH="packages\\carcore;services\\api"
    python services/api/avaliacao/medir.py [--ollama] [--maritaca] [--grok]

Pré-requisitos do Ollama: serviço a correr com o modelo (defeito
`qwen2.5:14b`, configurável em `TERRALENS_OLLAMA_MODELO`). Este script
acede à rede (localhost, Maritaca ou xAI) de propósito; os testes
automáticos, nunca.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from statistics import median
from pathlib import Path

from app.configuracao import ConfiguracaoTradutor
from app.tradutor import (
    MODELOS_MARITACA,
    GrokTradutor,
    MaritacaTradutor,
    OllamaTradutor,
    Tradutor,
    TradutorIndisponivel,
    comparar_traducao,
)


def _percentis(segundos: list[float]) -> tuple[float, float]:
    if not segundos:
        return 0.0, 0.0
    ordenado = sorted(segundos)
    p50 = median(ordenado)
    idx95 = max(0, min(len(ordenado) - 1, int(round(0.95 * (len(ordenado) - 1)))))
    return p50, ordenado[idx95]


def medir(nome: str, tradutor: Tradutor, perguntas: list[dict]) -> Counter:
    contagem: Counter = Counter()
    tempos: list[float] = []
    tokens_entrada = 0
    tokens_saida = 0
    for i, item in enumerate(perguntas, 1):
        inicio = time.perf_counter()
        try:
            bruto = tradutor.traduzir(item["pergunta"])
            classe = comparar_traducao(item["filtro_esperado"], bruto)
        except TradutorIndisponivel as exc:
            classe = "indisponivel"
            print(f"  {i:2d}. {classe}: {exc}")
            contagem[classe] += 1
            continue
        tempos.append(time.perf_counter() - inicio)
        uso = getattr(tradutor, "ultimo_uso", None) or {}
        tokens_entrada += int(uso.get("prompt_tokens") or 0)
        tokens_saida += int(uso.get("completion_tokens") or 0)
        contagem[classe] += 1
        if classe != "exato":
            print(f"  {i:2d}. {classe}: {item['pergunta']}")
            print(f"      esperado: {item['filtro_esperado']}")
            print(f"      obtido:   {bruto}")
    total = sum(contagem.values())
    print(
        f"{nome}: {contagem['exato']}/{total} exatos, "
        f"{contagem['divergente']} divergentes, {contagem['invalido']} inválidos"
    )
    if tempos:
        media = sum(tempos) / len(tempos)
        p50, p95 = _percentis(tempos)
        print(f"  latência média: {media:.2f} s/pergunta")
        print(f"  latência p50: {p50:.2f} s | p95: {p95:.2f} s")
    if tokens_entrada or tokens_saida:
        print(
            f"  tokens: {tokens_entrada} de entrada, {tokens_saida} de saída "
            f"(total {tokens_entrada + tokens_saida})"
        )
    return contagem


def _medir_maritaca(perguntas: list[dict]) -> None:
    chave = ConfiguracaoTradutor().chave_maritaca()
    if not chave:
        print(
            "Maritaca sem chave: defina TERRALENS_MARITACA_API_KEY "
            "ou lance a chave na área Administrativa."
        )
        return
    for modelo in MODELOS_MARITACA:
        medir(
            f"Maritaca {modelo}",
            MaritacaTradutor(modelo=modelo, chave=chave),
            perguntas,
        )


def main() -> int:
    caminho = Path(__file__).resolve().parent / "perguntas.json"
    perguntas = json.loads(caminho.read_text(encoding="utf-8"))["perguntas"]
    args = sys.argv[1:]
    if "--maritaca" in args:
        _medir_maritaca(perguntas)
    if "--grok" in args:
        medir("Grok (xAI)", GrokTradutor(), perguntas)
    if not args or "--ollama" in args:
        medir("Ollama (local)", OllamaTradutor(), perguntas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
