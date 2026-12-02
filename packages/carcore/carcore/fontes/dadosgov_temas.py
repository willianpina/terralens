"""CSV Temas (dados.gov.br): leitura do snapshot com DuckDB, tudo como texto."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from carcore.db import connect
from carcore.util import normalizar_rotulo, parse_ts_brt


def ler_temas_bruto(snap_dir: Path, arquivo: str = "sorriso_temas.csv") -> list[dict[str, Any]]:
    path = snap_dir / arquivo
    con = connect()
    # Tudo como VARCHAR para preservar rótulos e datas originais.
    con.execute(
        """
        CREATE TABLE temas AS
        SELECT * FROM read_csv_auto(?, header=true, all_varchar=true, sample_size=-1)
        """,
        [str(path)],
    )
    cols = [r[0] for r in con.execute("DESCRIBE temas").fetchall()]
    rows = con.execute("SELECT * FROM temas").fetchall()
    return [dict(zip(cols, row, strict=True)) for row in rows]


def deduplicar_temas(linhas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """R1: uma linha por registro_car; maior data_alteracao_condicao_cadastro (nulos por último)."""
    melhores: dict[str, tuple[Any, dict[str, Any]]] = {}
    for row in linhas:
        cod = (row.get("registro_car") or "").strip()
        if not cod:
            continue
        dt = parse_ts_brt(row.get("data_alteracao_condicao_cadastro"))
        chave_ord = dt or None
        atual = melhores.get(cod)
        if atual is None:
            melhores[cod] = (chave_ord, row)
            continue
        dt_atual, _ = atual
        if (dt_atual is None and chave_ord is not None) or (
            dt_atual is not None and chave_ord is not None and chave_ord > dt_atual
        ):
            melhores[cod] = (chave_ord, row)
    return [v[1] for v in melhores.values()]


def normalizar_linha_temas(row: dict[str, Any], snapshot_id: str) -> dict[str, Any]:
    """R2: guarda original e normalizado."""
    original = row.get("condicao_cadastro")
    return {
        "registro_car": row.get("registro_car"),
        "situacao_cadastro": row.get("situacao_cadastro"),
        "condicao_cadastro": original,
        "condicao_cadastro_normalizada": normalizar_rotulo(original),
        "data_inscricao": row.get("data_inscricao"),
        "data_alteracao_condicao": row.get("data_alteracao_condicao_cadastro"),
        "data_ultima_retificacao": row.get("data_ultima_retificacao"),
        "modulos_fiscais": row.get("modulos_fiscais"),
        "tipo_imovel_rural": row.get("tipo_imovel_rural"),
        "solicitacao_adesao_pra": row.get("solicitacao_adesao_pra"),
        "area_do_imovel": row.get("area_do_imovel"),
        "area_liquida": row.get("area_liquida"),
        "area_remanescente_vegetacao_nativa": row.get(
            "area_remanescente_vegetacao_nativa"
        ),
        "area_reserva_legal_proposta": row.get("area_reserva_legal_proposta"),
        "area_reserva_legal_averbada": row.get("area_reserva_legal_averbada"),
        "area_reserva_legal_aprovada_nao_averbada": row.get(
            "area_reserva_legal_aprovada_nao_averbada"
        ),
        "area_preservacao_permanente": row.get("area_preservacao_permanente"),
        "area_uso_restrito": row.get("area_uso_restrito"),
        "area_rural_consolidada": row.get("area_rural_consolidada"),
        "area_servidao_administrativa": row.get("area_servidao_administrativa"),
        "area_pousio": row.get("area_pousio"),
        "lat": row.get("latitude"),
        "lon": row.get("longitude"),
        "codigo_ibge": row.get("codigo_ibge"),
        "snapshot_id": snapshot_id,
    }
