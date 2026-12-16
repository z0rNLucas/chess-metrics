/* Batch 6 (visual): camada das setas e marcações do usuário (botão direito).
   A lógica é da Eve (tbLigarSetasUsuario em index.html): ela chama
   window.chessSetasUsuario.pintar(api, setas, marcas) com
   setas = [{de, para, cor}] e marcas = [{casa, cor}], cor em hex (TB_CORES_USUARIO).
   Aqui o hex vira o nome da cor e a paleta escolhida (CSS) decide o tom final.
   A geometria é a mesma das setas da engine (window.chessSetas.geometria, rank 1).
   Sem innerHTML: tudo por createElement e atributos. */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  const CASA = /^[a-h][1-8]$/;
  const NOMES = ["verde", "vermelho", "azul", "amarelo"];
  /* Hex do contrato da Eve → nome. Se ela mudar o hex, o fallback usa a ordem do objeto. */
  const POR_HEX = {"#96bc4b": "verde", "#e06666": "vermelho", "#5b9bd5": "azul", "#f7c631": "amarelo"};
  const LARGURA = 0.2;   /* = rank 1 da engine */
  const RAIO = 0.455;    /* anel quase na borda da casa */

  function criarSvg(tag, attrs) {
    const e = document.createElementNS(SVG, tag);
    Object.keys(attrs || {}).forEach(k => e.setAttribute(k, attrs[k]));
    return e;
  }
  function criar(tag, cls, txt) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  }

  function nomeCor(api, cor) {
    const c = String(cor || "").trim().toLowerCase();
    if (NOMES.indexOf(c) >= 0) return c;
    if (POR_HEX[c]) return POR_HEX[c];
    try {
      const mapa = api && typeof api.coresUsuario === "function" ? api.coresUsuario() : null;
      if (mapa) {
        const k = Object.keys(mapa).find(n => String(mapa[n]).toLowerCase() === c);
        if (k && NOMES.indexOf(k) >= 0) return k;
      }
    } catch (_e) { /* segue no verde */ }
    return "verde";
  }

  function centro(casa, pov) {
    const f = casa.charCodeAt(0) - 97;
    const r = Number(casa[1]);
    return pov === "b" ? {x: 7 - f + 0.5, y: r - 1 + 0.5} : {x: f + 0.5, y: 8 - r + 0.5};
  }

  function pintar(api, setas, marcas) {
    const bd = api && api.el ? api.el.querySelector(".chessboard") : null;
    if (!bd) return false;
    garantirLegenda(api);
    const pov = typeof api.pov === "function" ? api.pov() : "w";
    const geo = window.chessSetas && window.chessSetas.geometria;
    const ms = (Array.isArray(marcas) ? marcas : []).filter(m => m && CASA.test(String(m.casa)));
    const ss = (Array.isArray(setas) ? setas : []).filter(s => s && CASA.test(String(s.de)) &&
      CASA.test(String(s.para)) && s.de !== s.para);
    let svg = bd.querySelector(":scope > .tb-user-arrows");
    if (!ms.length && !(ss.length && geo)) { if (svg) svg.remove(); return true; }
    if (!svg) {
      svg = criarSvg("svg", {"class": "tb-user-arrows", viewBox: "0 0 8 8", preserveAspectRatio: "none",
        "aria-hidden": "true", focusable: "false"});
    }
    /* Sempre por último: fica por cima da camada da engine, mesmo se ela for recriada. */
    bd.appendChild(svg);
    const frag = document.createDocumentFragment();
    ms.forEach(m => {
      const p = centro(String(m.casa), pov);
      const g = criarSvg("g", {"class": "ua ua-casa", "data-cor": nomeCor(api, m.cor)});
      g.append(criarSvg("circle", {"class": "b", cx: p.x, cy: p.y, r: RAIO}),
        criarSvg("circle", {"class": "c", cx: p.x, cy: p.y, r: RAIO}));
      frag.appendChild(g);
    });
    if (geo) ss.forEach(s => {
      const g = geo(String(s.de), String(s.para), pov, 1);
      const grupo = criarSvg("g", {"class": "ua ua-seta", "data-cor": nomeCor(api, s.cor)});
      grupo.style.setProperty("--w", LARGURA + "px");
      const borda = criarSvg("g", {"class": "ta-borda"});
      borda.append(criarSvg("polyline", {points: g.borda}), criarSvg("polygon", {points: g.ponta}));
      const cor = criarSvg("g", {"class": "ta-cor"});
      cor.append(criarSvg("polyline", {points: g.haste}), criarSvg("polygon", {points: g.ponta}));
      grupo.append(borda, cor);
      frag.appendChild(grupo);
    });
    svg.replaceChildren(frag);
    return true;
  }

  /* ---------- Legenda dos atalhos (Board e Review) ---------- */
  function atalho(tecla, texto, cor) {
    const s = criar("span");
    if (cor) {
      const i = criar("i");
      i.dataset.cor = cor;
      i.setAttribute("aria-hidden", "true");
      s.appendChild(i);
    }
    if (tecla) s.appendChild(criar("kbd", "", tecla));
    s.appendChild(document.createTextNode(texto));
    return s;
  }

  function garantirLegenda(api) {
    const c = api && api.el;
    if (!c || (c.id !== "free-board" && c.id !== "an-board")) return;
    const pai = c.parentElement;
    const naReview = pai && pai.classList.contains("an-board-col");
    const alvo = naReview ? pai : c.querySelector(".tb-side");
    if (!alvo || alvo.querySelector(":scope > .ua-leg")) return;
    const leg = criar("p", "ua-leg");
    leg.setAttribute("aria-label", "Board drawing shortcuts");
    leg.append(
      atalho("Right-drag", " arrow"),
      atalho("Right-click", " ring"),
      atalho("", "no key", "verde"),
      atalho("Shift", "", "vermelho"),
      atalho("Ctrl", "", "azul"),
      atalho("Alt", "", "amarelo"),
      atalho("Left-click", " clears")
    );
    if (naReview) c.insertAdjacentElement("afterend", leg);
    else alvo.appendChild(leg);
  }

  /* Tabuleiros já montados ganham a legenda na primeira posição. */
  document.addEventListener("tb:posicao", ev => {
    const api = ev.detail && ev.detail.api;
    if (api) garantirLegenda(api);
  });

  window.chessSetasUsuario = {pintar, cores: NOMES.slice()};
})();
