"""Validação e normalização do código do CAR."""

from __future__ import annotations

import re

# ASCII estrito: \d do Unicode não entra (I3).
CAR_RE = re.compile(r"^[A-Z]{2}-[0-9]{7}-[0-9A-F]{32}$", re.ASCII)
CAR_COMPACTO_RE = re.compile(r"^([A-Z]{2})([0-9]{7})([0-9A-F]{32})$", re.ASCII)
MAX_LEN = 64


def normalizar_codigo(valor: str) -> str:
    """Remove qualquer whitespace, maiúsculas; aceita com ou sem hífen."""
    if valor is None:
        return ""
    if len(valor) > MAX_LEN:
        return valor[: MAX_LEN + 1]  # força falha na validação
    bruto = re.sub(r"\s+", "", str(valor), flags=re.UNICODE).upper()
    if CAR_RE.fullmatch(bruto):
        return bruto
    compacto = CAR_COMPACTO_RE.fullmatch(bruto)
    if compacto:
        return f"{compacto.group(1)}-{compacto.group(2)}-{compacto.group(3)}"
    return bruto


def validar_codigo(valor: str) -> str:
    """Normaliza e valida. Levanta ValueError se inválido."""
    if valor is not None and len(str(valor)) > MAX_LEN:
        raise ValueError(
            "Código do CAR inválido. Use o formato UF-0000000- seguido de 32 caracteres."
        )
    norm = normalizar_codigo(valor)
    if not CAR_RE.fullmatch(norm):
        raise ValueError(
            "Código do CAR inválido. Use o formato UF-0000000- seguido de 32 caracteres."
        )
    return norm
