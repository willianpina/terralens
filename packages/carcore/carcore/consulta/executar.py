"""Execução da consulta sobre o DuckDB (só snapshot local, sem rede)."""

from __future__ import annotations

import json
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from carcore.consulta.filtros import GRUPO_PARA_TEMAS, Filtro
from carcore.consulta.sql import (
    EXPR_MODULOS_FISCAIS,
    TIPO_FATO_ALERTAS_MAPBIOMAS_VALIDADOS,
    montar_fragmentos,
    sql_agregado_mapbiomas_validados,
)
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


def _fmt_coletado(valor: Any) -> str:
    """Data de coleta sem hora inventada.

    Só há hora no rótulo quando o registo a tem de verdade; uma data
    convertida para timestamp (meia-noite) mostra só ``dd/mm/aaaa``.
    Com fuso, a hora é mostrada em America/Sao_Paulo.
    """
    if valor is None:
        return "não informado"
    if isinstance(valor, datetime):
        if (valor.hour, valor.minute, valor.second) == (0, 0, 0):
            return valor.strftime("%d/%m/%Y")
        if valor.tzinfo is not None:
            valor = valor.astimezone(ZoneInfo("America/Sao_Paulo"))
        return valor.strftime("%d/%m/%Y %H:%M")
    return _fmt_data(valor)


def _fontes(con: Any) -> list[dict[str, Any]]:
    fontes: list[dict[str, Any]] = []
    if not _tabela_existe(con, "fonte_snapshot"):
        return fontes
    rows = con.execute(
        "SELECT snapshot_id, fonte, min(baixado_em) FROM fonte_snapshot "
        "GROUP BY snapshot_id, fonte ORDER BY snapshot_id, fonte"
    ).fetchall()
    for snapshot_id, fonte, baixado in rows:
        fontes.append(
            {
                "nome": str(fonte) if fonte else str(snapshot_id),
                "coletado_em": _fmt_coletado(baixado),
                "versao_do_dado": str(snapshot_id),
            }
        )
    return fontes


def _painel_agregado(con: Any, cod_ibge: str) -> dict[str, Any] | None:
    if not _tabela_existe(con, "municipio_painel_agregado"):
        return None
    sid = con.execute(
        "SELECT max(snapshot_id) FROM municipio_painel_agregado "
        "WHERE cod_municipio_ibge = ?",
        [cod_ibge],
    ).fetchone()[0]
    if not sid:
        return None
    row = con.execute(
        "SELECT payload FROM municipio_painel_agregado "
        "WHERE cod_municipio_ibge = ? AND snapshot_id = ?",
        [cod_ibge, sid],
    ).fetchone()
    if not row or not row[0]:
        return None
    return json.loads(str(row[0]))


def _cobertura_mapbiomas(
    con: Any, cod_municipio_ibge: str | None = None
) -> dict[str, Any]:
    if not _tabela_existe(con, "mapbiomas_cobertura"):
        return {}
    municipios = [
        str(r[0])
        for r in con.execute(
            "SELECT DISTINCT cod_municipio_ibge FROM mapbiomas_cobertura "
            "WHERE cod_municipio_ibge IS NOT NULL "
            "ORDER BY cod_municipio_ibge"
        ).fetchall()
    ]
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
        if not row:
            return {
                "municipios": municipios,
                "data_acesso": None,
                "snapshot_id": None,
                "imoveis_referencia": 0,
            }
        snap_mb = str(row[1])
        n_ref = con.execute(
            "SELECT count(*) FROM mapbiomas_cobertura "
            "WHERE cod_imovel IS NOT NULL AND snapshot_id = ?",
            [snap_mb],
        ).fetchone()[0]
        return {
            "municipios": municipios,
            "data_acesso": row[0],
            "snapshot_id": snap_mb,
            "imoveis_referencia": int(n_ref),
        }
    row = con.execute(
        "SELECT data_acesso, snapshot_id FROM mapbiomas_cobertura "
        "WHERE data_acesso IS NOT NULL ORDER BY snapshot_id DESC LIMIT 1"
    ).fetchone()
    snap_mb = str(row[1]) if row and row[1] else None
    n_ref = (
        con.execute(
            "SELECT count(*) FROM mapbiomas_cobertura "
            "WHERE cod_imovel IS NOT NULL AND snapshot_id = ?",
            [snap_mb],
        ).fetchone()[0]
        if snap_mb
        else 0
    )
    return {
        "municipios": municipios,
        "data_acesso": row[0] if row else None,
        "snapshot_id": snap_mb,
        "imoveis_referencia": int(n_ref),
    }


