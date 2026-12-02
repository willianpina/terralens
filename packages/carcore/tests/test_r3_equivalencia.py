"""R3: equivalência WFS × Temas (W7) e regra de empate.

Testes escritos antes do código de fatos (TDD, sprint-01).
Só linhas equivalente=sim da tabela da equipe.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.r3_equivalencia import (
    carregar_equivalencias,
    comparar_wfs_temas,
    divergencias_no_municipio,
    frase_principal,
)

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_7071 = "MT-5107925-7071F85B041742F0ABF96F2B01277937"
COD_SORRISO = "5107925"


@pytest.fixture(scope="module")
def snap_dir() -> Path:
    assert SNAPSHOT.is_dir(), f"Snapshot ausente: {SNAPSHOT}"
    return SNAPSHOT


def test_tabela_equivalencia_so_sim_conta_como_equivalente() -> None:
    pares = carregar_equivalencias()
    assert ("Analisado, aguardando atendimento a notificação",
            "ANALISADO COM PENDÊNCIAS AGUARDANDO RETIFICAÇÃO E/OU APRESENTAÇÃO DE DOCUMENTOS") in pares
    # linha equivalente=nao não entra
    assert ("Aguardando análise",
            "ANALISADO COM PENDÊNCIAS AGUARDANDO RETIFICAÇÃO E/OU APRESENTAÇÃO DE DOCUMENTOS") not in pares
    # a confirmar não entra
    assert all(isinstance(p, tuple) and len(p) == 2 for p in pares)


def test_b42_sem_divergencia_e_frase_do_wfs(snap_dir: Path) -> None:
    from carcore.textos.carregar import rotulo_status, status_prioritario

    r = comparar_wfs_temas(snap_dir, COD_B42)
    assert r["divergencia_fontes"] is False
    assert r["status"] == "SU"
    assert r["rotulo_escolhido"] == "Analisado, aguardando atendimento a notificação"
    frase = frase_principal(r)
    assert frase == (
        "O órgão ambiental já analisou o seu CAR e espera uma resposta sua."
    )
    # Mutação: voltar ao rótulo cru do SICAR → falha.
    assert frase != "Analisado, aguardando atendimento a notificação"
    assert r["rotulo_escolhido"] == (
        "Analisado, aguardando atendimento a notificação"
    )
    # Situação oficial numa linha só (não prefixada na frase).
    assert status_prioritario("SU")
    assert rotulo_status("SU") == "Suspenso"
    assert not frase.startswith("SU:")
    assert "CSV Temas" not in frase
    assert "snapshot" not in frase.lower()


def test_frase_sem_codigo_cru_mutacao_falha(snap_dir: Path) -> None:
    """Prova: prefixar SU:/CA: na frase volta a repetir a situação."""
    r = comparar_wfs_temas(snap_dir, COD_B42)
    frase = frase_principal(r)
    mentida = f"SU: {r.get('rotulo_escolhido')}"
    assert frase != mentida
    with pytest.raises(AssertionError):
        assert frase.startswith("SU:")


def test_7071_com_divergencia(snap_dir: Path) -> None:
    r = comparar_wfs_temas(snap_dir, COD_7071)
    assert r["divergencia_fontes"] is True
    assert r["rotulo_wfs"] == "Aguardando análise"
    assert "ANALISADO COM PENDÊNCIAS" in r["rotulo_temas_normalizado"]


def test_snapshot_inteiro_tem_exatamente_uma_divergencia(snap_dir: Path) -> None:
    divs = divergencias_no_municipio(snap_dir, COD_SORRISO)
    if len(divs) != 1:
        pytest.fail(
            "R3: esperado 1 divergência no snapshot; obtido "
            f"{len(divs)}. Diff: {divs}"
        )
    assert divs[0]["cod_imovel"] == COD_7071


def test_empate_menor_que_24h_segue_wfs(snap_dir: Path) -> None:
    """B42: WFS 2025-09-08T13:29:03.991Z ≈ Temas 2025-09-08 10:29:04 (BRT) → empate → WFS."""
    r = comparar_wfs_temas(snap_dir, COD_B42)
    assert r["fonte_frase"] == "wfs"
    assert r["empate_datas"] is True
