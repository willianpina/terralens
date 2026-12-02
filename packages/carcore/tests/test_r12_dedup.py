"""R12: PRODES AMZ+Cerrado deduplicado = 1492,8 ha; somas proibidas não são total."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos import r12_dedup as r12
from carcore.fatos.r12_dedup import (
    REF_AMZ_HA,
    REF_AMZ_POLIGONOS,
    REF_CERRADO_HA,
    REF_CERRADO_POLIGONOS,
    REF_SOMA_CAMADAS_SEM_DEDUP_HA,
    REF_SOMA_IMOVEL_AMZ_HA,
    REF_TOTAL_DEDUP_HA,
    area_prodes_sobre_uniao,
    total_proibido_soma_camadas,
)

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def test_prodes_amz_cerrado_e_total_dedup() -> None:
    resumo = area_prodes_sobre_uniao(SNAPSHOT)
    esperado = {
        "amz_ha": REF_AMZ_HA,
        "amz_poligonos": REF_AMZ_POLIGONOS,
        "cerrado_ha": REF_CERRADO_HA,
        "cerrado_poligonos": REF_CERRADO_POLIGONOS,
        "total_dedup_ha": REF_TOTAL_DEDUP_HA,
        "soma_camadas_sem_dedup_ha": REF_SOMA_CAMADAS_SEM_DEDUP_HA,
        "soma_imovel_amz_ha": REF_SOMA_IMOVEL_AMZ_HA,
    }
    diff = {
        k: {"esperado": esperado[k], "obtido": resumo[k]}
        for k in esperado
        if resumo[k] != esperado[k]
    }
    assert not diff, (
        "Diff R12 PRODES (snapshot 18/11 × ref. AMZ+Cerrado):\n"
        f"  esperado={esperado}\n"
        f"  obtido={resumo}\n"
        f"  detalhes={diff}\n"
        "  consulta=area_prodes_sobre_uniao(year 2020-2025, união imóveis, "
        "UTM do centróide, polígonos com interseção >0,01 ha)"
    )
    assert REF_CERRADO_POLIGONOS == 127
    # Total público é a união deduplicada — nunca as somas.
    assert resumo["total_dedup_ha"] != resumo["soma_camadas_sem_dedup_ha"]
    assert resumo["total_dedup_ha"] != resumo["soma_imovel_amz_ha"]
    assert resumo["total_dedup_ha"] != REF_SOMA_CAMADAS_SEM_DEDUP_HA
    assert resumo["total_dedup_ha"] != REF_SOMA_IMOVEL_AMZ_HA


def test_somar_camadas_sem_dedup_nao_e_total() -> None:
    """Prova de falha: tratar 351,6+1213,6 como total tem de quebrar."""
    resumo = area_prodes_sobre_uniao(SNAPSHOT)
    soma = total_proibido_soma_camadas(resumo)
    assert soma == REF_SOMA_CAMADAS_SEM_DEDUP_HA
    assert soma != REF_TOTAL_DEDUP_HA
    assert resumo["total_dedup_ha"] == REF_TOTAL_DEDUP_HA


def test_mutacao_usar_soma_como_total_falha(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mutação: total = soma das camadas (sem união) → o teste de igualdade falha."""
    real = area_prodes_sobre_uniao(SNAPSHOT)

    def mentir_total(snap_dir: Path, **kwargs: object) -> dict:
        out = dict(real)
        out["total_dedup_ha"] = total_proibido_soma_camadas(out)
        return out

    monkeypatch.setattr(r12, "area_prodes_sobre_uniao", mentir_total)
    mentido = r12.area_prodes_sobre_uniao(SNAPSHOT)
    assert mentido["total_dedup_ha"] == REF_SOMA_CAMADAS_SEM_DEDUP_HA
    with pytest.raises(AssertionError):
        assert mentido["total_dedup_ha"] == REF_TOTAL_DEDUP_HA
        assert mentido["total_dedup_ha"] != mentido["soma_camadas_sem_dedup_ha"]


def test_cerrado_poligonos_criterio_explicito_acima_0_01_ha() -> None:
    """I3: 127 = count com ha > 0,01; incluir ≤0,01 (ranked) volta a 128 e falha."""
    from carcore.db import connect
    from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm
    from carcore.fatos.r5_prodes import PRODES_CERRADO

    con = connect()
    try:
        r12._carregar_imoveis_e_uniao(
            con, SNAPSHOT, cod_municipio_ibge="5107925",
            imoveis_geojson="sorriso_imoveis.geojson",
        )
        r12._carregar_camada(con, SNAPSHOT, PRODES_CERRADO, "PRODES_CERRADO")
        area_clip = sql_area_ha_utm(
            "geom", ref_geom_expr="(SELECT geom FROM uniao_imoveis)"
        )
        n_ranked, n_ok = con.execute(
            f"""
            WITH clip AS (
              SELECT ST_MakeValid(ST_Intersection(p.geom, u.geom)) AS geom
              FROM prodes_PRODES_CERRADO p, uniao_imoveis u
              WHERE ST_Intersects(p.geom, u.geom)
            ),
            ranked AS (
              SELECT geom, ({area_clip}) AS ha
              FROM clip WHERE NOT ST_IsEmpty(geom)
            )
            SELECT
              (SELECT count(*) FROM ranked),
              (SELECT count(*) FROM ranked WHERE ha > {LIMIAR_INTERSECAO_HA})
            """
        ).fetchone()
    finally:
        con.close()
    assert int(n_ok) == 127 == REF_CERRADO_POLIGONOS
    assert int(n_ranked) == 128
    with pytest.raises(AssertionError):
        assert int(n_ranked) == REF_CERRADO_POLIGONOS
