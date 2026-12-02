"""R11: não informado / não informado na fonte; RL do B42."""

from __future__ import annotations

from pathlib import Path

from carcore.fatos.r11_ausente import (
    camada_reserva_legal,
    camada_rl_nas_features,
    valor_r11,
)
from carcore.fontes.consulta_publica import ler_tema_geom

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
FONTES = Path(__file__).resolve().parents[3] / "docs" / "fontes.md"


def test_vazio_vira_nao_informado_zero_permanece() -> None:
    assert valor_r11(None) == "não informado"
    assert valor_r11("") == "não informado"
    assert valor_r11("  ") == "não informado"
    assert valor_r11(0) == 0
    assert valor_r11(0.0) == 0.0


def test_ilegivel_java_vira_nao_informado_na_fonte() -> None:
    assert (
        valor_r11("[Ljava.lang.String;@559c3881") == "não informado na fonte"
    )


def test_b42_rl_e_arl_aprovada_nao_averbada() -> None:
    geo = ler_tema_geom(SNAPSHOT)
    feats = list(geo.get("features") or [])
    assert camada_rl_nas_features(feats) == "arl_aprovada_nao_averbada"
    assert (
        camada_reserva_legal(
            {"temas_ambientais": "Reserva Legal Aprovada e não Averbada"}
        )
        == "arl_aprovada_nao_averbada"
    )


def test_fontes_md_anota_ilegivel() -> None:
    texto = FONTES.read_text(encoding="utf-8")
    assert "não informado na fonte" in texto
    assert "[Ljava.lang.String;@" in texto
