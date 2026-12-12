# Acessibilidade — Terralens (Desafio 3 InovaCAR)

## Declaração de escopo

O Terralens compromete-se com as **Web Content Accessibility Guidelines (WCAG) 2.2, nível AA** nas **telas públicas** servidas em `/terralens/`:

| Rota | Conteúdo |
| --- | --- |
| `/terralens/` | Painel municipal |
| `/terralens/consulta.html` | Consulta inteligente |
| `/terralens/triagem.html` | Triagem em lote |
| `/terralens/acessibilidade.html` | Esta declaração (espelho deste documento) |

Fora do escopo desta declaração: `/terralens/admin.html` (área sem autenticação, mas de configuração técnica), `/docs` (OpenAPI) e qualquer rota bloqueada em modo público.

Esta declaração **não** substitui auditoria externa nem parecer do órgão ambiental sobre os dados exibidos.

## Medidas implementadas (épico fechamento D03)

- **Navegação por salto:** link “Ir para o conteúdo” nas três telas d3 e na página de acessibilidade (`#conteudo`).
- **Movimento reduzido:** bloco `@media (prefers-reduced-motion: reduce)` nas três telas d3.
- **Mapa na consulta:** botões de zoom com nome acessível e ativação por Enter/Espaço.
- **Reflow em 320px:** CSS e testes para evitar scroll horizontal da página (tabelas rolam dentro de `.tabela-wrap`).
- **Foco visível:** `:focus-visible` nas páginas estáticas.
- **Idioma:** `lang="pt-BR"` no `<html>`.

## Verificação automatizada

### Testes HTTP (pytest)

A partir de `services/api`, com `PYTHONPATH` apontando para `packages/carcore` e `services/api`:

```bash
python -m pytest services/api/tests/test_tela.py -q -k "skip_para_conteudo or prefers_reduced or mapa_zoom or reflow_320 or acessibilidade"
```

Cada teste documenta uma **prova de mutação** (remover o trecho indicado deve fazer o teste falhar).

### Reflow 320px (Playwright)

```bash
cd services/api/e2e
npm install
npx playwright install chromium
npm run test:reflow
```

O servidor de teste sobe via `e2e/serve_test.py` (DuckDB sem geometria, igual aos testes de tela).

### Axe (WCAG automatizado) — REQ-11

Alinhado ao **Plano Desafio 3** (`docs/tela-terralens.md`): as quatro páginas entregues **d3-3** (painel), **d3-1** (consulta), **d3-2** (triagem) e declaração de acessibilidade.

```bash
cd services/api/e2e
npm install
npx playwright install chromium
npm run test:axe
```

São **12 cenários axe** (4 rotas × larguras 320, 360 e 390 px) **+ 4 de reflow** (320 px, uma por rota pública). Critério axe: **zero** violações com impacto `serious` ou `critical`; reflow: sem conteúdo estourando a viewport fora de contêiner rolável.

**Prova de mutação (INV-4):** remover `tabindex="0"` do `.tabela-wrap` em `triagem.html` faz falhar a regra `scrollable-region-focusable` nos três cenários da triagem; `npm run test:axe` deve reproduzir a falha antes de restaurar o atributo.

## Limitações conhecidas

- Mapas são SVG locais (sem tiles); zoom e pan dependem de ponteiro ou dos controles de teclado na consulta.
- Tabelas largas usam scroll horizontal **dentro** do contentor, não na página inteira.
- Ordenação por clique no cabeçalho da tabela na consulta pode ainda exigir melhorias de teclado fora do escopo deste épico.

## Referência no site

- Página pública: `/terralens/acessibilidade.html`
- Documento no repositório: `docs/acessibilidade.md`

## Contacto

Para reportar barreiras de acessibilidade nesta demo, use o canal de contacto indicado no README do projeto ou abra um issue no repositório com a rota, o navegador e os passos para reproduzir.
