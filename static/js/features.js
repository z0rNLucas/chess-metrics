(() => {
  const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const read=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};
  const user=()=>document.querySelector("#user")?.value.trim().toLowerCase()||"";
  const params=(offset=0)=>{const days=Number(document.querySelector("#period .on")?.dataset.d||30);const p=new URLSearchParams({user:user(),days:String(days),time_class:document.querySelector("#tc")?.value||"all",offset_days:String(offset)});const op=document.querySelector("#opponent")?.value;if(op)p.set("opponent",op);return {p,days}};
  async function data(offset=0){const {p}=params(offset);const r=await fetch("/api/data?"+p);const j=await r.json();if(!r.ok)throw Error(j.error||"Failed to load data");return j}
  const pct=(n,d)=>d?Math.round(100*n/d):0, duration=n=>n===1?"1 game":""+n+" games";
  const gamesOf=j=>j?.games||[];
  function streak(g){let n=0,last=g.at(-1)?.result;for(let i=g.length-1;i>=0&&g[i].result===last;i--)n++;return last?{n,last}:null}
  function render(j,prev){
    const body=document.querySelector("#feature-body"),g=gamesOf(j),s=j.summary,ps=prev.summary;
    if (!body) return;
    const st=streak(g),ratings=g.map(x=>x.rating).filter(Number.isFinite),peak=ratings.length?Math.max(...ratings):null,last=ratings.at(-1),prior=ratings.length>1?ratings.at(-2):null;
    const days=new Set(g.map(x=>new Date(x.date*1000).toISOString().slice(0,10))).size;
    const week=g.filter(x=>Date.now()/1000-x.date<7*86400);
    const gains=ps?.games? s.wr-ps.wr:null;
    const loss=s.losses_by_code?.[0],lossName=loss?(window.chessLossEn?.[loss.code]||loss.label):"",opponent=document.querySelector("#opponent")?.value;
    const rivals=read("chess-rivals",[]), best=(j.openings||[]).filter(x=>x.n>=3).sort((a,b)=>b.wr-a.wr)[0];
    const daily={};g.forEach(x=>{const d=new Date(x.date*1000).toLocaleDateString("en-US",{weekday:"long"});daily[d]??={n:0,w:0};daily[d].n++;if(x.result==="win")daily[d].w++});
    const bestDay=Object.entries(daily).filter(([,x])=>x.n>=2).sort((a,b)=>pct(b[1].w,b[1].n)-pct(a[1].w,a[1].n))[0];
    const delta=prior==null||last==null?"—":(last-prior>0?"+":"")+(last-prior);
    const stat=(title,big,copy)=>'<article class="feature-card"><h3>'+title+'</h3><strong class="big">'+esc(big)+'</strong><p>'+copy+'</p></article>';
    const todo=loss?`Your most common loss type: <b>${esc(lossName.toLowerCase())}</b>. Do 10 tactics puzzles and check whether you rushed or got distracted.`:"No losses in this range: pick a game and review a critical moment.";
    const prevCopy=ps?.games?`${gains>0?"+":""}${gains} pts in win rate · ${duration(ps.games)} in the previous period`:"Load more games to compare periods.";
    body.innerHTML='<div class="feature-grid">'+
      stat("Previous period",prevCopy,"Compared with the same range right before it.")+
      stat("Recent rating",last??"—",`Peak in range: ${peak??"—"} · change between games: ${delta}`)+
      stat("Playing pace",duration(g.length),`${days} active days · ${duration(week.length)} this week`)+
      stat("Current streak",st?`${st.n} ${st.last==="win"?"wins":st.last==="loss"?"losses":"draws"}`:"—",bestDay?`Strongest day (2+ games): ${esc(bestDay[0])} · ${pct(bestDay[1].w,bestDay[1].n)}% wins`:"Play a few games to see your patterns by day.")+
      stat("Featured opening",best?.name||"More games",best?`${best.wr}% wins in ${best.n} games.`:"Compare openings once you have 3 games.")+
      stat("Training plan",lossName||"Review",todo)+ '</div>'+
      '<div class="feature-columns"><section class="feature-section"><h2>Personal goals</h2><p class="hint">Saved in this browser.</p><div class="feature-form"><label>Games in period <input id="goal-games" type="number" min="1" value="'+esc(read("chess-goal-games",30))+'"></label><label>Target rating <input id="goal-rating" type="number" min="1" value="'+esc(read("chess-goal-rating",1600))+'"></label></div><div id="goal-progress"></div></section>'+
      '<section class="feature-section"><h2>Achievements</h2><ul>'+achievements(g,s,peak,st,days).map(x=>'<li>'+x+'</li>').join("")+'</ul></section></div>'+
      '<section class="feature-section"><h2>Rivals and openings</h2><p class="hint">'+(opponent?`Against <b>${esc(opponent)}</b>: ${s.games} games, ${s.wr}% wins.`:"The dashboard opponent filter also breaks down the matchup here.")+'</p><p class="hint">'+(best?`Your best win rate (min. 3 games): ${esc(best.name)} · ${best.wr}%`:"Small openings sample; sync more games.")+'</p><p class="hint">Most frequent opponents: '+(rivals.length?rivals.slice(0,5).map(x=>esc(x.name)+" ("+x.games+")").join(" · "):"none listed")+'</p></section>'+
      '<section class="feature-section"><h2>Review journal</h2><p class="hint">Log a game and the main lesson.</p><form id="review-form" class="feature-form"><textarea id="review-text" maxlength="500" placeholder="E.g. 1.d4 — lost castling rights; review king safety"></textarea><button>Save note</button></form><ul id="review-list" class="note-list"></ul></section>'+
      '<section class="feature-section"><h2>Content to explore</h2>'+(window.chessContentHtml||'')+'</section>';
    const gg=document.querySelector("#goal-games"),gr=document.querySelector("#goal-rating");
    if (gg && gr) {
      const goal=()=>{const n=Math.max(1,+gg.value||1),r=Math.max(1,+gr.value||1);localStorage.setItem("chess-goal-games",n);localStorage.setItem("chess-goal-rating",r);const gp=document.querySelector("#goal-progress");if(gp)gp.innerHTML=`<p class="hint">${g.length}/${n} games · ${last??0}/${r} rating</p><div class="progress"><span style="width:${Math.min(100,Math.round(g.length/n*100))}%"></span></div><p class="hint">Rating goal progress</p><div class="progress"><span style="width:${Math.min(100,Math.round((last||0)/r*100))}%"></span></div>`};gg.oninput=gr.oninput=goal;goal();
    }
    const key="chess-reviews-"+user(),list=document.querySelector("#review-list"),notes=read(key,[]);
    if (list) {
      list.innerHTML=notes.length?notes.map((x,i)=>`<li><span>${esc(x.text)}<small>${esc(x.date)}</small></span><button type="button" data-del="${i}" aria-label="Delete note">Delete</button></li>`).join(""):'<li class="hint">No notes yet.</li>';
      const form=document.querySelector("#review-form");
      if(form)form.onsubmit=e=>{e.preventDefault();const text=document.querySelector("#review-text").value.trim();if(!text)return;const a=read(key,[]);a.unshift({text,date:new Date().toLocaleDateString("en-US")});localStorage.setItem(key,JSON.stringify(a.slice(0,30)));render(j,prev)};
      list.onclick=e=>{const b=e.target.closest("[data-del]");if(!b)return;const a=read(key,[]);a.splice(+b.dataset.del,1);localStorage.setItem(key,JSON.stringify(a));render(j,prev)};
    }
  }
  function achievements(g,s,peak,st,days){const a=[];if(s.wins>=1)a.push("♙ First win recorded");if(days>=5)a.push("♖ Regular: 5 active days");if(peak>=1800)a.push("♕ Rating above 1800");if(st?.last==="win"&&st.n>=3)a.push("♘ 3-game winning streak");if(s.games>=100)a.push("♗ Centurion: 100 games analyzed");return a.length?a:["♙ Your next achievement starts with a recorded game."]}
  let timer;async function refresh(){const status=document.querySelector("#feature-status");if(!status)return;if(!user()){status.textContent="Enter your username to unlock your personal analysis.";const fb=document.querySelector("#feature-body");if(fb)fb.innerHTML=window.chessContentHtml||'';return;}status.textContent="Updating sample…";try{const {days}=params();const [now,prev]=await Promise.all([data(),days?data(days):Promise.resolve({games:[],summary:{games:0}})]);const rivals=await fetch("/api/opponents?user="+encodeURIComponent(user())).then(r=>r.ok?r.json():{opponents:[]}).catch(()=>({opponents:[]}));localStorage.setItem("chess-rivals",JSON.stringify(rivals.opponents||[]));render(now,prev);status.textContent=`Analysis based on ${now.games.length} games in the selected range.`}catch(e){status.textContent=e.message}}
  const schedule=()=>{clearTimeout(timer);timer=setTimeout(refresh,300)};
  document.querySelector("#user")?.addEventListener("change",schedule);document.querySelector("#tc")?.addEventListener("change",schedule);document.querySelector("#opponent")?.addEventListener("change",schedule);document.querySelector("#period")?.addEventListener("click",schedule);window.addEventListener("chess:data",schedule);refresh();
})();
