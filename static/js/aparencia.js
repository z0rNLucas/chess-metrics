/* Batch 5 (visual): aparência do tabuleiro, filtro global na Board e estados do painel de análise.
   Carregado no <head>: aplica tema e set antes do primeiro tabuleiro ser desenhado.
   Formato em localStorage "chess_board_config": {"v":1,"pecas":"<set>","tabuleiro":"<tema>"}.
   criarTabuleiro lê o set por window.chessPecaBase (pasta das peças, termina em "/"). */
(function () {
  "use strict";

  const CHAVE = "chess_board_config";
  const BASE = "/static/img/pieces/";
  const RE_PECA = /\/static\/img\/pieces\/(?:[a-z0-9-]+\/)?([wb][KQRBNP])\.svg(?:\?.*)?$/;

  /* Sets com licença clara (detalhes em static/img/pieces/<set>/README.md). */
  const SETS = [
    {id: "cburnett", nome: "Cburnett", autor: "Colin M.L. Burnett", lic: "CC BY-SA 3.0", pasta: ""},
    {id: "merida", nome: "Merida", autor: "Armando Hernandez Marroquin", lic: "GPLv2+", pasta: "merida/"},
    {id: "chessnut", nome: "Chessnut", autor: "Alexis Luengas", lic: "Apache 2.0", pasta: "chessnut/"},
    {id: "fantasy", nome: "Fantasy", autor: "Maurizio Monge", lic: "MIT", pasta: "fantasy/"},
    {id: "spatial", nome: "Spatial", autor: "Maurizio Monge", lic: "MIT", pasta: "spatial/"},
    {id: "celtic", nome: "Celtic", autor: "Maurizio Monge", lic: "MIT", pasta: "celtic/"},
    {id: "shapes", nome: "Shapes", autor: "flugsio", lic: "CC BY-SA 4.0", pasta: "shapes/"},
    {id: "rhosgfx", nome: "RhosGFX", autor: "RhosGFX", lic: "CC0 1.0", pasta: "rhosgfx/"},
    {id: "papercut", nome: "Papercut", autor: "Nikolay Anzarov", lic: "CC BY 4.0", pasta: "papercut/"},
    {id: "totoy", nome: "Totoy", autor: "Kosal Sen", lic: "CC BY 4.0", pasta: "totoy/"},
    {id: "mpchess", nome: "MPChess", autor: "Maxime Chupin", lic: "GPLv3+", pasta: "mpchess/"}
  ];
  /* As cores de cada tema ficam em static/css/aparencia.css (--sq-light / --sq-dark). */
  const TEMAS = [
    {id: "sumula", nome: "Súmula"},
    {id: "green", nome: "Green"},
    {id: "blue", nome: "Blue"},
    {id: "brown", nome: "Brown"},
    {id: "purple", nome: "Purple"},
    {id: "wood", nome: "Wood"},
    {id: "marble", nome: "Marble"},
    {id: "ice", nome: "Ice"},
    {id: "gray", nome: "Gray"},
    {id: "bw", nome: "Black & white"},
    {id: "ocean", nome: "Ocean"}
  ];
  /* Batch 6: paletas das setas do usuário. As cores ficam em static/css/setas-usuario.css
     ([data-setas-paleta]); aqui só as amostras do painel. */
  const PALETAS = [
    {id: "padrao", nome: "Default", desc: "Same look as the engine arrow", c: ["#96bc4b", "#d9412b", "#3d8bd4", "#f2c12e"]},
    {id: "alto", nome: "High contrast", desc: "Bright fill, near-black outline", c: ["#3ee66a", "#ff4d3d", "#52a8ff", "#ffe14a"]},
    {id: "dalton", nome: "Color-blind safe", desc: "Okabe–Ito palette", c: ["#009e73", "#d55e00", "#0072b2", "#f0e442"]}
  ];
  const PADRAO = {v: 1, pecas: "cburnett", tabuleiro: "sumula", setas: "padrao"};

  const setDe = id => SETS.find(s => s.id === id) || SETS[0];
  const temaDe = id => TEMAS.find(t => t.id === id) || TEMAS[0];
  const paletaDe = id => PALETAS.find(p => p.id === id) || PALETAS[0];

  function ler() {
    let c = null;
    try { c = JSON.parse(localStorage.getItem(CHAVE) || "null"); } catch (_e) { c = null; }
    c = c && typeof c === "object" ? c : {};
    return {v: 1, pecas: setDe(c.pecas).id, tabuleiro: temaDe(c.tabuleiro).id, setas: paletaDe(c.setas).id};
  }

  function gravar(cfg) {
    try { localStorage.setItem(CHAVE, JSON.stringify(cfg)); } catch (_e) { /* sem storage: vale só nesta aba */ }
  }

  let atual = ler();
  let painel = null, botao = null, credito = null;   /* painel "Appearance" (montado no DOMContentLoaded) */

  /* Troca o src das peças já desenhadas, sem recriar nada. As miniaturas dos cards
     de set (data-set) ficam com o próprio set. */
  function trocarPecas(raiz) {
    const base = window.chessPecaBase;
    (raiz || document).querySelectorAll('img[src*="/static/img/pieces/"]').forEach(img => {
      if (img.closest("[data-ap-set]")) return;
      const m = RE_PECA.exec(img.getAttribute("src") || "");
      if (!m) return;
      const novo = base + m[1] + ".svg";
      if (img.getAttribute("src") !== novo) img.setAttribute("src", novo);
    });
  }

  function aplicar(cfg, gravarTambem) {
    atual = {v: 1, pecas: setDe(cfg.pecas).id, tabuleiro: temaDe(cfg.tabuleiro).id, setas: paletaDe(cfg.setas).id};
    const html = document.documentElement;
    html.setAttribute("data-piece-set", atual.pecas);
    html.setAttribute("data-board-theme", atual.tabuleiro);
    html.setAttribute("data-setas-paleta", atual.setas);
    window.chessPecaBase = BASE + setDe(atual.pecas).pasta;
    if (gravarTambem) gravar(atual);
    if (document.body) trocarPecas();
    marcarCards();
  }

  aplicar(atual, false);

  /* ================= Painel "Appearance" (aba Board) ================= */

  const NS = "http://www.w3.org/2000/svg";
  function el(tag, cls, txt) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (txt != null) n.textContent = txt;
    return n;
  }

  /* Posição inicial reduzida: 8ª, 7ª, 2ª e 1ª fileiras. */
  const FILEIRAS = ["rnbqkbnr", "pppppppp", "PPPPPPPP", "RNBQKBNR"];
  function miniatura(pasta) {
    const g = el("span", "ap-mini");
    g.setAttribute("aria-hidden", "true");
    FILEIRAS.forEach((linha, r) => {
      const fileira = r < 2 ? r : r + 4;           /* 0,1 e 6,7 no tabuleiro real */
      linha.split("").forEach((ch, f) => {
        const c = el("i", (fileira + f) % 2 ? "d" : "l");
        const img = document.createElement("img");
        const cor = ch === ch.toUpperCase() ? "w" : "b";
        img.src = BASE + (pasta == null ? setDe(atual.pecas).pasta : pasta) + cor + ch.toUpperCase() + ".svg";
        img.alt = "";
        img.draggable = false;
        img.loading = "lazy";
        c.appendChild(img);
        g.appendChild(c);
      });
    });
    return g;
  }

  function engrenagem() {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("width", "16");
    s.setAttribute("height", "16");
    s.setAttribute("aria-hidden", "true");
    s.setAttribute("focusable", "false");
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", "M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Zm8.4 4.6-.1-1.1 2-1.6-2-3.4-2.4 1a8 8 0 0 0-1.9-1.1L15.6 4h-4l-.4 2.9a8 8 0 0 0-1.9 1.1l-2.4-1-2 3.4 2 1.6a8 8 0 0 0 0 2.2l-2 1.6 2 3.4 2.4-1c.6.5 1.2.8 1.9 1.1l.4 2.7h4l.4-2.7c.7-.3 1.3-.6 1.9-1.1l2.4 1 2-3.4-2-1.6.1-1.1Z");
    p.setAttribute("fill", "none");
    p.setAttribute("stroke", "currentColor");
    p.setAttribute("stroke-width", "1.6");
    p.setAttribute("stroke-linejoin", "round");
    s.appendChild(p);
    return s;
  }

  function marcarCards() {
    if (!painel) return;
    painel.querySelectorAll("[data-ap-set]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.apSet === atual.pecas)));
    painel.querySelectorAll("[data-ap-tema]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.apTema === atual.tabuleiro)));
    painel.querySelectorAll("[data-ap-setas]").forEach(b => {
      const sim = b.dataset.apSetas === atual.setas;
      b.setAttribute("aria-checked", String(sim));
      b.tabIndex = sim ? 0 : -1;
    });
    if (credito) {
      const s = setDe(atual.pecas);
      credito.textContent = `Pieces: ${s.nome} by ${s.autor} (${s.lic}).`;
    }
  }

  function secao(titulo, itens) {
    const sec = el("section", "ap-sec");
    const h = el("h3", "ap-h", titulo);
    h.id = "ap-h-" + titulo.toLowerCase().replace(/[^a-z0-9]+/g, "-");
    const grade = el("div", "ap-grade");
    grade.setAttribute("role", "group");
    grade.setAttribute("aria-labelledby", h.id);
    itens.forEach(n => grade.appendChild(n));
    sec.append(h, grade);
    return sec;
  }

  function montarPainel() {
    const view = document.getElementById("view-tabuleiro");
    const h2 = view ? view.querySelector(".box > h2") : null;
    if (!h2 || document.getElementById("ap-painel")) return;
    const box = h2.parentElement;
    box.classList.add("ap-host");

    botao = el("button", "ap-btn");
    botao.type = "button";
    botao.setAttribute("aria-expanded", "false");
    botao.setAttribute("aria-controls", "ap-painel");
    botao.append(engrenagem(), el("span", "", "Appearance"));
    h2.appendChild(botao);

    painel = el("section", "ap-painel");
    painel.id = "ap-painel";
    painel.setAttribute("role", "dialog");
    painel.setAttribute("aria-label", "Board appearance");
    painel.hidden = true;
    painel.tabIndex = -1;

    const topo = el("div", "ap-topo");
    const titulo = el("strong", "ap-titulo", "Appearance");
    const restaurar = el("button", "ap-reset", "Restore default");
    restaurar.type = "button";
    const fechar = el("button", "ap-fechar", "×");
    fechar.type = "button";
    fechar.setAttribute("aria-label", "Close appearance panel");
    topo.append(titulo, restaurar, fechar);

    const cardsSet = SETS.map(s => {
      const b = el("button", "ap-card");
      b.type = "button";
      b.dataset.apSet = s.id;
      b.title = `${s.nome} · ${s.autor} · ${s.lic}`;
      b.append(miniatura(s.pasta), el("span", "ap-nome", s.nome));
      return b;
    });
    const cardsTema = TEMAS.map(t => {
      const b = el("button", "ap-card");
      b.type = "button";
      b.dataset.apTema = t.id;
      b.title = t.nome;
      const m = miniatura(null);
      m.setAttribute("data-tema", t.id);
      b.append(m, el("span", "ap-nome", t.id === "sumula" ? "Súmula (default)" : t.nome));
      return b;
    });

    /* Grupo "Arrow colors": radiogroup (uma escolha só), setas do teclado trocam. */
    const opsSetas = PALETAS.map(p => {
      const b = el("button", "ap-op");
      b.type = "button";
      b.dataset.apSetas = p.id;
      b.setAttribute("role", "radio");
      const sw = el("span", "sw");
      sw.setAttribute("aria-hidden", "true");
      p.c.forEach(cor => { const i = el("i"); i.style.background = cor; sw.appendChild(i); });
      b.append(sw, el("span", "", p.nome), el("small", "", p.desc));
      return b;
    });
    const secSetas = secao("Arrow colors", opsSetas);
    const grupoSetas = secSetas.querySelector(".ap-grade");
    grupoSetas.className = "ap-setas";
    grupoSetas.setAttribute("role", "radiogroup");
    grupoSetas.addEventListener("keydown", ev => {
      const passo = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[ev.key];
      if (!passo) return;
      ev.preventDefault();
      const i = PALETAS.findIndex(p => p.id === atual.setas);
      const prox = PALETAS[(i + passo + PALETAS.length) % PALETAS.length];
      aplicar(Object.assign({}, atual, {setas: prox.id}), true);
      const alvo = grupoSetas.querySelector(`[data-ap-setas="${prox.id}"]`);
      if (alvo) alvo.focus();
    });

    credito = el("p", "ap-credito");
    painel.append(topo, secao("Pieces", cardsSet), secao("Board", cardsTema), secSetas, credito);
    h2.insertAdjacentElement("afterend", painel);
    marcarCards();

    painel.addEventListener("click", ev => {
      const pa = ev.target.closest("[data-ap-setas]");
      if (pa) { aplicar(Object.assign({}, atual, {setas: pa.dataset.apSetas}), true); return; }
      const s = ev.target.closest("[data-ap-set]");
      if (s) { aplicar(Object.assign({}, atual, {pecas: s.dataset.apSet}), true); return; }
      const t = ev.target.closest("[data-ap-tema]");
      if (t) aplicar(Object.assign({}, atual, {tabuleiro: t.dataset.apTema}), true);
    });
    restaurar.addEventListener("click", () => aplicar(PADRAO, true));
    fechar.addEventListener("click", () => abrir(false));
    botao.addEventListener("click", () => abrir(painel.hidden));
    document.addEventListener("keydown", ev => {
      if (ev.key === "Escape" && painel && !painel.hidden) { abrir(false); botao.focus(); }
    });
    document.addEventListener("pointerdown", ev => {
      if (!painel || painel.hidden) return;
      if (painel.contains(ev.target) || botao.contains(ev.target)) return;
      abrir(false);
    });
  }

  function abrir(sim) {
    if (!painel) return;
    painel.hidden = !sim;
    botao.setAttribute("aria-expanded", String(!!sim));
    botao.classList.toggle("on", !!sim);
    if (sim) painel.focus({preventScroll: true});
  }

  /* ================= Filtro global escondido na aba Board ================= */

  function sincronizarFiltro() {
    const f = document.getElementById("global-filters");
    const v = document.getElementById("view-tabuleiro");
    if (!f || !v) return;
    const naBoard = !v.hidden;
    f.classList.toggle("gf-oculto", naBoard);
    if (!naBoard && painel && !painel.hidden) abrir(false);
  }

  /* ================= Painel de análise: calculando | pronto | erro ================= */

  function classificar(eng) {
    if (eng.querySelector(".eng-line")) return "pronto";
    if (eng.querySelector(".tb-aviso")) return "erro";
    const t = (eng.textContent || "").trim().toLowerCase();
    if (t.indexOf("game over") === 0) return "pronto";
    return "calculando";
  }

  function pintarEstado(eng, estado) {
    if (!eng) return;
    const e = estado || classificar(eng);
    if (eng.dataset.estado !== e) eng.dataset.estado = e;
    eng.setAttribute("aria-busy", String(e === "calculando"));
    if (e === "calculando" && !eng.querySelector(".eng-skel")) {
      const sk = el("div", "eng-skel");
      sk.setAttribute("aria-hidden", "true");
      for (let i = 0; i < 3; i++) {
        const linha = el("span", "eng-skel-l");
        linha.append(el("i", "a"), el("i", "b"), el("i", "c"));
        sk.appendChild(linha);
      }
      eng.appendChild(sk);
    }
    if (e === "erro" && !eng.querySelector(".eng-retry")) {
      const raiz = eng.closest(".tb") || eng.parentElement;
      const sel = raiz ? raiz.querySelector(".sel-prof") : null;
      if (sel) {
        const b = el("button", "eng-retry", "Try again");
        b.type = "button";
        /* Reaproveita o fluxo existente: o change do seletor de profundidade pede a análise de novo. */
        b.addEventListener("click", () => sel.dispatchEvent(new Event("change", {bubbles: true})));
        eng.appendChild(b);
      }
    }
  }

  const vigiados = new WeakSet();
  function vigiar(eng) {
    if (!eng || vigiados.has(eng)) return;
    vigiados.add(eng);
    new MutationObserver(() => pintarEstado(eng)).observe(eng, {childList: true});
    pintarEstado(eng);
  }

  document.addEventListener("tb:posicao", ev => {
    const c = ev.target && ev.target.querySelector ? ev.target : null;
    if (c) c.querySelectorAll(".tb-eng").forEach(vigiar);
  });

  /* ================= Início ================= */

  function iniciar() {
    trocarPecas();
    montarPainel();
    sincronizarFiltro();
    const v = document.getElementById("view-tabuleiro");
    if (v) new MutationObserver(sincronizarFiltro).observe(v, {attributes: true, attributeFilter: ["hidden"]});
    document.querySelectorAll(".tb-eng").forEach(vigiar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();

  /* Outra aba trocou a aparência. */
  window.addEventListener("storage", ev => { if (ev.key === CHAVE) aplicar(ler(), false); });

  /* API para a lógica (Eve): estado do painel de análise e config atual. */
  window.chessAparencia = {
    config: () => Object.assign({}, atual),
    aplicar: cfg => aplicar(Object.assign({}, atual, cfg || {}), true),
    sets: SETS.map(s => Object.assign({}, s)),
    temas: TEMAS.map(t => t.id),
    paletasSetas: PALETAS.map(p => p.id),
    /* statusAnalise(elementoDoTabuleiroOuTbEng, "calculando" | "pronto" | "erro") */
    statusAnalise(alvo, estado) {
      const eng = alvo && alvo.classList && alvo.classList.contains("tb-eng") ? alvo
        : alvo && alvo.querySelector ? alvo.querySelector(".tb-eng") : null;
      if (eng) { vigiar(eng); pintarEstado(eng, estado); }
    }
  };
})();
