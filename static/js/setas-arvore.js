/* Batch 4 (visual): setas do melhor lance, sidebar top 3 e árvore de aberturas.
   A lógica é da Eve: cmTopLances(fen, n), openTrain(fen) e GET /api/opening-tree.
   Este arquivo só desenha e liga as chamadas. Sem substitutos: se a função da
   Eve não existir, a interface mostra um aviso neutro e não inventa dados.
   Dados externos entram sempre por textContent/atributos, nunca por innerHTML. */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  const CHAVE = "chess_setas";
  /* Batch 7: a engine desenha UMA seta só (a do lance 1), cinza claro e meio
     transparente (opacidade no CSS). Clicar na linha 2 ou 3 do painel troca a seta
     por aquela, sem cor de rank. As setas do usuário (setas-usuario.js) não mudam. */
  const COR_ENGINE = "#d0d0d0";
  const CORES = {1: COR_ENGINE, 2: COR_ENGINE, 3: COR_ENGINE};
  /* Medidas em casas (viewBox 0 0 8 8): o SVG acompanha o tamanho do tabuleiro. */
  const LARGURA = {1: 0.2, 2: 0.15, 3: 0.11};
  const PONTA_LARG = {1: 0.5, 2: 0.42, 3: 0.34};
  const PONTA_COMP = 0.34;
  const RECUO_SAIDA = 0.22;   /* a seta nasce fora do centro da peça de origem */
  const RECUO_ALVO = 0.18;    /* e a ponta para um pouco antes do centro do destino */
  const CASA = /^[a-h][1-8]$/;

  function criar(tag, cls, txt) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  }
  function criarSvg(tag, attrs) {
    const e = document.createElementNS(SVG, tag);
    Object.keys(attrs || {}).forEach(k => e.setAttribute(k, attrs[k]));
    return e;
  }

  function setasLigadas() {
    try { const v = localStorage.getItem(CHAVE); return v === "1" || v === "true"; }
    catch (_e) { return false; }
  }
  function gravarSetas(on) {
    try { localStorage.setItem(CHAVE, on ? "1" : "0"); } catch (_e) { /* só nesta sessão */ }
  }

  /* ================= Setas (tabuleiro.setSetas) ================= */

  const regs = new WeakMap();
  function registro(api) {
    let r = regs.get(api);
    if (!r) { r = {lista: [], destaque: 0}; regs.set(api, r); }
    return r;
  }

  function centro(casa, pov) {
    const f = casa.charCodeAt(0) - 97;
    const r = Number(casa[1]);
    return pov === "b" ? {x: 7 - f + 0.5, y: r - 1 + 0.5} : {x: f + 0.5, y: 8 - r + 0.5};
  }
  const arred = n => Math.round(n * 1000) / 1000;
  const ponto = p => arred(p.x) + "," + arred(p.y);
  function unit(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y;
    const d = Math.hypot(dx, dy) || 1;
    return {x: dx / d, y: dy / d, d};
  }
  const mais = (p, u, k) => ({x: p.x + u.x * k, y: p.y + u.y * k});

  /* Geometria de uma seta: haste (polyline) + ponta (triângulo). Cavalo vira L. */
  function geometria(de, para, pov, rank) {
    const a = centro(de, pov), b = centro(para, pov);
    const dx = Math.abs(b.x - a.x), dy = Math.abs(b.y - a.y);
    const cavalo = (dx === 1 && dy === 2) || (dx === 2 && dy === 1);
    const pts = [a];
    if (cavalo) pts.push(dy === 2 ? {x: a.x, y: b.y} : {x: b.x, y: a.y});
    pts.push(b);

    const u0 = unit(pts[0], pts[1]);
    const ini = mais(a, u0, RECUO_SAIDA);
    const antes = pts[pts.length - 2];
    const u = unit(antes, b);
    const ponta = mais(b, u, -RECUO_ALVO);
    const baseLast = pts.length === 2 ? ini : antes;
    const livre = Math.hypot(ponta.x - baseLast.x, ponta.y - baseLast.y);
    const comp = Math.min(PONTA_COMP, livre * 0.6);
    const base = mais(ponta, u, -comp);
    const n = {x: -u.y, y: u.x};
    const hw = PONTA_LARG[rank] / 2;
    const haste = pts.length === 2 ? [ini, base] : [ini, pts[1], base];
    return {
      haste: haste.map(ponto).join(" "),
      /* A borda começa um pouco antes para contornar também a saída da haste. */
      borda: [mais(ini, u0, -0.04)].concat(haste.slice(1)).map(ponto).join(" "),
      ponta: [ponta, mais(base, n, hw), mais(base, n, -hw)].map(ponto).join(" ")
    };
  }

  const rankDe = s => (s && [1, 2, 3].includes(Number(s.rank)) ? Number(s.rank) : 3);
  const setaValida = s => s && CASA.test(String(s.de)) && CASA.test(String(s.para)) && s.de !== s.para;

  function desenharSetas(api) {
    const bd = api && api.el ? api.el.querySelector(".chessboard") : null;
    if (!bd) return;
    const reg = registro(api);
    let svg = bd.querySelector(":scope > .tb-arrows");
    /* Uma seta só: a do rank escolhido no painel, senão a do lance 1. */
    const validas = setasLigadas() ? reg.lista.filter(setaValida) : [];
    const alvo = validas.some(s => rankDe(s) === reg.destaque) ? reg.destaque : 1;
    const itens = validas.filter(s => rankDe(s) === alvo).slice(0, 1);
    /* Desligado ou sem setas: a camada sai do DOM. */
    if (!itens.length) { if (svg) svg.remove(); return; }
    if (!svg) {
      svg = criarSvg("svg", {"class": "tb-arrows", viewBox: "0 0 8 8", preserveAspectRatio: "none",
        "aria-hidden": "true", focusable: "false"});
      bd.appendChild(svg);
    }
    const pov = typeof api.pov === "function" ? api.pov() : "w";
    const frag = document.createDocumentFragment();
    itens.forEach(s => {
      const rank = rankDe(s);
      /* Espessura sempre a da seta principal: rank não muda mais o desenho. */
      const g = geometria(s.de, s.para, pov, 1);
      const grupo = criarSvg("g", {"class": "tb-arrow" + (reg.destaque === rank ? " on" : ""), "data-rank": String(rank)});
      grupo.style.setProperty("--w", LARGURA[1] + "px");
      grupo.style.color = COR_ENGINE;
      const borda = criarSvg("g", {"class": "ta-borda"});
      borda.append(criarSvg("polyline", {points: g.borda}), criarSvg("polygon", {points: g.ponta}));
      const cor = criarSvg("g", {"class": "ta-cor"});
      cor.append(criarSvg("polyline", {points: g.haste}), criarSvg("polygon", {points: g.ponta}));
      grupo.append(borda, cor);
      frag.appendChild(grupo);
    });
    svg.replaceChildren(frag);
  }

  function pintar(api, lista) {
    const reg = registro(api);
    reg.lista = Array.isArray(lista) ? lista.slice(0, 8) : [];
    reg.destaque = 0;
    desenharSetas(api);
    return true;
  }

  function destacar(api, rank) {
    const reg = registro(api);
    reg.destaque = rank || 0;
    /* Só existe uma seta no tabuleiro: destacar outra linha redesenha com ela. */
    desenharSetas(api);
  }

  /* Chamado pelo criarTabuleiro: api.setSetas(lista) e api.setPov(cor). */
  /* geometria(de, para, pov, rank) também serve à camada do usuário (setas-usuario.js). */
  window.chessSetas = {pintar, reorientar: desenharSetas, destacar, geometria};

  /* ================= Toggle + sidebar top 3 ================= */

  const contextos = new Map();   /* container do tabuleiro -> contexto */

  function idLivre(base, sufixo) {
    return document.getElementById(base) ? `${base}-${sufixo}` : base;
  }

  function montarUi(container, api, tipo) {
    const topo = container.querySelector(".tb-topo");
    if (!topo) return null;
    const idTg = idLivre("toggle-setas", tipo);
    const idTop = idLivre("top3-lances", tipo);

    /* Batch 6: o antigo "Arrows" virou "Engine". Desligado, some a seta da engine e o
       painel de lances; as setas do usuário (botão direito) continuam. Mesma chave. */
    const rotulo = criar("label", "setas-tg");
    const soMelhor = tipo === "board";
    rotulo.title = soMelhor ? "Show the engine’s best move (arrow and panel). Your own arrows stay."
      : "Show the engine’s best move (arrow) and its top 3 moves (panel). Your own arrows stay.";
    const tg = criar("input", "toggle-setas");
    tg.type = "checkbox";
    tg.id = idTg;
    tg.setAttribute("role", "switch");
    tg.setAttribute("aria-controls", idTop);
    tg.setAttribute("aria-label", "Engine suggestions");
    const olho = criarSvg("svg", {"class": "eng-ic", viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false"});
    const on = criarSvg("g", {"class": "eng-on"});
    on.append(criarSvg("path", {d: "M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12Z"}),
      criarSvg("circle", {cx: 12, cy: 12, r: 2.8}));
    const off = criarSvg("g", {"class": "eng-off"});
    off.append(criarSvg("path", {d: "M2.5 12s3.5-6.5 9.5-6.5c2 0 3.7.7 5.1 1.7M21.5 12s-3.5 6.5-9.5 6.5c-2 0-3.7-.7-5.1-1.7"}),
      criarSvg("path", {d: "M4 20 20 4"}));
    olho.append(on, off);
    rotulo.append(tg, olho, criar("span", "setas-tg-txt", "Engine"));
    topo.insertBefore(rotulo, topo.firstChild);

    const box = criar("section", "top3-box");
    box.setAttribute("aria-label", soMelhor ? "Best move" : "Top 3 moves");
    box.hidden = true;
    const h = criar("h3", "", soMelhor ? "Best move " : "Top 3 moves ");
    h.appendChild(criar("small", "", "engine"));
    const lista = criar("div", "top3-lances");
    lista.id = idTop;
    lista.setAttribute("aria-live", "polite");
    /* Batch 7: altura fixa de N linhas (3 no Review, 1 no Board), sem pulo de layout. */
    lista.style.setProperty("--n", soMelhor ? "1" : "3");
    /* Batch 8: profundidade atual da busca (evento tb:analise-parcial). */
    const prof = criar("span", "top3-prof");
    prof.hidden = true;
    prof.title = "Search depth";
    box.append(h, prof, lista);

    let lado = null, antes = null;
    if (tipo === "review") {
      const arena = container.closest(".an-arena");
      lado = arena ? arena.querySelector(".an-side") : null;
      antes = lado ? lado.querySelector(":scope > h3") : null;
    } else {
      lado = container.querySelector(".tb-side");
      const status = lado ? lado.querySelector(".tb-status") : null;
      antes = status ? status.nextSibling : null;
    }
    if (!lado) return null;
    lado.querySelectorAll(":scope > .top3-box").forEach(n => n.remove());
    lado.insertBefore(box, antes);

    const ctx = {container, api, tipo, toggle: tg, box, lista, prof, req: 0, timer: 0, fen: "", parcial: {}};
    tg.checked = setasLigadas();
    tg.addEventListener("change", () => {
      gravarSetas(tg.checked);
      sincronizarTodos();
    });
    lista.addEventListener("click", ev => {
      const linha = ev.target.closest(".top3-row[data-rank]");
      if (!linha) return;
      const rank = Number(linha.dataset.rank);
      const ja = linha.getAttribute("aria-pressed") === "true";
      lista.querySelectorAll(".top3-row").forEach(b => b.setAttribute("aria-pressed", "false"));
      if (!ja) linha.setAttribute("aria-pressed", "true");
      destacar(ctx.api, ja ? 0 : rank);
    });
    return ctx;
  }

  function contextoDe(api) {
    const c = api && api.el;
    if (!c) return null;
    const tipo = c.id === "free-board" ? "board" : c.id === "an-board" ? "review" : "";
    if (!tipo) return null;
    let ctx = contextos.get(c);
    if (ctx && ctx.toggle.isConnected && ctx.box.isConnected) { ctx.api = api; return ctx; }
    ctx = montarUi(c, api, tipo);
    if (ctx) contextos.set(c, ctx);
    return ctx;
  }

  function mensagem(ctx, texto) {
    ctx.fen = "";
    const p = criar("p", "top3-msg", texto);
    ctx.lista.replaceChildren(p);
    ctx.lista.removeAttribute("aria-busy");
  }

  /* Enquanto calcula: linhas-fantasma do mesmo tamanho das reais, com brilho lento. */
  function esqueletoTop3(ctx) {
    const n = ctx.tipo === "board" ? 1 : 3;
    const frag = document.createDocumentFragment();
    for (let i = 0; i < n; i++) {
      const r = criar("div", "top3-row top3-sk");
      r.setAttribute("aria-hidden", "true");
      r.append(criar("i", "sk-dot"), criar("i", "sk-san"), criar("i", "sk-ev"));
      frag.appendChild(r);
    }
    frag.appendChild(criar("span", "top3-sr", "Calculating…"));
    ctx.lista.replaceChildren(frag);
    ctx.lista.setAttribute("aria-busy", "true");
  }

  /* cmTopLances devolve cp/mate na visão de quem joga; aqui vira visão das
     brancas, igual à barra e ao painel de análise do tabuleiro. */
  function textoAval(m, pretasJogam) {
    const s = pretasJogam ? -1 : 1;
    if (Number.isFinite(m.mate) && m.mate !== 0) { const n = s * m.mate; return (n > 0 ? "M" : "-M") + Math.abs(n); }
    if (Number.isFinite(m.cp)) { const cp = s * m.cp; return (cp >= 0 ? "+" : "") + (cp / 100).toFixed(2); }
    return "–";
  }

  function normalizar(res) {
    return (Array.isArray(res) ? res : []).map(m => {
      if (!m) return null;
      const uci = String(m.uci || "");
      const de = String(m.de || uci.slice(0, 2));
      const para = String(m.para || uci.slice(2, 4));
      if (!CASA.test(de) || !CASA.test(para)) return null;
      const num = v => (v === null || v === undefined || v === "" ? NaN : Number(v));
      return {de, para, san: String(m.san || uci || de + para), cp: num(m.cp), mate: num(m.mate)};
    }).filter(Boolean).slice(0, 3);
  }

  /* Batch 8, item 7: uma linha por vez. Cria a linha do rank se faltar (na ordem)
     e só troca o texto que mudou: nada de refazer a lista, nada pisca. O esqueleto
     sai quando chega a primeira linha de verdade. */
  function linhaTop3(ctx, rank, m, pretas) {
    const lista = ctx.lista;
    lista.querySelectorAll(":scope > .top3-sk, :scope > .top3-sr, :scope > .top3-msg").forEach(n => n.remove());
    let b = lista.querySelector(`:scope > .top3-row[data-rank="${rank}"]`);
    if (!b) {
      b = criar("button", "top3-row");
      b.type = "button";
      b.dataset.rank = String(rank);
      b.setAttribute("aria-pressed", "false");
      const dot = criar("span", "top3-dot");
      dot.setAttribute("aria-hidden", "true");
      b.append(dot, criar("span", "top3-san"), criar("span", "top3-ev"));
      const depois = [...lista.querySelectorAll(":scope > .top3-row[data-rank]")].find(x => Number(x.dataset.rank) > rank);
      lista.insertBefore(b, depois || null);
    }
    const ev = textoAval(m, pretas);
    const s = b.querySelector(".top3-san"), e = b.querySelector(".top3-ev");
    if (s.textContent !== m.san) s.textContent = m.san;
    if (e.textContent !== ev) e.textContent = ev;
    const rot = `Move ${rank}: ${m.san}, ${ev}. Show its arrow`;
    if (b.getAttribute("aria-label") !== rot) b.setAttribute("aria-label", rot);
  }

  function pintarLinhas(ctx, itens, fen) {
    const pretas = String(fen || "").split(" ")[1] === "b";
    itens.forEach((m, i) => linhaTop3(ctx, i + 1, m, pretas));
    ctx.lista.querySelectorAll(":scope > .top3-row[data-rank]").forEach(b => {
      if (Number(b.dataset.rank) > itens.length) b.remove();
    });
    ctx.lista.removeAttribute("aria-busy");
  }

  function mostrarProfundidade(ctx, depth) {
    const d = Number(depth);
    if (!ctx.prof) return;
    if (!(d > 0)) { ctx.prof.hidden = true; ctx.prof.textContent = ""; return; }
    const t = `depth ${d}`;
    if (ctx.prof.textContent !== t) ctx.prof.textContent = t;
    ctx.prof.hidden = false;
  }

  const chaveFen = f => String(f || "").trim().split(/\s+/).slice(0, 4).join(" ");

  /* SAN do 1º lance da PV, ou null se ele não for legal aqui (linha de outra posição). */
  function lanceDaPv(ctx, fen, uci) {
    const jogo = ctx.api && ctx.api.estado && ctx.api.estado.jogo;
    if (!jogo || !/^[a-h][1-8][a-h][1-8][qrbn]?$/.test(uci)) return null;
    try {
      const g = new jogo.constructor(fen);
      const mv = g.move({from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || "q"});
      return mv && mv.san ? {de: uci.slice(0, 2), para: uci.slice(2, 4), san: mv.san} : null;
    } catch (_e) { return null; }
  }

  /* Evento da Eve: {fen, multipv, depth, cp, mate, pv}. Só vale para a posição que
     está na tela; o resto é ignorado. */
  function aoParcial(ev) {
    const d = ev && ev.detail;
    if (!d || !d.fen) return;
    const rank = Number(d.multipv) || 1;
    const pv = Array.isArray(d.pv) ? d.pv : String(d.pv || "").split(/\s+/);
    const num = v => (v === null || v === undefined || v === "" ? NaN : Number(v));
    contextos.forEach((ctx, c) => {
      if (!c.isConnected || !ctx.fen || ctx.box.hidden || !setasLigadas()) return;
      if (chaveFen(d.fen) !== chaveFen(ctx.fen)) return;
      if (rank < 1 || rank > (ctx.tipo === "board" ? 1 : 3)) return;
      const m = lanceDaPv(ctx, ctx.fen, String(pv[0] || ""));
      if (!m) return;
      m.cp = num(d.cp);
      m.mate = num(d.mate);
      linhaTop3(ctx, rank, m, String(ctx.fen).split(" ")[1] === "b");
      /* Continua "ocupado" para leitores de tela até o resultado final. */
      ctx.lista.setAttribute("aria-busy", "true");
      mostrarProfundidade(ctx, d.depth);
      /* A seta acompanha a linha 1 (ou a linha que o usuário marcou). */
      ctx.parcial[rank] = {de: m.de, para: m.para, cor: COR_ENGINE, rank};
      const reg = registro(ctx.api);
      reg.lista = Object.values(ctx.parcial);
      desenharSetas(ctx.api);
    });
  }
  /* Captura na window: pega o evento venha ele da window, do document ou do tabuleiro. */
  window.addEventListener("tb:analise-parcial", aoParcial, true);

  function analisePropriaPronta(ctx) {
    const e = ctx.api.estado;
    if (!e || !ctx.container.querySelector(".tb-eng")) return true;   /* sem análise própria (Review) */
    if (e.estadoAnalise === "erro" || e.estadoAnalise === "fim") return true;
    /* SF_PROFUNDIDADE é um `let` global do script principal (não fica em window). */
    const sel = ctx.container.querySelector(".sel-prof");
    const alvo = (typeof SF_PROFUNDIDADE === "number" ? SF_PROFUNDIDADE : 0) || Number(sel && sel.value) || 0;
    if (!(alvo > 0 && e.depth >= alvo)) return false;
    /* Linhas de uma busca anterior (lance jogado com o motor ocupado) podem chegar
       com profundidade alta e PV da posição velha. Só conta como pronta se o 1º
       lance da linha principal for legal aqui; senão a busca nova ainda vai rodar. */
    const l1 = e.linhas && e.linhas[1];
    const uci = l1 && l1.pv && l1.pv[0];
    if (!uci || !e.jogo || typeof e.jogo.moves !== "function") return true;
    try {
      return e.jogo.moves({verbose: true}).some(m => m.from === uci.slice(0, 2) && m.to === uci.slice(2, 4));
    } catch (_e) { return true; }
  }

  let filaMotor = Promise.resolve();

  function atualizarTop3(ctx) {
    const api = ctx.api;
    const on = setasLigadas();
    ctx.toggle.checked = on;
    ctx.box.hidden = !on;
    clearTimeout(ctx.timer);
    const id = ++ctx.req;
    ctx.fen = "";
    ctx.parcial = {};
    mostrarProfundidade(ctx, 0);
    pintar(api, []);
    if (!on) { ctx.lista.replaceChildren(); return; }
    const jogo = api.estado && api.estado.jogo;
    const fen = jogo ? jogo.fen() : "";
    if (jogo && jogo.isGameOver()) { mensagem(ctx, "Game over · no moves to suggest."); return; }
    if (typeof window.cmTopLances !== "function") { mensagem(ctx, "Top moves aren’t available yet."); return; }
    esqueletoTop3(ctx);
    ctx.fen = fen;
    /* Pequena espera: navegar lance a lance (ou o autoplay) não enfileira o motor. */
    ctx.timer = setTimeout(async () => {
      /* O tabuleiro livre já roda a própria análise no mesmo motor: espera ela
         chegar à profundidade escolhida para não interromper o painel. */
      const t0 = Date.now();
      while (!analisePropriaPronta(ctx) && Date.now() - t0 < 20000) {
        await new Promise(r => setTimeout(r, 200));
        if (id !== ctx.req) return;
      }
      let res = null;
      /* O Board mostra só a melhor seta, mas o motor é compartilhado com o painel
         de análise: pedir 1 linha deixaria o MultiPV em 1 se o usuário jogar antes
         do fim da busca, e o painel cairia para 1 linha. Pede 3 e mostra 1. */
      const quantos = ctx.tipo === "board" ? 1 : 3;
      /* Uma busca por vez: pedir outra com o motor ocupado faz a resposta da busca
         anterior (outra posição) chegar como se fosse desta. Espera a fila andar. */
      await filaMotor;
      if (id !== ctx.req) return;
      const pedido = Promise.resolve().then(() => window.cmTopLances(fen, 3));
      filaMotor = pedido.then(() => {}, () => {});
      try { res = await pedido; } catch (_e) { res = null; }
      if (id !== ctx.req) return;
      /* Navegando rápido, o motor compartilhado pode devolver a busca da posição
         anterior. Um lance ilegal aqui basta para saber disso: nada de seta errada. */
      const legal = m => {
        try {
          return !jogo || typeof jogo.moves !== "function" || new jogo.constructor(fen).moves({verbose: true}).some(x => x.from === m.de && x.to === m.para);
        } catch (_e) { return true; }
      };
      const todos = normalizar(res);
      /* Linhas parciais já conferidas nesta posição valem mais que um final trocado. */
      const temParcial = Object.keys(ctx.parcial).length > 0;
      if (todos.length && !todos.every(legal)) {
        if (temParcial) { ctx.lista.removeAttribute("aria-busy"); ctx.fen = ""; return; }
        mensagem(ctx, "Engine is out of sync for this position."); return;
      }
      const itens = todos.slice(0, quantos);
      if (!itens.length) {
        if (temParcial) { ctx.lista.removeAttribute("aria-busy"); ctx.fen = ""; return; }
        mensagem(ctx, "No suggestions for this position."); return;
      }
      const marcada = ctx.lista.querySelector('.top3-row[aria-pressed="true"]');
      pintarLinhas(ctx, itens, fen);
      pintar(api, itens.map((m, i) => ({de: m.de, para: m.para, cor: CORES[i + 1], rank: i + 1})));
      /* A linha que o usuário marcou durante a busca continua marcada. */
      if (marcada && marcada.isConnected && Number(marcada.dataset.rank) <= itens.length) destacar(api, Number(marcada.dataset.rank));
      else ctx.lista.querySelectorAll(".top3-row").forEach(b => b.setAttribute("aria-pressed", "false"));
      ctx.fen = "";
      retomarAnalise(ctx);
    }, 160);
  }

  /* Motor compartilhado: se a busca das setas interrompeu a análise do painel, ele
     fica com linhas velhas ou incompletas. Pede a análise de novo pelo mesmo
     caminho do seletor de profundidade (change em .sel-prof → pedirAnalise). */
  function retomarAnalise(ctx) {
    const e = ctx.api.estado;
    const sel = ctx.container.querySelector(".sel-prof");
    if (!e || !sel || !ctx.container.querySelector(".tb-eng")) return;
    if (e.estadoAnalise === "erro" || e.estadoAnalise === "fim" || !e.jogo) return;
    let legais = [];
    try { legais = e.jogo.moves({verbose: true}); } catch (_e) { return; }
    const legal = uci => !!uci && legais.some(m => m.from === uci.slice(0, 2) && m.to === uci.slice(2, 4));
    let alvo = 3;
    try { if (typeof engCfg === "object" && engCfg && Number(engCfg.linhas)) alvo = Number(engCfg.linhas); } catch (_e) { /* padrão 3 */ }
    alvo = Math.max(1, Math.min(alvo, legais.length));
    const linhas = Object.values(e.linhas || {});
    const ok = linhas.length >= alvo && linhas.every(l => legal(l && l.pv && l.pv[0]));
    if (!ok) sel.dispatchEvent(new Event("change", {bubbles: true}));
  }

  function sincronizarTodos() {
    contextos.forEach((ctx, c) => {
      if (!c.isConnected) { contextos.delete(c); return; }
      atualizarTop3(ctx);
    });
  }

  /* criarTabuleiro avisa a cada posição nova (evento "tb:posicao"). */
  document.addEventListener("tb:posicao", ev => {
    const api = ev.detail && ev.detail.api;
    const ctx = contextoDe(api);
    if (ctx) atualizarTop3(ctx);
  });
  /* Outra aba mudou o toggle. */
  window.addEventListener("storage", ev => { if (ev.key === CHAVE) sincronizarTodos(); });

  /* ================= Árvore de aberturas (#openings-tree) ================= */

  let seqGrupo = 0;

  function urlArvore(familia, caminho) {
    let u = `/api/opening-tree?family=${encodeURIComponent(familia)}&path=${encodeURIComponent(caminho.join(" "))}`;
    try {
      /* `user` é global do script principal; a Eve pode ignorar o parâmetro. */
      const quem = typeof user === "function" ? user() : "";
      if (quem) u += `&user=${encodeURIComponent(quem)}`;
    } catch (_e) { /* sem usuário */ }
    return u;
  }

  function lerNos(j) {
    const lista = Array.isArray(j) ? j : (j && (j.children || j.nodes || j.tree || j.moves)) || [];
    return lista.filter(x => x && x.san);
  }

  function esqueleto(ul) {
    ul.setAttribute("aria-busy", "true");
    const frag = document.createDocumentFragment();
    for (let i = 0; i < 3; i++) {
      const li = criar("li", "ot-skel");
      li.setAttribute("aria-hidden", "true");
      li.append(criar("i", "sk-a"), criar("i", "sk-b"), criar("i", "sk-c"));
      frag.appendChild(li);
    }
    const sr = criar("li", "ot-sr", "Loading moves…");
    frag.appendChild(sr);
    ul.replaceChildren(frag);
  }

  function chevron() {
    const s = criarSvg("svg", {"class": "ot-chev", viewBox: "0 0 10 10", "aria-hidden": "true", focusable: "false"});
    s.appendChild(criarSvg("path", {d: "M3.5 1.8 6.8 5 3.5 8.2"}));
    return s;
  }

  function rotuloLance(san, ply) {
    const num = Math.floor(ply / 2) + 1;
    return (ply % 2 === 0 ? `${num}. ` : `${num}… `) + san;
  }

  function noArvore(no, caminho) {
    const ply = caminho.length - 1;
    const n = Math.max(0, Number(no.n) || 0);
    let wr = Number(no.wr);
    wr = Number.isFinite(wr) ? Math.max(0, Math.min(100, wr)) : 0;
    const gid = `ot-g-${++seqGrupo}`;

    const li = criar("li", "ot-item");
    li.dataset.path = caminho.join(" ");
    const linha = criar("div", "ot-row");

    const bt = criar("button", "ot-node");
    bt.type = "button";
    bt.setAttribute("aria-expanded", "false");
    bt.setAttribute("aria-controls", gid);
    /* n = 0: lance só da linha salva, nunca jogado — sem "0%" enganoso. */
    const jogado = n > 0;
    if (!jogado) li.classList.add("ot-nunca");
    const txtN = jogado ? `${n.toLocaleString("en-US")} ${n === 1 ? "game" : "games"}` : "not played";
    const txtWr = jogado ? `${Math.round(wr)}%` : "–";
    bt.setAttribute("aria-label", `${rotuloLance(String(no.san), ply)}, ` +
      (jogado ? `${txtN}, ${txtWr} wins` : "saved line, not played yet"));
    const barra = criar("span", "ot-bar");
    const fill = criar("i");
    fill.style.width = (jogado ? wr : 0) + "%";
    barra.appendChild(fill);
    bt.append(
      chevron(),
      criar("span", "ot-san", rotuloLance(String(no.san), ply)),
      criar("span", "ot-n", txtN),
      barra,
      criar("span", "ot-wr", txtWr)
    );

    const tr = criar("button", "btn-train", "Train");
    tr.type = "button";
    if (no.fen) {
      tr.dataset.fen = String(no.fen);
      tr.title = "Train this line on the board";
    } else {
      tr.setAttribute("aria-disabled", "true");
      tr.title = "No saved line";
    }
    linha.append(bt, tr);

    const filhos = criar("ul", "ot-list");
    filhos.id = gid;
    filhos.hidden = true;
    li.append(linha, filhos);
    return li;
  }

  async function carregarNivel(ul, familia, caminho) {
    esqueleto(ul);
    let nos = null;
    try {
      const r = await fetch(urlArvore(familia, caminho), {headers: {Accept: "application/json"}});
      if (!r.ok) throw new Error("http " + r.status);
      nos = lerNos(await r.json());
    } catch (_e) {
      nos = null;
    }
    ul.removeAttribute("aria-busy");
    if (nos === null) {
      ul.replaceChildren(criar("li", "ot-fim", "Opening tree unavailable right now."));
      ul.dataset.erro = "1";
      return;
    }
    if (!nos.length) {
      ul.replaceChildren(criar("li", "ot-fim", caminho.length ? "End of saved line" : "No moves saved for this opening yet."));
      return;
    }
    const frag = document.createDocumentFragment();
    nos.forEach(no => frag.appendChild(noArvore(no, caminho.concat(String(no.san)))));
    ul.replaceChildren(frag);
  }

  function expandir(bt, abrir) {
    const li = bt.closest(".ot-item");
    const ul = li && li.querySelector(":scope > .ot-list");
    if (!ul) return;
    const vai = abrir === undefined ? bt.getAttribute("aria-expanded") !== "true" : abrir;
    bt.setAttribute("aria-expanded", vai ? "true" : "false");
    ul.hidden = !vai;
    /* Só busca os filhos na primeira vez (ou de novo, se a busca falhou). */
    if (vai && (!li.dataset.carregado || ul.dataset.erro)) {
      li.dataset.carregado = "1";
      delete ul.dataset.erro;
      const arvore = bt.closest(".ot");
      carregarNivel(ul, arvore ? arvore.dataset.familia : "", li.dataset.path.split(" ").filter(Boolean));
    }
  }

  function aviso(arvore, texto) {
    const box = arvore.closest(".ot-box");
    const p = box && box.querySelector(".ot-aviso");
    if (p) p.textContent = texto;
  }

  function nosVisiveis(arvore) {
    return Array.from(arvore.querySelectorAll(".ot-node")).filter(b => b.offsetParent !== null);
  }

  function montarArvore(painel, familia) {
    if (!painel || !familia) return;
    painel.querySelectorAll(":scope > .ot-box").forEach(n => n.remove());
    const box = criar("section", "ot-box");
    const h = criar("h2", "", "Opening tree ");
    h.appendChild(criar("span", "hint", "your games, move by move"));
    const arvore = criar("div", "ot");
    arvore.id = "openings-tree";
    arvore.dataset.familia = familia;
    arvore.setAttribute("role", "group");
    arvore.setAttribute("aria-label", `Opening tree: ${familia}`);
    const raiz = criar("ul", "ot-list ot-root");
    arvore.appendChild(raiz);
    const av = criar("p", "ot-aviso");
    av.setAttribute("role", "status");
    av.setAttribute("aria-live", "polite");
    box.append(h, arvore, av);
    painel.appendChild(box);

    arvore.addEventListener("click", ev => {
      const tr = ev.target.closest(".btn-train");
      if (tr) {
        if (tr.getAttribute("aria-disabled") === "true" || !tr.dataset.fen) return;
        if (typeof window.openTrain === "function") { aviso(arvore, ""); window.openTrain(tr.dataset.fen); }
        else aviso(arvore, "Training isn’t available yet.");
        return;
      }
      const bt = ev.target.closest(".ot-node");
      if (bt) expandir(bt);
    });

    arvore.addEventListener("keydown", ev => {
      const bt = ev.target.closest ? ev.target.closest(".ot-node") : null;
      if (!bt) return;
      const lista = nosVisiveis(arvore);
      const i = lista.indexOf(bt);
      let alvo = null;
      if (ev.key === "ArrowDown") alvo = lista[i + 1];
      else if (ev.key === "ArrowUp") alvo = lista[i - 1];
      else if (ev.key === "Home") alvo = lista[0];
      else if (ev.key === "End") alvo = lista[lista.length - 1];
      else if (ev.key === "ArrowRight") {
        if (bt.getAttribute("aria-expanded") !== "true") { ev.preventDefault(); expandir(bt, true); }
        return;
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        if (bt.getAttribute("aria-expanded") === "true") { expandir(bt, false); return; }
        const pai = bt.closest(".ot-item").parentElement.closest(".ot-item");
        alvo = pai ? pai.querySelector(":scope > .ot-row > .ot-node") : null;
      } else return;
      ev.preventDefault();
      if (alvo) alvo.focus();
    });

    carregarNivel(raiz, familia, []);
  }

  /* Chamado por openFamily() depois de montar o painel da família. */
  window.chessArvore = {montar: montarArvore};
})();
