"""R8: 84 termos Sorriso — ponto / sem localização / aproximado; vigente."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.r8_ibama import (
    TB_MUN_ARQUIVO,
    casas_decimais_texto,
    classificar_geom_termo,
    classificar_geom_termo_no_municipio,
    listar_sem_poligono_por_num_tad,
    resumir_termos,
    vigente,
)
from carcore.fontes.ibama import ler_embargos

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
MUN = SNAPSHOT / TB_MUN_ARQUIVO

# Regra aprovada (casas no texto; 0,0 ou fora de tb_mun → sem localização;
# lat OU lon ≤3 casas → aproximado). 58 = 21 + 5 + 32.
# A referência antiga 58/6/2 era de contagem anterior à regra — não usar.
REF = {
    "total": 84,
    "sem_poligono": 58,
    "sem_localizacao": 21,  # 6 em 0,0 + 15 fora do município
    "aproximado": 5,
    "ponto": 32,
}


def test_classificacao_geom_sorriso() -> None:
    regs = ler_embargos(SNAPSHOT)
    resumo = resumir_termos(regs, mun_geojson=MUN)
    diff = {
        k: {"esperado": REF[k], "obtido": resumo[k]}
        for k in REF
        if resumo[k] != REF[k]
    }
    if diff:
        lista = listar_sem_poligono_por_num_tad(regs, mun_geojson=MUN)
        pytest.fail(
            "Diff R8 (snapshot 18/11 × regra aprovada 21+5+32):\n"
            f"  esperado={REF}\n"
            f"  obtido={{total: {resumo['total']}, sem_poligono: {resumo['sem_poligono']}, "
            f"sem_localizacao: {resumo['sem_localizacao']}, aproximado: {resumo['aproximado']}, "
            f"ponto: {resumo['ponto']}, poligono: {resumo['poligono']}}}\n"
            f"  consulta=resumir_termos(ler_embargos, tb_mun)\n"
            f"  detalhes={diff}\n"
            f"  por_NUM_TAD={lista}"
        )


def test_vigente_exige_nao_cancelado_sem_desembargo() -> None:
    assert vigente({"SIT_CANCELADO": "N", "DAT_DESEMBARGO": None}) is True
    assert vigente({"SIT_CANCELADO": "N", "DAT_DESEMBARGO": ""}) is True
    assert vigente({"SIT_CANCELADO": "N", "DAT_DESEMBARGO": "2022-01-01"}) is False
    assert vigente({"SIT_CANCELADO": "S", "DAT_DESEMBARGO": None}) is False


def test_casas_decimais_so_no_texto() -> None:
    assert casas_decimais_texto("-12.56") == 2
    assert casas_decimais_texto("-55.635") == 3
    assert casas_decimais_texto("-55.42583333334") == 11
    assert casas_decimais_texto("0") == 0
    with pytest.raises(TypeError, match="texto original"):
        casas_decimais_texto(-12.56)


def test_ordem_0_0_fora_aproximado_ponto() -> None:
    assert (
        classificar_geom_termo(
            {
                "GEOM_AREA_EMBARGADA": "",
                "NUM_LATITUDE_TAD": "0",
                "NUM_LONGITUDE_TAD": "0",
            },
            dentro_municipio=True,
        )
        == "sem localização"
    )
    assert (
        classificar_geom_termo(
            {
                "GEOM_AREA_EMBARGADA": "",
                "NUM_LATITUDE_TAD": "-13.07794444445",
                "NUM_LONGITUDE_TAD": "-55.81419444445",
            },
            dentro_municipio=False,
        )
        == "sem localização"
    )
    # lat OU lon com ≤3 casas → aproximado (não exige os dois).
    assert (
        classificar_geom_termo(
            {
                "GEOM_AREA_EMBARGADA": "",
                "NUM_LATITUDE_TAD": "-13.22",
                "NUM_LONGITUDE_TAD": "-55.42583333334",
            },
            dentro_municipio=True,
        )
        == "aproximado"
    )
    assert (
        classificar_geom_termo(
            {
                "GEOM_AREA_EMBARGADA": "",
                "NUM_LATITUDE_TAD": "-12.483889",
                "NUM_LONGITUDE_TAD": "-55.635",
            },
            dentro_municipio=True,
        )
        == "aproximado"
    )
    assert (
        classificar_geom_termo(
            {
                "GEOM_AREA_EMBARGADA": "",
                "NUM_LATITUDE_TAD": "-13.07794444445",
                "NUM_LONGITUDE_TAD": "-55.81419444445",
            },
            dentro_municipio=True,
        )
        == "ponto"
    )
    assert (
        classificar_geom_termo_no_municipio(
            {
                "GEOM_AREA_EMBARGADA": "POLYGON((0 0,1 0,1 1,0 1,0 0))",
                "NUM_LATITUDE_TAD": "-12.56",
                "NUM_LONGITUDE_TAD": "-55.71",
            },
            mun_geojson=MUN,
        )
        == "poligono"
    )
