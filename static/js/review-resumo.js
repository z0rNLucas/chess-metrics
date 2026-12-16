/* Batch 6 (visual): painel "Game review" antes da lista lance a lance.
   Os números são da Eve: anPintarResumo (index.html) chama
   window.chessResumoVisual.pintar(el, dados, opcoes) com
     dados = anResumoDados() → {parcial, lances, analisados,
             w: {nome, elo, precisao, ratingEstimado, classes: {id: n}}, b: {...}}
     opcoes = {id, resultado: "1-0" | "0-1" | "1/2-1/2" | "", avatarW, avatarB, fonteRating}
   Sem este arquivo, a Eve continua com o desenho simples dela.
   Tudo por createElement/textContent: nomes de jogador são dado externo. */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  /* Rótulos iguais aos que o app já mostra (AN_CLASSES). As 8 primeiras ficam à vista. */
  const LINHAS = [
    ["bril", "Brilliant"], ["great", "Great"], ["best", "Best move"], ["good", "Good"],
    ["impr", "Inaccuracy"], ["erro", "Mistake"], ["miss", "Missed win"], ["grave", "Blunder"],
    ["excel", "Excellent", true], ["book", "Book move", true]
  ];
  /* Ícones de classe: círculo na cor da classe (mesmas de .ic-*) + sinal em tinta. */
  const CL = {
    bril: {cor: "#1baca6", txt: "!!"}, great: {cor: "#5b8fb0", txt: "!"}, best: {cor: "#96bc4b", star: 1},
    excel: {cor: "#81b64c", up: 1}, good: {cor: "#8fa37f", check: 1}, book: {cor: "#a88865", book: 1},
    impr: {cor: "#f7c631", txt: "?!"}, erro: {cor: "#e68a2e", txt: "?"}, miss: {cor: "#e06666", x: 1},
    grave: {cor: "#ca3431", txt: "??", claro: 1}
  };

  const estado = {dispensado: {}, ultimo: null, seq: 0, aberto: {}};

  function el(tag, cls, txt) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  }
  function sv(tag, attrs) {
    const e = document.createElementNS(SVG, tag);
    Object.keys(attrs || {}).forEach(k => e.setAttribute(k, attrs[k]));
    return e;
  }

  function icone(id) {
    const c = CL[id];
    const s = sv("svg", {"class": "rs-ic", viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false"});
    const tinta = c.claro ? "#FBF8F1" : "#1E2A2F";
    s.appendChild(sv("circle", {cx: 12, cy: 12, r: 10.6, fill: c.cor, stroke: "#1E2A2F", "stroke-width": 1.3, "stroke-opacity": 0.8}));
    const traco = {fill: "none", stroke: tinta, "stroke-width": 2.4, "stroke-linecap": "round", "stroke-linejoin": "round"};
    if (c.txt) {
      const dois = c.txt.length > 1;
      const t = sv("text", {x: 12, y: dois ? 16 : 16.6, "text-anchor": "middle", fill: tinta,
        "font-family": "IBM Plex Sans, system-ui, sans-serif", "font-weight": 700,
        "font-size": dois ? 11.5 : 14, "letter-spacing": dois ? -0.6 : 0});
      t.textContent = c.txt;
      s.appendChild(t);
    }
    if (c.star) s.appendChild(sv("path", {d: "M12 5.4l1.95 4 4.4.62-3.18 3.1.75 4.38L12 15.43 8.08 17.5l.75-4.38-3.18-3.1 4.4-.62z", fill: tinta}));
    if (c.check) s.appendChild(sv("polyline", Object.assign({points: "7.4,12.4 10.6,15.5 16.6,8.7"}, traco)));
    if (c.x) s.appendChild(sv("path", Object.assign({d: "M8.4 8.4l7.2 7.2M15.6 8.4l-7.2 7.2"}, traco)));
    if (c.up) s.appendChild(sv("path", Object.assign({d: "M12 17V7.6M8 11.4l4-4 4 4"}, traco)));
    if (c.book) s.appendChild(sv("path", {d: "M5.8 8c2.2-.7 4.3-.4 6.2.9 1.9-1.3 4-1.6 6.2-.9v8.2c-2.2-.7-4.3-.4-6.2.9-1.9-1.3-4-1.6-6.2-.9zM12 8.9v8.2",
      fill: "none", stroke: tinta, "stroke-width": 1.6, "stroke-linejoin": "round"}));
    return s;
  }

  function iconeSumula() {
    const s = sv("svg", {viewBox: "0 0 32 32", "aria-hidden": "true", focusable: "false"});
    s.append(
      sv("rect", {x: 6, y: 4.5, width: 18, height: 23, rx: 1, fill: "none", stroke: "currentColor", "stroke-width": 1.8}),
      sv("path", {d: "M10 11h10M10 15.5h10M10 20h6", stroke: "currentColor", "stroke-width": 1.6, "stroke-linecap": "round", opacity: 0.55}),
      sv("path", {d: "M17.5 21.5l3 3 6.5-8", fill: "none", stroke: "#C23B22", "stroke-width": 2.4, "stroke-linecap": "round", "stroke-linejoin": "round"})
    );
    return s;
  }

  function skel() {
    const s = el("i", "rs-sk");
    s.setAttribute("aria-hidden", "true");
    return s;
  }
  function caixa(lado, valor, esperando, fmt) {
    const b = el("div", "rs-box " + lado + (lado === "b" ? " pretas" : ""));
    if (esperando) b.appendChild(skel());
    else b.textContent = typeof valor === "number" && Number.isFinite(valor) ? fmt(valor) : "–";
    return b;
  }
  const num = v => (typeof v === "number" && Number.isFinite(v) ? v : null);

  function inicial(nome) {
    const limpo = String(nome || "").replace(/[^\p{L}\p{N}]/gu, "");
    return (limpo.charAt(0) || "?").toUpperCase();
  }

  /* ---------- coluna da review: resumo no topo, súmula espera o "Start Review" ---------- */
  function encaixar(raiz) {
    if (!document.body.classList.contains("review")) return null;
    const lado = document.querySelector(".an-side");
    if (!lado) return null;
    if (raiz.parentElement !== lado) {
      const jog = lado.querySelector(":scope > #rv-jog");
      lado.insertBefore(raiz, jog ? jog.nextSibling : lado.firstChild);
    }
    return lado;
  }

  function botaoReabrir(raiz) {
    let b = raiz.nextElementSibling;
    if (b && b.classList.contains("rs-reabrir")) return b;
    b = el("button", "rs-reabrir");
    b.type = "button";
    b.hidden = true;
    b.setAttribute("aria-controls", raiz.id || "an-resumo");
    const s = sv("svg", {viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false"});
    s.appendChild(sv("path", {d: "M19 12H6M11 6.5 5.5 12 11 17.5"}));
    b.append(s, el("span", "", "Summary"));
    b.addEventListener("click", () => {
      const u = estado.ultimo;
      if (!u) return;
      delete estado.dispensado[u.chave];
      pintar(u.raiz, u.dados, u.opcoes);
      const go = u.raiz.querySelector(".rs-go");
      if (go) go.focus();
    });
    raiz.insertAdjacentElement("afterend", b);
    return b;
  }

  function sincronizar(raiz) {
    const lado = raiz.parentElement && raiz.parentElement.classList.contains("an-side") ? raiz.parentElement : null;
    const cheio = raiz.childElementCount > 0;
    if (lado) lado.classList.toggle("rs-on", cheio && !raiz.hidden);
    const b = raiz.nextElementSibling;
    if (b && b.classList.contains("rs-reabrir")) b.hidden = !(cheio && raiz.hidden);
  }

  function dispensar(raiz, chave) {
    estado.dispensado[chave] = true;
    raiz.hidden = true;
    sincronizar(raiz);
  }

  /* ---------- desenho ---------- */
  function pintar(raiz, d, opcoes) {
    if (!raiz || !d || !d.w || !d.b) return false;
    const o = opcoes || {};
    const chave = String(o.id || "") + "|" + String(d.lances || 0);
    estado.ultimo = {raiz, dados: d, opcoes: o, chave};
    encaixar(raiz);
    botaoReabrir(raiz);
    vigiar(raiz);

    const pw = num(d.w.precisao), pb = num(d.b.precisao);
    const calc = pw === null && pb === null;
    const fase = calc ? "calculando" : d.parcial ? "parcial" : "pronto";
    const id = "rs-h-" + (++estado.seq);

    raiz.classList.add("rs");
    raiz.dataset.estado = fase;
    raiz.removeAttribute("aria-label");
    raiz.setAttribute("aria-labelledby", id);
    raiz.setAttribute("aria-busy", String(calc));

    const frag = document.createDocumentFragment();

    /* Cabeçalho */
    const head = el("div", "rs-head");
    const h = el("h2", "rs-titulo");
    h.id = id;
    h.append("Game ", el("em", "", "review"));
    const total = (Number(d.lances) || 0) + 1;
    const meta = el("span", "rs-meta", calc ? "Calculating…"
      : d.parcial ? `${Number(d.analisados) || 0} of ${total} positions` : `${Number(d.lances) || 0} moves`);
    head.append(iconeSumula(), h, meta);
    frag.appendChild(head);

    /* Jogadores */
    const res = String(o.resultado || "");
    const venc = res === "1-0" ? "w" : res === "0-1" ? "b" : "";
    const empate = res === "1/2-1/2";
    const sJ = el("div", "rs-sec rs-grid");
    sJ.appendChild(el("span", "rs-rot", "Players"));
    [["w", d.w, o.avatarW], ["b", d.b, o.avatarB]].forEach(([lado, j, avatar]) => {
      const nome = String(j.nome || (lado === "w" ? "White" : "Black"));
      const box = el("div", "rs-jog " + lado + (venc === lado ? " venceu" : ""));
      const av = el("span", "rs-av" + (lado === "b" ? " pretas" : ""));
      av.setAttribute("aria-hidden", "true");
      if (typeof avatar === "string" && /^https:\/\//.test(avatar)) {
        const im = el("img");
        im.alt = "";
        im.referrerPolicy = "no-referrer";
        im.addEventListener("error", () => { im.remove(); av.textContent = inicial(nome); }, {once: true});
        im.src = avatar;
        av.appendChild(im);
      } else av.textContent = inicial(nome);
      const nm = el("span", "rs-nome", nome);
      nm.title = nome;
      box.append(av, nm);
      if (j.elo) box.appendChild(el("span", "rs-elo", String(j.elo)));
      box.appendChild(el("span", "rs-res" + (empate ? " empate" : ""), venc === lado ? "won" : empate ? "draw" : ""));
      box.setAttribute("aria-label", `${lado === "w" ? "White" : "Black"}: ${nome}` +
        (j.elo ? `, ${j.elo}` : "") + (venc === lado ? ", won" : empate ? ", draw" : ""));
      box.setAttribute("role", "group");
      sJ.appendChild(box);
    });
    frag.appendChild(sJ);

    /* Precisão */
    const sP = el("div", "rs-sec rs-grid");
    const rp = el("span", "rs-rot", "Accuracy");
    rp.appendChild(el("span", "rs-parcial", "partial"));
    const bw = caixa("w", pw, calc, v => v.toFixed(1));
    const bb = caixa("b", pb, calc, v => v.toFixed(1));
    bw.setAttribute("aria-label", `White accuracy: ${calc ? "calculating" : pw === null ? "not available" : pw.toFixed(1) + "%"}`);
    bb.setAttribute("aria-label", `Black accuracy: ${calc ? "calculating" : pb === null ? "not available" : pb.toFixed(1) + "%"}`);
    sP.append(rp, bw, bb);
    frag.appendChild(sP);

    /* Contagem por classe */
    const sC = el("div", "rs-sec rs-grid rs-cont");
    const abertas = !!estado.aberto[chave];
    LINHAS.forEach(([c, rot, extra]) => {
      const row = el("div", "rs-row" + (extra ? " extra" : ""));
      row.dataset.c = c;
      if (extra) row.hidden = !abertas;
      const w = Number(d.w.classes && d.w.classes[c]) || 0;
      const b = Number(d.b.classes && d.b.classes[c]) || 0;
      const nw = el("span", "rs-n" + (!calc && !w ? " zero" : ""));
      const nb = el("span", "rs-n" + (!calc && !b ? " zero" : ""));
      if (calc) { nw.appendChild(skel()); nb.appendChild(skel()); }
      else { nw.textContent = String(w); nb.textContent = String(b); }
      nw.setAttribute("aria-label", `${rot}, White: ${calc ? "calculating" : w}`);
      nb.setAttribute("aria-label", `${rot}, Black: ${calc ? "calculating" : b}`);
      row.append(el("span", "rs-rot", rot), nw, icone(c), nb);
      sC.appendChild(row);
    });
    const mais = el("button", "rs-mais");
    mais.type = "button";
    mais.setAttribute("aria-expanded", String(abertas));
    const txt = el("span", "", abertas ? "Fewer" : "All classes");
    const chev = sv("svg", {viewBox: "0 0 12 12", "aria-hidden": "true", focusable: "false"});
    chev.appendChild(sv("path", {d: "M2.5 4.5 6 8l3.5-3.5"}));
    mais.append(txt, chev);
    mais.addEventListener("click", () => {
      const abre = mais.getAttribute("aria-expanded") !== "true";
      estado.aberto[chave] = abre;
      mais.setAttribute("aria-expanded", String(abre));
      txt.textContent = abre ? "Fewer" : "All classes";
      sC.querySelectorAll(".rs-row.extra").forEach(r => { r.hidden = !abre; });
    });
    sC.appendChild(mais);
    frag.appendChild(sC);

    /* Rating estimado: só com a análise inteira (parcial mudaria o número a cada lance). */
    const esperaRating = calc || fase === "parcial";
    const sR = el("div", "rs-sec rs-grid");
    const rr = el("span", "rs-rot", "Game rating");
    rr.appendChild(el("small", "", "estimated"));
    sR.append(rr,
      caixa("w", num(d.w.ratingEstimado), esperaRating, v => String(Math.round(v))),
      caixa("b", num(d.b.ratingEstimado), esperaRating, v => String(Math.round(v))));
    frag.appendChild(sR);

    /* "Start Review": mantém o id do contrato (#an-rever), a Eve trata o clique. */
    const go = el("button", "btn rs-go");
    go.type = "button";
    go.id = "an-rever";
    go.appendChild(el("span", "", calc ? "Analyzing…" : "Start Review"));
    const seta = sv("svg", {viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false"});
    seta.appendChild(sv("path", {d: "M5 12h13M13 6.5 18.5 12 13 17.5"}));
    go.appendChild(seta);
    if (calc) go.disabled = true;
    go.addEventListener("click", () => {
      dispensar(raiz, chave);
      /* O foco vai para a súmula, que acabou de aparecer. */
      const lista = document.getElementById("an-moves");
      if (lista) { if (!lista.hasAttribute("tabindex")) lista.tabIndex = -1; lista.focus({preventScroll: true}); }
    });
    frag.appendChild(go);

    if (o.fonteRating) {
      frag.appendChild(el("p", "rs-nota", `Estimated rating is an approximation from accuracy (${o.fonteRating}), not a measured rating.`));
    }

    raiz.replaceChildren(frag);
    raiz.hidden = !!estado.dispensado[chave];
    sincronizar(raiz);
    return true;
  }

  /* A Eve limpa o painel (innerHTML = "" e hidden) ao abrir outra partida: segue o estado. */
  const vigiados = new WeakSet();
  function vigiar(raiz) {
    if (vigiados.has(raiz)) return;
    vigiados.add(raiz);
    new MutationObserver(() => sincronizar(raiz)).observe(raiz, {attributes: true, attributeFilter: ["hidden"], childList: true});
  }

  window.chessResumoVisual = {pintar};
})();
