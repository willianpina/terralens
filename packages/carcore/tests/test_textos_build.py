"""carcore textos build: não inventa texto; usa só entradas temporárias."""

from __future__ import annotations

from pathlib import Path

import yaml

from carcore.textos.build import build_textos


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
