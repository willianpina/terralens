"""I7+N4: fonte_snapshot com URL de coleta, licença 'a confirmar' e hora."""

from __future__ import annotations

import json
from pathlib import Path

from carcore.db import connect

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = ROOT / "data" / "snapshots" / "2026-11-18"
MANIFEST = SNAPSHOT / "manifest.json"


def test_fonte_snapshot_tem_url_licenca_linhas(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    row = con.execute(
        """
        SELECT url, licenca, linhas, parametros
        FROM fonte_snapshot
        WHERE fonte = 'sorriso_imoveis.geojson'
        """
    ).fetchone()
    assert row is not None
    assert row[0], "url vazia"
    assert row[1], "licenca vazia"
    assert row[2] == 2897
    assert "hora não registrada" in (row[3] or "")


def test_urls_e_licencas_fieis_ao_plano() -> None:
    """N4: mutação para raiz de site ou licença sem 'a confirmar' falha."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    por_caminho = {a["caminho"]: a for a in manifest["arquivos"]}

    assert "dataprev.gov.br" in por_caminho["sorriso_temas.csv"]["url"]
    assert "TEMAS_AMBIENTAIS" in por_caminho["sorriso_temas.csv"]["url"]
    assert "dataprev.gov.br" in por_caminho["sorriso_sobrep.csv"]["url"]
    assert "blob.core.windows.net" in por_caminho["ibama_embargos_sorriso_lista_permitida.json"][
        "url"
    ]
    assert por_caminho["tb_yearly_deforestation.geojson"]["url"].startswith(
        "https://terrabrasilis.dpi.inpe.br/geoserver/ows"
    )
    assert por_caminho["wfs/b42ac82f_temas.geojson"]["url"].startswith(
        "https://consulta.car.gov.br/"
    )
    assert por_caminho["wfs/app_escadinha_rio_ate_10_sorriso_attrs.txt"]["url"].startswith(
        "https://consulta.car.gov.br/"
    )
    # Não aceitar raízes genéricas que o parecer r2 rejeitou.
    for caminho, arq in por_caminho.items():
        url = arq.get("url") or ""
        assert url not in {
            "https://dados.gov.br/",
            "https://terrabrasilis.dpi.inpe.br/",
            "https://dadosabertos.ibama.gov.br/",
            "https://geoserver.car.gov.br/",
        }, f"{caminho} ainda tem URL-raiz: {url}"
        lic = arq.get("licenca") or ""
        if url != "local":
            assert "a confirmar" in lic.lower(), f"{caminho} sem 'a confirmar': {lic}"


def test_enriquecer_manifest_script_alinhado() -> None:
    """Mutação no script que volta URL-raiz é pega pela leitura do fonte."""
    src = (ROOT / "scripts" / "enriquecer_manifest.py").read_text(encoding="utf-8")
    assert "TEMAS_AMBIENTAIS" in src
    assert "consulta.car.gov.br" in src
    assert "blob.core.windows.net" in src
    assert "a confirmar" in src
    assert "https://dados.gov.br/" not in src
    assert 'https://terrabrasilis.dpi.inpe.br/"' not in src  # raiz sem /geoserver
