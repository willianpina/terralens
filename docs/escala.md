# Terralens — escala e carga local

Documento do **PR-3** (REQ-25–26): segundo município na base, seletor no painel e prova de carga **reprodutível na CPU-CASA**, sem depender de CI remota.

**Estado:** o seletor e `GET /v1/municipios` podem ir à produção com um só IBGE (merge #22). A tabela de resultados k6 e o segundo município fecham **depois do S23** — ver ordem em `docs/checklist-fechamento-d03.md`.

## Municípios na demo

| IBGE | Município | Perímetros WFS (snapshot) | Estado |
| --- | --- | ---: | --- |
| `5107925` | Sorriso / MT | 2.897 | ingerido (`data/snapshots/2026-11-18/`) |
| *TBD* | Sinop ou Lucas do Rio Verde / MT | > 2.897 (gate) | **pendente gate CPU-CASA** |

### Gate S23 (obrigatório antes do segundo snapshot)

Na máquina com WFS acessível (CPU-CASA), medir `numberMatched` com:

```bash
# Exemplo — ajustar URL/cql conforme docs do SICAR WFS do projeto
curl -sS '…sicar_imoveis…&resultType=hits&cql_filter=cod_municipio_ibge='\''5107909'\'''
```

Escolher **um** município MT com contagem **maior que Sorriso (2.897)**. Depois:

```bash
bash scripts/montar_snapshot.sh <data-do-snapshot>
# ingerir com o pipeline oficial; commitar novo diretório + SHA256SUMS (nunca editar snapshot antigo)
```

MapBiomas municipal: seguir `baixar_mapbiomas_alerta.py` se o território estiver coberto; caso contrário o resumo permanece honesto (`nao_consultado` / aviso, nunca “sem alerta”).

A API expõe a lista fechada dos IBGE presentes na base: `GET /v1/municipios`. O painel usa esse endpoint (sem hardcode de Sorriso na URL do resumo).

## Teste de carga (k6)

Pré-requisitos: API rodando localmente com o DuckDB de demo (`TERRALENS_DUCKDB_PATH`), k6 instalado no host.

```bash
# Na raiz do repositório, com a API em http://127.0.0.1:8000
k6 run services/api/scripts/carga_k6.js \
  -e TERRALENS_BASE=http://127.0.0.1:8000 \
  -e TERRALENS_IBGE=5107925
```

O script exercita, em paralelo controlado:

- `GET /v1/municipios`
- `GET /v1/municipios/{ibge}/resumo`
- `POST /v1/consultas` (filtro municipal, `limite` 50)
- `POST /v1/mapa` (amostra, `limite` 100 — pode responder 503 sem spatial)
- `GET /v1/triagem`

### Resultados (preencher após rodar na CPU-CASA)

| Data | Host | DuckDB | IBGE | RPS alvo | Duração | p50 resumo (ms) | p95 resumo (ms) | p95 consulta (ms) | Notas |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| *a medir* | CPU-CASA | *caminho* | 5107925 | 5/s | 30s | — | — | — | colar saída `k6` |

Registar também: versão do Python, commit do repositório e se o mapa respondeu 200 ou 503 (esperado sem `spatial` no Windows).

## CI e créditos

O workflow `.github/workflows/ci.yml` só dispara em **push para branches `sprint-*`** ou em **Run workflow** manual. Desenvolvimento em `feat/*` ou validação só local **não consome** minutos de Actions. Antes de merge em sprint, rodar `bash scripts/make.sh lint` e `bash scripts/make.sh test` na CPU-CASA.