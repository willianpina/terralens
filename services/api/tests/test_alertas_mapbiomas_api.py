"""GET /v1/imoveis/{cod}/alertas-mapbiomas — R13 honesto (alertas_do_imovel)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import duckdb
import pytest
from carcore.fatos import r13_mapbiomas as r13
from carcore.ingest.pipeline import carregar_mapbiomas
from fastapi.testclient import TestClient

from app.main import create_app

ROOT = Path(__file__).resolve().parents[3]
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
BAFA_MINUSC = BAFA.lower()


def _area_bafa_wfs() -> float:
    geo = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes())
    return float(
        next(
            f["properties"]["area"]
            for f in geo["features"]
            if f["properties"]["cod_imovel"] == BAFA
        )
    )


def _con_r13() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    carregar_mapbiomas(con, SNAP_MB)
    con.execute(
        "CREATE TABLE imovel "
        "(cod_imovel VARCHAR, cod_municipio_ibge VARCHAR, area_ha DOUBLE)"
    )
    con.execute(
        "INSERT INTO imovel VALUES (?, ?, ?)",
        [BAFA, "5107925", _area_bafa_wfs()],
    )
    return con


@pytest.fixture(scope="module")
def cliente_r13():
    con = _con_r13()
    with TestClient(create_app(con)) as c:
        yield c, con
    con.close()


def test_alertas_mapbiomas_sem_indicio_com_areas_reais(cliente_r13) -> None:
    cliente, _con = cliente_r13
    r = cliente.get(f"/v1/imoveis/{BAFA}/alertas-mapbiomas")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["estado"] == "com_alertas"
    assert corpo["quantidade"] == 9
    assert "indicio_outra_versao_car" not in corpo


def test_alertas_mapbiomas_codigo_minusculo_normalizado(cliente_r13) -> None:
    cliente, _con = cliente_r13
    r = cliente.get(f"/v1/imoveis/{BAFA_MINUSC}/alertas-mapbiomas")
    assert r.status_code == 200, r.text
    assert r.json()["cod_imovel"] == BAFA


def test_alertas_mapbiomas_indicio_quando_area_diverge(cliente_r13) -> None:
    cliente, con = cliente_r13
    area_real = _area_bafa_wfs()
    try:
        con.execute("UPDATE imovel SET area_ha = 1000.0 WHERE cod_imovel = ?", [BAFA])
        r = cliente.get(f"/v1/imoveis/{BAFA}/alertas-mapbiomas")
        assert r.status_code == 200, r.text
        assert r.json()["indicio_outra_versao_car"] == r13.TEXTO_INDICIO_OUTRA_VERSAO_CAR
    finally:
        con.execute(
            "UPDATE imovel SET area_ha = ? WHERE cod_imovel = ?",
            [area_real, BAFA],
        )


def test_alertas_mapbiomas_mutacao_desliga_comparacao_area(monkeypatch) -> None:
    """Prova: sem ``areas_imovel_divergem_mais_1pct`` o indício some na API."""
    con = _con_r13()
    con.execute("UPDATE imovel SET area_ha = 1000.0 WHERE cod_imovel = ?", [BAFA])
    monkeypatch.setattr(r13, "areas_imovel_divergem_mais_1pct", lambda _w, _m: False)
    with TestClient(create_app(con)) as cliente:
        r = cliente.get(f"/v1/imoveis/{BAFA}/alertas-mapbiomas")
    con.close()
    assert r.status_code == 200
    assert "indicio_outra_versao_car" not in r.json()


def test_alertas_mapbiomas_concorrente_sem_503(cliente_r13) -> None:
    cliente, con = cliente_r13
    area_real = _area_bafa_wfs()
    try:
        con.execute("UPDATE imovel SET area_ha = 1000.0 WHERE cod_imovel = ?", [BAFA])
        caminhos = [
            f"/v1/imoveis/{BAFA}/alertas-mapbiomas",
            f"/v1/imoveis/{BAFA_MINUSC}/alertas-mapbiomas",
        ]

        def _um(i: int) -> tuple[int, int]:
            p = caminhos[i % len(caminhos)]
            return i, cliente.get(p).status_code

        with ThreadPoolExecutor(max_workers=16) as pool:
            futs = [pool.submit(_um, i) for i in range(48)]
            codigos = [f.result() for f in as_completed(futs)]
        assert all(status == 200 for _, status in codigos), codigos
    finally:
        con.execute(
            "UPDATE imovel SET area_ha = ? WHERE cod_imovel = ?",
            [area_real, BAFA],
        )


def test_alertas_mapbiomas_sem_tabelas_503() -> None:
    con = duckdb.connect(":memory:")
    with TestClient(create_app(con)) as c:
        r = c.get(f"/v1/imoveis/{BAFA}/alertas-mapbiomas")
    con.close()
    assert r.status_code == 503
    assert "materializado" in r.json()["detail"]


def test_alertas_mapbiomas_codigo_invalido_422(cliente_r13) -> None:
    cliente, _con = cliente_r13
    r = cliente.get("/v1/imoveis/codigo-invalido/alertas-mapbiomas")
    assert r.status_code == 422
