"""R12: PRODES sem dupla contagem — união dos imóveis vs somas proibidas."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm
from carcore.fatos.r5_prodes import PRODES_AMZ, PRODES_CERRADO
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO

# Referência aprovada (snapshot 18/11): AMZ + Cerrado sobre a união dos imóveis.
# A contagem antiga 351,6 era só Amazônia Legal — não usar como total.
# Polígonos Cerrado: só interseção >0,01 ha (R4) — ver ADR-002.
REF_AMZ_HA = 351.6
REF_AMZ_POLIGONOS = 20
REF_CERRADO_HA = 1213.6
REF_CERRADO_POLIGONOS = 127
REF_TOTAL_DEDUP_HA = 1492.8
# Nunca podem aparecer como total público:
REF_SOMA_CAMADAS_SEM_DEDUP_HA = 1565.2  # 351,6 + 1213,6
REF_SOMA_IMOVEL_AMZ_HA = 489.0


def _carregar_imoveis_e_uniao(
    con: Any,
    snap_dir: Path,
    *,
    cod_municipio_ibge: str,
    imoveis_geojson: str,
) -> None:
    con.execute(
        """
        CREATE OR REPLACE TABLE imovel AS
        SELECT cod_imovel, ST_MakeValid(geom) AS geom
        FROM ST_Read(?)
        WHERE CAST(cod_municipio_ibge AS VARCHAR) = ?
        """,
        [str(snap_dir / imoveis_geojson), str(cod_municipio_ibge)],
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE uniao_imoveis AS
        SELECT ST_MakeValid(ST_Union_Agg(geom)) AS geom FROM imovel
        """
    )


def _carregar_camada(con: Any, snap_dir: Path, nome: str, produto: str) -> None:
    con.execute(
        f"""
        CREATE OR REPLACE TABLE prodes_{produto} AS
        SELECT
          CAST(uuid AS VARCHAR) AS uuid,
          CAST(year AS INTEGER) AS ano,
          ST_MakeValid(geom) AS geom
        FROM ST_Read(?)
        WHERE CAST(year AS INTEGER) BETWEEN ? AND ?
        """,
        [str(snap_dir / nome), ANO_PRODES_INICIO, ANO_PRODES_FIM],
    )


def _resumo_camada(con: Any, produto: str) -> dict[str, Any]:
    """Polígonos que intersectam a união; área = união geométrica (>0,01 ha)."""
    area_clip = sql_area_ha_utm("geom", ref_geom_expr="(SELECT geom FROM uniao_imoveis)")
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr="(SELECT geom FROM uniao_imoveis)",
    )
    n_poligonos, uniao_ha = con.execute(
        f"""
        WITH clip AS (
          SELECT
            p.uuid,
            ST_MakeValid(ST_Intersection(p.geom, u.geom)) AS geom
          FROM prodes_{produto} p, uniao_imoveis u
          WHERE ST_Intersects(p.geom, u.geom)
        ),
        ranked AS (
          SELECT
            uuid,
            geom,
            ({area_clip}) AS ha
          FROM clip
          WHERE NOT ST_IsEmpty(geom)
        ),
        ok AS (
          SELECT * FROM ranked WHERE ha > {LIMIAR_INTERSECAO_HA}
        )
        SELECT
          (SELECT count(*) FROM ok),
          (SELECT ({area_uniao}) FROM ok)
        """
    ).fetchone()
    return {
        "poligonos": int(n_poligonos),
        "uniao_ha": round(float(uniao_ha), 1),
    }


def _uniao_total(con: Any, produtos: list[str]) -> float:
    unions = " UNION ALL ".join(
        f"SELECT geom FROM prodes_{p}" for p in produtos
    )
    area_clip = sql_area_ha_utm("geom", ref_geom_expr="(SELECT geom FROM uniao_imoveis)")
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr="(SELECT geom FROM uniao_imoveis)",
    )
    uniao_ha = con.execute(
        f"""
        WITH prodes AS ({unions}),
        clip AS (
          SELECT ST_MakeValid(ST_Intersection(p.geom, u.geom)) AS geom
          FROM prodes p, uniao_imoveis u
          WHERE ST_Intersects(p.geom, u.geom)
        ),
        ranked AS (
          SELECT
            geom,
            ({area_clip}) AS ha
          FROM clip
          WHERE NOT ST_IsEmpty(geom)
        ),
        ok AS (
          SELECT * FROM ranked WHERE ha > {LIMIAR_INTERSECAO_HA}
        )
        SELECT ({area_uniao})
        FROM ok
        """
    ).fetchone()[0]
    return round(float(uniao_ha), 1)


def _soma_imovel_camada(con: Any, produto: str) -> float:
    area_sql = sql_area_ha_utm(
        "ST_MakeValid(ST_Intersection(i.geom, p.geom))",
        ref_geom_expr="i.geom",
    )
    soma = con.execute(
        f"""
        WITH hits AS (
          SELECT ({area_sql}) AS ha
          FROM imovel i
          JOIN prodes_{produto} p ON ST_Intersects(i.geom, p.geom)
        )
        SELECT coalesce(sum(ha), 0)
        FROM hits
        WHERE ha > {LIMIAR_INTERSECAO_HA}
        """
    ).fetchone()[0]
    return round(float(soma), 1)


def area_prodes_sobre_uniao(
    snap_dir: Path,
    *,
    cod_municipio_ibge: str = "5107925",
    imoveis_geojson: str = "sorriso_imoveis.geojson",
) -> dict[str, Any]:
    """PRODES 2020–2025 ∩ união dos imóveis: AMZ, Cerrado e total deduplicado."""
    snap_dir = Path(snap_dir)
    con = connect()
    try:
        _carregar_imoveis_e_uniao(
            con,
            snap_dir,
            cod_municipio_ibge=cod_municipio_ibge,
            imoveis_geojson=imoveis_geojson,
        )
        _carregar_camada(con, snap_dir, PRODES_AMZ, "PRODES_AMZ")
        _carregar_camada(con, snap_dir, PRODES_CERRADO, "PRODES_CERRADO")

        amz = _resumo_camada(con, "PRODES_AMZ")
        cer = _resumo_camada(con, "PRODES_CERRADO")
        total = _uniao_total(con, ["PRODES_AMZ", "PRODES_CERRADO"])
        soma_camadas = round(amz["uniao_ha"] + cer["uniao_ha"], 1)
        soma_imovel_amz = _soma_imovel_camada(con, "PRODES_AMZ")

        return {
            "amz_ha": amz["uniao_ha"],
            "amz_poligonos": amz["poligonos"],
            "cerrado_ha": cer["uniao_ha"],
            "cerrado_poligonos": cer["poligonos"],
            "total_dedup_ha": total,
            "soma_camadas_sem_dedup_ha": soma_camadas,
            "soma_imovel_amz_ha": soma_imovel_amz,
        }
    finally:
        con.close()


def total_proibido_soma_camadas(resumo: dict[str, Any]) -> float:
    """Mutação R12: somar AMZ+Cerrado sem união geométrica (não é o total)."""
    return round(float(resumo["amz_ha"]) + float(resumo["cerrado_ha"]), 1)
