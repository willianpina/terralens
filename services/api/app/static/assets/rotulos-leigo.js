/* Rótulos para leigos: o motor mantém chaves do banco; a tela traduz. */
(function (global) {
  "use strict";

  var SOBREPOSICAO = {
    "TERRAS DA UNIÃO": "Terras da União",
    ASSENTAMENTOS: "Assentamentos da reforma agrária",
    "UNIDADE DE CONSERVAÇÃO": "Unidade de conservação",
    "ÁREAS EMBARGADAS SOBREPOSIÇÃO": "Área com embargo (sobreposição)"
  };

  var GRUPO_CONDICAO = {
    aguardando_analise: "aguardando análise",
    em_analise: "em análise",
    analisado_com_pendencias: "analisado, com pendências",
    analisado_aguardando_regularizacao: "analisado, aguardando regularização",
    analisado_em_conformidade: "analisado, em conformidade",
    em_regularizacao: "em regularização",
    cancelado: "cancelado"
  };

  var ROTULOS_FILTRO = {
    cod_municipio_ibge: "Município (IBGE)",
    condicao_grupo: "Grupo de condição",
    condicao_alterada_de: "Mudança de condição desde",
    condicao_alterada_ate: "Mudança de condição até",
    condicao: "Condição no Temas",
    condicao_wfs: "Condição no cadastro",
    status_imovel: "Situação do imóvel",
    tipo_imovel: "Tipo de imóvel",
    uf: "UF",
    tem_alerta_mapbiomas_desde: "Alerta MapBiomas desde",
    tem_app_a_recompor: "APP a recompor",
    sobreposicao_origem: "Sobreposição com",
    modulos_fiscais_min: "Módulos fiscais (mín.)",
    modulos_fiscais_max: "Módulos fiscais (máx.)",
    area_ha_min: "Área (mín., ha)",
    area_ha_max: "Área (máx., ha)",
    retificado_de: "Retificação desde",
    retificado_ate: "Retificação até",
    inscrito_de: "Inscrição desde",
    inscrito_ate: "Inscrição até",
    adesao_pra: "Adesão ao PRA",
    limite: "Limite"
  };

  var ROTULOS_FILTRO_LEIGO = {
    cod_municipio_ibge: "Município",
    condicao_grupo: "Situação (grupo)",
    condicao_alterada_de: "Mudou de condição desde",
    condicao_alterada_ate: "Mudou de condição até",
    condicao: "Condição cadastral",
    condicao_wfs: "Condição no cadastro",
    status_imovel: "Situação",
    tipo_imovel: "Tipo",
    tem_alerta_mapbiomas_desde: "Desmatamento MapBiomas desde",
    tem_app_a_recompor: "Área de preservação a recompor",
    sobreposicao_origem: "Coincide com",
    modulos_fiscais_min: "Tamanho (módulos, mín.)",
    modulos_fiscais_max: "Tamanho (módulos, máx.)",
    area_ha_min: "Área mínima (ha)",
    area_ha_max: "Área máxima (ha)",
    retificado_de: "Retificado desde",
    retificado_ate: "Retificado até",
    inscrito_de: "Inscrito desde",
    inscrito_ate: "Inscrito até",
    adesao_pra: "Adesão ao PRA",
    limite: "Limite de imóveis",
    uf: "Estado"
  };

  var ROTULOS_COLUNA = {
    cod_imovel: "Registro CAR",
    condicao_temas: "Condição cadastral",
    data_alteracao_condicao: "Última mudança",
    area_ha: "Área (ha)",
    modulos_fiscais: "Módulos fiscais",
    condicao_wfs: "Condição no cadastro",
    status_imovel: "Situação",
    uf: "Estado",
    cod_municipio_ibge: "Município"
  };

  /* Códigos oficiais status_imovel (Portaria MAPA 121/2021). */
  var STATUS_CADASTRO = {
    AT: "Ativo",
    PE: "Pendente",
    SU: "Suspenso",
    CA: "Cancelado"
  };

  var ROTULOS_FATO = {
    condicao_wfs: "Condição no cadastro",
    situacao_wfs: "Situação no cadastro",
    sobreposicoes_csv: "Coincidências de perímetro",
    embargo_sicar_area_ha: "Embargo no cadastro (área)",
    termos_ibama_relacao_geometrica: "Termos IBAMA (cruzamento)",
    termos_ibama_localizacao_aproximada: "Termos IBAMA (aproximação)",
    prodes_2020_2025_poligonos_intersectantes: "Desmatamento PRODES (2020–2025)",
    deter_2024_2026_desmatamento_intersectante: "Alertas DETER (2024–2026)",
    app_a_recompor_ha: "Área de preservação a recompor",
    alertas_mapbiomas_validados: "Alertas MapBiomas (validados)",
    indicio_outra_versao_car: "Indício de outra versão do CAR",
    data_corte_usada: "Data de corte DETER"
  };

  function textoValor(valor) {
    if (valor === null || valor === undefined || valor === "") return "não informado";
    if (Array.isArray(valor)) return valor.join(", ");
    if (typeof valor === "boolean") return valor ? "sim" : "não";
    return String(valor);
  }

  function legivelSobreposicao(nome) {
    return SOBREPOSICAO[nome] || nome;
  }

  function legivelSituacaoCadastro(codigo) {
    var c = String(codigo || "").trim().toUpperCase();
    if (!c) return "não informado";
    if (STATUS_CADASTRO[c]) return STATUS_CADASTRO[c];
    return String(codigo).trim();
  }

  function legivelCondicaoCadastro(texto) {
    var t = String(texto || "").trim();
    if (!t || t === "não informado") return "não informado";
    var cod = t.toUpperCase();
    if (STATUS_CADASTRO[cod]) return STATUS_CADASTRO[cod];
    var n = t.toLowerCase();
    if (n.indexOf("cancelado") >= 0) {
      return n.indexOf("judicial") >= 0
        ? "Cancelado · judicial"
        : "Cancelado · administrativa";
    }
    if (n.indexOf("aguardando análise") >= 0) return "Aguardando análise";
    if (n.indexOf("aguardando regularização") >= 0) return "Aguarda regularização";
    if (n.indexOf("aguardando atendimento") >= 0) return "Aguarda notificação";
    if (n.indexOf("em conformidade") >= 0) return "Em conformidade";
    if (n.indexOf("em regularização") >= 0) return "Em regularização";
    if (n.indexOf("em análise") >= 0) return "Em análise";
    return t;
  }

  function legivelValorFato(tipo, valor) {
    if (tipo === "situacao_wfs") return legivelSituacaoCadastro(valor);
    if (tipo === "condicao_wfs") return legivelCondicaoCadastro(valor);
    return textoValor(valor);
  }

  function legivelValorFiltro(campo, valor) {
    if (campo === "condicao_grupo") {
      return GRUPO_CONDICAO[valor] || textoValor(valor);
    }
    if (campo === "sobreposicao_origem" && Array.isArray(valor)) {
      return valor.map(legivelSobreposicao).join(", ");
    }
    if (campo === "tem_app_a_recompor" && typeof valor === "boolean") {
      return valor ? "com área a recompor" : "sem área a recompor";
    }
    return textoValor(valor);
  }

  function rotuloFiltro(campo) {
    return ROTULOS_FILTRO_LEIGO[campo] || ROTULOS_FILTRO[campo] || campo;
  }

  function rotuloColuna(campo) {
    return ROTULOS_COLUNA[campo] || campo;
  }

  function rotuloFato(tipo) {
    return ROTULOS_FATO[tipo] || tipo;
  }

  function humanizarConsultaExplicada(linhas) {
    return (linhas || []).map(function (linha) {
      var s = String(linha);
      Object.keys(SOBREPOSICAO).forEach(function (chave) {
        s = s.split(chave).join(legivelSobreposicao(chave));
      });
      s = s.replace(/^sobreposição:/i, "Coincide com:");
      s = s.replace(/^com APP a recompor/i, "Com área de preservação a recompor");
      s = s.replace(/^sem APP a recompor/i, "Sem área de preservação a recompor");
      s = s.replace(/alerta MapBiomas desde/i, "desmatamento MapBiomas desde");
      return s;
    });
  }

  global.TerralensLeigo = {
    legivelSobreposicao: legivelSobreposicao,
    legivelSituacaoCadastro: legivelSituacaoCadastro,
    legivelCondicaoCadastro: legivelCondicaoCadastro,
    legivelValorFato: legivelValorFato,
    legivelValorFiltro: legivelValorFiltro,
    rotuloFiltro: rotuloFiltro,
    rotuloColuna: rotuloColuna,
    rotuloFato: rotuloFato,
    humanizarConsultaExplicada: humanizarConsultaExplicada,
    grupoCondicao: function (chave) {
      return GRUPO_CONDICAO[chave] || chave;
    }
  };
})(typeof window !== "undefined" ? window : globalThis);