# Terralens

Terralens é o projeto do **Desafio 3** do InovaCAR Ciclo 1 (Edital Enap
299/2026): consulta em linguagem natural, triagem em lote e painel
municipal sobre dados do Cadastro Ambiental Rural.

Os dados são reais e públicos. Nada é simulado.

## Demo pública (InovaCAR)

| | |
| --- | --- |
| **URL** | https://147-15-35-197.sslip.io/terralens |
| **Município de demonstração** | Sorriso / MT (IBGE `5107925`) |
| **Registo deploy** | `docs/publicacoes.md` (baseline `6baae19`; republicações datadas no mesmo ficheiro) |
| **Vídeo** | Roteiro ≤ 3 min em `docs/demo-terralens.md` |

Telas: painel (`/terralens/`), consulta (`/terralens/consulta.html`),
triagem (`/terralens/triagem.html`). Modo público: sem Admin nem OpenAPI na
internet (`docs/decisao-publicacao-terralens.md`).

## Exemplos `curl` (API v1)

Substitua a base pela sua instância local (`http://127.0.0.1:8000`) se
estiver a desenvolver. Respostas reais do snapshot; não requerem login.

```bash
BASE="https://147-15-35-197.sslip.io"

# Modo público e teto de perguntas em NL
curl -sS "$BASE/v1/demo"

# Fontes ingeridas (versões, datas de coleta)
curl -sS "$BASE/v1/fontes"

# Painel municipal — resumo Sorriso
curl -sS "$BASE/v1/municipios/5107925/resumo"

# Consulta estruturada (não consome teto de /v1/perguntar)
curl -sS -X POST "$BASE/v1/consultas" \
  -H "Content-Type: application/json" \
  -d '{"cod_municipio_ibge":["5107925"],"condicao_grupo":"analisado_com_pendencias","limite":5}'

# Triagem em lote (fatos por imóvel, JSON)
curl -sS "$BASE/v1/triagem" | head -c 2000

# Triagem em CSV
curl -sS "$BASE/v1/triagem?formato=csv" -o triagem-sorriso.csv
```

`POST /v1/perguntar` traduz linguagem natural via Maritaca **`sabia-4`** e
**conta para o teto** na demo pública — use com moderação ou prefira
`/v1/consultas` na inscrição.

## Limites e custos (demo pública)

| Limite | Valor | Notas |
| --- | --- | --- |
| `POST /v1/perguntar` | **20** por instância (defeito, **modo público**) | Local sem `TERRALENS_MODO_PUBLICO` não aplica este teto; ajustável com `TERRALENS_PERGUNTAR_LIMITE`; esgotado → HTTP **429** |
| Consultas, painel, triagem, mapa | Sem teto de “perguntas” | Mesmo snapshot local |
| Mapa municipal / consulta | Amostra até **1000** imóveis por pedido | Truncagem honesta na UI |
| `POST /v1/triagem` (códigos CAR) | **1–500** códigos por pedido | Validação de formato |

**Custo de referência (NL):** medição em `docs/avaliacao-nl.md` —
**≈ R$ 0,0085** por pergunta com `sabia-4`; teto de 20 ≈ **R$ 0,17** por
ciclo de demo (`docs/decisao-publicacao-terralens.md`).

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

O motor de consulta da Terralens é `carcore.consulta` (`Filtro` fechado,
`montar_consulta` e `consultar`/`resumo_municipio` sobre o DuckDB, sem
HTTP). A ingestão aceita o snapshot MapBiomas Alerta congelado com
`--mapbiomas <pasta>` (ou `MAPBIOMAS_ID=2026-12-02` no `make.sh`/
`Makefile`), sem rede. Ver `docs/terralens-s06.md`.

## Como rodar a API

A API (`services/api`) expõe o motor por HTTP: `GET /v1/imoveis`,
`POST /v1/consultas`, `POST /v1/perguntar` (pergunta em português,
traduzida pela Maritaca AI — `sabia-4` — ou pelo Ollama local, à
escolha na área Administrativa; decisão W5 e adenda em
`docs/terralens-s06.md`), `POST /v1/mapa` (polígonos dos imóveis do
resultado, em GeoJSON, a partir da geometria local do snapshot —
`imovel.geom` via `spatial` ou, como recurso neste ambiente, o
GeoJSON do snapshot apontado por `TERRALENS_GEOJSON_PATH`; sem
nenhuma fonte responde `503` e a tabela continua utilizável),
`GET /v1/municipios/{ibge}/resumo`,
`GET /v1/triagem` (lote de fatos públicos por imóvel, sem score, a
partir de `imovel_fato`) e `POST /v1/triagem` (triagem de 1 a 500
códigos de CAR submetidos: cada código é conferido com o formato
oficial e devolvido como encontrado, sem fatos neste snapshot ou
inválido — nunca ignorado em silêncio),
`GET /v1/fontes`, `GET /v1/demo` (modo público e teto de perguntas) e
`GET/PUT /v1/admin/tradutor` (só em local — no modo público dá 404),
com JSON ou CSV (`"formato": "csv"`). Ela abre um ficheiro DuckDB já
ingerido **só em leitura**, apontado por `TERRALENS_DUCKDB_PATH`.

A chave da Maritaca: em local, na área Administrativa
(`/terralens/admin.html`) ou `TERRALENS_MARITACA_API_KEY`; no deploy
público, **só** por `TERRALENS_MARITACA_API_KEY` (o ficheiro
`terralens-segredos.json` é ignorado). Nunca é mostrada no browser
nem entra no repositório. No arranque a API lê `.env` na raiz do
repo se existir (sem sobrescrever o ambiente já definido). Modelo em
`.env.example`. Demo pública:

    $env:TERRALENS_DUCKDB_PATH="caminho\para\terralens.duckdb"
    $env:TERRALENS_MODO_PUBLICO="1"
    $env:TERRALENS_MARITACA_API_KEY="…"
    # opcional: $env:TERRALENS_PERGUNTAR_LIMITE="20"
    $env:PYTHONPATH="packages\carcore;services\api"
    python -m uvicorn app.main:create_app --factory --app-dir services/api

Com `TERRALENS_MODO_PUBLICO=1`, Admin fica fora do ar, `/docs` e
OpenAPI desligam-se, e `POST /v1/perguntar` tem teto de **20 chamadas por
instância** (defeito; ajustável). Em desenvolvimento local, sem modo
público, esse limite não se aplica. Filtros, painel e triagem não contam. Ver
`docs/decisao-publicacao-terralens.md`. Deploy na VM (Caddy, systemd,
re-ingestão MapBiomas pós-T-12): `docs/publicar.md`.

A própria API serve a tela na mesma origem: painel em `/terralens/`,
consulta em `/terralens/consulta.html`, triagem em
`/terralens/triagem.html`; Admin só em local. Ver
`docs/tela-terralens.md`.

Testes da API (contra os snapshots reais, sem rede):

    $env:PYTHONPATH="packages\carcore;services\api"
    python -m pytest services/api/tests -q
    python -m ruff check services/api

## Licença e fontes

Código: Apache License 2.0 ([LICENSE](LICENSE)). Dados e atribuições
(MapBiomas **CC BY 4.0**, CAR, INPE, IBAMA, etc.):
[docs/licencas-fontes.md](docs/licencas-fontes.md). Roadmap pós-inscrição:
[docs/pos-inscricao.md](docs/pos-inscricao.md). **9º Prêmio MapBiomas**
(31/01/2027): [docs/premio-mapbiomas.md](docs/premio-mapbiomas.md).
