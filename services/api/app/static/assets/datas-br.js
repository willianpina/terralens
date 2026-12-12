/* Datas ISO (AAAA-MM-DD) para exibição no Brasil (DD-MM-AAAA). */
(function (global) {
  "use strict";

  function formatarDataBr(valor) {
    if (valor === null || valor === undefined || valor === "") return "não informado";
    const s = String(valor).trim();
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
    if (m) return m[3] + "-" + m[2] + "-" + m[1];
    return s;
  }

  global.TerralensDatas = {
    formatarDataBr: formatarDataBr
  };
})(typeof window !== "undefined" ? window : globalThis);