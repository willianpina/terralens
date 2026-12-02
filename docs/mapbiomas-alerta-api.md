# MapBiomas Alerta — esquema real da API (consulta sem token)

Consulta às páginas públicas oficiais em **2026-12-02** (sem credencial, sem
chamar a API GraphQL):

- https://plataforma.alerta.mapbiomas.org/api/docs/index.html (referência
  gerada do esquema, abaixo «index»)
- https://docs.api.alerta.mapbiomas.org/pt-BR/ (documentação atual, abaixo
  «docs»), em especial `sobre-a-api/consulta-de-cruzamentos`,
  `politica-de-uso-da-api`, `exemplos-de-consulta/por-imovel-rural`,
  `queries/ruralProperty`, `queries/alerts`, `types/AlertData`,
  `types/RuralPropertyData`, `types/AlertRuralProperty`,
  `mutations/signIn` e `mutations/signOut`.

Endpoint único permitido no código:
`https://plataforma.alerta.mapbiomas.org/api/v2/graphql`.

## Confirmado na documentação pública

| Item | Estado |
|---|---|
| Endpoint GraphQL v2 | Confirmado nas duas fontes |
| `signIn(email, password) -> Login{token}`; novo signIn invalida o anterior; token de 5 h | Confirmado |
| `signOut(sessionToken, signOutOfAllDevices?) -> MessageStatus{message,status}` | **Existe** (confirmado nas duas fontes) |
| `alerts(...) -> AlertDataCollection{collection, metadata}`; `CollectionMetadata{currentPage, limitValue, totalCount, totalPages}` | Confirmado |
| Argumentos de `alerts`: `territoryIds [Int!]`, `dateType` (`DetectedAt`/`PublishedAt`), `sortField ALERT_CODE`, `sortDirection ASC`, `limit` padrão 100, `page` padrão 1, `startDate` padrão `"2019-01-01"`, `statusName` padrão `"published"` | Confirmado |
| Campos de alerta da lista fechada em `AlertData`: `alertCode, detectedAt, publishedAt, statusAt, areaHa, sources, statusName, deforestationClasses, republished, geometryWkt, datum` | Confirmados no tipo |
| `crossedRuralProperties{code, alertAreaInCar}` | **Existe na documentação**: `AlertData.crossedRuralProperties [AlertRuralProperty!]` e `AlertRuralProperty` tem `code` e `alertAreaInCar` |
| Família `crossed*` | Marcada como **depreciada** em docs (`consulta-de-cruzamentos`), substituída por `alertIntersections`, «mas continuam disponíveis» nas queries `alert`/`alerts` |
| `alertIntersections` | Confirmado em `AlertData`, com `type, name, names, codes, category, totalAreaHa, units{code, name, areaHa, crossAreaHa, version}` — **fora da lista fechada** do plano §8.4, por isso não é pedido |
| `RuralPropertyData` (retorno de `ruralProperty`) | Campos `propertyCode, propertyType, stateAcronym, areaHa, carUpdatedAt, version, enabled` **todos confirmados**, além de `alerts [AlertData!]`, `boundingBox`, `carType` (depreciado), `geomRuralProperty`, `insertedAt`, `state` (depreciado) — os três últimos fora da lista fechada |
| `territoryOptions -> [TerritoryCategory!]{category, categoryName, territories{code, name}}` | Confirmado |
| `lastAlertPublication -> {publishedAt, total}` | Confirmado |
| Política de uso | Sequencial (sem páginas em paralelo), pausa de 1 s entre páginas, backoff exponencial com jitter (1 s, 2 s, 4 s…) com limite de tentativas em rede/429/5xx, reutilizar o token e chamar `signOut` no fim, complexidade máxima 500, profundidade 15, execução máxima 120 s, `limit` 100 recomendado; publicações semanais |

## Não confirmado (só a primeira resposta real confirma)

| Item | Divergência nas fontes públicas |
|---|---|
| Nome do argumento de `ruralProperty` | O index (esquema gerado) mostra `ruralProperty(carCode: $carCode)` com `carCode: String!`; a página `queries/ruralProperty` de docs descreve `carCode` no texto, mas lista o argumento como `propertyCode`. O plano/sprint-02 usam `propertyCode:`. **Não confirmado** — o cliente usa `carCode` (forma do esquema gerado) e a extração para no primeiro erro, mostrando a mensagem da API |
| `territoryId 16758` = Sorriso | Só se confirma com `territoryOptions` autenticado na primeira execução; a documentação pública não lista os territórios |
| `crossedRuralProperties` na prática | A documentação diz que os `crossed*` continuam disponíveis, mas estão depreciados e serão removidos; se a resposta real recusar o campo, a extração para (não se muda a lista fechada por conta própria) |
| Resposta para código sem alerta | A página `por-imovel-rural` de docs afirma que `ruralProperty` «retorna apenas imóveis que cruzam atualmente com ao menos um alerta» e que imóvel sem cruzamento «não será retornado». Isto é uma indicação documental, **não** a resposta exata: nulo, erro ou imóvel com lista vazia só se regista a partir da resposta real da primeira extração (decide a distinção «nenhum alerta» × «não encontrado», D4) |
| Campos proibidos (`actions*`, `supportCases*`, `crossedEmbargoesList`, imagens, laudo) | Existem no esquema; por isso a lista fechada nunca os pede — nem chegam à máquina |

## Diferenças face aos documentos do repositório

- `docs/sprints/sprint-02-prumo-rural.md` escreve `ruralProperty(propertyCode:)`;
  o esquema gerado escreve `ruralProperty(carCode:)`. Registado acima como
  não confirmado; vale a resposta real, não a adivinhação.
- Nos demais pontos (lista fechada, `territoryIds:[16758]`, paginação,
  citação, licença CC BY 4.0, textos R13) o prompt S06-R13, o plano §8.3/§8.4
  e a sprint-02 coincidem; onde divergissem, valeria o documento do repo.
