"""Banco de teste sem geometria (S06): tabelas de atributos do snapshot real.

Só usado pelos testes novos da Terralens; lê os ficheiros reais do
snapshot de 2026-11-18 e o MapBiomas de 2026-12-02, sem ``spatial``.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import duckdb

from carcore.fatos.agregados_painel_municipio import (
    _AVISO_INDICIO,
    _FONTE_DETER,
    _FONTE_IBAMA,
    _FONTE_PRODES,
)
from carcore.fatos.r7_corte import ANO_PRODES_FIM, ANO_PRODES_INICIO
from carcore.fontes.dadosgov_temas import deduplicar_temas, normalizar_linha_temas
from carcore.ingest.pipeline import _inserir_app_recompor, carregar_mapbiomas

ROOT = Path(__file__).resolve().parents[3]
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"
COD_SORRISO = "5107925"


def _payload_painel_oraculo() -> str:
    d = json.loads(
        (ROOT / "design" / "telas" / "referencias-video.json").read_text(encoding="utf-8")
    )["d3_3"]
    payload = {
        "ibama": {
            **d["ibama"],
            "regra": "R8",
            "fonte": _FONTE_IBAMA,
            "data_referencia": "2026-11-18",
            "aviso": _AVISO_INDICIO,
        },
        "prodes_2025": {
            "area_ha_no_limite": d["prodes_2025"]["area_ha_no_limite"],
            "ano": ANO_PRODES_FIM,
            "janela": f"{ANO_PRODES_INICIO}–{ANO_PRODES_FIM}",
            "regra": "R5",
            "fonte": _FONTE_PRODES,
            "data_referencia": "2026-11-18",
            "aviso": _AVISO_INDICIO,
        },
        "deter_2026": {
            **d["deter_2026"],
            "corte_view_date": "2026-01-01–2026-12-31",
            "regra": "R6",
            "fonte": _FONTE_DETER,
            "data_referencia": "2026-11-18",
            "aviso": _AVISO_INDICIO,
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def construir_banco():
    con = duckdb.connect(":memory:")
    con.execute(
        "CREATE TABLE imovel (cod_imovel VARCHAR, uf VARCHAR, "
        "cod_municipio_ibge VARCHAR, status_imovel VARCHAR, condicao VARCHAR, "
        "area_ha DOUBLE, m_fiscal DOUBLE, tipo_imovel VARCHAR, snapshot_id VARCHAR)"
    )
    geo = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes().decode("utf-8"))
    for feat in geo["features"]:
        p = feat["properties"]
        con.execute(
            "INSERT INTO imovel VALUES (?, ?, ?, ?, ?, ?, ?, ?, '2026-11-18')",
            [
                p["cod_imovel"],
                p.get("uf"),
                str(p.get("cod_municipio_ibge")),
                p.get("status_imovel"),
                p.get("condicao"),
                p.get("area"),
                p.get("m_fiscal"),
                p.get("tipo_imovel"),
            ],
        )
    con.execute(
        "CREATE TABLE imovel_temas (registro_car VARCHAR, situacao_cadastro VARCHAR, "
        "condicao_cadastro VARCHAR, condicao_cadastro_normalizada VARCHAR, "
        "data_inscricao TIMESTAMP, data_alteracao_condicao TIMESTAMP, "
        "data_ultima_retificacao TIMESTAMP, modulos_fiscais DOUBLE, "
        "tipo_imovel_rural VARCHAR, solicitacao_adesao_pra VARCHAR, "
        "area_do_imovel DOUBLE, snapshot_id VARCHAR)"
    )
    with (SNAP18 / "sorriso_temas.csv").open(encoding="utf-8", newline="") as f:
        bruto = list(csv.DictReader(f))
    for row in deduplicar_temas(bruto):
        n = normalizar_linha_temas(row, "2026-11-18")

        def _f(v):
            try:
                return float(str(v).replace(",", ".")) if v not in (None, "") else None
            except ValueError:
                return None

        def _ts(v):
            return v if v not in (None, "") else None

        con.execute(
            "INSERT INTO imovel_temas VALUES (?, ?, ?, ?, CAST(? AS TIMESTAMP), "
            "CAST(? AS TIMESTAMP), CAST(? AS TIMESTAMP), ?, ?, ?, ?, '2026-11-18')",
            [
                n["registro_car"],
                n["situacao_cadastro"],
                n["condicao_cadastro"],
                n["condicao_cadastro_normalizada"],
                _ts(n["data_inscricao"]),
                _ts(n["data_alteracao_condicao"]),
                _ts(n["data_ultima_retificacao"]),
                _f(n["modulos_fiscais"]),
                n["tipo_imovel_rural"],
                n["solicitacao_adesao_pra"],
                _f(n["area_do_imovel"]),
            ],
        )
    con.execute(
        "CREATE TABLE sobreposicao (id BIGINT, registro_car VARCHAR, origem VARCHAR, "
        "descricao VARCHAR, area_conflito_ha DOUBLE, percentual DOUBLE, "
        "data_processamento TIMESTAMP, indicio_inconsistencia VARCHAR, snapshot_id VARCHAR)"
    )
    with (SNAP18 / "sorriso_sobrep.csv").open(encoding="utf-8", newline="") as f:
        for i, row in enumerate(csv.DictReader(f)):
            con.execute(
                "INSERT INTO sobreposicao VALUES (?, ?, ?, ?, ?, ?, CAST(? AS TIMESTAMP), NULL, '2026-11-18')",
                [
                    i + 1,
                    row["registro_car"],
                    row["origem"],
                    row["descricao"],
                    float(row["area_de_conflito"]) if row["area_de_conflito"] else None,
                    float(row["percentual"]) if row["percentual"] else None,
                    row["data_processamento"] or None,
                ],
            )
    _inserir_app_recompor(con, SNAP18, "2026-11-18")
    carregar_mapbiomas(con, SNAP_MB)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS municipio (
          cod_municipio_ibge VARCHAR PRIMARY KEY,
          nome VARCHAR NOT NULL,
          uf VARCHAR
        )
        """
    )
    con.execute(
        "INSERT OR REPLACE INTO municipio VALUES (?, ?, ?)",
        [COD_SORRISO, "Sorriso", "MT"],
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS municipio_painel_agregado (
          cod_municipio_ibge VARCHAR NOT NULL,
          snapshot_id VARCHAR NOT NULL,
          payload VARCHAR NOT NULL,
          PRIMARY KEY (cod_municipio_ibge, snapshot_id)
        )
        """
    )
    con.execute(
        """
        INSERT OR REPLACE INTO municipio_painel_agregado
        (cod_municipio_ibge, snapshot_id, payload)
        VALUES (?, ?, ?)
        """,
        [COD_SORRISO, "2026-11-18", _payload_painel_oraculo()],
    )
    con.execute(
        "INSERT OR REPLACE INTO fonte_snapshot "
        "(id, fonte, baixado_em, modo, snapshot_id) "
        "VALUES ('2026-11-18:teste', 'sorriso_imoveis.geojson', CAST('2026-11-18' AS TIMESTAMP), "
        "'snapshot', '2026-11-18')"
    )
    return con
