# Terralens S06 — motor de consulta e API

## O que estas rodadas entregaram

Motor de consulta em Python puro (sem HTTP) e, na etapa 3, a API FastAPI
que o expõe, sobre os snapshots reais do repositório:

- Ingestão MapBiomas Alerta (R13) no DuckDB: tabelas `alerta_mapbiomas`,
  `alerta_mapbiomas_imovel` e `mapbiomas_cobertura`, carregadas de
  `data/snapshots/2026-12-02` por `carregar_mapbiomas(con, snap_dir)`,
  com `--mapbiomas <pasta>` no CLI e `MAPBIOMAS_ID` em `scripts/make.sh`
  e no `Makefile`. Sem rede, sem credencial e sem extensão `spatial`.
- Regra R13 como funções puras em `carcore/fatos/r13_mapbiomas.py`
  (`alertas_do_imovel`, `contar_alertas_validados`/
  `alertas_mapbiomas_validados`), com a definição literal em
  `docs/regra-r13.md`.
- Filtro fechado Pydantic e montador de SQL parametrizado em
  `carcore/consulta/` (`filtros.py`, `sql.py`), e execução em
  `executar.py` (`consultar`, `resumo_municipio`), com
  `tests/test_referencias_video.py` contra
  `design/telas/referencias-video.json` (cópia sem edição do planejamento).

- API FastAPI em `services/api` (etapa 3): `GET /v1/imoveis`,
  `POST /v1/consultas`, `GET /v1/municipios/{ibge}/resumo` e
  `GET /v1/fontes`, com exportação CSV (colunas de proveniência
  `fonte`/`coletado_em`/`versao_dado`, coluna `aviso` e proteção contra
  injeção de fórmula) e OpenAPI com o aviso fixo e um exemplo real de
  pedido. A API abre o DuckDB **só em leitura** a partir da variável de
  ambiente `TERRALENS_DUCKDB_PATH` e não faz nenhuma chamada de rede.
- Origem MapBiomas por município e snapshot: `alerta_mapbiomas_municipio`
  guarda `cod_municipio_ibge` e a chave primária inclui o snapshot; o
  resumo do município filtra os totais por esse recorte. O aviso de
  cobertura do MapBiomas é derivado dos dados (códigos de município da
  cobertura), não está escrito à mão.

Fora de âmbito (não entregue): tela `/terralens`, `POST /v1/perguntar`,
tradutor de linguagem natural e as 30 perguntas de avaliação. A decisão
W5 foi tomada em 02/12/2026 (ver "Decisão W5" abaixo); a IA ainda não
foi construída. Também fora: CORS (nenhuma origem foi decidida),
rate-limit (sem política definida) e deploy.

## Decisões registadas

- **Motor no `carcore`, API fina em `services/api`.** O plano cita
  `services/api/app/terralens/filtros.py`; o motor fica em
  `carcore.consulta` e a camada HTTP em `services/api/app/main.py` só o
  importa, sem duplicar regra. A abertura do banco é só-leitura
  (`duckdb.connect(..., read_only=True)`) a partir de
  `TERRALENS_DUCKDB_PATH`; sem essa variável, `create_app` recebe a
  ligação injetada (é assim que os testes correm, sem rede e sem
  ficheiro em disco).
- **Listas na query string.** Em `GET /v1/imoveis`, cada campo-lista do
  `Filtro` aceita a chave repetida (`?cod_municipio_ibge=5107925&
  cod_municipio_ibge=5108501`) ou valores separados por vírgula; os
  testes provam que o GET devolve o mesmo resultado que o POST
  equivalente. `formato` continua fora do `Filtro` do motor: vive só na
  camada HTTP (`ConsultaHTTP`) e um teste prova que `json` e `csv`
  geram exatamente o mesmo SQL.
- **Tabelas MapBiomas sem geometria.** A geometria (`geometryWkt`) fica
  no arquivo do snapshot; nenhum filtro, contagem ou painel desta sprint
  precisa dela, por isso ela não é carregada. As tabelas guardam só os
  campos da lista fechada sem geometria.
- **`formato` (json/csv) fora do `Filtro`.** Pertence à camada HTTP e
  entra junto com a exportação CSV.
