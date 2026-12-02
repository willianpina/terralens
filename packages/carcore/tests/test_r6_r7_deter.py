"""R6+R7: DETER DESMATAMENTO* desde 01/01/2024; mesma data de corte."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from carcore.fatos.r6_deter import contar_alertas_por_imovel
from carcore.fatos.r7_corte import DATA_CORTE_DETER_PADRAO, meta_corte

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def _ref_triagem() -> dict[str, int]:
    with (SNAPSHOT / "triagem-publica.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return {
        r["registro_car"]: int(r["deter_2024_2026_desmatamento_intersectante"])
        for r in rows
    }


def test_data_corte_padrao_exposta() -> None:
    m = meta_corte()
    assert m["deter_view_date_min"] == "2024-01-01"
    assert DATA_CORTE_DETER_PADRAO == date(2024, 1, 1)
    # Mesma meta se a ficha e a triagem pedirem o padrão.
    assert meta_corte() == meta_corte(None)


def test_contagem_deter_bate_triagem() -> None:
    ref = _ref_triagem()
    obtido = contar_alertas_por_imovel(SNAPSHOT, list(ref))
    diff = {
        cod: {"esperado": ref[cod], "obtido": obtido.get(cod)}
        for cod in ref
        if obtido.get(cod) != ref[cod]
    }
    assert not diff, (
        "Diff R6 DETER (snapshot 18/11 × triagem-publica.csv):\n"
        f"  data_corte={meta_corte()['deter_view_date_min']}\n"
        f"  detalhes={diff}"
    )
