# Regra R13 — MapBiomas Alerta

Definição da R13 (linha R13 do §8.3 do plano `plano/plano-inovacar.md`, texto literal):

| R13 MapBiomas Alerta | Só `statusName = "published"`. Na ficha, lista por alerta (`alertCode`, `detectedAt`, `publishedAt`, `alertAreaInCar`, `sources`); a frase do produtor diz a **quantidade**, sem somar áreas. **Nunca somar nem deduplicar contra PRODES/DETER** (R12). Em totais, cada `alertCode` conta uma vez sobre a união dos imóveis. Data de corte (R7) sobre `detectedAt`. Se a área do imóvel no Alerta diferir mais de 1% da área do WFS, mostrar o indício de outra versão do CAR. Sem alerta: "nenhum alerta validado do MapBiomas Alerta para este CAR até dd/mm/aaaa" (nunca "sem desmatamento"). Código ausente: "não encontrado no MapBiomas Alerta". Should na sprint-02, com fallback na Fatia B da sprint-05 |

## Como esta rodada aplica a R13

- Funções puras em `carcore/fatos/r13_mapbiomas.py` sobre as tabelas
  `alerta_mapbiomas`, `alerta_mapbiomas_imovel` e `mapbiomas_cobertura`
  (snapshot congelado de 2026-12-02, sem rede e sem geometria).
- Contagem por `alertCode` único; a quantidade desde o corte usa o corte
  R7 (`detectedAt` ≥ 2024-01-01, de `meta_corte()`).
- `sem_alertas` só para imóvel coberto; fora da cobertura, `nao_consultado`.
- Citação onde o resultado usar a fonte: "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" (data lida do manifest/cobertura, não escrita à mão no código de consulta).

## Cláusula de área (> 1%)

Quando o DuckDB tem `imovel.area_ha` (WFS ingerido) e `mapbiomas_imovel.area_ha`
(`areaHa` da consulta `ruralProperty` no snapshot `2026-12-02`), a função
`indicio_outra_versao_car` / o campo `indicio_outra_versao_car` em
`alertas_do_imovel` expõe o texto fixo do indício se a diferença relativa
à área WFS for **maior que 1%**. Sem uma das áreas, não se inventa indício.
Prova: `packages/carcore/tests/test_r13_mapbiomas_s06.py` (áreas reais do
WFS de Sorriso e snapshot MapBiomas congelado).
