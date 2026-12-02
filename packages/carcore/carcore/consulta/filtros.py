"""Filtro fechado da Terralens (lista do plano; Pydantic, ``extra=forbid``).

Todos os campos filtram tabelas já existentes no DuckDB. Filtros que não
podem ser montados sem inventar regra ficaram fora e estão registados em
``docs/terralens-s06.md``: ``tem_embargo_ibama_vigente``,
``tem_prodes_desde`` e ``tem_deter_desde`` (a relação por imóvel dessas
fontes só existe para os 7 códigos da triagem em ``imovel_fato`` e não
guarda a data por polígono/alerta), e ``formato`` (camada HTTP).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, field_validator, model_validator

CondicaoGrupo = Literal[
    "aguardando_analise",
    "em_analise",
    "analisado_com_pendencias",
    "analisado_aguardando_regularizacao",
    "analisado_em_conformidade",
    "em_regularizacao",
    "cancelado",
]

SobreposicaoOrigem = Literal[
    "TERRAS DA UNIÃO",
    "ASSENTAMENTOS",
    "UNIDADE DE CONSERVAÇÃO",
    "ÁREAS EMBARGADAS SOBREPOSIÇÃO",
]

# Rótulos exatos do WFS (condicoes.yaml / GeoJSON de Sorriso).
CONDICOES_WFS = (
    "Aguardando análise",
    "Em análise",
    "Analisado, aguardando atendimento a notificação",
    "Analisado, aguardando regularização ambiental (Lei nº 12.651/2012)",
    "Analisado, em conformidade com a Lei nº 12.651/2012",
    "Analisado, em regularização ambiental (Lei nº 12.651/2012)",
    "Cancelado por decisão administrativa",
    "Cancelado por decisão judicial",
)

# R2: grupo -> rótulos Temas normalizados (tabela explícita, só pares
# observados em Sorriso no equivalencia_condicao.csv com equivalente=sim).
GRUPO_PARA_TEMAS: dict[str, tuple[str, ...]] = {
    "aguardando_analise": ("AGUARDANDO ANÁLISE NÃO PASSÍVEL DE REVISÃO DE DADOS",),
    "em_analise": ("EM ANÁLISE",),
    "analisado_com_pendencias": (
        "ANALISADO COM PENDÊNCIAS AGUARDANDO RETIFICAÇÃO E/OU APRESENTAÇÃO DE DOCUMENTOS",
    ),
    "analisado_aguardando_regularizacao": (
        "ANALISADO AGUARDANDO REGULARIZAÇÃO AMBIENTAL (LEI Nº 12.651/2012)",
    ),
    "analisado_em_conformidade": (
        "ANALISADO EM CONFORMIDADE COM A LEI Nº 12.651/2012",
    ),
    "em_regularizacao": (
        "ANALISADO EM REGULARIZAÇÃO AMBIENTAL (LEI Nº 12.651/2012)",
    ),
    "cancelado": ("CANCELADO POR DECISÃO ADMINISTRATIVA",),
}

# Colunas que podem ser pedidas em ``campos`` (nome público -> SQL, em sql.py).
CAMPOS_PERMITIDOS = (
    "cod_imovel",
    "uf",
    "cod_municipio_ibge",
    "status_imovel",
    "condicao_wfs",
    "condicao_temas",
    "area_ha",
    "modulos_fiscais",
    "tipo_imovel",
    "data_inscricao",
    "data_alteracao_condicao",
    "data_ultima_retificacao",
    "adesao_pra",
    "area_temas_ha",
)

LIMITE_PADRAO = 100
LIMITE_TETO = 1000

ListaCurta = Annotated[list[StrictStr], Field(max_length=50)]


class Filtro(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    uf: StrictStr | None = None
    cod_municipio_ibge: ListaCurta | None = None
    condicao: ListaCurta | None = None
    condicao_grupo: CondicaoGrupo | None = None
    condicao_alterada_de: date | None = None
    condicao_alterada_ate: date | None = None
    condicao_wfs: ListaCurta | None = None
    status_imovel: ListaCurta | None = None
    tipo_imovel: ListaCurta | None = None
    modulos_fiscais_min: StrictFloat | None = None
    modulos_fiscais_max: StrictFloat | None = None
    area_ha_min: StrictFloat | None = None
    area_ha_max: StrictFloat | None = None
    retificado_de: date | None = None
    retificado_ate: date | None = None
    inscrito_de: date | None = None
    inscrito_ate: date | None = None
    adesao_pra: StrictStr | None = None
    sobreposicao_origem: list[SobreposicaoOrigem] | None = Field(default=None, max_length=4)
    tem_app_a_recompor: StrictBool | None = None
    tem_alerta_mapbiomas_desde: date | None = None
    campos: ListaCurta | None = None
    limite: StrictInt = Field(default=LIMITE_PADRAO, ge=1, le=LIMITE_TETO)
    cursor: StrictStr | None = None

    @field_validator("uf")
    @classmethod
    def _uf_curta(cls, v: str | None) -> str | None:
        if v is not None and (len(v) != 2 or not v.isalpha() or v.upper() != v):
            raise ValueError("uf deve ser a sigla com 2 letras maiúsculas")
        return v

    @field_validator("condicao_wfs")
    @classmethod
    def _condicao_wfs_fechada(cls, v: list[str] | None) -> list[str] | None:
        if v is not None:
            for rotulo in v:
                if rotulo not in CONDICOES_WFS:
                    raise ValueError(f"condicao_wfs fora da lista fechada: {rotulo}")
        return v

    @field_validator("campos")
    @classmethod
    def _campos_fechados(cls, v: list[str] | None) -> list[str] | None:
        if v is not None:
            for campo in v:
                if campo not in CAMPOS_PERMITIDOS:
                    raise ValueError(f"campo fora da lista fechada: {campo}")
        return v

    @field_validator("cod_municipio_ibge")
    @classmethod
    def _ibge_7_digitos(cls, v: list[str] | None) -> list[str] | None:
        if v is not None:
            for cod in v:
                if len(cod) != 7 or not cod.isdigit():
                    raise ValueError("cod_municipio_ibge deve ter 7 dígitos")
        return v

    @model_validator(mode="after")
    def _intervalos(self) -> Filtro:
        pares = [
            ("condicao_alterada_de", "condicao_alterada_ate"),
            ("retificado_de", "retificado_ate"),
            ("inscrito_de", "inscrito_ate"),
        ]
        for de, ate in pares:
            d = getattr(self, de)
            a = getattr(self, ate)
            if d is not None and a is not None and d > a:
                raise ValueError(f"{de} depois de {ate}")
        if (
            self.modulos_fiscais_min is not None
            and self.modulos_fiscais_max is not None
            and self.modulos_fiscais_min > self.modulos_fiscais_max
        ):
            raise ValueError("modulos_fiscais_min maior que modulos_fiscais_max")
        if (
            self.area_ha_min is not None
            and self.area_ha_max is not None
            and self.area_ha_min > self.area_ha_max
        ):
            raise ValueError("area_ha_min maior que area_ha_max")
        for nome in ("modulos_fiscais_min", "modulos_fiscais_max", "area_ha_min", "area_ha_max"):
            valor = getattr(self, nome)
            if valor is not None and valor < 0:
                raise ValueError(f"{nome} negativo")
        return self
