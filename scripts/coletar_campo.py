#!/usr/bin/env python3
"""Coleta o recorte de campo (imóvel + vizinhos + áreas protegidas).

Uso (Git Bash / Python 3.12):
  python scripts/coletar_campo.py \\
    --snapshot 2026-11-23 \\
    --codigo DF-5300108-46133B985A88430BBA4A31DAF019F83E \\
    --tolerancia-m 25 --raio-ap-m 2000

Grava apenas em data/snapshots/<id>/campo/. Não altera o SNAPSHOT_ID da API (Sorriso).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "carcore"))

from carcore.campo.coletar import (  # noqa: E402
    RAIO_AP_PADRAO_M,
    TOLERANCIA_PADRAO_M,
    ColetaCampoError,
    coletar_campo,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Coleta snapshot de campo (SICAR + IBRAM)")
    parser.add_argument("--snapshot", required=True, help="AAAA-MM-DD")
    parser.add_argument("--codigo", required=True, help="Código CAR")
    parser.add_argument(
        "--tolerancia-m",
        type=float,
        default=TOLERANCIA_PADRAO_M,
        help="Distância máxima ao perímetro em UTM (padrão 25; confirmar com Arquiteto)",
    )
    parser.add_argument(
        "--raio-ap-m",
        type=float,
        default=RAIO_AP_PADRAO_M,
        help="Raio (m) do envelope para áreas protegidas IBRAM",
    )
    args = parser.parse_args(argv)
    try:
        out = coletar_campo(
            snapshot_id=args.snapshot,
            codigo=args.codigo,
            root=ROOT,
            tolerancia_m=args.tolerancia_m,
            raio_ap_m=args.raio_ap_m,
        )
    except ColetaCampoError as exc:
        print(f"ERRO coleta campo: {exc}", file=sys.stderr)
        return 1
    print(f"OK coleta campo → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
