# Terralens — escala e carga local

Documento do **PR-3** (REQ-25–26): segundo município na base, seletor no painel e prova de carga **reprodutível na CPU-CASA**, sem depender de CI remota.

**Estado:** S23 fechado na CPU-CASA (17/12): snapshot `2026-12-16`, DuckDB com **5107925 + 5107602**, k6 medido abaixo.

## Municípios na demo

| IBGE | Município | Perímetros WFS (snapshot) | Estado |
| --- | --- | ---: | --- |
| `5107925` | Sorriso / MT | 2.897 (snapshot) · 2.912 (WFS hits 16/12) | ingerido (`data/snapshots/2026-11-18/`) |
| `5107602` | Rondonópolis / MT | **2.939** perímetros no snapshot (WFS coleta 16/12; gate `hits` mediu **2.938** — ver tabela abaixo) | ingerido (`data/snapshots/2026-12-16/`) · MapBiomas municipal **27** alertas · **21** cruzados · **26** imóveis (acesso 16/12/2026; `mapbiomas_alerta_municipio_5107602.json`; conferir README §3) |

### Gate WFS medido em 2026-12-16 (CPU-CASA)

`GetFeature` `resultType=hits`, `sicar:sicar_imoveis_mt`, `cql_filter=cod_municipio_ibge='…'`, 1 req/s, User-Agent `inovacar/0.1`.

| Município | IBGE | numberMatched |
| --- | --- | ---: |
| Sorriso (ref.) | 5107925 | 2912 |
| Sinop | 5107909 | 2740 |
| Lucas do Rio Verde | 5105259 | 1601 |
| Tangará da Serra | 5107958 | 2547 |
| Nova Mutum | 5106224 | 2163 |
| Primavera do Leste | 5107040 | 1089 |
| **Rondonópolis** | **5107602** | **2938** |

**Escolha S23:** Rondonópolis (`5107602`) — único candidato medido com contagem **> 2.897** do snapshot Sorriso.

**Ingestão multi-município:** após `SNAP_ID=2026-11-18 … ingest`, usar `python -m carcore.cli ingest-adicional data/duckdb/carcore-2026-11-18.duckdb data/snapshots/<novo>/` (opcional `--mapbiomas` se existir `mapbiomas_alerta_municipio_<IBGE>.json`). Ver `docs/publicar.md` e `carcore/ingest/pipeline.py` (`ingerir_municipio_adicional`).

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

| Data | Host | DuckDB | IBGE | RPS alvo | Duração | p50 HTTP (ms) | p95 HTTP (ms) | Erro HTTP | Notas |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 2026-12-16 | CPU-CASA | `carcore-2026-11-18.duckdb` (2 mun) | 5107925 | 5 iter/s | 30 s | ~2120 | ~3240 | 0,00% | grafana/k6 Docker; ~9,1 req/s efetivos; 76 iter dropped (VU máx. 24) |
| 2026-12-16 | CPU-CASA | idem | 5107602 | 5 iter/s | 30 s | ~2110 | ~3570 | 0,00% | idem; latência agregada (resumo+consulta+triagem no mesmo iter) |

## Redução de carga no SICAR (declaração honesta)

- **Método:** consultas, painel e triagem leem apenas o `.duckdb` local; **não** há chamada ao SICAR em tempo de uso. O SICAR é acessado na **coleta** do snapshot (WFS municipal, ~1 req/s) e no WFS por código quando usado.
- **Números (Sorriso, 16/12, tamanho em disco):** `sorriso_imoveis.geojson` **3,8 MiB**; `sorriso_temas.csv` **2,5 MiB**; `sorriso_sobrep.csv` **0,45 MiB** (~**6,8 MiB** no total desses três). Uma `POST /v1/consultas` típica (limite 50) devolve JSON da ordem de **dezenas de KB** (não medido byte a byte nesta sessão).
- **Conta ilustrativa:** 20 consultas JSON ≈ **sub-MiB** na API vs **~7 MiB** só nesses arquivos do snapshot — **sem** equivaler a percentual oficial no servidor SICAR (não medimos tráfego lá).

Registar também: versão do Python, commit do repositório e se o mapa respondeu 200 ou 503 (esperado sem `spatial` no Windows).

## CI e créditos

O workflow `.github/workflows/ci.yml` só dispara em **push para branches `sprint-*`** ou em **Run workflow** manual. Desenvolvimento em `feat/*` ou validação só local **não consome** minutos de Actions. Antes de merge em sprint, rodar `bash scripts/make.sh lint` e `bash scripts/make.sh test` na CPU-CASA.