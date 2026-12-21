# Terralens — tela: fonte do desenho e ligação à API (Sally, UX)

**A fonte do desenho são as telas já aprovadas do planejamento**
(`InovaCAR/02-planejamento/telas/`, plano v3.1 aprovado em 20/11/2026):
HTML + PNG gerados por `telas/build/`, no registo escuro e denso que se
quer. Este documento **não redesenha nada**: liga cada tela à API
entregue, nomeia os deltas e fixa a ordem de construção. Os números
das telas de planejamento vieram de `dados-amostra/`; ao ligar à API,
mandam os números vivos do snapshot — divergência regista-se, não se
esconde. O oráculo `design/telas/referencias-video.json` (cópia no
repositório) não se edita.

## Mapa tela ↔ API

| Tela | O que é | Endpoint(s) | Estado |
| --- | --- | --- | --- |
| `d3-1` Consulta inteligente | Pergunta, chips do filtro, KPIs (imóveis, área declarada, até 4 módulos fiscais, imóveis com alerta MapBiomas válido), mapa do resultado, "Como a resposta foi obtida", botão **Exportar dados** | `POST /v1/perguntar`, `POST /v1/consultas`, `POST /v1/mapa` | **Entregue (fase 3).** Página em `/terralens/consulta.html`, servida pela API. "Como a resposta foi obtida" = `filtro_normalizado` + `consulta_explicada`; o mapa vem de `POST /v1/mapa`. No recorte de Sorriso (`5107925`), o 4º KPI mostra **63** imóveis e a nota **106 ocorrências por imóvel** |
| `d3-3` Painel municipal | Observatório: WFS/Temas, condição dos perímetros, sobreposições, série 2026, MapBiomas, cartões IBAMA/DETER/PRODES, mapa amostra. Sem exportação de arquivo | `GET /v1/municipios/{ibge}/resumo`, `POST /v1/mapa` (amostra ≤ teto) | **Entregue (PR-2, 13/12/2026).** Mockup `d3-3` integral: cartões IBAMA/PRODES/DETER do resumo; mapa choropleth por `condicao_wfs` na amostra (legenda textual + traço nos cancelados); truncagem/503 honestos |
| `d3-2` Triagem em lote | "Fatos públicos, imóvel a imóvel": lote de imóveis, condição, sobreposição, embargo, PRODES, DETER, APP; botão **Exportar dados** | `GET /v1/triagem` | **Entregue (S07, 03/12/2026).** Página em `/terralens/triagem.html`, servida pela API. O lote vem de `imovel_fato` via `lote_triagem` no motor (`carcore.consulta.triagem`); sem essa tabela no banco, o lote é vazio e a página mostra o aviso honesto — nunca um lote fingido |
| Administração (operacional, fora das `d3-*`) | Fornecedor que traduz a pergunta: Maritaca AI (`sabia-4`; também `sabiazinho-4` e `S5`) ou Ollama local, modelo e o lançamento da chave da Maritaca | `GET/PUT /v1/admin/tradutor`, `PUT/DELETE /v1/admin/tradutor/chave` | **Entregue (03/12/2026) — só local.** Página em `/terralens/admin.html`. Sem autenticação: **proibida na internet**. No deploy público estas rotas não se expõem; a chave entra por secret do host. Gov.br = pós-inscrição. Ver `docs/decisao-publicacao-terralens.md` e adenda 4 em `docs/terralens-s06.md` |
| Celular (Desafio 3) | Versão responsiva das telas `d3-*` | as mesmas | **Entregue (04/12/2026).** Em ≤720px: rail vira barra inferior, KPIs/grelhas empilham, tabelas com scroll, tipografia legível (sem as `c-m*` do Prumo) |

## Deltas a reconciliar (por tela)

