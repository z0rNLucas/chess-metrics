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
    fases();
  }

  /* Batch 7, item 7: "antes" do Start Review (resumo + gráfico) e "depois"
     (jogadores, relógio, top 3, súmula). Só classes na arena; o CSS esconde e revela. */
  function fases() {
    const arena = document.querySelector(".an-arena");
    if (!arena) return;
    const review = document.body.classList.contains("review");
    const raiz = estado.ultimo ? estado.ultimo.raiz : document.getElementById("an-resumo");
    const cheio = !!raiz && raiz.childElementCount > 0;
    const carregando = document.body.classList.contains("rs-carregando");
    const pre = review && (carregando || (cheio && !raiz.hidden));
    arena.classList.toggle("rv-pre", pre);
    arena.classList.toggle("rv-pos", review && !pre && cheio && raiz.hidden);
    posicionarGrafico();
  }

  /* Batch 8, item 2: com o resumo aberto, o gráfico de eval mora na vaga logo
     abaixo de Players; com ele fechado (Start Review), volta ao lugar de origem,
     marcado por um comentário. É o mesmo nó: o Chart da Eve não é recriado. */
  const graf = {el: null, ancora: null};
  function garantirAncora() {
    if (!graf.el) graf.el = document.querySelector(".an-side .an-grafico");
    const g = graf.el;
    if (g && !graf.ancora && g.parentNode && !g.closest(".rs")) {
      graf.ancora = document.createComment(" an-grafico ");
      g.parentNode.insertBefore(graf.ancora, g);
    }
    return g && graf.ancora ? g : null;
  }
  function posicionarGrafico() {
    const g = garantirAncora();
    if (!g) return;
    const raiz = estado.ultimo ? estado.ultimo.raiz : document.getElementById("an-resumo");
    const vaga = raiz && !raiz.hidden && document.body.classList.contains("review")
      ? raiz.querySelector(":scope > .rs-graf") : null;
    if (vaga) { if (g.parentNode !== vaga) vaga.appendChild(g); return; }
    const a = graf.ancora;
    if (a.parentNode && a.nextSibling !== g) a.parentNode.insertBefore(g, a.nextSibling);
  }

  /* ---------- Batch 7, item 8: painel de carregamento ----------
     Citações conferidas em fonte publicada (livro ou artigo); a fonte vai junto.
     Traduções do original estão marcadas. Nada de provérbio sem autor. */
  const CITACOES = [
    ["Pawns are the soul of chess.", "François-André Danican Philidor", "L’Analyze des Échecs (1749), transl."],
    ["Chess, like love, like music, has the power to make men happy.", "Siegbert Tarrasch", "The Game of Chess (1931), preface"],
    ["Mistrust is the most necessary characteristic of the chess player.", "Siegbert Tarrasch", "The Game of Chess (1931)"],
    ["He who fears an isolated queen’s pawn should give up chess.", "Siegbert Tarrasch", "quoted in I. Chernev, The Most Instructive Games of Chess Ever Played (1965)"],
    ["On the chessboard, lies and hypocrisy do not survive long.", "Emanuel Lasker", "Lasker’s Manual of Chess"],
    ["To play for a draw, at any rate with White, is to some degree a crime against chess.", "Mikhail Tal", "The Life and Games of Mikhail Tal"],
    ["I like to say that the attacker always has the advantage.", "Garry Kasparov", "How Life Imitates Chess (2007)"],
    ["The public must come to see that chess is a violent sport. Chess is mental torture.", "Garry Kasparov", "quoted by Martin Amis, Independent on Sunday (1995)"],
    ["Tactics flow from a positionally superior game.", "Bobby Fischer", "My 60 Memorable Games (1969)"],
    ["Chess problems are the hymn-tunes of mathematics.", "G. H. Hardy", "A Mathematician’s Apology, §10"],
    ["I’m absolutely convinced that in chess – although it remains a game – there is nothing accidental.", "Tigran Petrosian", "quoted in A. Zographos, Music and Chess (2017)"],
    ["They say my chess games should be more interesting. I could be more interesting – and also lose.", "Tigran Petrosian", "quoted in D. Sirlin, Playing to Win (2005)"],
    ["It is not only the most delightful and scientific, but the most moral of amusements.", "Paul Morphy", "Testimonials to Paul Morphy (1859)"],
    ["It is eminently and emphatically the philosopher’s game.", "Paul Morphy", "Testimonials to Paul Morphy (1859)"],
    ["Life is a kind of chess, in which we have often points to gain.", "Benjamin Franklin", "The Morals of Chess (1786)"],
    ["[Chess] is, in its essential tendency, a gymnasium of the mind.", "Peter Pratt", "Studies of Chess (1803), p. iii"],
    ["The mistakes are all there, waiting to be made.", "Savielly Tartakower", "Die Hypermoderne Schachpartie (1924), transl."]
  ];
  const TROCA_MS = 6000, FADE_MS = 380;
  const carga = {el: null, timer: 0, i: 0, ligado: false};
  const semMovimento = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function analisando() {
    const p = document.getElementById("an-prog");
    return !!p && !p.hidden && document.body.classList.contains("review") && !!document.querySelector(".an-side");
  }

  function pintarCitacao() {
    const box = carga.el;
    if (!box) return;
    const [txt, autor, fonte] = CITACOES[carga.i % CITACOES.length];
    box.querySelector(".rs-cit-txt").textContent = `“${txt}”`;
    box.querySelector(".rs-cit-autor").textContent = autor;
    box.querySelector(".rs-cit-fonte").textContent = fonte;
  }

  function trocarCitacao() {
    const fig = carga.el && carga.el.querySelector(".rs-cit");
    if (!fig) return;
    carga.i = (carga.i + 1) % CITACOES.length;
    if (semMovimento()) { pintarCitacao(); return; }
    fig.classList.add("saindo");
    setTimeout(() => { pintarCitacao(); fig.classList.remove("saindo"); }, FADE_MS);
  }

  function montarCarga(lado) {
    if (carga.el && carga.el.isConnected) {
      if (carga.el.parentElement !== lado) lado.insertBefore(carga.el, lado.firstChild);
      return carga.el;
    }
    const box = el("section", "rs-load");
    box.setAttribute("aria-labelledby", "rs-load-h");
    box.setAttribute("aria-busy", "true");
    const head = el("div", "rs-head");
    const h = el("h2", "rs-titulo");
    h.id = "rs-load-h";
    h.append("Analyzing the ", el("em", "", "game"), "…");
    head.append(iconeSumula(), h);

    const linhaNum = el("div", "rs-load-num");
    linhaNum.append(el("b", "rs-load-pct", "0%"), el("span", "rs-load-pos", ""));
    const barra = el("div", "rs-load-barra");
    barra.setAttribute("role", "progressbar");
    barra.setAttribute("aria-label", "Analysis progress");
    barra.setAttribute("aria-valuemin", "0");
    barra.setAttribute("aria-valuemax", "100");
    barra.appendChild(el("i"));

    const fig = el("figure", "rs-cit");
    const bq = el("blockquote");
    bq.appendChild(el("p", "rs-cit-txt"));
    const cap = el("figcaption");
    cap.append(el("span", "rs-cit-autor"), el("cite", "rs-cit-fonte"));
    fig.append(bq, cap);

    const cancelar = el("button", "rs-load-cancel", "Cancel analysis");
    cancelar.type = "button";
    cancelar.addEventListener("click", () => {
      const b = document.getElementById("an-cancelar");
      if (b) b.click();
    });

    box.append(head, linhaNum, barra, fig, cancelar);
    lado.insertBefore(box, lado.firstChild);
    carga.el = box;
    carga.i = Math.floor(Math.random() * CITACOES.length);
    pintarCitacao();
    return box;
  }

  /* Percentual real: o mesmo que a Eve põe na barra dela (#an-prog-i). */
  function atualizarProgresso() {
    const box = carga.el;
    if (!box) return;
    const i = document.getElementById("an-prog-i");
    let pct = i ? parseFloat(i.style.width) : 0;
    if (!Number.isFinite(pct)) pct = 0;
    pct = Math.max(0, Math.min(100, pct));
    box.querySelector(".rs-load-barra > i").style.width = pct.toFixed(1) + "%";
    box.querySelector(".rs-load-barra").setAttribute("aria-valuenow", String(Math.round(pct)));
    box.querySelector(".rs-load-pct").textContent = Math.floor(pct) + "%";
    const t = document.getElementById("an-prog-txt");
    const m = t ? /(\d+)\s+of\s+(\d+)/.exec(t.textContent || "") : null;
    box.querySelector(".rs-load-pos").textContent = m ? `${m[1]} of ${m[2]} positions` : "";
  }

  function sincronizarCarga() {
    const on = analisando();
    document.body.classList.toggle("rs-carregando", on);
    if (on) {
      const box = montarCarga(document.querySelector(".an-side"));
      box.hidden = false;
      atualizarProgresso();
      if (!carga.timer) carga.timer = setInterval(trocarCitacao, TROCA_MS);
    } else {
      if (carga.el) carga.el.hidden = true;
      if (carga.timer) { clearInterval(carga.timer); carga.timer = 0; }
      /* Fim (ou cancelamento): volta o resumo com os números que existirem. */
      const u = estado.ultimo;
      if (carga.ligado && u && u.raiz.isConnected) {
        let d = u.dados;
        try {
          const novo = typeof window.chessReviewResumo === "function" ? window.chessReviewResumo() : null;
          if (novo && novo.w && novo.b) d = novo;
        } catch (_e) { /* mantém o último */ }
        carga.ligado = false;
        pintar(u.raiz, d, u.opcoes);
      }
    }
    carga.ligado = on;
    fases();
  }

  function vigiarCarga() {
    const p = document.getElementById("an-prog");
    if (!p) return;
    const obs = new MutationObserver(() => sincronizarCarga());
    obs.observe(p, {attributes: true, attributeFilter: ["hidden"], subtree: true, childList: true, characterData: true});
    const i = document.getElementById("an-prog-i");
    if (i) obs.observe(i, {attributes: true, attributeFilter: ["style"]});
    sincronizarCarga();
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
    /* Batch 7, item 8: com a análise rodando, a coluna mostra só o painel de
       carregamento (nada de número parcial). O resumo volta quando ela termina. */
    if (analisando()) { sincronizarCarga(); return true; }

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
      /* Batch 8: quem ganhou em verde ("won"), quem perdeu em vermelho ("lost"). */
      const perdeu = !!venc && venc !== lado;
      const box = el("div", "rs-jog " + lado + (venc === lado ? " venceu" : perdeu ? " perdeu" : ""));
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
      box.appendChild(el("span", "rs-res" + (empate ? " empate" : perdeu ? " perdeu" : ""),
        venc === lado ? "won" : perdeu ? "lost" : empate ? "draw" : ""));
      box.setAttribute("aria-label", `${lado === "w" ? "White" : "Black"}: ${nome}` +
        (j.elo ? `, ${j.elo}` : "") + (venc === lado ? ", won" : perdeu ? ", lost" : empate ? ", draw" : ""));
      box.setAttribute("role", "group");
      sJ.appendChild(box);
    });
    frag.appendChild(sJ);

    /* Batch 8, item 2: o gráfico de eval entra aqui (Players → gráfico → Accuracy).
       Só a vaga; o nó do gráfico é movido por posicionarGrafico(), sem recriar o Chart. */
    const sG = el("div", "rs-sec rs-graf");
    sG.appendChild(el("span", "rs-rot", "Evaluation"));
    frag.appendChild(sG);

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

    /* O gráfico passa direto para a vaga nova: não fica fora do DOM nem um instante. */
    const g = garantirAncora();
    if (g) sG.appendChild(g);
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
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", vigiarCarga);
  else vigiarCarga();
})();
