"""Vizinhos do perímetro (só snapshot; sem CPF nem nome de proprietário)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm
from carcore.fatos.sobreposicao_car import STATUS_ATIVO, car_envolvente

# Propriedades públicas do WFS — lista fechada (LGPD).
_PROPS_OK = frozenset(
    {
        "cod_imovel",
        "uf",
        "cod_municipio_ibge",
        "municipio",
        "status_imovel",
        "condicao",
        "area",
        "m_fiscal",
        "tipo_imovel",
        "dat_criacao",
        "data_atualizacao",
    }
)

# Tolerância em graus (~1 m) — WFS não garante ST_Touches exato.
_TOL_BOUNDARY_DEG = 1e-5


def vizinhos_geojson(
    snap_dir: Path,
    cod_imovel: str,
    *,
    imoveis_geojson: str = "sorriso_imoveis.geojson",
    limite: int = 5,
) -> dict[str, Any]:
    """Até ``limite`` CARs: encostam (boundary) + CAR que cobre o desenho.

    Spec c-m3 / d1-2 (B42): 4 que encostam + contenedor E608… = 5.
    Prioriza proximidade de fronteira; inclui o envolvente se faltar.
    """
    snap_dir = Path(snap_dir)
    path = snap_dir / imoveis_geojson
    if not path.is_file():
        return {
            "type": "FeatureCollection",
            "features": [],
            "cod_imovel": cod_imovel,
            "motivo": "perímetros do município não estão no snapshot",
        }

    con = connect()
    try:
        area_inter = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, o.geom))",
            ref_geom_expr="a.geom",
        )
        _status_sql = ", ".join(f"'{s}'" for s in sorted(STATUS_ATIVO))
        rows = con.execute(
            f"""
            WITH alvo AS (
              SELECT cod_imovel, ST_MakeValid(geom) AS geom
              FROM ST_Read(?)
              WHERE cod_imovel = ?
            ),
            outros AS (
              SELECT
                cod_imovel,
                status_imovel,
                CAST(area AS DOUBLE) AS area_ha,
                ST_MakeValid(geom) AS geom,
                ST_AsGeoJSON(ST_MakeValid(geom)) AS geom_json
              FROM ST_Read(?)
              WHERE cod_imovel <> (SELECT cod_imovel FROM alvo)
                AND status_imovel IN ({_status_sql})
            ),
            hits AS (
              SELECT
                o.cod_imovel,
                o.status_imovel,
                o.area_ha,
                o.geom_json,
                ({area_inter}) AS inter_ha,
                ST_Distance(ST_Boundary(a.geom), ST_Boundary(o.geom)) AS d_bound,
                CASE
                  WHEN ST_Touches(a.geom, o.geom) THEN 0
                  WHEN ST_DWithin(
                    ST_Boundary(a.geom), ST_Boundary(o.geom), {_TOL_BOUNDARY_DEG}
                  ) THEN 1
                  ELSE 2
                END AS prioridade
              FROM alvo a
              JOIN outros o ON (
                ST_Touches(a.geom, o.geom)
                OR ST_DWithin(
                  ST_Boundary(a.geom), ST_Boundary(o.geom), {_TOL_BOUNDARY_DEG}
                )
                OR ST_Intersects(a.geom, o.geom)
              )
            )
            SELECT cod_imovel, status_imovel, area_ha, geom_json, inter_ha, prioridade
            FROM hits
            WHERE prioridade <= 1 OR inter_ha > {LIMIAR_INTERSECAO_HA}
            ORDER BY prioridade ASC, d_bound ASC, inter_ha DESC, area_ha DESC
            LIMIT ?
            """,
            [str(path), cod_imovel, str(path), max(limite * 3, limite)],
        ).fetchall()
    finally:
        con.close()

    bruto = json.loads(path.read_text(encoding="utf-8"))
    por_cod = {
        str((f.get("properties") or {}).get("cod_imovel")): f
        for f in bruto.get("features") or []
    }

    def _feat(
        cod: str,
        status: Any,
        area_ha: Any,
        geom_json: Any,
        inter_ha: Any,
    ) -> dict[str, Any]:
        feat_src = por_cod.get(str(cod)) or {}
        props_src = dict(feat_src.get("properties") or {})
        props = {k: props_src[k] for k in _PROPS_OK if k in props_src}
        props["cod_imovel"] = str(cod)
        props["status_imovel"] = status
        if area_ha is not None:
            # 4 casas do valor real (não arredondar a 2 → «322,3100»).
            props["area"] = round(float(area_ha), 4)
            props["area_ha"] = round(float(area_ha), 4)
        props["inter_ha"] = (
            round(float(inter_ha), 4) if inter_ha is not None else None
        )
        geom = json.loads(geom_json) if geom_json else feat_src.get("geometry")
        return {"type": "Feature", "properties": props, "geometry": geom}

    features: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for cod, status, area_ha, geom_json, inter_ha, _prio in rows:
        if len(features) >= limite:
            break
        key = str(cod)
        if key in vistos:
            continue
        vistos.add(key)
        features.append(_feat(key, status, area_ha, geom_json, inter_ha))

    env = car_envolvente(
        snap_dir, cod_imovel, imoveis_geojson=imoveis_geojson
    )
    env_cod = env.get("cod_imovel_outro") if env else None
    if env_cod:
        key = str(env_cod)
        if key not in vistos:
            feat_src = por_cod.get(key) or {}
            props_src = dict(feat_src.get("properties") or {})
            geom = feat_src.get("geometry")
            props = {k: props_src[k] for k in _PROPS_OK if k in props_src}
            props["cod_imovel"] = key
            props["status_imovel"] = props_src.get("status_imovel") or env.get(
                "status_imovel"
            )
            props["relacao"] = "contem_o_imovel"
            area_outro = env.get("area_outro_ha")
            if area_outro is not None:
                props["area"] = round(float(area_outro), 4)
                props["area_ha"] = round(float(area_outro), 4)
            # Interseção ≈ área do imóvel alvo (cobre 100%).
            inter_alvo = env.get("intersecao_ha")
            if inter_alvo is None:
                inter_alvo = env.get("area_alvo_ha")
            props["inter_ha"] = (
                round(float(inter_alvo), 4) if inter_alvo is not None else None
            )
            props["area_alvo_ha"] = env.get("area_alvo_ha")
            features.append(
                {"type": "Feature", "properties": props, "geometry": geom}
            )
            if len(features) > limite:
                features = features[: limite - 1] + features[-1:]

    def _cobre(feat: dict[str, Any]) -> int:
        props = feat.get("properties") or {}
        rel = str(props.get("relacao") or "")
        inter = float(props.get("inter_ha") or 0)
        if rel == "contem_o_imovel":
            return -1
        if inter > LIMIAR_INTERSECAO_HA:
            return 0
        return 1

    # Cobre/sobrepõe antes da divisa. O corte do limite não tira o contenedor.
    features.sort(key=_cobre)
    cortados = features[:limite]
    if any(_cobre(f) == 0 for f in features) and not any(
        _cobre(f) == 0 for f in cortados
    ):
        cobre = next(f for f in features if _cobre(f) == 0)
        cortados = [cobre, *cortados[:-1]] if cortados else [cobre]
    return {
        "type": "FeatureCollection",
        "features": cortados,
        "cod_imovel": cod_imovel,
        "quantidade": len(cortados),
        "fonte": imoveis_geojson,
    }


def vizinhos_campo_geojson(
    campo_snap_dir: Path,
    cod_imovel: str,
    *,
    limite: int = 20,
) -> dict[str, Any]:
    """Vizinhos do snapshot de campo (ex.: DF com 11 vizinhos em vizinhos.geojson)."""
    campo_snap_dir = Path(campo_snap_dir)
    viz_path = campo_snap_dir / "campo" / "vizinhos.geojson"
    imovel_path = campo_snap_dir / "campo" / "imovel.geojson"
    if not viz_path.is_file():
        return {
            "type": "FeatureCollection",
            "features": [],
            "cod_imovel": cod_imovel,
            "quantidade": 0,
            "fonte": "campo/vizinhos.geojson ausente",
            "motivo": "vizinhos de campo não estão no snapshot",
        }
    fc = json.loads(viz_path.read_text(encoding="utf-8"))
    features: list[dict[str, Any]] = []
    for feat in fc.get("features") or []:
        props_src = dict(feat.get("properties") or {})
        props = {k: props_src[k] for k in _PROPS_OK if k in props_src}
        cod = str(props_src.get("cod_imovel") or "")
        if not cod or cod == cod_imovel:
            continue
        props["cod_imovel"] = cod
        if "status_imovel" in props_src:
            props["status_imovel"] = props_src["status_imovel"]
        if props_src.get("area") is not None:
            props["area"] = round(float(props_src["area"]), 4)
            props["area_ha"] = round(float(props_src["area"]), 4)
        # Contato de limite no pacote de campo (sem interseção calculada aqui).
        props["relacao"] = "divisa"
        props["inter_ha"] = 0.0
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": feat.get("geometry"),
            }
        )
        if len(features) >= limite:
            break
    fonte = "campo/vizinhos.geojson"
    if imovel_path.is_file():
        fonte = f"{fonte}+campo/imovel.geojson"
    return {
        "type": "FeatureCollection",
        "features": features,
        "cod_imovel": cod_imovel,
        "quantidade": len(features),
        "fonte": fonte,
    }
