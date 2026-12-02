"""Monta alertas[] da ficha a partir de sobreposição + textos/alertas.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from carcore.fatos.limiares_ficha import (
    arredonda_area_produtor,
    eh_todo_o_imovel,
)

TEXTOS = Path(__file__).resolve().parents[1] / "textos" / "alertas.yaml"

# Origem CSV → id do alerta.
_ORIGEM_PARA_ALERTA = {
    "TERRAS DA UNIÃO": "alerta.terras_da_uniao",
    "ÁREAS EMBARGADAS SOBREPOSIÇÃO": "alerta.embargo_sicar",
    "UNIDADE DE CONSERVAÇÃO": "alerta.uc_a_conferir",
}


def carregar_modelos_alerta(path: Path | None = None) -> dict[str, dict[str, Any]]:
    dados = yaml.safe_load((path or TEXTOS).read_text(encoding="utf-8")) or []
    return {str(item["id"]): item for item in dados}


def montar_alerta(
    modelo: dict[str, Any],
    *,
    area_ha: float | None,
    area_imovel_ha: float | None,
    data: str,
    modo: str = "produtor",
    extras: dict[str, Any] | None = None,
) -> dict[str, Any]:
    area_prod = arredonda_area_produtor(area_ha) if area_ha is not None else None
    todo = (
        area_ha is not None
        and area_imovel_ha is not None
        and eh_todo_o_imovel(float(area_ha), float(area_imovel_ha))
    )
    # UC: texto aprovado pela equipe ainda não existe — só o rótulo R10 «a conferir».
    if modelo.get("status") == "pendente" or modelo["id"] == "alerta.uc_a_conferir":
        texto = str(modelo.get("texto_simples") or "a conferir")
    elif modelo["id"] == "alerta.terras_da_uniao" and todo and area_prod is not None:
        texto = str(modelo["texto_todo_imovel"]).format(
            area_ha=f"{area_prod}".replace(".", ",")
        )
    elif "{cobertura}" in str(modelo.get("texto_simples", "")):
        cobertura = "todo o imóvel" if todo else "parte do imóvel"
        texto = str(modelo["texto_simples"]).format(
            cobertura=cobertura,
            area_ha=f"{area_prod}".replace(".", ",") if area_prod is not None else "",
        )
    elif "{area_ha}" in str(modelo.get("texto_simples", "")):
        texto = str(modelo["texto_simples"]).format(
            area_ha=f"{area_prod}".replace(".", ",") if area_prod is not None else ""
        )
    else:
        texto = str(modelo["texto_simples"])
    texto = " ".join(texto.split())

    alerta: dict[str, Any] = {
        "tipo": modelo["id"],
        "titulo": modelo["titulo"],
        "texto": texto,
        "ressalva": modelo.get("ressalva"),
        "valor": area_prod,
        "unidade": "ha" if area_prod is not None else None,
        "fonte": modelo["fonte"],
        "data": data,
        "regra": modelo.get("regra"),
    }
    if extras:
        alerta.update(extras)
    if (
        modo == "tecnico"
        and modelo["id"] == "alerta.terras_da_uniao"
        and area_ha is not None
        and area_imovel_ha is not None
    ):
        # B2: delta com sinal — "a mais"/"a menos" pelo sinal, sem abs() no sentido.
        delta_m2 = (float(area_ha) - float(area_imovel_ha)) * 10000.0
        if delta_m2 > 0:
            sentido = "a mais"
        elif delta_m2 < 0:
            sentido = "a menos"
        else:
            sentido = "iguais"
        fonte_txt = f"{float(area_ha):.4f}".replace(".", ",")
        decl_txt = f"{float(area_imovel_ha):.4f}".replace(".", ",")
        if sentido == "iguais":
            alerta["detalhe_tecnico"] = (
                f"{fonte_txt} ha na fonte × {decl_txt} ha declarados (0 m²)"
            )
        else:
            # Magnitude positiva só na exibição do número; o sentido vem do sinal.
            mag = delta_m2 if delta_m2 > 0 else -delta_m2
            alerta["detalhe_tecnico"] = (
                f"{fonte_txt} ha na fonte × {decl_txt} ha declarados "
                f"({mag:.0f} m² {sentido} na fonte)"
            )
        # O valor do cartão no técnico acompanha a fonte (4 casas). 1 casa fica no produtor.
        alerta["valor"] = round(float(area_ha), 4)
    return alerta


def alerta_outro_car(
    envolvente: dict[str, Any],
    *,
    data: str,
    area_imovel_ha: float | None = None,
    modelos: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Cartão «Comparando os desenhos…» — nunca «o cadastro indica»."""
    modelos = modelos or carregar_modelos_alerta()
    modelo = modelos["alerta.outro_car"]
    inter = envolvente.get("intersecao_ha")
    alerta = montar_alerta(
        modelo,
        area_ha=None,
        area_imovel_ha=None,
        data=data,
        extras={
            "cod_imovel_outro": envolvente["cod_imovel_outro"],
            # Sobreposição = interseção (não área do outro CAR).
            "valor": inter
            if inter is not None
            else envolvente.get("area_outro_ha"),
            "area_outro_ha": envolvente.get("area_outro_ha"),
            "area_alvo_ha": envolvente.get("area_alvo_ha"),
            "cobertura": envolvente.get("cobertura"),
            "unidade": "ha",
        },
    )
    assert "cadastro indica" not in alerta["texto"].lower()
    assert alerta["texto"].lower().startswith("comparando")
    cob = envolvente.get("cobertura")
    area_alvo = envolvente.get("area_alvo_ha")
    # «Todo dentro» exige cobertura ≥ 99,5% E interseção ≈ área do imóvel
    # (cadastro ou geom). Geom DuckDB às vezes subestima (ex.: 59,62);
    # nesse caso o texto não pode dizer «todo» com número parcial.
    todo = False
    if cob is not None and float(cob) >= 0.995:
        ref = None
        if area_imovel_ha is not None and float(area_imovel_ha) > 0:
            ref = float(area_imovel_ha)
        elif area_alvo is not None and float(area_alvo) > 0:
            ref = float(area_alvo)
        if ref is not None and inter is not None:
            todo = float(inter) / ref >= 0.995
        elif ref is not None:
            todo = True
    if not todo:
        alerta["texto"] = (
            alerta["texto"]
            .replace("fica todo dentro", "fica em parte dentro")
            .replace("todo dentro de outro", "em parte dentro de outro")
        )
        if inter is not None:
            alerta["valor"] = round(float(inter), 4)
    else:
        # Número = área do imóvel (cadastro), coerente com «todo dentro».
        if area_imovel_ha is not None:
            alerta["valor"] = round(float(area_imovel_ha), 4)
        elif area_alvo is not None:
            alerta["valor"] = round(float(area_alvo), 4)
        elif inter is not None:
            alerta["valor"] = round(float(inter), 4)
    return alerta


def alertas_de_sobreposicao(
    linhas: list[dict[str, Any]],
    *,
    area_imovel_ha: float | None,
    data: str,
    modo: str = "produtor",
    modelos: dict[str, dict[str, Any]] | None = None,
    envolvente_car: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Cartões CSV + opcional alerta de outro CAR (cálculo WFS)."""
    modelos = modelos or carregar_modelos_alerta()
    out: list[dict[str, Any]] = []
    for ln in linhas:
        origem = str(ln.get("origem") or "").strip()
        aid = _ORIGEM_PARA_ALERTA.get(origem)
        if not aid or aid not in modelos:
            continue
        area = ln.get("area_conflito_ha")
        if area is None or area == "":
            continue
        out.append(
            montar_alerta(
                modelos[aid],
                area_ha=float(area),
                area_imovel_ha=area_imovel_ha,
                data=data,
                modo=modo,
            )
        )
    if envolvente_car and envolvente_car.get("todo_dentro"):
        out.append(
            alerta_outro_car(
                envolvente_car,
                data=data,
                area_imovel_ha=area_imovel_ha,
                modelos=modelos,
            )
        )
    return out
