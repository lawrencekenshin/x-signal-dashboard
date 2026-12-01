// Trader Lens — front end. Reads data.json; no build step.
const PIN = new Set(['TAIEX','TSMC','TWD','KOSPI','SAMSUNG','SKHYNIX','KRW']);
const PIN_TW = new Set(['TAIEX','TSMC','TWD']);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const initials = n => esc((n||'?').replace(/[^\p{L}\p{N} ]/gu,'').split(' ').filter(Boolean).slice(0,2).map(w=>w[0]).join('').toUpperCase()||'?');
function avatar(p, cls){
  const c = cls || 'av';
  return p && p.avatar
    ? `<img class="${c}" src="${esc(p.avatar)}" alt="" loading="lazy" referrerpolicy="no-referrer" data-i="${initials(p.name||p.handle)}">`
    : `<div class="${c} avf">${initials((p&& (p.name||p.handle))||'?')}</div>`;
}
document.addEventListener('error', e => {
  const t = e.target;
  if (t.tagName === 'IMG' && t.classList.contains('av')) {
    const d = document.createElement('div');
    d.className = t.className + ' avf';
    d.textContent = t.dataset.i || '?';
    t.replaceWith(d);
  }
}, true);

const TZ = 'Asia/Taipei';
function taipei(iso, opts){
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return esc(iso);
  return d.toLocaleString('en-US', Object.assign({timeZone: TZ}, opts || {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}));
}
function ago(iso){
  const s = (Date.now() - new Date(iso)) / 1e3;
  if (s < 60) return 'just now';
  const m = s / 60; if (m < 60) return Math.floor(m) + 'm ago';
  const h = m / 60; if (h < 24) return Math.floor(h) + 'h ago';
  return Math.floor(h / 24) + 'd ago';
}
function fmtPx(v, key){
  if (v == null || Number.isNaN(v)) return 'n/a';
  const abs = Math.abs(v);
  if (key === 'KRW' || key === 'SAMSUNG' || key === 'SKHYNIX' || (abs >= 1000 && abs % 1 === 0)) {
    return v.toLocaleString('en-US', {maximumFractionDigits: 0});
  }
  if (abs >= 1000) return v.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  if (abs >= 10) return v.toFixed(2);
  return v.toFixed(4);
}
function fmtPct(p){
  if (p == null) return 'n/a';
  return (p > 0 ? '+' : '') + p.toFixed(2) + '%';
}
function leanColor(l){ return l==='bull'?'var(--pos)':l==='bear'?'var(--neg)':l==='neutral'?'var(--neu)':'var(--dim)'; }
function scoreBar(score){
  const mid = 50, w = Math.min(50, Math.abs(score) * 50);
  const left = score >= 0 ? mid : mid - w;
  const col = score > 0.05 ? 'var(--pos)' : score < -0.05 ? 'var(--neg)' : 'var(--neu)';
  return `<div class="scorebar" title="consensus score ${score.toFixed(2)} (bulls−bears)/all"><i></i><b style="left:${left}%;width:${w}%;background:${col}"></b></div>`;
}
function flags(c){
  return c.flag ? `<span class="flag ${esc(c.flag)}">${c.flag}</span>` : '';
}
function priceLine(c){
  if (!c || !c.price) return `<span class="asof">price n/a</span>`;
  const note = c.proxy_note ? ` · ${c.proxy_note}` : '';
  return `<span class="px">${fmtPx(c.price.close, c.key)} <span class="asof">as of ${esc(c.price.date)}${esc(note)}</span></span>`;
}
function avatars(list){
  return (list||[]).map(p => `<a href="https://x.com/${esc(p.handle)}" target="_blank" rel="noopener" title="${esc(p.name)} · ${esc(p.lean)}">${avatar(p)}</a>`).join('');
}
function rich(t){
  t=String(t||'').replace(/&amp;/g,'&').replace(/&lt;/g,'<').replace(/&gt;/g,'>');
  return esc(t).replace(/(^|[\s(])(\$[A-Za-z]{1,6})\b/g,'$1<span class="ct">$2</span>');
}

let D, state = {q:'', group:'all', lean:'all', cf:'all', sort:'new'};

function ts(iso){
  const t = iso ? Date.parse(iso) : 0;
  return Number.isFinite(t) ? t : 0;
}
function postOf(id){ return (D.posts||[]).find(p => p.id === id || p.id === String(id)); }
function latestForAuthor(handle){
  let t = 0;
  for (const p of (D.posts||[])) if (p.author === handle) t = Math.max(t, ts(p.created_at));
  return t;
}
function latestForMarket(key){
  let t = 0;
  for (const p of (D.posts||[])) {
    const hit = (p.mentions||[]).some(m => m.key === key) || (p.stances||[]).some(m => m.key === key);
    if (hit) t = Math.max(t, ts(p.created_at));
  }
  return t;
}
function traderWhen(t){
  let t0 = latestForAuthor(t.handle);
  for (const m of (t.markets||[])) t0 = Math.max(t0, ts(m.latest && m.latest.created_at));
  return t0;
}
function callEng(c){
  const p = postOf(c.post_id);
  return (p && p.engagement) || 0;
}
function isoOf(t){ return t ? new Date(t).toISOString() : ''; }


function matchQ(blob){
  const q = state.q.trim().toLowerCase();
  if (!q) return true;
  return blob.toLowerCase().includes(q);
}
function groupOf(c){ return c.group || 'stock'; }
function passesGroup(c){
  if (state.group === 'all') return true;
  if (state.group === 'asia') return c.group === 'taiwan' || c.group === 'korea';
  return c.group === state.group;
}
function passesLean(c){
  const dir = (c.bull||0) + (c.bear||0);
  const quiet = (c.mentions||0) === 0 && dir === 0;
  if (state.lean === 'all') return true;
  if (state.lean === 'bull') return (c.bull||0) > (c.bear||0);
  if (state.lean === 'bear') return (c.bear||0) > (c.bull||0);
  if (state.lean === 'split') return c.flag === 'split' || ((c.bull||0)>=1 && (c.bear||0)>=1);
  if (state.lean === 'quiet') return quiet;
  return true;
}
function marketBlob(c){
  return [c.key,c.label,c.group,(c.bulls||[]).map(x=>x.handle+' '+x.name).join(' '),(c.bears||[]).map(x=>x.handle+' '+x.name).join(' ')].join(' ');
}

function renderPin(){
  const items = (D.consensus||[]).filter(c => PIN.has(c.key));
  const order = ['TAIEX','TSMC','TWD','KOSPI','SAMSUNG','SKHYNIX','KRW'];
  if (state.sort === 'eng') items.sort((a,b)=>order.indexOf(a.key)-order.indexOf(b.key));
  else items.sort((a,b)=>latestForMarket(b.key)-latestForMarket(a.key) || order.indexOf(a.key)-order.indexOf(b.key));
  document.getElementById('twkr-grid').innerHTML = items.map(c => {
    const quiet = (c.mentions||0)===0 && (c.bull+c.bear+c.neutral)===0;
    const region = PIN_TW.has(c.key) ? 'tw' : 'kr';
    const glb = region==='tw' ? 'Taiwan' : 'Korea';
    return `<article class="mk ${region}">
      <div class="glb">${glb}</div>
      <div class="nm"><span>${esc(c.label)}</span>${flags(c)}</div>
      ${priceLine(c)}
      ${quiet ? '<div class="quiet">No mentions this week</div>' : `
        ${scoreBar(c.score||0)}
        <div class="bb"><span class="p">▲ ${c.bull} bull</span><span class="n">▼ ${c.bear} bear</span><span class="u">● ${c.neutral} neu</span><span>${c.mentions} mentions</span></div>
        <div class="avs">${avatars([].concat(c.bulls||[],c.bears||[],c.neutrals||[]))}</div>`}
    </article>`;
  }).join('') || '<div class="empty">Taiwan / Korea markets missing from data.json — rebuild with analyze.py.</div>';
}

function renderConsensus(){
  const groups = D.groups || [];
  const body = document.getElementById('cons-body');
  const html = groups.map(g => {
    let rows = (D.consensus||[]).filter(c => c.group === g.id && !PIN.has(c.key) && passesGroup(c) && passesLean(c) && matchQ(marketBlob(c)));
    // keep always-on or anything with activity
    rows = rows.filter(c => c.always || c.mentions || c.bull || c.bear);
    if (state.sort === 'eng') rows.sort((a,b)=>(b.mentions||0)-(a.mentions||0) || a.label.localeCompare(b.label));
    else rows.sort((a,b)=>latestForMarket(b.key)-latestForMarket(a.key) || (b.mentions||0)-(a.mentions||0));
    if (!rows.length) return '';
    return `<div class="gblock"><h3>${esc(g.label)}</h3><div class="crow">${rows.map(c => {
      const quiet = (c.mentions||0)===0 && (c.bull+c.bear+c.neutral)===0;
      return `<article class="mk">
        <div class="nm"><span>${esc(c.label)}</span>${flags(c)}</div>
        ${priceLine(c)}
        ${quiet ? '<div class="quiet">No mentions this week</div>' : `
          ${scoreBar(c.score||0)}
          <div class="bb"><span class="p">▲ ${c.bull}</span><span class="n">▼ ${c.bear}</span><span class="u">● ${c.neutral}</span><span>${c.mentions} mentions · ${c.traders_mentioning} traders</span></div>
          <div class="avs">${avatars([].concat(c.bulls||[],c.bears||[],c.neutrals||[]))}</div>`}
      </article>`;
    }).join('')}</div></div>`;
  }).join('');
  body.innerHTML = html || '<div class="empty">No markets match these filters.</div>';
}

function renderMentions(){
  const max = Math.max(1, ...((D.mentions||[]).map(m => m.n)));
  // pinned first if they have 0 mentions so they still appear as a quiet row? Task says visible spot in ticker panel even when few mentions.
  const pinned = ['TAIEX','KOSPI','TSMC','SAMSUNG','SKHYNIX','TWD','KRW'];
  const have = new Set((D.mentions||[]).map(m => m.key));
  const extras = pinned.filter(k => !have.has(k)).map(k => {
    const c = (D.consensus||[]).find(x => x.key === k) || {key:k,label:k,group:'',n:0,traders:0};
    return {key:c.key,label:c.label,group:c.group,n:0,traders:0,pinned:true};
  });
  let rows = (D.mentions||[]).concat(extras);
  rows = rows.filter(m => {
    const c = (D.consensus||[]).find(x => x.key===m.key) || m;
    return passesGroup(c) && matchQ((m.label||'')+' '+(m.key||''));
  });
  // keep pinned even if filter lean is quiet/all; if lean is bull/bear/split, still show pinned at bottom with 0
  const top = rows.filter(m => m.n > 0);
  if (state.sort === 'eng') top.sort((a,b)=>b.n-a.n || a.key.localeCompare(b.key));
  else top.sort((a,b)=>latestForMarket(b.key)-latestForMarket(a.key) || b.n-a.n);
  const pinRows = rows.filter(m => pinned.includes(m.key));
  if (state.sort === 'eng') pinRows.sort((a,b)=>pinned.indexOf(a.key)-pinned.indexOf(b.key));
  else pinRows.sort((a,b)=>latestForMarket(b.key)-latestForMarket(a.key) || pinned.indexOf(a.key)-pinned.indexOf(b.key));
  // if a pinned name is already in top, don't duplicate — render pin strip first then the rest
  const pinSet = new Set(pinRows.map(m => m.key));
  const rest = top.filter(m => !pinSet.has(m.key));
  const renderRow = m => `<div class="mrow">
    <div class="lab" title="${esc(m.key)}">${esc(m.label)}${pinned.includes(m.key)?' <span class="chip">TW/KR</span>':''}</div>
    <div class="mbar"><span style="width:${Math.max(m.n? 8:0, m.n/max*100)}%"></span></div>
    <div class="n">${m.n}</div>
    <div class="t">${m.traders} trader${m.traders===1?'':'s'}</div>
  </div>`;
  document.getElementById('ment-body').innerHTML =
    (pinRows.length ? `<div class="gblock"><h3>Taiwan &amp; Korea</h3>${pinRows.map(renderRow).join('')}</div>` : '') +
    (rest.length ? `<div class="gblock"><h3>Everything else</h3>${rest.map(renderRow).join('')}</div>` : (pinRows.length?'':'<div class="empty">No mentions yet.</div>'));
}

function renderHeat(){
  const H = D.heatmap || {columns:[],rows:[]};
  const cols = H.columns || [];
  const rows = (H.rows || []).filter(r => !state.q || matchQ(r.handle+' '+r.name+' '+(r.style||'')));
  const traderMap = Object.fromEntries((D.traders||[]).map(t => [t.handle, t]));
  if (state.sort === 'eng') rows.sort((a,b)=>((traderMap[b.handle]||{}).posts||0)-((traderMap[a.handle]||{}).posts||0));
  else rows.sort((a,b)=>traderWhen(traderMap[b.handle]||{handle:b.handle})-traderWhen(traderMap[a.handle]||{handle:a.handle}));
  if (!cols.length){ document.getElementById('heat-body').innerHTML = '<div class="empty">No heatmap.</div>'; return; }
  const th = cols.map(c => {
    const pin = PIN.has(c.key);
    return `<th class="${pin?'pin':''} ${c.group==='korea'?'kr':''}"><div class="v">${esc(c.label)}</div></th>`;
  }).join('');
  const body = rows.map(r => {
    const cells = (r.cells||[]).map(cell => {
      if (!cell.n) return `<td><div class="cell z" title="${esc(r.handle)} · ${esc(cell.key)}: no mention"></div></td>`;
      const lean = cell.lean || 'n';
      return `<td><div class="cell ${esc(lean)}" title="${esc(r.name)} · ${esc(cell.key)}: ${cell.n} mention${cell.n>1?'s':''}${cell.lean?' · '+cell.lean:''}">${cell.n}</div></td>`;
    }).join('');
    return `<tr><th class="who">${avatar(r)} ${esc(r.name.split(' ')[0]||r.handle)}</th>${cells}</tr>`;
  }).join('');
  document.getElementById('heat-body').innerHTML = `<table class="heat"><thead><tr><th></th>${th}</tr></thead><tbody>${body||'<tr><td class="empty" colspan="20">No traders match.</td></tr>'}</tbody></table>`;
}

function postById(id){ return (D.posts||[]).find(p => p.id === id); }

function renderTraders(){
  const q = state.q.trim().toLowerCase();
  const list = (D.traders||[]).filter(t => {
    if (q && !matchQ(t.handle+' '+t.name+' '+(t.style||'')+' '+Object.keys(t.mentions||{}).join(' ')+(t.markets||[]).map(m=>m.label+' '+m.key).join(' '))) return false;
    if (state.lean === 'quiet') return t.posts === 0;
    if (state.lean === 'bull') return (t.markets||[]).some(m => m.lean==='bull');
    if (state.lean === 'bear') return (t.markets||[]).some(m => m.lean==='bear');
    if (state.lean === 'split') return (t.markets||[]).some(m => m.bull && m.bear);
    return true;
  });
  if (state.sort === 'eng') list.sort((a,b)=>(b.posts||0)-(a.posts||0) || traderWhen(b)-traderWhen(a));
  else list.sort((a,b)=>traderWhen(b)-traderWhen(a) || (b.posts||0)-(a.posts||0));
  const cards = list.map(t => {
    const mk = (t.markets||[]).filter(m => state.group==='all' || state.group==='asia' ? (state.group!=='asia' || m.group==='taiwan' || m.group==='korea') : m.group===state.group)
      .sort((a,b)=>ts(b.latest&&b.latest.created_at)-ts(a.latest&&a.latest.created_at));
    const last = traderWhen(t);
    const lastLabel = last ? ' · ' + ago(new Date(last).toISOString()) : '';
    const leans = mk.length ? mk.map(m => {
      const latest = m.latest || {};
      return `<div class="lean"><span class="pill ${esc(m.lean)} ${m.latest && m.latest.confidence==='low'?'low':''}">${esc(m.lean)}</span>
        <span>${esc(m.label)}</span>
        <span class="mono" style="color:var(--dim);margin-left:auto">${m.bull}↑ ${m.bear}↓</span></div>
        ${m.reasons&&m.reasons.length?`<div class="why">${esc(m.reasons.slice(0,3).join(' · '))}${latest.url?` · <a class="go" style="margin:0;display:inline;padding:0" href="${esc(latest.url)}" target="_blank" rel="noopener">post</a>`:''}</div>`:''}`;
    }).join('') : (t.posts? '<div class="quiet why">Posts this week, but no directional market lean was classified.</div>' : '<div class="quiet why">No market-related posts this week.</div>');
    return `<article class="tr${t.posts? '':' off'}">
      <div class="hd"><a href="${esc(t.url)}" target="_blank" rel="noopener">${avatar(t)}</a>
        <div><a class="nm" href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.name)}</a>
          <div class="meta">@${esc(t.handle)} · ${t.posts} post${t.posts===1?'':'s'}${lastLabel}${t.style?' · <span class="chip">'+esc(t.style)+'</span>':''}${t.region?' · <span class="chip">'+esc(t.region)+'</span>':''}</div></div>
      </div>
      <div class="leans">${leans}</div>
    </article>`;
  }).join('');
  document.getElementById('tr-body').innerHTML = cards || '<div class="empty">No traders match these filters.</div>';
}

function renderTimeline(){
  const days = D.timeline || [];
  const el = document.getElementById('time-body');
  if (!days.length){ el.innerHTML = '<div class="empty">No history yet. This snapshot will be the first day.</div>'; return; }
  // pick markets that ever had a score or are always pinned / always-on
  const keys = [];
  const seen = new Set();
  const prefer = ['SPX','NDX','DJI','RUT','VIX','SEMIS','NVDA','BTC','ETH','GOLD','SILVER','OIL','BONDS','USD','TAIEX','KOSPI','TSMC','SAMSUNG','SKHYNIX'];
  prefer.forEach(k => { seen.add(k); keys.push(k); });
  days.forEach(d => Object.keys(d.markets||{}).forEach(k => { if (!seen.has(k)) { seen.add(k); keys.push(k); } }));
  const shown = keys.filter(k => {
    const meta = (D.consensus||[]).find(c => c.key===k);
    if (meta && !passesGroup(meta) && !PIN.has(k)) return false;
    if (state.q && !matchQ((meta&&meta.label)||k)) return false;
    const ever = days.some(d => {
      const m = (d.markets||{})[k];
      return m && ((m.mentions||0) + (m.bull||0) + (m.bear||0) > 0);
    });
    return ever || PIN.has(k) || (meta && meta.always);
  });
  if (state.sort === 'eng') { /* keep preferred order */ }
  else shown.sort((a,b)=>latestForMarket(b)-latestForMarket(a) || prefer.indexOf(a)-prefer.indexOf(b));
  if (days.length < 2){
    el.innerHTML = `<div class="oneday">Only one snapshot so far (${esc(days[0].date)}). A line will appear after the next day’s refresh.</div>` +
      shown.map(k => {
        const meta = (D.consensus||[]).find(c => c.key===k) || {label:k,score:0};
        const snap = (days[0].markets||{})[k] || {};
        const score = snap.score != null ? snap.score : (meta.score||0);
        return `<div class="trow"><div class="lab">${esc(meta.label||k)}</div>
          ${scoreBar(score)}
          <div class="mono" style="color:${leanColor(score>0.05?'bull':score<-0.05?'bear':'neutral')};text-align:right">${score>=0?'+':''}${Number(score).toFixed(2)}</div></div>`;
      }).join('');
    return;
  }
  // sparkline for each market
  el.innerHTML = shown.map(k => {
    const meta = (D.consensus||[]).find(c => c.key===k) || {label:k};
    const pts = days.map(d => {
      const m = (d.markets||{})[k];
      return m && m.score != null ? m.score : null;
    });
    const w=220,h=28,pad=3;
    const ys = pts.map(v => v==null ? null : pad + (1-(v+1)/2)*(h-2*pad));
    const step = pts.length>1 ? (w-2*pad)/(pts.length-1) : 0;
    const pairs = [];
    pts.forEach((_,i) => { if (ys[i]!=null) pairs.push(`${(pad+i*step).toFixed(1)},${ys[i].toFixed(1)}`); });
    const last = pts.filter(v => v!=null).pop();
    const lastY = ys.filter(v => v!=null).pop();
    const lastX = pad + (pts.length-1)*step;
    return `<div class="trow"><div class="lab">${esc(meta.label||k)}</div>
      <svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
        <line x1="0" x2="${w}" y1="${h/2}" y2="${h/2}" stroke="#1e2631" />
        ${pairs.length? `<polyline points="${pairs.join(' ')}" />`:''}
        ${lastY!=null? `<circle cx="${lastX.toFixed(1)}" cy="${lastY.toFixed(1)}" r="2.2"/>`:''}
      </svg>
      <div class="mono" style="color:${leanColor(last>0.05?'bull':last<-0.05?'bear':'neutral')};text-align:right">${last==null?'—':((last>=0?'+':'')+Number(last).toFixed(2))}</div></div>`;
  }).join('') || '<div class="empty">No series to plot.</div>';
}

function renderCalls(){
  let calls = D.calls || [];
  if (state.cf === 'with') calls = calls.filter(c => c.aligned === true);
  else if (state.cf === 'against') calls = calls.filter(c => c.aligned === false);
  else if (state.cf === 'flat') calls = calls.filter(c => c.aligned == null);
  if (state.group !== 'all') calls = calls.filter(c => passesGroup(c));
  if (state.q) calls = calls.filter(c => matchQ([c.author,c.name,c.label,c.key,c.excerpt,(c.reasons||[]).join(' ')].join(' ')));
  if (state.sort === 'eng') calls.sort((a,b)=>callEng(b)-callEng(a) || ts(b.created_at)-ts(a.created_at));
  else calls.sort((a,b)=>ts(b.created_at)-ts(a.created_at));
  const html = calls.map(c => {
    const cls = c.pct == null ? 'flat' : c.pct > 0 ? 'up' : c.pct < 0 ? 'dn' : 'flat';
    const then = c.price_then ? `${fmtPx(c.price_then.close,c.key)} on ${esc(c.price_then.date)}` : 'n/a';
    const now = c.price_now ? `${fmtPx(c.price_now.close,c.key)} on ${esc(c.price_now.date)}` : 'n/a';
    const align = c.aligned === true ? '<span class="ok">went their way</span>' : c.aligned === false ? '<span class="bad">went against</span>' : '<span>flat or n/a</span>';
    const conf = c.confidence === 'low' ? ' <span class="pill na">low confidence</span>' : '';
    return `<article class="call">
      <div class="row">
        <a href="https://x.com/${esc(c.author)}" target="_blank" rel="noopener">${avatar(c)}</a>
        <div class="who"><a href="https://x.com/${esc(c.author)}" target="_blank" rel="noopener"><b>${esc(c.name)}</b></a>
          <div class="meta">@${esc(c.author)} · ${esc(taipei(c.created_at))} Taipei · <span class="pill ${esc(c.stance)}">${esc(c.stance)}</span> ${esc(c.label)}${conf}</div>
        </div>
      </div>
      <div>
        <div class="mv ${cls}">${fmtPct(c.pct)}</div>
        <div class="pxs">${then} → ${now}</div>
      </div>
      <div class="ex">${rich(c.excerpt||'')}</div>
      <div class="foot"><span>${esc((c.reasons||[]).join(' · ')||'classified as directional')}</span>
        ${c.proxy_note?`<span>${esc(c.proxy_note)}</span>`:''}
        ${align}
        <a class="go" href="${esc(c.url)}" target="_blank" rel="noopener">open on X</a>
      </div>
    </article>`;
  }).join('');
  document.getElementById('call-body').innerHTML = html || '<div class="empty">No directional calls match these filters.</div>';
  const stats = document.getElementById('call-stats');
  if (stats){
    const pool = (D.calls||[]).filter(c => {
      if (state.group !== 'all' && !passesGroup(c)) return false;
      if (state.q && !matchQ([c.author,c.name,c.label,c.key,c.excerpt,(c.reasons||[]).join(' ')].join(' '))) return false;
      return true;
    });
    const scored = pool.filter(c => c.aligned === true || c.aligned === false);
    const hits = scored.filter(c => c.aligned === true).length;
    const rate = scored.length ? (hits/scored.length*100) : null;
    const col = rate==null ? 'var(--mut)' : rate>=60 ? 'var(--pos)' : rate<=40 ? 'var(--neg)' : 'var(--neu)';
    stats.innerHTML =
      `<div class="kpi"><div class="k">Shown</div><div class="v">${calls.length}<span style="color:var(--dim);font-size:11px;font-weight:400">/${pool.length}</span></div></div>`+
      `<div class="kpi"><div class="k">Scored</div><div class="v">${scored.length}</div></div>`+
      `<div class="kpi"><div class="k">Hit rate</div><div class="v" style="color:${col}">${rate==null?'—':rate.toFixed(0)+'%'}</div></div>`+
      `<div class="kpi"><div class="k">With / against</div><div class="v"><span style="color:var(--pos)">${hits}</span><span style="color:var(--dim);font-weight:400"> / </span><span style="color:var(--neg)">${scored.length-hits}</span></div></div>`;
  }
}


function mediaPosts(){
  return ((D.media||{}).posts)||[];
}
function mediaAccounts(){
  return ((D.media||{}).accounts)||[];
}
function renderNews(){
  const body = document.getElementById('news-body');
  const stats = document.getElementById('news-stats');
  const sum = document.getElementById('news-sum');
  const wrap = document.getElementById('news-wrap');
  if (!body) return;
  const accounts = mediaAccounts();
  let posts = mediaPosts().slice();
  if (state.q){
    posts = posts.filter(p => matchQ([p.author,p.name,p.text,p.region,p.style].join(' ')));
  }
  if (state.group === 'asia') posts = posts.filter(p => ['TW','KR','ASIA'].includes(p.region));
  if (state.sort === 'eng') posts.sort((a,b)=>(b.engagement||0)-(a.engagement||0) || ts(b.created_at)-ts(a.created_at));
  else posts.sort((a,b)=>ts(b.created_at)-ts(a.created_at));
  const total = mediaPosts().length;
  if (stats){
    stats.innerHTML =
      `<div class="kpi"><div class="k">Accounts</div><div class="v">${accounts.length}</div></div>`+
      `<div class="kpi"><div class="k">Posts</div><div class="v">${posts.length}${posts.length!==total?`<span style="color:var(--dim);font-size:11px;font-weight:400">/${total}</span>`:''}</div></div>`;
  }
  if (sum){
    sum.textContent = posts.length
      ? `Show ${posts.length} post${posts.length===1?'':'s'} from ${accounts.length} outlet${accounts.length===1?'':'s'}`
      : (total ? 'No news posts match these filters' : 'No news or media accounts tagged yet');
  }
  if (wrap && state.q && posts.length) wrap.open = true;
  const src = accounts.map(a => {
    const n = a.posts || 0;
    return `<a class="nsrc" href="${esc(a.url)}" target="_blank" rel="noopener">${avatar(a,'av')}
      <span class="nm">${esc(a.name)}</span>
      <span class="mono">@${esc(a.handle)}</span>
      <span class="n">${n} post${n===1?'':'s'}</span></a>`;
  }).join('');
  body.innerHTML =
    (accounts.length?`<div class="nsrcs">${src}</div>`:'') +
    (posts.length
      ? `<div class="nlist">${posts.map(p => `<article class="nrow">
          <div class="row">${avatar(p)}
            <div class="who"><a href="https://x.com/${esc(p.author)}" target="_blank" rel="noopener"><b>${esc(p.name)}</b></a>
              <div class="meta">@${esc(p.author)} · ${esc(ago(p.created_at))} · ${taipei(p.created_at)}${p.region?' · '+esc(p.region):''}</div>
            </div>
            <span class="eng mono">${(p.engagement||0).toLocaleString('en-US')}</span>
          </div>
          <div class="ex">${rich(p.text)}${p.translated&&p.original_text?`<div class="why" title="${esc(p.original_text)}">translated${p.lang?' · '+esc(p.lang):''}</div>`:''}</div>
          <div class="foot"><a class="go" href="${esc(p.url)}" target="_blank" rel="noopener">open on X</a></div>
        </article>`).join('')}</div>`
      : '<div class="empty">No news posts to show.</div>');
}

function renderHeader(){
  const posts = (D.posts||[]).length;
  const tradersLive = (D.traders||[]).filter(t => t.posts>0).length;
  const calls = (D.calls||[]).length;
  const hist = D.history_days || 0;
  const newsN = mediaPosts().length;
  document.getElementById('kpis').innerHTML =
    `<div class="kpi"><div class="k">Posts</div><div class="v">${posts}</div></div>`+
    `<div class="kpi"><div class="k">Traders live</div><div class="v">${tradersLive}<span style="color:var(--dim);font-size:11px;font-weight:400">/ ${(D.traders||[]).length}</span></div></div>`+
    (newsN?`<div class="kpi"><div class="k">News posts</div><div class="v">${newsN}</div></div>`:'')+
    `<div class="kpi"><div class="k">Calls</div><div class="v">${calls}</div></div>`+
    (function(){
      const scored=(D.calls||[]).filter(c=>c.aligned===true||c.aligned===false);
      const hits=scored.filter(c=>c.aligned===true).length;
      const rate=scored.length?(hits/scored.length*100):null;
      const col=rate==null?'var(--txt)':rate>=60?'var(--pos)':rate<=40?'var(--neg)':'var(--neu)';
      return `<div class="kpi"><div class="k">Call hit rate</div><div class="v" style="color:${col}">${rate==null?'—':rate.toFixed(0)+'%'}</div></div>`;
    })()+
    `<div class="kpi"><div class="k">History</div><div class="v">${hist}d</div></div>`;
  const t = new Date(D.generated_at);
  const u = document.getElementById('upd');
  u.innerHTML = `<span class="dot"></span>UPDATED ${ago(D.generated_at).toUpperCase()} · ${esc(taipei(D.generated_at))} TAIPEI`;
  u.title = D.source_note || '';
  const hb = document.getElementById('hist-banner');
  if (D.history_short){
    hb.hidden = false;
    hb.textContent = `History is short — ${hist} day${hist===1?'':'s'} so far (from ${D.history_start||'today'}). The trend panel will fill in as the 2-hour shift catcher writes a snapshot each day.`;
  } else hb.hidden = true;
  const px = document.getElementById('px-note');
  if (D.price){
    px.hidden = false;
    const fails = (D.price.failures||[]).length;
    px.textContent = (D.price.source||'') + ' ' + (D.price.disclaimer||'') + (fails? ` ${fails} symbol${fails>1?'s':''} failed and show n/a.` : '');
  }
  document.getElementById('foot').innerHTML =
    `${esc(D.source_note||'')} Prices: ${esc((D.price&&D.price.disclaimer)||'informal, not a track record.')} ` +
    `Times are shown in Asia/Taipei. Edit trader and media names in <code>../accounts.json</code> (tag outlets <code>category: media</code>); this page rebuilds with the desk via <code>./refresh.sh</code> or <code>python3 traders-analysis/analyze.py</code>.`;
}

function renderGroups(){
  const g = document.getElementById('groups');
  const items = [['all','ALL'],['asia','TW / KR'],['us_index','US INDICES'],['sector','SECTORS'],['stock','STOCKS'],['crypto','CRYPTO'],['commodity','COMMODITIES'],['bonds','BONDS'],['fx','USD / FX']];
  g.innerHTML = items.map(([k,l]) => `<button data-g="${k}" class="${state.group===k?'on':''}">${l}</button>`).join('');
}

function renderAll(){
  renderHeader();
  renderPin();
  renderConsensus();
  renderMentions();
  renderHeat();
  renderTraders();
  renderTimeline();
  renderCalls();
  renderNews();
}

renderGroups();
document.getElementById('groups').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  state.group = b.dataset.g;
  [...e.currentTarget.children].forEach(x => x.classList.toggle('on', x===b));
  renderAll();
};
document.getElementById('leans').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  state.lean = b.dataset.lean;
  [...e.currentTarget.children].forEach(x => x.classList.toggle('on', x===b));
  renderAll();
};
document.getElementById('call-filt').onclick = e => {
  const b = e.target.closest('button'); if (!b) return;
  state.cf = b.dataset.cf;
  [...e.currentTarget.children].forEach(x => x.classList.toggle('on', x===b));
  renderCalls();
};
let tmr;
document.getElementById('sort').onclick = e => {
  const b = e.target.closest('button');
  if (!b) return;
  state.sort = b.dataset.sort;
  [...e.currentTarget.children].forEach(x => x.classList.toggle('on', x === b));
  renderAll();
};
document.getElementById('q').oninput = e => { clearTimeout(tmr); tmr=setTimeout(()=>{state.q=e.target.value;renderAll()},120); };
document.addEventListener('keydown', e => {
  const i = document.getElementById('q');
  if (e.key==='/' && document.activeElement!==i){ e.preventDefault(); i.focus(); }
  else if (e.key==='Escape' && document.activeElement===i){ i.value=''; state.q=''; renderAll(); i.blur(); }
});
fetch('data.json?'+Date.now()).then(r => { if(!r.ok) throw new Error(r.status+' '+r.statusText); return r.json(); }).then(d => { D=d; renderAll(); setInterval(renderHeader, 60000); })
  .catch(e => { document.querySelector('.wrap').innerHTML = '<div class="empty">Could not load data.json — '+esc(e)+'</div>'; });
