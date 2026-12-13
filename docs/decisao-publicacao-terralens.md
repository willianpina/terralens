# Decisão: publicação da Terralens (04/12/2026)

**Decisão do mantenedor:** seguir a orientação do Product Manager —
publicar a superfície de demonstração **sem login**; manter a área
Administrativa **fora da internet**; **Gov.br fica para pós-inscrição
/ Fase 2**, não é pré-requisito da demo pública.

## Porquê

A área Administrativa (`/terralens/admin.html` e
`/v1/admin/tradutor*`) **não tem autenticação** e permite lançar e
trocar a chave da Maritaca. Expor isso na internet seria deixar
qualquer pessoa com o link alterar ou ler o estado operacional do
tradutor. Fechar essa superfície à internet é correcto.

O login Gov.br resolve **identidade perante o Estado** (analista de
órgão, auditoria de quem perguntou). A dívida actual é **proteger um
segredo de operação** (chave da API). Misturar os dois até 22/01
trocaria um risco controlado (admin privado) por um risco de prazo
(integração IdP).

## Contrato de publicação

| Superfície | Na internet? | Autenticação |
|---|---|---|
| Consulta, painel, triagem, documentação da API de leitura (`/terralens/api/`) | Sim | Nenhuma (dados públicos do snapshot) |
| Administração (fornecedor, modelo, chave) | **Não** | Ambiente local / rede privada; inexistente no deploy público |
| Login Gov.br | Não nesta fase | Pós-inscrição / piloto B2G com órgão |

## Consequências técnicas (entregues em 04/12/2026)

1. `TERRALENS_MODO_PUBLICO=1` — `/terralens/admin.html` e
   `/v1/admin/*` respondem **404**; a navegação esconde o ícone Admin.
2. Chave da Maritaca: no host público **só**
   `TERRALENS_MARITACA_API_KEY` (o ficheiro `terralens-segredos.json`
   é ignorado com `TERRALENS_MODO_PUBLICO=1`); em local, ficheiro da
   tela Admin ou a mesma variável.
3. Teto só em `POST /v1/perguntar` (caminho pago): defeito **20** no
   modo público (`TERRALENS_PERGUNTAR_LIMITE` para alterar). Filtros,
   painel, triagem e mapa **não** contam. Contador em
   `terralens-perguntar-contador.json`; esgotado → HTTP 429.
4. `GET /v1/demo` expõe `modo_publico` e restantes do teto (sem
   segredos). No modo público `/docs`, `/redoc` e `/openapi.json`
   **dinâmicos** ficam desligados; a vitrine serve **documentação
   estática** em `/terralens/api/` (`openapi-leitura.json` sem rotas
   `/v1/admin/*`). Regenerar com
   `python services/api/scripts/exportar_openapi_leitura.py` quando a
   API mudar.
5. Gov.br fica para pós-inscrição / piloto B2G.

Custo de referência do teto: 20 × R$ 0,0085 ≈ **R$ 0,17** (sabia-4,
medição de 03/12/2026).

## O que isto não decide ainda

- Host concreto (VM Oracle Always Free, outro) — ainda W4 / URL e data
  na ficha.
- Monitor externo e quota por IP (hoje o teto é global da instância).
