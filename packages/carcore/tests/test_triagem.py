"""Lote de triagem (d3-2): leitura de `imovel_fato` sem spatial."""

from __future__ import annotations

import duckdb

from carcore.consulta.triagem import lote_triagem
from carcore.util import AVISO_NAO_PARECER

DDL_FATO = """
CREATE TABLE imovel_fato (
  cod_imovel VARCHAR, tipo_fato VARCHAR, valor VARCHAR, unidade VARCHAR,
  fonte VARCHAR, data_fonte VARCHAR, snapshot_ids VARCHAR, regra VARCHAR
)
"""

FONTE = "SICAR/WFS + dados.gov.br/CAR + IBAMA + INPE"


def _con_com_fatos() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(DDL_FATO)
    linhas = [
        ("MT-1", "condicao_wfs", "Aguardando análise", None, "R3"),
        ("MT-1", "prodes_2020_2025_poligonos_intersectantes", "9", "poligono", "R5"),
        ("MT-1", "deter_2024_2026_desmatamento_intersectante", "2", "alerta", "R6"),
        ("MT-1", "app_a_recompor_ha", "0.7294", "ha", "R9"),
        ("MT-1", "alertas_mapbiomas_validados", "9", "alerta", "R13"),
        (
            "MT-1",
            "indicio_outra_versao_car",
            "indício de outra versão do CAR (área no MapBiomas Alerta difere mais de 1% da área do WFS)",
            None,
            "R13",
        ),
        ("MT-2", "condicao_wfs", "Em análise", None, "R3"),
    ]
    for cod, tipo, valor, unidade, regra in linhas:
        con.execute(
            "INSERT INTO imovel_fato VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [cod, tipo, valor, unidade, FONTE, "18/11/2026",
             '["2026-11-18"]', regra],
        )
    return con


def test_lote_faz_pivot_por_imovel():
    lote = lote_triagem(_con_com_fatos())
    assert lote["total"] == 2
    assert lote["avisos"][0] == AVISO_NAO_PARECER
    por_cod = {ln["registro_car"]: ln for ln in lote["linhas"]}
    # Valores distintos por tipo: uma troca de pivot falha aqui.
    assert por_cod["MT-1"]["prodes_2020_2025_poligonos_intersectantes"] == "9"
    assert por_cod["MT-1"]["deter_2024_2026_desmatamento_intersectante"] == "2"
    assert por_cod["MT-1"]["app_a_recompor_ha"] == "0.7294"
    assert por_cod["MT-1"]["alertas_mapbiomas_validados"] == "9"
    assert "indício de outra versão" in por_cod["MT-1"]["indicio_outra_versao_car"]
    assert por_cod["MT-2"]["indicio_outra_versao_car"] == "não informado"
    assert por_cod["MT-1"]["condicao_wfs"] == "Aguardando análise"
    assert por_cod["MT-1"]["fonte"] == FONTE
    assert por_cod["MT-1"]["data_extracao"] == "18/11/2026"


def test_fato_em_falta_e_nao_informado_nunca_ausencia_inventada():
    lote = lote_triagem(_con_com_fatos())
    por_cod = {ln["registro_car"]: ln for ln in lote["linhas"]}
    assert por_cod["MT-2"]["condicao_wfs"] == "Em análise"
    assert por_cod["MT-2"]["prodes_2020_2025_poligonos_intersectantes"] == (
        "não informado"
    )
    assert por_cod["MT-2"]["sobreposicoes_csv"] == "não informado"
    assert por_cod["MT-2"]["alertas_mapbiomas_validados"] == "não informado"


def test_rastreabilidade_traz_regra_e_ordem_de_leitura():
    lote = lote_triagem(_con_com_fatos())
    imovel = {i["cod_imovel"]: i for i in lote["imoveis"]}["MT-1"]
    tipos = [f["tipo_fato"] for f in imovel["fatos"]]
    assert tipos.index("condicao_wfs") < tipos.index(
        "prodes_2020_2025_poligonos_intersectantes"
    )
    prodes = next(
        f for f in imovel["fatos"]
        if f["tipo_fato"] == "prodes_2020_2025_poligonos_intersectantes"
    )
    assert prodes["regra"] == "R5"
    assert prodes["valor"] == "9"


def test_lote_com_codigos_devolve_so_os_pedidos_e_reporta_sem_fatos():
    lote = lote_triagem(_con_com_fatos(), ["MT-2", "MT-9", "MT-2"])
    assert lote["total"] == 1
    assert [ln["registro_car"] for ln in lote["linhas"]] == ["MT-2"]
    assert lote["codigos_pedidos"] == 2
    assert lote["codigos_sem_fatos"] == ["MT-9"]


def test_lote_sem_codigos_nao_traz_campos_do_lote_submetido():
    lote = lote_triagem(_con_com_fatos())
    assert "codigos_pedidos" not in lote
    assert "codigos_sem_fatos" not in lote


def test_sem_tabela_imovel_fato_lote_vazio_honesto():
    con = duckdb.connect(":memory:")
    lote = lote_triagem(con)
    assert lote["total"] == 0
    assert lote["imoveis"] == []
    assert lote["linhas"] == []
    assert any("indisponível neste banco" in a for a in lote["avisos"])


def test_fontes_do_envelope_vem_de_fonte_snapshot():
    con = _con_com_fatos()
    con.execute(
        "CREATE TABLE fonte_snapshot "
        "(snapshot_id VARCHAR, fonte VARCHAR, baixado_em DATE)"
    )
    con.execute(
        "INSERT INTO fonte_snapshot VALUES "
        "('2026-11-18', 'SICAR/WFS', DATE '2026-11-18')"
    )
    lote = lote_triagem(con)
    assert lote["fontes"][0]["nome"] == "SICAR/WFS"
    assert lote["fontes"][0]["versao_do_dado"] == "2026-11-18"
