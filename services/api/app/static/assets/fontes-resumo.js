/* Agrupa fonte_snapshot (API) numa linha legível com DD-MM-AAAA. */
(function (global) {
  "use strict";

  var ORDEM = ["CAR (SICAR/WFS)", "MapBiomas Alerta"];

  function rotuloFamilia(nome) {
    var n = String(nome || "").toLowerCase();
    if (n.indexOf("mapbiomas") >= 0) return "MapBiomas Alerta";
    if (
      n.indexOf("imoveis") >= 0 ||
      n.indexOf("sicar") >= 0 ||
      n.indexOf("sorriso_imoveis") >= 0
    ) {
      return "CAR (SICAR/WFS)";
    }
    return String(nome || "não informado");
  }

  function formatarLinhaVersoesFontes(fontes) {
    if (!fontes || !fontes.length) return "não informado";
    var formatar = global.TerralensDatas && global.TerralensDatas.formatarDataBr;
    var porFamilia = {};
    for (var i = 0; i < fontes.length; i++) {
      var f = fontes[i];
      var familia = rotuloFamilia(f.nome);
      var data = formatar ? formatar(f.versao_do_dado) : String(f.versao_do_dado || "");
      if (!porFamilia[familia]) porFamilia[familia] = {};
      porFamilia[familia][data] = true;
    }
    var partes = [];
    function empurrar(familia) {
      if (!porFamilia[familia]) return;
      var datas = Object.keys(porFamilia[familia]).sort();
      partes.push(familia + ": " + datas.join(", "));
      delete porFamilia[familia];
    }
    for (var j = 0; j < ORDEM.length; j++) empurrar(ORDEM[j]);
    var restantes = Object.keys(porFamilia).sort();
    for (var k = 0; k < restantes.length; k++) {
      empurrar(restantes[k]);
    }
    return partes.join(" · ");
  }

  global.TerralensFontes = {
    rotuloFamilia: rotuloFamilia,
    formatarLinhaVersoesFontes: formatarLinhaVersoesFontes
  };
})(typeof window !== "undefined" ? window : globalThis);