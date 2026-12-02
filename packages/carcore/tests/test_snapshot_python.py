"""Os scripts de snapshot resolvem Python como o make.sh. Sem o binário, falham."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-11-18"
VERIFICAR = ROOT / "scripts" / "verificar_snapshot.sh"
MONTAR = ROOT / "scripts" / "montar_snapshot.sh"


def _bash_real(caminho: str | None) -> bool:
    if not caminho:
        return False
    p = Path(caminho)
    # System32\\bash.exe é o stub do WSL: existe e não roda o script.
    if not p.is_file() or "system32" in str(p).lower():
        return False
    return True


def _bash() -> str:
    """Caminho absoluto, resolvido antes de qualquer PATH de mutação."""
    candidatos = [
        os.environ.get("BASH"),
        r"C:\Program Files\Git\bin\bash.exe",
        "/bin/bash",
        shutil.which("bash"),
    ]
    for c in candidatos:
        if _bash_real(c):
            return str(Path(c))
    raise RuntimeError("bash ausente")


def _contem_python(pasta: Path) -> bool:
    return any((pasta / nome).is_file() for nome in ("python", "python.exe"))


def _path_sem_python(destino: Path) -> str:
    """bash, tr e coreutils. O binário python não entra."""
    bash = Path(_bash())
    alvos = ("bash", "tr", "dirname", "basename", "cat", "rm", "mkdir", "sha256sum")
    pastas: list[Path] = [bash.parent]
    usr = bash.parent.parent / "usr" / "bin"
    if usr.is_dir():
        pastas.append(usr)
    for nome in alvos:
        achado = shutil.which(nome)
        if achado:
            pastas.append(Path(achado).resolve().parent)
    limpas: list[str] = []
    espelho = destino / "bin"
    espelho.mkdir()
    for pasta in pastas:
        if _contem_python(pasta):
            for nome in alvos:
                origem = pasta / nome
                if os.name == "nt" and not origem.is_file():
                    origem = pasta / f"{nome}.exe"
                if not origem.is_file():
                    continue
                link = espelho / origem.name
                if link.exists():
                    continue
                try:
                    link.symlink_to(origem)
                except OSError:
                    shutil.copy2(origem, link)
            continue
        texto = str(pasta)
        if texto not in limpas:
            limpas.append(texto)
    partes: list[str] = []
    if any(espelho.iterdir()):
        partes.append(str(espelho))
    partes.extend(limpas)
    return os.pathsep.join(partes)


def test_resolver_usa_venv_ou_python3_no_fonte() -> None:
    for script in (VERIFICAR, MONTAR):
        texto = script.read_text(encoding="utf-8")
        assert ".venv/bin/python" in texto
        assert 'PY="python3"' in texto
        assert "python -" not in texto.replace("$PY -", "")


def test_mutacao_python_ausente_no_path_falha(tmp_path: Path) -> None:
    """PY=python num PATH sem esse binário faz verificar_snapshot falhar."""
    bash = _bash()
    path = _path_sem_python(tmp_path)
    assert shutil.which("python", path=path) is None
    assert shutil.which("tr", path=path) is not None
    assert shutil.which("dirname", path=path) is not None
    env = os.environ.copy()
    env["PY"] = "python"
    env["PATH"] = path
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [bash, str(VERIFICAR), str(SNAP)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "ausente" in (result.stdout + result.stderr).lower()