def _cobertura_app_recompor(con: Any) -> list[str]:
    """Municípios que alimentaram `app_recompor` (derivados dos dados)."""
    if not _tabela_existe(con, "app_recompor") or not _tabela_existe(con, "imovel"):
        return []
    return [
        str(r[0])
        for r in con.execute(
            "SELECT DISTINCT i.cod_municipio_ibge FROM app_recompor a "
            "JOIN imovel i ON i.cod_imovel = a.cod_imovel"
        ).fetchall()
    ]


def _avisos(con: Any, filtro: Filtro) -> list[str]:
    avisos = [AVISO_NAO_PARECER]
    if filtro.condicao_alterada_de is not None or filtro.condicao_alterada_ate is not None:
        avisos.append(AVISO_DATA_CONDICAO)
    if filtro.tem_app_a_recompor is not None:
        cobertos = _cobertura_app_recompor(con)
        cobertura_txt = ", ".join(cobertos) if cobertos else "nenhuma"
        pedidos = filtro.cod_municipio_ibge or []
        if not pedidos:
            # Sem município no filtro, o recorte não está contido na
            # cobertura: não pode parecer cobertura nacional.
            avisos.append(
                "APP a recompor só foi consultada para o(s) município(s) "
                f"coberto(s): {cobertura_txt}; fora deles o dado não foi "
                "consultado, e a ausência de APP a recompor não é certeza "
                "de que não exista APP a recompor"
            )
        else:
            fora = [c for c in pedidos if c not in set(cobertos)]
            if fora:
                avisos.append(
                    "APP a recompor não foi consultada para o(s) município(s) "
                    + ", ".join(fora)
                    + " (a cobertura carregada é só: "
                    + cobertura_txt
                    + "); a ausência de APP a recompor nesses municípios não é "
                    "certeza de que não exista APP a recompor"
                )
    if filtro.tem_alerta_mapbiomas_desde is not None:
        cobertura = _cobertura_mapbiomas(con)
        data_br = _fmt_data(cobertura.get("data_acesso"))
        avisos.append(f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}")
        municipios_cobertos = ", ".join(cobertura.get("municipios", []))
        avisos.append(
            "Cobertura MapBiomas Alerta: só o(s) município(s) "
            f"{municipios_cobertos} e "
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


def _fato_mapbiomas_validados_disponivel(con: Any) -> bool:
    if not _tabela_existe(con, "imovel_fato"):
        return False
    row = con.execute(
        "SELECT 1 FROM imovel_fato WHERE tipo_fato = ? LIMIT 1",
        [TIPO_FATO_ALERTAS_MAPBIOMAS_VALIDADOS],
    ).fetchone()
    return row is not None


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
    frag_pagina = montar_fragmentos(filtro)
    explicada = list(frag_pagina.explicada)

    # Contagem e agregados sobre o mesmo FROM/WHERE, sem o cursor da
    # página e sem o LIMIT: fragmentos explícitos, sem fatiar texto SQL.
    frag_total = montar_fragmentos(filtro.model_copy(update={"cursor": None}))
    expr = EXPR_MODULOS_FISCAIS
    sql_contagem = (
        "SELECT count(*) AS n, coalesce(sum(i.area_ha), 0) AS area, "
        f"sum(CASE WHEN {expr} <= 4 THEN 1 ELSE 0 END) AS ate_4, "
        f"sum(CASE WHEN {expr} > 4 AND {expr} <= 15 THEN 1 ELSE 0 END) AS de_4_a_15, "
        f"sum(CASE WHEN {expr} > 15 THEN 1 ELSE 0 END) AS acima_15, "
        f"sum(CASE WHEN {expr} IS NULL THEN 1 ELSE 0 END) AS nao_info "
        f"{frag_total.from_where}"
    )
    n_total, area, ate_4, de_4_a_15, acima_15, nao_info = con.execute(
        sql_contagem, list(frag_total.parametros_filtro)
    ).fetchone()

    imoveis_com_alerta_mapbiomas: int | None = None
    total_alertas_mapbiomas_validados: int | None = None
    if _fato_mapbiomas_validados_disponivel(con):
        n_imv_mb, soma_mb = con.execute(
            sql_agregado_mapbiomas_validados(frag_total.from_where),
            list(frag_total.parametros_filtro),
        ).fetchone()
        imoveis_com_alerta_mapbiomas = int(n_imv_mb or 0)
        total_alertas_mapbiomas_validados = int(soma_mb or 0)

    cur = con.execute(frag_pagina.texto_sql, frag_pagina.parametros)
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
        "imoveis_com_alerta_mapbiomas": imoveis_com_alerta_mapbiomas,
        "total_alertas_mapbiomas_validados": total_alertas_mapbiomas_validados,
        "linhas": linhas,
        "proximo_cursor": proximo,
        "fontes": _fontes(con),
        "avisos": _avisos(con, filtro),
        "ms": ms,
    }


