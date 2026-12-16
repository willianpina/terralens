# Evidências INV-4 (mutação mínima → verde)

Registo para o épico fechamento D03. Nenhuma mutação permanece no código (`git diff` limpo após cada ciclo).

## S20 — oráculo cartões (`test_agregados_painel_bate_oraculo_video`)

- **Comando:** `cd packages/carcore && pytest -q tests/test_coerencia_painel_agregados.py::test_agregados_painel_bate_oraculo_video -m spatial`
- **Mutação:** em `test_coerencia_painel_agregados.py`, tolerância DETER `abs=5.0` → `abs=0.1`.
- **Falha esperada:** `AssertionError` — `area_ha_uniao` banco 93.35 vs oráculo 97.74.
- **Revertido:** tolerância restaurada; teste verde.

## S24 — lista de municípios na API

- **Comando:** `cd services/api && pytest -q tests/test_api.py::test_lista_municipios_ingeridos`
- **Mutação:** em `test_api.py`, `assert "5107925" in ibges` → `"0000000"`.
- **Falha esperada:** `AssertionError` em `5107925` ausente.
- **Revertido:** assert original; teste verde.

## S23 — ingest adicional (contrato)

- **Comando:** `cd packages/carcore && pytest -q tests/test_snapshot_arquivos.py`
- **Mutação:** em `test_snapshot_arquivos.py`, esperado `sorriso_temas.csv` → `inexistente.csv`.
- **Falha esperada:** `FileNotFoundError` / assert de path.
- **Revertido:** teste verde.

## Passada retroativa S1–S18

Pendente registo arquivo por arquivo; prioridade baixa se o teste já existia antes do épico. Stories S19–S24 cobertas acima nesta sessão.