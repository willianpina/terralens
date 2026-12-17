"""R3 / W7: equivalência WFS × Temas e regra de empate (< 24 h → WFS)."""

from __future__ import annotations

import csv
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from carcore.fontes.dadosgov_temas import deduplicar_temas, ler_temas_bruto
from carcore.fontes.wfs_sicar import features_imoveis, imoveis_por_municipio
from carcore.snapshot_arquivos import resolver_arquivo
from carcore.textos.carregar import carregar_condicoes, condicao_id_de_rotulo
from carcore.util import normalizar_rotulo, parse_ts_brt, parse_ts_utc

EQUIV_CSV = Path(__file__).with_name("equivalencia_condicao.csv")
REGRA_ID = "R3"


def carregar_equivalencias(path: Path | None = None) -> set[tuple[str, str]]:
    """Só linhas com equivalente=sim (equipe). Nunca inventa pares."""
    arquivo = path or EQUIV_CSV
    pares: set[tuple[str, str]] = set()
    with arquivo.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("equivalente") or "").strip().lower() != "sim":
                continue
            wfs = (row.get("rotulo_wfs") or "").strip()
            temas = (row.get("rotulo_temas_normalizado") or "").strip()
            if wfs and temas:
                pares.add((wfs, temas))
    return pares


def _temas_por_codigo(snap_dir: Path) -> dict[str, dict[str, Any]]:
    arq = resolver_arquivo(
        snap_dir, sufixo="_temas.csv", padroes_fallback=("sorriso_temas.csv",)
    )
    dedup = deduplicar_temas(ler_temas_bruto(snap_dir, arquivo=arq))
    out: dict[str, dict[str, Any]] = {}
    for row in dedup:
        cod = (row.get("registro_car") or "").strip()
        if cod:
            out[cod] = row
    return out


def _calcular_um(
    wfs: dict[str, Any],
    temas: dict[str, Any] | None,
    pares: set[tuple[str, str]],
) -> dict[str, Any]:
    rotulo_wfs = wfs.get("condicao")
    if temas is None:
        return {
            "cod_imovel": wfs["cod_imovel"],
            "divergencia_fontes": False,
            "sem_dados_temas": True,
            "status": wfs.get("status_imovel"),
            "rotulo_wfs": rotulo_wfs,
            "rotulo_temas": None,
            "rotulo_temas_normalizado": None,
            "rotulo_escolhido": rotulo_wfs,
            "fonte_frase": "wfs",
            "empate_datas": False,
            "data_wfs": wfs.get("data_atualizacao"),
            "data_temas": None,
        }

    rotulo_temas = temas.get("condicao_cadastro")
    rotulo_temas_norm = normalizar_rotulo(rotulo_temas)
    equivalentes = bool(
        rotulo_wfs and rotulo_temas_norm and (rotulo_wfs, rotulo_temas_norm) in pares
    )
    divergencia = not equivalentes

    dt_wfs = parse_ts_utc(wfs.get("data_atualizacao"))
    dt_temas = parse_ts_brt(temas.get("data_alteracao_condicao_cadastro"))

    empate = False
    fonte_frase = "wfs"
    rotulo_escolhido = rotulo_wfs

    if dt_wfs is None or dt_temas is None:
        fonte_frase = "wfs"
        rotulo_escolhido = rotulo_wfs
        empate = True
    else:
        delta = abs(dt_wfs - dt_temas)
        if delta < timedelta(hours=24):
            empate = True
            fonte_frase = "wfs"
            rotulo_escolhido = rotulo_wfs
        elif dt_temas > dt_wfs and divergencia:
            fonte_frase = "temas"
            rotulo_escolhido = rotulo_temas
        elif dt_wfs >= dt_temas:
            fonte_frase = "wfs"
            rotulo_escolhido = rotulo_wfs

    if not divergencia:
        fonte_frase = "wfs"
        rotulo_escolhido = rotulo_wfs

    return {
        "cod_imovel": wfs["cod_imovel"],
        "divergencia_fontes": divergencia,
        "sem_dados_temas": False,
        "status": wfs.get("status_imovel"),
        "rotulo_wfs": rotulo_wfs,
        "rotulo_temas": rotulo_temas,
        "rotulo_temas_normalizado": rotulo_temas_norm,
        "rotulo_escolhido": rotulo_escolhido,
        "fonte_frase": fonte_frase,
        "empate_datas": empate,
        "data_wfs": wfs.get("data_atualizacao"),
        "data_temas": temas.get("data_alteracao_condicao_cadastro"),
    }


