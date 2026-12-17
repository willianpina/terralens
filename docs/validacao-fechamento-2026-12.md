# Validação local — fechamento inscrição (2026-12-16)

Branch `fechamento-inscricao` a partir de `46c7762` (merge PR #22). Ambiente: CPU-CASA, Python 3.12.10 (`.venv`), Git Bash.

## §1 — Lint e testes (Etapa 1)

| Comando | Início | Resultado | Notas |
| --- | --- | --- | --- |
| `bash scripts/make.sh lint` | 2026-12-16 ~15:41 | **passou** | ruff carcore |
| `cd services/api && python -m ruff check app tests` | 15:41 | **passou** | |
| `ruff check` (revalidação pós-correção UI) | ~17:22 | **passou** | carcore + API (equivalente a `make.sh lint`) |
| `bash scripts/make.sh test` | 15:42 | **falhou** (histórico) | timeout global pytest **300 s** no fixture `duckdb_path` (ingest ~7 min no Windows). Corrigido em `pyproject.toml` → **1200 s**; prova de carcore via pytest direto abaixo. |
| `cd packages/carcore && pytest -q --timeout=3600` | 15:46 → ~17:58 | **passou** | **309 passed**, **1 skipped**, 0 falhas, ~**71m30s** — log `pytest-carcore-fechamento.log` (não versionado). Sem timeout de teste individual; nenhum assert afrouxado. |
| `cd services/api && pytest -q --timeout=300` | 15:43 | **passou** | **142 passed**, 0 skipped, 0 falhas, ~7m50s (1 warning httpx) |
| `cd services/api/e2e && npx playwright test axe-a11y.spec.ts reflow-320.spec.ts` | ~17:23 | **passou** | **17 passed**, 0 falhas (~1m06s); API via `serve_test.py` (webServer Playwright). Rerun após correção a11y/reflow em `index.html` e `triagem.html`. |
| `bash scripts/verificar_snapshot.sh 2026-11-18` | 15:42 | **passou** | 14 arquivos |
| `bash scripts/verificar_snapshot.sh 2026-12-02` | 15:42 | **passou** | 2 arquivos |
| `TERRALENS_DUCKDB_PATH=... bash scripts/smoke_pos_ingest_d03.sh` | 15:43 | **passou** | ibama 84, deter 12, prodes 28.7 |

## §2 — Pytest carcore (detalhe)

- **Pulado (esperado no Windows):** `tests/test_timezone_ingest.py::test_data_atualizacao_b42_epoch_igual_em_utc_e_brt` (`@pytest.mark.skipif(sys.platform == "win32")`).
- **Timeouts:** nenhum teste estourou `--timeout=3600`; a falha anterior foi só o limite **300 s** do `pyproject.toml` no primeiro `make.sh test` (fixture session-scoped `duckdb_path`).

## §3 — Playwright axe + reflow (detalhe)

| Suíte | OK | Falha | Pulados |
| --- | ---: | ---: | ---: |
| `axe-a11y.spec.ts` (REQ-11) | 12 | 0 | 0 |
| `reflow-320.spec.ts` (REQ-09) | 5 | 0 | 0 |
| **Total e2e** | **17** | **0** | **0** |

Correções UI (asserts dos specs inalterados):

- **Triagem:** `.tabela-hscroll` com `tabindex="0"`, `role="region"` e rótulo de rolagem horizontal; contenção `max-width`/`min-width` da tabela; ajustes REQ-09 em 320 px (chips, pills, `ph em`).
- **Painel (`index.html`):** contenção reflow em 320 px (tags, pills, blocos MapBiomas/IBAMA, série); `overflow-x: clip` em `html` para não expandir a raiz.

## §4 — S23 Rondonópolis + k6 (branch `s23-rondonopolis-k6`, 2026-12-16/17)

| Item | Resultado |
| --- | --- |
| `verificar_snapshot.sh 2026-12-16` | **12 arquivos OK** — 2939 imóveis WFS; temas 6515; sobrep 2348; IBAMA 102 termos |
| MapBiomas `5107602` | **nao_consultado** (`MAPBIOMAS_ALERTA_EMAIL` ausente) |
| `ingest-adicional` → DuckDB 2 mun | **5836** imóveis (`5107925` 2897 + `5107602` 2939) |
| DuckDB | `data/duckdb/carcore-2026-11-18.duckdb` — **31 469 568** bytes; SHA256 `8cda6dcc5e1a3e831a47dfec8fb3eb456989aa5845cf77a31c9cf8fecc5d3e6d` |
| `GET /v1/municipios` (API local) | 5107602 e 5107925 |
| `smoke_pos_ingest_d03.sh` | **OK** (cartões Sorriso) |
| k6 Docker (`carga_k6.js`, 30 s, 5 iter/s) | **0%** erro HTTP; p50 ~2,1 s / p95 ~3,2–3,6 s (agregado) — ver `docs/escala.md` |
| `make.sh lint` | **OK** |
| pytest API | **142/142** após alinhar `test_tela.py` à UI pós-a11y |
| Playwright axe + reflow | **17/17** |

## Escopo fora desta branch (fechamento-inscrição histórico)

## Correções aplicadas na branch

- `packages/carcore/pyproject.toml`: `timeout` pytest 300 → **1200** (ingest municipal session-scoped).
- `services/api/app/static/triagem.html` e `index.html`: a11y + REQ-09 (ver §3).
- Demais etapas: ver commits `fechamento-inscricao`.