- **Decisão W5 — modelo de linguagem (02/12/2026).** A IA só traduz a
  pergunta em português para o `Filtro` fechado; nunca toca nos dados,
  nunca escreve SQL e a pergunta nunca é registada (só o filtro
  traduzido, que a resposta já expõe como `filtro_normalizado`). Para
  testes e demonstração: **Ollama local** com modelo aberto (Qwen2.5
  Instruct 14B/7B) — custo zero, sem conta, sem internet. Como
  alternativa **medida**, o Grok 4.3 (API paga, ~US$5 de crédito único)
  corre apenas sobre as 30 perguntas de avaliação, para comparar
  acertos com o modelo local; a API da xAI não tem tier gratuito
  (confirmado na documentação oficial em 02/12/2026). A camada de
  tradução é trocável (um adaptador por fornecedor): Maritaca AI fica
  como evolução pós-demonstração na proposta (fornecedor brasileiro),
  sem dependência na demo.
  **Adenda (03/12/2026, decisão do mantenedor):** a Maritaca AI passa a
  ser o fornecedor por omissão já na demonstração (`sabia-3`;
  `sabiazinho-3` como alternativa), com o Ollama local como opção —
  porque a máquina da demo não tinha Ollama instalado e a pergunta
  devolvia 503. A troca faz-se na área **Administração**
  (`/terralens/admin.html`, `GET/PUT /v1/admin/tradutor`), fica
  persistida no servidor (`terralens-config.json` ao lado do banco,
  sem segredos) e aplica-se sem reiniciar. A chave vive só em
  `TERRALENS_MARITACA_API_KEY` no servidor; o estado expõe apenas
  `chave_configurada`. Com a Maritaca, o texto da pergunta sai da
  máquina para `chat.maritaca.ai` — registado na própria página; com o
  Ollama, nada sai. O Grok continua só na medição das 30 perguntas. A
  validação (`Filtro` fechado) é idêntica nos três adaptadores.
  **Adenda 2 (03/12/2026, decisão do mantenedor):** a chave da Maritaca
  lança-se **apenas** na tela Administrativa — o caminho por variável
  de ambiente foi removido do código — e fica em
  `terralens-segredos.json` no servidor, fora do repositório, sem
  nunca ser devolvida pela API (o estado expõe só
  `chave_configurada`). A página foi simplificada para uma coluna
  (formulário + teste): os painéis de estado e de explicações saíram
  por serem ruído — o estado lê-se no próprio formulário.
  **Adenda 3 (03/12/2026):** ao primeiro uso real, a Maritaca respondeu
  `HTTP 404` — o `sabia-3` foi descontinuado (a chave estava válida).
  O defeito passa a `sabia-4` (mesma linha do `sabia-3` escolhido;
  alternativas `sabiazinho-4` e `S5`), com prova ao vivo dos três
  modelos contra o `Filtro` fechado. Escolhas antigas guardadas com
  modelo descontinuado voltam ao defeito em vez de falharem. E os
  erros HTTP do fornecedor passam a mostrar estado e mensagem
  ("recusou o pedido (HTTP 404): …") em vez do genérico "não está
  acessível", que escondia a causa; sem resposta, mantém-se a
  mensagem de acessibilidade.
  **Adenda 4 (04/12/2026, decisão do mantenedor):** a demonstração
  pública da Terralens **não** inclui a área Administrativa nem login
  Gov.br. Admin + chave ficam só em ambiente local/privado; no deploy
  público a chave entra por secret do host e as rotas `/v1/admin/*`
  e `/terralens/admin.html` não são expostas. Gov.br fica para
  pós-inscrição / piloto B2G. Contrato completo em
  `docs/decisao-publicacao-terralens.md`.
- **APP a recompor (R9) em tabela própria.** `app_recompor` é carregada
  na ingestão a partir de `wfs/app_recompor_por_imovel.csv` (a mesma
  fonte da R9), sem geometria, para o filtro e o resumo poderem contar
  os 369 imóveis sem inventar regra.

## Cobertura real do MapBiomas

