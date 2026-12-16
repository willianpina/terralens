# Validação local — fechamento inscrição (2026-12-16)

Branch `fechamento-inscricao` a partir de `46c7762` (merge PR #22). Ambiente: CPU-CASA, Python 3.12.10 (`.venv`), Git Bash.

## §1 — Lint e testes (Etapa 1)

| Comando | Início | Resultado | Notas |
| --- | --- | --- | --- |
| `bash scripts/make.sh lint` | 2026-12-16 ~15:41 | **passou** | ruff carcore |
| `cd services/api && python -m ruff check app tests` | 15:41 | **passou** | |
| `bash scripts/make.sh test` | 15:42 | **falhou** | timeout global pytest **300 s** no fixture `duckdb_path` (ingest ~7 min no Windows). Corrigido em `pyproject.toml` → **1200 s** nesta branch; rerodar ao final. |
| `cd packages/carcore && pytest -q --timeout=3600` | 15:46 | **em execução** | log `pytest-carcore-fechamento.log` |
| `cd services/api && pytest -q --timeout=300` | 15:43 | **passou** | **142 passed**, 0 falhas, ~7m50s (1 warning httpx) |
| `cd services/api/e2e && npx playwright test axe-a11y.spec.ts` | — | **não medido** | pendente após pytest API |
| `cd services/api/e2e && npx playwright test reflow-320.spec.ts` | — | **não medido** | idem |
| `bash scripts/verificar_snapshot.sh 2026-11-18` | 15:42 | **passou** | 14 arquivos |
| `bash scripts/verificar_snapshot.sh 2026-12-02` | 15:42 | **passou** | 2 arquivos |
| `TERRALENS_DUCKDB_PATH=... bash scripts/smoke_pos_ingest_d03.sh` | 15:43 | **passou** | ibama 84, deter 12, prodes 28.7 |

## Correções aplicadas na branch

- `packages/carcore/pyproject.toml`: `timeout` pytest 300 → **1200** (ingest municipal session-scoped).
- Demais etapas: ver commits `fechamento-inscricao` e relatório final da sessão Composer.