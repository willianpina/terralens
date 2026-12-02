"""Pré-req S02: docs/regras-cruzamento.md idêntico ao §8.3 do plano (trechos-chave)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGRAS = ROOT / "docs" / "regras-cruzamento.md"
PLANO = ROOT / "docs" / "plano-inovacar.md"


def _celulas_tabela_8_3(plano: str) -> list[tuple[str, str]]:
    """Extrai (id, definição) das linhas R1–R12 da tabela §8.3."""
    # Bloco entre o cabeçalho da tabela e o ## 8.4
    m = re.search(
        r"## 8\.3 Regras fixas de cruzamento.*?\n\| Regra \| Definição \|\n\|---\|---\|\n(.*?)(?:\n## 8\.4|\Z)",
        plano,
        re.S,
    )
    assert m, "Tabela §8.3 não encontrada no plano"
    out: list[tuple[str, str]] = []
    for ln in m.group(1).splitlines():
        if not ln.startswith("| R"):
            continue
        # | R12 Sem dupla… | definição |
        partes = [p.strip() for p in ln.strip().strip("|").split("|")]
        if len(partes) < 2:
            continue
        rotulo, definicao = partes[0], partes[1]
        rid = rotulo.split()[0]  # R1, R2, …
        if rid == "R13":
            continue  # R13 é Should da S02; regras-cruzamento cobre R1–R12
        out.append((rid, definicao))
    return out


def test_trechos_obrigatorios_do_plano() -> None:
    texto = REGRAS.read_text(encoding="utf-8")
    obrigatorios = [
        "se a regra por geometria der outro número, parar e mostrar o diff",
        "MT-5105903-E41ACB34",
        "A reserva legal é a camada que existir",
        "soma das áreas declaradas",
        "9.111,69",
    ]
    faltando = [t for t in obrigatorios if t not in texto]
    assert faltando == [], f"Faltam trechos do §8.3: {faltando}"


def test_definicoes_r1_a_r12_fieis_ao_plano() -> None:
    """Cada definição R1–R12 do plano aparece no regras-cruzamento (texto comparado)."""
    plano = PLANO.read_text(encoding="utf-8")
    regras = REGRAS.read_text(encoding="utf-8")
    celulas = _celulas_tabela_8_3(plano)
    assert [c[0] for c in celulas] == [f"R{i}" for i in range(1, 13)]
    faltando: list[str] = []
    for rid, definicao in celulas:
        # Frases longas: exige a definição inteira (ou o miolo sem o rótulo da 1ª coluna).
        if definicao not in regras:
            faltando.append(f"{rid}: {definicao[:80]}…")
    assert faltando == [], (
        "Diff §8.3 × regras-cruzamento.md (definições ausentes):\n"
        + "\n".join(faltando)
    )