Só Sorriso-MT (município IBGE 5107925, território 16758) e 8 imóveis de
referência consultados, no snapshot de 02/12/2026. Fora disso o dado não
foi consultado, e isso não significa ausência de alerta. Citação onde o
resultado usar a fonte: "MapBiomas Alerta, CC BY 4.0, acessado em
02/12/2026" (data lida do manifest/cobertura).

### Diff real registado (não escondido)

Esperado pelo texto da tarefa: 80 linhas em `alerta_mapbiomas` e, pela
conferência cruzada só com o ficheiro do município, BAFA0A74 com 9
alertas. Obtido com a consulta aos dois ficheiros do snapshot:

- o ficheiro do município tem 80 alertas `published` (igual ao
  `alertas_total_publicados` do manifest) e 10 desde o corte R7;
- só por `crossedRuralProperties` do ficheiro do município, BAFA0A74 tem
  8 alertas, não 9;
- o alerta 1039437 só existe no ficheiro dos imóveis de referência
  (cruza BAFA0A74 e um CAR de `MT-5108501-…`), por isso a união dos dois
  ficheiros tem 81 `alertCode` únicos e BAFA0A74 fica com 9 (1 desde o
  corte), igual ao manifest.

A ingestão guarda a união (81), porque a contagem por imóvel da R13 —
o número aprovado de referência — só bate com a união. Os testes
`test_mapbiomas_total_municipio_e_desde_corte`,
`test_mapbiomas_conferencia_cruzada_8_imoveis` e
`test_mapbiomas_conferencia_municipio_sozinho_diff_bafa` provam os três
números (80 da fonte do município, 81 da união, 8 só pelo município).

Correção 2 (parecer do Arquiteto): os totais públicos contam **sempre na
fonte do município**, nunca na união. `stats["alertas_desde_corte"]` é
contado alerta a alerta do ficheiro do município (10), e a origem de
cada `alertCode` fica persistida em `alerta_mapbiomas_municipio`
(«está no ficheiro do município»). O resumo do município publica dois
números rotulados: `alertas_municipio_total` = 80 (fonte do município /
manifest) e `alertas_cruzados_imoveis` = 69 (alertas do ficheiro do
município que cruzam pelo menos um imóvel do WFS de 18/11; 11 alertas
do município não cruzam nenhum CAR desse WFS, fato registado). O alerta
1039437, que só existe no ficheiro de referência, **não entra em nenhum
total público do resumo** — ele só vive no acervo da união (81) que
alimenta a R13 por imóvel (BAFA0A74 9/1, pelo alerta 1593503 desde o
corte; 15CB2D5A 3/0).

Dos códigos cruzados pelos alertas (desde 2019-01-01), 28 não existem no
WFS de 18/11; com `detectedAt` desde 2024-01-01, o filtro em Sorriso
devolve 11 imóveis do WFS. Isto é um fato do cruzamento das duas datas
de snapshot, não um erro a corrigir.

## Filtros fora do `Filtro` (com motivo)

- `tem_embargo_ibama_vigente`, `tem_prodes_desde`, `tem_deter_desde`:
  a relação por imóvel dessas fontes só existe em `imovel_fato` para os
  7 códigos da triagem e não guarda a data por polígono/alerta (PRODES/
  DETER) nem a relação geométrica por imóvel para todos os imóveis
  (IBAMA, R8). Montá-los para o município inteiro exigiria inventar
  regra ou nova ingestão espacial; ficam fora até essa ingestão existir.
- `formato`: camada HTTP, entra com a exportação CSV.

Todos os outros campos da lista fechada do plano estão no `Filtro`.

## O que falta da S06 e em que ordem

1. ~~FastAPI com `GET /v1/imoveis`, `POST /v1/consultas`,
   `GET /v1/municipios/{ibge}/resumo`, CSV com colunas de proveniência
   e `aviso` e proteção contra fórmula, OpenAPI~~ — entregue na etapa 3
   (`services/api`, 16 testes HTTP contra os snapshots reais).
2. A Parte 2 (pergunta em português): decisão W5 tomada (abaixo);
   falta construir o `POST /v1/perguntar` e as 30 perguntas de
   avaliação (história desenhada no fim deste documento).
3. A coluna `alertas_mapbiomas_validados` da triagem é da S07; a função
   de contagem desta rodada (`contar_alertas_validados`) é a que ela vai
   chamar. A triagem não foi construída agora.
