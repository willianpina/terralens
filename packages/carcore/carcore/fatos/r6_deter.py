"""R6: DETER só classes DESMATAMENTO* com view_date ≥ data de corte (R7)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import (
    LIMIAR_INTERSECAO_HA,
    sql_area_ha_utm,
    sql_geom_valida_4674,
)
from carcore.fatos.r7_corte import data_corte_deter

DETER_AMZ = "tb_deter_amz.geojson"
DETER_CERRADO = "tb_deter-cerrado-nb.geojson"


def _carregar_deter(con: Any, snap_dir: Path, corte: date) -> None:
    for nome, produto in (
        (DETER_AMZ, "DETER_AMZ"),
        (DETER_CERRADO, "DETER_CERRADO"),
    ):
        con.execute(
            f"""
            CREATE OR REPLACE TABLE deter_{produto} AS
            SELECT
              CAST(gid AS VARCHAR) AS gid,
              CAST(classname AS VARCHAR) AS classname,
              CAST(view_date AS DATE) AS view_date,
              ST_MakeValid(geom) AS geom,
              '{produto}' AS produto
            FROM ST_Read(?)
            WHERE upper(CAST(classname AS VARCHAR)) LIKE 'DESMATAMENTO%'
              AND CAST(view_date AS DATE) >= ?
            """,
            [str(snap_dir / nome), corte],
        )
    con.execute(
        """
        CREATE OR REPLACE TABLE deter AS
        SELECT * FROM deter_DETER_AMZ
        UNION ALL
        SELECT * FROM deter_DETER_CERRADO
        """
    )


def contar_alertas_por_imovel(
    snap_dir: Path,
    codigos: list[str],
    *,
    data_corte: date | None = None,
    imoveis_geojson: str = "sorriso_imoveis.geojson",
) -> dict[str, int]:
    """Conta alertas DETER DESMATAMENTO* ≥ data de corte (>0,01 ha)."""
    if not codigos:
        return {}
    snap_dir = Path(snap_dir)
    corte = data_corte_deter(data_corte)
    con = connect()
    try:
        g = sql_geom_valida_4674("geom")
        con.execute(
            f"CREATE TABLE imovel AS SELECT cod_imovel, {g} AS geom FROM ST_Read(?)",
            [str(snap_dir / imoveis_geojson)],
        )
        con.execute(
            "CREATE TABLE alvo AS SELECT * FROM imovel WHERE list_contains(?, cod_imovel)",
            [codigos],
        )
        _carregar_deter(con, snap_dir, corte)
        area_sql = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, d.geom))",
            ref_geom_expr="a.geom",
        )
        rows = con.execute(
            f"""
            WITH hits AS (
              SELECT
                a.cod_imovel,
                d.gid,
                ({area_sql}) AS ha
              FROM alvo a
              JOIN deter d ON ST_Intersects(a.geom, d.geom)
            ),
            ok AS (
              SELECT * FROM hits WHERE ha > {LIMIAR_INTERSECAO_HA}
            )
            SELECT a.cod_imovel, coalesce(c.n, 0) AS n
            FROM alvo a
            LEFT JOIN (
              SELECT cod_imovel, count(DISTINCT gid) AS n FROM ok GROUP BY 1
            ) c ON a.cod_imovel = c.cod_imovel
            """
        ).fetchall()
        return {str(cod): int(n) for cod, n in rows}
    finally:
        con.close()
