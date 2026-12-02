"""B42 fica (≥99%) dentro do CAR ativo E6086922…"""

from __future__ import annotations

from pathlib import Path

from carcore.fatos.alertas_ficha import alerta_outro_car, alertas_de_sobreposicao
from carcore.fatos.sobreposicao_car import car_envolvente

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_OUTER = "MT-5107925-E6086922D55748A98B1019397F3116FE"


def test_b42_dentro_de_e6086922() -> None:
    env = car_envolvente(SNAPSHOT, COD_B42)
    assert env is not None
    assert env["cod_imovel_outro"] == COD_OUTER
    assert env["todo_dentro"] is True
    assert env["status_imovel"] == "AT"
    assert abs(env["area_outro_ha"] - 322.3) < 0.2


def test_alerta_outro_car_comparando_nao_cadastro_indica() -> None:
    env = car_envolvente(SNAPSHOT, COD_B42)
    assert env
    a = alerta_outro_car(env, data="18/11/2026")
    assert a["tipo"] == "alerta.outro_car"
    assert a["texto"].lower().startswith("comparando")
    assert "cadastro indica" not in a["texto"].lower()
    # Bloco 10 / D3: B42 coberta por CAR AT → «outro CAR ativo» (não o placeholder).
    assert "outro car ativo" in a["texto"].lower()
    assert "ativo ou pendente" not in a["texto"].lower()
    assert a["fonte"].startswith("Cálculo do Prumo Rural")
    assert a["data"] == "18/11/2026"

    juntos = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.588,
        data="18/11/2026",
        envolvente_car=env,
    )
    tipos = [x["tipo"] for x in juntos]
    assert "alerta.terras_da_uniao" in tipos
    assert "alerta.outro_car" in tipos


def test_h5_b9_intersecao_bate_com_texto_todo_dentro() -> None:
    """H5: valor = área do imóvel quando todo; «todo» só se inter/área ≥ 99,5%."""
    env = car_envolvente(SNAPSHOT, COD_B42)
    assert env is not None
    assert abs(float(env["intersecao_ha"]) - 86.5891) < 0.01
    assert float(env["cobertura"]) >= 0.995
    a = alerta_outro_car(env, data="18/11/2026", area_imovel_ha=86.588)
    assert a["valor"] is not None
    assert abs(float(a["valor"]) - 86.588) < 0.01
    assert "todo dentro" in a["texto"].lower()
    assert abs(float(a["valor"]) - 322.3) > 1  # não é área do outro CAR
    # Mutação: interseção parcial (ex. 59,62) → «em parte», não contradiz.
    parcial = dict(env)
    parcial["cobertura"] = 1.0
    parcial["intersecao_ha"] = 59.62
    parcial["area_alvo_ha"] = 59.62
    b = alerta_outro_car(parcial, data="18/11/2026", area_imovel_ha=86.588)
    assert "em parte" in b["texto"].lower()
    assert "todo dentro" not in b["texto"].lower()
    assert abs(float(b["valor"]) - 59.62) < 0.01
