"""Sobreposição com outro CAR (cálculo sobre perímetros WFS — não é «o cadastro indica»)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.limiares_ficha import FATOR_COBERTURA_TODO_IMOVEL
from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm

# D1 (responsável do projeto, 21/11/2026): AT e PE; SU e CA não contam (ADR-002).
STATUS_ATIVO = frozenset({"AT", "PE"})


def _row_to_envolvente(row: tuple[Any, ...] | None) -> dict[str, Any] | None:
    if not row:
        return None
    cod, status, area_pub, area_alvo, inter, cob = row
    return {
        "cod_imovel_outro": str(cod),
        "status_imovel": str(status),
        "area_outro_ha": round(float(area_pub), 4),
        "area_alvo_ha": round(float(area_alvo), 4),
        "intersecao_ha": round(float(inter), 4),
        "cobertura": round(float(cob), 4),
        "todo_dentro": True,
    }


def _imovel_tem_geom(con: Any) -> bool:
    try:
        cols = {str(r[0]).lower() for r in con.execute("DESCRIBE imovel").fetchall()}
    except Exception:  # noqa: BLE001
        return False
    return "geom" in cols


def car_envolvente_db(
    con: Any,
    cod_imovel: str,
    *,
    snap_dir: Path | None = None,
) -> dict[str, Any] | None:
    """Cálculo rápido na tabela ``imovel``; se sem ``geom``, cai no GeoJSON cacheado.

    Evita ``ST_Read`` repetido a cada GET /ficha (era ~2 s e derrubava LCP).
    """
    if not _imovel_tem_geom(con):
        if snap_dir is None:
            return None
        return car_envolvente(snap_dir, cod_imovel)
    # Qualificar colunas: DuckDB não deixa usar o alias ``geom`` na mesma SELECT.
    area_alvo = sql_area_ha_utm(
        "ST_MakeValid(imovel.geom)", ref_geom_expr="imovel.geom"
    )
    area_inter = sql_area_ha_utm(
        "ST_MakeValid(ST_Intersection(a.g, o.g))",
        ref_geom_expr="a.g",
    )
    _status_sql = ", ".join(f"'{s}'" for s in sorted(STATUS_ATIVO))
    row = con.execute(
        f"""
        WITH alvo AS (
          SELECT
            cod_imovel,
            ST_MakeValid(imovel.geom) AS g,
            ({area_alvo}) AS area_ha
          FROM imovel
          WHERE cod_imovel = ?
        ),
        outros AS (
          SELECT
            cod_imovel,
            status_imovel,
            CAST(area_ha AS DOUBLE) AS area_ha_pub,
            ST_MakeValid(imovel.geom) AS g
          FROM imovel
          WHERE cod_imovel <> (SELECT cod_imovel FROM alvo)
            AND status_imovel IN ({_status_sql})
        ),
        hits AS (
          SELECT
            o.cod_imovel,
            o.status_imovel,
            o.area_ha_pub,
            a.area_ha AS area_alvo_ha,
            ({area_inter}) AS inter_ha
          FROM alvo a
          JOIN outros o ON ST_Intersects(a.g, o.g)
        )
        SELECT
          cod_imovel,
          status_imovel,
          area_ha_pub,
          area_alvo_ha,
          inter_ha,
          inter_ha / NULLIF(area_alvo_ha, 0) AS cobertura
        FROM hits
        WHERE inter_ha > {LIMIAR_INTERSECAO_HA}
          AND inter_ha / NULLIF(area_alvo_ha, 0) >= {FATOR_COBERTURA_TODO_IMOVEL}
        ORDER BY cobertura DESC, area_ha_pub DESC
        LIMIT 1
        """,
        [cod_imovel],
    ).fetchone()
    return _row_to_envolvente(row)


@lru_cache(maxsize=64)
def _car_envolvente_geojson_cached(
    geojson_path: str, cod_imovel: str, status_key: str
) -> dict[str, Any] | None:
    """Cache do caminho lento (ST_Read GeoJSON) — testes carcore / fallback."""
    status_set = frozenset(status_key.split(",")) if status_key else frozenset()
    con = connect()
    try:
        area_alvo = sql_area_ha_utm("ST_MakeValid(geom)", ref_geom_expr="geom")
        area_inter = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, o.geom))",
            ref_geom_expr="a.geom",
        )
        _status_sql = ", ".join(f"'{s}'" for s in sorted(status_set))
        row = con.execute(
            f"""
            WITH alvo AS (
              SELECT
                cod_imovel,
                ST_MakeValid(geom) AS geom,
                ({area_alvo}) AS area_ha
              FROM ST_Read(?)
              WHERE cod_imovel = ?
            ),
            outros AS (
              SELECT
                cod_imovel,
                status_imovel,
                CAST(area AS DOUBLE) AS area_ha_pub,
                ST_MakeValid(geom) AS geom
              FROM ST_Read(?)
              WHERE cod_imovel <> (SELECT cod_imovel FROM alvo)
                AND status_imovel IN ({_status_sql})
            ),
            hits AS (
              SELECT
                o.cod_imovel,
                o.status_imovel,
                o.area_ha_pub,
                a.area_ha AS area_alvo_ha,
                ({area_inter}) AS inter_ha
              FROM alvo a
              JOIN outros o ON ST_Intersects(a.geom, o.geom)
            )
            SELECT
              cod_imovel,
              status_imovel,
              area_ha_pub,
              area_alvo_ha,
              inter_ha,
              inter_ha / NULLIF(area_alvo_ha, 0) AS cobertura
            FROM hits
            WHERE inter_ha > {LIMIAR_INTERSECAO_HA}
              AND inter_ha / NULLIF(area_alvo_ha, 0) >= {FATOR_COBERTURA_TODO_IMOVEL}
            ORDER BY cobertura DESC, area_ha_pub DESC
            LIMIT 1
            """,
            [geojson_path, cod_imovel, geojson_path],
        ).fetchone()
    finally:
        con.close()
    return _row_to_envolvente(row)


def car_envolvente(
    snap_dir: Path,
    cod_imovel: str,
    *,
    imoveis_geojson: str = "sorriso_imoveis.geojson",
) -> dict[str, Any] | None:
    """Se o imóvel está (≥99%) dentro de outro CAR ativo, devolve o envolvente.

    Referência B42: MT-5107925-E6086922… (322 ha, status AT).
    Preferir ``car_envolvente_db`` na API (DuckDB já ingerido).
    """
    # STATUS_ATIVO entra na chave do cache (mutação só-AT deve invalidar).
    status_key = ",".join(sorted(STATUS_ATIVO))
    snap_dir = Path(snap_dir)
    path = str((snap_dir / imoveis_geojson).resolve())
    return _car_envolvente_geojson_cached(path, cod_imovel, status_key)
