# Terralens S06 — motor de consulta (esta rodada)

## O que esta rodada entregou

Motor de consulta em Python puro (sem HTTP) que a API e a tela vão usar
nas próximas rodadas, sobre os snapshots reais do repositório:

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

Fora desta rodada (não entregue): FastAPI e endpoints, exportação CSV,
OpenAPI, tela `/terralens`, `POST /v1/perguntar`, tradutor de linguagem
natural e as 30 perguntas de avaliação. A parte de linguagem natural
depende da decisão W5 (modelo e teto de gasto), pendente: nada de IA foi
escrito nesta rodada.

## Decisões registadas

- **Motor no `carcore`.** O plano cita `services/api/app/terralens/filtros.py`,
  mas este repositório não tem `services/api`; o motor fica em
  `carcore.consulta` e a API futura só o importa.
- **Tabelas MapBiomas sem geometria.** A geometria (`geometryWkt`) fica
  no arquivo do snapshot; nenhum filtro, contagem ou painel desta sprint
  precisa dela, por isso ela não é carregada. As tabelas guardam só os
  campos da lista fechada sem geometria.
- **`formato` (json/csv) fora do `Filtro`.** Pertence à camada HTTP e
  entra junto com a exportação CSV.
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

1. Rodada seguinte: FastAPI com `GET /v1/imoveis`,
   `POST /v1/consultas`, `GET /v1/municipios/{ibge}/resumo`, CSV com
   colunas de proveniência e `aviso` e proteção contra fórmula, OpenAPI.
2. Depois, a Parte 2 (pergunta em português), que espera a decisão W5.
3. A coluna `alertas_mapbiomas_validados` da triagem é da S07; a função
   de contagem desta rodada (`contar_alertas_validados`) é a que ela vai
   chamar. A triagem não foi construída agora.
4. A cláusula da R13 de diferença de área entre o Alerta e o WFS
   (diferir mais de 1% → indício de outra versão do CAR) **ainda não
   está implementada**: é da S07, quando a comparação de áreas entrar.
   Ver `docs/regra-r13.md`.
