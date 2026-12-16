"""REQ-12 / REQ-13: documentação de deploy e registo da demo."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_publicar_md_exige_reingestao_mapbiomas_e_modo_publico() -> None:
    """Prova de mutação: apagar a secção MAPBIOMAS_ID=2026-12-02 faz falhar aqui."""
    texto = (ROOT / "docs" / "publicar.md").read_text(encoding="utf-8")
    assert "MAPBIOMAS_ID=2026-12-02" in texto
    assert "alertas_mapbiomas_validados" in texto
    assert "TERRALENS_MODO_PUBLICO" in texto
    assert "docs/templates/Caddyfile.example" in texto
    assert "docs/templates/terralens-api.service.example" in texto


def test_templates_deploy_sem_segredos() -> None:
    """Templates não embutem API keys — só caminhos e `EnvironmentFile` no host."""
    caddy = (ROOT / "docs" / "templates" / "Caddyfile.example").read_text(encoding="utf-8")
    unit = (ROOT / "docs" / "templates" / "terralens-api.service.example").read_text(
        encoding="utf-8"
    )
    for texto in (caddy, unit):
        assert "sk-" not in texto
        assert "TERRALENS_MARITACA_API_KEY=" not in texto
    assert "reverse_proxy" in caddy
    assert "EnvironmentFile=" in unit


def test_publicacoes_md_regista_url_commit_e_tls() -> None:
    """REQ-13: três campos da demo W4 baseline.

    Prova de mutação: apagar ``6baae19`` ou a URL sslip.io faz falhar aqui.
    """
    texto = (ROOT / "docs" / "publicacoes.md").read_text(encoding="utf-8")
    assert "https://147-15-35-197.sslip.io/terralens" in texto
    assert "6baae19" in texto
    assert "04/03/2027" in texto


def test_demo_terralens_roteiro_tres_min_sem_apa_dunas() -> None:
    """REQ-14: roteiro vídeo cobre as três superfícies e exclui APA Dunas.

    Prova de mutação: remover a secção ``O que **não** mostrar`` faz falhar aqui.
    """
    texto = (ROOT / "docs" / "demo-terralens.md").read_text(encoding="utf-8")
    assert "≤ 3 min" in texto or "3 min" in texto
    assert "/terralens/" in texto and "consulta.html" in texto and "triagem.html" in texto
    assert "CSV" in texto
    assert "APA Dunas" in texto
    assert "não" in texto.lower() and "fluxo normal" in texto


def test_licencas_fontes_mapbiomas_cc_by_e_apache() -> None:
    """REQ-15: atribuição MapBiomas e licença do código.

    Prova de mutação: apagar ``CC BY 4.0`` de licencas-fontes.md faz falhar aqui.
    """
    texto = (ROOT / "docs" / "licencas-fontes.md").read_text(encoding="utf-8")
    assert "CC BY 4.0" in texto
    assert "Apache" in texto and "2.0" in texto
    assert "MapBiomas Alerta" in texto


def test_premio_mapbiomas_checklist_edital_e_anexo_i() -> None:
    """REQ-17: esqueleto PDF 10k palavras e Anexo I.

    Prova de mutação: apagar ``31/01/2027`` do ficheiro faz falhar aqui.
    """
    texto = (ROOT / "docs" / "premio-mapbiomas.md").read_text(encoding="utf-8")
    assert "31/01/2027" in texto
    assert "10.000" in texto or "10 mil" in texto
    assert "Anexo I" in texto
    assert "brasil.mapbiomas.org" in texto
    assert "alertas_mapbiomas_validados" in texto or "R13" in texto


def test_readme_integracao_curl_limites_url_demo() -> None:
    """REQ-16: README com curl, limites, sabia-4 e URL pública.

    Prova de mutação: apagar a URL sslip.io do README faz falhar aqui.
    """
    texto = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "https://147-15-35-197.sslip.io/terralens" in texto
    assert "curl" in texto.lower()
    assert "sabia-4" in texto
    assert "0,0085" in texto or "0.0085" in texto
    assert "TERRALENS_PERGUNTAR_LIMITE" in texto or "teto de 100" in texto.lower()
    assert "Apache" in texto


def test_pos_inscricao_lista_gov_br_adiado() -> None:
    """REQ-15: escopo futuro explícito, Gov.br fora da demo actual."""
    texto = (ROOT / "docs" / "pos-inscricao.md").read_text(encoding="utf-8")
    assert "Gov.br" in texto
    assert "pós-inscrição" in texto.lower() or "Fase 2" in texto