_TAMANHO_LOTE_GEOMETRIA = 500


def geometrias_dos_imoveis(
    con: Any,
    codigos: list[str],
    *,
    tamanho_lote: int = _TAMANHO_LOTE_GEOMETRIA,
) -> dict[str, Any]:
    """Geometrias GeoJSON dos imóveis pedidos, lidas de ``imovel.geom``.

    Devolve ``{cod_imovel: geometria}`` com a geometria já descodificada
    (o objeto GeoJSON que ``ST_AsGeoJSON`` produz). Só entram imóveis
    pedidos que tenham geometria; código sem linha ou com ``geom``
    ausente simplesmente não aparece no dicionário — quem chama decide
    como contar e avisar. Todo o SQL é montado aqui, no motor, só com
    placeholders ``?``; nenhum código entra no texto da consulta.

    A leitura é feita em lotes para o ``IN`` não crescer sem limite
    (a consulta devolve no máximo ``LIMITE_TETO`` imóveis). Em runtime
    só se faz ``LOAD spatial`` — nunca ``INSTALL``; se a extensão ou a
    coluna não existirem neste ambiente, o erro do DuckDB propaga e a
    camada HTTP degrada para ``503``.

    O ``LOAD`` é tentado mesmo sem códigos e a sua falha propaga: um
    resultado vazio num ambiente sem geometria não pode fingir-se
    disponível. Sem códigos, nenhuma consulta de geometria é executada.
    """
    if tamanho_lote < 1:
        raise ValueError("tamanho_lote deve ser positivo")
    unicos = list(dict.fromkeys(c for c in codigos if c))

    con.execute("LOAD spatial;")
    if not unicos:
        return {}

    geometrias: dict[str, Any] = {}
    for inicio in range(0, len(unicos), tamanho_lote):
        lote = unicos[inicio : inicio + tamanho_lote]
        placeholders = ", ".join("?" for _ in lote)
        linhas = con.execute(
            "SELECT cod_imovel, ST_AsGeoJSON(geom) AS geometria "
            f"FROM imovel WHERE cod_imovel IN ({placeholders}) "
            "AND geom IS NOT NULL",
            lote,
        ).fetchall()
        for cod_imovel, geometria in linhas:
            if geometria is None:
                continue
            if isinstance(geometria, bytes):
                geometria = geometria.decode("utf-8")
            if isinstance(geometria, str):
                geometria = json.loads(geometria)
            if isinstance(geometria, dict):
                geometrias[str(cod_imovel)] = geometria
    return geometrias


# Índice de geometrias de um GeoJSON de snapshot, por caminho: o
# ficheiro é relido só quando muda em disco (data de modificação).
_INDICE_GEOJSON: dict[str, tuple[int, dict[str, Any]]] = {}


def _indice_geojson(caminho: Path) -> dict[str, Any]:
    """Índice ``{cod_imovel: geometria}`` de um GeoJSON de snapshot."""
    chave = str(caminho)
    modificado = caminho.stat().st_mtime_ns
    guardado = _INDICE_GEOJSON.get(chave)
    if guardado is not None and guardado[0] == modificado:
        return guardado[1]
    dados = json.loads(caminho.read_bytes().decode("utf-8"))
    indice: dict[str, Any] = {}
    for feature in dados.get("features") or []:
        propriedades = feature.get("properties") or {}
        codigo = propriedades.get("cod_imovel")
        geometria = feature.get("geometry")
        if codigo and isinstance(geometria, dict):
            indice[str(codigo)] = geometria
    _INDICE_GEOJSON[chave] = (modificado, indice)
    return indice


