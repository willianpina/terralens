"""Pré-visualização HTML — recorte com título real; fora, genérico."""

from __future__ import annotations

from carcore.ingest.preview_html import (
    gerar_preview_generico,
    gerar_preview_imovel,
    escrever_previews,
)


def test_preview_recorte_tem_codigo_e_frase(tmp_path) -> None:
    codigo = "MT-5107925-B42AC82FA038429784D951181704FC1A"
    html = gerar_preview_imovel(
        codigo,
        municipio="Sorriso-MT",
        frase="O órgão ambiental já analisou o seu CAR.",
    )
    assert codigo in html
    assert "Sorriso-MT" in html
    assert "O órgão ambiental já analisou" in html
    assert 'property="og:title"' in html


def test_preview_generico_sem_codigo_car() -> None:
    html = gerar_preview_generico()
    assert "Entenda seu CAR" in html
    assert "MT-5107925" not in html


def test_escrever_previews(tmp_path) -> None:
    n = escrever_previews(
        tmp_path,
        [
            {
                "cod_imovel": "MT-5107925-B42AC82FA038429784D951181704FC1A",
                "municipio_rotulo": "Sorriso-MT",
                "frase_principal": "Frase real do recorte.",
                "consentimento": True,
            }
        ],
    )
    assert n == 2
    assert (tmp_path / "index.html").is_file()
    assert (
        tmp_path / "MT-5107925-B42AC82FA038429784D951181704FC1A.html"
    ).is_file()
    # Mutação: título genérico no recorte → falha.
    doc = (
        tmp_path / "MT-5107925-B42AC82FA038429784D951181704FC1A.html"
    ).read_text(encoding="utf-8")
    assert "Frase real do recorte" in doc


def test_preview_sem_consentimento_nao_grava_imovel(tmp_path) -> None:
    codigo = "MT-5107925-B42AC82FA038429784D951181704FC1A"
    n = escrever_previews(
        tmp_path,
        [
            {
                "cod_imovel": codigo,
                "municipio_rotulo": "Sorriso-MT",
                "frase_principal": "Não deve sair.",
                "consentimento": False,
            }
        ],
    )
    assert n == 1
    assert (tmp_path / "index.html").is_file()
    assert not (tmp_path / f"{codigo}.html").is_file()
