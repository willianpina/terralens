# Terralens

Terralens é o projeto do **Desafio 3** do InovaCAR Ciclo 1 (Edital Enap
299/2026): consulta em linguagem natural, triagem em lote e painel
municipal sobre dados do Cadastro Ambiental Rural.

Os dados são reais e públicos. Nada é simulado.

## Núcleo de dados

O pacote `packages/carcore` é o núcleo compartilhado de ingestão, regras
e snapshots. Foi copiado do repositório `willianpina/prumo-rural` no
commit `97b4b5139a9bfa8f070ee0983858d25bf7082284`. A origem está
registrada em [CARCORE_ORIGEM.md](CARCORE_ORIGEM.md).

## Como rodar o carcore

Python 3.12, a partir da raiz do repositório:

    $env:PYTHONPATH="packages\carcore"

Lint e testes (na raiz):

    python -m ruff check packages/carcore/carcore packages/carcore/tests
    python -m pytest packages/carcore -q

No Windows sem GNU make, use `bash scripts/make.sh test` (Git Bash).
Alvos: `snapshot-verificar`, `ingest`, `textos`, `test`, `lint`.

## Licença

Apache License 2.0. Ver [LICENSE](LICENSE).
