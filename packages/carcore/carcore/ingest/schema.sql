-- Esquema carcore (DuckDB spatial). SRID assume 4674 quando a fonte não declara.

CREATE TABLE IF NOT EXISTS fonte_snapshot (
  id VARCHAR PRIMARY KEY,
  fonte VARCHAR NOT NULL,
  url VARCHAR,
  baixado_em TIMESTAMP,
  sha256 VARCHAR,
  bytes BIGINT,
  linhas BIGINT,
  http_status INTEGER,
  parametros VARCHAR,
  licenca VARCHAR,
  etag VARCHAR,
  last_modified VARCHAR,
  data_referencia_publicador VARCHAR,
  modo VARCHAR NOT NULL, -- snapshot | ao_vivo
  versao_pipeline VARCHAR,
  tamanho_bytes BIGINT,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS municipio (
  cod_municipio_ibge VARCHAR PRIMARY KEY,
  nome VARCHAR NOT NULL,
  uf VARCHAR
);

CREATE TABLE IF NOT EXISTS imovel (
  cod_imovel VARCHAR PRIMARY KEY,
  uf VARCHAR,
  cod_municipio_ibge VARCHAR NOT NULL,
  status_imovel VARCHAR,
  condicao VARCHAR,
  area_ha DOUBLE,
  m_fiscal DOUBLE,
  tipo_imovel VARCHAR,
  dat_criacao TIMESTAMPTZ,
  data_atualizacao TIMESTAMPTZ,
  geom GEOMETRY,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS imovel_temas (
  registro_car VARCHAR PRIMARY KEY,
  situacao_cadastro VARCHAR,
  condicao_cadastro VARCHAR,
  condicao_cadastro_normalizada VARCHAR,
  data_inscricao TIMESTAMP,
  data_alteracao_condicao TIMESTAMP,
  data_ultima_retificacao TIMESTAMP,
  modulos_fiscais DOUBLE,
  tipo_imovel_rural VARCHAR,
  solicitacao_adesao_pra VARCHAR,
  area_do_imovel DOUBLE,
  area_liquida DOUBLE,
  area_remanescente_vegetacao_nativa DOUBLE,
  area_reserva_legal_proposta DOUBLE,
  area_reserva_legal_averbada DOUBLE,
  area_reserva_legal_aprovada_nao_averbada DOUBLE,
  area_preservacao_permanente DOUBLE,
  area_uso_restrito DOUBLE,
  area_rural_consolidada DOUBLE,
  area_servidao_administrativa DOUBLE,
  area_pousio DOUBLE,
  lat DOUBLE,
  lon DOUBLE,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS sobreposicao (
  id BIGINT PRIMARY KEY,
  registro_car VARCHAR,
  origem VARCHAR,
  descricao VARCHAR,
  area_conflito_ha DOUBLE,
  percentual DOUBLE,
  data_processamento TIMESTAMP,
  indicio_inconsistencia VARCHAR,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS tema_geom (
  id BIGINT PRIMARY KEY,
  cod_imovel VARCHAR,
  camada VARCHAR,
  atributos VARCHAR,
  geom GEOMETRY,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS embargo_ibama (
  num_tad VARCHAR,
  ser_tad VARCHAR,
  dat_embargo VARCHAR,
  sit_cancelado VARCHAR,
  sit_desembargo VARCHAR,
  dat_desembargo VARCHAR,
  cod_municipio VARCHAR,
  uf VARCHAR,
  qtd_area_embargada DOUBLE,
  tipo_area VARCHAR,
  geom_area_embargada VARCHAR,
  num_latitude_tad DOUBLE,
  num_longitude_tad DOUBLE,
  tipo_geom VARCHAR,
  geom GEOMETRY,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS desmatamento_inpe (
  id VARCHAR PRIMARY KEY,
  produto VARCHAR,
  bioma VARCHAR,
  classe VARCHAR,
  ano INTEGER,
  data_imagem DATE,
  area_ha DOUBLE,
  geom GEOMETRY,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS fonte_saude (
  fonte VARCHAR PRIMARY KEY,
  testado_em TIMESTAMP,
  ok BOOLEAN,
  detalhe VARCHAR,
  latencia_ms INTEGER
);

CREATE TABLE IF NOT EXISTS imovel_fato (
  cod_imovel VARCHAR,
  tipo_fato VARCHAR,
  valor VARCHAR,
  unidade VARCHAR,
  fonte VARCHAR,
  data_fonte VARCHAR,
  snapshot_ids VARCHAR, -- JSON array
  regra VARCHAR,
  PRIMARY KEY (cod_imovel, tipo_fato, regra)
);

CREATE TABLE IF NOT EXISTS ingest_stats (
  chave VARCHAR PRIMARY KEY,
  valor BIGINT
);

CREATE TABLE IF NOT EXISTS municipio_painel_agregado (
  cod_municipio_ibge VARCHAR NOT NULL,
  snapshot_id VARCHAR NOT NULL,
  payload VARCHAR NOT NULL,
  PRIMARY KEY (cod_municipio_ibge, snapshot_id)
);

CREATE TABLE IF NOT EXISTS imovel_r3 (
  cod_imovel VARCHAR PRIMARY KEY,
  divergencia_fontes BOOLEAN,
  sem_dados_temas BOOLEAN,
  status VARCHAR,
  rotulo_wfs VARCHAR,
  rotulo_temas VARCHAR,
  rotulo_temas_normalizado VARCHAR,
  rotulo_escolhido VARCHAR,
  fonte_frase VARCHAR,
  empate_datas BOOLEAN,
  data_wfs VARCHAR,
  data_temas VARCHAR,
  regra VARCHAR NOT NULL,
  snapshot_ids VARCHAR NOT NULL,
  snapshot_id VARCHAR NOT NULL
);

-- MapBiomas Alerta (R13, snapshot congelado 2026-12-02, sem geometria).
CREATE TABLE IF NOT EXISTS alerta_mapbiomas (
  alert_code BIGINT PRIMARY KEY,
  detected_at DATE,
  published_at DATE,
  status_at DATE,
  area_ha DOUBLE,
  sources VARCHAR,
  status_name VARCHAR,
  deforestation_classes VARCHAR,
  republished BOOLEAN,
  datum VARCHAR,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS alerta_mapbiomas_imovel (
  cod_imovel VARCHAR NOT NULL,
  alert_code BIGINT NOT NULL,
  alert_area_in_car_ha DOUBLE,
  snapshot_id VARCHAR NOT NULL,
  PRIMARY KEY (cod_imovel, alert_code)
);

-- Origem «ficheiro do município»: alert_code que estão em
-- mapbiomas_alerta_municipio_*.json (um alerta pode estar nos dois
-- ficheiros; estar aqui é o que conta, não a ausência no de referência).
-- A chave identifica o recorte (snapshot, município, alerta): totais
-- públicos filtram sempre por município e snapshot.
CREATE TABLE IF NOT EXISTS alerta_mapbiomas_municipio (
  alert_code BIGINT NOT NULL,
  cod_municipio_ibge VARCHAR NOT NULL,
  snapshot_id VARCHAR NOT NULL,
  PRIMARY KEY (snapshot_id, cod_municipio_ibge, alert_code)
);

CREATE TABLE IF NOT EXISTS mapbiomas_cobertura (
  cod_municipio_ibge VARCHAR,
  territory_id BIGINT,
  cod_imovel VARCHAR,
  resposta_api VARCHAR,
  snapshot_id VARCHAR NOT NULL,
  data_acesso VARCHAR
);

CREATE TABLE IF NOT EXISTS mapbiomas_imovel (
  cod_imovel VARCHAR PRIMARY KEY,
  area_ha DOUBLE,
  snapshot_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS app_recompor (
  cod_imovel VARCHAR PRIMARY KEY,
  area_ha DOUBLE,
  feicoes DOUBLE,
  snapshot_id VARCHAR NOT NULL
);

-- Áreas protegidas do recorte de campo (IBRAM FeatureServer).
CREATE TABLE IF NOT EXISTS area_protegida (
  id VARCHAR PRIMARY KEY,
  camada VARCHAR,
  categoria_manejo_sigla VARCHAR,
  geom GEOMETRY,
  snapshot_id VARCHAR NOT NULL
);
