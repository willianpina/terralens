"""Sobe a API com o banco de teste (sem geometria) para Playwright local."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[1]
CARCORE_TESTS = REPO_ROOT / "packages" / "carcore" / "tests" / "banco_sem_geometria.py"

sys.path.insert(0, str(REPO_ROOT / "packages" / "carcore"))
sys.path.insert(0, str(API_ROOT))

_spec = importlib.util.spec_from_file_location("banco_sem_geometria", CARCORE_TESTS)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)

from app.main import create_app  # noqa: E402

import uvicorn  # noqa: E402

HOST = "127.0.0.1"
PORT = 18765


def main() -> None:
    con = _banco.construir_banco()
    app = create_app(con)
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
