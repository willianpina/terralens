"""Agregados municipais do painel d3-3 (IBAMA, PRODES, DETER) com regra espacial."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.imovel_fato import _termos_ibama_por_imovel
from carcore.fatos.r4_area import LIMIAR_INTERSECAO_HA, sql_area_ha_utm
from carcore.fatos.r5_prodes import PRODES_AMZ, PRODES_CERRADO
from carcore.fatos.r6_deter import DETER_AMZ, DETER_CERRADO
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO, data_corte_deter
from carcore.fatos.r8_ibama import TB_MUN_ARQUIVO, resumir_termos, vigente
from carcore.fontes.ibama import ler_embargos
from carcore.fontes.wfs_sicar import imoveis_por_municipio

_FONTE_IBAMA = "IBAMA — termos de embargo (lista permitida)"
_FONTE_PRODES = "INPE — PRODES"
_FONTE_DETER = "INPE — DETER"
_AVISO_INDICIO = (
    "Indício a partir de bases públicas; não é parecer nem decisão do órgão."
)


def geojson_wfs_municipio(snap_dir: Path) -> str:
    snap_dir = Path(snap_dir)
    meta = json.loads((snap_dir / "snapshot.json").read_text(encoding="utf-8"))
    for nome in meta.get("arquivos", []):
        if nome.endswith("_imoveis.geojson") or nome.endswith("imoveis.geojson"):
            return str(nome)
    return "sorriso_imoveis.geojson"


def _carregar_uniao_imoveis(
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


def _area_prodes_ano_no_limite(
    con: Any, snap_dir: Path, *, ano: int
) -> float:
    area_clip = sql_area_ha_utm("geom", ref_geom_expr="(SELECT geom FROM uniao_imoveis)")
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr="(SELECT geom FROM uniao_imoveis)",
    )
    unions: list[str] = []
    for nome, produto in (
        (PRODES_AMZ, "PRODES_AMZ"),
        (PRODES_CERRADO, "PRODES_CERRADO"),
    ):
        con.execute(
            f"""
            CREATE OR REPLACE TABLE prodes_{produto} AS
            SELECT
              CAST(uuid AS VARCHAR) AS uuid,
              CAST(year AS INTEGER) AS ano,
              ST_MakeValid(geom) AS geom
            FROM ST_Read(?)
            WHERE CAST(year AS INTEGER) = ?
            """,
            [str(snap_dir / nome), int(ano)],
        )
        unions.append(f"SELECT geom FROM prodes_{produto}")
    prodes_sql = " UNION ALL ".join(unions)
    valor = con.execute(
        f"""
        WITH prodes AS ({prodes_sql}),
        clip AS (
          SELECT ST_MakeValid(ST_Intersection(p.geom, u.geom)) AS geom
          FROM prodes p, uniao_imoveis u
          WHERE ST_Intersects(p.geom, u.geom)
        ),
        ranked AS (
          SELECT geom, ({area_clip}) AS ha
          FROM clip
          WHERE NOT ST_IsEmpty(geom)
        ),
        ok AS (
          SELECT * FROM ranked WHERE ha > {LIMIAR_INTERSECAO_HA}
        )
        SELECT coalesce(({area_uniao}), 0) FROM ok
        """
    ).fetchone()[0]
    return round(float(valor), 1)


def _agregado_deter(
    con: Any, snap_dir: Path, *, corte_iso: str
) -> tuple[int, float]:
    area_clip = sql_area_ha_utm("geom", ref_geom_expr="(SELECT geom FROM uniao_imoveis)")
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr="(SELECT geom FROM uniao_imoveis)",
    )
    for nome, produto in (
        (DETER_AMZ, "DETER_AMZ"),
        (DETER_CERRADO, "DETER_CERRADO"),
    ):
        con.execute(
            f"""
            CREATE OR REPLACE TABLE deter_{produto} AS
            SELECT
              CAST(gid AS VARCHAR) AS gid,
              CAST(view_date AS DATE) AS view_date,
              ST_MakeValid(geom) AS geom
            FROM ST_Read(?)
            WHERE upper(CAST(classname AS VARCHAR)) LIKE 'DESMATAMENTO%'
              AND CAST(view_date AS DATE) >= ?
            """,
            [str(snap_dir / nome), corte_iso],
        )
    n_alertas, area_ha = con.execute(
        f"""
        WITH deter AS (
          SELECT gid, geom FROM deter_DETER_AMZ
          UNION ALL
          SELECT gid, geom FROM deter_DETER_CERRADO
        ),
        clip AS (
          SELECT d.gid,
            ST_MakeValid(ST_Intersection(d.geom, u.geom)) AS geom
          FROM deter d, uniao_imoveis u
          WHERE ST_Intersects(d.geom, u.geom)
        ),
        ranked AS (
          SELECT gid, geom, ({area_clip}) AS ha
          FROM clip
          WHERE NOT ST_IsEmpty(geom)
        ),
        ok AS (
          SELECT * FROM ranked WHERE ha > {LIMIAR_INTERSECAO_HA}
        )
        SELECT
          count(DISTINCT gid),
          coalesce(({area_uniao}), 0)
        FROM ok
        """
    ).fetchone()
    return int(n_alertas), round(float(area_ha), 2)


def calcular_agregados_painel(
    snap_dir: Path,
    *,
    cod_municipio_ibge: str,
    imoveis_geojson: str | None = None,
) -> dict[str, Any]:
    """Calcula blocos ibama / prodes_2025 / deter_2026 para o resumo municipal."""
    snap_dir = Path(snap_dir)
    wfs = imoveis_geojson or geojson_wfs_municipio(snap_dir)
    mun_geo = snap_dir / TB_MUN_ARQUIVO
    data_snap = snap_dir.name

    regs = ler_embargos(snap_dir)
    resumo_r8 = resumir_termos(
        regs, mun_geojson=mun_geo, geocodigo=str(cod_municipio_ibge)
    )
    vigentes = sum(1 for r in regs if vigente(r))

    codigos = [i["cod_imovel"] for i in imoveis_por_municipio(snap_dir, cod_municipio_ibge)]
    relacao = _termos_ibama_por_imovel(snap_dir, codigos)
    vigentes_poligono = sum(1 for c in codigos if (relacao.get(c) or "").strip())

    con = connect()
    try:
        _carregar_uniao_imoveis(
            con,
            snap_dir,
            cod_municipio_ibge=cod_municipio_ibge,
            imoveis_geojson=wfs,
        )
        area_prodes = _area_prodes_ano_no_limite(con, snap_dir, ano=ANO_PRODES_FIM)
        corte = data_corte_deter()
        n_deter, area_deter = _agregado_deter(
            con, snap_dir, corte_iso=corte.isoformat()
        )
    finally:
        con.close()

    return {
        "ibama": {
            "termos": int(resumo_r8["total"]),
            "vigentes": int(vigentes),
            "vigentes_com_poligono": int(vigentes_poligono),
            "regra": "R8",
            "fonte": _FONTE_IBAMA,
            "data_referencia": data_snap,
            "aviso": _AVISO_INDICIO,
        },
        "prodes_2025": {
            "area_ha_no_limite": area_prodes,
            "ano": ANO_PRODES_FIM,
            "janela": f"{ANO_PRODES_INICIO}–{ANO_PRODES_FIM}",
            "regra": "R5",
            "fonte": _FONTE_PRODES,
            "data_referencia": data_snap,
            "aviso": _AVISO_INDICIO,
        },
        "deter_2026": {
            "alertas": int(n_deter),
            "area_ha_uniao": area_deter,
            "corte_view_date": corte.isoformat(),
            "regra": "R6",
            "fonte": _FONTE_DETER,
            "data_referencia": data_snap,
            "aviso": _AVISO_INDICIO,
        },
    }


def somar_fatos_imovel_coerencia(
    con: Any,
    *,
    cod_municipio_ibge: str,
) -> dict[str, int]:
    """Totais a partir de imovel_fato (contagens por imóvel)."""
    base = (
        "SELECT f.valor FROM imovel_fato f "
        "JOIN imovel i ON i.cod_imovel = f.cod_imovel "
        "WHERE i.cod_municipio_ibge = ? AND f.tipo_fato = ?"
    )
    prodes = con.execute(base, [cod_municipio_ibge, "prodes_2020_2025_poligonos_intersectantes"]).fetchall()
    deter = con.execute(base, [cod_municipio_ibge, "deter_2024_2026_desmatamento_intersectante"]).fetchall()
    ibama = con.execute(base, [cod_municipio_ibge, "termos_ibama_relacao_geometrica"]).fetchall()

    def soma_int(rows: list[tuple[str]]) -> int:
        total = 0
        for (valor,) in rows:
            if valor in (None, "", "não informado"):
                continue
            total += int(float(str(valor).replace(",", ".")))
        return total

    return {
        "soma_prodes_poligonos": soma_int(prodes),
        "soma_deter_alertas": soma_int(deter),
        "imoveis_com_ibama_geom": sum(
            1 for (v,) in ibama if v and str(v).strip() and v != "não informado"
        ),
    }