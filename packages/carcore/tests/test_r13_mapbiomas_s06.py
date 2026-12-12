"""S06 Fase 2: R13 como funções puras sobre o snapshot congelado."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pytest

from carcore.fatos import r13_mapbiomas as r13
from carcore.ingest.pipeline import carregar_mapbiomas

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-12-02"
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"
SEM_ALERTA = "MT-5107925-B42AC82FA038429784D951181704FC1A"
DF = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"
# Código real que cruza um alerta do snapshot, de outro município (5108501).
OUTRO_MUN = "MT-5108501-73F9169A5E424D8CBA287E4E3868A788"

TEXTO_R13 = (
    'Só `statusName = "published"`. Na ficha, lista por alerta '
    "(`alertCode`, `detectedAt`, `publishedAt`, `alertAreaInCar`, `sources`); "
    "a frase do produtor diz a **quantidade**, sem somar áreas. "
    "**Nunca somar nem deduplicar contra PRODES/DETER** (R12). "
    "Em totais, cada `alertCode` conta uma vez sobre a união dos imóveis. "
    "Data de corte (R7) sobre `detectedAt`. "
    "Se a área do imóvel no Alerta diferir mais de 1% da área do WFS, "
    "mostrar o indício de outra versão do CAR. "
    'Sem alerta: "nenhum alerta validado do MapBiomas Alerta para este CAR '
    'até dd/mm/aaaa" (nunca "sem desmatamento"). '
    'Código ausente: "não encontrado no MapBiomas Alerta". '
    "Should na sprint-02, com fallback na Fatia B da sprint-05"
)


def _area_wfs_geojson(cod_imovel: str) -> float | None:
    geo = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes())
    for feat in geo["features"]:
        if feat["properties"]["cod_imovel"] == cod_imovel:
            return float(feat["properties"]["area"])
    return None


@pytest.fixture(scope="module")
def con_r13():
    con = duckdb.connect(":memory:")
    carregar_mapbiomas(con, SNAP)
    con.execute(
        "CREATE TABLE imovel "
        "(cod_imovel VARCHAR, cod_municipio_ibge VARCHAR, area_ha DOUBLE)"
    )
    # Município do WFS (nunca o prefixo): Sorriso para os de MT de referência
    # e o DF; OUTRO_MUN fica com o município real 5108501, fora da cobertura.
    # area_ha vem do WFS real (snapshot 2026-11-18), não inventada.
    for cod, mun in [
        (BAFA, "5107925"),
        (CB, "5107925"),
        (SEM_ALERTA, "5107925"),
        (DF, "5300108"),
        (OUTRO_MUN, "5108501"),
    ]:
        area = _area_wfs_geojson(cod) if mun == "5107925" else None
        con.execute("INSERT INTO imovel VALUES (?, ?, ?)", [cod, mun, area])
    yield con
    con.close()


def test_r13_documento_literal() -> None:
    texto = (ROOT / "docs" / "regra-r13.md").read_text(encoding="utf-8")
    assert TEXTO_R13 in " ".join(texto.split()).replace("  ", " ") or TEXTO_R13 in texto


def test_areas_divergem_mais_1pct_funcao_pura() -> None:
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, 100.5)
    assert r13.areas_imovel_divergem_mais_1pct(100.0, 102.0)
    assert not r13.areas_imovel_divergem_mais_1pct(None, 100.0)
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, None)


def test_areas_borda_exata_1pct_nao_dispara_indicio() -> None:
    """Prova de mutação: trocar ``>`` por ``>=`` ou ``101`` por ``101.0`` falha aqui."""
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, 101.0)
    assert r13.areas_imovel_divergem_mais_1pct(100.0, 101.01)


def test_areas_denominador_sempre_wfs_ha() -> None:
    """Mutação que troca o denominador para MapBiomas falha neste par assimétrico."""
    limiar = r13.LIMIAR_AREA_REL_R13
    assert abs(100.0 - 99.0) / 100.0 <= limiar
    assert abs(100.0 - 99.0) / 99.0 > limiar
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, 99.0)


def test_areas_zero_ou_negativa_nunca_disparam() -> None:
    """Prova de mutação: remover ``area <= 0`` fala aqui."""
    assert not r13.areas_imovel_divergem_mais_1pct(0.0, 100.0)
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, 0.0)
    assert not r13.areas_imovel_divergem_mais_1pct(-10.0, 100.0)
    assert not r13.areas_imovel_divergem_mais_1pct(100.0, -5.0)


def test_r13_bafa_areas_reais_sem_indicio(con_r13) -> None:
    """Snapshot real: área WFS × areaHa MapBiomas no BAFA < 1%.

    Prova de mutação (2026-12-11): ``LIMIAR_AREA_REL_R13 = 0.0001`` faz
    este teste falhar (indício aparece com áreas reais).
    """
    assert r13.indicio_outra_versao_car(con_r13, BAFA) is None
    r = r13.alertas_do_imovel(con_r13, BAFA)
    assert "indicio_outra_versao_car" not in r


def test_r13_indicio_quando_area_wfs_diverge_mais_1pct(con_r13) -> None:
    """Mutação lógica: WFS artificialmente baixa; MapBiomas segue o snapshot."""
    area_real = _area_wfs_geojson(BAFA)
    try:
        con_r13.execute(
            "UPDATE imovel SET area_ha = 1000.0 WHERE cod_imovel = ?", [BAFA]
        )
        texto = r13.indicio_outra_versao_car(con_r13, BAFA)
        assert texto == r13.TEXTO_INDICIO_OUTRA_VERSAO_CAR
        r = r13.alertas_do_imovel(con_r13, BAFA)
        assert r["indicio_outra_versao_car"] == texto
    finally:
        con_r13.execute(
            "UPDATE imovel SET area_ha = ? WHERE cod_imovel = ?",
            [area_real, BAFA],
        )


def test_r13_sem_indicio_sem_area_wfs(con_r13) -> None:
    area_cb = _area_wfs_geojson(CB)
    try:
        con_r13.execute("UPDATE imovel SET area_ha = NULL WHERE cod_imovel = ?", [CB])
        assert r13.indicio_outra_versao_car(con_r13, CB) is None
    finally:
        con_r13.execute(
            "UPDATE imovel SET area_ha = ? WHERE cod_imovel = ?",
            [area_cb, CB],
        )


def test_materializar_fato_indicio_mutacao_limiar_area(con_r13) -> None:
    """Prova: ``LIMIAR_AREA_REL_R13`` muito baixo materializa indício no BAFA real."""
    area_real = _area_wfs_geojson(BAFA)
    limiar = r13.LIMIAR_AREA_REL_R13
    try:
        r13.LIMIAR_AREA_REL_R13 = 0.0001
        fato = r13.materializar_fato_indicio_outra_versao(
            con_r13, BAFA, snapshot_id="2026-11-18", mapbiomas_snapshot_id="2026-12-02"
        )
        assert fato is not None
        assert fato["tipo_fato"] == "indicio_outra_versao_car"
    finally:
        r13.LIMIAR_AREA_REL_R13 = limiar
        con_r13.execute(
            "UPDATE imovel SET area_ha = ? WHERE cod_imovel = ?",
            [area_real, BAFA],
        )


def test_materializar_fato_t12_bafa(con_r13) -> None:
    fato = r13.materializar_fato_t12(
        con_r13, BAFA, snapshot_id="2026-11-18", mapbiomas_snapshot_id="2026-12-02"
    )
    assert fato is not None
    assert fato["tipo_fato"] == "alertas_mapbiomas_validados"
    assert fato["valor"] == "9"
    assert fato["regra"] == "R13"
    assert "CC BY 4.0" in fato["fonte"]
    assert "02/12/2026" in fato["data_fonte"]


def test_materializar_fato_t12_sem_alertas_coberto(con_r13) -> None:
    fato = r13.materializar_fato_t12(
        con_r13, SEM_ALERTA, snapshot_id="2026-11-18", mapbiomas_snapshot_id="2026-12-02"
    )
    assert fato is not None
    assert fato["valor"] == "0"


def test_r13_bafa_9_e_1_desde_corte(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, BAFA)
    assert r["estado"] == "com_alertas"
    assert r["quantidade"] == 9
    assert r["quantidade_desde_corte"] == 1
    assert len(r["alertas"]) == 9
    assert r13.contar_alertas_validados(con_r13, BAFA) == 9


def test_r13_15cb_3_e_0(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, CB)
    assert r["estado"] == "com_alertas"
    assert r["quantidade"] == 3
    assert r["quantidade_desde_corte"] == 0


def test_r13_sem_alertas_referencia(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, SEM_ALERTA)
    assert r["estado"] == "sem_alertas"
    assert "nenhum alerta validado do MapBiomas Alerta" in r["texto"]
    assert "sem desmatamento" not in r["texto"]


def test_r13_df_sem_alertas_consultado(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, DF)
    assert r["estado"] == "sem_alertas"


def test_r13_nao_consultado_puro(con_r13) -> None:
    """Imóvel do WFS de município fora da cobertura, sem alerta: nunca sem_alertas."""
    con = duckdb.connect(":memory:")
    try:
        carregar_mapbiomas(con, SNAP)
        con.execute(
            "CREATE TABLE imovel (cod_imovel VARCHAR, cod_municipio_ibge VARCHAR)"
        )
        # SEM_ALERTA é referência (coberto); removendo a cobertura de
        # referência não é possível aqui, por isso usa-se o mesmo código
        # com município do WFS fora e apaga-se a linha de referência numa
        # cópia lógica: consulta-se um código real cruzado sem referência.
        cod = OUTRO_MUN
        # Retira os alertas deste código para isolar o ramo de cobertura.
        con.execute(
            "DELETE FROM alerta_mapbiomas_imovel WHERE cod_imovel = ?", [cod]
        )
        con.execute("INSERT INTO imovel VALUES (?, ?)", [cod, "5108501"])
        r = r13.alertas_do_imovel(con, cod)
        assert r["estado"] == "nao_consultado"
        assert "nenhum alerta" not in r.get("texto", "")
    finally:
        con.close()
