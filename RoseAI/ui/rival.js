/* Gary's Celtic is followed from Martin's workspace, without changing manager context. */
const Rival = (() => {
  let payload, request=0, desk;
  const esc=escapeText, number=n=>Number.isFinite(n)?Number(n.toFixed(2)).toLocaleString('en-GB'):'—';
  const columns = [
    ['player','Player','Player'],['positions','Positions','Player'],
    ['meta','Position Meta','Ratings'],['potential_meta','Potential Position Meta','Ratings'],['meta_position','Rated position','Ratings'],
    ['age','Age','Player'],['ca','CA','Ratings'],['pa','PA','Ratings'],
    ['headroom','PA − CA','Ratings',true],['wage','Wage / week (£)','Contract',true],['expiry','Contract expiry','Contract',true]
  ];
  function init(host){
    host.innerHTML=`<div id="rivalSummary" class="rival-overview"></div>
      <div class="squad-desk"><aside class="table-sidebar" id="rivalFilters"></aside><div class="table-main">
      <h2>Gary’s Celtic</h2><p id="rivalStatus" class="table-status" role="status">Read No Marty No Party in FM27 to see Celtic.</p>
      <div class="table-scroll"><table id="rivalPlayers" data-column-view="rival-squad" data-column-title="Celtic squad columns" data-sort-default="2"><thead><tr>
      ${columns.map(([key,label,group,optional])=>`<th scope="col" data-column-key="${key}" data-column-group="${group}" ${key==='player'?'data-column-required':''} ${optional?'data-column-optional':''}>${label}</th>`).join('')}
      </tr></thead><tbody id="rivalRows"></tbody></table></div></div></div>`;
    const fields=FilterDesk.playerFields('Position Meta').map(field=>field.key==='search' ? {...field,label:'Player name'} : field);
    fields.push(FilterDesk.range('potential_meta','Potential Position Meta'));
    const sidebar=$('#rivalFilters');
    desk=FilterDesk.mount(sidebar,{id:'celtic-watch',title:'Squad filters',fields,onChange:draw,
      quick:[{label:'Age 21 or younger',state:()=>({age:{max:21}})}]});
    FilterDesk.mobilePanel(sidebar,'celtic-watch');
  }
  async function load(){
    const token=++request;$('#rivalStatus').textContent='Reading Celtic…';
    try{
      const response=await fetch('/api/rival'),data=await response.json();if(token!==request)return;
      if(!response.ok)throw Error(data.error||'Celtic could not be loaded.');payload=data;draw();
    }catch(error){if(token===request){payload=null;$('#rivalStatus').textContent=error.message;$('#rivalRows').replaceChildren();$('#rivalSummary').replaceChildren()}}
  }
  function draw(){
    if(!payload)return;
    const d=payload,rows=d.rows.filter(p=>desk.test({...p,club:''},d.game_date));
    $('#rivalStatus').textContent=`${rows.length} of ${d.rows.length} Celtic players · Game date ${d.game_date} · Read ${new Date(d.captured*1000).toLocaleString('en-GB')}`;
    $('#rivalSummary').innerHTML=`<div class="workspace-metrics"><div class="tile"><div class="k">Rangers · top 11 average Position Meta</div><div class="v">${formatMeta(d.rangers.top11_meta)}</div></div><div class="tile"><div class="k">Celtic · top 11 average Position Meta</div><div class="v">${formatMeta(d.celtic.top11_meta)}</div></div><div class="tile"><div class="k">Celtic · PA 140+</div><div class="v">${d.celtic.high_potential}</div></div></div>`;
    $('#rivalRows').innerHTML=rows.map(p=>`<tr><td><button class="text-button" data-rival-player="${esc(p.addr)}">${esc(p.name)}</button></td>
      <td>${esc(Object.entries(p.positions).filter(([pos,n])=>n>=(pos==='GK'?20:15)).map(([pos])=>pos).join(' / ')||'—')}</td>
      <td data-sort-value="${p.meta??''}">${formatMeta(p.meta)}</td><td data-sort-value="${p.potential_meta??''}">${formatMeta(p.potential_meta)}</td><td>${esc(p.meta_position||'—')}</td>
      <td>${number(p.age)}</td><td>${number(p.ca)}</td><td>${number(p.pa)}</td><td>${number(p.headroom)}</td><td>${p.wage==null?'—':'£'+number(p.wage)}</td><td>${esc(p.expiry||'—')}</td></tr>`).join('')
      || `<tr><td colspan="${columns.length}">No Celtic players match these filters.</td></tr>`;
    $('#rivalRows').querySelectorAll('[data-rival-player]').forEach(b=>b.onclick=()=>openPlayer(b.dataset.rivalPlayer));
  }
  return {init,load};
})();
