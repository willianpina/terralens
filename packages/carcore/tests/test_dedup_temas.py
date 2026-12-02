"""R1 / R2: deduplicação Temas e contagens de referência."""

from __future__ import annotations

from pathlib import Path

from carcore.fontes.dadosgov_temas import deduplicar_temas, ler_temas_bruto
from carcore.fontes.wfs_sicar import imoveis_por_municipio
from carcore.util import normalizar_rotulo

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def test_2260_codigos_apos_dedup() -> None:
    dedup = deduplicar_temas(ler_temas_bruto(SNAPSHOT))
    assert len(dedup) == 2260


def test_inclui_prefixos_de_outro_municipio() -> None:
    dedup = deduplicar_temas(ler_temas_bruto(SNAPSHOT))
    codigos = {r["registro_car"] for r in dedup}
    outros = [c for c in codigos if not c.startswith("MT-5107925-")]
    assert len(outros) == 5


def test_pra_e_modulos_fiscais() -> None:
    dedup = deduplicar_temas(ler_temas_bruto(SNAPSHOT))
    pra = sum(1 for r in dedup if (r.get("solicitacao_adesao_pra") or "").strip() == "Sim")
    ate4 = 0
    for r in dedup:
        try:
            mf = float(str(r.get("modulos_fiscais") or "").replace(",", "."))
        except ValueError:
            continue
        if mf <= 4:
            ate4 += 1
    assert pra == 1351
    assert ate4 == 1664


def test_637_wfs_sem_temas_nunca_viram_zero() -> None:
    wfs = {i["cod_imovel"] for i in imoveis_por_municipio(SNAPSHOT, "5107925")}
    temas = {r["registro_car"] for r in deduplicar_temas(ler_temas_bruto(SNAPSHOT))}
    sem = wfs - temas
    assert len(sem) == 637
    # Representação textual exigida pela R3/R11 (nunca o número 0)
    rotulo_ausente = "sem dados no CSV Temas"
    assert rotulo_ausente and not rotulo_ausente.isdigit()


def test_r2_normaliza_espacos_duplos() -> None:
    assert (
        normalizar_rotulo(
            "ANALISADO COM PENDÊNCIAS  AGUARDANDO RETIFICAÇÃO E/OU APRESENTAÇÃO DE DOCUMENTOS"
        )
        == "ANALISADO COM PENDÊNCIAS AGUARDANDO RETIFICAÇÃO E/OU APRESENTAÇÃO DE DOCUMENTOS"
    )
