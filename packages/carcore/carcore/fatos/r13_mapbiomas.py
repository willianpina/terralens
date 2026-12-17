"""R13: alertas MapBiomas Alerta validados por imóvel (funções puras).

Lê só as tabelas do snapshot congelado (Fase 1): ``alerta_mapbiomas``,
``alerta_mapbiomas_imovel``, ``mapbiomas_cobertura`` e ``mapbiomas_imovel``
(``areaHa`` da consulta ``ruralProperty`` no snapshot). Sem rede, sem
geometria e sem somar áreas. Nunca deduplica contra PRODES ou DETER.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from carcore.fatos.r7_corte import meta_corte

REGRA_ID = "R13"
CITACAO_FONTE = "MapBiomas Alerta, CC BY 4.0"
LIMIAR_AREA_REL_R13 = 0.01
TEXTO_INDICIO_OUTRA_VERSAO_CAR = (
    "indício de outra versão do CAR (área no MapBiomas Alerta difere mais de 1% "
    "da área do WFS)"
)


def corte_r13() -> date:
    """Corte R7 sobre ``detectedAt`` (reaproveita ``meta_corte``)."""
    return date.fromisoformat(meta_corte()["deter_view_date_min"])


def areas_imovel_divergem_mais_1pct(
    area_wfs_ha: float | None, area_mapbiomas_ha: float | None
) -> bool:
    """Compara área do WFS com ``areaHa`` do imóvel no MapBiomas Alerta."""
    if area_wfs_ha is None or area_mapbiomas_ha is None:
        return False
    if area_wfs_ha <= 0 or area_mapbiomas_ha <= 0:
        return False
    return abs(area_wfs_ha - area_mapbiomas_ha) / float(area_wfs_ha) > LIMIAR_AREA_REL_R13


def _tabela_existe(con: Any, nome: str) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [nome],
    ).fetchone()
    return bool(row and row[0])


def _cod_municipio_imovel(con: Any, cod_imovel: str) -> str | None:
    if not _tabela_existe(con, "imovel"):
        return None
    row = con.execute(
        "SELECT cod_municipio_ibge FROM imovel WHERE cod_imovel = ?",
        [cod_imovel],
    ).fetchone()
    if row is None or row[0] is None:
        return None
    return str(row[0])


def _data_extracao(
    con: Any, cod_municipio_ibge: str | None = None
) -> tuple[str, str]:
    """(dd/mm/aaaa, snapshot_id MapBiomas) da cobertura do município ou global."""
    if cod_municipio_ibge:
        row = con.execute(
            """
            SELECT data_acesso, snapshot_id FROM mapbiomas_cobertura
            WHERE cod_municipio_ibge = ? AND data_acesso IS NOT NULL
            ORDER BY snapshot_id DESC
            LIMIT 1
            """,
            [str(cod_municipio_ibge)],
        ).fetchone()
    else:
        row = con.execute(
            "SELECT data_acesso, snapshot_id FROM mapbiomas_cobertura "
            "WHERE data_acesso IS NOT NULL ORDER BY snapshot_id DESC LIMIT 1"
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


def _area_wfs_ha(con: Any, cod_imovel: str) -> float | None:
    if not _tabela_existe(con, "imovel"):
        return None
    cols = {
        str(r[0])
        for r in con.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'imovel'"
        ).fetchall()
    }
    if "area_ha" not in cols:
        return None
    row = con.execute(
        "SELECT area_ha FROM imovel WHERE cod_imovel = ?",
        [cod_imovel],
    ).fetchone()
    if row is None or row[0] is None:
        return None
    return float(row[0])


def _area_mapbiomas_ha(con: Any, cod_imovel: str) -> float | None:
    if not _tabela_existe(con, "mapbiomas_imovel"):
        return None
    row = con.execute(
        "SELECT area_ha FROM mapbiomas_imovel WHERE cod_imovel = ?",
        [cod_imovel],
    ).fetchone()
    if row is None or row[0] is None:
        return None
    return float(row[0])


def indicio_outra_versao_car(con: Any, cod_imovel: str) -> str | None:
    """Texto do indício R13 quando áreas divergem >1%; senão ``None``."""
    wfs = _area_wfs_ha(con, cod_imovel)
    mb = _area_mapbiomas_ha(con, cod_imovel)
    if not areas_imovel_divergem_mais_1pct(wfs, mb):
        return None
    return TEXTO_INDICIO_OUTRA_VERSAO_CAR


def _campos_area_car(con: Any, cod_imovel: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    texto = indicio_outra_versao_car(con, cod_imovel)
    if texto:
        out["indicio_outra_versao_car"] = texto
    return out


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


def materializar_fato_indicio_outra_versao(
    con: Any,
    cod_imovel: str,
    *,
    snapshot_id: str,
    mapbiomas_snapshot_id: str,
) -> dict[str, Any] | None:
    """Registro ``imovel_fato`` para a cláusula R13 de área >1% (quando houver)."""
    if not _tabela_existe(con, "alerta_mapbiomas_imovel"):
        return None
    texto = indicio_outra_versao_car(con, cod_imovel)
    if not texto:
        return None
    ibge = _cod_municipio_imovel(con, cod_imovel)
    data_br, _snap = _data_extracao(con, ibge)
    ids = json.dumps([snapshot_id, mapbiomas_snapshot_id], ensure_ascii=False)
    return {
        "cod_imovel": cod_imovel,
        "tipo_fato": "indicio_outra_versao_car",
        "valor": texto,
        "unidade": None,
        "fonte": f"{CITACAO_FONTE}, acessado em {data_br}",
        "data_fonte": data_br,
        "snapshot_ids": ids,
        "regra": REGRA_ID,
    }


def materializar_fato_t12(
    con: Any,
    cod_imovel: str,
    *,
    snapshot_id: str,
    mapbiomas_snapshot_id: str,
) -> dict[str, Any] | None:
    """Registro ``imovel_fato`` para a coluna ``alertas_mapbiomas_validados``."""
    if not _tabela_existe(con, "alerta_mapbiomas_imovel"):
        return None
    r = alertas_do_imovel(con, cod_imovel)
    if r["estado"] == "nao_consultado":
        valor = r["texto"]
        unidade = None
    else:
        valor = str(r["quantidade"])
        unidade = "alerta"
    ids = json.dumps([snapshot_id, mapbiomas_snapshot_id], ensure_ascii=False)
    return {
        "cod_imovel": cod_imovel,
        "tipo_fato": "alertas_mapbiomas_validados",
        "valor": valor,
        "unidade": unidade,
        "fonte": r["citacao"],
        "data_fonte": r["data_extracao"],
        "snapshot_ids": ids,
        "regra": REGRA_ID,
    }


def codigos_materializar_r13(
    con: Any,
    cod_municipio_ibge: str,
    codigos_triagem: list[str],
) -> list[str]:
    """Lote editorial ∪ imóveis com vínculo MapBiomas no município (T-12)."""
    codigos = {str(c).strip() for c in codigos_triagem if str(c).strip()}
    if _tabela_existe(con, "alerta_mapbiomas_imovel") and _tabela_existe(
        con, "imovel"
    ):
        for (cod,) in con.execute(
            """
            SELECT DISTINCT ami.cod_imovel
            FROM alerta_mapbiomas_imovel ami
            JOIN imovel i ON i.cod_imovel = ami.cod_imovel
            WHERE i.cod_municipio_ibge = ?
            """,
            [str(cod_municipio_ibge)],
        ).fetchall():
            codigos.add(str(cod))
    return sorted(codigos)


def snapshot_mapbiomas_municipio(con: Any, cod_municipio_ibge: str) -> str | None:
    _, snap = _data_extracao(con, cod_municipio_ibge)
    return None if snap == "não informado" else snap


def alertas_do_imovel(con: Any, cod_imovel: str) -> dict[str, Any]:
    """Estado R13 de um imóvel: com_alertas, sem_alertas ou nao_consultado."""
    ibge = _cod_municipio_imovel(con, cod_imovel)
    data_br, snapshot_id = _data_extracao(con, ibge)
    citacao = f"{CITACAO_FONTE}, acessado em {data_br}"
    corte = corte_r13()
    quantidade = contar_alertas_validados(con, cod_imovel)
    area_extra = _campos_area_car(con, cod_imovel)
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
            **area_extra,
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
            **area_extra,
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
        **area_extra,
    }
