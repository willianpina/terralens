/* Rótulos para leigos: o motor mantém chaves do banco; a tela traduz. */
(function (global) {
  "use strict";
  var CHAVE_TECNICO = "terralens-modo-tecnico";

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

  var ROTULOS_COLUNA_TECNICO = {
    cod_imovel: "cod_imovel",
    condicao_temas: "condicao_temas",
    data_alteracao_condicao: "data_alteracao_condicao",
    area_ha: "area_ha",
    modulos_fiscais: "modulos_fiscais",
    condicao_wfs: "condicao_wfs",
    status_imovel: "status_imovel",
    uf: "uf",
    cod_municipio_ibge: "cod_municipio_ibge"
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

  var ROTULOS_FATO_TECNICO = {
    condicao_wfs: "condicao_wfs [S1]",
    situacao_wfs: "situacao_wfs [S1]",
    sobreposicoes_csv: "sobreposicoes_csv [S2]",
    embargo_sicar_area_ha: "embargo_sicar_area_ha [S2]",
    termos_ibama_relacao_geometrica: "termos_ibama_relacao_geometrica [I]",
    termos_ibama_localizacao_aproximada: "termos_ibama_localizacao_aproximada [I]",
    prodes_2020_2025_poligonos_intersectantes: "PRODES polígonos [P]",
    deter_2024_2026_desmatamento_intersectante: "DETER alertas [D]",
    app_a_recompor_ha: "app_a_recompor_ha [S1]",
    alertas_mapbiomas_validados: "alertas_mapbiomas_validados [MB]",
    indicio_outra_versao_car: "indicio_outra_versao_car [MB]",
    data_corte_usada: "data_corte_usada [D]"
  };

  function modoTecnico() {
    if (/[?&]tecnico=1(?:&|$)/.test(global.location.search)) return true;
    if (/[?&]tecnico=0(?:&|$)/.test(global.location.search)) return false;
    try {
      return global.localStorage.getItem(CHAVE_TECNICO) === "1";
    } catch (e) {
      return false;
    }
  }

  function alternarModoTecnico() {
    try {
      global.localStorage.setItem(CHAVE_TECNICO, modoTecnico() ? "0" : "1");
    } catch (e) {
      /* ignore */
    }
    global.location.reload();
  }

  function textoValor(valor) {
    if (valor === null || valor === undefined || valor === "") return "não informado";
    if (Array.isArray(valor)) return valor.join(", ");
    if (typeof valor === "boolean") return valor ? "sim" : "não";
    return String(valor);
  }

  function legivelSobreposicao(nome) {
    return SOBREPOSICAO[nome] || nome;
  }

  function legivelValorFiltro(campo, valor) {
    if (campo === "condicao_grupo") {
      return GRUPO_CONDICAO[valor] || textoValor(valor);
    }
    if (campo === "sobreposicao_origem" && Array.isArray(valor)) {
      return valor.map(legivelSobreposicao).join(", ");
    }
    if (campo === "tem_app_a_recompor" && typeof valor === "boolean" && !modoTecnico()) {
      return valor ? "com área a recompor" : "sem área a recompor";
    }
    return textoValor(valor);
  }

  function rotuloFiltro(campo) {
    if (modoTecnico()) return ROTULOS_FILTRO[campo] || campo;
    return ROTULOS_FILTRO_LEIGO[campo] || ROTULOS_FILTRO[campo] || campo;
  }

  function rotuloColuna(campo) {
    if (modoTecnico()) return ROTULOS_COLUNA_TECNICO[campo] || campo;
    return ROTULOS_COLUNA[campo] || campo;
  }

  function rotuloFato(tipo) {
    if (modoTecnico()) return ROTULOS_FATO_TECNICO[tipo] || tipo;
    return ROTULOS_FATO[tipo] || tipo;
  }

  function humanizarConsultaExplicada(linhas) {
    if (modoTecnico()) return linhas || [];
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

  function aplicarCabecalhosTabela(tabela) {
    if (!tabela) return;
    tabela.querySelectorAll("th[data-leigo]").forEach(function (th) {
      var leigo = th.getAttribute("data-leigo") || th.textContent;
      var tecnico = th.getAttribute("data-tecnico") || leigo;
      th.textContent = modoTecnico() ? tecnico : leigo;
    });
  }

  function atualizarBotaoTecnico(id) {
    var btn = global.document.getElementById(id);
    if (!btn) return;
    btn.hidden = false;
    btn.textContent = modoTecnico() ? "Ver linguagem simples" : "Ver termos técnicos";
    btn.setAttribute(
      "aria-pressed",
      modoTecnico() ? "true" : "false"
    );
  }

  function initToggle(idBotao) {
    atualizarBotaoTecnico(idBotao);
    var btn = global.document.getElementById(idBotao);
    if (btn) btn.addEventListener("click", alternarModoTecnico);
  }

  global.TerralensLeigo = {
    modoTecnico: modoTecnico,
    alternarModoTecnico: alternarModoTecnico,
    legivelSobreposicao: legivelSobreposicao,
    legivelValorFiltro: legivelValorFiltro,
    rotuloFiltro: rotuloFiltro,
    rotuloColuna: rotuloColuna,
    rotuloFato: rotuloFato,
    humanizarConsultaExplicada: humanizarConsultaExplicada,
    aplicarCabecalhosTabela: aplicarCabecalhosTabela,
    initToggle: initToggle,
    grupoCondicao: function (chave) {
      return GRUPO_CONDICAO[chave] || chave;
    }
  };
})(typeof window !== "undefined" ? window : globalThis);