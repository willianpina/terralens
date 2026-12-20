"""Montador de SQL da consulta: só fragmentos fechados, valores em ``?``."""

from __future__ import annotations

from dataclasses import dataclass

from carcore.consulta.filtros import CAMPOS_PERMITIDOS, GRUPO_PARA_TEMAS, Filtro
from carcore.util import normalizar_rotulo

# Expressão única de módulos fiscais (filtro, coluna e perfil usam a mesma):
# Temas quando existe; senão o módulo fiscal declarado no WFS.
EXPR_MODULOS_FISCAIS = "coalesce(t.modulos_fiscais, i.m_fiscal)"

TIPO_FATO_ALERTAS_MAPBIOMAS_VALIDADOS = "alertas_mapbiomas_validados"
_JOIN_TEMAS = "LEFT JOIN imovel_temas t ON t.registro_car = i.cod_imovel"
_JOIN_IMOVEL_FATO_MB = (
    " LEFT JOIN imovel_fato f_mb ON f_mb.cod_imovel = i.cod_imovel "
    f"AND f_mb.tipo_fato = '{TIPO_FATO_ALERTAS_MAPBIOMAS_VALIDADOS}'"
)
# Valor numérico do fato R13 (alertCode distintos por imóvel); ausente ou texto → NULL.
_EXPR_VALOR_ALERTAS_MB_VALIDADOS = (
    "CASE WHEN f_mb.valor IS NOT NULL AND trim(f_mb.valor) <> '' "
    "AND lower(trim(f_mb.valor)) NOT IN ('não informado', 'nao_consultado') "
    "AND try_cast(replace(f_mb.valor, ',', '.') AS DOUBLE) IS NOT NULL "
    "AND try_cast(replace(f_mb.valor, ',', '.') AS DOUBLE) > 0 "
    "THEN try_cast(replace(f_mb.valor, ',', '.') AS DOUBLE) END"
)

# Nome público -> expressão SQL (lista fechada; nunca vem do utilizador).
COLUNAS_SQL: dict[str, str] = {
    "cod_imovel": "i.cod_imovel",
    "uf": "i.uf",
    "cod_municipio_ibge": "i.cod_municipio_ibge",
    "status_imovel": "i.status_imovel",
    "condicao_wfs": "i.condicao",
    "condicao_temas": "t.condicao_cadastro_normalizada",
    "area_ha": "i.area_ha",
    "modulos_fiscais": EXPR_MODULOS_FISCAIS,
    "tipo_imovel": "i.tipo_imovel",
    "data_inscricao": "t.data_inscricao",
    "data_alteracao_condicao": "t.data_alteracao_condicao",
    "data_ultima_retificacao": "t.data_ultima_retificacao",
    "adesao_pra": "t.solicitacao_adesao_pra",
    "area_temas_ha": "t.area_do_imovel",
}

TABELAS_PERMITIDAS = frozenset(
    {
        "imovel",
        "imovel_temas",
        "sobreposicao",
        "app_recompor",
        "alerta_mapbiomas",
        "alerta_mapbiomas_imovel",
    }
)

CAMPOS_PADRAO = (
    "cod_imovel",
    "uf",
    "cod_municipio_ibge",
    "status_imovel",
    "condicao_wfs",
    "condicao_temas",
    "area_ha",
    "modulos_fiscais",
)


def _placeholders(n: int) -> str:
    return ", ".join("?" for _ in range(n))


@dataclass(frozen=True)
class FragmentosConsulta:
    """Fragmentos estáveis da consulta, para página e contagem.

    ``from_where`` é o trecho ``FROM ... [WHERE ...]`` (com o cursor,
    quando presente). ``parametros_filtro`` são só os parâmetros desse
    trecho — o ``limite`` vai à parte, nunca assumido como "último
    parâmetro" de uma lista fatiada.
    """

    campos: tuple[str, ...]
    select_sql: str
    from_where: str
    parametros_filtro: tuple
    limite: int
    explicada: tuple[str, ...]

    @property
    def texto_sql(self) -> str:
        return (
            f"SELECT {self.select_sql} {self.from_where} "
            "ORDER BY i.cod_imovel LIMIT ?"
        )

    @property
    def parametros(self) -> list:
        return [*self.parametros_filtro, self.limite]


