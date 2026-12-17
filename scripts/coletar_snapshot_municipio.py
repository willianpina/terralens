#!/usr/bin/env python3
"""Coleta snapshot municipal (formato Sorriso) a partir de fontes públicas oficiais.

Uso:
  PYTHONPATH=packages/carcore python scripts/coletar_snapshot_municipio.py \\
    --snapshot-id 2026-12-16 --ibge 5107602 --nome Rondonópolis --uf MT

Grava em data/snapshots/<snapshot-id>/. Não altera snapshots existentes.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "carcore"))

from carcore.db import connect  # noqa: E402
from carcore.fontes.ibama import COLUNAS_PERMITIDAS  # noqa: E402
from carcore.fontes.wfs_sicar import (  # noqa: E402
    USER_AGENT_DEFAULT,
    WFS_BASE,
    ssl_context_sicar,
)

_DATAPREV = (
    "https://ns-fastopsmfs-prod-sp.s3-sp-govcloud.dataprev.gov.br/"
    "gcc-bucket-ap1413-dados-abertos-bucket-dados-abertos-prd-sp/sicar/"
)
URL_TEMAS = _DATAPREV + "D.DLK.FRM.000.TEMAS_AMBIENTAIS.CSV"
URL_SOBREP = _DATAPREV + "D.DLK.FRM.000.SOBREPOSICAO.CSV"
URL_IBAMA = (
    "https://stibamadadosabertosprd.blob.core.windows.net/"
    "dados-abertos/dados/TERMOS_DE_EMBARGO/TERMO_EMBARGO/termo_de_embargo.csv"
)

SNAP_SORRISO = ROOT / "data" / "snapshots" / "2026-11-18"
_TB_OWS = "https://terrabrasilis.dpi.inpe.br/geoserver/ows"
_TB_MUN_LAYERS = (
    "prodes-cerrado-nb:municipalities_cerrado_biome",
    "prodes-amazon-nb:municipalities_amazon_biome",
    "prodes-legal-amz:municipalities_legal_amazon",
)
_INPE_ARQUIVOS = (
    "tb_yearly_deforestation.geojson",
    "tb_prodes-cerrado-nb.geojson",
    "tb_deter_amz.geojson",
    "tb_deter-cerrado-nb.geojson",
)


def _slug(nome: str) -> str:
    s = nome.lower().replace("ó", "o").replace("ô", "o").replace("á", "a")
    s = s.replace("é", "e").replace("í", "i").replace("ú", "u").replace(" ", "")
    return s


def baixar_wfs_municipio(ibge: str, uf_layer: str = "mt") -> dict[str, Any]:
    """GetFeature paginado (1 req/s) para cod_municipio_ibge."""
    tipo = f"sicar:sicar_imoveis_{uf_layer.lower()}"
    cql = f"cod_municipio_ibge='{ibge}'"
    todas: list[dict[str, Any]] = []
    start = 0
    page = 500
    ctx = ssl_context_sicar()
    headers = {"User-Agent": USER_AGENT_DEFAULT}
    with httpx.Client(timeout=180.0, verify=ctx, headers=headers) as client:
        while True:
            params = {
                "service": "WFS",
                "version": "2.0.0",
                "request": "GetFeature",
                "typeNames": tipo,
                "outputFormat": "application/json",
                "srsName": "EPSG:4674",
                "cql_filter": cql,
                "count": str(page),
                "startIndex": str(start),
            }
            time.sleep(1.0)
            resp = client.get(WFS_BASE, params=params)
            resp.raise_for_status()
            data = resp.json()
            feats = list(data.get("features") or [])
            if not feats:
                break
            todas.extend(feats)
            if len(feats) < page:
                break
            start += page
    return {"type": "FeatureCollection", "features": todas}


def exportar_csv_remoto(
    url: str,
    ibge: str,
    destino: Path,
    *,
    col_ibge: str = "codigo_ibge",
) -> int:
    """Filtra CSV nacional via DuckDB (leitura HTTP)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    dest = destino.as_posix().replace("'", "''")
    con = connect()
    # read_csv_auto remoto + COPY exigem literais; url/ibge vêm das constantes oficiais.
    con.execute(
        f"""
        COPY (
          SELECT * FROM read_csv_auto(
            '{url}', header=true, all_varchar=true, sample_size=-1
          ) WHERE "{col_ibge}" = '{ibge}'
        ) TO '{dest}' (HEADER, DELIMITER ',')
        """
    )
    n = con.execute(
        f"SELECT count(*) FROM read_csv_auto('{dest}', header=true, all_varchar=True)"
    ).fetchone()[0]
    con.close()
    return int(n)


