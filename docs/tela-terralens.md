# Terralens — desenho da tela (Sally, UX)

Direção aprovada: registo Palantir — denso, orientado a objetos e a
dados, zero decoração gratuita. Três superfícies, uma só aplicação web
sobre a API já entregue (`services/api`). Nenhum número é inventado
pela tela: cada valor vem de um campo nomeado da API, com proveniência
visível.

## Princípios

1. **Cada número mostra de onde veio.** Fonte, `coletado_em` e
   `versao_dado` são elementos de interface, não metadados escondidos.
2. **"Não consultado" nunca se disfarça de "sem alerta".** A distinção
   do motor (`nao_consultado` vs `sem_alertas`, aviso de cobertura) é
   um estado visual próprio, com cor e texto próprios.
3. **A IA propõe, o utilizador confirma.** A pergunta em português
   mostra sempre o filtro entendido (`filtro_normalizado` +
   `consulta_explicada`) antes de correr; corrigir o filtro é um
   clique, não uma nova pergunta.
4. **Densidade de trabalho, não de enfeite.** Grelha de 8px, tabelas
   fortes ordenáveis, mapa como elemento central, cor reservada a
   semântica de estado.

## Superfície 1 — Painel municipal (`/v1/municipios/{ibge}/resumo`)

Layout: faixa de contexto no topo (município, snapshot, aviso fixo),
faixa de KPIs, mapa + tabela sincronizada, bloco MapBiomas separado.

| Elemento | Campo da API | Nota de desenho |
| --- | --- | --- |
| KPIs principais | `wfs_imoveis` (2897), `temas_codigos` (2260), `tem_app_a_recompor` (369) | Três cartões densos, sem ícones decorativos |
| Sobreposição | `sobreposicao_origem` (484/279/17/3) | Barras horizontais por origem, total sempre rotulado |
| Funil de estado | `contexto_2026` (372/94/53/6, total 525) | Funil com total à vista; percentagens só com denominador visível |
| Bloco MapBiomas | `mapbiomas.alertas_municipio_total` (80), `alertas_cruzados_imoveis` (69), `imoveis_com_alerta` (63) | Bloco visualmente separado, com a citação "MapBiomas Alerta, CC BY 4.0, acessado em …" e o aviso de cobertura quando o município não está coberto; **nunca** somado a PRODES/DETER (a API nem expõe essa soma) |
| Mapa | geometria do snapshot (camada futura de leitura) | Polígonos CAR por estado; clique seleciona na tabela |

Estados: município fora da cobertura MapBiomas (aviso derivado dos
dados, texto do motor, sem nome de município escrito na tela), resumo
sem dados (estado vazio desenhado), carregamento por blocos (KPIs não
esperam pelo mapa).

## Superfície 2 — Consulta (`/v1/perguntar`, `/v1/consultas`, `/v1/imoveis`)

Layout: caixa de pergunta no topo, rail de filtros à esquerda,
resultados (tabela) ao centro, detalhe de proveniência em rodapé fixo.

- **Pergunta em português** (quando a W5 estiver ligada): campo único
  com exemplos reais ("imóveis pendentes em Sorriso com alerta desde
  2024"). Depois de traduzir, a tela mostra o `filtro_normalizado` em
  chips editáveis e a `consulta_explicada` em texto — o utilizador
  confirma ou corrige antes de executar (`POST /v1/perguntar` já
  devolve tudo isto).
- **Filtros estruturados** espelham o `Filtro` fechado, campo a campo
  (listas como chips, datas como intervalos, `limite` com teto 1000).
  O que o filtro não tem (embargo/PRODES/DETER por imóvel) não aparece
  — com nota "ainda não disponível" onde o utilizador a esperaria.
- **Resultados:** `n_resultados`, `area_declarada_ha` com o rótulo
  "soma das áreas declaradas", perfil de módulos fiscais (89/3/2 no
  pedido de referência) como mini-distribuição, tabela ordenável com
  paginação por cursor, exportação CSV a um clique (a API já entrega
  proveniência e `aviso` no CSV).
- **Erros com saída:** tradução inválida (422) mostra "não consegui
  traduzir" + os campos problemáticos e mantém os filtros editáveis;
  tradutor indisponível (503) degrada para só filtros estruturados,
  sem bloquear a consulta; pergunta vazia nem sai do campo.

## Superfície 3 — Ficha do imóvel (detalhe por `cod_imovel`)

- Cabeçalho: `cod_imovel`, município/UF, estado (`condicao_wfs` e
  `condicao_temas` lado a lado, sem esconder divergências), área e
  módulos fiscais.
- Alertas por fonte em blocos separados e rotulados (MapBiomas com
  citação e datas; APP a recompor quando aplicável). Fora da cobertura
  = selo "não consultado", nunca "sem alertas".
- Proveniência por bloco: fonte, `coletado_em`, `versao_dado` — os
  mesmos campos que o CSV exporta.
- Ausente é "não informado" (regra do motor), nunca 0 nem vazio.

## Sistema visual (tokens)

- **Grelha/espaço:** base 8px, densidade alta (linhas de tabela 32px).
- **Tipografia:** Inter ou IBM Plex (texto + números tabulares);
  títulos curtos, rótulos em maiúsculas pequenas.
- **Cor:** neutros frios de fundo; cor só com significado — conforme
  (verde), pendências (âmbar), alerta (vermelho), não consultado
  (cinzento tracejado). Nenhum gradiente decorativo.
- **Componentes-base:** KPI denso, chip de filtro removível, tabela
  ordenável com cabeçalho fixo, selo de cobertura, cartão de
  proveniência, faixa de aviso fixo ("Leitura das bases públicas. Não
  é parecer nem decisão do órgão ambiental.") sempre visível.
- **Acessibilidade:** contraste AA nos estados, foco visível, tabela
  navegável por teclado, mapa com alternativa em tabela (a mesma).

## Bloqueios e decisões antes de construir

1. **CORS:** a API hoje não emite CORS (de propósito). Construir a
   tela exige decidir a origem (mesmo domínio da API ou origem de
   desenvolvimento nomeada) — decisão de uma linha, do Winston.
2. **Mapa:** fonte de polígonos/base cartográfica (ficheiros do
   snapshot vs tiles externos) — tiles externos introduzem rede e
   termos de uso; preferir geometria local do snapshot.
3. **Stack da tela:** por decidir com o Winston (a API é agnóstica;
   qualquer SPA serve os três endpoints).

## Ordem de construção sugerida

1. Painel municipal (só leitura do resumo; prova o sistema visual).
2. Consulta estruturada + resultados + CSV (sem IA).
3. Caixa de pergunta com confirmação do filtro (W5/Ollama).
4. Ficha do imóvel.