def geometrias_do_geojson(codigos: list[str], caminho: str | Path) -> dict[str, Any]:
    """Geometrias dos imóveis pedidos, lidas do GeoJSON do snapshot.

    Segunda fonte local, para ambientes onde ``imovel.geom`` não pode
    ser lido (a extensão ``spatial`` do DuckDB não carrega — por
    exemplo, bloqueada pela política do Windows). Lê o ficheiro
    GeoJSON do snapshot WFS de onde o banco foi ingerido e devolve
    ``{cod_imovel: geometria}`` só dos códigos pedidos que lá existam:
    o mesmo contrato de `geometrias_dos_imoveis`. Ficheiro em falta
    ou inválido propaga o erro (``OSError``/``ValueError``) e quem
    chama degrada — geometria nunca é inventada.
    """
    indice = _indice_geojson(Path(caminho))
    unicos = list(dict.fromkeys(c for c in codigos if c))
    return {cod: indice[cod] for cod in unicos if cod in indice}


def _metadados_municipio(con: Any, cod_ibge: str) -> dict[str, str]:
    nome = "não informado"
    uf = "não informado"
    if _tabela_existe(con, "municipio"):
        row = con.execute(
            "SELECT nome, uf FROM municipio WHERE cod_municipio_ibge = ?",
            [cod_ibge],
        ).fetchone()
        if row:
            nome = str(row[0] or nome)
            if row[1] is not None and str(row[1]).strip():
                uf = str(row[1])
    if uf == "não informado":
        linha = con.execute(
            "SELECT max(uf) FROM imovel WHERE cod_municipio_ibge = ?",
            [cod_ibge],
        ).fetchone()
        if linha and linha[0] is not None and str(linha[0]).strip():
            uf = str(linha[0])
    return {"nome_municipio": nome, "uf": uf}


