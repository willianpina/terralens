"""Aceite S02: fatos dos 7 códigos de triagem-publica.csv campo a campo.

Esperados vêm do CSV/snapshot + overrides do ADR-002 (nunca da produção).
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from carcore.fatos import imovel_fato as imovel_fato_mod
from carcore.fatos.imovel_fato import (
    fatos_triagem,
    materializar_imovel_fato,
    termos_ibama_localizacao_aproximada,
)
from carcore.fatos.r8_ibama import classificar_geom_termo_no_municipio

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"

COD_BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
COD_15CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"

# Overrides ADR-002 (CSV do snapshot fica intacto; SHA256).
# R8: 305451-C aproximado fora da relação geométrica.
# R5: 15CB 8→5 por dedup geométrica entre camadas.
OVERRIDES_ADR002: dict[str, dict[str, str]] = {
    COD_BAFA: {
        "termos_ibama_relacao_geometrica": "739613-E ponto",
    },
    COD_15CB: {
        "prodes_2020_2025_poligonos_intersectantes": "5",
    },
}

CAMPOS = (
    "registro_car",
    "condicao_wfs",
    "situacao_wfs",
    "sobreposicoes_csv",
    "embargo_sicar_area_ha",
    "termos_ibama_relacao_geometrica",
    "prodes_2020_2025_poligonos_intersectantes",
    "deter_2024_2026_desmatamento_intersectante",
    "app_a_recompor_ha",
)


def _ref() -> list[dict[str, str]]:
    with (SNAPSHOT / "triagem-publica.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        return list(csv.DictReader(f, delimiter=";"))


def _esperado_do_snapshot(ref: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    """Esperado = CSV + overrides ADR-002 (não chama produção)."""
    out: dict[str, dict[str, str]] = {}
    for row in ref:
        cod = row["registro_car"]
        esp = dict(row)
        for campo, valor in OVERRIDES_ADR002.get(cod, {}).items():
            esp[campo] = valor
        out[cod] = esp
    return out


def test_triagem_sete_codigos_campo_a_campo() -> None:
    ref = _ref()
    assert len(ref) == 7
    bafa_csv = next(r for r in ref if r["registro_car"] == COD_BAFA)
    assert (
        bafa_csv["termos_ibama_relacao_geometrica"]
        == "739613-E ponto | 305451-C ponto"
    )
    cb_csv = next(r for r in ref if r["registro_car"] == COD_15CB)
    assert cb_csv["prodes_2020_2025_poligonos_intersectantes"] == "8"

    esperado = _esperado_do_snapshot(ref)
    assert esperado[COD_BAFA]["termos_ibama_relacao_geometrica"] == "739613-E ponto"
    assert esperado[COD_15CB]["prodes_2020_2025_poligonos_intersectantes"] == "5"

    obtido = {r["registro_car"]: r for r in fatos_triagem(SNAPSHOT)}
    diffs: list[str] = []
    for row in ref:
        cod = row["registro_car"]
        got = obtido.get(cod)
        if got is None:
            diffs.append(f"{cod}: ausente no obtido")
            continue
        for campo in CAMPOS:
            e = esperado[cod].get(campo, "")
            o = got.get(campo, "")
            if e != o:
                diffs.append(f"{cod} {campo}: esperado={e!r} obtido={o!r}")
    assert not diffs, (
        "Diff triagem (CSV+ADR-002 × fatos_triagem):\n"
        + "\n".join(f"  {d}" for d in diffs)
    )


def test_esperado_nao_deriva_da_producao() -> None:
    """Prova I6: _esperado_do_snapshot não importa/contar produção."""
    import inspect

    src = inspect.getsource(_esperado_do_snapshot)
    assert "contar_poligonos" not in src
    assert "_termos_ibama" not in src
    assert "fatos_triagem" not in src


def test_bafa_305451_na_ficha_como_localizacao_aproximada() -> None:
    """305451-C fora da relação geométrica; na ficha como localização aproximada."""
    from carcore.fontes.ibama import ler_embargos

    termo = next(
        e
        for e in ler_embargos(SNAPSHOT)
        if str(e.get("NUM_TAD")) == "305451" and str(e.get("SER_TAD")) == "C"
    )
    tipo = classificar_geom_termo_no_municipio(
        termo, mun_geojson=SNAPSHOT / "tb_mun.geojson"
    )
    assert tipo == "aproximado"

    linhas = {r["registro_car"]: r for r in fatos_triagem(SNAPSHOT)}
    bafa = linhas[COD_BAFA]
    assert bafa["termos_ibama_relacao_geometrica"] == "739613-E ponto"
    assert "305451" not in bafa["termos_ibama_relacao_geometrica"]
    assert (
        bafa["termos_ibama_localizacao_aproximada"]
        == "305451-C localização aproximada"
    )

    aprox = termos_ibama_localizacao_aproximada(SNAPSHOT, [COD_BAFA])
    assert aprox[COD_BAFA] == "305451-C localização aproximada"

    fatos = materializar_imovel_fato(SNAPSHOT, [COD_BAFA])
    by_tipo = {r["tipo_fato"]: r["valor"] for r in fatos}
    assert by_tipo["termos_ibama_relacao_geometrica"] == "739613-E ponto"
    assert (
        by_tipo["termos_ibama_localizacao_aproximada"]
        == "305451-C localização aproximada"
    )


def test_mutacao_incluir_aproximado_na_relacao_quebra_producao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """I6: mutação real na produção (tipos_ok inclui aproximado) falha o campo a campo."""

    real = imovel_fato_mod._embargos_com_geom

    def relacao_com_aproximado(
        snap_dir: Path,
        codigos: list[str],
        *,
        cod_municipio_ibge: str | None = None,
    ) -> dict[str, str]:
        rows = real(
            snap_dir,
            tipos_ok=frozenset({"poligono", "ponto", "aproximado"}),
            cod_municipio_ibge=cod_municipio_ibge,
        )
        return imovel_fato_mod._cruzar_embargos_imoveis(snap_dir, codigos, rows)

    monkeypatch.setattr(
        imovel_fato_mod, "_termos_ibama_por_imovel", relacao_com_aproximado
    )
    mentido = {
        r["registro_car"]: r for r in imovel_fato_mod.fatos_triagem(SNAPSHOT)
    }
    assert "305451" in mentido[COD_BAFA]["termos_ibama_relacao_geometrica"]
    esperado = _esperado_do_snapshot(_ref())
    with pytest.raises(AssertionError):
        assert mentido[COD_BAFA]["termos_ibama_relacao_geometrica"] == (
            esperado[COD_BAFA]["termos_ibama_relacao_geometrica"]
        )


def test_materializar_imovel_fato_tem_regra_e_snapshot() -> None:
    ref = _ref()
    regs = materializar_imovel_fato(
        SNAPSHOT, [r["registro_car"] for r in ref]
    )
    assert regs
    assert all(r["regra"] and r["snapshot_ids"] for r in regs)
    tipos = {r["tipo_fato"] for r in regs}
    assert "prodes_2020_2025_poligonos_intersectantes" in tipos