def montar_fragmentos(filtro: Filtro) -> FragmentosConsulta:
    """Monta os fragmentos fechados da consulta a partir do filtro."""
    campos = list(filtro.campos) if filtro.campos else list(CAMPOS_PADRAO)
    for campo in campos:
        if campo not in CAMPOS_PERMITIDOS or campo not in COLUNAS_SQL:
            raise ValueError(f"Campo fora da lista fechada: {campo}")
    select = ", ".join(f"{COLUNAS_SQL[c]} AS {c}" for c in campos)
    from_where = (
        "FROM imovel i "
        "LEFT JOIN imovel_temas t ON t.registro_car = i.cod_imovel"
    )
    where: list[str] = []
    params: list = []
    explicada: list[str] = []

    if filtro.uf is not None:
        where.append("i.uf = ?")
        params.append(filtro.uf)
        explicada.append(f"UF = {filtro.uf}")
    if filtro.cod_municipio_ibge:
        where.append(f"i.cod_municipio_ibge IN ({_placeholders(len(filtro.cod_municipio_ibge))})")
        params.extend(filtro.cod_municipio_ibge)
        explicada.append(
            "município(s) IBGE (pelo WFS): " + ", ".join(filtro.cod_municipio_ibge)
        )
    if filtro.condicao:
        rotulos = [normalizar_rotulo(c) for c in filtro.condicao]
        where.append(
            f"t.condicao_cadastro_normalizada IN ({_placeholders(len(rotulos))})"
        )
        params.extend(rotulos)
        explicada.append("condição (Temas): " + ", ".join(filtro.condicao))
    if filtro.condicao_grupo is not None:
        rotulos = list(GRUPO_PARA_TEMAS[filtro.condicao_grupo])
        where.append(
            f"t.condicao_cadastro_normalizada IN ({_placeholders(len(rotulos))})"
        )
        params.extend(rotulos)
        explicada.append(
            f"grupo de condição {filtro.condicao_grupo} (Temas): " + ", ".join(rotulos)
        )
    if filtro.condicao_alterada_de is not None:
        where.append("CAST(t.data_alteracao_condicao AS DATE) >= ?")
        params.append(filtro.condicao_alterada_de)
        explicada.append(
            f"condição alterada desde {filtro.condicao_alterada_de.isoformat()}"
        )
    if filtro.condicao_alterada_ate is not None:
        where.append("CAST(t.data_alteracao_condicao AS DATE) <= ?")
        params.append(filtro.condicao_alterada_ate)
        explicada.append(
            f"condição alterada até {filtro.condicao_alterada_ate.isoformat()}"
        )
    if filtro.condicao_wfs:
        where.append(f"i.condicao IN ({_placeholders(len(filtro.condicao_wfs))})")
        params.extend(filtro.condicao_wfs)
        explicada.append("condição (WFS): " + ", ".join(filtro.condicao_wfs))
    if filtro.status_imovel:
        where.append(f"i.status_imovel IN ({_placeholders(len(filtro.status_imovel))})")
        params.extend(filtro.status_imovel)
        explicada.append("situação do imóvel: " + ", ".join(filtro.status_imovel))
    if filtro.tipo_imovel:
        where.append(f"i.tipo_imovel IN ({_placeholders(len(filtro.tipo_imovel))})")
        params.extend(filtro.tipo_imovel)
        explicada.append("tipo de imóvel: " + ", ".join(filtro.tipo_imovel))
    if filtro.modulos_fiscais_min is not None:
        where.append(f"{EXPR_MODULOS_FISCAIS} >= ?")
        params.append(filtro.modulos_fiscais_min)
        explicada.append(f"módulos fiscais >= {filtro.modulos_fiscais_min}")
    if filtro.modulos_fiscais_max is not None:
        where.append(f"{EXPR_MODULOS_FISCAIS} <= ?")
        params.append(filtro.modulos_fiscais_max)
        explicada.append(f"módulos fiscais <= {filtro.modulos_fiscais_max}")
    if filtro.area_ha_min is not None:
        where.append("i.area_ha >= ?")
        params.append(filtro.area_ha_min)
        explicada.append(f"área declarada >= {filtro.area_ha_min} ha")
    if filtro.area_ha_max is not None:
        where.append("i.area_ha <= ?")
        params.append(filtro.area_ha_max)
        explicada.append(f"área declarada <= {filtro.area_ha_max} ha")
    if filtro.retificado_de is not None:
        where.append("CAST(t.data_ultima_retificacao AS DATE) >= ?")
        params.append(filtro.retificado_de)
        explicada.append(f"retificado desde {filtro.retificado_de.isoformat()}")
    if filtro.retificado_ate is not None:
        where.append("CAST(t.data_ultima_retificacao AS DATE) <= ?")
        params.append(filtro.retificado_ate)
        explicada.append(f"retificado até {filtro.retificado_ate.isoformat()}")
    if filtro.inscrito_de is not None:
        where.append("CAST(t.data_inscricao AS DATE) >= ?")
        params.append(filtro.inscrito_de)
        explicada.append(f"inscrito desde {filtro.inscrito_de.isoformat()}")
    if filtro.inscrito_ate is not None:
        where.append("CAST(t.data_inscricao AS DATE) <= ?")
        params.append(filtro.inscrito_ate)
        explicada.append(f"inscrito até {filtro.inscrito_ate.isoformat()}")
    if filtro.adesao_pra is not None:
        where.append("t.solicitacao_adesao_pra = ?")
        params.append(filtro.adesao_pra)
        explicada.append(f"adesão ao PRA = {filtro.adesao_pra}")
    if filtro.sobreposicao_origem:
        valores = list(filtro.sobreposicao_origem)
        where.append(
            "EXISTS (SELECT 1 FROM sobreposicao s WHERE s.registro_car = i.cod_imovel "
            f"AND s.origem IN ({_placeholders(len(valores))}))"
        )
        params.extend(valores)
        explicada.append("sobreposição: " + ", ".join(valores))
    if filtro.tem_app_a_recompor is not None:
        existe = "EXISTS (SELECT 1 FROM app_recompor a WHERE a.cod_imovel = i.cod_imovel)"
        where.append(existe if filtro.tem_app_a_recompor else f"NOT {existe}")
        explicada.append(
            "com APP a recompor (R9)" if filtro.tem_app_a_recompor else "sem APP a recompor (R9)"
        )
    if filtro.tem_alerta_mapbiomas_desde is not None:
        where.append(
            "EXISTS (SELECT 1 FROM alerta_mapbiomas_imovel ami "
            "JOIN alerta_mapbiomas am ON am.alert_code = ami.alert_code "
            "WHERE ami.cod_imovel = i.cod_imovel AND am.detected_at >= ?)"
        )
        params.append(filtro.tem_alerta_mapbiomas_desde)
        explicada.append(
            "com alerta MapBiomas Alerta desde "
            f"{filtro.tem_alerta_mapbiomas_desde.isoformat()} (sobre detectedAt)"
        )
    if filtro.cursor is not None:
        where.append("i.cod_imovel > ?")
        params.append(filtro.cursor)
        explicada.append(f"página depois de {filtro.cursor}")

    if where:
        from_where += " WHERE " + " AND ".join(where)
    return FragmentosConsulta(
        campos=tuple(campos),
        select_sql=select,
        from_where=from_where,
        parametros_filtro=tuple(params),
        limite=filtro.limite,
        explicada=tuple(explicada),
    )


