/* Demo pública: Admin e OpenAPI ficam ocultos (hidden) até /v1/demo dizer o contrário. */
(function () {
  "use strict";
  fetch("/v1/demo")
    .then(function (r) {
      return r.json();
    })
    .then(function (d) {
      if (d.modo_publico) {
        document.body.classList.add("modo-publico");
        return;
      }
      document.querySelectorAll("a.demo-local").forEach(function (a) {
        a.hidden = false;
      });
    })
    .catch(function () {});
})();