def municipios_disponiveis(con: Any) -> dict[str, Any]:
    """Municípios com imóveis na base ingerida (lista fechada da demo)."""
    if _tabela_existe(con, "municipio"):
        rows = con.execute(
            """
            SELECT i.cod_municipio_ibge,
              coalesce(max(m.nome), 'não informado') AS nome,
              coalesce(max(m.uf), max(i.uf), 'não informado') AS uf,
              count(*) AS n
            FROM imovel i
            LEFT JOIN municipio m ON m.cod_municipio_ibge = i.cod_municipio_ibge
            WHERE i.cod_municipio_ibge IS NOT NULL
              AND trim(i.cod_municipio_ibge) <> ''
            GROUP BY i.cod_municipio_ibge
            ORDER BY i.cod_municipio_ibge
            """
        ).fetchall()
        return {
            "municipios": [
                {
                    "cod_municipio_ibge": str(cod),
                    "nome_municipio": str(nome),
                    "uf": str(uf) if uf is not None else "não informado",
                    "wfs_imoveis": int(n),
                }
                for cod, nome, uf, n in rows
            ]
        }
    rows = con.execute(
        "SELECT cod_municipio_ibge, max(uf) AS uf, count(*) AS n "
        "FROM imovel "
        "WHERE cod_municipio_ibge IS NOT NULL AND trim(cod_municipio_ibge) <> '' "
        "GROUP BY cod_municipio_ibge "
        "ORDER BY cod_municipio_ibge"
    ).fetchall()
    return {
        "municipios": [
            {
                "cod_municipio_ibge": str(cod),
                "nome_municipio": "não informado",
                "uf": str(uf) if uf is not None else "não informado",
                "wfs_imoveis": int(n),
            }
            for cod, uf, n in rows
        ]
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

    # Painel municipal (tela d3-3): distribuição completa da condição no
    # WFS e série mensal da última mudança de condição em 2026, para o
    # dashboard em linha do tempo do briefing do Desafio 3.
    distribuicao = [
        {"condicao": str(rotulo), "imoveis": int(n)}
        for rotulo, n in con.execute(
            "SELECT condicao, count(*) FROM imovel "
            "WHERE cod_municipio_ibge = ? GROUP BY condicao ORDER BY count(*) DESC",
            [cod_ibge],
        ).fetchall()
    ]
    rotulos_pend = list(GRUPO_PARA_TEMAS["analisado_com_pendencias"])
    placeholders_pend = ", ".join("?" for _ in rotulos_pend)
    mensal_total = {
        int(mes): int(n)
        for mes, n in con.execute(
            "SELECT CAST(extract(month FROM CAST(t.data_alteracao_condicao AS DATE)) AS INT), "
            "count(DISTINCT t.registro_car) FROM imovel_temas t "
            "JOIN imovel i ON i.cod_imovel = t.registro_car "
            "WHERE i.cod_municipio_ibge = ? "
            "AND CAST(t.data_alteracao_condicao AS DATE) >= CAST('2026-01-01' AS DATE) "
            "AND CAST(t.data_alteracao_condicao AS DATE) <= CAST('2026-12-31' AS DATE) "
            "GROUP BY 1",
            [cod_ibge],
        ).fetchall()
    }
    mensal_pend = {
        int(mes): int(n)
        for mes, n in con.execute(
            "SELECT CAST(extract(month FROM CAST(t.data_alteracao_condicao AS DATE)) AS INT), "
            "count(DISTINCT t.registro_car) FROM imovel_temas t "
            "JOIN imovel i ON i.cod_imovel = t.registro_car "
            "WHERE i.cod_municipio_ibge = ? "
            f"AND t.condicao_cadastro_normalizada IN ({placeholders_pend}) "
            "AND CAST(t.data_alteracao_condicao AS DATE) >= CAST('2026-01-01' AS DATE) "
            "AND CAST(t.data_alteracao_condicao AS DATE) <= CAST('2026-12-31' AS DATE) "
            "GROUP BY 1",
            [cod_ibge, *rotulos_pend],
        ).fetchall()
    }
    serie_mensal = [
        {
            "mes": mes,
            "total": mensal_total.get(mes, 0),
            "com_pendencias": mensal_pend.get(mes, 0),
        }
        for mes in range(1, 13)
    ]

    meta_mun = _metadados_municipio(con, cod_ibge)
    resultado: dict[str, Any] = {
        "cod_municipio_ibge": cod_ibge,
        "nome_municipio": meta_mun["nome_municipio"],
        "uf": meta_mun["uf"],
        "wfs_imoveis": int(wfs),
        "temas_codigos": int(temas),
        "sobreposicao_origem": sobrep,
        "tem_app_a_recompor": int(app_n),
        "contexto_2026": contexto,
        "condicao_distribuicao": distribuicao,
        "ultima_mudanca_mensal_2026": serie_mensal,
        "fontes": _fontes(con),
        "avisos": [AVISO_NAO_PARECER],
        "ms": int((time.perf_counter() - inicio) * 1000),
    }

    cobertura = _cobertura_mapbiomas(con, cod_ibge)
    if cod_ibge in set(cobertura.get("municipios", [])) and cobertura.get(
        "snapshot_id"
    ):
        # Totais públicos do resumo: só a FONTE DO MUNICÍPIO. Alertas que
        # só existem no ficheiro de referência (ex.: 1039437) nunca entram
        # aqui; a união 81 é o acervo da R13 por imóvel, não total público.
        total_municipio = 0
        cruzados, imoveis_com = 0, 0
        if _tabela_existe(con, "alerta_mapbiomas_municipio"):
            # Sempre por recorte (município + snapshot MapBiomas da
            # cobertura): outro município ou outro snapshot no acervo
            # não pode mexer nestes totais.
            snap_mb = cobertura.get("snapshot_id")
            total_municipio = con.execute(
                "SELECT count(*) FROM alerta_mapbiomas_municipio "
                "WHERE cod_municipio_ibge = ? AND snapshot_id = ?",
                [cod_ibge, snap_mb],
            ).fetchone()[0]
            cruzados, imoveis_com = con.execute(
                "SELECT count(DISTINCT ami.alert_code), "
                "count(DISTINCT ami.cod_imovel) "
                "FROM alerta_mapbiomas_imovel ami "
                "JOIN alerta_mapbiomas_municipio amm "
                "ON amm.alert_code = ami.alert_code "
                "AND amm.cod_municipio_ibge = ? AND amm.snapshot_id = ? "
                "JOIN imovel i ON i.cod_imovel = ami.cod_imovel "
                "WHERE i.cod_municipio_ibge = ?",
                [cod_ibge, snap_mb, cod_ibge],
            ).fetchone()
        data_br = _fmt_data(cobertura.get("data_acesso"))
        resultado["mapbiomas"] = {
            "alertas_municipio_total": int(total_municipio),
            "alertas_cruzados_imoveis": int(cruzados),
            "imoveis_com_alerta": int(imoveis_com),
            "citacao": f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}",
        }
        resultado["avisos"].append(
            f"MapBiomas Alerta, CC BY 4.0, acessado em {data_br}"
        )

    painel = _painel_agregado(con, cod_ibge)
    if painel:
        for chave in ("ibama", "prodes_2025", "deter_2026"):
            if chave in painel:
                resultado[chave] = painel[chave]
    return resultado
