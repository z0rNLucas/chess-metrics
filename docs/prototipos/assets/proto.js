/* Helpers compartilhados pelos 5 protótipos (só para mockup; não vai para o projeto).
   Dados de exemplo: números aproximados do usuário z0rnlucas, apenas ilustrativos. */
(function () {
  const PIECES = "assets/pieces/";
  const FEN_REVIEW = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2PP1N2/PP3PPP/RNBQ1RK1";

  /* Mostra só a tela pedida no hash (#home, #espera, #perfil, #review). */
  function tela() {
    const s = (location.hash || "#home").slice(1);
    document.querySelectorAll("[data-tela]").forEach(el => { el.hidden = el.dataset.tela !== s; });
  }

  /* Tabuleiro 8x8 a partir do FEN. opts: {last:["e2","e4"], hl:["f7"], coords:true, pieces:true} */
  function board(el, fen, opts = {}) {
    fen = fen || FEN_REVIEW;
    const rows = fen.split(" ")[0].split("/");
    const files = "abcdefgh";
    el.classList.add("pb-board");
    let html = "";
    rows.forEach((row, r) => {
      let f = 0;
      for (const ch of row) {
        if (/\d/.test(ch)) { for (let i = 0; i < +ch; i++) html += cell(r, f++, null); }
        else html += cell(r, f++, ch);
      }
    });
    function cell(r, f, p) {
      const sq = files[f] + (8 - r);
      const dark = (r + f) % 2 === 1;
      const cls = ["pb-sq", dark ? "d" : "l"];
      if (opts.last && opts.last.includes(sq)) cls.push("last");
      if (opts.hl && opts.hl.includes(sq)) cls.push("hl");
      let inner = "";
      if (p && opts.pieces !== false) {
        const color = p === p.toUpperCase() ? "w" : "b";
        inner += `<img src="${PIECES}${color}${p.toUpperCase()}.svg" alt="">`;
      }
      if (opts.coords !== false) {
        if (f === 0) inner += `<span class="pb-c r">${8 - r}</span>`;
        if (r === 7) inner += `<span class="pb-c f">${files[f]}</span>`;
      }
      if (opts.dot && opts.dot.includes(sq)) inner += `<span class="pb-dot"></span>`;
      return `<div class="${cls.join(" ")}" data-sq="${sq}">${inner}</div>`;
    }
    el.innerHTML = html;
  }

  /* Gráfico de avaliação em SVG (linha + área). */
  const EVAL = [0.2, 0.3, 0.25, 0.4, 0.35, 0.3, 0.5, 0.45, 0.6, 0.2, 0.3, -0.4, -0.2, 0.1, 0.8, 1.1, 0.9, 1.6, 1.4, 2.3, 2.1, 3.4, 3.0, 4.2, 5.0, 4.6, 6.0];
  function evalChart(el, opts = {}) {
    const w = 600, h = 120, mid = h / 2, max = 6;
    const pts = EVAL.map((v, i) => [i * (w / (EVAL.length - 1)), mid - (Math.max(-max, Math.min(max, v)) / max) * (mid - 6)]);
    const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
    const cur = pts[opts.cur ?? 11];
    el.innerHTML = `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" class="pb-eval">
      <rect x="0" y="0" width="${w}" height="${mid}" class="pb-eval-w"/>
      <rect x="0" y="${mid}" width="${w}" height="${mid}" class="pb-eval-b"/>
      <path d="${line} L ${w} ${mid} L 0 ${mid} Z" class="pb-eval-area"/>
      <path d="${line}" class="pb-eval-line" fill="none" vector-effect="non-scaling-stroke"/>
      <line x1="0" x2="${w}" y1="${mid}" y2="${mid}" class="pb-eval-mid" vector-effect="non-scaling-stroke"/>
      <circle cx="${cur[0]}" cy="${cur[1]}" r="5" class="pb-eval-dot"/>
    </svg>`;
  }

  /* Ícones próprios (traço). A espessura e as pontas mudam por protótipo via CSS. */
  const ICONS = {
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    board: '<rect x="3.5" y="3.5" width="17" height="17"/><path d="M3.5 12h17M12 3.5v17"/><path d="M3.5 3.5h8.5v8.5H3.5zM12 12h8.5v8.5H12z" class="fill"/>',
    chart: '<path d="M3.5 20.5h17"/><path d="M5 16l4.5-5 4 3 6-8"/>',
    clock: '<circle cx="12" cy="13" r="7.5"/><path d="M12 9v4l2.5 2"/><path d="M9.5 3h5"/>',
    trophy: '<path d="M7.5 4h9v4.5a4.5 4.5 0 0 1-9 0z"/><path d="M7.5 6H4.5a3 3 0 0 0 3 4M16.5 6h3a3 3 0 0 1-3 4"/><path d="M12 13v4M8.5 20.5h7M9.5 17h5"/>',
    bolt: '<path d="M13 3L5.5 13.5H12L11 21l7.5-10.5H12z"/>',
    target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1" class="fill"/>',
    book: '<path d="M4 5.5A2 2 0 0 1 6 3.5h13v15H6a2 2 0 0 0-2 2z"/><path d="M4 20.5a2 2 0 0 1 2-2h13v2H6"/>',
    arrowR: '<path d="M4.5 12h15M14 6.5l5.5 5.5-5.5 5.5"/>',
    arrowL: '<path d="M19.5 12h-15M10 6.5L4.5 12l5.5 5.5"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    flame: '<path d="M12 21a6 6 0 0 0 6-6c0-4-3-6-4-9-1 2-2 3-3 3.5C10 8 9.5 6.5 10 4 7 6 6 10 6 15a6 6 0 0 0 6 6z"/>',
    puzzle: '<path d="M4 8h4a2 2 0 1 1 4 0h4v4a2 2 0 1 1 0 4v4H4z"/>',
    first: '<path d="M6 5v14M18 6l-8 6 8 6z"/>', prev: '<path d="M16 6l-8 6 8 6z"/>',
    next: '<path d="M8 6l8 6-8 6z"/>', last: '<path d="M18 5v14M6 6l8 6-8 6z"/>',
    flip: '<path d="M7 4v16M7 4L3.5 7.5M7 4l3.5 3.5M17 20V4M17 20l-3.5-3.5M17 20l3.5-3.5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
  };
  function icons() {
    document.querySelectorAll("i[data-i]").forEach(i => {
      i.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" class="ic">${ICONS[i.dataset.i] || ""}</svg>`;
    });
  }

  function init() {
    icons();
    document.querySelectorAll("[data-board]").forEach(el => {
      const o = el.dataset.opts ? JSON.parse(el.dataset.opts) : {};
      board(el, el.dataset.board || null, o);
    });
    document.querySelectorAll("[data-eval]").forEach(el => evalChart(el, { cur: +el.dataset.eval || 11 }));
    tela();
  }
  window.addEventListener("hashchange", tela);
  document.addEventListener("DOMContentLoaded", init);
})();
