"""T-12 na ingestão: ``imovel_fato.alertas_mapbiomas_validados`` (caminho real)."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from carcore.cli import app
from carcore.db import connect
from carcore.ingest import pipeline

ROOT = Path(__file__).resolve().parents[3]
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"
BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"


def _ingerir_com_mapbiomas(tmp_path: Path) -> Path:
    saida = tmp_path / "duckdb"
    resultado = CliRunner().invoke(
        app,
        [
            "ingest",
            str(SNAP18),
            "--saida",
            str(saida),
            "--mapbiomas",
            str(SNAP_MB),
        ],
    )
    assert resultado.exit_code == 0, resultado.output
    return saida / "carcore-2026-11-18.duckdb"


@pytest.mark.spatial
def test_ingest_mapbiomas_grava_fato_t12_em_imovel_fato(tmp_path: Path) -> None:
    db = _ingerir_com_mapbiomas(tmp_path)
    con = connect(db, read_only=True)
    try:
        n = con.execute(
            "SELECT count(*) FROM imovel_fato "
            "WHERE tipo_fato = 'alertas_mapbiomas_validados'"
        ).fetchone()[0]
        assert n == 7
        valor = con.execute(
            "SELECT valor FROM imovel_fato "
            "WHERE cod_imovel = ? AND tipo_fato = 'alertas_mapbiomas_validados'",
            [BAFA],
        ).fetchone()[0]
        assert valor == "9"
        regra = con.execute(
            "SELECT regra FROM imovel_fato "
            "WHERE cod_imovel = ? AND tipo_fato = 'alertas_mapbiomas_validados'",
            [BAFA],
        ).fetchone()[0]
        assert regra == "R13"
    finally:
        con.close()


@pytest.mark.spatial
def test_mutacao_desliga_materializar_t12_falha(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(pipeline, "materializar_fato_t12", lambda *a, **k: None)
    db = _ingerir_com_mapbiomas(tmp_path)
    con = connect(db, read_only=True)
    try:
        n = con.execute(
            "SELECT count(*) FROM imovel_fato "
            "WHERE tipo_fato = 'alertas_mapbiomas_validados'"
        ).fetchone()[0]
        assert n == 0
    finally:
        con.close()
