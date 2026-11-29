/* Gary's Celtic is followed from Martin's workspace, without changing manager context. */
const Rival = (() => {
  let payload, request=0, desk;
  const esc=escapeText, number=n=>Number.isFinite(n)?Number(n.toFixed(2)).toLocaleString('en-GB'):'—';
  function init(host){
    host.innerHTML='<div class="squad-desk"><aside class="table-sidebar" id="rivalFilters"></aside><div class="table-main"><h2>Gary’s Celtic</h2><p>Follow your rival’s squad. Your tactics, shortlist and transfer plan stay with Rangers.</p><p id="rivalStatus" role="status">Read No Marty No Party in FM27 to see Celtic.</p><div id="rivalSummary"></div><div class="table-scroll"><table id="rivalPlayers" data-sort-default="4"><thead><tr><th>Player</th><th>Positions</th><th>Age</th><th>CA</th><th>Meta</th><th>Potential Meta</th><th>PA</th><th>PA − CA</th><th>Wage / week</th><th>Contract expiry</th></tr></thead><tbody id="rivalRows"></tbody></table></div></div></div>';
    desk=FilterDesk.mount($('#rivalFilters'),{id:'celtic-watch',title:'Celtic squad',fields:FilterDesk.playerFields(),onChange:draw,quick:[{label:'Under 21',state:()=>({age:{max:21}})}],note:'All Celtic teams. Open a player to inspect his attributes or compare him with a Rangers player.'});
  }
  async function load(){
    const token=++request;$('#rivalStatus').textContent='Reading Celtic…';
    try{
      const response=await fetch('/api/rival'),data=await response.json();if(token!==request)return;
      if(!response.ok)throw Error(data.error||'Celtic could not be loaded.');payload=data;draw();
    }catch(error){if(token===request){payload=null;$('#rivalStatus').textContent=error.message;$('#rivalRows').replaceChildren();$('#rivalSummary').replaceChildren()}}
  }
  function draw(){
    if(!payload)return;const d=payload,rows=d.rows.filter(p=>desk.test(p,d.game_date));
    $('#rivalStatus').textContent=`${rows.length} of ${d.rows.length} Celtic players · Game date ${d.game_date} · Read ${new Date(d.captured*1000).toLocaleString('en-GB')}`;
    $('#rivalSummary').innerHTML=`<div class="workspace-metrics"><div class="tile"><div class="k">Rangers · top 11 Meta</div><div class="v">${formatMeta(d.rangers.top11_meta)}</div></div><div class="tile"><div class="k">Celtic · top 11 Meta</div><div class="v">${formatMeta(d.celtic.top11_meta)}</div></div><div class="tile"><div class="k">Celtic · PA 140+</div><div class="v">${d.celtic.high_potential}</div></div></div><p class="muted">Top 11 is the mean of each club’s 11 highest individual Meta scores across all teams; it is not a selected XI or match prediction. Potential Meta estimates the score at full PA for the same position as current Meta. Session development for both clubs is under Sessions.</p>`;
    $('#rivalRows').innerHTML=rows.map(p=>`<tr><td><button class="text-button" data-rival-player="${esc(p.addr)}">${esc(p.name)}</button></td><td>${esc(Object.entries(p.positions).filter(([,n])=>n>=15).map(([pos])=>pos).join(' / ')||'—')}</td><td>${number(p.age)}</td><td>${number(p.ca)}</td><td data-sort-value="${p.meta??''}">${formatMeta(p.meta)}</td><td data-sort-value="${p.potential_meta??''}">${formatMeta(p.potential_meta)}</td><td>${number(p.pa)}</td><td>${number(p.headroom)}</td><td>${p.wage==null?'—':'£'+number(p.wage)}</td><td>${esc(p.expiry||'—')}</td></tr>`).join('')||'<tr><td colspan="10">No Celtic players match these filters.</td></tr>';
    $('#rivalRows').querySelectorAll('[data-rival-player]').forEach(b=>b.onclick=()=>openPlayer(b.dataset.rivalPlayer));
  }
  return {init,load};
})();
