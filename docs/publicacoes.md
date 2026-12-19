# Registo de publicações — Terralens (demo InovaCAR D03)

Ficha **imutável de referência** da demo pública no arranque do épico
*fechamento D03 + MapBiomas* (2026-12-11). Atualizações futuras de deploy
devem acrescentar uma nova secção datada; não reescrever o baseline abaixo.

## Baseline em produção (W4)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit deployado** | `6baae19` |
| **Validade TLS (certificado)** | **04/03/2027** |

### Superfícies expostas nesta URL

- Painel municipal: `/terralens/`
- Consulta inteligente: `/terralens/consulta.html`
- Triagem em lote: `/terralens/triagem.html`
- Acessibilidade: `/terralens/acessibilidade.html` *(após republicação com este épico)*

Modo público: `GET https://147-15-35-197.sslip.io/v1/demo` deve reportar
`modo_publico: true`. Admin e OpenAPI ficam 404 (ver
`docs/decisao-publicacao-terralens.md`).

### Nota pós-épico (T-12 / MapBiomas na triagem)

O commit `6baae19` antecede a materialização **T-12** na ingestão e a coluna
`alertas_mapbiomas_validados` na triagem ao vivo. Depois de merge e deploy
deste épico, o mantenedor deve:

1. Seguir `docs/publicar.md` §2 (re-ingestão com `MAPBIOMAS_ID=2026-12-02`).
2. Republicar e registar **nova** linha neste ficheiro (URL, commit novo, TLS).

## Republicação 2026-12-12 (consulta/triagem UX + escopo NL)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit** | `c6d187d` |
| **Validade TLS** | Igual ao baseline (**04/03/2027**, salvo renovação no host) |

Alterações: barra horizontal da tabela (`scroll-hbar.js`), região `.tabela-scroller` em consulta e triagem, filtro heurístico de perguntas fora do escopo CAR na API (`/v1/perguntar`). **Não** exige re-ingestão DuckDB (§2 de `docs/publicar.md`); bastam `git pull` e `systemctl restart terralens-api`.

## Republicação 2026-12-12 (tema claro e escuro)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit** | `422ab85cbc9ab89941126dc1c173c1af759e27ae` (merge do PR #19, `feat/tema-claro-escuro`) |
| **Validade TLS** | Igual ao baseline (**04/03/2027**, salvo renovação no host) |

Alterações: alternância entre tema escuro (padrão) e claro nas seis páginas públicas (`assets/tema.js` e `assets/tema.css`), com contraste WCAG AA, redesenho reativo dos mapas e gráficos ao trocar de tema e sem script inline novo. Aplicado na VM Oracle em fast-forward (`e68ff97..422ab85`), seguido de reinício do `terralens-api`. Não exige re-ingestão do DuckDB. Smoke tests ao vivo: 12/12 (inclui `admin.html` sem formulário do tradutor e `/v1/admin/tradutor` e `/docs` em 404).

## Re-ingestão do DuckDB com MapBiomas Alerta (T-12) em 2026-12-13

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit em produção** | `422ab85cbc9ab89941126dc1c173c1af759e27ae` (sem mudança de código) |
| **Procedimento** | `docs/publicar.md` §2, com `SNAP_ID=2026-11-18` e `MAPBIOMAS_ID=2026-12-02` |
| **Banco novo (SHA256)** | `7a897a68…4dc1de` |
| **Backup do banco anterior** | `/opt/terralens/backup-pre-reingest-mb-20261213/carcore-2026-11-18.duckdb` (SHA256 `d99490c0…50e198`) |
| **Validade TLS** | Igual ao baseline (**04/03/2027**, salvo renovação no host) |

Resultado ao vivo: a coluna `alertas_mapbiomas_validados` (T-12) deixou de aparecer como "não informado" na triagem e no CSV. No lote de 7 imóveis, `BAFA0A74…` mostra **9** alertas, `15CB2D5A…` mostra **3** e os outros cinco mostram **0**. Fica cumprida a nota pós-épico do baseline. O banco foi trocado com o serviço parado e os arquivos temporários da re-ingestão foram removidos.

## PR-1 fechamento D03 — docs API pública + versões de fonte (2026-12-13)

