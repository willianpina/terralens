# Publicar a Terralens (demo Desafio 3)

Guia para o mantenedor reproduzir o deploy **sem segredos no repositório**.
Alinha-se a `docs/decisao-publicacao-terralens.md` e às três superfícies do
InovaCAR: painel (**d3-3**), consulta (**d3-1**) e triagem (**d3-2**).

Artefatos modelo (copiar para o host e editar lá):

| Ficheiro no repo | Uso no servidor |
| --- | --- |
| `docs/templates/terralens-api.service.example` | `/etc/systemd/system/terralens-api.service` |
| `docs/templates/Caddyfile.example` | bloco do site no Caddy (TLS na borda) |
| `.env.example` | base para `/etc/terralens/terralens.env` (**não** commitar o `.env` preenchido) |

## 1. Pré-requisitos no host

- Python **3.12** e venv em `/opt/terralens/.venv` (ou caminho equivalente).
- Repositório clonado; snapshots em `data/snapshots/` **verificados** (`bash scripts/make.sh snapshot-verificar`).
- Saída de ingestão em `data/duckdb/` (ficheiro `carcore-<SNAPSHOT_ID>.duckdb`).
- Git Bash ou ambiente onde `bash scripts/make.sh` funciona para ingestão.

## 2. Re-ingestão DuckDB obrigatória (pós-T-12 / MapBiomas R13)

Depois de actualizar o código que materializa `imovel_fato` com
`alertas_mapbiomas_validados` (épico fechamento D03), **é obrigatório**
re-ingerir o DuckDB com o snapshot MapBiomas congelado antes de validar
a triagem na URL pública. Sem este passo a demo continua sem coluna **T-12**
no lote ao vivo.

Na raiz do repo:

```bash
SNAP_ID=2026-11-18 MAPBIOMAS_ID=2026-12-02 bash scripts/make.sh ingest
```

Isto corresponde a:

```bash
python -m carcore.cli ingest data/snapshots/2026-11-18 \
  --saida data/duckdb \
  --mapbiomas data/snapshots/2026-12-02
```

(a partir de `packages/carcore`, com `PYTHONPATH` adequado).

**Segundo município (S23):** após a ingestão de Sorriso, acrescente outro snapshot
sem apagar o banco:

```bash
python -m carcore.cli ingest-adicional \
  data/duckdb/carcore-2026-11-18.duckdb \
  data/snapshots/<snapshot-municipio-2> \
  --mapbiomas data/snapshots/2026-12-02
```

(só carrega MapBiomas se existir `mapbiomas_alerta_municipio_<IBGE>.json` no snapshot MapBiomas).

**Verificação local mínima** (antes de apontar o serviço):

```bash
export TERRALENS_DUCKDB_PATH="$PWD/data/duckdb/carcore-2026-11-18.duckdb"
export PYTHONPATH="packages/carcore:services/api"
python -c "import duckdb; c=duckdb.connect('$TERRALENS_DUCKDB_PATH', read_only=True); print(c.execute(\"SELECT COUNT(*) FROM imovel_fato WHERE tipo_fato='alertas_mapbiomas_validados'\").fetchone())"
```

O contador deve ser **> 0** quando o snapshot municipal incluir imóveis com
cobertura MapBiomas. Na triagem (`/terralens/triagem.html`), a coluna
**[MB]** / `alertas_mapbiomas_validados` deve deixar de estar vazia para o
lote de demonstração.

### Caminho recomendado para a VM Oracle (CPU-CASA → cópia)

Quando a ingestão espacial é pesada ou o disco da VM é justo, **gerar o
`.duckdb` completo na CPU-CASA** (agregados d3-3, segundo município, T-12) e
**só transferir o ficheiro** para o path de `TERRALENS_DUCKDB_PATH` na VM —
sem repetir `make ingest` no host. Antes do `scp`/`rsync`, medir espaço livre
via SSH (`df -h`, tamanho do banco actual). Parar `terralens-api`, fazer backup
do `.duckdb` anterior, substituir o ficheiro, `git pull` no código da API e
`systemctl restart`. Ordem detalhada: `docs/checklist-fechamento-d03.md` §5.