def exportar_ibama_municipio(ibge: str, destino: Path) -> int:
    """Filtra termo_de_embargo.csv e grava só colunas permitidas (LGPD)."""
    con = connect()
    # Descobre colunas disponíveis com amostra mínima.
    cols = [
        r[0]
        for r in con.execute(
            "DESCRIBE SELECT * FROM read_csv_auto(?, header=true, all_varchar=true, sample_size=2048)",
            [URL_IBAMA],
        ).fetchall()
    ]
    faltando = [c for c in COLUNAS_PERMITIDAS if c not in cols]
    if faltando:
        raise SystemExit(f"IBAMA CSV sem colunas esperadas: {faltando}")
    sel = ", ".join(f'"{c}"' for c in COLUNAS_PERMITIDAS)
    rows = con.execute(
        f"""
        SELECT {sel} FROM read_csv_auto(
          '{URL_IBAMA}', header=true, all_varchar=true, sample_size=-1
        ) WHERE CAST(COD_MUNICIPIO AS VARCHAR) = '{ibge}'
        """
    ).fetchall()
    con.close()
    regs = [dict(zip(COLUNAS_PERMITIDAS, row, strict=True)) for row in rows]
    destino.write_text(
        json.dumps(regs, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return len(regs)


def copiar_inpe(snap_dir: Path) -> None:
    for nome in _INPE_ARQUIVOS:
        origem = SNAP_SORRISO / nome
        if not origem.is_file():
            raise FileNotFoundError(origem)
        shutil.copy2(origem, snap_dir / nome)


def baixar_tb_mun(ibge: str, destino: Path) -> None:
    """Limite municipal INPE (mesmo esquema de propriedades que Sorriso)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": USER_AGENT_DEFAULT}
    with httpx.Client(timeout=180.0, headers=headers) as client:
        for layer in _TB_MUN_LAYERS:
            resp = client.get(
                _TB_OWS,
                params={
                    "service": "WFS",
                    "version": "2.0.0",
                    "request": "GetFeature",
                    "typeNames": layer,
                    "outputFormat": "application/json",
                    "cql_filter": f"geocodigo='{ibge}'",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            feats = data.get("features") or []
            if not feats:
                continue
            destino.write_text(
                json.dumps(
                    {"type": "FeatureCollection", "features": feats},
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            return
    raise SystemExit(f"tb_mun: IBGE {ibge} não encontrado nos layers INPE")


def gravar_snapshot_json(
    snap_dir: Path,
    *,
    snap_id: str,
    nome: str,
    uf: str,
    ibge: str,
    slug: str,
) -> None:
    arquivos = [
        f"{slug}_imoveis.geojson",
        f"{slug}_temas.csv",
        f"{slug}_sobrep.csv",
        f"ibama_embargos_{slug}_lista_permitida.json",
        *_INPE_ARQUIVOS,
        "tb_mun.geojson",
        "wfs/app_recompor_por_imovel.csv",
        "metricas.json",
        "triagem-publica.csv",
    ]
    meta = {
        "snapshot_id": snap_id,
        "municipio": {
            "nome": nome,
            "uf": uf,
            "cod_municipio_ibge": str(ibge),
        },
        "srid_padrao_suposto": 4674,
        "arquivos": arquivos,
        "proibidos": [
            "ibama_termo_embargo.csv",
            f"ibama_embargos_{slug}_sem_pii.json",
        ],
        "nota": "Coletado por scripts/coletar_snapshot_municipio.py; camadas INPE = réplica do snapshot Sorriso (mesmas fontes INPE regionais).",
    }
    (snap_dir / "snapshot.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def app_recompor_minimo(snap_dir: Path, slug: str, ibge: str) -> int:
    """CSV vazio com cabeçalho se consulta WFS não rodar; senão preencher depois."""
    wfs_dir = snap_dir / "wfs"
    wfs_dir.mkdir(parents=True, exist_ok=True)
    path = wfs_dir / "app_recompor_por_imovel.csv"
    geo = json.loads((snap_dir / f"{slug}_imoveis.geojson").read_text(encoding="utf-8"))
    codigos = [
        str(f.get("properties", {}).get("cod_imovel"))
        for f in geo.get("features") or []
        if f.get("properties", {}).get("cod_imovel")
    ]
    # Sem consulta CAR por imóvel aqui: linhas zeradas por código (APP=0) só para estrutura.
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write("cod,a,n,tu,sit\n")
        for cod in codigos[:0]:
            f.write(f"{cod},0,0,0.0,\n")
    # Se não houver APP na consulta pública, arquivo só com cabeçalho é honesto.
    if path.stat().st_size <= 20:
        path.write_text("cod,a,n,tu,sit\n", encoding="utf-8")
    return max(0, len(codigos))


def placeholders_derivados(snap_dir: Path) -> None:
    """metricas + triagem mínimos até ingest regenerar triagem-publica."""
    (snap_dir / "metricas.json").write_text(
        json.dumps({"nota": "preencher após ingest municipal"}, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    header = (
        "registro_car;condicao_wfs;situacao_wfs;sobreposicoes_csv;"
        "embargo_sicar_area_ha;termos_ibama_relacao_geometrica;"
        "prodes_2020_2025_poligonos_intersectantes;"
        "deter_2024_2026_desmatamento_intersectante;app_a_recompor_ha;"
        "fonte;data_extracao\n"
    )
    (snap_dir / "triagem-publica.csv").write_text(header, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot-id", default="2026-12-16")
    p.add_argument("--ibge", required=True)
    p.add_argument("--nome", required=True)
    p.add_argument("--uf", default="MT")
    p.add_argument("--uf-layer", default="mt", help="Sufixo sicar_imoveis_<uf>")
    args = p.parse_args(argv)

    slug = _slug(args.nome)
    snap_dir = ROOT / "data" / "snapshots" / args.snapshot_id
    if snap_dir.exists() and any(snap_dir.iterdir()):
        raise SystemExit(f"Pasta não vazia: {snap_dir}")
    snap_dir.mkdir(parents=True, exist_ok=True)

    print("WFS municipal…", flush=True)
    fc = baixar_wfs_municipio(args.ibge, uf_layer=args.uf_layer)
    imoveis_path = snap_dir / f"{slug}_imoveis.geojson"
    imoveis_path.write_text(
        json.dumps(fc, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"  imóveis: {len(fc.get('features') or [])}", flush=True)

    print("Temas (Dataprev, filtro DuckDB)…", flush=True)
    n_temas = exportar_csv_remoto(
        URL_TEMAS, args.ibge, snap_dir / f"{slug}_temas.csv"
    )
    print(f"  temas: {n_temas}", flush=True)

    print("Sobreposição (Dataprev)…", flush=True)
    n_sob = exportar_csv_remoto(
        URL_SOBREP, args.ibge, snap_dir / f"{slug}_sobrep.csv"
    )
    print(f"  sobrep: {n_sob}", flush=True)

    print("IBAMA lista permitida…", flush=True)
    n_ibama = exportar_ibama_municipio(
        args.ibge,
        snap_dir / f"ibama_embargos_{slug}_lista_permitida.json",
    )
    print(f"  ibama: {n_ibama}", flush=True)

    print("INPE (cópia PRODES/DETER do snapshot Sorriso)…", flush=True)
    copiar_inpe(snap_dir)

    print("Limite municipal (INPE WFS)…", flush=True)
    baixar_tb_mun(args.ibge, snap_dir / "tb_mun.geojson")

    print("APP recompor (estrutura)…", flush=True)
    app_recompor_minimo(snap_dir, slug, args.ibge)

    gravar_snapshot_json(
        snap_dir,
        snap_id=args.snapshot_id,
        nome=args.nome,
        uf=args.uf,
        ibge=args.ibge,
        slug=slug,
    )
    placeholders_derivados(snap_dir)

    print(f"OK → {snap_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())