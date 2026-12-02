"""Status e frase de embargo/desmatamento a partir dos fatos do imóvel."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

TEXTOS = Path(__file__).resolve().parents[1] / "textos" / "embargo_desmatamento.yaml"

FATO_EMBARGO = "embargo_sicar_area_ha"
FATO_PRODES = "prodes_2020_2025_poligonos_intersectantes"
FATO_DETER = "deter_2024_2026_desmatamento_intersectante"
_FATOS = (FATO_EMBARGO, FATO_PRODES, FATO_DETER)
_JANELA = re.compile(r"(\d{4})_(\d{4})")


def _modelos(path: Path | None = None) -> dict[str, str]:
    dados = yaml.safe_load((path or TEXTOS).read_text(encoding="utf-8")) or {}
    return {str(k): " ".join(str(v).split()) for k, v in dados.items()}


def _numero(valor: object) -> float | None:
    if valor is None:
        return None
    texto = str(valor).strip().replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def _janela(tipo: str) -> str:
    achado = _JANELA.search(tipo)
    if not achado:
        return ""
    inicio, fim = achado.group(1), achado.group(2)
    return f"{inicio}–{fim[2:]}"


def _por_tipo(fatos: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    saida: dict[str, dict[str, Any]] = {}
    for fato in fatos:
        tipo = str(fato.get("tipo_fato") or "")
        if tipo in _FATOS and tipo not in saida:
            saida[tipo] = fato
    return saida


def leitura_embargo_desmatamento(
    fatos: list[dict[str, Any]] | None,
) -> dict[str, str]:
    """Status e frase. Sem os três fatos (ou com valor vazio), os dois saem vazios."""
    vazio = {"status": "", "frase": ""}
    por_tipo = _por_tipo(list(fatos or []))
    if any(tipo not in por_tipo for tipo in _FATOS):
        return vazio
    numeros = {tipo: _numero(por_tipo[tipo].get("valor")) for tipo in _FATOS}
    if any(n is None for n in numeros.values()):
        return vazio
    janela_prodes = _janela(FATO_PRODES)
    janela_deter = _janela(FATO_DETER)
    if not janela_prodes or not janela_deter:
        return vazio
    modelos = _modelos()
    embargo = float(numeros[FATO_EMBARGO] or 0)
    prodes = float(numeros[FATO_PRODES] or 0)
    deter = float(numeros[FATO_DETER] or 0)
    campos = {
        "janela_prodes": janela_prodes,
        "janela_deter": janela_deter,
        "embargo_ha": f"{embargo:.4f}".replace(".", ",").rstrip("0").rstrip(","),
        "prodes": str(int(prodes)) if prodes == int(prodes) else f"{prodes}",
        "deter": str(int(deter)) if deter == int(deter) else f"{deter}",
    }
    if embargo == 0 and prodes == 0 and deter == 0:
        return {
            "status": modelos["status_sem_registro"],
            "frase": modelos["frase_sem_registro"].format(**campos),
        }
    return {
        "status": modelos["status_com_registro"],
        "frase": modelos["frase_com_registro"].format(**campos),
    }
