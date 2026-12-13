"""Coerência entre cartões do painel e `imovel_fato` (S20, ingestão espacial)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from carcore.cli import app
from carcore.db import connect
from carcore.fatos.agregados_painel_municipio import somar_fatos_imovel_coerencia

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-11-18"
COD_SORRISO = "5107925"


@pytest.mark.spatial
def test_ibama_vigentes_com_poligono_iguala_soma_imovel_fato(tmp_path: Path) -> None:
    """Contagem geométrica IBAMA no cartão = imóveis com fato não vazio."""
    if not SNAP.is_dir():
        pytest.skip("snapshot de teste ausente")
    saida = tmp_path / "duckdb"
    resultado = CliRunner().invoke(
        app,
        ["ingest", str(SNAP), "--saida", str(saida)],
    )
    assert resultado.exit_code == 0, resultado.output

    db = saida / "carcore-2026-11-18.duckdb"
    con = connect(db, read_only=True)
    try:
        bruto = con.execute(
            "SELECT payload FROM municipio_painel_agregado "
            "WHERE cod_municipio_ibge = ?",
            [COD_SORRISO],
        ).fetchone()[0]
        painel = json.loads(str(bruto))
        soma = somar_fatos_imovel_coerencia(con, cod_municipio_ibge=COD_SORRISO)
        assert painel["ibama"]["vigentes_com_poligono"] == soma["imoveis_com_ibama_geom"]
    finally:
        con.close()