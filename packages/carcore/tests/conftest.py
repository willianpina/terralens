"""Fixtures compartilhadas — evita reinjerir o snapshot em cada módulo.

S04 r2: ``sys.modules['pandas']=None`` evita centenas de milhares de
importações falhas do DuckDB sob o hook de asserts do pytest (ARQ-S04-15).
No Windows a ingestão completa ainda é lenta (IBAMA/geom); rode os testes
de campo isolados se a suíte inteira estourar o tempo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Antes de importar DuckDB/carcore.ingest — falha rápida sem pandas.
sys.modules.setdefault("pandas", None)  # type: ignore[assignment]

from carcore.ingest.pipeline import ingerir_snapshot  # noqa: E402

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


@pytest.fixture(scope="session")
def duckdb_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("carcore_duckdb")
    return ingerir_snapshot(SNAPSHOT, out)


@pytest.fixture(scope="session")
def snap_dir() -> Path:
    return SNAPSHOT