## 3. Variáveis de ambiente (host público)

Definir **só no host** (ficheiro `EnvironmentFile` ou secret do orchestrator).
Nunca commitar valores reais.

| Variável | Obrigatória (público) | Notas |
| --- | --- | --- |
| `TERRALENS_DUCKDB_PATH` | Sim | Caminho absoluto do `.duckdb` só-leitura |
| `TERRALENS_MODO_PUBLICO` | Sim | `1` — Admin e OpenAPI ficam 404 |
| `TERRALENS_MARITACA_API_KEY` | Sim (se tradutor Maritaca) | Secret; não usar `terralens-segredos.json` no host |
| `TERRALENS_PERGUNTAR_LIMITE` | Não | Sem variável, o código usa **100** no modo público; na **demonstração em produção** defina **`TERRALENS_PERGUNTAR_LIMITE=20`** no `EnvironmentFile` do host (espelhado em `GET /v1/demo` → `"limite": 20`) |
| `TERRALENS_GEOJSON_PATH` | Não | Recurso local se `spatial` não ler geometria no host |

Ver `.env.example` e `docs/decisao-publicacao-terralens.md`.

## 4. Arrancar a API com systemd

1. Ajustar paths em `docs/templates/terralens-api.service.example` se o clone
   não estiver em `/opt/terralens`.
2. Instalar a unidade e o ficheiro de ambiente (comentários no topo do
   template `.service`).
3. `sudo systemctl enable --now terralens-api`
4. Confirmar: `curl -sS http://127.0.0.1:8000/v1/demo`

## 5. TLS com Caddy

1. Copiar `docs/templates/Caddyfile.example` para a configuração do Caddy.
2. Substituir `demo.example.org` pelo FQDN ou nome sslip.io da VM.
3. Recarregar o Caddy; o tráfego HTTPS termina no proxy e segue para
   `127.0.0.1:8000`.

A API serve `/terralens/`, `/terralens/consulta.html`, `/terralens/triagem.html`
e `/v1/*` na mesma origem.

## 6. Smoke checklist (antes de divulgar a URL)

Executar contra a URL pública **depois** da re-ingestão do §2:

| Verificação | Esperado |
| --- | --- |
| `GET /v1/demo` | `"modo_publico": true` |
| `GET /terralens/admin.html` | **404** |
| `GET /v1/admin/tradutor` | **404** |
| `GET /terralens/` | 200, painel carrega |
| `GET /terralens/triagem.html` | 200, coluna MapBiomas visível quando o lote tem T-12 |
| `GET /docs` ou `/openapi.json` | **404** no modo público |
| TLS | Só HTTPS na borda (sem API exposta em HTTP aberto) |

Testes de acessibilidade (Desafio 3): ver `docs/acessibilidade.md`
(`npm run test:reflow` e `npm run test:axe` em `services/api/e2e/`).

## 7. O que não vai neste deploy

- Área Administrativa na internet (sem login por desenho).
- Gov.br (pós-inscrição / Fase 2).
- Ficheiros `.env`, chaves Maritaca ou `terralens-segredos.json` no git.

## 8. Republicação após novo commit

1. `git pull` no host.
2. Se mudou ingestão ou snapshots: repetir §2 na CPU-CASA **ou** copiar o
   `.duckdb` já gerado (§2, caminho recomendado para a VM).
3. `sudo systemctl restart terralens-api`.
4. Repetir smoke do §6.

## Referências

- `docs/publicacoes.md` — URL, commit e validade TLS da demo em produção
- `docs/decisao-publicacao-terralens.md` — contrato modo público
- `docs/tela-terralens.md` — superfícies Desafio 3
- `docs/terralens-s06.md` — motor, R13 e triagem
