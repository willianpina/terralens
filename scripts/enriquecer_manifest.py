"""Complementa manifest.json com url, licenca, linhas e hora (I7/N4)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

# URLs de coleta (plano §P2 / §8.5), não raízes de site.
_DATAPREV = (
    "https://ns-fastopsmfs-prod-sp.s3-sp-govcloud.dataprev.gov.br/"
    "gcc-bucket-ap1413-dados-abertos-bucket-dados-abertos-prd-sp/sicar/"
)
_TB_OWS = "https://terrabrasilis.dpi.inpe.br/geoserver/ows"
_CONSULTA = "https://consulta.car.gov.br/geoserver/wfs"
_WFS_SICAR = "https://geoserver.car.gov.br/geoserver/sicar/ows"
_IBAMA_BLOB = (
    "https://stibamadadosabertosprd.blob.core.windows.net/"
    "dados-abertos/dados/TERMOS_DE_EMBARGO/TERMO_EMBARGO/termo_de_embargo.csv"
)

# Licenças: espelham docs/licencas-fontes.md ("a confirmar na publicação").
LICENCAS = {
    "sorriso_imoveis.geojson": (
        _WFS_SICAR,
        "Dados públicos do Sicar / SFB (a confirmar)",
    ),
    "sorriso_temas.csv": (
        _DATAPREV + "D.DLK.FRM.000.TEMAS_AMBIENTAIS.CSV",
        "Dados abertos do governo federal (a confirmar)",
    ),
    "sorriso_sobrep.csv": (
        _DATAPREV + "D.DLK.FRM.000.SOBREPOSICAO.CSV",
        "Dados abertos do governo federal (a confirmar)",
    ),
    "ibama_embargos_sorriso_lista_permitida.json": (
        _IBAMA_BLOB,
        "Dados públicos do IBAMA (a confirmar)",
    ),
    "tb_yearly_deforestation.geojson": (
        _TB_OWS,
        "Dados públicos do INPE (a confirmar)",
    ),
    "tb_prodes-cerrado-nb.geojson": (
        _TB_OWS,
        "Dados públicos do INPE (a confirmar)",
    ),
    "tb_deter_amz.geojson": (
        _TB_OWS,
        "Dados públicos do INPE (a confirmar)",
    ),
    "tb_deter-cerrado-nb.geojson": (
        _TB_OWS,
        "Dados públicos do INPE (a confirmar)",
    ),
    "tb_mun.geojson": (
        _TB_OWS,
        "Dados públicos do INPE (a confirmar)",
    ),
    "wfs/b42ac82f_temas.geojson": (
        _CONSULTA,
        "Dados públicos do Sicar (a confirmar)",
    ),
    "wfs/app_escadinha_rio_ate_10_sorriso_attrs.txt": (
        _CONSULTA,
        "Dados públicos do Sicar (a confirmar)",
    ),
    "wfs/app_recompor_por_imovel.csv": (
        _CONSULTA,
        "Dados públicos do Sicar (a confirmar)",
    ),
    "metricas.json": ("local", "Derivado do snapshot"),
    "triagem-publica.csv": ("local", "Derivado do snapshot"),
}


def _contar_linhas(path: Path) -> int | None:
    if not path.is_file():
        return None
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as f:
            return sum(1 for _ in csv.reader(f)) - 1
    if path.suffix.lower() == ".json" or path.name.endswith(".geojson"):
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return len(data)
        if isinstance(data, dict) and "features" in data:
            return len(data["features"])
        return 1
    if path.suffix.lower() == ".txt":
        return sum(1 for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()) - 1
    return None


def main(snap_dir: Path) -> None:
    manifest_path = snap_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Hora da coleta não foi registrada em 18/11 — não inventar.
    manifest["coletado_hora"] = "hora não registrada"
    for arq in manifest.get("arquivos") or []:
        rel = arq["caminho"]
        url, licenca = LICENCAS.get(rel, (None, None))
        arq["url"] = url
        arq["licenca"] = licenca
        arq["linhas"] = _contar_linhas(snap_dir / rel)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"OK enriquecido: {manifest_path}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
