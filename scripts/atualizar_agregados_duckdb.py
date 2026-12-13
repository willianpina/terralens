"""Recalcula só `municipio_painel_agregado` no .duckdb (sem re-ingestão municipal)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from carcore.db import connect
from carcore.fatos.agregados_painel_municipio import calcular_agregados_painel

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots" / "2026-11-18"
DB = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "duckdb" / "carcore-2026-11-18.duckdb"
IBGE = "5107925"


def main() -> None:
    ag = calcular_agregados_painel(SNAP, cod_municipio_ibge=IBGE)
    con = connect(DB)
    try:
        con.execute(
            """
            INSERT OR REPLACE INTO municipio_painel_agregado
            (cod_municipio_ibge, snapshot_id, payload)
            VALUES (?, ?, ?)
            """,
            [IBGE, SNAP.name, json.dumps(ag, ensure_ascii=False)],
        )
    finally:
        con.close()
    print("municipio_painel_agregado atualizado:", DB)


if __name__ == "__main__":
    main()