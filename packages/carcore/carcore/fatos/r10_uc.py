"""R10: sobreposição com UC de outra UF → «a conferir» (só texto do CSV)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

# Nome citado nas 17 linhas de UC de Sorriso (snapshot 18/11).
UC_DUNAS_LITORAL_OESTE = (
    "ÁREA DE PROTEÇÃO AMBIENTAL DAS DUNAS DO LITORAL OESTE"
)

# UF da UC vem de fonte oficial citada — não se presume pelo nome.
# APA das Dunas do Litoral Oeste é estadual (SEMA-CE), não ICMBio.
FONTE_UF_UC: dict[str, dict[str, str]] = {
    UC_DUNAS_LITORAL_OESTE: {
        "uf": "CE",
        "fonte": (
            "SEMA-CE — APA das Dunas do Litoral Oeste (estadual); "
            "Decreto estadual 24.957/1998, alterado pelo 33.009/2019; "
            "registrada no CNUC. "
            "https://www.sema.ce.gov.br/"
        ),
    },
}


def linhas_uc(
    snap_dir: Path, arquivo: str = "sorriso_sobrep.csv"
) -> list[dict[str, str]]:
    path = Path(snap_dir) / arquivo
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [
        {k: (v or "") for k, v in row.items()}
        for row in rows
        if (row.get("origem") or "").strip().upper() == "UNIDADE DE CONSERVAÇÃO"
    ]


def marcar_uc(descricao: str, *, uf_imovel: str = "MT") -> dict[str, Any]:
    """Marcação «a conferir» com base só no texto do CSV + UF oficial citada."""
    texto = descricao or ""
    if UC_DUNAS_LITORAL_OESTE.upper() not in texto.upper():
        return {
            "indicio": None,
            "status": None,
            "uf_uc": None,
            "fonte_uf": None,
            "nome_uc": None,
        }
    meta = FONTE_UF_UC[UC_DUNAS_LITORAL_OESTE]
    outra = meta["uf"].upper() != uf_imovel.upper()
    return {
        "indicio": "UC de outra UF" if outra else "UC na mesma UF",
        "status": "a conferir" if outra else "ok",
        "uf_uc": meta["uf"],
        "fonte_uf": meta["fonte"],
        "nome_uc": UC_DUNAS_LITORAL_OESTE,
    }


def codigos_apa_dunas(snap_dir: Path) -> list[str]:
    """Códigos CAR (``registro_car``) ligados à APA Dunas do Litoral Oeste.

    Usado para excluir esses 17 imóveis do lote de demonstração (S05).
    """
    out: list[str] = []
    for r in linhas_uc(snap_dir):
        if UC_DUNAS_LITORAL_OESTE.upper() not in (r.get("descricao") or "").upper():
            continue
        cod = (r.get("registro_car") or "").strip()
        if cod:
            out.append(cod)
    return sorted(set(out))


def resumir_uc_sorriso(snap_dir: Path) -> dict[str, Any]:
    """17 linhas UC; todas citam as Dunas; marcação a conferir (UF=CE ≠ MT)."""
    uc_rows = linhas_uc(snap_dir)
    citam = sum(
        1
        for r in uc_rows
        if UC_DUNAS_LITORAL_OESTE.upper() in (r.get("descricao") or "").upper()
    )
    marcacoes = [
        marcar_uc(r.get("descricao") or "", uf_imovel="MT") for r in uc_rows
    ]
    meta = FONTE_UF_UC[UC_DUNAS_LITORAL_OESTE]
    return {
        "n_linhas_uc": len(uc_rows),
        "citam_dunas_litoral_oeste": citam,
        "todas_a_conferir": bool(marcacoes)
        and all(m["status"] == "a conferir" for m in marcacoes),
        "uf_uc": meta["uf"],
        "fonte_uf": meta["fonte"],
    }
