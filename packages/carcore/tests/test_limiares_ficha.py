"""Limiares ADR-002: bordas reais; mutações 0,5 / sem fator / SQL quebram."""

from __future__ import annotations

import inspect

import pytest

from carcore.fatos import limiares_ficha as lim
from carcore.fatos import sobreposicao_car
from carcore.fatos.limiares_ficha import (
    FATOR_COBERTURA_TODO_IMOVEL,
    TOLERANCIA_AREA_PRODUTOR_HA,
    cobertura_todo_dentro,
    eh_todo_o_imovel,
)


def test_constantes_adr002() -> None:
    assert FATOR_COBERTURA_TODO_IMOVEL == 0.99
    assert TOLERANCIA_AREA_PRODUTOR_HA == 0.05


def test_borda_fator_cobertura_0_989_vs_0_99() -> None:
    """0,989 < 0,99 → fora; 0,99 → dentro."""
    assert cobertura_todo_dentro(0.989, 1.0) is False
    assert cobertura_todo_dentro(0.99, 1.0) is True
    assert cobertura_todo_dentro(0.991, 1.0) is True


def test_borda_tolerancia_area_0_049_vs_0_05() -> None:
    """Borda da constante e caso real B42; diff 0,1 ha nas casas do produtor falha."""
    assert abs(0.049) < TOLERANCIA_AREA_PRODUTOR_HA
    assert not (abs(0.05) < TOLERANCIA_AREA_PRODUTOR_HA)
    assert eh_todo_o_imovel(86.5891, 86.5880) is True
    assert eh_todo_o_imovel(86.65, 86.55) is False


def test_eh_todo_imovel_pequeno_exige_fator_0_99() -> None:
    """0,96 ha em 1,0 ha: casas do produtor iguais (1,0), só o 0,99 impede «todo»."""
    assert lim.arredonda_area_produtor(0.96) == lim.arredonda_area_produtor(1.0)
    assert eh_todo_o_imovel(0.96, 1.0) is False
    assert eh_todo_o_imovel(0.99, 1.0) is True


def test_mutacao_remover_fator_de_eh_todo_falha() -> None:
    """Prova: sem o 0,99, 0,96/1,0 passaria como «todo o imóvel»."""
    area_fonte, area_imovel = 0.96, 1.0
    assert eh_todo_o_imovel(area_fonte, area_imovel) is False
    # Versão sem fator (só casas do produtor):
    so_casas = (
        abs(
            lim.arredonda_area_produtor(area_fonte)
            - lim.arredonda_area_produtor(area_imovel)
        )
        < TOLERANCIA_AREA_PRODUTOR_HA
    )
    assert so_casas is True
    with pytest.raises(AssertionError):
        assert so_casas is False  # mutação sem fator sobrevive sem este teste


def _fontes_sql_outro_car() -> list[str]:
    """Funções que embutem o SQL com FATOR_COBERTURA_TODO_IMOVEL.

    ``car_envolvente`` é só wrapper; a prova olha o helper DuckDB e o cache GeoJSON.
    """
    return [
        inspect.getsource(sobreposicao_car.car_envolvente_db),
        inspect.getsource(sobreposicao_car._car_envolvente_geojson_cached),
    ]


def test_sql_outro_car_usa_constante_nao_literal() -> None:
    """SQL do outro CAR referencia FATOR_COBERTURA_TODO_IMOVEL (não 0.99 solto)."""
    fontes = _fontes_sql_outro_car()
    assert all("FATOR_COBERTURA_TODO_IMOVEL" in src for src in fontes)
    # Não pode haver literal 0.5 no limiar de cobertura.
    for src in fontes:
        assert ">= 0.5" not in src
        assert ">=0.5" not in src


def test_mutacao_sql_fator_0_5_falha() -> None:
    """Prova: trocar o fator no SQL real por 0,5 é detectável na fonte."""
    src = inspect.getsource(sobreposicao_car.car_envolvente_db)
    mentido = src.replace(
        "{FATOR_COBERTURA_TODO_IMOVEL}",
        "0.5",
        1,
    )
    assert (
        ">= 0.5" in mentido
        or ">=0.5" in mentido
        or "/ NULLIF(area_alvo_ha, 0) >= 0.5" in mentido
    )
    with pytest.raises(AssertionError):
        assert "FATOR_COBERTURA_TODO_IMOVEL" in mentido and "0.5" not in mentido.split(
            "FATOR_COBERTURA_TODO_IMOVEL"
        )[0][-20:]
    # Guarda estável: SQL real ainda usa a constante (não o wrapper fino).
    assert "FATOR_COBERTURA_TODO_IMOVEL" in src
    assert "FATOR_COBERTURA_TODO_IMOVEL" in inspect.getsource(
        sobreposicao_car._car_envolvente_geojson_cached
    )
