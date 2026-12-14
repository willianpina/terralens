# 9º Prêmio MapBiomas — Terralens

## Inscrição enviada

| Campo | Valor |
| --- | --- |
| **Data e hora** | **13/12/2026, 15:54** (horário de Brasília) |
| **Edição** | 9ª Edição Prêmio MapBiomas |
| **Estado** | Inscrição **concluída** no portal oficial (formulário + anexos conforme edital) |

Este ficheiro passa a ser **registo histórico** do envio e referência para o júri
(repositório, demo, licenças). O prazo limite do edital (**31/01/2027**) deixou
de ser meta de trabalho do projeto; o próximo marco relevante é o **resultado**
(julho/2027, conforme edital).

Actualizar aqui apenas se houver **retificação** pedida pela organização ou nova
republicação da demo que o júri deva consultar (commit + `docs/publicacoes.md`).

---

## Arquivo: preparação da inscrição (pré-envio)

Texto abaixo descreve como o PDF e os anexos foram montados (máx. **10.000 palavras**
no corpo, item 4.1.3–4.1.4 do edital).

**Edital oficial (9ª edição):**
[Edital 9ª Edição Prêmio MapBiomas (PT)](https://brasil.mapbiomas.org/wp-content/uploads/sites/3/2026/08/Edital-9a-Edicao-Premio-MapBiomas-PT.pdf)

**FAQ:** [Perguntas frequentes](https://brasil.mapbiomas.org/wp-content/uploads/sites/3/2026/08/9a-ED-PREMIO-MAPBIOMAS-PERGUNTAS-FREQUENTES-PT.pdf)

**Formulário:** portal indicado em [brasil.mapbiomas.org/premio-mapbiomas](https://brasil.mapbiomas.org/premio-mapbiomas/) (inscrição 100% online, gratuita).

## Categorias sugeridas para o Terralens

Marcar no formulário conforme o ângulo do texto (podem ser cumulativas com a
Categoria Geral, ver edital §3.3):

| Categoria (edital) | Porquê Terralens |
| --- | --- |
| **Destaque aplicações em políticas públicas** | Leitura CAR + alertas validados para triagem municipal (sem parecer automático) |
| **Especial ações de combate ao desmatamento** | Uso do **MapBiomas Alerta** (R13) cruzado ao CAR na triagem e no painel |
| Categoria Geral | Inovação técnica + código aberto |

Confirmar elegibilidade e campos obrigatórios no PDF do edital antes de enviar.

## Checklist de envio (item 4.1.3) — concluído em 13/12/2026

- [x] Formulário online completo (dados do autor responsável e do trabalho)
- [x] **PDF do trabalho** (≤ 10.000 palavras no corpo — ver regras de contagem abaixo)
- [x] **Código público** ou anexo: repositório Terralens (Apache-2.0) com `packages/carcore` e `services/api`
- [x] **Anexo I** — declaração assinada (PDF separado; assinatura digital aceite)
- [x] URL da demo e commit registados (`docs/publicacoes.md`)
- [x] Citação **MapBiomas Alerta, CC BY 4.0** (`docs/licencas-fontes.md`)

**Não conta na contagem de 10k:** anexos suplementares, scripts, capa/autores, resumo, referências, numeração de páginas (edital 4.1.4).

## Anexo I — modelo (preencher e assinar)

Texto conforme edital; gerar PDF e enviar no formulário.

```
Eu, [NOME COMPLETO DO AUTOR RESPONSÁVEL PELA SUBMISSÃO] venho por meio desta
autorizar a submissão do trabalho intitulado [TÍTULO DO TRABALHO] à 9ª Edição
do Prêmio MapBiomas. Declaro que todos os demais autores estão de acordo com
a submissão do trabalho e com os requisitos e disposições do edital deste prêmio.

Data: ___/___/______

Nome e assinatura do autor responsável pela submissão:

___________________________________
```

## Esqueleto do PDF (trabalho não académico / políticas públicas)

Orçamento indicativo de palavras no **corpo** (ajustar para ficar ≤ 10.000).
Título provisório: *Terralens: consulta e triagem municipal sobre CAR com alertas
MapBiomas Alerta validados*.

| § | Conteúdo sugerido | Palavras (meta) |
| --- | --- | --- |
| 1. Introdução e relevância | Desafio InovaCAR D03; problema da leitura CAR + desmatamento; uso do MapBiomas Alerta | 800–1.200 |
| 2. Objetivos | Consulta em linguagem natural, painel municipal, triagem imóvel a imóvel com T-12 | 400–600 |
| 3. Dados MapBiomas utilizados | Snapshot `2026-12-02`, API GraphQL congelada; totais municipais vs R13 por imóvel; CC BY 4.0 | 1.000–1.500 |
| 4. Materiais e métodos | Ingestão DuckDB (`--mapbiomas`), regra R13 (`docs/regra-r13.md`), cláusula área >1%, contagem por `alertCode` | 1.500–2.200 |
| 5. Arquitetura e código | `carcore.consulta`, API FastAPI, telas d3; modo público; link GitHub | 1.000–1.500 |
| 6. Resultados | Demo Sorriso-MT: painel, pergunta NL, triagem com coluna `[MB]`; figuras (capturas) | 1.500–2.500 |
| 7. Impactos e limites | Não é parecer do órgão; sem score; `nao_consultado` honesto; Gov.br pós-inscrição | 800–1.200 |
| 8. Conclusão e perspectivas | Replicação com novo snapshot; Prêmio + InovaCAR | 400–600 |

**Fora do corpo (não contam):** resumo (~250 palavras), referências, anexos
(capturas de tela, tabela de endpoints, trecho de citação MapBiomas).

## Evidências no repositório (copiar/citar no PDF)

| Tema | Onde |
| --- | --- |
| Regra R13 e T-12 | `docs/regra-r13.md`, `packages/carcore/carcore/fatos/r13_mapbiomas.py` |
| Triagem UI coluna MapBiomas | `services/api/app/static/triagem.html`, `docs/tela-terralens.md` |
| Licença e citação | `docs/licencas-fontes.md`, `data/snapshots/2026-12-02/manifest.json` |
| Demo e deploy | `README.md`, `docs/publicar.md`, `docs/demo-terralens.md` |
| Testes / reprodutibilidade | `packages/carcore/tests/test_r13_mapbiomas_s06.py`, `services/api/e2e/axe-a11y.spec.ts` |

## Cronograma (edital)

| Marco | Data |
| --- | --- |
| Inscrição Terralens | **13/12/2026, 15:54 (Brasília)** |
| Inscrições (edital) | até 31/01/2027 *(outros concorrentes)* |
| Resultado | julho/2027 (conforme edital) |

## Pós-envio (InovaCAR / demo)

1. Republicar demo com painel d3-3 e T-12 conforme `docs/checklist-fechamento-d03.md` e `docs/publicar.md`.
2. Vídeo InovaCAR opcional: `docs/demo-terralens.md` (≤ 3 min).
3. Manter `docs/publicacoes.md` alinhado ao commit e DuckDB que o júri visitar.

## Referências cruzadas

- `docs/pos-inscricao.md` — o que fica para depois da inscrição InovaCAR
- `docs/licencas-fontes.md` — atribuição obrigatória MapBiomas
- `docs/terralens-s06.md` — decisões técnicas S06
