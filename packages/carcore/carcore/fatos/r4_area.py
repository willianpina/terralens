"""R4: área e projeção — UTM SIRGAS 2000 pela longitude do centróide."""

from __future__ import annotations

from typing import Any

# Interseção só conta acima deste limiar (ha).
LIMIAR_INTERSECAO_HA = 0.01


def zona_utm_de_longitude(lon: float) -> int:
    """Zona UTM 1–60 a partir da longitude (graus)."""
    if lon < -180 or lon > 180:
        raise ValueError(f"longitude fora de [-180, 180]: {lon}")
    return int((lon + 180) // 6) + 1


def epsg_utm_sirgas(lon: float, lat: float) -> int:
    """EPSG SIRGAS 2000 / UTM da zona do centróide (R4).

    Hemisfério sul: 31978–31985 (zonas 18S–25S).
    Hemisfério norte (Roraima, Amapá): 31972–31976 (zonas 18N–22N).
    """
    zona = zona_utm_de_longitude(lon)
    if lat >= 0:
        # SIRGAS 2000 / UTM zone N: 31969=15N … 31976=22N (cobertura BR)
        return 31954 + zona  # zona 18 → 31972
    # SIRGAS 2000 / UTM zone S: 31978=18S … 31985=25S
    return 31960 + zona  # zona 21 → 31981


def intersecao_conta(area_ha: float | None) -> bool:
    """R4: interseção só conta se for maior que 0,01 ha."""
    if area_ha is None:
        return False
    return float(area_ha) > LIMIAR_INTERSECAO_HA


def area_utm_ha(con: Any, geom_sql: str, lon: float, lat: float, *params: Any) -> float:
    """Área em hectares no EPSG UTM do centróide (geom já em EPSG:4674)."""
    epsg = epsg_utm_sirgas(lon, lat)
    row = con.execute(
        f"""
        SELECT ST_Area(ST_Transform(({geom_sql}), 'EPSG:4674', 'EPSG:{epsg}')) / 10000.0
        """,
        list(params),
    ).fetchone()
    return float(row[0])


def sql_epsg_utm_do_centroide(geom_expr: str) -> str:
    """Expressão SQL: EPSG SIRGAS UTM pela longitude/latitude do centróide (R4).

    Nunca fixar 31981 — a zona sai do centróide da geometria de referência.
    """
    lon = f"ST_X(ST_Centroid({geom_expr}))"
    lat = f"ST_Y(ST_Centroid({geom_expr}))"
    zona = f"(CAST(floor((({lon}) + 180) / 6) AS INTEGER) + 1)"
    return (
        f"CASE WHEN ({lat}) >= 0 THEN 31954 + {zona} "
        f"ELSE 31960 + {zona} END"
    )


def sql_geom_para_4674(expr: str = "geom") -> str:
    """Etiqueta EPSG:4674 no GeoJSON do CAR (Sorriso já vem 4674; WFS MT às vezes 4326)."""
    return f"ST_SetCRS({expr}, 'EPSG:4674')"


def sql_geom_valida_4674(expr: str = "geom") -> str:
    return f"ST_MakeValid({sql_geom_para_4674(expr)})"


def sql_area_ha_utm(geom_expr: str, *, ref_geom_expr: str | None = None) -> str:
    """ST_Area/10000 no UTM do centróide de `ref_geom_expr` (padrão: a própria geom)."""
    ref = ref_geom_expr or geom_expr
    epsg = sql_epsg_utm_do_centroide(ref)
    return (
        f"ST_Area(ST_Transform(({geom_expr}), 'EPSG:4674', "
        f"'EPSG:' || CAST(({epsg}) AS VARCHAR))) / 10000.0"
    )
