(() => {
  const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const read=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};
  const user=()=>document.querySelector("#user")?.value.trim().toLowerCase()||"";
  const params=(offset=0)=>{const days=Number(document.querySelector("#period .on")?.dataset.d||30);const p=new URLSearchParams({user:user(),days:String(days),time_class:document.querySelector("#tc")?.value||"all",offset_days:String(offset)});const op=document.querySelector("#opponent")?.value;if(op)p.set("opponent",op);return {p,days}};
  async function data(offset=0){const {p}=params(offset);const r=await fetch("/api/data?"+p);const j=await r.json();if(!r.ok)throw Error(j.error||"Falha ao carregar dados");return j}
  const pct=(n,d)=>d?Math.round(100*n/d):0, duration=n=>n===1?"1 partida":""+n+" partidas";
  const gamesOf=j=>j?.games||[];
  function streak(g){let n=0,last=g.at(-1)?.result;for(let i=g.length-1;i>=0&&g[i].result===last;i--)n++;return last?{n,last}:null}
  function render(j,prev){
    const body=document.querySelector("#feature-body"),g=gamesOf(j),s=j.summary,ps=prev.summary;
    if (!body) return;
    const st=streak(g),ratings=g.map(x=>x.rating).filter(Number.isFinite),peak=ratings.length?Math.max(...ratings):null,last=ratings.at(-1),prior=ratings.length>1?ratings.at(-2):null;
    const days=new Set(g.map(x=>new Date(x.date*1000).toISOString().slice(0,10))).size;
    const week=g.filter(x=>Date.now()/1000-x.date<7*86400);
    const gains=ps?.games? s.wr-ps.wr:null;
    const loss=s.losses_by_code?.[0],opponent=document.querySelector("#opponent")?.value;
    const rivals=read("chess-rivals",[]), best=(j.openings||[]).filter(x=>x.n>=3).sort((a,b)=>b.wr-a.wr)[0];
    const daily={};g.forEach(x=>{const d=new Date(x.date*1000).toLocaleDateString("pt-BR",{weekday:"long"});daily[d]??={n:0,w:0};daily[d].n++;if(x.result==="win")daily[d].w++});
    const bestDay=Object.entries(daily).filter(([,x])=>x.n>=2).sort((a,b)=>pct(b[1].w,b[1].n)-pct(a[1].w,a[1].n))[0];
    const delta=prior==null||last==null?"—":(last-prior>0?"+":"")+(last-prior);
    const stat=(title,big,copy)=>'<article class="feature-card"><h3>'+title+'</h3><strong class="big">'+esc(big)+'</strong><p>'+copy+'</p></article>';
    const todo=loss?`Você mais perdeu por <b>${esc(loss.label.toLowerCase())}</b>. Faça 10 exercícios de tática e revise se houve pressa ou distração.`:"Sem derrotas neste recorte: escolha uma partida e revise um momento crítico.";
    const prevCopy=ps?.games?`${gains>0?"+":""}${gains} p.p. na taxa de vitórias · ${duration(ps.games)} no período anterior`:"Carregue mais partidas para comparar períodos.";
    body.innerHTML='<div class="feature-grid">'+
      stat("Período anterior",prevCopy,"Comparação do mesmo intervalo imediatamente anterior.")+
      stat("Rating recente",last??"—",`Pico do recorte: ${peak??"—"} · variação entre partidas: ${delta}`)+
      stat("Ritmo de jogo",duration(g.length),`${days} dias ativos · ${duration(week.length)} nesta semana`)+
      stat("Sequência atual",st?`${st.n} ${st.last==="win"?"vitórias":st.last==="loss"?"derrotas":"empates"}`:"—",bestDay?`Dia mais forte (2+ jogos): ${esc(bestDay[0])} · ${pct(bestDay[1].w,bestDay[1].n)}% vitórias`:"Jogue algumas partidas para ver seus padrões por dia.")+
      stat("Abertura em destaque",best?.name||"Mais partidas",best?`${best.wr}% de vitórias em ${best.n} partidas.`:"Compare aberturas depois de acumular 3 partidas.")+
      stat("Plano de treino",loss?.label||"Revisão",todo)+ '</div>'+
      '<div class="feature-columns"><section class="feature-section"><h2>Metas pessoais</h2><p class="hint">Guardadas neste navegador.</p><div class="feature-form"><label>Partidas no período <input id="goal-games" type="number" min="1" value="'+esc(read("chess-goal-games",30))+'"></label><label>Rating alvo <input id="goal-rating" type="number" min="1" value="'+esc(read("chess-goal-rating",1600))+'"></label></div><div id="goal-progress"></div></section>'+
      '<section class="feature-section"><h2>Conquistas</h2><ul>'+achievements(g,s,peak,st,days).map(x=>'<li>'+x+'</li>').join("")+'</ul></section></div>'+
      '<section class="feature-section"><h2>Rivais e aberturas</h2><p class="hint">'+(opponent?`Contra <b>${esc(opponent)}</b>: ${s.games} partidas, ${s.wr}% de vitórias.`:"O filtro de oponente do painel também detalha o confronto aqui.")+'</p><p class="hint">'+(best?`Seu melhor aproveitamento (mín. 3 jogos): ${esc(best.name)} · ${best.wr}%`:"Amostra de aberturas pequena; sincronize mais partidas.")+'</p><p class="hint">Oponentes mais frequentes: '+(rivals.length?rivals.slice(0,5).map(x=>esc(x.name)+" ("+x.games+")").join(" · "):"nenhum listado")+'</p></section>'+
      '<section class="feature-section"><h2>Diário de revisão</h2><p class="hint">Registre uma partida e o aprendizado principal.</p><form id="review-form" class="feature-form"><textarea id="review-text" maxlength="500" placeholder="Ex.: 1.d4 — perdi o roque; revisar segurança do rei"></textarea><button>Salvar nota</button></form><ul id="review-list" class="note-list"></ul></section>'+
      '<section class="feature-section"><h2>Conteúdos para explorar</h2>'+(window.chessContentHtml||'')+'</section>';
    const gg=document.querySelector("#goal-games"),gr=document.querySelector("#goal-rating");
    if (gg && gr) {
      const goal=()=>{const n=Math.max(1,+gg.value||1),r=Math.max(1,+gr.value||1);localStorage.setItem("chess-goal-games",n);localStorage.setItem("chess-goal-rating",r);const gp=document.querySelector("#goal-progress");if(gp)gp.innerHTML=`<p class="hint">${g.length}/${n} partidas · ${last??0}/${r} rating</p><div class="progress"><span style="width:${Math.min(100,Math.round(g.length/n*100))}%"></span></div><p class="hint">Progresso da meta de rating</p><div class="progress"><span style="width:${Math.min(100,Math.round((last||0)/r*100))}%"></span></div>`};gg.oninput=gr.oninput=goal;goal();
    }
    const key="chess-reviews-"+user(),list=document.querySelector("#review-list"),notes=read(key,[]);
    if (list) {
      list.innerHTML=notes.length?notes.map((x,i)=>`<li><span>${esc(x.text)}<small>${esc(x.date)}</small></span><button type="button" data-del="${i}" aria-label="Apagar nota">Apagar</button></li>`).join(""):'<li class="hint">Nenhuma nota ainda.</li>';
      const form=document.querySelector("#review-form");
      if(form)form.onsubmit=e=>{e.preventDefault();const text=document.querySelector("#review-text").value.trim();if(!text)return;const a=read(key,[]);a.unshift({text,date:new Date().toLocaleDateString("pt-BR")});localStorage.setItem(key,JSON.stringify(a.slice(0,30)));render(j,prev)};
      list.onclick=e=>{const b=e.target.closest("[data-del]");if(!b)return;const a=read(key,[]);a.splice(+b.dataset.del,1);localStorage.setItem(key,JSON.stringify(a));render(j,prev)};
    }
  }
  function achievements(g,s,peak,st,days){const a=[];if(s.wins>=1)a.push("♙ Primeira vitória registrada");if(days>=5)a.push("♖ Presença constante: 5 dias ativos");if(peak>=1800)a.push("♕ Rating acima de 1800");if(st?.last==="win"&&st.n>=3)a.push("♘ Sequência de 3 vitórias");if(s.games>=100)a.push("♗ Centurião: 100 partidas analisadas");return a.length?a:["♙ Sua próxima conquista começa com uma partida registrada."]}
  let timer;async function refresh(){const status=document.querySelector("#feature-status");if(!status)return;if(!user()){status.textContent="Informe seu usuário para liberar a análise personalizada.";const fb=document.querySelector("#feature-body");if(fb)fb.innerHTML=window.chessContentHtml||'';return;}status.textContent="Atualizando amostragem…";try{const {days}=params();const [now,prev]=await Promise.all([data(),days?data(days):Promise.resolve({games:[],summary:{games:0}})]);const rivals=await fetch("/api/opponents?user="+encodeURIComponent(user())).then(r=>r.ok?r.json():{opponents:[]}).catch(()=>({opponents:[]}));localStorage.setItem("chess-rivals",JSON.stringify(rivals.opponents||[]));render(now,prev);status.textContent=`Análise baseada em ${now.games.length} partidas no recorte selecionado.`}catch(e){status.textContent=e.message}}
  const schedule=()=>{clearTimeout(timer);timer=setTimeout(refresh,300)};
  document.querySelector("#user")?.addEventListener("change",schedule);document.querySelector("#tc")?.addEventListener("change",schedule);document.querySelector("#opponent")?.addEventListener("change",schedule);document.querySelector("#period")?.addEventListener("click",schedule);window.addEventListener("chess:data",schedule);refresh();
})();
