"""R7: data de corte única para ficha e triagem (R5/R6)."""

from __future__ import annotations

from datetime import date
from typing import Any

# Janela PRODES (R5) — ano do campo `year`.
ANO_PRODES_INICIO = 2020
ANO_PRODES_FIM = 2025

# DETER (R6): view_date a partir desta data.
DATA_CORTE_DETER_PADRAO = date(2024, 1, 1)


def data_corte_deter(usada: date | None = None) -> date:
    """Data de corte DETER exposta na ficha/triagem (R7)."""
    return usada if usada is not None else DATA_CORTE_DETER_PADRAO


def meta_corte(usada: date | None = None) -> dict[str, Any]:
    """Metadados da janela usada — mesmos valores na ficha e na triagem."""
    deter = data_corte_deter(usada)
    return {
        "prodes_ano_inicio": ANO_PRODES_INICIO,
        "prodes_ano_fim": ANO_PRODES_FIM,
        "deter_view_date_min": deter.isoformat(),
        "regra": "R7",
    }
