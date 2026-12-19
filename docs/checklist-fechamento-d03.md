# Checklist — fechamento Desafio 3 (1 página)

Ordem acordada com o mantenedor (**2026-12-13**): merge do PR [#22](https://github.com/willianpina/terralens/pull/22) pode anteceder S23 e k6 (seletor e `GET /v1/municipios` funcionam com um IBGE só). `docs/escala.md` só fecha **depois** do S23 e da rodada k6 na CPU-CASA.

Referência de requisitos: `_bmad-output/epic-fechamento-d03-mapbiomas/epic-fechamento-d03-mapbiomas.md` (REQ-01–26, INV-4).

---

## 1. Validar na CPU-CASA (código já em `main` + merge #22)

- [x] Branch local `fechamento-inscricao` a partir de `46c7762` (16/12/2026).
- [ ] `git pull` em `main` (e branch de trabalho alinhada ao merge do #22).
- [x] `bash scripts/make.sh lint` (16/12).
- [ ] `bash scripts/make.sh test` — falha timeout 300 s no Windows; corrigido para 1200 s nesta branch — **rerodar**.
- [ ] `services/api`: pytest a partir de `services/api` com venv do projeto.
- [ ] Playwright + axe: `cd services/api/e2e && npm ci && npx playwright test axe-a11y.spec.ts` — **zero** violações serious/critical (REQ-11).
- [ ] Smoke cartões d3-3: `bash scripts/smoke_pos_ingest_d03.sh` após DuckDB local consistente (ver passo 3 antes de confiar nos números na VM).

---

## 2. INV-4 — mutação por story (não pular)

Para cada story S1–S24 que entrou neste épico, o autor (ou mantenedor) registra **uma** corrida intencional falha antes do verde, conforme `verify` em `_bmad-output/epic-fechamento-d03-mapbiomas/tickets/tickets.toml` (ou ticket `.md` homônimo).

| Como registrar | Sugestão |
| --- | --- |
| Onde anotar | Commit message, issue/PR comment, ou bloco datado em `docs/publicacoes.md` § “Evidências épico” |
| O quê colar | Comando pytest/`test_tela`/e2e, mutação mínima (revertida), trecho do assert que falhou |

Stories de código desta rodada (prioridade): **S19–S22** (agregados/oráculo), **S24** (seletor/API), **S23** (após snapshot novo). Retroativo aceitável para S1–S18 se o teste já existia e a mutação não foi documentada — fazer uma passagem antes de declarar épico fechado.

---

## 3. S23 — segundo município MT (REQ-25)

- [x] Gate WFS (16/12): Rondonópolis `5107602` = **2938** `numberMatched` (> 2897 Sorriso snapshot) — ingestão do snapshot com **2939** perímetros — `docs/escala.md`.
- [x] `bash scripts/montar_snapshot.sh 2026-12-16`; snapshot `data/snapshots/2026-12-16/` + `SHA256SUMS` + `manifest.json` (17/12).
- [x] `ingest-adicional` em `data/duckdb/carcore-2026-11-18.duckdb` (Sorriso + Rondonópolis; MapBiomas **Sorriso** snapshot `2026-12-02` + **Rondonópolis** `mapbiomas_alerta_municipio_5107602.json` em `2026-12-16`).
- [x] Tabela “Municípios na demo” em `docs/escala.md`.

---

## 4. k6 + fechar `docs/escala.md` (REQ-26)

**Somente após S23** (segundo IBGE no DuckDB):

- [x] API local na CPU-CASA (`TERRALENS_DUCKDB_PATH` → DuckDB 2 mun).
- [x] k6 Docker `services/api/scripts/carga_k6.js` — `5107925` e `5107602` (16/12).
- [x] `docs/escala.md` com RPS alvo, p50/p95 agregados, data.
- [x] PR **#24** (`s23-rondonopolis-k6`) mergeado — S23 + números k6 em `docs/escala.md`.

---

## 5. Deploy na VM Oracle (sem re-ingestão no host)

Gerar o artefato **inteiro** na CPU-CASA (agregados corrigidos + 2º município) e **só copiar** o `.duckdb` para a VM.

- [ ] Na CPU-CASA: ingestão final → `data/duckdb/carcore-<SNAPSHOT_ID>.duckdb`; conferir SHA256 e smoke.
- [ ] SSH na VM: medir espaço em disco (`df -h`, tamanho do `.duckdb` atual e do novo) **antes** do `scp`/`rsync`.
- [ ] Parar `terralens-api`; backup do banco anterior (como em `docs/publicacoes.md` § re-ingestão 2026-12-13).
- [ ] Copiar o `.duckdb` para o path de `TERRALENS_DUCKDB_PATH`; `git pull` no repositório da API (commit do merge #22 + PR S23 quando existir); `systemctl restart terralens-api`.
- [ ] Smoke ao vivo: `/terralens/api/`, painel com **dois** municípios no seletor, cartões d3-3, triagem **[MB]**, `GET /v1/demo` → `modo_publico: true`.

Detalhe de variáveis e systemd: `docs/publicar.md` §3–4 (§2 descreve ingestão local; na VM só troca de ficheiro).

---

## 6. Registro em `docs/publicacoes.md`

Nova secção datada (não reescrever o baseline):

- [ ] URL, **commit** deployado, TLS (`notAfter` se mudou).
- [ ] SHA256 do `.duckdb` em produção; backup anterior.
- [ ] O que mudou (PR #22, paridade oráculo `2201e26`, S23, k6 referenciado em `docs/escala.md`).
- [ ] Opcional: ponteiro para evidências INV-4 (passo 2).

---

## Prêmio MapBiomas

Inscrição **enviada** em **13/12/2026, 15:54 (Brasília)** — ver `docs/premio-mapbiomas.md`. Não bloqueia deploy InovaCAR; resultado do prêmio é julho/2027 (edital).

## Critério “Desafio 3 demonstrável”

Marque o épico como demonstrável quando os passos **1, 3, 4, 5 e 6** estiverem feitos (passo 2 INV-4 em paralelo ou imediatamente antes do fechamento formal).