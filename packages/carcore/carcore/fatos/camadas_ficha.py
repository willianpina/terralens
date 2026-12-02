"""GeoJSON de camadas da ficha (perímetro, VN, APP, RL, …)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import sql_area_ha_utm
from carcore.fatos.r11_ausente import camada_reserva_legal, valor_r11
from carcore.fontes.consulta_publica import ler_tema_geom

# Rótulo temas_ambientais → id de camada na API/legenda.
_ROTULO_PARA_CAMADA = {
    "remanescente de vegetação nativa": "vegetacao_nativa",
    "área de preservação permanente de rios até 10 metros": "app",
    "area de preservacao permanente de rios ate 10 metros": "app",
    "área de preservação permanente a recompor de rios até 10 metros": "app_a_recompor",
    "area de preservacao permanente a recompor de rios ate 10 metros": "app_a_recompor",
    "área consolidada": "area_consolidada",
    "area consolidada": "area_consolidada",
    "reserva legal aprovada e não averbada": "arl_aprovada_nao_averbada",
    "reserva legal aprovada e nao averbada": "arl_aprovada_nao_averbada",
    "reserva legal averbada": "arl_averbada",
    "reserva legal proposta": "arl_proposta",
}

# Só o B42 tem GeoJSON de temas no snapshot 18/11.
_ARQUIVO_TEMAS_POR_CODIGO = {
    "MT-5107925-B42AC82FA038429784D951181704FC1A": "wfs/b42ac82f_temas.geojson",
}


def _norm(texto: str) -> str:
    return " ".join(texto.strip().lower().split())


def _id_camada(props: dict[str, Any]) -> str | None:
    rl = camada_reserva_legal(props)
    if rl:
        return rl
    bruto = props.get("temas_ambientais")
    if bruto is None or bruto == "":
        return "perimetro"
    # Ilegível → perímetro (feição 0 do B42).
    if str(bruto).startswith("[Ljava.lang.String;@"):
        return "perimetro"
    return _ROTULO_PARA_CAMADA.get(_norm(str(bruto)))


def acumular_area_camada(
    areas: dict[str, float], cid: str, area_ha: float
) -> None:
    """Soma áreas de feições da mesma camada (não atribuir)."""
    areas[cid] = areas.get(cid, 0.0) + area_ha


def camadas_geojson(
    snap_dir: Path,
    cod_imovel: str,
) -> dict[str, Any]:
    """FeatureCollection com `camada` e `legenda` em cada feição.

    Sem arquivo de temas no snapshot → `camadas_indisponiveis`.
    """
    snap_dir = Path(snap_dir)
    arquivo = _ARQUIVO_TEMAS_POR_CODIGO.get(cod_imovel)
    if not arquivo or not (snap_dir / arquivo).is_file():
        return {
            "type": "FeatureCollection",
            "features": [],
            "camadas_indisponiveis": True,
            "cod_imovel": cod_imovel,
            "motivo": "camadas ambientais ainda não disponíveis para este CAR",
            "tentativa_em": snap_dir.name,
        }

    bruto = ler_tema_geom(snap_dir, arquivo)
    features_out: list[dict[str, Any]] = []
    legenda: list[dict[str, str]] = []
    vistos: set[str] = set()
    areas_por_camada: dict[str, float] = {}
    con = connect()
    try:
        for feat in bruto.get("features") or []:
            props = dict(feat.get("properties") or {})
            cid = _id_camada(props)
            if not cid:
                continue
            geom = feat.get("geometry")
            area_ha: float | None = None
            if geom:
                # sql_area_ha_utm repete a geom no SQL; um alias evita N placeholders.
                area_sql = sql_area_ha_utm("g")
                row = con.execute(
                    f"SELECT ({area_sql}) FROM (SELECT ST_GeomFromGeoJSON(?) AS g)",
                    [json.dumps(geom)],
                ).fetchone()
                if row and row[0] is not None:
                    area_ha = float(row[0])
                    acumular_area_camada(areas_por_camada, cid, area_ha)
            rotulo_fonte = valor_r11(props.get("temas_ambientais"))
            props_out = {
                "cod_imovel": cod_imovel,
                "camada": cid,
                "legenda": cid,
                "rotulo_fonte": rotulo_fonte,
                "area_ha": round(area_ha, 4) if area_ha is not None else None,
            }
            features_out.append(
                {
                    "type": "Feature",
                    "geometry": geom,
                    "properties": props_out,
                }
            )
            if cid not in vistos:
                vistos.add(cid)
                legenda.append({"camada": cid, "legenda": cid})
    finally:
        con.close()

    return {
        "type": "FeatureCollection",
        "features": features_out,
        "camadas_indisponiveis": False,
        "cod_imovel": cod_imovel,
        "legenda": legenda,
        "reserva_legal": next(
            (
                c
                for c in (
                    "arl_aprovada_nao_averbada",
                    "arl_averbada",
                    "arl_proposta",
                )
                if c in vistos
            ),
            None,
        ),
        "areas_ha": {k: round(v, 4) for k, v in areas_por_camada.items()},
    }


def camadas_como_json(snap_dir: Path, cod_imovel: str) -> str:
    return json.dumps(
        camadas_geojson(snap_dir, cod_imovel), ensure_ascii=False
    )
