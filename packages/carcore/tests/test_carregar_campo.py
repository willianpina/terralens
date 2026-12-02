"""GER-S04-R2-CAMPO-YAML: campo.yaml lido em runtime.

Mutação: remover carregar_campo / esvaziar o YAML → asserts falham.
"""

from __future__ import annotations

from carcore.textos.carregar import carregar_campo


def test_carregar_campo_runtime_tem_avisos() -> None:
    campo = carregar_campo()
    assert "campo.aviso_indicio" in campo
    assert "campo.aviso_orgao" in campo
    assert "campo.resumo_dentro" in campo
    assert "campo.resumo_divergencia" in campo
    ind = campo["campo.aviso_indicio"]["texto_simples"]
    assert "Não substitui levantamento topográfico" in str(ind)
    org = campo["campo.aviso_orgao"]["texto_simples"]
    assert "órgão ambiental" in str(org)


def test_carregar_campo_mutacao_arquivo_vazio_falha(tmp_path, monkeypatch) -> None:
    """Prova negativa: YAML vazio → loader não inventa entradas."""
    import carcore.textos.carregar as mod

    vazio = tmp_path / "campo.yaml"
    vazio.write_text("[]\n", encoding="utf-8")
    monkeypatch.setattr(mod, "DIR", tmp_path)
    assert carregar_campo() == {}