**`d3-3` Painel municipal**
1. Distribuição completa da condição — **resolvido** (`condicao_distribuicao` no resumo + barras no painel).
2. Agregados municipais **embargo IBAMA / DETER / PRODES** — **entregue (13/12/2026).** Blocos `ibama`, `deter_2026`, `prodes_2025` no resumo (`municipio_painel_agregado` na ingestão); cartões no painel com aviso de indício. Decisão 04/12/2026 revogada em 13/12/2026 (mockup integral).
3. Bloco **MapBiomas** — **entregue** (totais + citação + aviso de cobertura / não consultado).
4. Mapa municipal — **choropleth na amostra (13/12/2026):** `POST /v1/mapa` devolve `condicao_wfs` em `Feature.properties`; painel pinta por condição com legenda acessível. Truncagem ou 503 permanecem honestos; observatório utilizável sem geometria.
5. "APP a recompor" na API é por imóvel; feições vs imóveis no mockup antigo — manter rótulos honestos.

**`d3-1` Consulta inteligente**
1. O mapa mostra os **polígonos do resultado** ("86 dos 94 imóveis");
   os endpoints de consulta não devolvem geometria. → **Resolvido na
   fase 3 (decisão do humano, 2026-12-02):** geometria local do
   snapshot, sem tiles externos. `POST /v1/mapa` reutiliza a consulta
   e lê `imovel.geom` com `ST_AsGeoJSON` no motor
   (`geometrias_dos_imoveis`, em lotes, só placeholders), devolvendo
   uma FeatureCollection com um polígono por imóvel devolvido. A
   página desenha os polígonos em SVG próprio (projeção linear
   lon/lat). Sem `spatial` ou sem a coluna neste ambiente, o endpoint
   responde `503` ("geometria indisponível neste ambiente") e a
   tabela continua completa — nunca um mapa fingido. Fora da página
   (página = limite da consulta), há aviso de truncagem.
2. Chips e "Editar filtros" = `Filtro` fechado, campo a campo. O que o
   filtro não tem (embargo/PRODES/DETER por imóvel) não aparece.
3. Aviso fixo e rodapé de fontes da tela casam com `avisos`/`fontes`
   da API — ligar, não reescrever textos.

**`d3-2` Triagem (S07)**
- O desenho assume os 7 imóveis de `metricas.json:triage_codes` e o
  dicionário de fontes [S0]–[S5]/[P]/[D]: é o contrato visual da S07.
- "Sem score de conformidade" e "Exige revisão humana" já estão no
  desenho e são inegociáveis (alinham com o aviso fixo).

## Sistema visual (já definido nas telas; manter)

Tema escuro denso, grelha apertada, cor só com significado de estado,
números tabulares grandes, mapa central, proveniência sempre visível
(fontes no rodapé, "Coletado em … · versão do dado"). Acessibilidade a
validar na construção: contraste AA, foco visível, mapa com
alternativa em tabela.

## Decisão — como construir (recomendação aprovada)

**A tela é servida pela própria API**, no mesmo endereço, em
`/terralens`: páginas estáticas fiéis às telas aprovadas, com todos os
números vindos ao vivo da API (nenhum escrito à mão). Sem SPA, sem
build de frontend, sem CORS (mesma origem), sem infraestrutura nova —
e sem fechar portas: se um dia justificar uma SPA, troca-se só a
camada visual.

A Fase 1 valoriza protótipo demonstrável; a ficha afirma "no ar" com
URL. A decisão de 04/12/2026 (`docs/decisao-publicacao-terralens.md`)
é publicar **só** consulta, painel, triagem e documentação da API em
`/terralens/api/` (Redoc estático; sem Swagger dinâmico no modo público) —
**sem** área Administrativa e **sem** Gov.br nesta fase. Publicar
exige: (1) ocultar `/terralens/admin.html` e `/v1/admin/*` no host
público; (2) chave da Maritaca por secret do host; (3) URL e data na
ficha.

Fases: (1) fundação `/terralens`; (2) painel `d3-3`; (3) consulta
`d3-1` — **entregue**; (4) responsivo das `d3-*` — **entregue**
(04/12/2026); (5) triagem `d3-2` — **entregue**.

## Entrega — fase 3: consulta `d3-1`

Entregue nesta rodada, na mesma origem e sem números escritos à mão:

