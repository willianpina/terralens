(function aplicarTemaInicial() {
  var CHAVE = "terralens_tema";
  var salvo = null;
  try {
    salvo = localStorage.getItem(CHAVE);
  } catch (e) {
    salvo = null;
  }
  var tema = salvo === "claro" || salvo === "escuro" ? salvo : "escuro";
  document.documentElement.setAttribute("data-tema", tema);
})();

var PALETA_MAPA_ESCURO = {
  imovelFill: "#2dd4e8",
  imovelStroke: "#2dd4e8",
  imovelFillOpacity: "0.22",
  imovelStrokeWidth: "0.55",
  demaisStroke: "#607b8e",
  demaisStrokeWidth: "0.5",
  resultadoFill: "#f5a524",
  resultadoStroke: "#f5a524",
  resultadoFillOpacity: "0.38",
  resultadoStrokeWidth: "0.65",
  contornoStroke: "#8fa3b3",
  contornoStrokeWidth: "1.35",
  norteFill: "#d9e3ec",
  norteLabel: "#7f91a3",
  norteCircleFill: "rgba(8,12,17,0.7)",
  norteCircleStroke: "rgba(130,170,200,0.25)",
  grade: "#1a2835",
  eixo: "#566676",
  barraTotal: "#2d5a6b",
  barraPendencias: "#f5a524",
  rotuloValor: "#b7c8d4",
  rotuloMes: "#7f91a3",
};

var PALETA_MAPA_CLARO = {
  imovelFill: "#0a7f96",
  imovelStroke: "#066578",
  imovelFillOpacity: "0.28",
  imovelStrokeWidth: "0.65",
  demaisStroke: "#5a7389",
  demaisStrokeWidth: "0.55",
  resultadoFill: "#c2780a",
  resultadoStroke: "#9a5f08",
  resultadoFillOpacity: "0.42",
  resultadoStrokeWidth: "0.7",
  contornoStroke: "#4d657a",
  contornoStrokeWidth: "1.35",
  norteFill: "#1e2f40",
  norteLabel: "#3d5266",
  norteCircleFill: "rgba(255,255,255,0.9)",
  norteCircleStroke: "rgba(15,35,55,0.38)",
  grade: "#c5d2df",
  eixo: "#4d6278",
  barraTotal: "#3d6d7f",
  barraPendencias: "#c2780a",
  rotuloValor: "#243447",
  rotuloMes: "#3d5266",
};

function temaAtual() {
  var t = document.documentElement.getAttribute("data-tema");
  return t === "claro" ? "claro" : "escuro";
}

function paletaMapa() {
  return temaAtual() === "claro" ? PALETA_MAPA_CLARO : PALETA_MAPA_ESCURO;
}

function definirTema(tema) {
  var proximo = tema === "claro" ? "claro" : "escuro";
  document.documentElement.setAttribute("data-tema", proximo);
  try {
    localStorage.setItem("terralens_tema", proximo);
  } catch (e) {
    /* armazenamento indisponível */
  }
  document.dispatchEvent(
    new CustomEvent("terralens:tema", {detail: {tema: proximo}})
  );
  actualizarBotaoTema();
}

function criarIconeSvg(modoClaro) {
  var ns = "http://www.w3.org/2000/svg";
  var svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", "17");
  svg.setAttribute("height", "17");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.6");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  if (modoClaro) {
    var circ = document.createElementNS(ns, "circle");
    circ.setAttribute("cx", "12");
    circ.setAttribute("cy", "12");
    circ.setAttribute("r", "4.5");
    svg.appendChild(circ);
    var raios = [
      "M12 2v2", "M12 20v2", "M4.93 4.93l1.41 1.41", "M17.66 17.66l1.41 1.41",
      "M2 12h2", "M20 12h2", "M4.93 19.07l1.41-1.41", "M17.66 6.34l1.41-1.41",
    ];
    for (var i = 0; i < raios.length; i++) {
      var linha = document.createElementNS(ns, "path");
      linha.setAttribute("d", raios[i]);
      svg.appendChild(linha);
    }
  } else {
    var lua = document.createElementNS(ns, "path");
    lua.setAttribute(
      "d",
      "M20.5 14.3A8.5 8.5 0 0 1 9.7 3.5 8.5 8.5 0 1 0 20.5 14.3Z"
    );
    svg.appendChild(lua);
  }
  return svg;
}

