"""Coletor do snapshot de campo: WFS SICAR + IBRAM (áreas protegidas).

Tolerância padrão de vizinhos: 50 m (2 × ACCURACY_MAX_M do GPS; ARQ-S04-1).
No snapshot 2026-11-23 os 11 vizinhos já estão a ≤18,4 m — 50 m não altera o conjunto.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo
from urllib.parse import unquote

import httpx
from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.ops import transform as shp_transform

from carcore.codigo import validar_codigo
from carcore.fatos.r4_area import epsg_utm_sirgas
from carcore.fontes.wfs_sicar import WFS_BASE, USER_AGENT_DEFAULT, ssl_context_sicar
from carcore.lgpd import encontrar_cpf_cnpj_em_textos

CAMPOS_SICAR_PERMITIDOS = frozenset(
    {
        "area",
        "cod_imovel",
        "cod_municipio_ibge",
        "condicao",
        "dat_criacao",
        "data_atualizacao",
        "m_fiscal",
        "municipio",
        "status_imovel",
        "tipo_imovel",
        "uf",
    }
)

# Derivados do filtro de vizinhos (não vêm do WFS).
CAMPOS_VIZINHO_DERIVADOS = frozenset({"distancia_m", "sobreposicao_m2", "relacao"})

# UC / metadados públicos IBRAM — sem texto livre pessoal (ex.: nome de RPPN).
# ``nome`` só entra via ``camada_uc_publica`` (APA/ARIE/parque/…); nunca em RPPN.
CAMPOS_IBRAM_PERMITIDOS = frozenset(
    {
        "objectid",
        "OBJECTID",
        "categoria_manejo_sigla",
        "categoria_manejo",
        "sigla",
        "cd_categoria",
        "id_uc",
        "codigo_uc",
        "uc_codigo",
        "shape_Area",
        "shape_Length",
        "SHAPE_Area",
        "SHAPE_Length",
        "st_area(shape)",
        "st_length(shape)",
    }
)

# Sempre proibidos (PII / proprietário). ``nome`` é tratado por camada.
CAMPOS_IBRAM_PROIBIDOS = frozenset(
    {
        "nome_uc",
        "nome_propriedade",
        "proprietario",
        "nome_proprietario",
        "cpf",
        "cnpj",
        "CPF",
        "CNPJ",
    }
)

# Marcadores de UC pública no nome da camada IBRAM (FeatureServer).
_MARCADORES_UC_PUBLICA = (
    "apa",
    "arie",
    "parque",
    "reserva biologica",
    "reserva biológica",
    "reserva extrativista",
    "estacao ecologica",
    "estação ecológica",
    "monumento natural",
    "refugio",
    "refúgio",
    "floresta nacional",
    "floresta distrital",
    "area de relevante interesse",
    "área de relevante interesse",
    "area de protecao ambiental",
    "área de proteção ambiental",
    "unidade de conservacao",
    "unidade de conservação",
)


def camada_rppn_ou_particular(camada: str) -> bool:
    """True se a camada é RPPN / reserva particular (abortar feição inteira)."""
    n = str(camada or "").casefold().strip()
    return bool(n) and ("rppn" in n or "particular" in n)


def categoria_rppn(props: dict[str, Any]) -> bool:
    """True se a feição declara categoria RPPN (independente do nome da camada)."""
    for chave in (
        "categoria_manejo_sigla",
        "categoria_manejo",
        "sigla",
        "cd_categoria",
    ):
        val = props.get(chave)
        if val is None:
            continue
        t = str(val).casefold()
        if "rppn" in t or "particular" in t:
            return True
    return False


def camada_uc_publica(camada: str) -> bool:
    """True se a camada é UC pública (APA, ARIE, parque, reserva pública…).

    RPPN / reserva particular ficam de fora: o campo ``nome`` pode ser do
    proprietário. Mutação que remova a exclusão de RPPN deve falhar nos testes.
    """
    n = str(camada or "").casefold().strip()
    if not n:
        return False
    if camada_rppn_ou_particular(n):
        return False
    if n in {"apa", "arie"} or n.startswith("apa ") or n.startswith("arie "):
        return True
    return any(m in n for m in _MARCADORES_UC_PUBLICA)

IBRAM_FS = (
    "https://onda.ibram.df.gov.br/server/rest/services/"
    "IDE_Brasilia_Ambiental/Areas_Protegidas_DF_2025_Publico/FeatureServer"
)

FUSO_BR = ZoneInfo("America/Sao_Paulo")
# 50 m = 2 × ACCURACY_MAX_M (25 m) do GPS no aparelho — evita falso negativo
# de «encosta no vizinho» (ARQ-S04-1). Snapshot 23/11 inalterado (máx. 18,4 m).
TOLERANCIA_PADRAO_M = 50.0
BUFFER_BBOX_M = 100.0
RAIO_AP_PADRAO_M = 2000.0

HttpGet = Callable[..., Any]


class ColetaCampoError(RuntimeError):
    """Aborto da coleta (LGPD, campos proibidos, resposta inválida)."""


def _agora_brt() -> str:
    return datetime.now(tz=FUSO_BR).isoformat()


def _textos_de_props(props: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for k, v in props.items():
        out.append(str(k))
        if v is None:
            continue
        if isinstance(v, (dict, list)):
            out.append(json.dumps(v, ensure_ascii=False))
        else:
            out.append(str(v))
    return out


def _abortar_se_lgpd(props: dict[str, Any], *, contexto: str) -> None:
    achados = encontrar_cpf_cnpj_em_textos(_textos_de_props(props))
    if achados:
        raise ColetaCampoError(
            f"LGPD: CPF/CNPJ válido em {contexto}: {achados[0]}"
        )
    for proibido in ("cpf", "cnpj", "nome_proprietario", "proprietario"):
        if proibido in {str(k).lower() for k in props}:
            raise ColetaCampoError(
                f"LGPD: campo proibido '{proibido}' em {contexto}"
            )


def sanitizar_props_sicar(props: dict[str, Any], *, contexto: str) -> dict[str, Any]:
    """Mantém só campos públicos do WFS; aborta se houver campo ou PII proibido."""
    _abortar_se_lgpd(props, contexto=contexto)
    extras = set(props) - CAMPOS_SICAR_PERMITIDOS
    # GeoServer às vezes manda geometry_name / bbox auxiliares fora de properties.
    if extras:
        raise ColetaCampoError(
            f"Campo SICAR não permitido em {contexto}: {sorted(extras)}"
        )
    return {k: props[k] for k in CAMPOS_SICAR_PERMITIDOS if k in props}


def sanitizar_feature_collection(
    fc: dict[str, Any], *, contexto: str
) -> dict[str, Any]:
    feats_out: list[dict[str, Any]] = []
    for i, feat in enumerate(fc.get("features") or []):
        props = dict(feat.get("properties") or {})
        limpo = sanitizar_props_sicar(props, contexto=f"{contexto}[{i}]")
        feats_out.append(
            {
                "type": "Feature",
                "properties": limpo,
                "geometry": feat.get("geometry"),
            }
        )
    return {"type": "FeatureCollection", "features": feats_out}


def _centroide_lon_lat(geom: Any) -> tuple[float, float]:
    c = geom.centroid
    return float(c.x), float(c.y)


def _transformer_utm(lon: float, lat: float) -> tuple[Transformer, Transformer, int]:
    epsg = epsg_utm_sirgas(lon, lat)
    para = Transformer.from_crs("EPSG:4674", f"EPSG:{epsg}", always_xy=True)
    de = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4674", always_xy=True)
    return para, de, epsg


def _para_utm(geom: Any, para: Transformer) -> Any:
    return shp_transform(lambda x, y, z=None: para.transform(x, y), geom)


def expandir_bbox_m(
    geom: Any, metros: float = BUFFER_BBOX_M
) -> tuple[float, float, float, float]:
    """BBOX em EPSG:4674 expandido em ``metros`` (via UTM do centróide)."""
    lon, lat = _centroide_lon_lat(geom)
    para, de, _ = _transformer_utm(lon, lat)
    g_utm = _para_utm(geom, para)
    minx, miny, maxx, maxy = g_utm.bounds
    minx -= metros
    miny -= metros
    maxx += metros
    maxy += metros
    cantos = [
        de.transform(minx, miny),
        de.transform(minx, maxy),
        de.transform(maxx, miny),
        de.transform(maxx, maxy),
    ]
    lons = [c[0] for c in cantos]
    lats = [c[1] for c in cantos]
    return (min(lons), min(lats), max(lons), max(lats))


def envelope_raio_m(
    geom: Any, raio_m: float
) -> tuple[float, float, float, float]:
    """Envelope (minx, miny, maxx, maxy) em 4674 do buffer circular em metros."""
    lon, lat = _centroide_lon_lat(geom)
    para, de, _ = _transformer_utm(lon, lat)
    g_utm = _para_utm(geom, para)
    buf = g_utm.centroid.buffer(raio_m)
    minx, miny, maxx, maxy = buf.bounds
    cantos = [
        de.transform(minx, miny),
        de.transform(minx, maxy),
        de.transform(maxx, miny),
        de.transform(maxx, maxy),
    ]
    lons = [c[0] for c in cantos]
    lats = [c[1] for c in cantos]
    return (min(lons), min(lats), max(lons), max(lats))


def _classificar_relacao(
    imovel_utm: Any, viz_utm: Any, *, tolerancia_m: float
) -> tuple[str, float, float] | None:
    """Retorna (relacao, distancia_m, sobreposicao_m2) ou None se fora da tolerância."""
    if viz_utm.is_empty or imovel_utm.is_empty:
        return None
    inter = imovel_utm.intersection(viz_utm)
    sobre_m2 = float(inter.area) if not inter.is_empty else 0.0
    dist = float(imovel_utm.distance(viz_utm))
    contem = bool(viz_utm.covers(imovel_utm) or viz_utm.contains(imovel_utm))
    # covers com tolerância topológica: área do imóvel quase toda dentro
    if not contem and sobre_m2 > 0:
        area_im = float(imovel_utm.area)
        if area_im > 0 and (sobre_m2 / area_im) >= 0.99:
            contem = True
    if contem:
        return ("contem_o_imovel", 0.0, sobre_m2)
    if dist > tolerancia_m and sobre_m2 <= 0:
        return None
    if dist > tolerancia_m:
        return None
    if sobre_m2 > 0:
        return ("sobrepoe", dist, sobre_m2)
    return ("proximo", dist, 0.0)


def filtrar_vizinhos(
    imovel_fc: dict[str, Any],
    candidatos_fc: dict[str, Any],
    *,
    tolerancia_m: float = TOLERANCIA_PADRAO_M,
    cod_imovel: str | None = None,
) -> dict[str, Any]:
    """Filtra candidatos por distância ≤ tolerancia em UTM; anexa relacao/dist/área.

    Mutação que ignore ``tolerancia_m`` ou use fuso UTM errado deve falhar nos testes.
    """
    feats_im = list(imovel_fc.get("features") or [])
    if not feats_im:
        raise ColetaCampoError("imovel.geojson sem feições")
    geom_im = shape(feats_im[0]["geometry"])
    lon, lat = _centroide_lon_lat(geom_im)
    para, _, epsg = _transformer_utm(lon, lat)
    imovel_utm = _para_utm(geom_im, para)
    cod_alvo = cod_imovel or str(
        (feats_im[0].get("properties") or {}).get("cod_imovel") or ""
    )

    out: list[dict[str, Any]] = []
    for feat in candidatos_fc.get("features") or []:
        props_brutos = dict(feat.get("properties") or {})
        cod = str(props_brutos.get("cod_imovel") or "")
        if cod and cod == cod_alvo:
            continue
        props = sanitizar_props_sicar(
            props_brutos, contexto=f"vizinho:{cod or '?'}"
        )
        geom = feat.get("geometry")
        if not geom:
            continue
        viz_utm = _para_utm(shape(geom), para)
        classificado = _classificar_relacao(
            imovel_utm, viz_utm, tolerancia_m=float(tolerancia_m)
        )
        if classificado is None:
            continue
        relacao, dist_m, sobre_m2 = classificado
        props_out = dict(props)
        props_out["distancia_m"] = round(dist_m, 3)
        props_out["sobreposicao_m2"] = round(sobre_m2, 3)
        props_out["relacao"] = relacao
        out.append(
            {
                "type": "Feature",
                "properties": props_out,
                "geometry": mapping(shape(geom)),
            }
        )

    out.sort(
        key=lambda f: (
            0 if f["properties"].get("relacao") == "contem_o_imovel" else 1,
            float(f["properties"].get("distancia_m") or 0),
            str(f["properties"].get("cod_imovel") or ""),
        )
    )
    return {
        "type": "FeatureCollection",
        "features": out,
        "epsg_utm": epsg,
        "tolerancia_m": float(tolerancia_m),
    }


def sanitizar_ibram_props(
    props: dict[str, Any], *, camada: str, contexto: str
) -> dict[str, Any]:
    """Sanitiza props IBRAM.

    Abortar a feição inteira se a camada ou a categoria for RPPN/particular —
    independentemente de existir a chave ``nome`` (ARQ B1 / S04 r2).
    """
    _abortar_se_lgpd(props, contexto=contexto)
    if camada_rppn_ou_particular(camada) or categoria_rppn(props):
        raise ColetaCampoError(
            f"LGPD: feição RPPN/particular abortada em {contexto} (camada={camada})"
        )
    uc_publica = camada_uc_publica(camada)
    for k in props:
        kl = str(k).lower()
        if kl == "nome":
            # Público em APA/ARIE/parques/…; proibido fora de UC pública.
            if not uc_publica:
                raise ColetaCampoError(
                    f"LGPD: campo IBRAM proibido '{k}' em {contexto} (camada={camada})"
                )
            continue
        if k in CAMPOS_IBRAM_PROIBIDOS or kl in {
            "nome_uc",
            "nome_propriedade",
            "proprietario",
            "nome_proprietario",
            "cpf",
            "cnpj",
        }:
            raise ColetaCampoError(
                f"LGPD: campo IBRAM proibido '{k}' em {contexto} (camada={camada})"
            )
    limpo: dict[str, Any] = {"camada": camada}
    for k, v in props.items():
        if k in CAMPOS_IBRAM_PERMITIDOS:
            limpo[k] = v
        elif str(k).lower() == "nome" and uc_publica:
            limpo["nome"] = v
        elif str(k).lower() == "categoria_manejo_sigla":
            limpo["categoria_manejo_sigla"] = v
    # Garante chave esperada mesmo se a fonte usar outro nome.
    if "categoria_manejo_sigla" not in limpo:
        for alt in ("sigla", "categoria_manejo", "cd_categoria"):
            if alt in props and props[alt] is not None:
                limpo["categoria_manejo_sigla"] = props[alt]
                break
    return limpo


def _url_com_params(base: str, params: dict[str, Any]) -> str:
    req = httpx.Request("GET", base, params=params)
    return str(req.url)


def _http_get(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    verify: Any = True,
    http_get: HttpGet | None = None,
    timeout: float = 60.0,
) -> Any:
    if http_get is not None:
        return http_get(url, params=params, headers=headers, timeout=timeout, verify=verify)
    with httpx.Client(timeout=timeout, headers=headers or {}, verify=verify) as client:
        return client.get(url, params=params)


def buscar_imovel_wfs(
    codigo: str,
    *,
    http_get: HttpGet | None = None,
    user_agent: str = USER_AGENT_DEFAULT,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """GetFeature por cod_imovel. Retorna (geojson, meta_consulta)."""
    cod = validar_codigo(codigo)
    uf = cod[:2].lower()
    layer = f"sicar:sicar_imoveis_{uf}"
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": layer,
        "outputFormat": "application/json",
        "srsName": "EPSG:4674",
        "cql_filter": f"cod_imovel='{cod}'",
    }
    url = _url_com_params(WFS_BASE, params)
    headers = {"User-Agent": user_agent}
    consultado = _agora_brt()
    resp = _http_get(
        WFS_BASE,
        params=params,
        headers=headers,
        verify=ssl_context_sicar(),
        http_get=http_get,
    )
    status = int(getattr(resp, "status_code", 0))
    if status != 200:
        raise ColetaCampoError(f"WFS imóvel HTTP {status} para {cod}")
    data = resp.json()
    if not (data.get("features") or []):
        raise ColetaCampoError(f"WFS sem feição para {cod}")
    limpo = sanitizar_feature_collection(data, contexto="imovel")
    meta = {
        "fonte": "SICAR_WFS",
        "url": url,
        "consultado_em": consultado,
        "http_status": status,
        "features": len(limpo["features"]),
    }
    return limpo, meta


def buscar_vizinhos_bbox_wfs(
    geom: Any,
    *,
    uf: str,
    http_get: HttpGet | None = None,
    user_agent: str = USER_AGENT_DEFAULT,
) -> tuple[dict[str, Any], dict[str, Any]]:
    minx, miny, maxx, maxy = expandir_bbox_m(geom, BUFFER_BBOX_M)
    # CQL BBOX: BBOX(geo_area_imovel, minx, miny, maxx, maxy, 'EPSG:4674')
    cql = (
        f"BBOX(geo_area_imovel,{minx},{miny},{maxx},{maxy},'EPSG:4674')"
    )
    layer = f"sicar:sicar_imoveis_{uf.lower()}"
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": layer,
        "outputFormat": "application/json",
        "srsName": "EPSG:4674",
        "cql_filter": cql,
    }
    url = _url_com_params(WFS_BASE, params)
    headers = {"User-Agent": user_agent}
    consultado = _agora_brt()
    resp = _http_get(
        WFS_BASE,
        params=params,
        headers=headers,
        verify=ssl_context_sicar(),
        http_get=http_get,
    )
    status = int(getattr(resp, "status_code", 0))
    if status != 200:
        raise ColetaCampoError(f"WFS vizinhos HTTP {status}")
    data = resp.json()
    meta = {
        "fonte": "SICAR_WFS_BBOX",
        "url": url,
        "consultado_em": consultado,
        "http_status": status,
        "features": len(data.get("features") or []),
        "bbox": [minx, miny, maxx, maxy],
        "buffer_bbox_m": BUFFER_BBOX_M,
    }
    return data, meta


def buscar_areas_protegidas_ibram(
    geom: Any,
    *,
    raio_m: float = RAIO_AP_PADRAO_M,
    http_get: HttpGet | None = None,
    user_agent: str = USER_AGENT_DEFAULT,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Consulta todas as camadas do FeatureServer IBRAM no envelope do raio."""
    minx, miny, maxx, maxy = envelope_raio_m(geom, raio_m)
    headers = {"User-Agent": user_agent}
    metas: list[dict[str, Any]] = []
    consultado_svc = _agora_brt()
    resp_svc = _http_get(
        IBRAM_FS,
        params={"f": "json"},
        headers=headers,
        verify=True,
        http_get=http_get,
    )
    status_svc = int(getattr(resp_svc, "status_code", 0))
    metas.append(
        {
            "fonte": "IBRAM_FeatureServer",
            "url": _url_com_params(IBRAM_FS, {"f": "json"}),
            "consultado_em": consultado_svc,
            "http_status": status_svc,
            "features": 0,
        }
    )
    if status_svc != 200:
        raise ColetaCampoError(f"IBRAM FeatureServer HTTP {status_svc}")
    svc = resp_svc.json()
    layers = list(svc.get("layers") or [])
    feats_out: list[dict[str, Any]] = []
    envelope = {
        "xmin": minx,
        "ymin": miny,
        "xmax": maxx,
        "ymax": maxy,
        "spatialReference": {"wkid": 4674},
    }
    for layer in layers:
        lid = layer.get("id")
        nome_camada = str(layer.get("name") or f"layer_{lid}")
        query_url = f"{IBRAM_FS}/{lid}/query"
        params = {
            "f": "geojson",
            "where": "1=1",
            "outFields": "*",
            "outSR": 4674,
            "geometryType": "esriGeometryEnvelope",
            "geometry": json.dumps(envelope, separators=(",", ":")),
            "spatialRel": "esriSpatialRelIntersects",
            "returnGeometry": "true",
        }
        consultado = _agora_brt()
        resp = _http_get(
            query_url,
            params=params,
            headers=headers,
            verify=True,
            http_get=http_get,
        )
        status = int(getattr(resp, "status_code", 0))
        n = 0
        if status == 200:
            body = resp.json()
            for i, feat in enumerate(body.get("features") or []):
                props = dict(feat.get("properties") or {})
                limpo = sanitizar_ibram_props(
                    props, camada=nome_camada, contexto=f"ibram:{nome_camada}[{i}]"
                )
                feats_out.append(
                    {
                        "type": "Feature",
                        "properties": limpo,
                        "geometry": feat.get("geometry"),
                    }
                )
                n += 1
        metas.append(
            {
                "fonte": "IBRAM_layer",
                "camada": nome_camada,
                "url": _url_com_params(query_url, params),
                "consultado_em": consultado,
                "http_status": status,
                "features": n,
            }
        )
    return {"type": "FeatureCollection", "features": feats_out}, metas