- **Página** `services/api/app/static/consulta.html` em
  `/terralens/consulta.html`: pergunta em português
  (`POST /v1/perguntar`), chips do filtro traduzido e "Como a
  resposta foi obtida" (`filtro_normalizado`/`consulta_explicada`),
  KPIs e tabela ordenável do resultado, mapa SVG dos polígonos,
  botão **Exportar dados** (modal com CSV, JSON ou Pacote ZIP) e filtros estruturados (`POST /v1/consultas`)
  como caminho que não depende do tradutor. Erros: tradução inválida
  (`422`) mostra "não consegui traduzir" e mantém a pergunta
  editável; tradutor em baixo (`503`) destaca os filtros
  estruturados. Navegação Painel/Consulta no cabeçalho das duas
  páginas.
- **Mapa** `POST /v1/mapa` (corpo `ConsultaHTTP`): corre a consulta,
  lê as geometrias dos imóveis devolvidos (teto do `limite`) e monta
  a FeatureCollection; geometria sem simplificação na v1. Quando a
  geometria falha uma vez neste ambiente (extensão `spatial`
  ausente/bloqueada), a API memoriza (`app.state.mapa_indisponivel`)
  e responde 503 sem repetir o `LOAD` — no Windows cada tentativa
  podia abrir a janela de erro do sistema sobre a DLL bloqueada.
  Segunda fonte local (03/12/2026): com `TERRALENS_GEOJSON_PATH` a
  apontar para o GeoJSON do snapshot WFS de onde o banco foi ingerido
  (`geometrias_do_geojson` no motor, índice por `cod_imovel`), o mapa
  desenha esses polígonos quando `imovel.geom` não pode ser lido, e
  um aviso diz que o mapa veio do GeoJSON. Sem nenhuma das fontes,
  mantém-se o 503. Todo o acesso ao motor é serializado na API
  (`trava_motor`): a página pede consulta, resumo e mapa em paralelo
  sobre a mesma ligação DuckDB, e sem a trava uns pedidos falhavam
  ao acaso (o mapa degradava por engano e o resumo devolvia 500). A prova do
  caminho feliz com `spatial` é no CI e na máquina da demonstração
  (teste `spatial` em `packages/carcore/tests/test_geometria_s06.py`);
  neste PC provam-se a montagem com `con` falso, a montagem da
  FeatureCollection e a degradação honesta (`503` sem geometria, com
  a tabela viva).

## Entrega — S07: triagem `d3-2`

Entregue em 03/12/2026, na mesma origem, sem números escritos à mão e
sem score:

- **Motor** `packages/carcore/carcore/consulta/triagem.py`:
  `lote_triagem(con)` faz o pivot de `imovel_fato` por imóvel (SQL
  fixo, sem parâmetros do utilizador, sem rede) e devolve o lote, as
  linhas achatadas nas colunas do CSV de referência
  (`services/api/avaliacao/`), `fontes` e `avisos`. Fato ausente ou
  vazio é "não informado"; cada fato carrega `regra` (R3–R13),
  `fonte`, `data_fonte` e `snapshot_ids` para a rastreabilidade.
  Sem a tabela `imovel_fato` no banco, o lote é vazio e o aviso diz
  isso ("Lote de triagem indisponível neste banco…").
- **API** `GET /v1/triagem` (JSON ou `?formato=csv`, com as colunas
  de proveniência habituais no CSV). A página
  `services/api/app/static/triagem.html` (`/terralens/triagem.html`)
  segue o modelo `d3-2.html`: H1 "Fatos públicos, imóvel a imóvel",
  "Lote de leitura pública" (7 colunas), "Rastreabilidade do imóvel
  destacado" (fato a fato, com a regra e a fonte), "Dicionário das
  fontes" ([S1] SICAR/WFS · [S2] dados.gov.br/CAR · [I] IBAMA ·
  [P] PRODES · [D] DETER), "Limites da triagem" (sem score, revisão
  humana, "não é uma lista de inadimplentes", ausente ≠ conforme,
  PRODES ≠ DETER) e o botão **Exportar dados**, que abre o modal
  compartilhado (CSV, JSON ou Pacote ZIP). O rail das três páginas
  liga agora às três telas, com tooltip de orientação.
