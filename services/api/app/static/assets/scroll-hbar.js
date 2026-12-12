/** Barra horizontal estilo painel escuro (Edge/Windows ignora CSS no scrollbar nativo). */
function ligarBarraScrollHorizontal(scroller, barra) {
  if (!scroller || !barra) return () => {};
  const inner = barra.querySelector(".tabela-hbar-inner");
  const thumb = barra.querySelector(".tabela-hbar-thumb");
  if (!inner || !thumb) return () => {};
  let arrastando = false;
  let origemX = 0;
  let origemScroll = 0;

  function maxScroll() {
    return Math.max(0, scroller.scrollWidth - scroller.clientWidth);
  }

  function sync() {
    const max = maxScroll();
    if (max < 2) {
      barra.hidden = true;
      return;
    }
    barra.hidden = false;
    const larguraInner = inner.clientWidth;
    const ratio = scroller.clientWidth / scroller.scrollWidth;
    const larguraThumb = Math.max(36, larguraInner * ratio);
    const maxThumb = Math.max(0, larguraInner - larguraThumb);
    const esquerda = max ? (scroller.scrollLeft / max) * maxThumb : 0;
    thumb.style.width = larguraThumb + "px";
    thumb.style.transform = "translateX(" + esquerda + "px)";
  }

  scroller.addEventListener("scroll", sync, {passive: true});
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(sync).observe(scroller);
  }
  window.addEventListener("resize", sync);

  thumb.addEventListener("pointerdown", (ev) => {
    arrastando = true;
    origemX = ev.clientX;
    origemScroll = scroller.scrollLeft;
    thumb.setPointerCapture(ev.pointerId);
    ev.preventDefault();
  });
  thumb.addEventListener("pointermove", (ev) => {
    if (!arrastando) return;
    const larguraInner = inner.clientWidth;
    const larguraThumb = thumb.offsetWidth;
    const maxThumb = larguraInner - larguraThumb;
    const max = maxScroll();
    const dx = ev.clientX - origemX;
    const dScroll = maxThumb ? (dx / maxThumb) * max : 0;
    scroller.scrollLeft = Math.min(max, Math.max(0, origemScroll + dScroll));
  });
  const fimArraste = () => { arrastando = false; };
  thumb.addEventListener("pointerup", fimArraste);
  thumb.addEventListener("pointercancel", fimArraste);

  inner.addEventListener("pointerdown", (ev) => {
    if (ev.target === thumb) return;
    const rect = inner.getBoundingClientRect();
    const x = ev.clientX - rect.left;
    const larguraInner = inner.clientWidth;
    const larguraThumb = thumb.offsetWidth;
    const max = maxScroll();
    const alvo = Math.max(0, Math.min(larguraInner - larguraThumb, x - larguraThumb / 2));
    const maxThumb = larguraInner - larguraThumb;
    scroller.scrollLeft = maxThumb ? (alvo / maxThumb) * max : 0;
  });

  sync();
  return sync;
}
