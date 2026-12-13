"""S06 Fase 4: consultar/resumo contra design/telas/referencias-video.json."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria", Path(__file__).with_name("banco_sem_geometria.py")
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)
construir_banco = _banco.construir_banco

ROOT = Path(__file__).resolve().parents[3]
REF = ROOT / "design" / "telas" / "referencias-video.json"


@pytest.fixture(scope="module")
def con_video():
    con = construir_banco()
    yield con
    con.close()


@pytest.fixture(scope="module")
def referencias() -> dict:
    return json.loads(REF.read_text(encoding="utf-8"))


def test_referencias_94_area_e_perfil(con_video, referencias) -> None:
    d = referencias["d3_1"]
    r = consultar(
        con_video,
        Filtro(
            cod_municipio_ibge=["5107925"],
            condicao_grupo="analisado_com_pendencias",
            condicao_alterada_de=date(2026, 1, 1),
            condicao_alterada_ate=date(2026, 12, 31),
            limite=1000,
        ),
    )
    assert r["n_resultados"] == d["resultado"]
    assert r["area_declarada_ha"] == pytest.approx(d["area_ha"], abs=0.01)
    assert r["perfil_modulos_fiscais"]["ate_4"] == d["ate_4_mf"]
    assert r["perfil_modulos_fiscais"]["de_4_a_15"] == d["de_4_a_15_mf"]
    assert r["perfil_modulos_fiscais"]["acima_de_15"] == d["acima_15_mf"]


def test_referencias_contexto_525(con_video, referencias) -> None:
    resumo = resumo_municipio(con_video, "5107925")
    ctx = referencias["d3_1"]["contexto_2026"]
    assert resumo["contexto_2026"]["total"] == ctx["total"]
    assert resumo["contexto_2026"]["aguardando_regularizacao"] == ctx["aguardando_regularizacao"]
    assert resumo["contexto_2026"]["com_pendencias"] == ctx["com_pendencias"]
    assert resumo["contexto_2026"]["em_conformidade"] == ctx["em_conformidade"]
    assert resumo["contexto_2026"]["em_regularizacao"] == ctx["em_regularizacao"]


def test_referencias_resumo_municipio(con_video, referencias) -> None:
    d = referencias["d3_3"]
    resumo = resumo_municipio(con_video, "5107925")
    assert resumo["wfs_imoveis"] == d["wfs_imoveis"]
    assert resumo["temas_codigos"] == d["temas_codigos"]
    for origem, esperado in d["sobreposicao_imoveis"].items():
        assert resumo["sobreposicao_origem"][origem] == esperado, origem
    assert resumo["tem_app_a_recompor"] == d["app_a_recompor"]["imoveis"]
    filtrado = consultar(
        con_video,
        Filtro(cod_municipio_ibge=["5107925"], tem_app_a_recompor=True, limite=1),
    )
    assert filtrado["n_resultados"] == d["app_a_recompor"]["imoveis"]
    assert resumo["ibama"]["termos"] == d["ibama"]["termos"]
    assert resumo["ibama"]["vigentes"] == d["ibama"]["vigentes"]
    assert resumo["ibama"]["vigentes_com_poligono"] == d["ibama"]["vigentes_com_poligono"]
    assert resumo["deter_2026"]["alertas"] == d["deter_2026"]["alertas"]
    assert resumo["deter_2026"]["area_ha_uniao"] == pytest.approx(
        d["deter_2026"]["area_ha_uniao"], abs=0.01
    )
    assert resumo["prodes_2025"]["area_ha_no_limite"] == pytest.approx(
        d["prodes_2025"]["area_ha_no_limite"], abs=0.1
    )
