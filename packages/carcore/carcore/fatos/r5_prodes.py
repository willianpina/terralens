"""R5: PRODES Amazônia Legal + Cerrado, year 2020–2025; polígono repetido conta 1×."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import (
    LIMIAR_INTERSECAO_HA,
    sql_area_ha_utm,
    sql_geom_valida_4674,
)
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO

PRODES_AMZ = "tb_yearly_deforestation.geojson"
PRODES_CERRADO = "tb_prodes-cerrado-nb.geojson"


def _carregar_prodes(con: Any, snap_dir: Path) -> None:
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
              ST_MakeValid(geom) AS geom,
              '{produto}' AS produto
            FROM ST_Read(?)
            WHERE CAST(year AS INTEGER) BETWEEN ? AND ?
            """,
            [str(snap_dir / nome), ANO_PRODES_INICIO, ANO_PRODES_FIM],
        )
    con.execute(
        """
        CREATE OR REPLACE TABLE prodes AS
        SELECT * FROM prodes_PRODES_AMZ
        UNION ALL
        SELECT * FROM prodes_PRODES_CERRADO
        """
    )


def _componentes_conexos(
    con: Any, itens: list[dict[str, Any]]
) -> list[list[dict[str, Any]]]:
    """Deduplica só ENTRE camadas (produtos), nunca polígonos da mesma camada.

    R5: repetidos entre PRODES_AMZ e PRODES_CERRADO que se tocam no mesmo ano
    contam uma vez. Polígonos da mesma camada que só encostam na borda
    permanecem eventos distintos.
    """
    n = len(itens)
    if n == 0:
        return []
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    for i in range(n):
        for j in range(i + 1, n):
            if itens[i]["produto"] == itens[j]["produto"]:
                continue  # mesma camada: não fundir
            hit = con.execute(
                "SELECT ST_Intersects(ST_GeomFromText(?), ST_GeomFromText(?))",
                [itens[i]["wkt"], itens[j]["wkt"]],
            ).fetchone()[0]
            if hit:
                union(i, j)

    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for i, item in enumerate(itens):
        groups[find(i)].append(item)
    return list(groups.values())


def contar_poligonos_por_imovel(
    snap_dir: Path,
    codigos: list[str],
    *,
    imoveis_geojson: str = "sorriso_imoveis.geojson",
) -> dict[str, int]:
    """Conta eventos PRODES que intersectam cada CAR (>0,01 ha).

    Dedup entre camadas: geometrias que se tocam no mesmo ano contam uma vez
    (componentes conexos). A referência de 18/11 usava área+ano; ver
    `diff_dedup_area_ano_vs_geometria` quando divergir.
    """
    if not codigos:
        return {}
    snap_dir = Path(snap_dir)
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
        _carregar_prodes(con, snap_dir)
        area_sql = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, p.geom))",
            ref_geom_expr="a.geom",
        )
        rows = con.execute(
            f"""
            SELECT
              a.cod_imovel,
              p.produto,
              p.uuid,
              p.ano,
              ST_AsText(ST_MakeValid(ST_Intersection(a.geom, p.geom))) AS wkt,
              ({area_sql}) AS ha
            FROM alvo a
            JOIN prodes p ON ST_Intersects(a.geom, p.geom)
            """
        ).fetchall()
        by: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
        for cod, produto, uuid, ano, wkt, ha in rows:
            if float(ha) <= LIMIAR_INTERSECAO_HA:
                continue
            by[(str(cod), int(ano))].append(
                {
                    "produto": str(produto),
                    "uuid": str(uuid),
                    "wkt": str(wkt),
                    "ha": float(ha),
                }
            )
        counts: dict[str, int] = {c: 0 for c in codigos}
        for (cod, _ano), itens in by.items():
            counts[cod] = counts.get(cod, 0) + len(
                _componentes_conexos(con, itens)
            )
        return counts
    finally:
        con.close()


def contar_por_area_ano(
    snap_dir: Path,
    codigos: list[str],
    *,
    imoveis_geojson: str = "sorriso_imoveis.geojson",
) -> dict[str, int]:
    """Dedup antiga (área+ano, 4 casas) — só para diff com a regra geométrica."""
    if not codigos:
        return {}
    snap_dir = Path(snap_dir)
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
        _carregar_prodes(con, snap_dir)
        area_sql = sql_area_ha_utm(
            "ST_MakeValid(ST_Intersection(a.geom, p.geom))",
            ref_geom_expr="a.geom",
        )
        rows = con.execute(
            f"""
            WITH hits AS (
              SELECT
                a.cod_imovel,
                p.ano,
                ({area_sql}) AS ha
              FROM alvo a
              JOIN prodes p ON ST_Intersects(a.geom, p.geom)
            ),
            ok AS (
              SELECT * FROM hits WHERE ha > {LIMIAR_INTERSECAO_HA}
            ),
            dedup AS (
              SELECT DISTINCT cod_imovel, ano, round(ha, 4) AS ha4 FROM ok
            )
            SELECT a.cod_imovel, coalesce(d.n, 0) AS n
            FROM alvo a
            LEFT JOIN (
              SELECT cod_imovel, count(*) AS n FROM dedup GROUP BY 1
            ) d ON a.cod_imovel = d.cod_imovel
            """
        ).fetchall()
        return {str(cod): int(n) for cod, n in rows}
    finally:
        con.close()


def diff_dedup_area_ano_vs_geometria(
    snap_dir: Path,
    codigos: list[str],
) -> list[dict[str, Any]]:
    """Diff por imóvel (sem nomes): área+ano × geometria. Vazio se iguais."""
    area = contar_por_area_ano(snap_dir, codigos)
    geo = contar_poligonos_por_imovel(snap_dir, codigos)
    out: list[dict[str, Any]] = []
    for cod in sorted(set(area) | set(geo)):
        a, g = area.get(cod, 0), geo.get(cod, 0)
        if a != g:
            # Só sufixo do código — sem expor identificador completo em logs de diff.
            out.append(
                {
                    "cod_sufixo": cod[-12:],
                    "area_ano": a,
                    "geometria": g,
                    "delta": g - a,
                }
            )
    return out
