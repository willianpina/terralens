"""Utilitários compartilhados."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")
AVISO_NAO_PARECER = (
    "Leitura das bases públicas. Não é parecer nem decisão do órgão ambiental."
)


def normalizar_rotulo(texto: str | None) -> str | None:
    """R2: maiúsculas e espaços simples."""
    if texto is None:
        return None
    t = str(texto).strip().upper()
    if not t:
        return None
    return re.sub(r"\s+", " ", t)


def parse_ts_utc(valor: str | None) -> datetime | None:
    if not valor:
        return None
    v = valor.strip()
    if not v:
        return None
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt


def parse_ts_brt(valor: str | None) -> datetime | None:
    if not valor:
        return None
    v = valor.strip()
    if not v:
        return None
    # Temas: "2025-09-08 10:29:04.163"
    for fmt in (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(v, fmt).replace(tzinfo=BRT)
        except ValueError:
            continue
    return None


def format_brt(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(BRT).strftime("%d/%m/%Y %H:%M")


def campo_ausente(valor: Any) -> str | Any:
    """R11: vazio → 'não informado'; ilegível → 'não informado na fonte'."""
    if valor is None:
        return "não informado"
    if isinstance(valor, str):
        t = valor.strip()
        if not t:
            return "não informado"
        if t.startswith("[Ljava.lang.String;@"):
            return "não informado na fonte"
    return valor
