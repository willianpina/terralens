"""Leitura do lote de triagem (tela d3-2) sobre o DuckDB local.

Os fatos por imóvel (R3, R5–R11) são materializados na ingestão em
``imovel_fato``; aqui só se lê e se organiza por imóvel — sem rede,
sem spatial, sem recalcular nada e sem nenhum score. O valor servido
é exatamente o gravado; fato sem linha para o imóvel é
"não informado", nunca uma ausência inventada.
"""

from __future__ import annotations

from typing import Any

from carcore.consulta.executar import _fontes, _tabela_existe
from carcore.util import AVISO_NAO_PARECER

AVISO_SEM_LOTE = (
    "Lote de triagem indisponível neste banco: os fatos por imóvel "
    "(imovel_fato) não foram materializados nesta ingestão."
)

# Ordem de leitura dos fatos na rastreabilidade de um imóvel.
ORDEM_TIPOS = (
    "condicao_wfs",
    "situacao_wfs",
    "sobreposicoes_csv",
    "embargo_sicar_area_ha",
    "termos_ibama_relacao_geometrica",
    "termos_ibama_localizacao_aproximada",
    "prodes_2020_2025_poligonos_intersectantes",
    "deter_2024_2026_desmatamento_intersectante",
    "app_a_recompor_ha",
    "data_corte_usada",
)

# Colunas da linha plana do lote (as do CSV de referência da triagem).
COLUNAS_LINHA = (
    "registro_car",
    "condicao_wfs",
    "situacao_wfs",
    "sobreposicoes_csv",
    "embargo_sicar_area_ha",
    "termos_ibama_relacao_geometrica",
    "prodes_2020_2025_poligonos_intersectantes",
    "deter_2024_2026_desmatamento_intersectante",
    "app_a_recompor_ha",
    "fonte",
    "data_extracao",
)

_NAO_INFORMADO = "não informado"


def _valor(fatos: dict[str, dict[str, Any]], tipo: str) -> str:
    fato = fatos.get(tipo)
    if fato is None:
        return _NAO_INFORMADO
    valor = fato.get("valor")
    if valor is None or str(valor) == "":
        return _NAO_INFORMADO
    return str(valor)


def lote_triagem(con: Any) -> dict[str, Any]:
    """Lote de triagem do snapshot: imóveis com fatos, fato a fato.

    Devolve ``imoveis`` (com a lista de fatos para a rastreabilidade),
    ``linhas`` (uma linha plana por imóvel, nas colunas do lote),
    ``total``, ``fontes`` e ``avisos``. Sem a tabela ``imovel_fato``,
    o lote vem vazio com o aviso correspondente — nunca um erro.
    """
    avisos = [AVISO_NAO_PARECER]
    if not _tabela_existe(con, "imovel_fato"):
        avisos.append(AVISO_SEM_LOTE)
        return {
            "imoveis": [],
            "linhas": [],
            "total": 0,
            "fontes": _fontes(con),
            "avisos": avisos,
        }

    rows = con.execute(
        "SELECT cod_imovel, tipo_fato, valor, unidade, fonte, "
        "data_fonte, snapshot_ids, regra FROM imovel_fato "
        "ORDER BY cod_imovel, tipo_fato"
    ).fetchall()

    por_imovel: dict[str, list[dict[str, Any]]] = {}
    for cod, tipo, valor, unidade, fonte, data_fonte, snapshots, regra in rows:
        por_imovel.setdefault(str(cod), []).append(
            {
                "tipo_fato": str(tipo),
                "valor": valor,
                "unidade": unidade,
                "fonte": fonte,
                "data_fonte": data_fonte,
                "snapshot_ids": snapshots,
                "regra": regra,
            }
        )

    imoveis: list[dict[str, Any]] = []
    linhas: list[dict[str, Any]] = []
    for cod in sorted(por_imovel):
        fatos = sorted(
            por_imovel[cod],
            key=lambda f: (
                ORDEM_TIPOS.index(f["tipo_fato"])
                if f["tipo_fato"] in ORDEM_TIPOS
                else len(ORDEM_TIPOS),
                f["tipo_fato"],
            ),
        )
        imoveis.append({"cod_imovel": cod, "fatos": fatos})
        mapa = {f["tipo_fato"]: f for f in fatos}
        primeiro = fatos[0] if fatos else {}
        linhas.append(
            {
                "registro_car": cod,
                "condicao_wfs": _valor(mapa, "condicao_wfs"),
                "situacao_wfs": _valor(mapa, "situacao_wfs"),
                "sobreposicoes_csv": _valor(mapa, "sobreposicoes_csv"),
                "embargo_sicar_area_ha": _valor(mapa, "embargo_sicar_area_ha"),
                "termos_ibama_relacao_geometrica": _valor(
                    mapa, "termos_ibama_relacao_geometrica"
                ),
                "prodes_2020_2025_poligonos_intersectantes": _valor(
                    mapa, "prodes_2020_2025_poligonos_intersectantes"
                ),
                "deter_2024_2026_desmatamento_intersectante": _valor(
                    mapa, "deter_2024_2026_desmatamento_intersectante"
                ),
                "app_a_recompor_ha": _valor(mapa, "app_a_recompor_ha"),
                "fonte": str(primeiro.get("fonte") or _NAO_INFORMADO),
                "data_extracao": str(
                    primeiro.get("data_fonte") or _NAO_INFORMADO
                ),
            }
        )

    return {
        "imoveis": imoveis,
        "linhas": linhas,
        "total": len(imoveis),
        "fontes": _fontes(con),
        "avisos": avisos,
    }
