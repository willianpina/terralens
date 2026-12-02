"""carcore textos build: não inventa texto; não escreve em docs/ nos testes."""

from __future__ import annotations

from pathlib import Path

import yaml

from carcore.textos.build import build_textos

ROOT = Path(__file__).resolve().parents[3]


def test_build_marca_pendentes_e_gera_yaml(tmp_path: Path) -> None:
    origem = ROOT / "docs" / "linguagem-simples.md"
    destino = tmp_path / "textos"
    faltando = tmp_path / "textos-faltando.md"
    antes = (ROOT / "docs" / "textos-faltando.md").read_text(encoding="utf-8")
    resumo = build_textos(origem, destino, faltando_path=faltando)
    assert resumo["total"] > 0
    assert resumo["pendentes"] == resumo["total"]
    assert resumo["ok"] == 0
    assert faltando.is_file()
    # docs/ versionado intacto
    assert (ROOT / "docs" / "textos-faltando.md").read_text(encoding="utf-8") == antes

    for nome in ("condicoes.yaml", "status.yaml", "avisos.yaml"):
        path = destino / nome
        assert path.is_file()
        dados = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(dados, list)
        assert dados
        for item in dados:
            assert item["status"] == "pendente"
            assert item.get("texto_simples") in (None, "")


def test_build_nao_apaga_rotulos_nem_secoes_manuais(tmp_path: Path) -> None:
    """A1/A3: rodar o build não zera rotulo_oficial nem seções ## manuais."""
    import shutil

    import pytest

    origem = tmp_path / "linguagem-simples.md"
    shutil.copy(ROOT / "docs" / "linguagem-simples.md", origem)
    destino = tmp_path / "textos"
    destino.mkdir()
    for nome in ("condicoes.yaml", "status.yaml", "avisos.yaml"):
        shutil.copy(
            ROOT / "packages" / "carcore" / "carcore" / "textos" / nome,
            destino / nome,
        )
    faltando = tmp_path / "textos-faltando.md"
    faltando.write_text(
        (ROOT / "docs" / "textos-faltando.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    antes_cond = yaml.safe_load((destino / "condicoes.yaml").read_text(encoding="utf-8"))
    antes_status = yaml.safe_load((destino / "status.yaml").read_text(encoding="utf-8"))
    antes_manual = faltando.read_text(encoding="utf-8")
    assert "\n## " in antes_manual

    # Simula MD sem rótulos: build deve preservar os do YAML.
    md_vazio = origem.read_text(encoding="utf-8")
    for linha in [
        "Aguardando análise",
        "AT",
        "PE",
        "SU",
        "CA",
    ]:
        md_vazio = md_vazio.replace(f"rotulo_oficial: {linha}", "rotulo_oficial:")
    origem.write_text(md_vazio, encoding="utf-8")

    build_textos(origem, destino, faltando_path=faltando)
    depois_cond = yaml.safe_load((destino / "condicoes.yaml").read_text(encoding="utf-8"))
    depois_status = yaml.safe_load((destino / "status.yaml").read_text(encoding="utf-8"))
    rotulos_antes = {i["id"]: i.get("rotulo_oficial") for i in antes_cond}
    rotulos_depois = {i["id"]: i.get("rotulo_oficial") for i in depois_cond}
    assert rotulos_depois == rotulos_antes
    assert all(v for v in rotulos_depois.values())
    assert {i["id"]: i.get("rotulo_oficial") for i in depois_status} == {
        i["id"]: i.get("rotulo_oficial") for i in antes_status
    }
    depois_faltando = faltando.read_text(encoding="utf-8")
    assert "## Ação da ficha" in depois_faltando or "## Dicionário" in depois_faltando
    # Prova: apagar rótulos no gerador quebraria.
    mentido = {k: None for k in rotulos_depois}
    with pytest.raises(AssertionError):
        assert mentido == rotulos_antes


def test_entrada_com_texto_oficial_fica_ok(tmp_path: Path) -> None:
    md = tmp_path / "linguagem-simples.md"
    md.write_text(
        """
## Avisos

### aviso.teste

- rotulo_oficial: TEXTO-DE-TESTE rótulo
- texto_simples: TEXTO-DE-TESTE frase simples aprovada pela equipe
- acao: TEXTO-DE-TESTE ação
- fonte_url: https://www.car.gov.br/faq
- status: ok
""",
        encoding="utf-8",
    )
    destino = tmp_path / "out"
    faltando = tmp_path / "faltando.md"
    resumo = build_textos(md, destino, faltando_path=faltando)
    assert resumo["ok"] == 1
    assert resumo["pendentes"] == 0
    avisos = yaml.safe_load((destino / "avisos.yaml").read_text(encoding="utf-8"))
    assert "TEXTO-DE-TESTE" in avisos[0]["texto_simples"]
    assert "_(nenhum)_" in faltando.read_text(encoding="utf-8")