def coletar_campo(
    *,
    snapshot_id: str,
    codigo: str,
    root: Path,
    tolerancia_m: float = TOLERANCIA_PADRAO_M,
    raio_ap_m: float = RAIO_AP_PADRAO_M,
    http_get: HttpGet | None = None,
    user_agent: str = USER_AGENT_DEFAULT,
) -> Path:
    """Coleta e grava apenas em ``data/snapshots/<id>/campo/``."""
    cod = validar_codigo(codigo)
    out_dir = Path(root) / "data" / "snapshots" / snapshot_id / "campo"
    out_dir.mkdir(parents=True, exist_ok=True)

    imovel_fc, meta_imovel = buscar_imovel_wfs(
        cod, http_get=http_get, user_agent=user_agent
    )
    geom = shape(imovel_fc["features"][0]["geometry"])
    uf = str(imovel_fc["features"][0]["properties"].get("uf") or cod[:2])

    bbox_fc, meta_bbox = buscar_vizinhos_bbox_wfs(
        geom, uf=uf, http_get=http_get, user_agent=user_agent
    )
    # Sanitiza candidatos antes do filtro (abort cedo se PII).
    for i, feat in enumerate(bbox_fc.get("features") or []):
        props = dict(feat.get("properties") or {})
        extras = set(props) - CAMPOS_SICAR_PERMITIDOS
        if extras:
            raise ColetaCampoError(
                f"Campo SICAR não permitido em bbox[{i}]: {sorted(extras)}"
            )
        _abortar_se_lgpd(props, contexto=f"bbox[{i}]")

    vizinhos = filtrar_vizinhos(
        imovel_fc,
        bbox_fc,
        tolerancia_m=tolerancia_m,
        cod_imovel=cod,
    )
    ap_fc, metas_ap = buscar_areas_protegidas_ibram(
        geom, raio_m=raio_ap_m, http_get=http_get, user_agent=user_agent
    )

    (out_dir / "imovel.geojson").write_text(
        json.dumps(imovel_fc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "vizinhos.geojson").write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": vizinhos["features"]},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (out_dir / "areas_protegidas.geojson").write_text(
        json.dumps(ap_fc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    coleta = {
        "snapshot_id": snapshot_id,
        "cod_imovel": cod,
        "tolerancia_m": float(tolerancia_m),
        "raio_ap_m": float(raio_ap_m),
        "nota_arquiteto": (
            "tolerancia_m=50 (2×ACCURACY_MAX_M) — padrão ARQ-S04-1; "
            "snapshot 2026-11-23 inalterado (vizinhos ≤18,4 m)."
        ),
        "epsg_utm": vizinhos.get("epsg_utm"),
        "consultas": [meta_imovel, meta_bbox, *metas_ap],
        "contagens": {
            "imovel": len(imovel_fc["features"]),
            "vizinhos_bbox_brutos": meta_bbox.get("features"),
            "vizinhos_filtrados": len(vizinhos["features"]),
            "areas_protegidas": len(ap_fc["features"]),
        },
    }
    (out_dir / "coleta.json").write_text(
        json.dumps(coleta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # snapshot.json do recorte de campo (para montar/verificar desta pasta).
    snap_dir = out_dir.parent
    props0 = imovel_fc["features"][0]["properties"]
    meta_snap = {
        "snapshot_id": snapshot_id,
        "municipio": {
            "nome": props0.get("municipio") or "Brasília",
            "uf": uf,
            "cod_municipio_ibge": str(props0.get("cod_municipio_ibge") or "5300108"),
        },
        "srid_padrao_suposto": 4674,
        "arquivos": [
            "campo/imovel.geojson",
            "campo/vizinhos.geojson",
            "campo/areas_protegidas.geojson",
            "campo/coleta.json",
        ],
        "proibidos": [],
        "nota": (
            "Recorte de campo (additive). SNAPSHOT_ID da API permanece o de Sorriso. "
            "tolerancia_m=50 (ARQ-S04-1)."
        ),
    }
    (snap_dir / "snapshot.json").write_text(
        json.dumps(meta_snap, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return out_dir


def carregar_cassete_http(cassete: dict[str, Any]) -> HttpGet:
    """Monta http_get que responde a partir de um dicionário de cassetes (sem rede).

    Formato: ``{"respostas": [{"match": "substring", "status": 200, "body": {...}}, ...]}``
    A primeira entrada cujo ``match`` aparece na URL (decodificada) vence.
    """
    respostas = list(cassete.get("respostas") or [])

    def http_get(
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 60.0,
        verify: Any = True,
    ) -> Any:
        del headers, timeout, verify
        full = _url_com_params(url, params or {}) if params else url
        full_dec = unquote(full)
        for item in respostas:
            chave = str(item.get("match") or "")
            if chave and (chave in full or chave in full_dec):
                body = item.get("body")
                status = int(item.get("status") or 200)

                class _Resp:
                    status_code = status

                    def json(self) -> Any:
                        return body

                return _Resp()
        raise ColetaCampoError(f"cassete sem resposta para URL: {full[:200]}")

    return http_get
