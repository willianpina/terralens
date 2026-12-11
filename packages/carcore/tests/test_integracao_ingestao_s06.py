"""S06 correção item 3: integração do caminho de produção (só CI).

Exercita o caminho real: CLI ``ingest --mapbiomas`` -> ``ingerir_snapshot``
com ``mapbiomas_dir`` -> banco criado pelo ``schema.sql`` -> ``consultar``
e ``resumo_municipio`` sobre esse banco. Marcado ``spatial`` porque a
ingestão de produção carrega a extensão spatial do DuckDB; no PC deste
desenvolvimento ela é bloqueada pelo Controle de Aplicativo do Windows,
por isso aqui o teste é coletado e falha por ambiente — a prova é o CI.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from carcore.cli import app
from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro
from carcore.db import connect

ROOT = Path(__file__).resolve().parents[3]
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"


@pytest.mark.spatial
def test_ingestao_producao_com_mapbiomas(tmp_path: Path) -> None:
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
    assert "mapbiomas alertas: 81" in resultado.output

    con = connect(saida / "carcore-2026-11-18.duckdb", read_only=True)
    try:
        tabelas = {
            str(r[0])
            for r in con.execute(
                "SELECT table_name FROM information_schema.tables"
            ).fetchall()
        }
        for tabela in (
            "alerta_mapbiomas",
            "alerta_mapbiomas_imovel",
            "alerta_mapbiomas_municipio",
            "mapbiomas_cobertura",
            "mapbiomas_imovel",
            "app_recompor",
        ):
            assert tabela in tabelas, tabela

        # MapBiomas: união 81 na tabela; fonte do município 80; corte 10.
        municipio = json.loads(
            (SNAP_MB / "mapbiomas_alerta_municipio_5107925.json")
            .read_bytes()
            .decode("utf-8")
        )
        manifest = json.loads(
            (SNAP_MB / "manifest.json").read_bytes().decode("utf-8")
        )
        assert len(municipio) == 80
        assert manifest["alertas_total_publicados"] == 80
        assert manifest["alertas_desde_corte_r7"] == 10
        assert (
            con.execute("SELECT count(*) FROM alerta_mapbiomas").fetchone()[0] == 81
        )
        # 80 e 10 pela fonte do município (origem persistida), não pela união.
        assert (
            con.execute(
                "SELECT count(*) FROM alerta_mapbiomas_municipio "
                "WHERE cod_municipio_ibge = '5107925' "
                "AND snapshot_id = '2026-12-02'"
            ).fetchone()[0]
            == 80
        )
        assert (
            con.execute(
                "SELECT count(*) FROM alerta_mapbiomas_municipio amm "
                "JOIN alerta_mapbiomas am ON am.alert_code = amm.alert_code "
                "WHERE amm.cod_municipio_ibge = '5107925' "
                "AND amm.snapshot_id = '2026-12-02' "
                "AND am.detected_at >= CAST('2024-01-01' AS DATE)"
            ).fetchone()[0]
            == 10
        )

        # Recorte das referências do vídeo sobre o banco real.
        recorte = consultar(
            con,
            Filtro(
                cod_municipio_ibge=["5107925"],
                condicao_grupo="analisado_com_pendencias",
                condicao_alterada_de=date(2026, 1, 1),
                condicao_alterada_ate=date(2026, 12, 31),
            ),
        )
        assert recorte["n_resultados"] == 94
        assert recorte["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
        assert recorte["perfil_modulos_fiscais"]["ate_4"] == 89
        assert recorte["perfil_modulos_fiscais"]["de_4_a_15"] == 3
        assert recorte["perfil_modulos_fiscais"]["acima_de_15"] == 2

        alerta = consultar(
            con,
            Filtro(
                cod_municipio_ibge=["5107925"],
                tem_alerta_mapbiomas_desde=date(2024, 1, 1),
            ),
        )
        assert alerta["n_resultados"] == 11

        resumo = resumo_municipio(con, "5107925")
        assert resumo["wfs_imoveis"] == 2897
        assert resumo["temas_codigos"] == 2260
        assert resumo["sobreposicao_origem"]["TERRAS DA UNIÃO"] == 484
        assert resumo["sobreposicao_origem"]["ASSENTAMENTOS"] == 279
        assert resumo["sobreposicao_origem"]["UNIDADE DE CONSERVAÇÃO"] == 17
        assert resumo["sobreposicao_origem"]["ÁREAS EMBARGADAS SOBREPOSIÇÃO"] == 3
        assert resumo["tem_app_a_recompor"] == 369
        assert resumo["contexto_2026"]["total"] == 525
        # Resumo MapBiomas: 80 da fonte do município; 69 município ∩ WFS.
        assert resumo["mapbiomas"]["alertas_municipio_total"] == 80
        assert resumo["mapbiomas"]["alertas_cruzados_imoveis"] == 69
    finally:
        con.close()