def montar_consulta(filtro: Filtro) -> tuple[str, list, list[str]]:
    """Devolve (texto_sql, parametros, consulta_explicada por linhas)."""
    fragmentos = montar_fragmentos(filtro)
    return fragmentos.texto_sql, fragmentos.parametros, list(fragmentos.explicada)


def from_where_com_fato_mapbiomas_validados(from_where: str) -> str:
    """Mesmo ``FROM``/``WHERE`` da consulta, com join em ``imovel_fato`` (R13)."""
    if _JOIN_TEMAS not in from_where:
        raise ValueError("from_where inesperado para agregado MapBiomas")
    return from_where.replace(_JOIN_TEMAS, _JOIN_TEMAS + _JOIN_IMOVEL_FATO_MB, 1)


def sql_agregado_mapbiomas_validados(from_where: str) -> str:
    """Contagens no recorte: imóveis com fato > 0 e soma dos valores (R13)."""
    fw = from_where_com_fato_mapbiomas_validados(from_where)
    expr = _EXPR_VALOR_ALERTAS_MB_VALIDADOS
    return (
        "SELECT count(DISTINCT CASE WHEN "
        f"{expr} IS NOT NULL THEN i.cod_imovel END), "
        f"coalesce(sum({expr}), 0) {fw}"
    )
