"""Alertas da ficha: Terras da União com fonte/data; produtor vs técnico."""

from __future__ import annotations

from carcore.fatos.alertas_ficha import alertas_de_sobreposicao, carregar_modelos_alerta


def test_modelos_tem_fonte_e_ressalva() -> None:
    modelos = carregar_modelos_alerta()
    assert "alerta.terras_da_uniao" in modelos
    for m in modelos.values():
        assert m.get("fonte")
        assert m.get("ressalva")


def test_rotulos_regra_i8() -> None:
    """I8: Terras da União e embargo SICAR não são R10/R8; UC é R10."""
    modelos = carregar_modelos_alerta()
    assert modelos["alerta.terras_da_uniao"].get("regra") in (None, "null", "")
    assert modelos["alerta.embargo_sicar"].get("regra") in (None, "null", "")
    assert modelos["alerta.uc_a_conferir"].get("regra") == "R10"
    assert modelos["alerta.outro_car"].get("regra") == "R4"


def test_uc_exibe_so_a_conferir_sem_frase_inventada() -> None:
    """Texto longo da UC não aprovado — ficha mostra o rótulo R10 «a conferir»."""
    alertas = alertas_de_sobreposicao(
        [{"origem": "UNIDADE DE CONSERVAÇÃO", "area_conflito_ha": 12.3}],
        area_imovel_ha=100.0,
        data="18/11/2026",
        modo="produtor",
    )
    assert len(alertas) == 1
    assert alertas[0]["texto"] == "a conferir"
    assert "cadastro indica" not in alertas[0]["texto"].lower()
    assert "outra UF" not in alertas[0]["texto"]
    modelo = carregar_modelos_alerta()["alerta.uc_a_conferir"]
    assert modelo.get("status") == "pendente"
    assert modelo.get("dono") == "Georgia"


def test_terras_uniao_produtor_todo_imovel_sem_detalhe_m2() -> None:
    alertas = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.588,
        data="18/11/2026",
        modo="produtor",
    )
    assert len(alertas) == 1
    a = alertas[0]
    assert a["fonte"]
    assert a["data"] == "18/11/2026"
    assert a["valor"] == 86.6
    assert "todo o imóvel" in a["texto"]
    assert "detalhe_tecnico" not in a


def test_terras_uniao_tecnico_explica_diferenca() -> None:
    """B2: 86,5891 × 86,5880 → 11 m² a mais; sem arredondar o declarado a 2 casas."""
    alertas = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.5880,
        data="18/11/2026",
        modo="tecnico",
    )
    a = alertas[0]
    assert "detalhe_tecnico" in a
    assert "86,5891" in a["detalhe_tecnico"]
    assert "86,5880" in a["detalhe_tecnico"]
    assert "11 m² a mais" in a["detalhe_tecnico"]
    assert a["valor"] == 86.5891


def test_terras_uniao_tecnico_sinal_a_menos() -> None:
    """Prova B2: fonte menor que o declarado → «a menos», sem abs() no sentido."""
    alertas = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5870}],
        area_imovel_ha=86.5880,
        data="18/11/2026",
        modo="tecnico",
    )
    det = alertas[0]["detalhe_tecnico"]
    assert "10 m² a menos" in det
    assert "a mais" not in det


def test_mutacao_arredondar_declarado_2_casas_falha() -> None:
    """Prova B2: passar 86,59 (round 2) em vez de 86,5880 muda o m²."""
    errado = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=round(86.5880, 2),  # 86,59
        data="18/11/2026",
        modo="tecnico",
    )[0]["detalhe_tecnico"]
    certo = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.5880,
        data="18/11/2026",
        modo="tecnico",
    )[0]["detalhe_tecnico"]
    assert "11 m² a mais" in certo
    assert "11 m² a mais" not in errado
    assert "a menos" in errado  # 86,5891 − 86,59 < 0


def test_mutacao_valor_1_casa_no_tecnico_falha() -> None:
    """1 casa é a ficha do produtor. No técnico, 86,6 no lugar de 86,5891 falha."""
    tecnico = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.5880,
        data="18/11/2026",
        modo="tecnico",
    )[0]["valor"]
    produtor = alertas_de_sobreposicao(
        [{"origem": "TERRAS DA UNIÃO", "area_conflito_ha": 86.5891}],
        area_imovel_ha=86.5880,
        data="18/11/2026",
        modo="produtor",
    )[0]["valor"]
    assert tecnico == 86.5891
    assert produtor == 86.6
    assert tecnico != produtor
