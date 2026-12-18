"""T-12 na ingestão: ``imovel_fato.alertas_mapbiomas_validados`` (caminho real)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from carcore.cli import app
from carcore.db import connect
from carcore.fatos import r13_mapbiomas as r13
from carcore.ingest import pipeline

ROOT = Path(__file__).resolve().parents[3]
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"
BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"


def _copia_mapbiomas_area_bafa_divergente(tmp_path: Path, area_mb: float = 100.0) -> Path:
    copia = tmp_path / "mapbiomas"
    shutil.copytree(SNAP_MB, copia)
    alvo = copia / "mapbiomas_alerta_imoveis_referencia.json"
    imoveis = json.loads(alvo.read_bytes().decode("utf-8"))
    for item in imoveis:
        if item.get("propertyCode") == BAFA:
            item["areaHa"] = area_mb
    alvo.write_bytes(json.dumps(imoveis, ensure_ascii=False).encode("utf-8"))
    return copia


def _ingerir_com_mapbiomas(
    tmp_path: Path, snap_mb: Path | None = None
) -> Path:
    saida = tmp_path / "duckdb"
    pasta_mb = snap_mb or SNAP_MB
    resultado = CliRunner().invoke(
        app,
        [
            "ingest",
            str(SNAP18),
            "--saida",
            str(saida),
            "--mapbiomas",
            str(pasta_mb),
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
        assert n == 68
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


@pytest.mark.spatial
def test_ingest_grava_indicio_outra_versao_quando_area_diverge(
    tmp_path: Path,
) -> None:
    mb = _copia_mapbiomas_area_bafa_divergente(tmp_path, area_mb=100.0)
    db = _ingerir_com_mapbiomas(tmp_path, snap_mb=mb)
    con = connect(db, read_only=True)
    try:
        texto = con.execute(
            "SELECT valor FROM imovel_fato "
            "WHERE cod_imovel = ? AND tipo_fato = 'indicio_outra_versao_car'",
            [BAFA],
        ).fetchone()[0]
        assert texto == r13.TEXTO_INDICIO_OUTRA_VERSAO_CAR
    finally:
        con.close()


@pytest.mark.spatial
def test_mutacao_desliga_materializar_indicio_falha(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(
        pipeline, "materializar_fato_indicio_outra_versao", lambda *a, **k: None
    )
    mb = _copia_mapbiomas_area_bafa_divergente(tmp_path, area_mb=100.0)
    db = _ingerir_com_mapbiomas(tmp_path, snap_mb=mb)
    con = connect(db, read_only=True)
    try:
        n = con.execute(
            "SELECT count(*) FROM imovel_fato "
            "WHERE tipo_fato = 'indicio_outra_versao_car'"
        ).fetchone()[0]
        assert n == 0
    finally:
        con.close()
