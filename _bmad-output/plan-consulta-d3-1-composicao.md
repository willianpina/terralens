---
title: 'Consulta d3-1: mapa menor, âmbar e composição do mockup'
type: feature
ticket: ''
created: '2026-12-04'
status: built
baseline_revision: 'c632d348eafe94cd2148b66f430cc932b9173c52'
route: oneshot
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran:
  - quick
review_loop_iteration: 0
context:
  - 'docs/tela-terralens.md'
  - 'D:/WILLIAN/OneDrive/InovaCAR/02-planejamento/telas/d3-1.html'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Na consulta viva o mapa ocupa 720×420 a largura toda e usa ciano genérico; o mockup `d3-1` é espetacular pela composição (distribuição + perfil) e pelo âmbar no resultado — a demo actual parece “tabela + mapa grande”.

**Approach:** Em `consulta.html`, reordenar para um bloco “Distribuição do resultado” (mapa compacto ~240px + coluna de perfil/explicação), polígonos em âmbar (`--am`), tabela abaixo; sem dual-mapa nem tiles.

**Success signal:** Após uma consulta, o primeiro bloco de resultado é o mapa baixo + perfil; o mapa não domina a viewport; os polígonos leem-se em âmbar.

**Decisão (humano via Sally, 04/12/2026):** encolher mapa, cor âmbar, composição à la `d3-1`; dual-mapa fica fora.

</frozen-after-approval>

## Implementation Notes

- Oneshot: só UI estática da consulta + asserts de tela; sem mudar API/motor.
- `desenharMapa`: `altura` 240, margem 12; fill/stroke `#f5a524` opacity 0.35; viewBox `720 240`; `max-height:240px` no CSS.
- Bloco `grade-distribuicao`: mapa à esquerda + perfil/explicada à direita; tabela (`#resultados-cartao`) abaixo.
- Textos de degradação: “tabela abaixo” (antes: “acima”).
- `test_tela.py`: asserts de título, viewBox, âmbar e ordem mapa < tabela.
- Não editei `referencias-video.json`.
- Verificação: `pytest … -k consulta` → 3 passed.
- Review patches: CTA `#distribuicao`; asserts de fill/stroke âmbar + `altura = 240`.

## Plan Change Log

## Review Triage Log

- medium → patch: assert `#f5a524` era satisfeito só pelo token CSS `--am`; reforçado com `setAttribute("fill"/"stroke", "#f5a524")`.
- medium → patch: “Ver consulta” apontava a `#resultados-cartao` (tabela) e saltava o bloco mapa+perfil; agora `href="#distribuicao"` no grade.
- medium → patch: viewBox 240 sem trava de `altura = 240` no JS; assert acrescentado.

## Verification

**Commands:**
- `$env:PYTHONPATH="packages\carcore;services\api"; python -m pytest services/api/tests/test_tela.py -k "consulta" -q` -- expected: pass

**Manual checks:**
- Em http://127.0.0.1:8791/terralens/consulta.html, perguntar/filtrar e confirmar mapa baixo + âmbar acima da tabela.
