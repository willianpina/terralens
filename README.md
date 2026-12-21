<div align="center">

# Terralens

**Inteligência territorial auditável sobre o Cadastro Ambiental Rural (CAR) e o MapBiomas Alerta.**

Consulta em linguagem natural, triagem em lote e painel municipal sobre dados reais e públicos,
com rastreabilidade de cada fato até a fonte, a data e a licença.

[![Código: Apache-2.0](https://img.shields.io/badge/c%C3%B3digo-Apache--2.0-0F172A?style=flat-square)](LICENSE)
[![Dados: MapBiomas Alerta CC BY 4.0](https://img.shields.io/badge/MapBiomas%20Alerta-CC%20BY%204.0-059669?style=flat-square)](docs/licencas-fontes.md)
[![Dados reais e públicos](https://img.shields.io/badge/dados-reais%20e%20p%C3%BAblicos-1E293B?style=flat-square)](docs/licencas-fontes.md)
[![Tradutor aberto: Ollama qwen2.5:14b](https://img.shields.io/badge/tradutor%20aberto-Ollama%20%2B%20qwen2.5%3A14b-0284C7?style=flat-square)](#8-exemplos-com-curl-api-v1)
[![Acessibilidade: WCAG 2.2 AA](https://img.shields.io/badge/acessibilidade-WCAG%202.2%20AA-1E293B?style=flat-square)](docs/acessibilidade.md)
[![Python 3.12](https://img.shields.io/badge/python-3.12-0F172A?style=flat-square)](packages/carcore/pyproject.toml)

### Enquadramento

**InovaCAR Ciclo 1 — Desafio 03** (Edital Enap 299/2026)
&nbsp;&nbsp;·&nbsp;&nbsp;
**9º Prêmio MapBiomas** — Destaque Aplicações em Políticas Públicas e Categoria Geral

### Demonstração ao vivo (Sorriso/MT e Rondonópolis/MT)

[**Painel municipal**](https://147-15-35-197.sslip.io/terralens/) ·
[**Consulta inteligente**](https://147-15-35-197.sslip.io/terralens/consulta.html) ·
[**Triagem em lote**](https://147-15-35-197.sslip.io/terralens/triagem.html) ·
[**Acessibilidade**](https://147-15-35-197.sslip.io/terralens/acessibilidade.html)

Sem login · dados públicos reais · modo público (`GET /v1/demo` → `modo_publico: true`) · tema escuro padrão com alternância para tema claro

</div>

---

## Sumário

1. [O problema e o que o Terralens resolve](#1-o-problema-e-o-que-o-terralens-resolve)
2. [Vitrine visual](#2-vitrine-visual)
3. [Indicadores verificados: Sorriso/MT × Rondonópolis/MT](#3-indicadores-verificados-sorrisomt--rondonópolismt)
4. [Complementa a Consulta Pública do CAR](#4-complementa-a-consulta-pública-do-car)
5. [Arquitetura aberta e rigor metodológico (Regra R13)](#5-arquitetura-aberta-e-rigor-metodológico-regra-r13)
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

O **Terralens** faz essa ponte de forma **auditável**, hoje em dois municípios de Mato Grosso:
**Sorriso/MT** (IBGE `5107925`) e **Rondonópolis/MT** (IBGE `5107602`):

- **Consulta em linguagem natural:** a pergunta vira um filtro fechado e
  explicado, nunca uma consulta SQL livre. A tela mostra como a resposta foi obtida.
  O recorte sai pelo botão **Exportar dados**.
- **Triagem em lote:** o usuário cola até 500 códigos de CAR e recebe, imóvel a
  imóvel, os fatos públicos com fonte e data, em tela ou pelo botão **Exportar dados**.
  Código inválido ou sem fatos nunca é ignorado em silêncio.
- **Painel municipal:** seletor de município, condição dos perímetros, coincidências com outros cadastros,
  alertas do MapBiomas Alerta, IBAMA, PRODES, DETER e mudanças de condição ao longo do ano.
  Esta tela não exporta arquivo.
- **Alertas validados do MapBiomas Alerta cruzados com o CAR** (Regra R13), com
  contagem por alerta único e salvaguarda quando a área do imóvel diverge entre bases.

> **Aviso importante.** O Terralens é uma **leitura das bases públicas**. Não é
> parecer, certidão nem decisão do órgão ambiental. Não calcula score de
> conformidade: apresenta fatos com origem explícita e exige revisão humana.
> Fato ausente aparece como "não informado" e nunca significa ausência de problema.

---

## 2. Vitrine visual

Capturas reais da demonstração pública em produção (tema escuro, o padrão das telas).

### Painel municipal

![Painel municipal de Sorriso/MT no Terralens, tema escuro, com perímetros do CAR, condição, coincidências, MapBiomas Alerta, IBAMA, DETER, PRODES, mapa e série mensal de 2026](docs/imagens/painel-municipal.png)

*Painel municipal de Sorriso/MT: 2.897 perímetros, KPIs do topo (incluindo Com pendências · 2026), distribuição da condição dos perímetros com indicação da maior fatia, coincidências com outras bases, bloco do MapBiomas Alerta (80 alertas no município, 69 cruzados com imóveis, 63 imóveis com alerta) e chips de Fonte para IBAMA, DETER e PRODES. O seletor no topo alterna para Rondonópolis/MT.*

### Triagem em lote com a coluna MapBiomas

![Triagem em lote do Terralens, tema escuro, com o lote de leitura pública, o botão Exportar dados e a rastreabilidade do imóvel destacado, incluindo 9 alertas validados do MapBiomas Alerta](docs/imagens/triagem-mapbiomas.png)

*Triagem em lote: o lote de leitura pública reúne 5.836 imóveis reais dos dois municípios. Cada fato traz fonte e data. O imóvel destacado (`MT-5107925-BAFA0A74…`) mostra 9 alertas validados do MapBiomas Alerta, sem somar com PRODES nem DETER. O botão **Exportar dados** abre o modal de arquivo.*

### Consulta inteligente com filtros

![Consulta inteligente do Terralens, tema escuro, com filtros estruturados, mapa do resultado, perfil dos imóveis e o 4º KPI de 63 imóveis com alerta MapBiomas válido](docs/imagens/consulta-filtros.png)

*Consulta inteligente: pergunta em português ou filtros estruturados (aqui, Sorriso/MT: 2.897 imóveis no resultado, 1.089.489,87 ha de área declarada somada, 2.119 até 4 módulos fiscais e 63 imóveis com alerta válido do MapBiomas — a nota do 4º KPI mostra 106 ocorrências por imóvel, pela Regra R13), nomes legíveis de municípios, mapa do recorte, perfil dos imóveis, bloco recolhível "Como a resposta foi obtida" e o botão **Exportar dados** na tabela.*

### Exportação de arquivos

Nas telas **Consulta** e **Triagem**, a barra mostra um único botão **Exportar dados**. Ele abre o modal compartilhado, com o mesmo desenho no tema escuro e no tema claro, e mostra a rastreabilidade do recorte: **Registros**, **Filtros** quando houver recorte, e o nome exato do arquivo. A tabela recolhível **Fontes** lista `Fonte · Coletado em · Versão do dado`. A escolha é **CSV**, **JSON** ou **Pacote ZIP** (CSV e JSON juntos num único arquivo, sem o aviso de vários downloads do navegador e com bloqueio de clique duplo). O **Painel municipal** não exporta arquivo.

---

## 3. Indicadores verificados: Sorriso/MT × Rondonópolis/MT

Todos os valores abaixo foram lidos da demonstração ao vivo (`GET /v1/municipios/{ibge}/resumo`
e `GET /v1/fontes`) e conferidos nos snapshots versionados neste repositório.

| Indicador | Sorriso/MT (`5107925`) | Rondonópolis/MT (`5107602`) | Fonte |
| --- | ---: | ---: | --- |
| Imóveis (perímetros) do CAR no município | **2.897** | **2.939** | WFS do SICAR |
| Data do snapshot municipal (CAR, temas, IBAMA, INPE) | 18/11/2026 | 16/12/2026 | `GET /v1/fontes` |
| Alertas publicados do MapBiomas Alerta no município | **80** | **27** | MapBiomas Alerta, Regra R13 |
| Alertas cruzados com imóveis do cadastro (`alertCode` único) | **69** | **21** | Regra R13 |
| Imóveis com alerta validado | **63** | **26** | Regra R13 |
| Imóveis com alerta detectado desde 01/01/2024 | **11** | **6** | Regra R13, corte R7 sobre `detectedAt` |
| Data de acesso do MapBiomas Alerta | 02/12/2026 | 16/12/2026 | Citação na API e nas telas |
| Termos de embargo IBAMA (vigentes · vigentes com polígono) | 84 (27 · 10) | 102 (67 · 14) | IBAMA, Regra R8 |
| DETER no limite municipal em 2026 (alertas · ha da união) | 12 · 93,35 | 0 · 0,0 | INPE — DETER, Regra R6 |
| PRODES 2025 no limite municipal (ha) | 28,7 | 0,0 | INPE — PRODES, Regra R5 |

| Triagem ao vivo | Valor | Fonte |
| --- | ---: | --- |
| Lote de leitura pública (`GET /v1/triagem`) | **5.836** imóveis | Tela de triagem e API |
| Imóvel `MT-5107925-BAFA0A74…` | **9** alertas (1 desde 01/01/2024) | `GET /v1/imoveis/{cod}/alertas-mapbiomas` |
| Imóvel `MT-5107925-15CB2D5A…` | **3** alertas | Coluna `alertas_mapbiomas_validados` |
| Demais 5 imóveis do lote editorial de Sorriso (T-12) | **0** alertas | Coluna `alertas_mapbiomas_validados` |

Notas de leitura:

- A diferença entre os alertas do município e os alertas cruzados é esperada:
  a Regra R13 só conta alertas que de fato coincidem com um imóvel do cadastro e
  conta cada `alertCode` uma única vez. Detalhes em [docs/regra-r13.md](docs/regra-r13.md).
- Na consulta, o recorte de Sorriso inteiro (`POST /v1/consultas` com `5107925`)
  devolve **2.897** imóveis, **1.089.489,87** ha, **2.119** até 4 módulos fiscais
  e, no 4º KPI, **63** imóveis com alerta válido. A nota do cartão mostra
  **106 ocorrências por imóvel**: é a soma por imóvel, distinta dos **69**
  alertas cruzados contados uma vez por `alertCode`.
- Os cortes "desde 01/01/2024" foram recalculados a partir dos snapshots
  `data/snapshots/2026-12-02/` (Sorriso) e `data/snapshots/2026-12-16/` (Rondonópolis),
  restritos aos imóveis do cadastro de cada município.
- Custos e avaliação dos modelos de linguagem: seção 8.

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
| Fila de triagem em **lote**, com arquivo | Fora do escopo do portal | **Sim**: até 500 códigos por pedido, fatos por imóvel, botão **Exportar dados** (CSV, JSON ou Pacote ZIP) |
| Salvaguarda de divergência de área entre bases | Fora do escopo do portal | **Sim**: `indicio_outra_versao_car` quando a diferença passa de 1% |
| Pergunta em linguagem natural, com explicação auditável | Fora do escopo do portal | **Sim**: a pergunta vira um filtro fechado e a tela mostra como foi obtida |
| Rastreabilidade de cada fato (fonte, data, licença) | Não é o foco do portal | **Sim**: fonte e data em cada fato; citação CC BY 4.0 do MapBiomas |

---

## 5. Arquitetura aberta e rigor metodológico (Regra R13)

![Diagrama da arquitetura do Terralens em 3 camadas: fontes públicas em snapshots congelados com SHA256 (SICAR, Dataprev, INPE, IBAMA e MapBiomas Alerta) ingeridas pelo packages/carcore com as regras R3 a R13; núcleo analítico DuckDB somente leitura e carcore.consulta com Filtro fechado, sem SQL livre; services/api (FastAPI) com /v1/* e telas em /terralens/, recebendo a pergunta em português traduzida para o Filtro pelo caminho aberto Ollama local + qwen2.5:14b ou pelo provedor opcional Maritaca (sabia-4)](docs/arquitetura-terralens.png)

O modelo de linguagem **só traduz** a pergunta para o `Filtro` fechado: nunca toca nos
dados, nunca escreve SQL, e a validação do filtro é idêntica nos dois caminhos
([docs/terralens-s06.md](docs/terralens-s06.md), decisão W5). Painel, consulta estruturada,
triagem e mapa não dependem de modelo de linguagem.

### Regra R13 em resumo

A Regra R13 define como o Terralens usa o MapBiomas Alerta, e os itens abaixo têm testes automatizados:

- **Só alertas publicados** (`statusName = "published"`).
- **Contagem por `alertCode` único.** Nos totais, cada alerta conta uma vez sobre a união dos imóveis.
- **Nunca somar nem deduplicar contra PRODES e DETER.** São fontes distintas e a tela não as mistura.
- **Data de corte** de 01/01/2024, aplicada sobre `detectedAt`.
- **Salvaguarda de área:** se a área do imóvel no MapBiomas diferir mais de **1%** da área do WFS do SICAR, a tela mostra o indício de outra versão do CAR.
- **Linguagem honesta:** sem alerta, a frase é "nenhum alerta validado do MapBiomas Alerta para este CAR até dd/mm/aaaa", nunca "sem desmatamento". Imóvel fora da cobertura aparece como "não consultado".
- **Citação em todo resultado**, com a data de acesso do município: "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" (Sorriso/MT) ou "… acessado em 16/12/2026" (Rondonópolis/MT).

Texto completo da regra, com os casos de teste: [docs/regra-r13.md](docs/regra-r13.md).

---

## 6. Governança, segurança e LGPD

| Tema | Como o Terralens trata |
| --- | --- |
| **Modo público** | Com `TERRALENS_MODO_PUBLICO=1`, a área Administrativa e `/v1/admin/*` respondem **404**; `/docs`, `/redoc` e `/openapi.json` dinâmicos ficam desligados. A documentação de **leitura** fica em [`/terralens/api/`](services/api/app/static/api/index.html) (Redoc + `openapi-leitura.json`, sem rotas admin). |
| **Segredos** | A chave da Maritaca, quando usada, existe **só** na variável `TERRALENS_MARITACA_API_KEY` do servidor. Nunca aparece no navegador nem no repositório. O caminho aberto com Ollama não usa chave. |
| **Custo controlado** | Teto de **20 perguntas** em linguagem natural por instância na demonstração pública, conforme `GET /v1/demo` (`"limite":20`) e [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) (`TERRALENS_PERGUNTAR_LIMITE` permite alterar). Consultas estruturadas, painel e triagem não contam. Esgotado, a API responde HTTP 429. |
| **Dados congelados e verificáveis** | Snapshots em `data/snapshots/` com `SHA256SUMS` conferidos por `scripts/verificar_snapshot.sh`. |
| **LGPD** | Só dados públicos agregados por imóvel. Testes automatizados varrem o esquema e os arquivos versionados à procura de dados pessoais (CPF, termos de embargo brutos). Ver `packages/carcore/tests/test_lgpd_*.py`. |
| **Sem parecer** | Sem score de conformidade e sem lista de inadimplentes: o lote da demonstração é uma seleção editorial de imóveis reais para leitura pública. |
| **Acessibilidade** | Telas públicas conformes à WCAG 2.2 nível AA, com testes automatizados (axe e reflow). Ver [docs/acessibilidade.md](docs/acessibilidade.md). |
| **Decisão de publicação** | [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) |

---

## 7. Reproduzir localmente

Pré-requisito: **Python 3.12**. Os comandos abaixo, executados a partir da raiz
do repositório, repetem o que o CI do projeto faz. **Nenhuma etapa exige chave ou serviço pago.**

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

# Acrescentar Rondonópolis/MT (segundo município) sem apagar o banco
python -m carcore.cli ingest-adicional data\duckdb\carcore-2026-11-18.duckdb data\snapshots\2026-12-16 --mapbiomas data\snapshots\2026-12-16

# Caminho aberto para a pergunta em português (opcional; sem chave paga)
#   instalar Ollama e depois:  ollama pull qwen2.5:14b
$env:TERRALENS_TRADUTOR = "ollama"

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

# Acrescentar Rondonópolis/MT (segundo município) sem apagar o banco
python -m carcore.cli ingest-adicional \
  data/duckdb/carcore-2026-11-18.duckdb \
  data/snapshots/2026-12-16 \
  --mapbiomas data/snapshots/2026-12-16

# Caminho aberto para a pergunta em português (opcional; sem chave paga)
#   instalar Ollama e depois:  ollama pull qwen2.5:14b
export TERRALENS_TRADUTOR=ollama

export TERRALENS_DUCKDB_PATH="$PWD/data/duckdb/carcore-2026-11-18.duckdb"
python -m uvicorn app.main:create_app --factory --app-dir services/api
~~~

O comando `ingest-adicional` segue [docs/publicar.md](docs/publicar.md) §2 (S23).

**Pergunta em linguagem natural sem chave paga:** o caminho aberto padrão é
**Ollama + `qwen2.5:14b`** (`TERRALENS_TRADUTOR=ollama`; URL em `TERRALENS_OLLAMA_URL`,
modelo em `TERRALENS_OLLAMA_MODELO`). A Maritaca (`sabia-4`) é um provedor **opcional**
(`TERRALENS_TRADUTOR=maritaca` + `TERRALENS_MARITACA_API_KEY`). Sem nenhum tradutor disponível,
consultas estruturadas, painel e triagem continuam funcionando.

Para a demonstração pública (modo público e teto de perguntas),
copie `.env.example` para `.env` (ignorado pelo git) e siga [docs/publicar.md](docs/publicar.md).

---

## 8. Exemplos com curl (API v1)

Sem login. Para uma instância local, troque a base por `http://127.0.0.1:8000`.

~~~bash
BASE="https://147-15-35-197.sslip.io"

# Modo público e teto de perguntas em linguagem natural
curl -sS "$BASE/v1/demo"

# Fontes ingeridas (versões e datas de coleta)
curl -sS "$BASE/v1/fontes"

# Painel municipal: resumo de Sorriso/MT e de Rondonópolis/MT
curl -sS "$BASE/v1/municipios/5107925/resumo"
curl -sS "$BASE/v1/municipios/5107602/resumo"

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
curl -sS "$BASE/v1/triagem?formato=csv" -o triagem-terralens.csv
~~~

`POST /v1/perguntar` traduz a pergunta em português para o filtro fechado e
**conta para o teto de perguntas** na demonstração pública (**20 por instância** em `GET /v1/demo`).
Prefira `/v1/consultas` para testes repetidos.

### 8.1 Tradutor aberto de referência: Ollama + `qwen2.5:14b`

Painel, `POST /v1/consultas`, triagem e mapa **não exigem** modelo de linguagem nem chave paga. Para a pergunta em português:

1. Instale [Ollama](https://ollama.com/) e `ollama pull qwen2.5:14b` (ou o modelo em `TERRALENS_OLLAMA_MODELO`).
2. Defina `TERRALENS_TRADUTOR=ollama` e, se necessário, `TERRALENS_OLLAMA_URL=http://127.0.0.1:11434`.
3. A **Maritaca** (`sabia-4`) permanece provedor **opcional** via `TERRALENS_TRADUTOR=maritaca` + `TERRALENS_MARITACA_API_KEY`. A escolha do tradutor da demo pública é do mantenedor (`docs/decisao-publicacao-terralens.md`).

Medição das 30 perguntas: `python services/api/avaliacao/medir.py` (Ollama) ou `--maritaca` (chave local).

### 8.2 Comparativo dos testes de tradução em linguagem natural

Fonte: [docs/avaliacao-nl.md](docs/avaliacao-nl.md). Instrumento: 30 perguntas de
`services/api/avaliacao/perguntas.json`, comparadas com o gabarito `filtro_esperado`
(classificação estrita: exato · divergente · inválido).

| Modelo | Tipo | Exatos (estrito) | Equivalente sem a UF redundante | JSON inválido | Latência de tradução (média · p50 · p95) | Custo por pergunta | Data e condição do teste |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ollama `qwen2.5:14b` (tradutor aberto de referência) | Local, código aberto | **22/30** | **29/30** | **0** | 16,0 s · 15,10 s · 23,68 s | **R$ 0** de API | 18/12/2026, CPU-CASA, Ollama 0.40.23, só CPU (i5-11400F, 32 GiB RAM; GTX 1050 Ti não usada) |
| Ollama `s5-nano` | Local, código aberto (Apache-2.0) | 4/30 | 26/30 | 0 | 7,40 s · 5,63 s · 25,19 s | R$ 0 de API | 18/12/2026, CPU-CASA, modo Instruct sem `format` do esquema, só CPU |
| Maritaca `sabia-4` (opcional) | Serviço externo (pago) | **30/30** | 30/30 | não registrado | média 1,05 s · p50/p95 não registrados | R$ 0,0085 | 03/12/2026, `medir.py --maritaca` |
| Maritaca `sabiazinho-4` | Serviço externo (pago) | 27/30 | 29/30 | não registrado | média 0,80 s · p50/p95 não registrados | R$ 0,0017 | 03/12/2026, `medir.py --maritaca` |
| Maritaca `S5` | Serviço externo (pago) | 26/30 | 30/30 | não registrado | média 1,49 s · p50/p95 não registrados | R$ 0,0012 | 03/12/2026, `medir.py --maritaca` |

- **Divergências do Qwen2.5 14B (18/12/2026):** das 8 divergências, 7 apenas acrescentam `uf: "MT"` junto de `cod_municipio_ibge`, campo redundante que não altera o conjunto de imóveis devolvido. A outra (pergunta 18) omite o município e tem efeito real. Nenhum JSON inválido.
- **Divergências da Maritaca (03/12/2026):** das 7 divergências, 6 são o mesmo padrão da UF redundante. Em equivalência de resultados, `sabiazinho-4` faria 29/30 e `S5` 30/30.
- **S5-nano:** 22 das 26 divergências são só a UF redundante; equivalência calculada com o mesmo critério (ignorando a UF redundante e `cursor` nulo).
- **Latência:** a comparação não é direta. A Maritaca foi medida como serviço externo; os modelos abertos rodaram só em CPU na CPU-CASA.
- **Referência Desafio 3 (18/12/2026):** tradutor aberto **Ollama + `qwen2.5:14b`** (22/30 estrito, 29/30 sem UF redundante, 0 JSON inválido). Maritaca `sabia-4` (30/30) permanece **opcional**; S5-nano **medido e descartado**. Detalhes em [docs/avaliacao-nl.md](docs/avaliacao-nl.md) e [docs/escopo-pitch-d3.md](docs/escopo-pitch-d3.md).

### 8.3 Matriz de custos operacionais

| Item | Custo | Base documental |
| --- | --- | --- |
| Licença do código Terralens | **R$ 0** (Apache-2.0) | [LICENSE](LICENSE), [docs/licencas-fontes.md](docs/licencas-fontes.md) |
| Fontes de dados (SICAR/SFB, Dataprev, INPE, IBAMA, MapBiomas Alerta CC BY 4.0) | **R$ 0** (dados públicos; atribuição obrigatória no MapBiomas) | [docs/licencas-fontes.md](docs/licencas-fontes.md) |
| Pergunta em português com Ollama + `qwen2.5:14b` (local) | **R$ 0 de API** (custo zero, sem conta, sem internet) | [docs/terralens-s06.md](docs/terralens-s06.md), decisão W5 |
| Pergunta em português com Maritaca `sabia-4` (opcional) | **≈ R$ 0,0085 por pergunta**; teto de 20 ≈ **R$ 0,17** | [docs/avaliacao-nl.md](docs/avaliacao-nl.md), [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) |
| Painel, consulta estruturada, triagem e mapa | **R$ 0** (não usam modelo de linguagem) | README, seção 8.1 |
| Infraestrutura da demonstração | VM Oracle (deploy documentado); **sem preço de servidor registrado no repositório** | [docs/publicar.md](docs/publicar.md), [docs/checklist-fechamento-d03.md](docs/checklist-fechamento-d03.md) |

### 8.4 Limites da API

| Limite | Valor |
| --- | --- |
| `POST /v1/perguntar` (modo público) | **20 por instância** (`GET /v1/demo`); HTTP 429 ao esgotar |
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
| [docs/escala.md](docs/escala.md) | Municípios na API e testes de carga (k6) |
| [docs/decisao-publicacao-terralens.md](docs/decisao-publicacao-terralens.md) | Contrato do modo público |
| [docs/publicar.md](docs/publicar.md) | Deploy, re-ingestão e checklist de fumaça |
| [docs/publicacoes.md](docs/publicacoes.md) | Registro datado das publicações da demonstração |
| [docs/demo-terralens.md](docs/demo-terralens.md) | Roteiro de demonstração de até 3 minutos |
| [docs/escopo-pitch-d3.md](docs/escopo-pitch-d3.md) | Escopo Pitch e aplicação InovaCAR — Desafio 03 |
| [docs/premio-mapbiomas.md](docs/premio-mapbiomas.md) | Checklist do 9º Prêmio MapBiomas |
| [docs/pos-inscricao.md](docs/pos-inscricao.md) | Roadmap pós-inscrição |
| [CARCORE_ORIGEM.md](CARCORE_ORIGEM.md) | Origem do núcleo `packages/carcore` |
| [packages/carcore/README.md](packages/carcore/README.md) | Núcleo de ingestão, regras e snapshots |

Modelos de deploy (Caddy e systemd) estão em `docs/templates/`.

---

## 10. Licenças e como citar

- **Código:** [Apache License 2.0](LICENSE).
- **Dados do MapBiomas Alerta:** [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.pt-br). A atribuição é obrigatória, com a data de acesso de cada município:

  > **Sorriso/MT (acesso em 2026-12-02):** MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de Desmatamento com Imagens de Alta Resolução: acessado em 2026-12-02 através do link: https://plataforma.alerta.mapbiomas.org/api/v2/graphql

  > **Rondonópolis/MT (acesso em 2026-12-16):** MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de Desmatamento com Imagens de Alta Resolução: acessado em 2026-12-16 através do link: https://plataforma.alerta.mapbiomas.org/api/v2/graphql

- **Demais fontes** (SICAR/SFB, Dataprev, INPE e IBAMA) e suas atribuições: [docs/licencas-fontes.md](docs/licencas-fontes.md).

O núcleo `packages/carcore` foi trazido do repositório `willianpina/prumo-rural` no commit
`97b4b5139a9bfa8f070ee0983858d25bf7082284` ([CARCORE_ORIGEM.md](CARCORE_ORIGEM.md)).

<div align="center">

<sub>Terralens · dados públicos, regras explícitas, fatos com fonte · leitura das bases públicas, não é parecer do órgão ambiental.</sub>

</div>