4. A cláusula da R13 de diferença de área entre o Alerta e o WFS
   (diferir mais de 1% → indício de outra versão do CAR) **ainda não
   está implementada**: é da S07, quando a comparação de áreas entrar.
   Ver `docs/regra-r13.md`.

## CI

O workflow `.github/workflows/ci.yml` corre em `push` para `sprint-*` e
por `workflow_dispatch`. Na sprint 06 o `push` não criou run: pela
documentação oficial do GitHub, eventos criados com token de automação
(`GITHUB_TOKEN`) não disparam workflows em `push`, e `workflow_dispatch`
é a exceção — foi assim que a branch foi validada (run manual verde). A
regra prática fica registada no próprio `ci.yml`: empurrar com
credenciais de utilizador, ou usar "Run workflow" quando o push for por
token. As actions foram atualizadas para `actions/checkout@v7` e
`actions/setup-python@v7` (Node 24) e o CI passou a instalar, verificar
com ruff, testar e auditar (`pip-audit`) também a API.

## História — `POST /v1/perguntar` (entregue)

Entregue nesta rodada: endpoint, camada de tradução trocável
(`services/api/app/tradutor.py`), 30 perguntas em
`services/api/avaliacao/perguntas.json`, script de medição manual e 12
testes sem rede (28/28 na API). A medição real Ollama × Grok corre fora
da suíte, com o script; a demonstração usa o Ollama local. O desenho da
tela que consome este endpoint está em `docs/tela-terralens.md`.

**Objetivo.** Receber uma pergunta em português e devolver o mesmo
resultado de `POST /v1/consultas`, com o filtro traduzido visível
(`filtro_normalizado`/`consulta_explicada`) para o utilizador
confirmar. É o pilar "consulta em linguagem natural" do Desafio 03.

**Âmbito.**
- Endpoint `POST /v1/perguntar` em `services/api`, com corpo
  `{"pergunta": "...", "formato": "json"|"csv"}` (formato continua na
  camada HTTP).
- Camada de tradução trocável em `services/api` (fora do `Filtro` e
  fora do motor): adaptador **Ollama** por defeito (modelo aberto
  local, configurável por variável de ambiente) e adaptador **Grok**
  (xAI, só para medição). O prompt é construído a partir do esquema
  fechado do `Filtro`; a saída do modelo é validada pelo próprio
  `Filtro` (Pydantic strict) antes de qualquer execução.
- Ficheiro de avaliação versionado com **30 perguntas** e o filtro
  esperado de cada uma, derivado dos números de referência aprovados
  (94 imóveis, 11 com alerta desde 2024, perfil 89-3-2, etc.), mais um
  script de medição que corre as 30 contra Ollama e Grok e produz a
  tabela de acertos (filtro exato / divergente / inválido).

**Fora de âmbito.** Tela, conversa multi-turno, streaming, cache de
perguntas, registar perguntas (proibido: só o filtro traduzido circula).

**Critérios de aceitação (testáveis, sem rede nos testes).**
1. Com um tradutor falso determinístico, `POST /v1/perguntar` devolve
   200 e exatamente o resultado de `POST /v1/consultas` com o filtro
   equivalente.
2. Tradução com campo desconhecido ou valor inválido → 422 com
   detalhe em PT-BR e o motor **não** executa (prova: banco intacto /
   espião de execução).
3. Ollama indisponível → 503 com mensagem em PT-BR ("tradutor
   indisponível"), sem exceção não tratada; `GET /v1/imoveis` e
   `POST /v1/consultas` continuam a funcionar.
4. Nenhum teste acede à rede nem a modelo real: tradutor falso injetado
   como nos testes atuais da API; a medição Ollama × Grok é manual,
   pelo script, fora da suíte.
5. O texto da pergunta não é escrito em log nem persistido (teste
   verifica ausência nos registos capturados).
6. Mutação obrigatória: validar com um modelo permissivo
   (`extra="allow"`) tem de fazer o critério 2 falhar.

**Nota de produto.** A demonstração corre 100% local (Ollama + motor +
snapshots). O Grok só entra na medição das 30 perguntas (~US$5, uma
vez); a decisão final de modelo é tomada com essa tabela, não antes.
