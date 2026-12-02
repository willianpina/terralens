"""Execução da consulta sobre o DuckDB (só snapshot local, sem rede)."""

from __future__ import annotations

import time
from datetime import date, datetime
from typing import Any

from carcore.consulta.filtros import GRUPO_PARA_TEMAS, Filtro
from carcore.consulta.sql import montar_consulta
from carcore.util import AVISO_NAO_PARECER, campo_ausente

AVISO_DATA_CONDICAO = (
    "A data usada é a da última mudança de condição, não a data exata da análise."
)


def _tabela_existe(con: Any, nome: str) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [nome],
    ).fetchone()
    return bool(row and row[0])


def _fmt_data(valor: Any) -> str:
    if valor is None:
        return "não informado"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor)
    try:
        return date.fromisoformat(texto[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return texto


def _fontes(con: Any) -> list[dict[str, Any]]:
    fontes: list[dict[str, Any]] = []
    if not _tabela_existe(con, "fonte_snapshot"):
        return fontes
    rows = con.execute(
        "SELECT snapshot_id, min(baixado_em) FROM fonte_snapshot "
        "GROUP BY snapshot_id ORDER BY snapshot_id"
    ).fetchall()
    for snapshot_id, baixado in rows:
        coletado = (
            baixado.strftime("%d/%m/%Y %H:%M")
            if hasattr(baixado, "strftime")
            else _fmt_data(baixado)
        )
        fontes.append(
            {
                "nome": f"Snapshot {snapshot_id}",
                "coletado_em": coletado,
                "versao_do_dado": str(snapshot_id),
            }
        )
    return fontes


def _cobertura_mapbiomas(con: Any) -> dict[str, Any]:
    if not _tabela_existe(con, "mapbiomas_cobertura"):
        return {}
    municipios = [
        str(r[0])
        for r in con.execute(
            "SELECT DISTINCT cod_municipio_ibge FROM mapbiomas_cobertura "
            "WHERE cod_municipio_ibge IS NOT NULL"
        ).fetchall()
    ]
    row = con.execute(
        "SELECT data_acesso, snapshot_id FROM mapbiomas_cobertura "
        "WHERE data_acesso IS NOT NULL LIMIT 1"
    ).fetchone()
    n_ref = con.execute(
        "SELECT count(*) FROM mapbiomas_cobertura WHERE cod_imovel IS NOT NULL"
    ).fetchone()[0]
    return {
        "municipios": municipios,
        "data_acesso": row[0] if row else None,
        "snapshot_id": row[1] if row else None,
        "imoveis_referencia": int(n_ref),
    }


def _avisos(con: Any, filtro: Filtro) -> list[str]:
    avisos = [AVISO_NAO_PARECER]
    if filtro.condicao_alterada_de is not None or filtro.condicao_alterada_ate is not None:
        avisos.append(AVISO_DATA_CONDICAO)
    if filtro.tem_alerta_mapbiomas_desde is not None:
        cobertura = _cobertura_mapbiomas(con)
        data_br = _fmt_data(cobertura.get("data_acesso"))
        avisos.append(f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}")
        avisos.append(
            "Cobertura MapBiomas Alerta: só Sorriso-MT e "
            f"{cobertura.get('imoveis_referencia', 0)} imóveis de referência "
            f"no snapshot de {data_br}; fora disso o dado não foi consultado, "
            "e isso não significa ausência de alerta"
        )
        pedidos = filtro.cod_municipio_ibge or []
        fora = [c for c in pedidos if c not in set(cobertura.get("municipios", []))]
        if fora:
            avisos.append(
                "Município(s) fora da cobertura MapBiomas Alerta: "
                + ", ".join(fora)
                + "; ausência de alerta nestes municípios não é certeza de "
                "que não exista alerta"
            )
    return avisos


def _valor(campo_valor: Any) -> Any:
    valor = campo_ausente(campo_valor)
    if valor is None or isinstance(valor, str):
        return valor
    if isinstance(valor, datetime):
        return valor.isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    return valor


def consultar(con: Any, filtro: Filtro) -> dict[str, Any]:
    """Executa o filtro e devolve resultados, resumo e proveniência."""
    inicio = time.perf_counter()
    texto_sql, params, explicada = montar_consulta(filtro)

    sem_cursor = filtro.model_copy(update={"cursor": None})
    sql_base, params_base, _ = montar_consulta(sem_cursor)
    sql_contagem = sql_base.split(" ORDER BY ")[0].replace(
        sql_base.split(" FROM ")[0],
        "SELECT count(*) AS n, coalesce(sum(i.area_ha), 0) AS area, "
        "sum(CASE WHEN coalesce(t.modulos_fiscais, i.m_fiscal) <= 4 THEN 1 ELSE 0 END) AS ate_4, "
        "sum(CASE WHEN coalesce(t.modulos_fiscais, i.m_fiscal) > 4 "
        "AND coalesce(t.modulos_fiscais, i.m_fiscal) <= 15 THEN 1 ELSE 0 END) AS de_4_a_15, "
        "sum(CASE WHEN coalesce(t.modulos_fiscais, i.m_fiscal) > 15 THEN 1 ELSE 0 END) AS acima_15, "
        "sum(CASE WHEN coalesce(t.modulos_fiscais, i.m_fiscal) IS NULL THEN 1 ELSE 0 END) AS nao_info",
        1,
    )
    params_contagem = params_base[:-1]
    n_total, area, ate_4, de_4_a_15, acima_15, nao_info = con.execute(
        sql_contagem, params_contagem
    ).fetchone()

    cur = con.execute(texto_sql, params)
    colunas = [d[0] for d in cur.description]
    linhas = [
        {col: _valor(val) for col, val in zip(colunas, row, strict=True)}
        for row in cur.fetchall()
    ]
    proximo = None
    if len(linhas) == filtro.limite and "cod_imovel" in colunas and linhas:
        proximo = linhas[-1]["cod_imovel"]

    ms = int((time.perf_counter() - inicio) * 1000)
    return {
        "filtro_normalizado": filtro.model_dump(mode="json"),
        "consulta_explicada": explicada,
        "n_resultados": int(n_total),
        "area_declarada_ha": round(float(area or 0), 2),
        "area_declarada_rotulo": "soma das áreas declaradas",
        "perfil_modulos_fiscais": {
            "ate_4": int(ate_4 or 0),
            "de_4_a_15": int(de_4_a_15 or 0),
            "acima_de_15": int(acima_15 or 0),
            "nao_informado": int(nao_info or 0),
        },
        "linhas": linhas,
        "proximo_cursor": proximo,
        "fontes": _fontes(con),
        "avisos": _avisos(con, filtro),
        "ms": ms,
    }


def resumo_municipio(con: Any, cod_ibge: str) -> dict[str, Any]:
    """Resumo de um município: WFS, Temas, sobreposição, APP e contexto 2026."""
    inicio = time.perf_counter()
    wfs = con.execute(
        "SELECT count(*) FROM imovel WHERE cod_municipio_ibge = ?", [cod_ibge]
    ).fetchone()[0]
    temas = con.execute(
        "SELECT count(DISTINCT t.registro_car) FROM imovel_temas t "
        "JOIN imovel i ON i.cod_imovel = t.registro_car "
        "WHERE i.cod_municipio_ibge = ?",
        [cod_ibge],
    ).fetchone()[0]
    sobrep: dict[str, int] = {}
    if _tabela_existe(con, "sobreposicao"):
        for origem, n in con.execute(
            "SELECT s.origem, count(DISTINCT s.registro_car) FROM sobreposicao s "
            "JOIN imovel i ON i.cod_imovel = s.registro_car "
            "WHERE i.cod_municipio_ibge = ? AND s.origem <> '' GROUP BY s.origem",
            [cod_ibge],
        ).fetchall():
            sobrep[str(origem)] = int(n)
    app_n = 0
    if _tabela_existe(con, "app_recompor"):
        app_n = con.execute(
            "SELECT count(DISTINCT a.cod_imovel) FROM app_recompor a "
            "JOIN imovel i ON i.cod_imovel = a.cod_imovel "
            "WHERE i.cod_municipio_ibge = ?",
            [cod_ibge],
        ).fetchone()[0]

    grupos_contexto = {
        "aguardando_regularizacao": "analisado_aguardando_regularizacao",
        "com_pendencias": "analisado_com_pendencias",
        "em_conformidade": "analisado_em_conformidade",
        "em_regularizacao": "em_regularizacao",
    }
    contexto: dict[str, int] = {}
    for chave, grupo in grupos_contexto.items():
        rotulos = list(GRUPO_PARA_TEMAS[grupo])
        placeholders = ", ".join("?" for _ in rotulos)
        n = con.execute(
            "SELECT count(DISTINCT t.registro_car) FROM imovel_temas t "
            "JOIN imovel i ON i.cod_imovel = t.registro_car "
            "WHERE i.cod_municipio_ibge = ? "
            f"AND t.condicao_cadastro_normalizada IN ({placeholders}) "
            "AND CAST(t.data_alteracao_condicao AS DATE) >= CAST('2026-01-01' AS DATE) "
            "AND CAST(t.data_alteracao_condicao AS DATE) <= CAST('2026-12-31' AS DATE)",
            [cod_ibge, *rotulos],
        ).fetchone()[0]
        contexto[chave] = int(n)
    contexto["total"] = sum(contexto.values())

    resultado: dict[str, Any] = {
        "cod_municipio_ibge": cod_ibge,
        "wfs_imoveis": int(wfs),
        "temas_codigos": int(temas),
        "sobreposicao_origem": sobrep,
        "tem_app_a_recompor": int(app_n),
        "contexto_2026": contexto,
        "fontes": _fontes(con),
        "avisos": [AVISO_NAO_PARECER],
        "ms": int((time.perf_counter() - inicio) * 1000),
    }

    cobertura = _cobertura_mapbiomas(con)
    if cod_ibge in set(cobertura.get("municipios", [])):
        alertas_unicos, imoveis_com = con.execute(
            "SELECT count(DISTINCT ami.alert_code), count(DISTINCT ami.cod_imovel) "
            "FROM alerta_mapbiomas_imovel ami "
            "JOIN imovel i ON i.cod_imovel = ami.cod_imovel "
            "WHERE i.cod_municipio_ibge = ?",
            [cod_ibge],
        ).fetchone()
        data_br = _fmt_data(cobertura.get("data_acesso"))
        resultado["mapbiomas"] = {
            "alertas_unicos": int(alertas_unicos),
            "imoveis_com_alerta": int(imoveis_com),
            "citacao": f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}",
        }
        resultado["avisos"].append(
            f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}"
        )
    return resultado