- **Deltas face ao modelo:** as células PRODES/DETER mostram
  **contagens** (é o que `imovel_fato` guarda — polígono/alerta); o
  comp mostrava áreas e anos que não existem nesse fato. Valores são
  servidos **como gravados**; a formatação (ha, m², "Sem interseção")
  só acontece na página e só sobre números.
- **MapBiomas (R13 / T-12):** coluna **`alertas_mapbiomas_validados`** na
  tabela do lote (`[MB]` na célula); quando a ingestão grava o fato
  `indicio_outra_versao_car` (área WFS × `areaHa` no Alerta divergem
  **>1%**, ver `docs/regra-r13.md`), o texto aparece na mesma célula e
  na rastreabilidade do imóvel. Detalhe por imóvel:
  `GET /v1/imoveis/{cod}/alertas-mapbiomas` (`alertas_do_imovel` no motor).
- **Prova:** `packages/carcore/tests/test_triagem.py` (pivot, falta →
  "não informado", ordem e regra, lote vazio honesto, fontes),
  `services/api/tests/test_triagem_api.py` (JSON, CSV equivalente,
  422, vazio sem tabela), `test_alertas_mapbiomas_api.py`,
  `test_t12_ingest_imovel_fato.py` e os testes de tela em
  `services/api/tests/test_tela.py`. Mutação provada: trocar
  PRODES↔DETER nas linhas fez o teste de pivot falhar. Neste PC o
  banco de demonstração não tem `imovel_fato` (a ingestão completa
  exige a DLL espacial que o Windows bloqueia), por isso ao vivo a
  página mostra o estado vazio; o caminho com dados está provado nos
  testes e a prova com dados reais é no CI/máquina sem esse bloqueio.

## Bloqueios antes de construir

1. **CORS:** decidir a origem da tela (a API hoje não emite CORS).
2. **Distribuição de condição no resumo** (delta 1 do `d3-3`): estender
   a API ou cortar da tela.
3. **Agregados IBAMA/DETER/PRODES municipais** (delta 2): nova
   agregação ou cortar da tela.
4. **Geometria do mapa** (delta 1 do `d3-1`) — resolvido na fase 3
   (geometria local via `POST /v1/mapa`; ver "Entrega — fase 3").
5. **Stack da tela** (Winston): as telas de planejamento são HTML
   gerado e servem de oráculo visual; a aplicação real consome a API.

## Ordem de construção sugerida

1. `d3-3` Painel municipal (com a extensão do resumo e o bloco
   MapBiomas). ✔
2. `d3-1` Consulta (estruturada primeiro; pergunta com Ollama a
   seguir). ✔ — entregue na fase 3, com o mapa de geometria local.
3. Versão responsiva das telas `d3-*` (celular do Desafio 3, por
   desenhar; a spec de celular existente é do Desafio 1).
4. `d3-2` Triagem, com a S07. ✔ — entregue em 03/12/2026 (ver
   "Entrega — S07: triagem `d3-2`").

## Aderência ao Desafio 3 (briefing oficial, Ciclo 1)

Desafio 3 — "Ampliando o acesso aos dados do CAR": acesso interoperável,
com alta performance, transparente e seguro, para diferentes perfis,
**sem comprometer a infraestrutura do Sicar**. Conferência das
características de solução citadas no briefing:

- **Código aberto** — repositório Apache-2.0. ✔
- **APIs para consultas pontuais, eliminando o download completo** — a
  API de filtros sobre snapshots locais congelados; carga zero nos
  servidores do Sicar. ✔
- **Filtros avançados pré-download** — os dois exemplos do briefing
  estão literalmente no `Filtro`: recorte por última mudança de
  condição (`condicao_alterada_de/ate`) e imóveis com área a recompor
  (`tem_app_a_recompor`). ✔
- **Chatbot com processamento de linguagem natural** — `POST
  /v1/perguntar` (Ollama local na demonstração; W5 registada). ✔
- **Dashboard em linha do tempo do ciclo de vida do registo** — a tela
  `d3-3` desenha a série mensal de 2026 e a distribuição completa da
  condição dos 2.897 perímetros do WFS, servidas pelo resumo do
  município (o recorte de 2026 continua marcado como `contexto_2026`,
  um universo diferente do total WFS). ✔
