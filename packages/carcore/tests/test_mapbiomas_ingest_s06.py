"""S06 Fase 1: ingestão MapBiomas Alerta (R13) sem spatial e sem rede."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import pytest

from carcore.ingest.pipeline import carregar_mapbiomas

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-12-02"
CORTE = "2024-01-01"

COLUNAS_ESPERADAS = {
    "alerta_mapbiomas": {
        "alert_code",
        "detected_at",
        "published_at",
        "status_at",
        "area_ha",
        "sources",
        "status_name",
        "deforestation_classes",
        "republished",
        "datum",
        "snapshot_id",
    },
    "alerta_mapbiomas_imovel": {
        "cod_imovel",
        "alert_code",
        "alert_area_in_car_ha",
        "snapshot_id",
    },
    "mapbiomas_cobertura": {
        "cod_municipio_ibge",
        "territory_id",
        "cod_imovel",
        "resposta_api",
        "snapshot_id",
        "data_acesso",
    },
    "mapbiomas_imovel": {
        "cod_imovel",
        "area_ha",
        "snapshot_id",
    },
}


@pytest.fixture(scope="module")
def con_mapbiomas():
    con = duckdb.connect(":memory:")
    stats = carregar_mapbiomas(con, SNAP)
    yield con, stats
    con.close()


def _manifest() -> dict:
    return json.loads((SNAP / "manifest.json").read_bytes().decode("utf-8"))


def test_mapbiomas_total_municipio_e_desde_corte(con_mapbiomas) -> None:
    con, stats = con_mapbiomas
    manifest = _manifest()
    # Fonte do município: 80 publicados no manifest e no ficheiro.
    municipio = json.loads(
        (SNAP / "mapbiomas_alerta_municipio_5107925.json").read_bytes().decode("utf-8")
    )
    assert len(municipio) == 80
    assert manifest["alertas_total_publicados"] == 80
    assert manifest["alertas_desde_corte_r7"] == 10
    assert stats["alertas_municipio"] == 80
    assert stats["alertas_desde_corte"] == 10
    assert stats["codigos_descartados"] == 0
    # União com o ficheiro de referência: 1 alerta real (1039437) só existe
    # lá (cruza BAFA0A74 e um CAR de outro município); por isso a tabela
    # tem 81 linhas, não 80. Diff registado em docs/terralens-s06.md.
    assert stats["alertas"] == 81
    # Origem persistida, por recorte: os 80 códigos do ficheiro do município.
    assert (
        con.execute(
            "SELECT count(*) FROM alerta_mapbiomas_municipio "
            "WHERE cod_municipio_ibge = '5107925' AND snapshot_id = '2026-12-02'"
        ).fetchone()[0]
        == 80
    )
    # O 10 vem de stats (fonte do município), nunca de COUNT na união.


def test_mapbiomas_conferencia_cruzada_8_imoveis(con_mapbiomas) -> None:
    con, _stats = con_mapbiomas
    manifest = _manifest()
    esperado = manifest["alertas_por_imovel_referencia"]
    assert len(esperado) == 8
    for cod, numeros in esperado.items():
        total, desde = con.execute(
            """
            SELECT count(DISTINCT ami.alert_code),
                   count(DISTINCT CASE WHEN am.detected_at >= CAST(? AS DATE)
                                       THEN ami.alert_code END)
            FROM alerta_mapbiomas_imovel ami
            JOIN alerta_mapbiomas am ON am.alert_code = ami.alert_code
            WHERE ami.cod_imovel = ?
            """,
            [CORTE, cod],
        ).fetchone()
        assert (total, desde) == (
            numeros["alertas_total_publicados"],
            numeros["alertas_desde_corte_r7"],
        ), cod


def test_mapbiomas_conferencia_municipio_sozinho_diff_bafa(con_mapbiomas) -> None:
    """Diff real: só o ficheiro do município dá 8 para BAFA, não 9."""
    con, _stats = con_mapbiomas
    municipio = json.loads(
        (SNAP / "mapbiomas_alerta_municipio_5107925.json").read_bytes().decode("utf-8")
    )
    bafa = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
    via_municipio = {
        a["alertCode"]
        for a in municipio
        for c in a.get("crossedRuralProperties") or []
        if c["code"] == bafa
    }
    assert len(via_municipio) == 8
    via_tabela = con.execute(
        "SELECT count(DISTINCT alert_code) FROM alerta_mapbiomas_imovel WHERE cod_imovel = ?",
        [bafa],
    ).fetchone()[0]
    assert via_tabela == 9


def test_mapbiomas_sem_coluna_extra(con_mapbiomas) -> None:
    con, _stats = con_mapbiomas
    for tabela, esperado in COLUNAS_ESPERADAS.items():
        colunas = {
            row[0] for row in con.execute(f"DESCRIBE {tabela}").fetchall()
        }
        assert colunas == esperado, tabela


def test_mapbiomas_alerta_multiplos_imoveis_conta_uma_vez(con_mapbiomas) -> None:
    con, _stats = con_mapbiomas
    # Caso real: o alerta com mais cruzamentos no ficheiro do município.
    municipio = json.loads(
        (SNAP / "mapbiomas_alerta_municipio_5107925.json").read_bytes().decode("utf-8")
    )
    multi = max(municipio, key=lambda a: len(a.get("crossedRuralProperties") or []))
    codigo = multi["alertCode"]
    n_cruz = len(multi["crossedRuralProperties"])
    assert n_cruz > 1
    assert (
        con.execute(
            "SELECT count(*) FROM alerta_mapbiomas WHERE alert_code = ?", [codigo]
        ).fetchone()[0]
        == 1
    )
    assert (
        con.execute(
            "SELECT count(*) FROM alerta_mapbiomas_imovel WHERE alert_code = ?",
            [codigo],
        ).fetchone()[0]
        == n_cruz
    )


def test_mapbiomas_so_publicados_copia_temporaria(tmp_path: Path) -> None:
    """Mecânica: cópia real fora do repo com um status trocado não entra."""
    copia = tmp_path / "2026-12-02"
    shutil.copytree(SNAP, copia)
    alvo = copia / "mapbiomas_alerta_municipio_5107925.json"
    alertas = json.loads(alvo.read_bytes().decode("utf-8"))
    codigo = alertas[0]["alertCode"]
    alertas[0]["statusName"] = "nao_publicado_teste_mecanica"
    alvo.write_bytes(json.dumps(alertas, ensure_ascii=False).encode("utf-8"))
    con = duckdb.connect(":memory:")
    try:
        stats = carregar_mapbiomas(con, copia)
        assert (
            con.execute(
                "SELECT count(*) FROM alerta_mapbiomas WHERE alert_code = ?", [codigo]
            ).fetchone()[0]
            == 0
        )
        assert stats["alertas_municipio"] == 79
    finally:
        con.close()


def test_mapbiomas_desde_corte_so_fonte_municipio_copia(tmp_path: Path) -> None:
    """Correção 2, item 1: o 10 é do município, não da união.

    Cópia temporária fora do repo: no ficheiro de referência, o alerta
    1039437 (só existe lá) passa a ter detectedAt em 2024. A contagem da
    fonte do município tem de continuar 80/10; um COUNT na tabela da
    união daria 11 — é esse o erro que esta correção fecha.
    """
    copia = tmp_path / "2026-12-02"
    shutil.copytree(SNAP, copia)
    alvo = copia / "mapbiomas_alerta_imoveis_referencia.json"
    refs = json.loads(alvo.read_bytes().decode("utf-8"))
    achou = False
    for imovel_ref in refs:
        for alerta in imovel_ref.get("alerts") or []:
            if alerta["alertCode"] == 1039437:
                alerta["detectedAt"] = "2024-06-01"
                achou = True
    assert achou
    alvo.write_bytes(json.dumps(refs, ensure_ascii=False).encode("utf-8"))

    con = duckdb.connect(":memory:")
    try:
        stats = carregar_mapbiomas(con, copia)
        assert stats["alertas_municipio"] == 80
        assert stats["alertas_desde_corte"] == 10
        assert stats["alertas"] == 81
        uniao_desde = con.execute(
            "SELECT count(*) FROM alerta_mapbiomas "
            "WHERE detected_at >= CAST(? AS DATE)",
            [CORTE],
        ).fetchone()[0]
        assert uniao_desde == 11
    finally:
        con.close()


def test_mapbiomas_sem_spatial_conexao_comum(con_mapbiomas) -> None:
    con, stats = con_mapbiomas
    # A fixture usa duckdb.connect puro (sem LOAD spatial) e já carregou.
    # Prova positiva: a extensão spatial NÃO pode estar carregada nesta
    # conexão. `installed` pode ser True (ficheiro presente no PC); o que
    # interessa é `loaded`. Se alguém puser LOAD spatial no carregador,
    # este assert falha também onde a extensão existe (ex.: CI).
    extensoes = {
        str(row[0]): bool(row[1])
        for row in con.execute(
            "SELECT extension_name, loaded FROM duckdb_extensions()"
        ).fetchall()
    }
    assert extensoes.get("spatial") is False, extensoes
    assert stats["alertas"] == 81
    assert (
        con.execute("SELECT count(*) FROM mapbiomas_imovel").fetchone()[0] == 8
    )
    assert (
        con.execute("SELECT count(*) FROM mapbiomas_cobertura").fetchone()[0] == 9
    )
    assert (
        con.execute(
            "SELECT count(*) FROM mapbiomas_cobertura WHERE cod_municipio_ibge = '5107925'"
        ).fetchone()[0]
        == 1
    )
    assert (
        con.execute(
            "SELECT count(*) FROM fonte_snapshot WHERE snapshot_id = '2026-12-02'"
        ).fetchone()[0]
        >= 2
    )
