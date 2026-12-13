#!/usr/bin/env python3
"""Gera app/static/api/openapi-leitura.json a partir do OpenAPI completo da app."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

RAIZ_API = Path(__file__).resolve().parents[1]
RAIZ_REPO = RAIZ_API.parents[1]
sys.path.insert(0, str(RAIZ_API))
sys.path.insert(0, str(RAIZ_REPO / "packages" / "carcore"))

from app.main import create_app
from app.openapi_leitura import filtrar_openapi_leitura

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria",
    RAIZ_REPO / "packages" / "carcore" / "tests" / "banco_sem_geometria.py",
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)


def main() -> None:
    con = _banco.construir_banco()
    try:
        app = create_app(con)
        schema = filtrar_openapi_leitura(app.openapi())
    finally:
        con.close()

    destino = RAIZ_API / "app" / "static" / "api" / "openapi-leitura.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Escrito {destino} ({len(schema.get('paths', {}))} rotas)")


if __name__ == "__main__":
    main()