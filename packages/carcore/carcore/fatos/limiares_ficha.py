"""Limiares da ficha (alertas e outro CAR) — ADR-002, responsável do projeto, 21/11/2026."""

from __future__ import annotations

# 0,99 = analogia com a tolerância de 1% da R13 do plano (não é a mesma regra:
# R13 compara área do mesmo CAR em duas fontes; aqui mede cobertura de
# sobreposição / área do imóvel). ADR-002 §4.
FATOR_COBERTURA_TODO_IMOVEL = 0.99

# 0,05 ha = metade da última casa exibida ao produtor (área com 1 casa decimal).
TOLERANCIA_AREA_PRODUTOR_HA = 0.05


def arredonda_area_produtor(area_ha: float) -> float:
    """1 casa decimal na ficha do produtor (spec: 86,5891 → 86,6)."""
    return round(float(area_ha), 1)


def eh_todo_o_imovel(area_fonte_ha: float, area_imovel_ha: float) -> bool:
    """True se a sobreposição cobre «todo o imóvel» (produtor / outro CAR)."""
    area_prod = arredonda_area_produtor(area_fonte_ha)
    imovel_prod = arredonda_area_produtor(area_imovel_ha)
    return (
        abs(imovel_prod - float(area_prod)) < TOLERANCIA_AREA_PRODUTOR_HA
        and float(area_fonte_ha)
        >= FATOR_COBERTURA_TODO_IMOVEL * float(area_imovel_ha)
    )


def cobertura_todo_dentro(inter_ha: float, area_alvo_ha: float) -> bool:
    """True se inter/alvo ≥ FATOR_COBERTURA_TODO_IMOVEL (outro CAR)."""
    if area_alvo_ha <= 0:
        return False
    return (float(inter_ha) / float(area_alvo_ha)) >= FATOR_COBERTURA_TODO_IMOVEL
