/* Agrupa fonte_snapshot (API) em famílias legíveis; ignora artefatos internos. */
(function (global) {
  "use strict";

  var ORDEM = [
    "CAR (SICAR/WFS)",
    "Temas e sobreposição",
    "MapBiomas Alerta",
    "IBAMA",
    "INPE (PRODES/DETER)"
  ];

  function rotuloFamilia(nome) {
    var n = String(nome || "").toLowerCase();
    if (!n) return null;
    if (n.indexOf("mapbiomas") >= 0) return "MapBiomas Alerta";
    if (n.indexOf("temas") >= 0 || n.indexOf("sobrep") >= 0) {
      return "Temas e sobreposição";
    }
    if (n.indexOf("ibama") >= 0 || n.indexOf("embargo") >= 0) return "IBAMA";
    if (
      n.indexOf("prodes") >= 0 ||
      n.indexOf("deter") >= 0 ||
      n.indexOf("deforestation") >= 0 ||
      n.indexOf("tb_yearly") >= 0 ||
      n.indexOf("tb_mun") >= 0
    ) {
      return "INPE (PRODES/DETER)";
    }
    if (
      n.indexOf("imoveis") >= 0 ||
      n.indexOf("sicar") >= 0 ||
      n.indexOf("wfs") >= 0
    ) {
      return "CAR (SICAR/WFS)";
    }
  /* métricas, triagem editorial, limite municipal — não entram no chip do cabeçalho */
    if (
      n.indexOf("metricas") >= 0 ||
      n.indexOf("triagem-publica") >= 0 ||
      n.indexOf("app_recompor") >= 0
    ) {
      return null;
    }
    return null;
  }

  function formatarLinhaVersoesFontes(fontes) {
    if (!fontes || !fontes.length) return "não informado";
    var formatar = global.TerralensDatas && global.TerralensDatas.formatarDataBr;
    var porFamilia = {};
    for (var i = 0; i < fontes.length; i++) {
      var f = fontes[i];
      var familia = rotuloFamilia(f.nome);
      if (!familia) continue;
      var data = formatar ? formatar(f.versao_do_dado) : String(f.versao_do_dado || "");
      if (!porFamilia[familia]) porFamilia[familia] = {};
      porFamilia[familia][data] = true;
    }
    var partes = [];
    function empurrar(familia) {
      if (!porFamilia[familia]) return;
      var datas = Object.keys(porFamilia[familia]).sort();
      partes.push(familia + ": " + datas.join(", "));
    }
    for (var j = 0; j < ORDEM.length; j++) empurrar(ORDEM[j]);
    if (!partes.length) return "não informado";
    return partes.join(" · ");
  }

  function aplicarTagVersoesFontes(el, fontes, rotulo) {
    if (!el) return;
    var texto = formatarLinhaVersoesFontes(fontes);
    var prefixo = rotulo || "Snapshots dos dados";
    el.textContent = prefixo + ": " + texto;
    el.title = el.textContent;
  }

  global.TerralensFontes = {
    rotuloFamilia: rotuloFamilia,
    formatarLinhaVersoesFontes: formatarLinhaVersoesFontes,
    aplicarTagVersoesFontes: aplicarTagVersoesFontes
  };
})(typeof window !== "undefined" ? window : globalThis);