def comparar_wfs_temas(
    snap_dir: Path,
    cod_imovel: str,
    *,
    cod_municipio_ibge: str = "5107925",
) -> dict[str, Any]:
    imoveis = {
        i["cod_imovel"]: i
        for i in imoveis_por_municipio(snap_dir, cod_municipio_ibge)
    }
    if cod_imovel not in imoveis:
        for feat in features_imoveis(snap_dir):
            props = feat.get("properties") or {}
            if props.get("cod_imovel") == cod_imovel:
                imoveis[cod_imovel] = {
                    "cod_imovel": cod_imovel,
                    "status_imovel": props.get("status_imovel"),
                    "condicao": props.get("condicao"),
                    "data_atualizacao": props.get("data_atualizacao"),
                    "cod_municipio_ibge": str(props.get("cod_municipio_ibge")),
                }
                break

    if cod_imovel not in imoveis:
        raise KeyError(f"CAR não encontrado no snapshot: {cod_imovel}")

    return _calcular_um(
        imoveis[cod_imovel],
        _temas_por_codigo(snap_dir).get(cod_imovel),
        carregar_equivalencias(),
    )


def materializar_r3(
    snap_dir: Path,
    *,
    cod_municipio_ibge: str,
    snapshot_id: str,
) -> list[dict[str, Any]]:
    """Calcula R3 de todos os imóveis do município (uma passagem)."""
    pares = carregar_equivalencias()
    temas_map = _temas_por_codigo(snap_dir)
    out: list[dict[str, Any]] = []
    for im in imoveis_por_municipio(snap_dir, cod_municipio_ibge):
        r = _calcular_um(im, temas_map.get(im["cod_imovel"]), pares)
        r["regra"] = REGRA_ID
        r["snapshot_ids"] = json.dumps([snapshot_id], ensure_ascii=False)
        r["snapshot_id"] = snapshot_id
        out.append(r)
    return out


def frase_principal(resultado: dict[str, Any]) -> str:
    """Frase da M1: texto_simples da condição, se houver; senão o rótulo oficial.

    Situação (Ativo/…/Suspenso) vai na linha própria — nunca prefixada aqui.
    """
    if resultado.get("sem_dados_temas"):
        rotulo = str(resultado.get("rotulo_wfs") or "não informado")
    else:
        rotulo = str(resultado.get("rotulo_escolhido") or "não informado")
    cid = condicao_id_de_rotulo(rotulo)
    if cid:
        simples = carregar_condicoes().get(cid, {}).get("texto_simples")
        if simples and str(simples).strip() and str(simples).strip().lower() != "null":
            return " ".join(str(simples).split())
    return rotulo


def divergencias_no_municipio(
    snap_dir: Path, cod_municipio_ibge: str
) -> list[dict[str, Any]]:
    imoveis = imoveis_por_municipio(snap_dir, cod_municipio_ibge)
    temas_map = _temas_por_codigo(snap_dir)
    pares = carregar_equivalencias()
    divs: list[dict[str, Any]] = []
    for im in imoveis:
        cod = im["cod_imovel"]
        temas = temas_map.get(cod)
        if not temas:
            continue
        wfs_rot = im.get("condicao")
        temas_norm = normalizar_rotulo(temas.get("condicao_cadastro"))
        if wfs_rot and temas_norm and (wfs_rot, temas_norm) not in pares:
            divs.append(
                {
                    "cod_imovel": cod,
                    "rotulo_wfs": wfs_rot,
                    "rotulo_temas_normalizado": temas_norm,
                }
            )
    return divs
