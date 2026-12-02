"""I12: varredura LGPD sem ponto cego; valores-exemplo; controle positivo IBAMA."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from carcore.lgpd_varredura import (
    VALORES_EXEMPLO_PERMITIDOS,
    achar_termo_embargo,
    textos_do_snapshot_ibama,
    varrer_repositorio,
)

ROOT = Path(__file__).resolve().parents[3]


def _cpf_exemplo_parecer() -> str:
    """CPF didático só na allowlist (parecer). Dígitos montados — sem literal no fonte."""
    d = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 9]
    s = "".join(str(x) for x in d)
    return f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"


def _cpf_ataque() -> str:
    """CPF válido só para controle positivo; dígitos separados no fonte (I12)."""
    d = [5, 2, 9, 9, 8, 2, 2, 4, 7, 2, 5]
    s = "".join(str(x) for x in d)
    return f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"


def test_repositorio_sem_cpf_cnpj_valido() -> None:
    achados = varrer_repositorio(ROOT)
    assert achados == [], achados


def test_nao_pula_docs_revisoes_nem_test_lgpd(tmp_path: Path) -> None:
    """I12: mutação que volta a pular docs/revisoes/ ou test_lgpd_* falha aqui."""
    ataque = _cpf_ataque()
    (tmp_path / "docs" / "revisoes").mkdir(parents=True)
    (tmp_path / "packages" / "carcore" / "tests").mkdir(parents=True)
    (tmp_path / "docs" / "revisoes" / "x.md").write_text(
        f"ataque {ataque}\n", encoding="utf-8"
    )
    (tmp_path / "packages" / "carcore" / "tests" / "test_lgpd_falso.py").write_text(
        f"CPF = '{ataque}'\n", encoding="utf-8"
    )
    achados = varrer_repositorio(tmp_path, incluir_snapshot=False)
    arquivos = {a["arquivo"] for a in achados}
    assert any("docs/revisoes/" in a for a in arquivos), achados
    assert any("test_lgpd" in a for a in arquivos), achados


def test_valores_exemplo_permitidos_nao_contam() -> None:
    esperado = "".join(str(x) for x in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 9))
    assert esperado in VALORES_EXEMPLO_PERMITIDOS
    # Prova: literal no fonte de produção quebraria a regra (montagem no módulo).
    src = (ROOT / "packages" / "carcore" / "carcore" / "lgpd_varredura.py").read_text(
        encoding="utf-8"
    )
    assert esperado not in src
    achados = varrer_repositorio(ROOT)
    assert not any(_digitos_iguais(a["trecho"], _cpf_exemplo_parecer()) for a in achados)


def _digitos_iguais(a: str, b: str) -> bool:
    import re

    return re.sub(r"\D", "", a) == re.sub(r"\D", "", b)


def test_controle_positivo_termo_embargo_em_tmp(tmp_path: Path) -> None:
    """Não escreve dentro do repositório — só em tmp_path."""
    falso = tmp_path / "termo_embargo_controle.csv"
    falso.write_text("NUM_TAD\n1\n", encoding="utf-8")
    achados = achar_termo_embargo(tmp_path)
    assert any(p.name == "termo_embargo_controle.csv" for p in achados)


def test_controle_positivo_snapshot_ibama(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I12: mutação que desliga a varredura do snapshot IBAMA falha aqui."""
    import carcore.lgpd_varredura as lv

    ataque = _cpf_ataque()
    snap = tmp_path / "data" / "snapshots" / "2026-11-18"
    snap.mkdir(parents=True)
    (snap / "ibama_embargos_sorriso_lista_permitida.json").write_text(
        json.dumps([{"NUM_TAD": "1", "OBS": ataque}]),
        encoding="utf-8",
    )
    textos = textos_do_snapshot_ibama(snap)
    assert any(ataque in t for t in textos)
    # Isola o ramo incluir_snapshot: sem a varredura genérica do .json.
    monkeypatch.setattr(lv, "listar_arquivos_texto", lambda _root: [])
    achados = varrer_repositorio(tmp_path, incluir_snapshot=True)
    assert any(
        "ibama_embargos_sorriso_lista_permitida.json" in a["arquivo"] for a in achados
    ), achados
    assert varrer_repositorio(tmp_path, incluir_snapshot=False) == []


def test_gitignore_sem_pii() -> None:
    from subprocess import run

    r = run(
        ["git", "check-ignore", "-v", "data/raw/ibama_embargos_sorriso_sem_pii.json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
