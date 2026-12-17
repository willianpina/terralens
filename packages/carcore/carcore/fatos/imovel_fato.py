"""Materializa fatos por imóvel (imovel_fato) e linhas no formato da triagem."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.fatos.r4_area import (
    LIMIAR_INTERSECAO_HA,
    sql_area_ha_utm,
    sql_geom_valida_4674,
)
from carcore.fatos.r5_prodes import contar_poligonos_por_imovel
from carcore.fatos.r6_deter import contar_alertas_por_imovel
from carcore.fatos.r7_corte import meta_corte
from carcore.fatos.r8_ibama import (
    TB_MUN_ARQUIVO,
    classificar_geom_termo_no_municipio,
    vigente,
)
from carcore.fatos.agregados_painel_municipio import geojson_wfs_municipio
from carcore.fatos.r11_ausente import valor_r11
from carcore.fontes.ibama import ler_embargos
from carcore.snapshot_arquivos import resolver_arquivo
from carcore.fontes.wfs_sicar import imoveis_por_municipio

COD_SORRISO = "5107925"


def _cod_municipio_snapshot(snap_dir: Path, cod_municipio_ibge: str | None) -> str:
    if cod_municipio_ibge:
        return str(cod_municipio_ibge)
    meta_path = Path(snap_dir) / "snapshot.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        ibge = (meta.get("municipio") or {}).get("cod_municipio_ibge")
        if ibge:
            return str(ibge)
    return COD_SORRISO


def _app_ha_por_imovel(snap_dir: Path) -> dict[str, float]:
    path = Path(snap_dir) / "wfs" / "app_recompor_por_imovel.csv"
    out: dict[str, float] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cod = (row.get("cod") or "").strip()
            if not cod:
                continue
            out[cod] = float(row.get("a") or 0)
    return out


def _sobreposicoes_por_imovel(snap_dir: Path) -> dict[str, list[dict[str, str]]]:
    arq = resolver_arquivo(
        snap_dir, sufixo="_sobrep.csv", padroes_fallback=("sorriso_sobrep.csv",)
    )
    path = Path(snap_dir) / arq
    by: dict[str, list[dict[str, str]]] = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cod = (row.get("registro_car") or "").strip()
            origem = (row.get("origem") or "").strip()
            if not cod or not origem:
                continue
            by[cod].append(
                {
                    "origem": origem,
                    "area_de_conflito": (row.get("area_de_conflito") or "").strip(),
                    "descricao": (row.get("descricao") or "").strip(),
                }
            )
    return by


def formatar_sobreposicoes(linhas: list[dict[str, str]]) -> str:
    partes: list[str] = []
    for ln in linhas:
        origem = ln["origem"]
        area = ln["area_de_conflito"]
        if area:
            partes.append(f"{origem}: {area} ha")
        else:
            partes.append(origem)
    return " | ".join(partes)


def embargo_sicar_area_ha(linhas: list[dict[str, str]]) -> float:
    total = 0.0
    for ln in linhas:
        if ln["origem"].upper() != "ÁREAS EMBARGADAS SOBREPOSIÇÃO":
            continue
        if not ln["area_de_conflito"]:
            continue
        total += float(ln["area_de_conflito"])
    return total


def _embargos_com_geom(
    snap_dir: Path,
    *,
    tipos_ok: frozenset[str],
    cod_municipio_ibge: str | None = None,
) -> list[tuple[str, str, str, str | None, float | None, float | None]]:
    """Vigentes cujo tipo R8 está em `tipos_ok`, com WKT ou lat/lon."""
    ibge = _cod_municipio_snapshot(snap_dir, cod_municipio_ibge)
    mun = Path(snap_dir) / TB_MUN_ARQUIVO
    rows: list[tuple[str, str, str, str | None, float | None, float | None]] = []
    arq_ibama = resolver_arquivo(
        snap_dir,
        sufixo="_lista_permitida.json",
        padroes_fallback=("ibama_embargos_sorriso_lista_permitida.json",),
    )
    for r in ler_embargos(snap_dir, arquivo=arq_ibama):
        if not vigente(r):
            continue
        tipo = classificar_geom_termo_no_municipio(
            r, mun_geojson=mun, geocodigo=ibge
        )
        if tipo not in tipos_ok:
            continue
        geom = r.get("GEOM_AREA_EMBARGADA")
        if geom is not None and str(geom).strip():
            rows.append(
                (
                    str(r.get("NUM_TAD")),
                    str(r.get("SER_TAD") or ""),
                    tipo,
                    str(geom).strip(),
                    None,
                    None,
                )
            )
        else:
            rows.append(
                (
                    str(r.get("NUM_TAD")),
                    str(r.get("SER_TAD") or ""),
                    tipo,
                    None,
                    float(r["NUM_LATITUDE_TAD"]),
                    float(r["NUM_LONGITUDE_TAD"]),
                )
            )
    return rows


def _cruzar_embargos_imoveis(
    snap_dir: Path,
    codigos: list[str],
    emb_rows: list[tuple[str, str, str, str | None, float | None, float | None]],
    *,
    rotulo: dict[str, str] | None = None,
    exigir_limiar_poligono: bool = True,
) -> dict[str, str]:
    """Intersecta embargos × imóveis; `rotulo` mapeia tipo R8 → texto na saída."""
    if not codigos:
        return {}
    rotulo = rotulo or {}
    con = connect()
    try:
        g = sql_geom_valida_4674("geom")
        con.execute(
            f"CREATE TABLE imovel AS SELECT cod_imovel, {g} AS geom FROM ST_Read(?)",
            [str(Path(snap_dir) / geojson_wfs_municipio(snap_dir))],
        )
        con.execute(
            "CREATE TABLE alvo AS SELECT * FROM imovel WHERE list_contains(?, cod_imovel)",
            [codigos],
        )
        con.execute(
            "CREATE TABLE emb (num_tad VARCHAR, ser_tad VARCHAR, tipo VARCHAR, "
            "wkt VARCHAR, lat DOUBLE, lon DOUBLE)"
        )
        if emb_rows:
            con.executemany(
                "INSERT INTO emb VALUES (?, ?, ?, ?, ?, ?)", emb_rows
            )
        con.execute(
            """
            CREATE TABLE emb_g AS
            SELECT num_tad, ser_tad, tipo,
              CASE
                WHEN wkt IS NOT NULL AND wkt <> ''
                  THEN ST_MakeValid(ST_GeomFromText(wkt))
                ELSE ST_Point(lon, lat)
              END AS geom
            FROM emb
            """
        )
        if exigir_limiar_poligono:
            area_sql = sql_area_ha_utm(
                "ST_MakeValid(ST_Intersection(a.geom, e.geom))",
                ref_geom_expr="a.geom",
            )
            hits = con.execute(
                f"""
                SELECT a.cod_imovel, e.num_tad, e.ser_tad, e.tipo
                FROM alvo a
                JOIN emb_g e ON ST_Intersects(a.geom, e.geom)
                WHERE e.tipo <> 'poligono'
                   OR ({area_sql}) > {LIMIAR_INTERSECAO_HA}
                ORDER BY a.cod_imovel, e.num_tad, e.ser_tad
                """
            ).fetchall()
        else:
            hits = con.execute(
                """
                SELECT a.cod_imovel, e.num_tad, e.ser_tad, e.tipo
                FROM alvo a
                JOIN emb_g e ON ST_Intersects(a.geom, e.geom)
                ORDER BY a.cod_imovel, e.num_tad, e.ser_tad
                """
            ).fetchall()
    finally:
        con.close()

    by: dict[str, list[str]] = defaultdict(list)
    for cod, tad, ser, tipo in hits:
        texto = rotulo.get(str(tipo), str(tipo))
        by[str(cod)].append(f"{tad}-{ser} {texto}")
    return {cod: " | ".join(by.get(cod, [])) for cod in codigos}


def _termos_ibama_por_imovel(
    snap_dir: Path,
    codigos: list[str],
    *,
    cod_municipio_ibge: str | None = None,
) -> dict[str, str]:
    """Relação geométrica: só polígono/ponto (R8 — aproximado não entra)."""
    rows = _embargos_com_geom(
        snap_dir,
        tipos_ok=frozenset({"poligono", "ponto"}),
        cod_municipio_ibge=cod_municipio_ibge,
    )
    return _cruzar_embargos_imoveis(snap_dir, codigos, rows)


def termos_ibama_localizacao_aproximada(
    snap_dir: Path,
    codigos: list[str],
    *,
    cod_municipio_ibge: str | None = None,
) -> dict[str, str]:
    """Ficha: termos aproximados que caem no imóvel, fora da relação geométrica."""
    rows = _embargos_com_geom(
        snap_dir,
        tipos_ok=frozenset({"aproximado"}),
        cod_municipio_ibge=cod_municipio_ibge,
    )
    return _cruzar_embargos_imoveis(
        snap_dir,
        codigos,
        rows,
        rotulo={"aproximado": "localização aproximada"},
        exigir_limiar_poligono=False,
    )


def _fmt_app(ha: float) -> str:
    # Triagem: 0, 0.0044, 0.7294 — sem zeros à direita desnecessários.
    if ha == 0:
        return "0"
    s = f"{ha:.4f}".rstrip("0").rstrip(".")
    return s


def _data_extracao_snapshot(snap_dir: Path) -> str:
    """dd/mm/aaaa a partir do nome do snapshot (AAAA-MM-DD), sem literal fixo."""
    nome = Path(snap_dir).name
    if len(nome) >= 10 and nome[4] == "-":
        y, m, d = nome[:10].split("-")
        return f"{d}/{m}/{y}"
    return nome


def linha_triagem(
    snap_dir: Path,
    cod_imovel: str,
    *,
    cod_municipio_ibge: str | None = None,
    imovel: dict[str, Any] | None = None,
    sobreps: list[dict[str, str]] | None = None,
    app_ha: float | None = None,
    prodes_n: int | None = None,
    deter_n: int | None = None,
    termos_ibama: str | None = None,
) -> dict[str, str]:
    """Uma linha no formato de triagem-publica.csv (valores como string)."""
    snap_dir = Path(snap_dir)
    ibge = _cod_municipio_snapshot(snap_dir, cod_municipio_ibge)
    if imovel is None:
        imoveis = {
            i["cod_imovel"]: i
            for i in imoveis_por_municipio(snap_dir, ibge)
        }
        imovel = imoveis[cod_imovel]
    if sobreps is None:
        sobreps = _sobreposicoes_por_imovel(snap_dir).get(cod_imovel, [])
    if app_ha is None:
        app_ha = _app_ha_por_imovel(snap_dir).get(cod_imovel, 0.0)
    wfs_geo = geojson_wfs_municipio(snap_dir)
    if prodes_n is None:
        prodes_n = contar_poligonos_por_imovel(
            snap_dir, [cod_imovel], imoveis_geojson=wfs_geo
        ).get(cod_imovel, 0)
    if deter_n is None:
        deter_n = contar_alertas_por_imovel(
            snap_dir, [cod_imovel], imoveis_geojson=wfs_geo
        ).get(cod_imovel, 0)
    if termos_ibama is None:
        termos_ibama = _termos_ibama_por_imovel(
            snap_dir, [cod_imovel], cod_municipio_ibge=ibge
        ).get(cod_imovel, "")

    embargo_ha = embargo_sicar_area_ha(sobreps)
    return {
        "registro_car": cod_imovel,
        "condicao_wfs": str(imovel.get("condicao") or ""),
        "situacao_wfs": str(imovel.get("status_imovel") or ""),
        "sobreposicoes_csv": formatar_sobreposicoes(sobreps),
        "embargo_sicar_area_ha": (
            "0" if embargo_ha == 0 else f"{embargo_ha:.4f}".rstrip("0").rstrip(".")
        ),
        "termos_ibama_relacao_geometrica": termos_ibama,
        "prodes_2020_2025_poligonos_intersectantes": str(int(prodes_n)),
        "deter_2024_2026_desmatamento_intersectante": str(int(deter_n)),
        "app_a_recompor_ha": _fmt_app(float(app_ha)),
        "fonte": "SICAR/WFS + dados.gov.br/CAR + IBAMA + INPE",
        "data_extracao": _data_extracao_snapshot(snap_dir),
        "data_corte_usada": meta_corte()["deter_view_date_min"],
    }


def fatos_triagem(
    snap_dir: Path,
    codigos: list[str] | None = None,
    *,
    cod_municipio_ibge: str | None = None,
) -> list[dict[str, str]]:
    """Fatos dos códigos da triagem (ou lista explícita), campo a campo."""
    snap_dir = Path(snap_dir)
    ibge = _cod_municipio_snapshot(snap_dir, cod_municipio_ibge)
    if codigos is None:
        with (snap_dir / "triagem-publica.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            codigos = [r["registro_car"] for r in csv.DictReader(f, delimiter=";")]

    imoveis = {
        i["cod_imovel"]: i for i in imoveis_por_municipio(snap_dir, ibge)
    }
    sobrep = _sobreposicoes_por_imovel(snap_dir)
    app = _app_ha_por_imovel(snap_dir)
    wfs_geo = geojson_wfs_municipio(snap_dir)
    prodes = contar_poligonos_por_imovel(
        snap_dir, list(codigos), imoveis_geojson=wfs_geo
    )
    deter = contar_alertas_por_imovel(
        snap_dir, list(codigos), imoveis_geojson=wfs_geo
    )
    ibama = _termos_ibama_por_imovel(
        snap_dir, list(codigos), cod_municipio_ibge=ibge
    )
    aprox = termos_ibama_localizacao_aproximada(
        snap_dir, list(codigos), cod_municipio_ibge=ibge
    )

    out: list[dict[str, str]] = []
    for cod in codigos:
        linha = linha_triagem(
            snap_dir,
            cod,
            cod_municipio_ibge=ibge,
            imovel=imoveis[cod],
            sobreps=sobrep.get(cod, []),
            app_ha=app.get(cod, 0.0),
            prodes_n=prodes.get(cod, 0),
            deter_n=deter.get(cod, 0),
            termos_ibama=ibama.get(cod, ""),
        )
        # Ficha: aproximados fora da relação geométrica (não vai ao CSV de triagem).
        linha["termos_ibama_localizacao_aproximada"] = aprox.get(cod, "")
        out.append(linha)
    return out


def materializar_imovel_fato(
    snap_dir: Path,
    codigos: list[str],
    *,
    snapshot_id: str | None = None,
    cod_municipio_ibge: str | None = None,
) -> list[dict[str, Any]]:
    """Gera registros para a tabela imovel_fato a partir das regras R5–R11."""
    snap_dir = Path(snap_dir)
    sid = snapshot_id or snap_dir.name
    ids = json.dumps([sid], ensure_ascii=False)
    linhas = fatos_triagem(
        snap_dir, codigos, cod_municipio_ibge=cod_municipio_ibge
    )
    registros: list[dict[str, Any]] = []
    for ln in linhas:
        cod = ln["registro_car"]
        pares = [
            ("condicao_wfs", ln["condicao_wfs"], None, "R3"),
            ("situacao_wfs", ln["situacao_wfs"], None, "R3"),
            ("sobreposicoes_csv", valor_r11(ln["sobreposicoes_csv"] or None), None, "R10"),
            ("embargo_sicar_area_ha", ln["embargo_sicar_area_ha"], "ha", "R8"),
            (
                "termos_ibama_relacao_geometrica",
                valor_r11(ln["termos_ibama_relacao_geometrica"] or None),
                None,
                "R8",
            ),
            (
                "termos_ibama_localizacao_aproximada",
                valor_r11(ln.get("termos_ibama_localizacao_aproximada") or None),
                None,
                "R8",
            ),
            (
                "prodes_2020_2025_poligonos_intersectantes",
                ln["prodes_2020_2025_poligonos_intersectantes"],
                "poligono",
                "R5",
            ),
            (
                "deter_2024_2026_desmatamento_intersectante",
                ln["deter_2024_2026_desmatamento_intersectante"],
                "alerta",
                "R6",
            ),
            ("app_a_recompor_ha", ln["app_a_recompor_ha"], "ha", "R9"),
            ("data_corte_usada", ln["data_corte_usada"], None, "R7"),
        ]
        for tipo, valor, unidade, regra in pares:
            registros.append(
                {
                    "cod_imovel": cod,
                    "tipo_fato": tipo,
                    "valor": str(valor),
                    "unidade": unidade,
                    "fonte": ln["fonte"],
                    "data_fonte": ln["data_extracao"],
                    "snapshot_ids": ids,
                    "regra": regra,
                }
            )
    return registros

