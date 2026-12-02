"""R13: alertas MapBiomas Alerta validados por imóvel (funções puras).

Lê só as tabelas do snapshot congelado (Fase 1): ``alerta_mapbiomas``,
``alerta_mapbiomas_imovel`` e ``mapbiomas_cobertura``. Sem rede, sem
geometria e sem somar áreas. Nunca deduplica contra PRODES ou DETER.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from carcore.fatos.r7_corte import meta_corte

REGRA_ID = "R13"
CITACAO_FONTE = "MapBiomas Alerta, CC BY 4.0"


def corte_r13() -> date:
    """Corte R7 sobre ``detectedAt`` (reaproveita ``meta_corte``)."""
    return date.fromisoformat(meta_corte()["deter_view_date_min"])


def _tabela_existe(con: Any, nome: str) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [nome],
    ).fetchone()
    return bool(row and row[0])


def _data_extracao(con: Any) -> tuple[str, str]:
    """(dd/mm/aaaa, AAAA-MM-DD) a partir da cobertura/manifest registado."""
    row = con.execute(
        "SELECT data_acesso, snapshot_id FROM mapbiomas_cobertura "
        "WHERE data_acesso IS NOT NULL LIMIT 1"
    ).fetchone()
    if not row:
        return "não informado", "não informado"
    bruto = str(row[0])
    snapshot_id = str(row[1] or bruto)
    try:
        d = date.fromisoformat(bruto[:10])
        return d.strftime("%d/%m/%Y"), snapshot_id
    except ValueError:
        return bruto, snapshot_id


def _coberto(con: Any, cod_imovel: str) -> bool:
    """Coberto: município do WFS na cobertura ou referência consultada."""
    ref = con.execute(
        "SELECT count(*) FROM mapbiomas_cobertura WHERE cod_imovel = ?",
        [cod_imovel],
    ).fetchone()[0]
    if ref:
        return True
    if not _tabela_existe(con, "imovel"):
        return False
    row = con.execute(
        "SELECT cod_municipio_ibge FROM imovel WHERE cod_imovel = ?",
        [cod_imovel],
    ).fetchone()
    if row is None:
        return False
    cod_mun = str(row[0])
    mun = con.execute(
        "SELECT count(*) FROM mapbiomas_cobertura WHERE cod_municipio_ibge = ?",
        [cod_mun],
    ).fetchone()[0]
    return bool(mun)


def contar_alertas_validados(
    con: Any, cod_imovel: str, *, desde: date | None = None
) -> int:
    """Quantidade de ``alertCode`` únicos do imóvel (uso futuro S07)."""
    if desde is None:
        row = con.execute(
            "SELECT count(DISTINCT alert_code) FROM alerta_mapbiomas_imovel "
            "WHERE cod_imovel = ?",
            [cod_imovel],
        ).fetchone()
        return int(row[0])
    row = con.execute(
        """
        SELECT count(DISTINCT ami.alert_code)
        FROM alerta_mapbiomas_imovel ami
        JOIN alerta_mapbiomas am ON am.alert_code = ami.alert_code
        WHERE ami.cod_imovel = ? AND am.detected_at >= ?
        """,
        [cod_imovel, desde],
    ).fetchone()
    return int(row[0])


# Alias com o nome da coluna da triagem S07.
alertas_mapbiomas_validados = contar_alertas_validados


def alertas_do_imovel(con: Any, cod_imovel: str) -> dict[str, Any]:
    """Estado R13 de um imóvel: com_alertas, sem_alertas ou nao_consultado."""
    data_br, snapshot_id = _data_extracao(con)
    citacao = f"{CITACAO_FONTE}, acessado em {data_br}"
    corte = corte_r13()
    quantidade = contar_alertas_validados(con, cod_imovel)
    if quantidade > 0:
        desde = contar_alertas_validados(con, cod_imovel, desde=corte)
        rows = con.execute(
            """
            SELECT am.alert_code, am.detected_at, am.published_at,
                   ami.alert_area_in_car_ha, am.sources
            FROM alerta_mapbiomas_imovel ami
            JOIN alerta_mapbiomas am ON am.alert_code = ami.alert_code
            WHERE ami.cod_imovel = ?
            ORDER BY am.alert_code
            """,
            [cod_imovel],
        ).fetchall()
        alertas = [
            {
                "alertCode": int(alert_code),
                "detectedAt": (
                    detected.isoformat() if hasattr(detected, "isoformat") else detected
                ),
                "publishedAt": (
                    published.isoformat()
                    if hasattr(published, "isoformat")
                    else published
                ),
                "alertAreaInCar": area,
                "sources": json.loads(sources) if isinstance(sources, str) else sources,
            }
            for alert_code, detected, published, area, sources in rows
        ]
        return {
            "cod_imovel": cod_imovel,
            "estado": "com_alertas",
            "quantidade": quantidade,
            "quantidade_desde_corte": desde,
            "data_corte": corte.isoformat(),
            "data_extracao": data_br,
            "snapshot_id": snapshot_id,
            "alertas": alertas,
            "citacao": citacao,
            "regra": REGRA_ID,
        }
    if _coberto(con, cod_imovel):
        return {
            "cod_imovel": cod_imovel,
            "estado": "sem_alertas",
            "quantidade": 0,
            "quantidade_desde_corte": 0,
            "data_corte": corte.isoformat(),
            "data_extracao": data_br,
            "snapshot_id": snapshot_id,
            "alertas": [],
            "texto": (
                "nenhum alerta validado do MapBiomas Alerta para este CAR "
                f"até {data_br}"
            ),
            "citacao": citacao,
            "regra": REGRA_ID,
        }
    return {
        "cod_imovel": cod_imovel,
        "estado": "nao_consultado",
        "quantidade": 0,
        "quantidade_desde_corte": 0,
        "data_corte": corte.isoformat(),
        "data_extracao": data_br,
        "snapshot_id": snapshot_id,
        "alertas": [],
        "texto": "não consultado no MapBiomas Alerta para este CAR",
        "citacao": citacao,
        "regra": REGRA_ID,
    }