- **Classificação/qualificação automática de imóveis** — grupos de
  condição e perfil por módulos fiscais existem, e a triagem (`d3-2`,
  S07) está entregue: fatos públicos por imóvel, sem score, com
  rastreabilidade por regra (R3–R13) e **Exportar dados** (CSV, JSON ou Pacote ZIP). ✔
- **Hub de conhecimento do Sicar** — fora do âmbito desta solução
  (tipologia possível, não requisito). —
- O que o briefing diz **não querer**: proposta só normativa (temos
  software funcional e testado) e redesign visual sem reestruturação
  técnica (a ordem foi motor → API → tela). ✔

## Alinhamento visual ao modelo aprovado (03/12/2026)

A pedido do mantenedor, a página de consulta foi redesenhada para
igualar o modelo aprovado do planeamento (`d3-1-minima.html`, InovaCAR
`02-planejamento/telas/`): rail de ícones, título "Pergunte ao
território", cartão de pergunta com "Editar filtros"/"Consultar
dados", chips por campo (condição em âmbar, datas em azul), 4 KPIs com
o recorte CSV · JSON como quarto cartão, tabela com as 5 colunas do
modelo (Registro CAR, Condição no Temas, Última mudança, Área,
Módulos fiscais) ordenada pela área declarada, e rail direito com
"Perfil dos imóveis" (com percentagens), "Contexto: analisados com
mudança em 2026" (do resumo do município) e "Como a resposta foi
obtida". O mapa do resultado mantém-se abaixo da grelha (a mínima é a
variante sem mapa; a geometria vem de `POST /v1/mapa`). O rail foi
aplicado também ao painel, para a aplicação ler como um todo.

**Estado atual em produção:** o 4º KPI da consulta é **Com alerta MapBiomas (válidos)** — no recorte de Sorriso (`5107925`) a tela mostra **63** imóveis e a nota **106 ocorrências por imóvel**. Consulta e triagem exportam pelo botão único **Exportar dados**, que abre o modal com Registros, Filtros quando houver, nome do arquivo, tabela recolhível de Fontes e escolha de CSV, JSON ou Pacote ZIP. O painel municipal não exporta arquivo.

Deltas conscientes face ao modelo: o texto do aviso fixo é o do motor
("Leitura das bases públicas. Não é parecer nem decisão do órgão
ambiental."), não o do protótipo — o aviso é regra testada do
`carcore`; os chips mostram o recorte real executado (intervalo de
datas), não o ano resumido do protótipo. Todos os números continuam a
vir da API; a página não contém valores de referência.

Terceira passagem (tamanhos do painel, 03/12/2026): o painel foi
medido contra o `d3-3-minima.html` — barras de distribuição com
rótulo curto por categoria, valor em mono, percentagem e trilho de
3px nas cores do modelo; painel da condição com o total em destaque
e a nota dos dois universos (WFS × CSV Temas); série mensal com a
geometria do modelo (barras azul-petróleo `#2d5a6b`, grelha com
escala em mono, legenda no cabeçalho) e a tabela equivalente ao
gráfico por baixo, como no protótipo; KPIs com mini-ícone e tag
"Versão do dado" vinda das fontes da API. A coluna DEZ aparece na
série porque a API devolve os 12 meses (o protótipo, feito à mão,
parava em novembro).

Segunda passagem (refinamento, 03/12/2026): aplicado o sistema visual
exato do protótipo às duas páginas — fontes Inter e IBM Plex Mono
(ficheiros OFL copiados dos assets do protótipo para
`services/api/app/static/assets/`, servidos pela própria API), cor
primária ciano `#2dd4e8` com botão em gradiente, ícones SVG de traço
do protótipo (logótipo hexagonal, rail, painéis, downloads), chips
retangulares translúcidos (`.tag`: âmbar para condição, ciano para
datas), painéis translúcidos com cabeçalho de barra e ocupação total
da largura (sem coluna centrada), densidade de 12px e rodapé em
monospace. O avatar com iniciais do protótipo não foi reproduzido
(era a assinatura do autor do comp, não um elemento do produto).
