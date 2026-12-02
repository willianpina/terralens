"""CRLF no stdout do Python (Windows) não pode corromper paths no montar_snapshot."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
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


def _mini_snap(dest: Path) -> None:
    dest.mkdir(parents=True)
    (dest / "campo").mkdir()
    (dest / "campo" / "imovel.geojson").write_text(
        '{"type":"FeatureCollection","features":[]}\n',
        encoding="utf-8",
    )
    meta = {
        "snapshot_id": dest.name,
        "municipio": {
            "nome": "Teste",
            "uf": "DF",
            "cod_municipio_ibge": "5300108",
        },
        "srid_padrao_suposto": 4674,
        "arquivos": ["campo/imovel.geojson"],
        "proibidos": [],
    }
    (dest / "snapshot.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _mapfile_lista_presente(snap: Path, *, strip_cr: bool) -> subprocess.CompletedProcess[str]:
    """Simula o mapfile de montar_snapshot: Python força \\r\\n no path."""
    pipe = " | tr -d '\\r'" if strip_cr else ""
    root = ROOT.as_posix()
    # Mesmo resolvedor de scripts/montar_snapshot.sh (PY / .venv / python3).
    script = f"""
set -euo pipefail
SNAP={snap.as_posix()!r}
ROOT={root!r}
if [[ -n "${{PY:-}}" ]]; then
  :
elif [[ -x "$ROOT/.venv/Scripts/python.exe" ]]; then
  PY="$ROOT/.venv/Scripts/python.exe"
elif [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
elif command -v py >/dev/null 2>&1 && py -3.12 -c "import sys" >/dev/null 2>&1; then
  PY="py -3.12"
elif python3 -c "import sys" >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi
mapfile -t FILES < <($PY - "$SNAP" <<'PY'{pipe}
import sys
from pathlib import Path
snap = Path(sys.argv[1])
# Força CRLF (como Windows) em qualquer SO — mutação sem tr deixa \\r no path.
sys.stdout.write("campo/imovel.geojson\\r\\n")
PY
)
missing=0
for f in "${{FILES[@]}}"; do
  if [[ ! -f "$SNAP/$f" ]]; then
    echo "Faltando: $f" >&2
    missing=1
  fi
done
exit "$missing"
"""
    return subprocess.run(
        [_bash(), "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )


def test_lista_crlf_sem_tr_falha_com_arquivo_presente(tmp_path: Path) -> None:
    """Prova a falha: lista com \\r torna path presente em 'Faltando'.

    Mutação documentada: remover ``| tr -d '\\r'`` dos mapfile em
    ``scripts/montar_snapshot.sh`` → montar reporta arquivo presente como faltando.
    """
    dest = tmp_path / "2026-11-99"
    _mini_snap(dest)
    bad = _mapfile_lista_presente(dest, strip_cr=False)
    assert bad.returncode != 0, bad.stdout + bad.stderr
    assert "Faltando" in (bad.stderr + bad.stdout)


def test_lista_crlf_com_tr_passa(tmp_path: Path) -> None:
    dest = tmp_path / "2026-11-99"
    _mini_snap(dest)
    good = _mapfile_lista_presente(dest, strip_cr=True)
    assert good.returncode == 0, good.stdout + good.stderr


def test_montar_snapshot_strips_cr_e_gera_sums(tmp_path: Path) -> None:
    """montar_snapshot.sh com o fix: mini-snap com arquivo presente passa."""
    assert MONTAR.is_file()
    src = MONTAR.read_text(encoding="utf-8")
    assert "| tr -d '\\r'" in src or '| tr -d "\\r"' in src

    dest = tmp_path / "2026-11-99"
    _mini_snap(dest)
    # Copia montar para operar sobre SNAP_DIR absoluto passado como id/path?
    # montar espera id relativo a data/snapshots — usamos path absoluto via symlink layout.
    root = tmp_path / "repo"
    snap_root = root / "data" / "snapshots" / "2026-11-99"
    snap_root.parent.mkdir(parents=True)
    # Reusa dest movendo para o layout esperado.
    dest.rename(snap_root)
    script_dir = root / "scripts"
    script_dir.mkdir()
    montar_copy = script_dir / "montar_snapshot.sh"
    montar_copy.write_text(src, encoding="utf-8", newline="\n")
    result = subprocess.run(
        [_bash(), str(montar_copy), "2026-11-99"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(root),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (snap_root / "SHA256SUMS").is_file()
    assert (snap_root / "manifest.json").is_file()
