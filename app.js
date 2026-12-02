// X Signal Desk — front end. Reads data.json; no build step.
const COLORS={macro:'var(--macro)',geopolitics:'var(--geo)',crypto:'var(--crypto)',aitech:'var(--aitech)',elon:'var(--elon)',traders:'var(--traders)'};
const SHORT={macro:'MACRO',geopolitics:'GEO',crypto:'CRYPTO',aitech:'AI',elon:'ELON',traders:'TRADERS'};
const TABN={macro:'Macro',geopolitics:'Geopolitics',crypto:'Crypto',aitech:'AI & Tech',elon:'Elon',traders:'Traders'};
const TOPIC_LABELS=[['all','ALL'],['ai','AI'],['markets','MARKETS'],['geopolitics','GEO']];
const STYLE_LABELS=[['all','ALL'],['momentum','MOMENTUM'],['technical','TECHNICAL'],['macro','MACRO'],['breadth','BREADTH'],['sentiment','SENTIMENT'],['fx','FX'],['vol','VOL'],['crypto','CRYPTO'],['news','NEWS'],['wizards','MARKET WIZARDS'],['usic','USIC'],['twkr','TW/KR']];
const sv=p=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">${p}</svg>`;
const I={
 like:sv('<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 1 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8z"/>'),
 rt:sv('<path d="m17 1 4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="m7 23-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>'),
 rep:sv('<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 8.6 8.6 0 0 1-3.8-.9L3 21l1.9-5.2A8.4 8.4 0 1 1 21 11.5z"/>'),
 bm:sv('<path d="m19 21-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>'),
 eye:sv('<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>'),
 ext:'<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>',
 chev:'<svg class="chev" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m6 9 6 6 6-6"/></svg>',
 ver:'<svg width="14" height="14" viewBox="0 0 24 24"><path fill="#38bdf8" d="M12 2l2.4 2.1 3.2-.4.9 3.1 2.8 1.6-1.2 3 1.2 3-2.8 1.6-.9 3.1-3.2-.4L12 22l-2.4-2.1-3.2.4-.9-3.1-2.8-1.6 1.2-3-1.2-3 2.8-1.6.9-3.1 3.2.4z"/><path d="m8 12 3 3 5-6" stroke="#05070a" stroke-width="2" fill="none"/></svg>'
};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>n>=1e6?(n/1e6).toFixed(1).replace(/\.0$/,'')+'M':n>=1e3?(n/1e3).toFixed(1).replace(/\.0$/,'')+'K':String(n);
const ago=iso=>{const s=(Date.now()-new Date(iso))/1e3;if(s<60)return 'just now';const m=s/60;if(m<60)return Math.floor(m)+'m ago';const h=m/60;if(h<24)return Math.floor(h)+'h ago';return Math.floor(h/24)+'d ago'};
const TZ='Asia/Taipei';
const taipei=iso=>{const d=new Date(iso);return Number.isNaN(d.getTime())?String(iso||''):d.toLocaleString('en-US',{timeZone:TZ,month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})};
const cls=v=>v==null?'na':v>=.05?'pos':v<=-.05?'neg':'neu';
const scol=v=>v==null?'var(--dim)':v>=.05?'var(--pos)':v<=-.05?'var(--neg)':'var(--neu)';
const sgn=v=>(v>0?'+':'')+v.toFixed(2);
const initials=n=>esc((n||'?').replace(/[^\p{L}\p{N} ]/gu,'').split(' ').filter(Boolean).slice(0,2).map(w=>w[0]).join('').toUpperCase()||'?');
const isMedia=p=>{const c=(p&&p.category||'').toLowerCase();return c==='media'||c==='news'||(p&&p.style||'').toLowerCase()==='news'};
function avatar(p){return p.avatar?`<img class="av" src="${esc(p.avatar)}" alt="" loading="lazy" referrerpolicy="no-referrer" data-i="${initials(p.name)}">`:`<div class="av avf">${initials(p.name)}</div>`}
document.addEventListener('error',e=>{const t=e.target;if(t.tagName==='IMG'&&t.classList.contains('av')){const d=document.createElement('div');d.className='av avf';d.textContent=t.dataset.i||'?';t.replaceWith(d)}else if(t.tagName==='IMG')t.remove()},true);
function richText(t,q){
  let h=esc(t).replace(/(^|[\s(])(\$[A-Za-z]{1,6})\b/g,'$1<span class="ct">$2</span>')
    .replace(/(^|[\s(])@(\w{1,15})/g,'$1<a class="mn" href="https://x.com/$2" target="_blank" rel="noopener">@$2</a>');
  if(q){const re=new RegExp('('+esc(q).replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+')','gi');h=h.replace(/(<[^>]*>)|([^<]+)/g,(m,tag,txt)=>tag||txt.replace(re,'<mark>$1</mark>'))}
  return h;
}
function gauge(v){
  const a=Math.PI*(1-(v+1)/2),r=30,cx=42,cy=40,x=cx+r*Math.cos(a),y=cy-r*Math.sin(a);
  return `<div class="gauge"><svg width="84" height="48" viewBox="0 0 84 48">
   <defs><linearGradient id="gg" x1="0" x2="1"><stop offset="0" stop-color="#ef4444"/><stop offset=".5" stop-color="#eab308"/><stop offset="1" stop-color="#22c55e"/></linearGradient></defs>
   <path d="M8 40a34 34 0 0 1 68 0" fill="none" stroke="#1e2631" stroke-width="7" stroke-linecap="round"/>
   <path d="M8 40a34 34 0 0 1 68 0" fill="none" stroke="url(#gg)" stroke-width="7" stroke-linecap="round" opacity=".9"/>
   <line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="#e6edf3" stroke-width="2.4" stroke-linecap="round"/>
   <circle cx="${cx}" cy="${cy}" r="3.6" fill="#e6edf3"/></svg><div class="gv" style="color:${scol(v)}">${sgn(v)}</div></div>`;
}
let D,state={tab:'all',q:'',sent:'all',sort:'eng',topic:'all',style:'all'};(()=>{const p=new URLSearchParams(location.search);if(p.get('tab'))state.tab=p.get('tab');if(p.get('style'))state.style=p.get('style');})();const expanded=new Set();
function setTopic(t){state.topic=t;syncTopicBar();render()}
function setStyle(t){state.style=t;syncTopicBar();render()}
function syncTopicBar(){
  const el=document.getElementById('topics');
  if(el){el.hidden=state.tab!=='elon';[...el.children].forEach(b=>b.classList.toggle('on',b.dataset.topic===state.topic));}
  const st=document.getElementById('styles');
  if(st){st.hidden=state.tab!=='traders';[...st.children].forEach(b=>b.classList.toggle('on',b.dataset.style===state.style));}
}
function card(p,q,top){
  const long=p.text.length>330,open=expanded.has(p.id),hot=p.engagement>=top*0.6;
  return `<article class="card" style="--sc:${scol(p.sentiment)}">
   <div class="ph"><a href="https://x.com/${esc(p.author)}" target="_blank" rel="noopener">${avatar(p)}</a>
     <div class="who"><a class="nm" href="https://x.com/${esc(p.author)}" target="_blank" rel="noopener">${esc(p.name)}${p.verified?I.ver:''}</a>
       <div class="hd">@${esc(p.author)} · <span title="${esc(new Date(p.created_at).toLocaleString())}">${ago(p.created_at)}</span>${hot?'<span class="hot">HOT</span>':''}</div></div>
     <span class="pill ${cls(p.sentiment)}" title="VADER compound score (rough)">${p.sentiment==null?'N/A':sgn(p.sentiment)}</span></div>
   ${(p.topics&&p.topics.length)||p.style||p.region||p.wizard||p.usic||p.translated?`<div class="topics">${(p.topics||[]).map(t=>`<span class="chip-topic ${t}" data-topic="${esc(t)}">${t}</span>`).join('')}${p.style?`<span class="chip-topic ${p.style}" data-style="${esc(p.style)}">${p.style}</span>`:''}${p.wizard?`<span class="chip-topic wizard" data-style="wizards">wizard</span>`:''}${p.usic?`<span class="chip-topic usic" data-style="usic">usic</span>`:''}${p.region?`<span class="chip-topic region ${esc(String(p.region).toLowerCase())}" data-style="twkr">${esc(p.region)}</span>`:''}${p.translated?`<span class="chip-topic translated" title="${esc(p.original_text||'')}">translated${p.lang?` · ${esc(p.lang)}`:''}</span>`:''}</div>`:''}
   <div class="tx${long&&!open?' clamp':''}"${p.translated&&p.original_text?` title="Original:\n${esc(p.original_text)}"`:''}>${richText(p.text,q)}</div>
   ${long?`<button class="more" data-id="${p.id}">${open?'show less':'show more'}</button>`:''}
   <div class="st"><span class="lk" title="Likes">${I.like}${fmt(p.likes)}</span><span class="rt" title="Reposts">${I.rt}${fmt(p.reposts)}</span><span title="Replies">${I.rep}${fmt(p.replies)}</span><span title="Bookmarks">${I.bm}${fmt(p.bookmarks)}</span><span title="Views">${I.eye}${fmt(p.impressions)}</span>
     <a class="go" href="${esc(p.url)}" target="_blank" rel="noopener">open on X ${I.ext}</a></div></article>`;
}
function section(s,q){
  let posts=s.posts.filter(p=>(state.sent==='all'||cls(p.sentiment)===state.sent||(state.sent==='neu'&&p.sentiment==null))
    &&(!q||(p.text+' '+p.author+' '+p.name+(p.style||'')+' '+(p.region||'')+' '+(p.original_text||'')).toLowerCase().includes(q))
    &&(s.key!=='elon'||state.topic==='all'||(p.topics||[]).includes(state.topic))
    &&(s.key!=='traders'||state.style==='all'||(state.style==='twkr'?['TW','KR','ASIA'].includes(p.region):state.style==='wizards'?p.wizard:state.style==='usic'?p.usic:p.style===state.style)));
  const splitMedia=s.key==='traders';
  const traderPosts=splitMedia?posts.filter(p=>!isMedia(p)):posts;
  const mediaPosts=splitMedia?posts.filter(p=>isMedia(p)):[];
  const mainPosts=state.style==='news'?mediaPosts:traderPosts;
  const sortedMain=[...mainPosts].sort(state.sort==='eng'?(a,b)=>b.engagement-a.engagement:(a,b)=>new Date(b.created_at)-new Date(a.created_at));
  const sortedMedia=[...mediaPosts].sort(state.sort==='eng'?(a,b)=>b.engagement-a.engagement:(a,b)=>new Date(b.created_at)-new Date(a.created_at));
  const traderTotal=splitMedia?s.posts.filter(p=>!isMedia(p)).length:s.posts.length;
  const mediaTotal=splitMedia?s.posts.filter(p=>isMedia(p)).length:0;
  const shownTotal=state.style==='news'?mediaTotal:traderTotal;
  const S=s.sentiment,tot=(S.positive+S.negative+S.neutral)||1,top=Math.max(0,...s.posts.map(p=>p.engagement));
  const tfilt=s.key==='elon'?`<div class="topic-filt">${TOPIC_LABELS.map(([k,l])=>`<button data-topic="${k}" class="${state.topic===k?'on':''}">${l}</button>`).join('')}</div>`:
    s.key==='traders'?`<div class="topic-filt style-filt">${STYLE_LABELS.map(([k,l])=>`<button data-style="${k}" class="${state.style===k?'on':''}">${l}</button>`).join('')}</div>`:'';
  const traderSources=(s.sources||[]).filter(a=>!isMedia(a));
  const mediaSources=(s.sources||[]).filter(a=>isMedia(a));
  const mainSources=state.style==='news'?mediaSources:traderSources;
  const showNewsBelow=splitMedia && state.style!=='news' && (state.style==='all'||state.style==='twkr') && sortedMedia.length;
  const newsBlock=showNewsBelow?`<details class="news-media"${q?' open':''}><summary><span>News &amp; Media · ${sortedMedia.length} post${sortedMedia.length===1?'':'s'} · ${mediaSources.length} account${mediaSources.length===1?'':'s'}</span>${I.chev}</summary>
    <p class="news-note">Outlets and wire services, kept below the trader signals. They are not included in this tab's mood score.</p>
    <div class="feed">${sortedMedia.map(p=>card(p,q,top)).join('')}</div>
    <div class="srcl media-src">${mediaSources.map(a=>`<a class="srci" href="${esc(a.url)}" target="_blank" rel="noopener">${avatar(a)}<div class="w"><b>${esc(a.name||a.handle)}</b> <span class="mono" style="color:var(--dim)">@${esc(a.handle)}</span><br>${esc(a.why)}</div><span class="c">${a.posts_in_feed} in feed</span></a>`).join('')}</div>
   </details>`:'';
  const title=state.style==='news'?'News & Media':s.title;
  return `<section class="col" style="--c:${COLORS[s.key]}">
   <div class="colhead">
     <div><h2>${esc(title)} <span class="tag">${state.style==='news'?'NEWS':SHORT[s.key]}</span></h2>
       <div class="meta">${sortedMain.length}/${shownTotal} posts${splitMedia&&state.style!=='news'&&mediaTotal?` · ${mediaTotal} news below`:''} · <span class="pill ${cls(S.score)}">${esc(S.label)}</span></div></div>
     ${gauge(S.score)}
     <div class="mix" title="Share of positive / neutral / negative posts"><span style="width:${S.positive/tot*100}%;background:var(--pos)"></span><span style="width:${S.neutral/tot*100}%;background:var(--neu)"></span><span style="width:${S.negative/tot*100}%;background:var(--neg)"></span></div>
     <div class="legend"><span><b style="color:var(--pos)">▲ ${S.positive}</b> pos</span><span><b style="color:var(--neu)">● ${S.neutral}</b> neu</span><span><b style="color:var(--neg)">▼ ${S.negative}</b> neg</span>${S.unscored_non_english?`<span>${S.unscored_non_english} unscored</span>`:''}</div>
     ${tfilt}
   </div>
   <div class="feed">${sortedMain.length?sortedMain.map(p=>card(p,q,top)).join(''):'<div class="empty">No posts match these filters.</div>'}</div>
   ${newsBlock}
   <details class="src"${openSrc.has(s.key)?' open':''} data-k="${s.key}"><summary><span>SOURCES · ${mainSources.length}</span><span class="avs">${mainSources.slice(0,7).map(a=>a.avatar?`<img src="${esc(a.avatar)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:'').join('')}</span>${I.chev}</summary>
     <div class="srcl">${mainSources.map(a=>`<a class="srci" href="${esc(a.url)}" target="_blank" rel="noopener">${avatar(a)}<div class="w"><b>${esc(a.name||a.handle)}</b> <span class="mono" style="color:var(--dim)">@${esc(a.handle)}</span><br>${esc(a.why)}</div><span class="c">${a.posts_in_feed} in feed</span></a>`).join('')}</div>
   </details></section>`;
}
const openSrc=new Set();
function render(){
  const q=state.q.trim().toLowerCase(),grid=document.getElementById('grid');
  grid.className='grid'+(state.tab==='all'?'':' single');
  grid.innerHTML=D.sections.filter(s=>state.tab==='all'||s.key===state.tab).map(s=>section(s,q)).join('');
  grid.querySelectorAll('.more').forEach(b=>b.onclick=()=>{expanded.has(b.dataset.id)?expanded.delete(b.dataset.id):expanded.add(b.dataset.id);render()});
  grid.querySelectorAll('details.src').forEach(d=>d.ontoggle=()=>{d.open?openSrc.add(d.dataset.k):openSrc.delete(d.dataset.k)});
  grid.querySelectorAll('.topic-filt button[data-topic],[data-topic].chip-topic').forEach(b=>b.onclick=()=>setTopic(b.dataset.topic));
  grid.querySelectorAll('.topic-filt button[data-style],[data-style].chip-topic').forEach(b=>b.onclick=()=>setStyle(b.dataset.style));
  syncTopicBar();
}
function scoredCount(s){return s.key==='traders'?s.posts.filter(p=>!isMedia(p)).length:s.posts.length}
function header(){
  const secs=D.sections,n=secs.reduce((a,s)=>a+scoredCount(s),0);
  const ov=secs.reduce((a,s)=>a+s.sentiment.score*scoredCount(s),0)/(n||1);
  const lab=ov>=.15?'Positive tone':ov<=-.15?'Negative tone':'Mixed / neutral';
  document.getElementById('kpis').innerHTML=
   `<div class="kpi"><div class="k">Overall mood</div><div class="v" style="color:${scol(ov)}">${sgn(ov)} <span class="pill ${cls(ov)}" style="font-size:10px">${lab}</span></div></div>`+
   secs.map(s=>`<div class="kpi" style="border-top:2px solid ${COLORS[s.key]}"><div class="k">${SHORT[s.key]}</div><div class="v" style="color:${scol(s.sentiment.score)}">${sgn(s.sentiment.score)} <span style="color:var(--dim);font-size:11px;font-weight:400">${scoredCount(s)} posts</span></div></div>`).join('');
  const u=document.getElementById('upd');
  u.innerHTML=`<span class="dot"></span>UPDATED ${ago(D.generated_at).toUpperCase()} · ${esc(taipei(D.generated_at))} TAIPEI`;
  u.title=D.source_note;
  document.getElementById('tabs').innerHTML=[['all','All',null,n],...secs.map(s=>[s.key,TABN[s.key]||s.title,COLORS[s.key],scoredCount(s)])]
    .map(([k,l,c,cnt])=>`<button class="tab${state.tab===k?' on':''}" data-t="${k}">${c?`<i style="background:${c}"></i>`:''}${esc(l)} <span class="n">${cnt}</span></button>`).join('');
  document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{state.tab=b.dataset.t;header();render()});
  syncTopicBar();
  document.getElementById('foot').innerHTML=`Sentiment: ${esc(D.sentiment_method)}. Section score = log-engagement-weighted mean of per-post VADER compound (−1…+1); overall = post-weighted mean of sections. Engagement = likes + 2×reposts + replies + quotes + bookmarks. HOT = ≥60% of the section's top post.<br>${esc(D.source_note)} · Edit <code>accounts.json</code>, then run <code>./refresh.sh</code>.`;
}
function seg(id,key,attr){document.getElementById(id).onclick=e=>{const b=e.target.closest('button');if(!b)return;state[key]=b.dataset[attr];[...e.currentTarget.children].forEach(x=>x.classList.toggle('on',x===b));render()}}
seg('sent','sent','s');seg('sort','sort','k');
document.getElementById('topics').onclick=e=>{const b=e.target.closest('button');if(!b)return;setTopic(b.dataset.topic)};
let tmr;document.getElementById('q').oninput=e=>{clearTimeout(tmr);tmr=setTimeout(()=>{state.q=e.target.value;render()},120)};
document.addEventListener('keydown',e=>{const i=document.getElementById('q');if(e.key==='/'&&document.activeElement!==i){e.preventDefault();i.focus()}else if(e.key==='Escape'&&document.activeElement===i){i.value='';state.q='';render();i.blur()}});
fetch('data.json?'+Date.now()).then(r=>{if(!r.ok)throw new Error(r.status+' '+r.statusText);return r.json()}).then(d=>{D=d;header();render();setInterval(header,60000)})
 .catch(e=>{document.getElementById('grid').innerHTML='<div class="empty">Could not load data.json — '+esc(e)+'</div>'});
