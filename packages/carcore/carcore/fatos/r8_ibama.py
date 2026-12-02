"""R8: classificação geométrica dos termos de embargo do IBAMA."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Literal

from carcore.db import connect

TipoGeomIbama = Literal["poligono", "ponto", "sem localização", "aproximado"]

COD_SORRISO_IBGE = "5107925"
TB_MUN_ARQUIVO = "tb_mun.geojson"


def casas_decimais_texto(valor: Any) -> int | None:
    """Conta casas no texto original da fonte — nunca a partir de float."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, float):
        raise TypeError(
            "casas decimais R8: use o texto original da fonte, não float"
        )
    s = str(valor).strip()
    if "." not in s:
        return 0
    return len(s.split(".", 1)[1])


def _ponto_dentro_municipio(
    lon: float,
    lat: float,
    *,
    mun_geojson: Path,
    geocodigo: str = COD_SORRISO_IBGE,
) -> bool:
    con = connect()
    try:
        row = con.execute(
            """
            SELECT ST_Contains(geom, ST_Point(?, ?))
            FROM ST_Read(?)
            WHERE CAST(geocodigo AS VARCHAR) = ?
            """,
            [lon, lat, str(mun_geojson), str(geocodigo)],
        ).fetchone()
    finally:
        con.close()
    if row is None:
        raise ValueError(f"Município {geocodigo} ausente em {mun_geojson}")
    return bool(row[0])


def classificar_geom_termo(
    reg: dict[str, Any],
    *,
    dentro_municipio: bool | None = None,
) -> TipoGeomIbama:
    """Polígono se houver GEOM; senão ponto / sem localização / aproximado (R8).

    Ordem (sem polígono): 0,0 ou fora do município → «sem localização»;
    senão latitude ou longitude com até 3 casas no texto → «aproximado»;
    senão «ponto».
    """
    geom = reg.get("GEOM_AREA_EMBARGADA")
    if geom is not None and str(geom).strip():
        return "poligono"

    lat, lon = reg.get("NUM_LATITUDE_TAD"), reg.get("NUM_LONGITUDE_TAD")
    if lat is None or lon is None or lat == "" or lon == "":
        return "sem localização"
    try:
        flat, flon = float(lat), float(lon)
    except (TypeError, ValueError):
        return "sem localização"
    if flat == 0.0 and flon == 0.0:
        return "sem localização"

    if dentro_municipio is False:
        return "sem localização"
    if dentro_municipio is None:
        raise ValueError(
            "R8: informe dentro_municipio (tb_mun) para classificar ponto"
        )

    dplat, dplon = casas_decimais_texto(lat), casas_decimais_texto(lon)
    if dplat is None or dplon is None:
        return "sem localização"
    if dplat <= 3 or dplon <= 3:
        return "aproximado"
    return "ponto"


def classificar_geom_termo_no_municipio(
    reg: dict[str, Any],
    *,
    mun_geojson: Path,
    geocodigo: str = COD_SORRISO_IBGE,
) -> TipoGeomIbama:
    """Classifica usando `tb_mun` (ST_Contains) para o teste de fora do município."""
    geom = reg.get("GEOM_AREA_EMBARGADA")
    if geom is not None and str(geom).strip():
        return "poligono"

    lat, lon = reg.get("NUM_LATITUDE_TAD"), reg.get("NUM_LONGITUDE_TAD")
    if lat is None or lon is None or lat == "":
        return "sem localização"
    if lon == "":
        return "sem localização"
    try:
        flat, flon = float(lat), float(lon)
    except (TypeError, ValueError):
        return "sem localização"
    if flat == 0.0 and flon == 0.0:
        return "sem localização"

    dentro = _ponto_dentro_municipio(
        flon, flat, mun_geojson=mun_geojson, geocodigo=geocodigo
    )
    return classificar_geom_termo(reg, dentro_municipio=dentro)


def vigente(reg: dict[str, Any]) -> bool:
    """Vigente = SIT_CANCELADO='N' e sem DAT_DESEMBARGO."""
    if str(reg.get("SIT_CANCELADO") or "").strip().upper() != "N":
        return False
    des = reg.get("DAT_DESEMBARGO")
    return des is None or str(des).strip() == ""


def resumir_termos(
    regs: list[dict[str, Any]],
    *,
    mun_geojson: Path | None = None,
    geocodigo: str = COD_SORRISO_IBGE,
) -> dict[str, Any]:
    if mun_geojson is None:
        raise ValueError("R8: mun_geojson (tb_mun) é obrigatório para resumir")

    tipos = Counter(
        classificar_geom_termo_no_municipio(
            r, mun_geojson=mun_geojson, geocodigo=geocodigo
        )
        for r in regs
    )
    sem_poligono = (
        tipos["ponto"] + tipos["sem localização"] + tipos["aproximado"]
    )
    return {
        "total": len(regs),
        "poligono": tipos["poligono"],
        "ponto": tipos["ponto"],
        "sem_localizacao": tipos["sem localização"],
        "aproximado": tipos["aproximado"],
        "sem_poligono": sem_poligono,
        "vigentes": sum(1 for r in regs if vigente(r)),
    }


def listar_sem_poligono_por_num_tad(
    regs: list[dict[str, Any]],
    *,
    mun_geojson: Path,
    geocodigo: str = COD_SORRISO_IBGE,
) -> list[dict[str, Any]]:
    """Lista NUM_TAD + tipo (sem nomes/CPF) — para diff se a referência não bater."""
    out: list[dict[str, Any]] = []
    for r in regs:
        tipo = classificar_geom_termo_no_municipio(
            r, mun_geojson=mun_geojson, geocodigo=geocodigo
        )
        if tipo == "poligono":
            continue
        out.append({"NUM_TAD": r.get("NUM_TAD"), "tipo": tipo})
    out.sort(key=lambda x: (str(x["tipo"]), str(x["NUM_TAD"])))
    return out
