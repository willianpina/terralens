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

- [x] Gate WFS (16/12): Rondonópolis `5107602` = **2938** (> 2897) — `docs/escala.md`.
- [ ] `bash scripts/montar_snapshot.sh <data>`; commitar snapshot imutável + `SHA256SUMS` + `manifest.json` (bloqueado: falta coleta dados.gov Temas/IBAMA/sobrep Rondonópolis).
- [ ] Ingestão **completa** na CPU-CASA (`SNAP_ID` novo ou combo documentado; `MAPBIOMAS_ID=2026-12-02` quando couber).
- [ ] Atualizar tabela “Municípios na demo” em `docs/escala.md` (IBGE, nome, contagem WFS).

---

## 4. k6 + fechar `docs/escala.md` (REQ-26)

**Somente após S23** (segundo IBGE no DuckDB):

- [ ] API local na CPU-CASA apontando para o `.duckdb` final.
- [ ] `k6 run services/api/scripts/carga_k6.js` com `TERRALENS_BASE` e `TERRALENS_IBGE` (e rodada opcional com o 2º IBGE).
- [ ] Preencher em `docs/escala.md`: hardware, RPS alvo, p50/p95 por rota, data da medição.
- [ ] PR com S23 + números de carga + ajustes menores se houver.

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