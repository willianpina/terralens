"""Conexões DuckDB com spatial e geometry_always_xy."""

from __future__ import annotations

from pathlib import Path

import duckdb

# Versão fixa no pyproject; extensão spatial instalada no build/CI (não em runtime).
DUCKDB_VERSION_ESPERADA = "1.5.0"


def connect(path: str | Path | None = None, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Abre DuckDB, carrega spatial (só LOAD) e força geometry_always_xy + UTC."""
    database = str(path) if path is not None else ":memory:"
    con = duckdb.connect(database, read_only=read_only)
    try:
        con.execute("LOAD spatial;")
    except Exception as exc:
        raise RuntimeError(
            "Extensão spatial do DuckDB não encontrada. "
            "Rode no setup/CI: INSTALL spatial (HTTPS) ou use a imagem Docker."
        ) from exc
    con.execute("SET geometry_always_xy = true;")
    con.execute("SET TimeZone = 'UTC';")
    return con


def install_spatial() -> None:
    """Só para build/CI/Dockerfile — nunca no caminho quente da API."""
    con = duckdb.connect()
    con.execute("INSTALL spatial;")
    con.execute("LOAD spatial;")
    con.close()


def assert_duckdb_version() -> str:
    ver = duckdb.__version__
    if ver != DUCKDB_VERSION_ESPERADA:
        raise RuntimeError(
            f"DuckDB {ver} ≠ {DUCKDB_VERSION_ESPERADA} (versão fixa do projeto)"
        )
    return ver
