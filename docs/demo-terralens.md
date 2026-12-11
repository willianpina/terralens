# Roteiro de vídeo — Terralens (≤ 3 minutos)

Demo do **Desafio 3 InovaCAR**: três superfícies com dados **reais** do snapshot
(município **Sorriso / MT**, IBGE `5107925`). Gravar na URL pública ou em local
com o mesmo DuckDB ingerido (ver `docs/publicar.md`).

**Duração alvo:** 2 min 45 s – 3 min 00 s.

## Antes de gravar

1. Confirmar `GET /v1/demo` → `modo_publico: true` (se for a URL pública).
2. Re-ingestão com MapBiomas se a triagem ainda não mostrar **T-12** / coluna
   `[MB]` (`MAPBIOMAS_ID=2026-12-02` em `docs/publicar.md`).
3. Tradutor Maritaca com chave válida (ou Ollama só em ambiente local).
4. Resolução **1280×720** ou **1920×1080**; zoom do browser **100%**.

## O que **não** mostrar neste vídeo

- **APA Dunas** / lote R10 com 17 códigos UC: existe no snapshot para prova
  técnica, mas **não** é fluxo normal da inscrição. Não filtrar por “APA Dunas”,
  não abrir triagem só com esses códigos, não apresentar como caso de uso
  principal.
- Área Administrativa, `/docs` OpenAPI (404 no modo público).
- Perguntas inventadas que não correspondam ao filtro devolvido pela API.

## Roteiro (fala sugerida + ecrã)

| Tempo | Onde | O que fazer / dizer |
| --- | --- | --- |
| **0:00–0:45** | `/terralens/` (painel **d3-3**) | Abrir o painel de Sorriso. Mencionar aviso fixo: leitura de bases públicas, não é parecer do órgão. Destacar KPIs WFS/Temas, distribuição de condição, série 2026 e bloco MapBiomas municipal (totais com citação). Opcional: mapa amostra com perímetros reais. |
| **0:45–1:50** | `/terralens/consulta.html` (**d3-1**) | Pergunta em português (copiar ou parafrasear): *“Quais imóveis com pendências neste município mudaram de condição em 2026?”* Clicar **Consultar dados**. Mostrar chips do filtro traduzido, KPIs, mapa com resultado e tabela. Abrir **Como a resposta foi obtida** (filtro + fontes). |
| **1:50–2:35** | `/terralens/triagem.html` (**d3-2**) | Explicar triagem imóvel a imóvel (R3, sobreposições, embargo, PRODES, DETER, APP…). Apontar coluna **alertas MapBiomas validados [MB]** e rastreabilidade CC BY 4.0. Selecionar uma linha e ler um facto no painel lateral. |
| **2:35–2:55** | Triagem | Clicar exportar **CSV** / descarregar lote. Mencionar que o ficheiro espelha `GET /v1/triagem` (sem score, só fatos públicos). |
| **2:55–3:00** | Qualquer tela ou URL | Fecho: “Terralens — consulta, painel e triagem sobre CAR e MapBiomas; dados do snapshot; código Apache-2.0.” Mostrar URL ou `docs/publicacoes.md`. |

## Pergunta de reserva (se a Maritaca falhar)

Usar **filtros estruturados** na mesma página: município Sorriso, condição
*analisado com pendências*, alteração de condição entre `2026-01-01` e
`2026-12-31`, botão **Consultar com estes filtros** — sem depender do tradutor.

## Checklist pós-gravação

- [ ] Áudio sem dados pessoais de titular CAR.
- [ ] Nenhum frame com chave API ou ecrã Admin.
- [ ] Fluxo sem APA Dunas como exemplo principal.
- [ ] Duração ≤ 3 minutos.

## Referências

- `docs/tela-terralens.md` — descrição das telas d3-*
- `docs/publicacoes.md` — URL e commit da demo
- `docs/acessibilidade.md` — declaração WCAG (opcional mencionar em anexo)
