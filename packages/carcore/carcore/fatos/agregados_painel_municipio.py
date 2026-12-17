"""Agregados municipais do painel d3-3 (IBAMA, PRODES, DETER) com regra espacial."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import (
    LIMIAR_INTERSECAO_HA,
    sql_area_ha_utm,
    sql_geom_valida_4674,
)
from carcore.fatos.r5_prodes import PRODES_AMZ, PRODES_CERRADO
from carcore.fatos.r6_deter import DETER_AMZ, DETER_CERRADO
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO
from carcore.fatos.r8_ibama import (
    TB_MUN_ARQUIVO,
    classificar_geom_termo_no_municipio,
    resumir_termos,
    vigente,
)
from carcore.fontes.ibama import ler_embargos
from carcore.snapshot_arquivos import resolver_arquivo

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
        if nome.endswith(("_imoveis.geojson", "imoveis.geojson")):
            return str(nome)
    return "sorriso_imoveis.geojson"


def _carregar_limite_municipio(
    con: Any,
    snap_dir: Path,
    *,
    cod_municipio_ibge: str,
) -> None:
    g = sql_geom_valida_4674("geom")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE limite_municipio AS
        SELECT {g} AS geom
        FROM ST_Read(?)
        WHERE CAST(geocodigo AS VARCHAR) = ?
        """,
        [str(snap_dir / TB_MUN_ARQUIVO), str(cod_municipio_ibge)],
    )


def _carregar_uniao_imoveis(
    con: Any,
    snap_dir: Path,
    *,
    cod_municipio_ibge: str,
    imoveis_geojson: str,
) -> None:
    g = sql_geom_valida_4674("geom")
    con.execute(
        f"""
        CREATE OR REPLACE TABLE imovel AS
        SELECT cod_imovel, {g} AS geom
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
    con: Any,
    snap_dir: Path,
    *,
    ano: int,
    limite_tabela: str = "limite_municipio",
) -> float:
    area_clip = sql_area_ha_utm(
        "geom", ref_geom_expr=f"(SELECT geom FROM {limite_tabela})"
    )
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr=f"(SELECT geom FROM {limite_tabela})",
    )
    unions: list[str] = []
    for nome, produto in (
        (PRODES_AMZ, "PRODES_AMZ"),
        (PRODES_CERRADO, "PRODES_CERRADO"),
    ):
        g = sql_geom_valida_4674("geom")
        con.execute(
            f"""
            CREATE OR REPLACE TABLE prodes_{produto} AS
            SELECT
              CAST(uuid AS VARCHAR) AS uuid,
              CAST(year AS INTEGER) AS ano,
              {g} AS geom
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
          FROM prodes p, {limite_tabela} u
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
    con: Any,
    snap_dir: Path,
    *,
    corte_iso: str,
    corte_ate_iso: str | None = None,
    limite_tabela: str = "limite_municipio",
) -> tuple[int, float]:
    area_clip = sql_area_ha_utm(
        "geom", ref_geom_expr=f"(SELECT geom FROM {limite_tabela})"
    )
    area_uniao = sql_area_ha_utm(
        "ST_MakeValid(ST_Union_Agg(geom))",
        ref_geom_expr=f"(SELECT geom FROM {limite_tabela})",
    )
    for nome, produto in (
        (DETER_AMZ, "DETER_AMZ"),
        (DETER_CERRADO, "DETER_CERRADO"),
    ):
        params: list[Any] = [str(snap_dir / nome), corte_iso]
        filtro_ate = ""
        if corte_ate_iso:
            filtro_ate = " AND CAST(view_date AS DATE) <= ?"
            params.append(corte_ate_iso)
        g = sql_geom_valida_4674("geom")
        con.execute(
            f"""
            CREATE OR REPLACE TABLE deter_{produto} AS
            SELECT
              CAST(gid AS VARCHAR) AS gid,
              CAST(view_date AS DATE) AS view_date,
              {g} AS geom
            FROM ST_Read(?)
            WHERE upper(CAST(classname AS VARCHAR)) LIKE 'DESMATAMENTO%'
              AND CAST(view_date AS DATE) >= ?{filtro_ate}
            """,
            params,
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
          FROM deter d, {limite_tabela} u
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

    arq_ibama = resolver_arquivo(
        snap_dir,
        sufixo="_lista_permitida.json",
        padroes_fallback=("ibama_embargos_sorriso_lista_permitida.json",),
    )
    regs = ler_embargos(snap_dir, arquivo=arq_ibama)
    resumo_r8 = resumir_termos(
        regs, mun_geojson=mun_geo, geocodigo=str(cod_municipio_ibge)
    )
    vigentes = sum(1 for r in regs if vigente(r))
    # Cartão d3-3 / referencias-video: vigentes com geometria de polígono (R8),
    # não contagem de imóveis com cruzamento (isso fica em imovel_fato / triagem).
    vigentes_poligono = sum(
        1
        for r in regs
        if vigente(r)
        and classificar_geom_termo_no_municipio(
            r, mun_geojson=mun_geo, geocodigo=str(cod_municipio_ibge)
        )
        == "poligono"
    )

    con = connect()
    try:
        _carregar_uniao_imoveis(
            con,
            snap_dir,
            cod_municipio_ibge=cod_municipio_ibge,
            imoveis_geojson=wfs,
        )
        _carregar_limite_municipio(
            con, snap_dir, cod_municipio_ibge=cod_municipio_ibge
        )
        area_prodes = _area_prodes_ano_no_limite(con, snap_dir, ano=ANO_PRODES_FIM)
        deter_de = date(2026, 1, 1)
        deter_ate = date(2026, 12, 31)
        n_deter, area_deter = _agregado_deter(
            con,
            snap_dir,
            corte_iso=deter_de.isoformat(),
            corte_ate_iso=deter_ate.isoformat(),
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
            "corte_view_date": f"{deter_de.isoformat()}–{deter_ate.isoformat()}",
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