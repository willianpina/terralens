# Escopo pós-inscrição (InovaCAR Desafio 3)

Itens **fora** da demo pública de 22/01/2027, mas alinhados ao plano do
produto e a `docs/decisao-publicacao-terralens.md`. Não são pré-requisito
da URL actual nem entram no vídeo de inscrição (`docs/demo-terralens.md`).

## Já entregue no repositório (merge deste épico)

- Painel municipal (**d3-3**), consulta (**d3-1**), triagem (**d3-2**) com
  snapshots reais (**Sorriso-MT** + **Rondonópolis-MT**), seletor de município
  (`GET /v1/municipios`) e governança de perguntas fora do escopo CAR.
- Modo público sem login; motor R13/T-12, coluna **`alertas_mapbiomas_validados`**
  e indício de área **>1%**; `GET /v1/imoveis/{cod}/alertas-mapbiomas`.
- Cobertura MapBiomas municipal em **dois** IBGE (Sorriso 02/12/2026; Rondonópolis 16/12/2026).
- Tema escuro/claro nas telas públicas (PR #19); UI painel/triagem (PRs **#25**, **#26**).
- Tradutor aberto **Ollama + `qwen2.5:14b`** medido em 18/12/2026 (`docs/avaliacao-nl.md`);
  README e matriz de custos consolidados (PR **#27**, commit `159b6a4`).
- S23 fechado: snapshot `2026-12-16`, k6 e `docs/escala.md` (PR **#24**).
- Acessibilidade WCAG 2.2 AA no código (`docs/acessibilidade.md`, Playwright axe/reflow).

**Na VM demo** ([`docs/publicacoes.md`](publicacoes.md), commit `6baae19` até
republicação): R13/T-12 na triagem ao vivo, indício na interface, página
`/terralens/acessibilidade.html` e barra de rolagem atualizada **só entram
após** merge deste épico e deploy conforme [`docs/publicar.md`](publicar.md)
(§2 re-ingestão `MAPBIOMAS_ID=2026-12-02`). Não tratar como “já ao vivo” no
vídeo de inscrição antes dessa republicação.

## Fase 2 — identidade e órgão (Gov.br)

- **Login Gov.br** para analistas de órgão ambiental: auditoria de *quem*
  perguntou, não substituto do segredo operacional (chave Maritaca).
- Piloto **B2G** com município ou órgão estadual/federal.
- Separar perfis *visitante público* vs *analista autenticado*; manter dados
  do snapshot como fonte única até política de refresh acordada.

## Fase 2 — operação e escala

- **Quota por IP** ou por utilizador autenticado (hoje o teto de
  `POST /v1/perguntar` é **global à instância**; em produção a demo fixa
  **20 por instância** (contador persistente até esgotar; não é reset diário)
  via `TERRALENS_PERGUNTAR_LIMITE=20` e `GET /v1/demo`; a cota por
  IP fica aqui).
- Monitorização externa (uptime, certificado TLS, alertas de erro 5xx).
- Pipeline de **atualização de snapshot** (nova data `SNAP_ID`) com ingestão
  reprodutível (`docs/publicar.md`), sem edição manual em `data/snapshots/`.

## Fase 2 — produto (só se o edital / piloto exigir)

- Choropleth municipal ou camadas extras **não** prometidas no Desafio 3
  actual.
- Sincronização automática com repositório externo (ex. Prumo Rural): o
  `carcore` deste repo é cópia fixa — ver `CARCORE_ORIGEM.md`.
- Score ou ranking de imóveis na triagem (explicitamente **fora** do desenho:
  triagem = fatos públicos, sem score).

## Prémio MapBiomas

Inscrição **enviada em 13/12/2026, 15:54 (Brasília)** — detalhes em [`docs/premio-mapbiomas.md`](premio-mapbiomas.md). Resultado do júri: julho/2027 (edital).

## Referências

- `docs/decisao-publicacao-terralens.md` — o que fica fora da internet hoje
- `docs/licencas-fontes.md` — atribuição MapBiomas e demais fontes
- `docs/publicacoes.md` — URL e commit da demo
