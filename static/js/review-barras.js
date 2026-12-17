/* Batch 7 (visual): barras de jogador em cima e embaixo do tabuleiro do Review.
   Avatar (círculo com a inicial: nenhuma imagem externa), nome, Elo, bandeira e
   relógio. Os dados são da Eve e só são lidos aqui:
     - analise.brancas/pretas/eloBrancas/eloPretas, analise.pgn, analise.tb (index.html)
     - anLerRelogios(pgn) e anLerControle(tc): o %clk de cada lance e o TimeControl
     - GET /api/player-profile?user=… (rota que já existe): país e título
   A barra de baixo é a do lado que está embaixo no tabuleiro (api.pov()).
   Nomes de jogador são dado externo: tudo por createElement/textContent. */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  const USUARIO = /^[A-Za-z0-9_-]{2,30}$/;
  const est = {chave: "", relogios: null, perfis: {}, pedidos: {}, emoji: null, ro: null};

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

  /* `analise` e `variante` são `let` do script principal: existem no escopo global,
     mas não em window. */
  function analiseAtual() {
    try { return typeof analise !== "undefined" ? analise : null; } catch (_e) { return null; }
  }
  function varianteAtual() {
    try { return typeof variante !== "undefined" ? variante : null; } catch (_e) { return null; }
  }

  function inicial(nome) {
    const limpo = String(nome || "").replace(/[^\p{L}\p{N}]/gu, "");
    return (limpo.charAt(0) || "?").toUpperCase();
  }

  /* ---------- bandeira ----------
     Emoji de bandeira não existe no Windows (vira "BR" em letras). Testa uma vez no
     canvas: se o desenho sair só em tons de cinza, usa um selo com a sigla. */
  function emojiBandeiraOk() {
    if (est.emoji !== null) return est.emoji;
    est.emoji = false;
    try {
      const c = document.createElement("canvas");
      c.width = c.height = 20;
      const x = c.getContext("2d", {willReadFrequently: true});
      x.textBaseline = "top";
      x.font = "16px sans-serif";
      x.fillText("\u{1F1E7}\u{1F1F7}", 0, 0);
      const d = x.getImageData(0, 0, 20, 20).data;
      for (let i = 0; i < d.length; i += 4) {
        if (d[i + 3] > 40 && (Math.abs(d[i] - d[i + 1]) > 30 || Math.abs(d[i + 1] - d[i + 2]) > 30)) { est.emoji = true; break; }
      }
    } catch (_e) { est.emoji = false; }
    return est.emoji;
  }

  function nomePais(sigla) {
    try { return new Intl.DisplayNames(["en"], {type: "region"}).of(sigla) || sigla; } catch (_e) { return sigla; }
  }

  function siglaPais(countryUrl) {
    const m = /\/country\/([A-Za-z]{2})$/.exec(String(countryUrl || ""));
    return m ? m[1].toUpperCase() : "";
  }

  function pintarBandeira(span, sigla) {
    span.hidden = !sigla;
    if (!sigla) { span.textContent = ""; return; }
    const pais = nomePais(sigla);
    span.title = pais;
    span.setAttribute("aria-label", pais);
    span.setAttribute("role", "img");
    if (emojiBandeiraOk()) {
      span.classList.remove("cod");
      span.textContent = String.fromCodePoint(...[...sigla].map(c => 0x1f1e6 + c.charCodeAt(0) - 65));
    } else {
      span.classList.add("cod");
      span.textContent = sigla;
    }
  }

  /* País e título vêm do perfil público (rota que a Eve já expõe). Uma busca por
     nome e por sessão; sem rede ou sem país, a barra só não mostra a bandeira. */
  function perfil(nome) {
    const k = String(nome || "").toLowerCase();
    if (!USUARIO.test(k)) return Promise.resolve(null);
    if (est.perfis[k] !== undefined) return Promise.resolve(est.perfis[k]);
    try {
      const s = sessionStorage.getItem("rv_perfil_" + k);
      if (s) { est.perfis[k] = JSON.parse(s); return Promise.resolve(est.perfis[k]); }
    } catch (_e) { /* sem sessionStorage */ }
    if (!est.pedidos[k]) {
      est.pedidos[k] = fetch("/api/player-profile?user=" + encodeURIComponent(k), {headers: {Accept: "application/json"}})
        .then(r => (r.ok ? r.json() : null))
        .then(j => {
          const p = j ? {pais: siglaPais(j.country), titulo: typeof j.title === "string" ? j.title.slice(0, 4) : ""} : null;
          est.perfis[k] = p;
          try { sessionStorage.setItem("rv_perfil_" + k, JSON.stringify(p)); } catch (_e) { /* cheio */ }
          return p;
        })
        .catch(() => null);
    }
    return est.pedidos[k];
  }

  /* ---------- relógio ---------- */
  function relogios(a) {
    const pgn = String(a.pgn || "");
    if (est.relogios && est.relogios.pgn === pgn) return est.relogios;
    let clks = [];
    let tc = null;
    try { if (typeof window.anLerRelogios === "function") clks = window.anLerRelogios(pgn); } catch (_e) { clks = []; }
    const m = /\[TimeControl "([^"]*)"\]/.exec(pgn);
    try { if (m && typeof window.anLerControle === "function") tc = window.anLerControle(m[1]); } catch (_e) { tc = null; }
    est.relogios = {pgn, clks, tc};
    return est.relogios;
  }

  /* Relógio de `cor` depois de `idx` lances: o último %clk dessa cor, ou o tempo
     inicial do TimeControl antes do primeiro lance dela. */
  function relogioEm(r, cor, idx) {
    if (!r.clks.length) return null;
    const par = cor === "w" ? 0 : 1;
    for (let k = Math.min(idx, r.clks.length) - 1; k >= 0; k--) {
      if (k % 2 === par && typeof r.clks[k] === "number") return r.clks[k];
    }
    return r.tc ? r.tc.inicial : null;
  }

  function formatar(seg) {
    const s = Math.max(0, Math.round(seg));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
    return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
  }

  function iconeRelogio() {
    const s = sv("svg", {"class": "rv-clk-ic", viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false"});
    s.append(sv("circle", {cx: 12, cy: 12, r: 8.5}), sv("path", {d: "M12 7.5V12l3 2"}));
    return s;
  }

  /* ---------- barras ---------- */
  function montarBarra(pos) {
    const b = el("div", "rv-pbar " + pos);
    b.setAttribute("role", "group");
    const av = el("span", "rv-av");
    av.setAttribute("aria-hidden", "true");
    const id = el("div", "rv-id");
    const tit = el("span", "rv-titulo");
    tit.hidden = true;
    const nome = el("span", "rv-nome");
    const elo = el("span", "rv-elo");
    const flag = el("span", "rv-flag");
    flag.hidden = true;
    const res = el("span", "rv-res");
    res.hidden = true;
    id.append(tit, nome, elo, flag, res);
    const clk = el("div", "rv-clk");
    clk.append(iconeRelogio(), el("b", "rv-clk-t"));
    b.append(av, id, clk);
    return b;
  }

  function garantirBarras(api) {
    const wrap = api && api.el ? api.el.querySelector(".tb-board-wrap") : null;
    const bd = wrap ? wrap.querySelector(":scope > .chessboard") : null;
    if (!bd) return null;
    let top = wrap.querySelector(":scope > .rv-pbar.top");
    let bot = wrap.querySelector(":scope > .rv-pbar.bot");
    if (!top) { top = montarBarra("top"); wrap.insertBefore(top, bd); }
    if (!bot) { bot = montarBarra("bot"); bd.insertAdjacentElement("afterend", bot); }
    wrap.classList.add("rv-com-barras");
    return {wrap, top, bot};
  }

  function preencherIdentidade(barra, cor, nome, elo) {
    barra.dataset.cor = cor;
    const av = barra.querySelector(".rv-av");
    av.className = "rv-av " + cor;
    av.textContent = inicial(nome);
    const n = barra.querySelector(".rv-nome");
    n.textContent = nome;
    n.title = nome;
    const e = barra.querySelector(".rv-elo");
    e.textContent = elo ? `(${elo})` : "";
    e.hidden = !elo;
    const flag = barra.querySelector(".rv-flag");
    const tit = barra.querySelector(".rv-titulo");
    pintarBandeira(flag, "");
    tit.hidden = true;
    barra.setAttribute("aria-label", `${cor === "w" ? "White" : "Black"}: ${nome}${elo ? ", " + elo : ""}`);
    const a = analiseAtual();
    const meta = a && a.meta && a.meta[cor];
    if (meta && meta.pais) {
      pintarBandeira(flag, meta.pais);
      if (meta.title) { tit.textContent = meta.title; tit.hidden = false; }
    } else {
      const pedido = nome;
      perfil(nome).then(p => {
        if (!p || n.textContent !== pedido) return;
        pintarBandeira(flag, p.pais);
        tit.textContent = p.titulo || "";
        tit.hidden = !p.titulo;
      });
    }
  }

  function atualizar() {
    const a = analiseAtual();
    const api = a && a.tb;
    if (!api || !api.el || api.el.id !== "an-board") return;
    const b = garantirBarras(api);
    if (!b) return;
    const temJogo = Array.isArray(a.sans) && a.sans.length > 0;
    b.top.hidden = b.bot.hidden = !temJogo;
    if (!temJogo) return;

    const pov = typeof api.pov === "function" && api.pov() === "b" ? "b" : "w";
    const corTop = pov === "w" ? "b" : "w";
    const meta = a.meta || {};
    const dados = {
      w: {nome: a.brancas || "White", elo: a.eloBrancas || (meta.w && meta.w.elo) || ""},
      b: {nome: a.pretas || "Black", elo: a.eloPretas || (meta.b && meta.b.elo) || ""}
    };
    const chave = [a.id, pov, dados.w.nome, dados.b.nome, dados.w.elo, dados.b.elo].join("|");
    if (chave !== est.chave) {
      est.chave = chave;
      preencherIdentidade(b.top, corTop, dados[corTop].nome, dados[corTop].elo);
      preencherIdentidade(b.bot, pov, dados[pov].nome, dados[pov].elo);
    }

    /* Numa variante (lance de teste) o relógio fica parado no último lance real. */
    const v = varianteAtual();
    let idx = api.estado ? api.estado.idx : 0;
    if (v && v.ativa) idx = Math.min(idx, v.base);
    const r = relogios(a);
    const fim = idx >= a.sans.length;
    const daVez = idx % 2 === 0 ? "w" : "b";
    /* Batch 8, itens 4 e 5: won/lost só na posição final (fora de variante) e só
       com resultado definido no PGN; partida em andamento ("*") não mostra nada. */
    const mRes = /\[Result "([^"]+)"\]/.exec(String(a.pgn || ""));
    const resultado = mRes ? mRes[1] : "";
    const venc = resultado === "1-0" ? "w" : resultado === "0-1" ? "b" : "";
    const empate = resultado === "1/2-1/2";
    const mostrarRes = fim && !(v && v.ativa) && (!!venc || empate);
    [b.top, b.bot].forEach(barra => {
      const cor = barra.dataset.cor;
      const tag = barra.querySelector(".rv-res");
      if (tag) {
        const txt = !mostrarRes ? "" : venc === cor ? "won" : venc ? "lost" : "draw";
        tag.textContent = txt;
        tag.className = "rv-res" + (txt === "won" ? " venceu" : txt === "lost" ? " perdeu" : txt ? " empate" : "");
        tag.hidden = !txt;
      }
      const clk = barra.querySelector(".rv-clk");
      const seg = relogioEm(r, cor, idx);
      clk.hidden = seg === null;
      if (seg === null) return;
      const ativo = !fim && cor === daVez;
      clk.classList.toggle("ativo", ativo);
      const inicial0 = r.tc ? r.tc.inicial : 0;
      clk.classList.toggle("pouco", seg < 20 || (inicial0 > 0 && seg <= inicial0 * 0.1));
      clk.querySelector(".rv-clk-t").textContent = formatar(seg);
      clk.setAttribute("aria-label", `${cor === "w" ? "White" : "Black"} clock: ${formatar(seg)}${ativo ? ", to move" : ""}`);
      barra.classList.toggle("da-vez", ativo);
    });
    alinharEval(b.wrap);
  }

  /* A barra de avaliação acompanha só o tabuleiro (não as barras de jogador nem a
     coluna lateral, que costuma ser mais alta). */
  function alinharEval(wrap) {
    const arena = wrap.closest(".an-arena");
    const ev = arena ? arena.querySelector(".an-evalwrap") : null;
    const bd = wrap.querySelector(":scope > .chessboard");
    if (!arena || !ev || !bd) return;
    const col = [...arena.children].find(c => c.contains(wrap));
    const medir = () => {
      if (!bd.offsetHeight || !col) return;
      /* Só alinha quando a barra fica ao lado do tabuleiro. Empilhada (celular),
         a margem empurraria a própria coluna e realimentaria a medida. */
      if (ev.getBoundingClientRect().right > col.getBoundingClientRect().left + 1) {
        arena.classList.remove("rv-eb-medido");
        arena.style.removeProperty("--rv-eb-top");
        arena.style.removeProperty("--rv-eb-h");
        return;
      }
      const topo = bd.getBoundingClientRect().top - arena.getBoundingClientRect().top;
      arena.style.setProperty("--rv-eb-top", Math.max(0, Math.round(topo)) + "px");
      arena.style.setProperty("--rv-eb-h", Math.round(bd.getBoundingClientRect().height) + "px");
      arena.classList.add("rv-eb-medido");
    };
    medir();
    if (!est.ro && typeof ResizeObserver === "function") {
      est.ro = new ResizeObserver(() => requestAnimationFrame(medir));
      est.ro.observe(wrap);
      est.ro.observe(arena);
    }
  }

  document.addEventListener("tb:posicao", ev => {
    const api = ev.detail && ev.detail.api;
    if (api && api.el && api.el.id === "an-board") atualizar();
  });
  /* As barras aparecem com o "Start Review": mede de novo quando o layout muda. */
  document.addEventListener("click", ev => {
    if (ev.target.closest && ev.target.closest("#an-rever, .rs-reabrir")) requestAnimationFrame(atualizar);
  });

  window.chessBarrasReview = {atualizar};
})();
