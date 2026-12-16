<div align="center">

# Terralens

**Pergunte ao território. Triagem pública do Cadastro Ambiental Rural (CAR) com alertas de desmatamento validados.**

Consulta em linguagem natural, triagem em lote e painel municipal, construídos sobre dados reais e públicos, com rastreabilidade de cada fato até a fonte.

[![Licença: Apache-2.0](https://img.shields.io/badge/c%C3%B3digo-Apache--2.0-blue.svg)](LICENSE)
[![Dados: MapBiomas Alerta CC BY 4.0](https://img.shields.io/badge/MapBiomas%20Alerta-CC%20BY%204.0-2e7d32.svg)](docs/licencas-fontes.md)
[![Dados reais e públicos](https://img.shields.io/badge/dados-reais%20e%20p%C3%BAblicos-0a6b80.svg)](docs/licencas-fontes.md)
[![Acessibilidade: WCAG 2.2 AA](https://img.shields.io/badge/acessibilidade-WCAG%202.2%20AA-6a1b9a.svg)](docs/acessibilidade.md)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776ab.svg)](packages/carcore/pyproject.toml)

### Projeto candidato a

**InovaCAR Ciclo 1 — Desafio 03** (Edital Enap 299/2026)
&nbsp;&nbsp;·&nbsp;&nbsp;
**9ª Edição do Prêmio MapBiomas** — Destaque Aplicações em Políticas Públicas (concorre também à Categoria Geral)

### Demonstração ao vivo (dados reais de Sorriso/MT)

[**Painel municipal**](https://147-15-35-197.sslip.io/terralens/) ·
[**Consulta inteligente**](https://147-15-35-197.sslip.io/terralens/consulta.html) ·
[**Triagem em lote**](https://147-15-35-197.sslip.io/terralens/triagem.html) ·
[**Acessibilidade**](https://147-15-35-197.sslip.io/terralens/acessibilidade.html)

</div>

---

## Sumário

1. [O problema e o que o Terralens resolve](#1-o-problema-e-o-que-o-terralens-resolve)
2. [Vitrine visual](#2-vitrine-visual)
3. [Números verificados em Sorriso/MT](#3-números-verificados-em-sorrisomt)
4. [Complementa a Consulta Pública do CAR](#4-complementa-a-consulta-pública-do-car)
5. [Arquitetura e rigor metodológico (Regra R13)](#5-arquitetura-e-rigor-metodológico-regra-r13)
6. [Governança, segurança e LGPD](#6-governança-segurança-e-lgpd)
7. [Reproduzir localmente](#7-reproduzir-localmente)
8. [Exemplos com curl (API v1)](#8-exemplos-com-curl-api-v1)
9. [Documentação](#9-documentação)
10. [Licenças e como citar](#10-licenças-e-como-citar)

---

## 1. O problema e o que o Terralens resolve

O Cadastro Ambiental Rural reúne milhões de perímetros declarados pelos próprios
proprietários. Já o desmatamento é medido por outras fontes, como o
**MapBiomas Alerta**, o PRODES e o DETER do INPE e os termos de embargo do IBAMA.
Quem trabalha com crédito rural, fiscalização, regularização ou pesquisa precisa
juntar tudo isso manualmente (shapefile aqui, alerta ali, cruzamento no QGIS),
sem saber ao certo de onde veio cada número.

O **Terralens** faz essa ponte de forma **auditável**:

- **Consulta em linguagem natural:** a pergunta vira um filtro fechado e
  explicado, nunca uma consulta SQL livre. A tela mostra como a resposta foi obtida.
- **Triagem em lote:** o usuário cola até 500 códigos de CAR e recebe, imóvel a
  imóvel, os fatos públicos com fonte e data, em tela, CSV ou JSON. Código inválido
  ou sem fatos nunca é ignorado em silêncio.
- **Painel municipal:** condição dos perímetros, coincidências com outros cadastros,
  alertas do MapBiomas Alerta e mudanças de condição ao longo do ano.
- **Alertas validados do MapBiomas Alerta cruzados com o CAR** (Regra R13), com
  contagem por alerta único e salvaguarda quando a área do imóvel diverge entre bases.

> **Aviso importante.** O Terralens é uma **leitura das bases públicas**. Não é
> parecer, certidão nem decisão do órgão ambiental. Não calcula score de
> conformidade: apresenta fatos com origem explícita e exige revisão humana.
> Fato ausente aparece como "não informado" e nunca significa ausência de problema.

---

## 2. Vitrine visual

Capturas reais da demonstração pública (município de Sorriso/MT).

### Painel municipal

![Painel municipal do Terralens com perímetros do CAR, coincidências, alertas do MapBiomas Alerta e mudanças de condição em 2026](docs/imagens/painel-municipal.png)

*Painel municipal: 2.897 perímetros, condição no cadastro, coincidências com outras bases, bloco do MapBiomas Alerta e série mensal de mudanças de condição.*

### Triagem em lote com a coluna MapBiomas

![Triagem em lote do Terralens com o lote de leitura pública e a rastreabilidade do imóvel destacado, incluindo 9 alertas validados do MapBiomas Alerta](docs/imagens/triagem-mapbiomas.png)

*Triagem em lote: cada fato traz fonte e data. O imóvel destacado mostra 9 alertas validados do MapBiomas Alerta, sem somar com PRODES nem DETER.*

### Consulta inteligente com filtros

![Consulta inteligente do Terralens com filtros estruturados, mapa do resultado, perfil dos imóveis e tabela com exportação em CSV e JSON](docs/imagens/consulta-filtros.png)

*Consulta inteligente: pergunta em português ou filtros estruturados, mapa do recorte, perfil dos imóveis, explicação de como a resposta foi obtida e download em CSV ou JSON.*

---

## 3. Números verificados em Sorriso/MT

Município de demonstração: **Sorriso/MT (IBGE `5107925`)**. Todos os valores vêm dos
snapshots versionados neste repositório e da demonstração ao vivo.

| Indicador | Valor | Fonte e data |
| --- | ---: | --- |
| Imóveis (perímetros) do CAR no município | **2.897** | WFS do SICAR, 18/11/2026 |
| Alertas publicados do MapBiomas Alerta no município | **80** | MapBiomas Alerta, 02/12/2026 |
| Cruzamentos alerta × imóvel | **69** | Regra R13, 02/12/2026 |
| Imóveis com alerta validado desde 2019 | **63** | Regra R13, 02/12/2026 |
| Imóveis com alerta detectado desde 01/01/2024 | **11** | Regra R13, corte de 01/01/2024 |
| Triagem ao vivo (T-12), imóvel `BAFA0A74…` | **9** alertas | Coluna `alertas_mapbiomas_validados` |
| Triagem ao vivo (T-12), imóvel `15CB2D5A…` | **3** alertas | Coluna `alertas_mapbiomas_validados` |
| Triagem ao vivo (T-12), demais 5 imóveis do lote | **0** alertas | Coluna `alertas_mapbiomas_validados` |
| Custo médio por pergunta em linguagem natural | **≈ R$ 0,0085** | Modelo `sabia-4`, medição em [docs/avaliacao-nl.md](docs/avaliacao-nl.md) |

A diferença entre os 80 alertas do município e os 69 cruzamentos é esperada:
a Regra R13 só conta alertas que de fato coincidem com um imóvel do cadastro e
conta cada `alertCode` uma única vez. Detalhes em [docs/regra-r13.md](docs/regra-r13.md).

---

## 4. Complementa a Consulta Pública do CAR

A [Consulta Pública do CAR](https://consulta.car.gov.br/) é o portal oficial de
transparência sobre o que foi **declarado dentro do SICAR**. O Terralens não
a substitui: usa dados públicos do cadastro e acrescenta o cruzamento com fontes
independentes de desmatamento, em formato pronto para triagem.

| Necessidade | Consulta Pública do CAR (portal oficial) | Terralens (este projeto) |
| --- | --- | --- |
| Ver o que foi declarado no cadastro | Sim: mapa, totais e demonstrativo por imóvel | Usa os mesmos dados públicos como base |
| Cruzar com o **MapBiomas Alerta** validado | Fora do escopo do portal | **Sim**, Regra R13 com contagem por `alertCode` único |
| Fila de triagem em **lote**, com CSV | Fora do escopo do portal | **Sim**: até 500 códigos por pedido, fatos por imóvel, CSV e JSON |
| Salvaguarda de divergência de área entre bases | Fora do escopo do portal | **Sim**: `indicio_outra_versao_car` quando a diferença passa de 1% |
| Pergunta em linguagem natural, com explicação auditável | Fora do escopo do portal | **Sim**: a pergunta vira um filtro fechado e a tela mostra como foi obtida |
| Rastreabilidade de cada fato (fonte, data, licença) | Não é o foco do portal | **Sim**: fonte e data em cada fato; citação CC BY 4.0 do MapBiomas |

---

## 5. Arquitetura e rigor metodológico (Regra R13)

~~~text
  Fontes públicas (snapshots congelados, com SHA256)
  ┌──────────────┬──────────────┬─────────────┬───────────────┬────────────────────┐
  │ SICAR (WFS)  │ Dataprev     │ INPE        │ IBAMA         │ MapBiomas Alerta   │
  │ perímetros   │ temas e      │ PRODES e    │ termos de     │ alertas validados  │
  │ do CAR       │ sobreposição │ DETER       │ embargo       │ (CC BY 4.0)        │
  └──────┬───────┴──────┬───────┴──────┬──────┴───────┬───────┴─────────┬──────────┘
         └──────────────┴──────────────┼──────────────┴─────────────────┘
                                       ▼
                  packages/carcore  ·  ingestão  ·  regras R3 a R13
                                       ▼
                        DuckDB (somente leitura na API)
                          imovel · imovel_fato · alertas
                                       ▼
                 carcore.consulta  ·  Filtro fechado (sem SQL livre)
                                       ▼
        services/api (FastAPI)  ·  /v1/*  ·  telas em /terralens/
             ▲
             └── pergunta em português ──► tradutor (Maritaca sabia-4) ──► Filtro
                 (só o texto da pergunta sai do servidor; a chave fica em variável de ambiente)
~~~

### Regra R13 em resumo

A Regra R13 define como o Terralens usa o MapBiomas Alerta, e os itens abaixo têm testes automatizados:

- **Só alertas publicados** (`statusName = "published"`).
- **Contagem por `alertCode` único.** Nos totais, cada alerta conta uma vez sobre a união dos imóveis.
- **Nunca somar nem deduplicar contra PRODES e DETER.** São fontes distintas e a tela não as mistura.
- **Data de corte** de 01/01/2024, aplicada sobre `detectedAt`.
- **Salvaguarda de área:** se a área do imóvel no MapBiomas diferir mais de **1%** da área do WFS do SICAR, a tela mostra o indício de outra versão do CAR.
- **Linguagem honesta:** sem alerta, a frase é "nenhum alerta validado do MapBiomas Alerta para este CAR até dd/mm/aaaa", nunca "sem desmatamento". Imóvel fora da cobertura aparece como "não consultado".
- **Citação em todo resultado:** "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026".

Texto completo da regra, com os casos de teste: [docs/regra-r13.md](docs/regra-r13.md).

---

## 6. Governança, segurança e LGPD

| Tema | Como o Terralens trata |
| --- | --- |
| **Modo público** | Com `TERRALENS_MODO_PUBLICO=1`, a área Administrativa e `/v1/admin/*` respondem **404**; `/docs`, `/redoc` e `/openapi.json` dinâmicos ficam desligados. A documentação de **leitura** fica em [`/terralens/api/`](services/api/app/static/api/index.html) (Redoc + `openapi-leitura.json`, sem rotas admin). |
| **Segredos** | A chave da Maritaca existe **só** na variável `TERRALENS_MARITACA_API_KEY` do servidor. Nunca aparece no navegador nem no repositório. |
| **Custo controlado** | Teto de **100 perguntas** em linguagem natural na demonstração pública (`TERRALENS_PERGUNTAR_LIMITE`). Consultas estruturadas, painel e triagem não contam. Esgotado, a API responde HTTP 429. |
| **Dados congelados e verificáveis** | Snapshots em `data/snapshots/` com `SHA256SUMS` conferidos por `scripts/verificar_snapshot.sh`. |
| **LGPD** | Só dados públicos agregados por imóvel. Testes automatizados varrem o esquema e os arquivos versionados à procura de dados pessoais (CPF, termos de embargo brutos). Ver `packages/carcore/tests/test_lgpd_*.py`. |
| **Sem parecer** | Sem score de conformidade e sem lista de inadimplentes: o lote da demonstração é uma seleção editorial de imóveis reais. |
| **Acessibilidade** | Telas públicas conformes à WCAG 2.2 nível AA, com testes automatizados (axe e reflow). Ver [docs/acessibilidade.md](docs/acessibilidade.md). |
| **Decisão de publicação** | [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) |

---

## 7. Reproduzir localmente

Pré-requisito: **Python 3.12**. Os comandos abaixo, executados a partir da raiz
do repositório, repetem o que o CI do projeto faz.

### PowerShell (Windows)

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install --require-hashes -r packages/carcore/requirements.lock.txt
pip install --require-hashes -r packages/carcore/requirements-dev.lock.txt
pip install --no-deps -e packages/carcore
pip install --require-hashes -r services/api/requirements.lock.txt
python -c "from carcore.db import install_spatial; install_spatial()"

# Lint e testes
python -m ruff check packages/carcore/carcore packages/carcore/tests services/api/app services/api/tests
python -m pytest packages/carcore -q
$env:PYTHONPATH = "packages\carcore;services\api"
python -m pytest services/api/tests -q

# Verificar os snapshots e ingerir o DuckDB (com o MapBiomas Alerta congelado)
bash scripts/make.sh snapshot-verificar
$env:SNAP_ID = "2026-11-18"; $env:MAPBIOMAS_ID = "2026-12-02"
bash scripts/make.sh ingest

# Subir a API e as telas em http://127.0.0.1:8000/terralens/
$env:TERRALENS_DUCKDB_PATH = "$PWD\data\duckdb\carcore-2026-11-18.duckdb"
python -m uvicorn app.main:create_app --factory --app-dir services/api
~~~

No Windows sem GNU make, `bash scripts/make.sh <alvo>` (Git Bash) substitui o `make`.
Alvos: `snapshot-verificar`, `ingest`, `textos`, `test`, `lint`.

### Bash (Linux e macOS)

~~~bash
python3.12 -m venv .venv && source .venv/bin/activate

pip install --require-hashes -r packages/carcore/requirements.lock.txt
pip install --require-hashes -r packages/carcore/requirements-dev.lock.txt
pip install --no-deps -e packages/carcore
pip install --require-hashes -r services/api/requirements.lock.txt
python -c "from carcore.db import install_spatial; install_spatial()"

export PYTHONPATH="packages/carcore:services/api"
python -m pytest packages/carcore -q
python -m pytest services/api/tests -q

bash scripts/make.sh snapshot-verificar
SNAP_ID=2026-11-18 MAPBIOMAS_ID=2026-12-02 bash scripts/make.sh ingest

export TERRALENS_DUCKDB_PATH="$PWD/data/duckdb/carcore-2026-11-18.duckdb"
python -m uvicorn app.main:create_app --factory --app-dir services/api
~~~

Para a demonstração pública (modo público, tradutor Maritaca e teto de perguntas),
copie `.env.example` para `.env` (ignorado pelo git) e siga [docs/publicar.md](docs/publicar.md).
Pergunta em linguagem natural exige a chave da Maritaca em `TERRALENS_MARITACA_API_KEY`; consultas
estruturadas, painel e triagem funcionam sem ela.

---

## 8. Exemplos com curl (API v1)

Sem login. Para uma instância local, troque a base por `http://127.0.0.1:8000`.

~~~bash
BASE="https://147-15-35-197.sslip.io"

# Modo público e teto de perguntas em linguagem natural
curl -sS "$BASE/v1/demo"

# Fontes ingeridas (versões e datas de coleta)
curl -sS "$BASE/v1/fontes"

# Painel municipal: resumo de Sorriso/MT
curl -sS "$BASE/v1/municipios/5107925/resumo"

# Consulta estruturada (não consome o teto de perguntas)
curl -sS -X POST "$BASE/v1/consultas" \
  -H "Content-Type: application/json" \
  -d '{"cod_municipio_ibge":["5107925"],"condicao_grupo":"analisado_com_pendencias","limite":5}'

# Imóveis com alerta validado do MapBiomas desde 01/01/2024 (11 em Sorriso)
curl -sS -X POST "$BASE/v1/consultas" \
  -H "Content-Type: application/json" \
  -d '{"cod_municipio_ibge":["5107925"],"tem_alerta_mapbiomas_desde":"2024-01-01","limite":20}'

# Alertas do MapBiomas de um imóvel (rastreabilidade por alertCode)
curl -sS "$BASE/v1/imoveis/MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873/alertas-mapbiomas"

# Triagem em lote: JSON e CSV (coluna alertas_mapbiomas_validados)
curl -sS "$BASE/v1/triagem" | head -c 2000
curl -sS "$BASE/v1/triagem?formato=csv" -o triagem-sorriso.csv
~~~

`POST /v1/perguntar` traduz a pergunta em português pela Maritaca (**`sabia-4`**) e
**conta para o teto de perguntas** na demonstração pública (`TERRALENS_PERGUNTAR_LIMITE`, padrão 100). Prefira
`/v1/consultas` para testes repetidos. Custo de referência:
**≈ R$ 0,0085 por pergunta** (teto de 100 ≈ R$ 0,85 se todas usarem Maritaca).

### Reproduzir sem nenhum serviço pago

Painel, `POST /v1/consultas`, triagem e mapa **não exigem** modelo de linguagem nem chave paga. Para a pergunta em português:

1. Instale [Ollama](https://ollama.com/) e `ollama pull qwen2.5:14b` (ou o modelo em `TERRALENS_OLLAMA_MODELO`).
2. Defina `TERRALENS_TRADUTOR=ollama` e, se necessário, `TERRALENS_OLLAMA_URL=http://127.0.0.1:11434`.
3. A **Maritaca** (`sabia-4`) permanece fornecedor **opcional** via `TERRALENS_TRADUTOR=maritaca` + `TERRALENS_MARITACA_API_KEY` — a demo pública continua com o padrão definido pelo mantenedor (`docs/decisao-publicacao-terralens.md`).

Medição das 30 perguntas: `python services/api/avaliacao/medir.py` (Ollama) ou `--maritaca` (chave local).

| Limite | Valor |
| --- | --- |
| `POST /v1/perguntar` (modo público) | 20 por instância; HTTP 429 ao esgotar |
| Mapa municipal e consulta | Amostra de até 1.000 imóveis por pedido, com aviso na tela |
| `POST /v1/triagem` (códigos CAR) | De 1 a 500 códigos por pedido |

---

## 9. Documentação

| Documento | Para quê |
| --- | --- |
| [docs/regra-r13.md](docs/regra-r13.md) | Regra R13 do MapBiomas Alerta e a cláusula de área de 1% |
| [docs/mapbiomas-alerta-api.md](docs/mapbiomas-alerta-api.md) | Como os dados do MapBiomas Alerta foram obtidos |
| [docs/licencas-fontes.md](docs/licencas-fontes.md) | Licenças, citações e atribuições de cada fonte |
| [docs/tela-terralens.md](docs/tela-terralens.md) | Telas: painel, consulta e triagem |
| [docs/terralens-s06.md](docs/terralens-s06.md) | Motor de consulta, API e decisões técnicas |
| [docs/avaliacao-nl.md](docs/avaliacao-nl.md) | Avaliação da consulta em linguagem natural (acerto, tempo e custo) |
| [docs/acessibilidade.md](docs/acessibilidade.md) | Conformidade WCAG 2.2 AA e testes |
| [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) | Contrato do modo público |
| [docs/publicar.md](docs/publicar.md) | Deploy, re-ingestão e checklist de fumaça |
| [docs/publicacoes.md](docs/publicacoes.md) | Registro datado das publicações da demonstração |
| [docs/demo-terralens.md](docs/demo-terralens.md) | Roteiro de demonstração de até 3 minutos |
| [docs/premio-mapbiomas.md](docs/premio-mapbiomas.md) | Checklist do 9º Prêmio MapBiomas |
| [docs/pos-inscricao.md](docs/pos-inscricao.md) | Roadmap pós-inscrição |
| [CARCORE_ORIGEM.md](CARCORE_ORIGEM.md) | Origem do núcleo `packages/carcore` |
| [packages/carcore/README.md](packages/carcore/README.md) | Núcleo de ingestão, regras e snapshots |

Modelos de deploy (Caddy e systemd) estão em `docs/templates/`.

---

## 10. Licenças e como citar

- **Código:** [Apache License 2.0](LICENSE).
- **Dados do MapBiomas Alerta:** [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.pt-br). A atribuição é obrigatória:

  > MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de Desmatamento com Imagens de Alta Resolução: acessado em 2026-12-02 através do link: https://plataforma.alerta.mapbiomas.org/api/v2/graphql

- **Demais fontes** (SICAR/SFB, Dataprev, INPE e IBAMA) e suas atribuições: [docs/licencas-fontes.md](docs/licencas-fontes.md).

O núcleo `packages/carcore` foi trazido do repositório `willianpina/prumo-rural` no commit
`97b4b5139a9bfa8f070ee0983858d25bf7082284` ([CARCORE_ORIGEM.md](CARCORE_ORIGEM.md)).

<div align="center">

<sub>Terralens · dados públicos, regras explícitas, fatos com fonte · leitura das bases públicas, não é parecer do órgão ambiental.</sub>

</div>
