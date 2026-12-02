"""Proveniência: snapshot_id em registros e fonte_snapshot a partir do manifest."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect


def test_imovel_tem_snapshot_id(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel WHERE snapshot_id = '2026-11-18'"
    ).fetchone()[0]
    assert n == 2897


def test_fonte_snapshot_preenchida_do_manifest(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute("SELECT count(*) FROM fonte_snapshot").fetchone()[0]
    assert n >= 14
    row = con.execute(
        """
        SELECT modo, sha256 FROM fonte_snapshot
        WHERE fonte = 'sorriso_imoveis.geojson'
        """
    ).fetchone()
    assert row is not None
    assert row[0] == "snapshot"
    assert row[1]


def test_imovel_temas_snapshot_id(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel_temas WHERE snapshot_id = '2026-11-18'"
    ).fetchone()[0]
    assert n == 2260