function actualizarBotaoTema() {
  var btn = document.querySelector(".btn-tema");
  if (!btn) return;
  var claro = temaAtual() === "claro";
  btn.setAttribute("aria-pressed", claro ? "true" : "false");
  btn.setAttribute(
    "aria-label",
    claro ? "Alternar para tema escuro" : "Alternar para tema claro"
  );
  btn.title = claro ? "Tema claro (alternar para escuro)" : "Tema escuro (alternar para claro)";
  btn.replaceChildren(criarIconeSvg(!claro));
}

function injetarBotaoTema() {
  if (document.querySelector(".btn-tema")) return;
  var header = document.querySelector("header");
  if (!header) return;
  var dir = header.querySelector(".dir");
  if (!dir) {
    dir = document.createElement("div");
    dir.className = "dir";
    header.appendChild(dir);
  }
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn-tema";
  btn.addEventListener("click", function () {
    definirTema(temaAtual() === "claro" ? "escuro" : "claro");
  });
  dir.appendChild(btn);
  actualizarBotaoTema();
}

window.TerralensTema = {
  chave: "terralens_tema",
  temaAtual: temaAtual,
  paletaMapa: paletaMapa,
  definir: definirTema,
};

var RAIL_TIP_DESKTOP = window.matchMedia("(min-width: 721px)");

function reiniciarTipRail(tip) {
  tip.classList.remove("tip-ancora-centro", "tip-ancora-base", "tip-ancora-topo");
  tip.style.visibility = "";
}

function posicionarTipRail(ancora) {
  if (!RAIL_TIP_DESKTOP.matches) return;
  var tip = ancora.querySelector(":scope > .tip");
  if (!tip) return;
  reiniciarTipRail(tip);
  tip.classList.add(
    ancora.classList.contains("fim") ? "tip-ancora-base" : "tip-ancora-centro"
  );
  tip.style.visibility = "visible";
  var margem = 8;
  var rect = tip.getBoundingClientRect();
  if (rect.bottom > window.innerHeight - margem) {
    tip.classList.remove("tip-ancora-centro", "tip-ancora-topo");
    tip.classList.add("tip-ancora-base");
    rect = tip.getBoundingClientRect();
  }
  if (rect.top < margem) {
    tip.classList.remove("tip-ancora-centro", "tip-ancora-base");
    tip.classList.add("tip-ancora-topo");
  }
  tip.style.visibility = "";
}

function ancoraTipRail(ev) {
  var rail = ev.currentTarget;
  var ancora = ev.target.closest(".rail > a, .rail > span");
  if (!ancora || !rail.contains(ancora)) return;
  if (ancora.querySelector(":scope > .tip")) posicionarTipRail(ancora);
}

function limparTipRail(ev) {
  var rail = ev.currentTarget;
  var ancora = ev.target.closest(".rail > a, .rail > span");
  if (!ancora || !rail.contains(ancora)) return;
  var tip = ancora.querySelector(":scope > .tip");
  if (tip) reiniciarTipRail(tip);
}

function configurarTipsRail() {
  var rail = document.querySelector(".rail");
  if (!rail) return;
  rail.addEventListener("mouseover", ancoraTipRail);
  rail.addEventListener("focusin", ancoraTipRail);
  rail.addEventListener("mouseout", limparTipRail);
  rail.addEventListener("focusout", function (ev) {
    var ancora = ev.target.closest(".rail > a, .rail > span");
    if (ancora && ancora.contains(ev.relatedTarget)) return;
    limparTipRail(ev);
  });
}

document.addEventListener("DOMContentLoaded", function () {
  injetarBotaoTema();
  configurarTipsRail();
});
