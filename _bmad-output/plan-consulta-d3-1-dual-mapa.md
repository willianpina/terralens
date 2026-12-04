---
title: 'Consulta d3-1: dual-mapa (município + zoom do resultado)'
type: feature
ticket: ''
created: '2026-12-04'
status: built
baseline_revision: '380b2b585a3817dd10dedd0e4d3d76fe016e5a29'
route: oneshot
route_source: pinned
risk: medium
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

**Problem:** O mockup `d3-1` tem o “wow” com **dois mapas** lado a lado (município inteiro + zoom dos polígonos do resultado); a consulta viva só mostra o mapa do filtro — a demo pública ainda não fecha visualmente.

**Approach:** No bloco Distribuição de `consulta.html`, dois SVGs honestos via `POST /v1/mapa`: amostra municipal (`cod_municipio_ibge` + `limite` no teto) e zoom do `filtro_normalizado`; chips “Município inteiro” / “N dos M”; sem tiles nem geometria inventada. Deploy da demo pública fica **depois** desta fatia.

**Success signal:** Após uma consulta com município, o avaliador vê contexto municipal + zoom âmbar do recorte, alinhado ao mockup; sem município ou sem geometria, degradação PT-BR sem fingir mapa.

**Decisão (humano, 04/12/2026):** dual-mapa entra antes da demo pública; W4/host só depois.

</frozen-after-approval>

## Implementation Notes

- Oneshot UI + asserts de tela; `desenharMapaEm` + `ESTILO_MAPA_MUN`/`ZOOM`; pedidos em paralelo.
- Amostra municipal só com **um** IBGE; vários ou nenhum → texto honesto, sem fingir “município inteiro”.
- Não editei `referencias-video.json` nem API/`Filtro`.
- Verificação: `pytest … -k consulta` → 3 passed.

## Plan Change Log

## Review Triage Log

- medium → patch: chip fixo “Município inteiro” sem município; agora `mapa-mun-titulo` muda para “Contexto municipal”.
- medium → patch: “neste filtro” mentia (amostra sem outros filtros); texto fala em WFS do município sem os outros filtros.
- medium → patch: zoom passa a anexar `dados.avisos` como o painel municipal.
- medium → patch: vários IBGE → sem amostra de um só; mensagem explícita.

## Verification

**Commands:**
- `$env:PYTHONPATH="packages\carcore;services\api"; python -m pytest services/api/tests/test_tela.py -k "consulta" -q` -- expected: pass

**Manual checks:**
- Consulta com filtro de Sorriso: dois mapas + chips; tabela abaixo intacta.
