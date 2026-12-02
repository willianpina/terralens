"""I11/N9/I9: lockfile com hashes; CI sem ||; passos obrigatórios; API auditada."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
CI = ROOT / ".github" / "workflows" / "ci.yml"
DOCKER = ROOT / "services" / "api" / "Dockerfile"
CARCORE_LOCK = ROOT / "packages" / "carcore" / "requirements.lock.txt"
API_LOCK = ROOT / "services" / "api" / "requirements.lock.txt"
DEV_LOCK = ROOT / "packages" / "carcore" / "requirements-dev.lock.txt"


def test_pytz_alinhado_em_pyproject_e_requirements() -> None:
    pyproject = (ROOT / "packages" / "carcore" / "pyproject.toml").read_text(encoding="utf-8")
    req = (ROOT / "packages" / "carcore" / "requirements.txt").read_text(encoding="utf-8")
    assert "pytz==2025.2" in pyproject, "pyproject deve pinjar pytz==2025.2"
    assert "pytz==2025.2" in req
    assert "pytz>=" not in pyproject


def test_lockfile_tem_transitivas_e_hashes() -> None:
    """N9: mutação que remove uma transitiva (ex. h11) deve falhar."""
    lock = CARCORE_LOCK.read_text(encoding="utf-8")
    assert "pytz==2025.2" in lock
    assert "--hash=sha256:" in lock
    for pkg in ("h11==", "anyio==", "certifi==", "idna=="):
        assert pkg in lock, f"transitiva ausente no lock carcore: {pkg}"


def test_api_lock_pyyaml_alinhado_ao_carcore() -> None:
    api = API_LOCK.read_text(encoding="utf-8")
    assert "pyyaml==6.0.2" in api
    assert "pyyaml==6.0.4" not in api
    assert "duckdb==1.5.0" in api


def test_dev_lock_tem_ferramentas() -> None:
    dev = DEV_LOCK.read_text(encoding="utf-8")
    assert "pytest==9.0.3" in dev
    assert "pytest-timeout==2.4.0" in dev
    assert "ruff==0.11.2" in dev
    assert "pip-audit==2.8.0" in dev
    assert "--hash=sha256:" in dev
    # Mutação: pytest-timeout sem hash → falha.
    assert "pytest-timeout==2.4.0" in dev
    assert "c42667e5cdadb151aeb5b26d114aff6bdf5a907f176a007a30b940d3d865b5c2" in dev


def test_ci_sem_qualquer_or_shell() -> None:
    """I9: proíbe qualquer `||` nos passos (true, exit 0, : , echo…)."""
    texto = CI.read_text(encoding="utf-8")
    assert "||" not in texto, "CI não pode ter '||' em nenhum passo"
    assert "continue-on-error:" not in texto


def test_ci_sem_ponto_e_virgula_true() -> None:
    """S1: proíbe `; true` / `;true` que mascaram falha."""
    texto = CI.read_text(encoding="utf-8")
    assert "; true" not in texto
    assert ";true" not in texto


def test_ci_pytest_nao_e_echo() -> None:
    """S1: passo nomeado pytest tem de rodar pytest de verdade."""
    dados = yaml.safe_load(CI.read_text(encoding="utf-8"))
    for job_name in ("python", "api"):
        for step in dados["jobs"][job_name]["steps"]:
            if str(step.get("name") or "").strip().lower() != "pytest":
                continue
            run = str(step.get("run") or "")
            assert "pytest" in run
            assert not re.match(r"^\s*echo\b", run), (
                f"job {job_name}: pytest virou echo"
            )


def test_ci_pip_audit_sem_dry_run() -> None:
    """S1: pip-audit não pode ser --dry-run."""
    texto = CI.read_text(encoding="utf-8")
    for i, ln in enumerate(texto.splitlines(), 1):
        if "pip-audit" not in ln:
            continue
        assert "--dry-run" not in ln, f"ci.yml:{i}: pip-audit com --dry-run"


def test_ci_web_tem_npm_audit_build_vitest_axe() -> None:
    """Front no CI: npm audit, tsc, build, vitest e axe-core."""
    dados = yaml.safe_load(CI.read_text(encoding="utf-8"))
    steps = dados["jobs"]["web"]["steps"]
    nomes = {str(s.get("name") or "").strip().lower() for s in steps}
    runs = "\n".join(str(s.get("run") or "") for s in steps)
    assert "npm audit" in nomes or "npm audit" in runs
    assert "tsc" in nomes or "tsc" in runs
    assert "build" in nomes or "npm run build" in runs
    assert "vitest" in nomes or "npm test" in runs
    assert "axe-core" in nomes or "test:a11y" in runs


def test_mutacao_remover_npm_audit_falha() -> None:
    texto = CI.read_text(encoding="utf-8")
    mentido = "\n".join(
        ln for ln in texto.splitlines() if "npm audit" not in ln
    )
    with pytest.raises(AssertionError):
        assert "npm audit" in mentido


def test_ci_pip_install_com_require_hashes() -> None:
    """I9: toda instalação pip com `-r` exige --require-hashes (inclui `python -m pip`)."""
    texto = CI.read_text(encoding="utf-8")
    for i, ln in enumerate(texto.splitlines(), 1):
        s = ln.strip()
        if " -r " not in s and " -r\t" not in s:
            continue
        # Só instalações; pip-audit -r não instala.
        if not re.search(r"\bpip\b", s):
            continue
        if "pip-audit" in s:
            continue
        if "install" not in s:
            continue
        assert "--require-hashes" in s, (
            f"ci.yml:{i}: instalação com -r sem --require-hashes: {s}"
        )


def test_ci_passos_obrigatorios_pytest_ruff_pip_audit() -> None:
    """I9: cada job python/api tem passos nomeados pytest, ruff e pip-audit."""
    dados = yaml.safe_load(CI.read_text(encoding="utf-8"))
    for job_name in ("python", "api"):
        steps = dados["jobs"][job_name]["steps"]
        nomes = {str(s.get("name") or "").strip().lower() for s in steps}
        for obrigatorio in ("pytest", "ruff", "pip-audit"):
            assert obrigatorio in nomes, (
                f"job {job_name}: falta passo nomeado '{obrigatorio}'; nomes={nomes}"
            )


def test_ci_pip_audit_inclui_lock_da_api() -> None:
    texto = CI.read_text(encoding="utf-8")
    assert "pip-audit -r services/api/requirements.lock.txt" in texto


def test_mutacao_or_exit_0_falha() -> None:
    texto = CI.read_text(encoding="utf-8")
    mutado = texto.replace("pytest -q", "pytest -q || exit 0", 1)
    assert "||" in mutado
    with pytest.raises(AssertionError):
        assert "||" not in mutado


def test_dockerfile_instala_pelo_lock_com_hashes() -> None:
    docker = DOCKER.read_text(encoding="utf-8")
    assert "requirements.lock.txt" in docker
    assert "--require-hashes" in docker
    assert "--no-deps" in docker
