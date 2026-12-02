"""Varredura LGPD do repositório e do snapshot (I12)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from carcore.lgpd import encontrar_cpf_cnpj_em_textos

TEXTO_EXT = {
    ".md",
    ".txt",
    ".csv",
    ".json",
    ".geojson",
    ".yml",
    ".yaml",
    ".py",
    ".ts",
    ".tsx",
    ".html",
    ".sql",
    ".toml",
    ".example",
}

IGNORAR_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "data/duckdb",
}

def _digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor)


def valores_exemplo_permitidos() -> frozenset[str]:
    """CPF didático do parecer — montado dígito a dígito (sem literal no repo)."""
    d = (1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 9)
    return frozenset({"".join(str(x) for x in d)})


# Não pular pastas: filtrar por esta lista explícita (S3/I12).
VALORES_EXEMPLO_PERMITIDOS = valores_exemplo_permitidos()


def _eh_exemplo_permitido(trecho: str) -> bool:
    return _digitos(trecho) in VALORES_EXEMPLO_PERMITIDOS


def _deve_ignorar(path: Path, root: Path) -> bool:
    rel = path.relative_to(root).as_posix()
    for parte in path.relative_to(root).parts:
        if parte in IGNORAR_DIRS or parte.endswith(".egg-info"):
            return True
    return bool(rel.startswith("data/duckdb"))


def listar_arquivos_texto(root: Path) -> list[Path]:
    out: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if _deve_ignorar(path, root):
            continue
        if path.suffix.lower() in TEXTO_EXT or path.name in {".env.example", "SHA256SUMS"}:
            out.append(path)
    return out


def textos_do_snapshot_ibama(snap_dir: Path) -> list[str]:
    path = snap_dir / "ibama_embargos_sorriso_lista_permitida.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    textos: list[str] = []
    for reg in data:
        for k, v in reg.items():
            if k in {
                "NUM_LATITUDE_TAD",
                "NUM_LONGITUDE_TAD",
                "QTD_AREA_EMBARGADA",
                "GEOM_AREA_EMBARGADA",
            }:
                continue
            if v is not None:
                textos.append(str(v))
    return textos


# Segredos que nunca podem estar no repo/snapshot (R13): JWT e Bearer real.
# O padrão exige corpo longo de token; o código que procura o padrão (a
# regex literal) e placeholders curtos não casam consigo mesmos.
_RE_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{20,}(?:\.[A-Za-z0-9_-]{10,}){1,2}")
_RE_BEARER = re.compile(
    r"Authorization\s*:\s*Bearer\s+[A-Za-z0-9._\-~+/]{20,}={0,2}",
    re.IGNORECASE,
)


def encontrar_jwt_ou_bearer_em_textos(textos: list[str]) -> list[str]:
    """Rótulos dos segredos achados (nunca o valor do token)."""
    achados: list[str] = []
    for texto in textos:
        if _RE_JWT.search(texto):
            achados.append("JWT")
        if _RE_BEARER.search(texto):
            achados.append("Authorization: Bearer")
    return achados


def varrer_segredos_repositorio(root: Path) -> list[dict[str, str]]:
    """Varre arquivos de texto do repo/snapshot à procura de JWT/Bearer."""
    achados: list[dict[str, str]] = []
    for path in listar_arquivos_texto(root):
        rel = path.relative_to(root).as_posix()
        try:
            texto = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for rotulo in encontrar_jwt_ou_bearer_em_textos([texto]):
            achados.append({"arquivo": rel, "trecho": rotulo})
    return achados


def varrer_repositorio(
    root: Path,
    *,
    incluir_snapshot: bool = True,
) -> list[dict[str, str]]:
    """Retorna lista de achados {arquivo, trecho} com CPF/CNPJ válido."""
    achados: list[dict[str, str]] = []
    for path in listar_arquivos_texto(root):
        rel = path.relative_to(root).as_posix()
        try:
            texto = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for hit in encontrar_cpf_cnpj_em_textos([texto]):
            if _eh_exemplo_permitido(hit):
                continue
            achados.append({"arquivo": rel, "trecho": hit})
        for rotulo in encontrar_jwt_ou_bearer_em_textos([texto]):
            achados.append({"arquivo": rel, "trecho": rotulo})
    if incluir_snapshot:
        snap = root / "data" / "snapshots" / "2026-11-18"
        if snap.is_dir():
            for hit in encontrar_cpf_cnpj_em_textos(textos_do_snapshot_ibama(snap)):
                if _eh_exemplo_permitido(hit):
                    continue
                achados.append(
                    {
                        "arquivo": (
                            "data/snapshots/2026-11-18/"
                            "ibama_embargos_sorriso_lista_permitida.json"
                        ),
                        "trecho": hit,
                    }
                )
    return achados


def achar_termo_embargo(root: Path) -> list[Path]:
    return [
        p
        for p in root.rglob("termo_embargo*")
        if ".git" not in p.parts and "node_modules" not in p.parts
    ]
