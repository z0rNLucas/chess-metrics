/* Batch 5 (visual): Puzzles em dois modos bem distintos.
   Normal: calmo, verde-floresta + dourado, 3 vidas, sem relógio, resumo no fim.
   Rush: urgente, vermelho-escuro + âmbar, relógio grande com barra que encolhe,
   contador de acertos grande, piscada curta na barra quando erra.
   A lógica é da Eve (desafio*, rush*): aqui só se lê o estado e se pinta.
   Contrato: window.chessPuzzleVisual.resultado(modo, {vidas, acertos, erros, tempoRestante, fim})
   ou o evento "puzzle:resultado" com detail {modo, ...}. Sem isso, os números saem
   do estado atual (desafio.lista / rush) em modo somente leitura. */
(function () {
  "use strict";

  const VIDAS = 3;
  const NS = "http://www.w3.org/2000/svg";
  const $ = id => document.getElementById(id);

  function el(tag, cls, txt) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (txt != null) n.textContent = txt;
    return n;
  }
  function icone(d, cls, cheio) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    s.setAttribute("focusable", "false");
    if (cls) s.setAttribute("class", cls);
    [].concat(d).forEach(dd => {
      const p = document.createElementNS(NS, "path");
      p.setAttribute("d", dd);
      p.setAttribute("fill", cheio ? "currentColor" : "none");
      p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "1.8");
      p.setAttribute("stroke-linejoin", "round");
      p.setAttribute("stroke-linecap", "round");
      s.appendChild(p);
    });
    return s;
  }
  const CORACAO = "M12 20.5s-7.6-4.7-9.4-9.3C1.2 7.7 3.4 4.8 6.7 4.8c2 0 3.5 1.1 5.3 3 1.8-1.9 3.3-3 5.3-3 3.3 0 5.5 2.9 4.1 6.4-1.8 4.6-9.4 9.3-9.4 9.3Z";
  const ALVO = ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z", "M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9Z", "M12 11.2a.8.8 0 1 0 0 1.6.8.8 0 0 0 0-1.6Z"];
  const RAIO = "M13.5 2 4.5 13.5h6.5L9.8 22l9.7-12.3h-6.6L13.5 2Z";

  /* ---------- Resultado vindo da Eve (contrato) ---------- */
  const real = {normal: null, rush: null};
  function receber(modo, r) {
    if (modo !== "normal" && modo !== "rush") return;
    real[modo] = r && typeof r === "object" ? Object.assign({}, r) : null;
    agendar();
  }
  window.chessPuzzleVisual = {resultado: receber};
  document.addEventListener("puzzle:resultado", ev => {
    const d = ev.detail || {};
    receber(d.modo, d);
  });

  /* ---------- Leitura do estado atual (somente leitura) ---------- */
  const base = {acertos: 0, erros: 0};
  function lerNormal() {
    if (real.normal) {
      const r = real.normal;
      return {vidas: num(r.vidas, VIDAS), acertos: num(r.acertos, 0), erros: num(r.erros, 0), fim: !!r.fim};
    }
    /* `desafio` é const global do script principal. */
    const d = typeof desafio !== "undefined" ? desafio : null;
    const lista = d && Array.isArray(d.lista) ? d.lista : [];
    const acertos = lista.filter(it => it.estado === "certo").length - base.acertos;
    const erros = lista.filter(it => it.estado === "errado").length - base.erros;
    const vidas = Math.max(0, VIDAS - erros);
    return {vidas, acertos: Math.max(0, acertos), erros: Math.max(0, erros), fim: vidas === 0};
  }
  function lerRush() {
    const r = typeof rush !== "undefined" ? rush : null;
    const sel = $("rush-dur");
    const dur = r && r.dur ? r.dur : Number(sel && sel.value) || 3;
    const total = (!r || !r.ativo) && sel ? Number(sel.value) * 60 : dur * 60;
    let o = r ? {restante: r.restante, acertos: r.acertos, erros: r.erros, ativo: r.ativo}
      : {restante: total, acertos: 0, erros: 0, ativo: false};
    if (real.rush) {
      const x = real.rush;
      o = {restante: num(x.tempoRestante, o.restante), acertos: num(x.acertos, o.acertos),
        erros: num(x.erros, o.erros), ativo: !x.fim && o.ativo, vidas: x.vidas};
    }
    o.total = total || 180;
    o.vidas = Number.isFinite(o.vidas) ? o.vidas : Math.max(0, VIDAS - (o.erros || 0));
    return o;
  }
  const num = (v, p) => (Number.isFinite(Number(v)) ? Number(v) : p);

  /* ---------- Montagem ---------- */
  let ui = null;

  function vidasEl(cls) {
    const w = el("span", "pz-vidas " + (cls || ""));
    w.setAttribute("role", "img");
    for (let i = 0; i < VIDAS; i++) {
      const v = el("span", "pz-vida");
      v.append(icone(CORACAO, "pz-v-cheia", true), icone(CORACAO, "pz-v-vazia", false));
      w.appendChild(v);
    }
    return w;
  }
  function pintarVidas(w, vivas) {
    if (!w) return;
    const n = Math.max(0, Math.min(VIDAS, vivas));
    [...w.children].forEach((v, i) => v.classList.toggle("perdida", i >= n));
    const t = `${n} ${n === 1 ? "life" : "lives"} left`;
    if (w.getAttribute("aria-label") !== t) w.setAttribute("aria-label", t);
  }
  function setTxt(n, t) { if (n && n.textContent !== String(t)) n.textContent = String(t); }

  function card(modo, titulo, desc, icon) {
    const b = el("button", "pz-card pz-card-" + modo);
    b.type = "button";
    b.dataset.pz = modo;
    b.setAttribute("aria-pressed", "false");
    const ic = el("span", "pz-card-ic");
    ic.appendChild(icon);
    const txt = el("span", "pz-card-txt");
    txt.append(el("span", "pz-card-t", titulo), el("span", "pz-card-d", desc));
    b.append(ic, txt);
    return b;
  }

  function montar() {
    const view = $("view-desafios");
    const normal = $("desafio-normal");
    const painelRush = $("rush-painel");
    if (!view || !normal || !painelRush || view.classList.contains("pz-on")) return;
    const box = view.querySelector(".box");
    const h2 = box ? box.querySelector(":scope > h2") : null;
    if (!h2) return;
    view.classList.add("pz-on");

    /* Cards de modo */
    const modos = el("div", "pz-modos");
    modos.setAttribute("role", "group");
    modos.setAttribute("aria-label", "Puzzle mode");
    const cN = card("normal", "Normal", "Solve at your own pace: three lives, no clock.", icone(ALVO, "", false));
    const cR = card("rush", "Rush", "Race the clock and solve as many puzzles as you can.", icone(RAIO, "", true));
    const recorde = $("rush-recorde");
    if (recorde) { recorde.classList.add("pz-card-x"); cR.querySelector(".pz-card-txt").appendChild(recorde); }
    const xN = el("span", "pz-card-x", "3 lives · hints allowed");
    cN.querySelector(".pz-card-txt").appendChild(xN);
    modos.append(cN, cR);
    h2.insertAdjacentElement("afterend", modos);

    /* HUD do Normal: vidas e placar, sem relógio */
    const hudN = el("div", "pz-hud pz-hud-n");
    const vN = vidasEl();
    const stN = el("span", "pz-stats");
    const okN = el("b", "", "0"), errN = el("b", "", "0");
    stN.append(el("span", "pz-st-l", "Solved "), okN, el("span", "pz-sep", " · "), el("span", "pz-st-l", "Mistakes "), errN);
    hudN.append(el("span", "pz-tag", "Normal"), vN, stN);
    normal.insertBefore(hudN, normal.firstChild);

    /* Resumo do Normal */
    const resN = el("section", "pz-resumo pz-resumo-n");
    resN.hidden = true;
    resN.setAttribute("role", "status");
    resN.setAttribute("aria-label", "Session summary");
    const rTit = el("h4", "", "Session over");
    const grade = el("div", "pz-res-grade");
    const rOk = el("b", "", "0"), rErr = el("b", "", "0"), rVid = el("b", "", "0");
    [[rOk, "solved"], [rErr, "mistakes"], [rVid, "lives left"]].forEach(([b, t]) => {
      const c = el("span", "pz-res-c");
      c.append(b, el("small", "", t));
      grade.appendChild(c);
    });
    const deNovo = el("button", "pz-res-btn", "Play again");
    deNovo.type = "button";
    resN.append(rTit, grade, deNovo);
    const arena = normal.querySelector(".dz-arena");
    if (arena) { arena.classList.add("pz-arena"); arena.appendChild(resN); }

    /* HUD do Rush: relógio grande, barra que encolhe, acertos grandes no canto */
    const hudR = painelRush.querySelector(".rush-hud");
    const barra = el("span", "pz-tempo-barra");
    barra.setAttribute("aria-hidden", "true");
    const barraI = el("i");
    barra.appendChild(barraI);
    const ac = el("span", "pz-acertos");
    const acN = el("b", "", "0");
    ac.append(acN, el("small", "", "solved"));
    const vR = vidasEl("pz-vidas-r");
    if (hudR) {
      hudR.append(ac, barra, vR);
      const vOrig = $("rush-vidas");
      if (vOrig) vOrig.classList.add("pz-sr");
    }

    ui = {view, normal, painelRush, cN, cR, okN, errN, vN, resN, rOk, rErr, rVid, deNovo, barra, barraI, acN, vR,
      ultErros: 0, resAberto: false};

    modos.addEventListener("click", ev => {
      const b = ev.target.closest("[data-pz]");
      if (!b) return;
      trocar(b.dataset.pz);
    });
    deNovo.addEventListener("click", () => {
      if (typeof window.puzzleReiniciar === "function") { window.puzzleReiniciar("normal"); }
      else {
        /* Sem reinício da Eve: zera só a contagem desta camada e pede o próximo puzzle. */
        const d = typeof desafio !== "undefined" ? desafio : null;
        const lista = d && Array.isArray(d.lista) ? d.lista : [];
        base.acertos = lista.filter(it => it.estado === "certo").length;
        base.erros = lista.filter(it => it.estado === "errado").length;
        real.normal = null;
        const prox = $("desafio-novo");
        if (prox) prox.click();
      }
      agendar();
    });

    new MutationObserver(agendar).observe(view, {subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ["hidden", "class", "disabled"]});
    render();
  }

  function modoAtual() {
    return ui && !ui.painelRush.hidden ? "rush" : "normal";
  }

  function trocar(modo) {
    if (!ui || modo === modoAtual()) return;
    const btn = modo === "rush" ? $("rush-abrir") : $("rush-fechar");
    if (btn) btn.click();      /* fluxo existente: abre/fecha a corrida e mostra o outro modo */
    render();
    const alvo = modo === "rush" ? $("rush-start") : $("desafio-novo");
    if (alvo && !alvo.disabled) alvo.focus({preventScroll: true});
  }

  /* ---------- Pintura ---------- */
  let pendente = 0;
  function agendar() {
    if (pendente) return;
    pendente = requestAnimationFrame(() => { pendente = 0; render(); });
  }

  function render() {
    if (!ui) return;
    const modo = modoAtual();
    if (ui.view.dataset.pzModo !== modo) ui.view.dataset.pzModo = modo;
    ui.cN.setAttribute("aria-pressed", String(modo === "normal"));
    ui.cR.setAttribute("aria-pressed", String(modo === "rush"));

    /* Normal */
    const n = lerNormal();
    pintarVidas(ui.vN, n.vidas);
    setTxt(ui.okN, n.acertos);
    setTxt(ui.errN, n.erros);
    setTxt(ui.rOk, n.acertos);
    setTxt(ui.rErr, n.erros);
    setTxt(ui.rVid, n.vidas);
    const mostrar = modo === "normal" && n.fim;
    if (ui.resN.hidden === mostrar) ui.resN.hidden = !mostrar;
    if (mostrar && !ui.resAberto) ui.deNovo.focus({preventScroll: true});
    ui.resAberto = mostrar;
    /* "Next puzzle" ganha destaque quando o puzzle atual foi resolvido. */
    const d = typeof desafio !== "undefined" ? desafio : null;
    const it = d && d.lista ? d.lista[d.vendo] : null;
    const prox = $("desafio-novo");
    if (prox) prox.classList.toggle("pz-pronto", !!(it && it.estado === "certo" && d.vendo === d.pos));

    /* Rush */
    const r = lerRush();
    setTxt(ui.acN, r.acertos || 0);
    pintarVidas(ui.vR, r.vidas);
    const frac = Math.max(0, Math.min(1, (r.restante || 0) / r.total));
    const w = (frac * 100).toFixed(2) + "%";
    if (ui.barraI.style.width !== w) ui.barraI.style.width = w;
    ui.barra.classList.toggle("urgente", !!r.ativo && r.restante <= 10);
    ui.painelRush.classList.toggle("pz-correndo", !!r.ativo);
    if ((r.erros || 0) > ui.ultErros && r.ativo) piscar();
    ui.ultErros = r.erros || 0;
  }

  /* Piscada curta na barra de tempo: só visual, não segura nada. */
  let tPisca = 0;
  function piscar() {
    const b = ui.barra;
    b.classList.remove("pisca");
    void b.offsetWidth;
    b.classList.add("pisca");
    clearTimeout(tPisca);
    tPisca = setTimeout(() => b.classList.remove("pisca"), 420);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", montar);
  else montar();
})();