| Campo | Valor |
| --- | --- |
| **Escopo** | S17–S18: `/terralens/api/` (Redoc + `openapi-leitura.json`), versões múltiplas de `fontes[]` no painel e na triagem |
| **Deploy** | **Merge** `e4e507b` em `main` (PR #21, 2026-12-13); republicação demo ainda pelo mantenedor (`docs/publicar.md`); **não** exige re-ingest só para S17–S18 |
| **Smoke sugerido após deploy** | `GET /terralens/api/` → 200; `GET /docs` → 404 com `TERRALENS_MODO_PUBLICO=1`; painel mostra CAR e MapBiomas com datas distintas |

## PR-2 fechamento D03 — painel d3-3 integral (2026-12-13)

| Campo | Valor |
| --- | --- |
| **Escopo** | S19–S22: `imovel_fato` municipal, `municipio_painel_agregado`, blocos IBAMA/PRODES/DETER no `/resumo`, cartões e choropleth no painel |
| **Deploy** | Incluído no merge `e4e507b`; **exige re-ingestão** DuckDB (`MAPBIOMAS_ID=2026-12-02 bash scripts/make.sh ingest`) antes do smoke dos cartões d3-3; republicar API conforme `docs/publicar.md` |
| **Smoke sugerido após deploy** | `GET /v1/municipios/5107925/resumo` → `ibama.termos` 84, `deter_2026.alertas` 12; painel com três cartões ambientais; mapa com legenda de condição |

## Entregas 2026-12-17 — S23 Rondonópolis + k6 (CPU-CASA)

| Campo | Valor |
| --- | --- |
| **Escopo** | Snapshot `data/snapshots/2026-12-16/` (Rondonópolis `5107602`, **2939** perímetros WFS); `ingest-adicional` no DuckDB Sorriso+Rondonópolis; cobertura MapBiomas municipal Rondonópolis (`mapbiomas_alerta_municipio_5107602.json`); k6 Sorriso e Rondonópolis — números em `docs/escala.md` |
| **Código** | Merge PR **#24** (`s23-rondonopolis-k6`) |
| **Deploy demo** | Mantenedor: copiar `.duckdb` e `git pull` conforme `docs/checklist-fechamento-d03.md` §5 |

## Entregas 2026-12-18 — UI, sincronização e medição NL

| Campo | Valor |
| --- | --- |
| **Escopo** | PR **#25** — tooltips do rail na viewport; PR **#26** — sync 17/12 (cobertura MapBiomas Rondonópolis na API/triagem, ajustes painel/triagem); medição **Ollama `qwen2.5:14b`** (22/30 estrito, 29/30 sem UF redundante, p50 15,1 s / p95 23,7 s) — `docs/avaliacao-nl.md`; PR **#27** — README + prints produção (commit `159b6a4`) |
| **Teto produção** | `TERRALENS_PERGUNTAR_LIMITE=20` documentado em `docs/publicar.md`; confirmar `GET /v1/demo` após deploy |

## PR-3 escala D03 — seletor + carga (fechado no repo)

| Campo | Valor |
| --- | --- |
| **Escopo** | S24: `GET /v1/municipios`, seletor no painel, `k6` em `services/api/scripts/carga_k6.js`, `docs/escala.md` |
| **S23** | Concluído 17/12 — ver secção acima e `docs/escala.md` |
| **CI** | Branch `feat/*` — push **não** dispara workflow; validar com `make.sh` local |

## Como verificar TLS

No host ou máquina com acesso à URL:

```bash
echo | openssl s_client -connect 147-15-35-197.sslip.io:443 -servername 147-15-35-197.sslip.io 2>/dev/null | openssl x509 -noout -enddate
```

A data `notAfter` deve coincidir com a validade registada na tabela acima
(enquanto o certificado não for renovado).

## Evidências épico (INV-4)

Ver [`docs/evidencias-inv4.md`](docs/evidencias-inv4.md) — mutações mínimas S20/S24/S23 (registo 2026-12-16).

## MODELO — preencher no próximo deploy (não é publicação feita)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit deployado** | *preencher* |
| **Validade TLS** | *openssl notAfter* |
| **Procedimento DuckDB** | CPU-CASA: ingest Sorriso + `ingest-adicional` Rondonópolis; cópia do `.duckdb` para VM (`docs/publicar.md`) |
| **SHA256 DuckDB** | *preencher* |
| **Backup anterior** | *caminho + SHA256* |
| **Mudanças** | PRs #21/#22/#24, S23 Rondonópolis, k6 (`docs/escala.md`), `TERRALENS_PERGUNTAR_LIMITE=20` na produção |
| **Smoke** | `bash scripts/smoke_pos_ingest_d03.sh`; seletor com 2 IBGE; axe/reflow |

## Referências

- `docs/checklist-fechamento-d03.md` — ordem CPU-CASA → S23 → k6 → VM → registro
- `docs/validacao-fechamento-2026-12.md` — lint/teste local 16/12
- `docs/demo-terralens.md` — roteiro de vídeo ≤ 3 min (InovaCAR)
- `docs/licencas-fontes.md` — MapBiomas CC BY 4.0 e demais fontes
- `docs/pos-inscricao.md` — escopo pós-inscrição (Gov.br, etc.)
- `docs/premio-mapbiomas.md` — inscrição 9º Prêmio enviada 13/12/2026 15:54 (Brasília)
- `docs/publicar.md` — procedimento de deploy e re-ingestão
- `docs/decisao-publicacao-terralens.md` — contrato modo público
