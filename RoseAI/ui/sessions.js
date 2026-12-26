/* Session numbers follow Martin and Gary's play nights, never refresh counts. */
const Sessions = (() => {
  let payload, request=0, busy=false, selected, baseline, club='rangers';
  let draft=null,draftDate='',offset=0,sort='name',direction='asc',staffClub='rangers',filterTimer;
  const paged=()=>['world','staff'].includes(club);
  const sessionLabel=n=>n===0?'Staff reference':`Session ${n}`;
  const esc=escapeText;
  const statusLabel = kind => ({updated:'Tracked','joined squad':'Newly tracked','left squad':'No longer tracked',baseline:'Baseline'})[kind] || 'Unknown';
  const num=n=>Number.isFinite(n)?Number(n.toFixed(2)).toLocaleString('en-GB'):'—';
  const change=n=>Number.isFinite(n)?(n>0?'+':'')+num(n):'—';
  const metaChange=n=>Number.isFinite(n)?(n>=0.05?'+':'')+formatMeta(n):'—';
  const date=s=>s?new Date(s+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):'Unknown';
  const captured=s=>s?new Date(s*1000).toLocaleString('en-GB'):'No capture yet';
  async function load(resultsOnly=false){
    const token=++request;
    try{
      const filters=Workspace.historyFilters();
      const q=new URLSearchParams({club,...(paged()?{offset,sort,direction,search:filters.search||'',kind:filters.kind||'',staff_club:club==='staff'?staffClub:''}:{})});if(selected!=null)q.set('selected',selected);if(baseline!=null)q.set('baseline',baseline);
      const response=await fetch('/api/sessions?'+q), data=await response.json();
      if(token!==request)return;
      if(!response.ok)throw Error(data.error||'Could not load sessions.');
      const sameContext = payload && payload.club === data.club && payload.selected === data.selected &&
        payload.baseline === data.baseline && payload.active === data.active;
      payload=data;
      if (resultsOnly && sameContext) drawDevelopment(data); else draw();
    }catch(error){if(token===request)Workspace.notice(error.message)}
  }
  async function action(kind){
    if(busy)return;
    if(kind==='start' && !$('#sessionDate').reportValidity())return;
    const notes=$('#sessionNotes')?.value||'';
    busy=true;document.querySelectorAll('[data-session-action]').forEach(b=>b.disabled=true);
    $('#sessionActionStatus').textContent=kind==='start'?'Starting session…':'Reading Rangers and Celtic from FM and saving a real snapshot…';
    try{
      const response=await fetch('/api/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:kind,number:payload.active,played_on:$('#sessionDate')?.value,notes})});
      const data=await response.json();if(!response.ok)throw Error(data.error||'Session could not be saved.');
      ++request;payload=data;selected=data.selected;baseline=undefined;draft=null;draftDate='';
      if(club!=='rangers')await load();else draw();
      if(data.staff_warning){Workspace.notice(data.staff_warning+' Player snapshots were saved.');return}
      Workspace.notice(kind==='finish'?'Session saved and finished. Its endpoint is preserved.':kind==='start'?`Session ${data.active} started. Save snapshots as you play, then finish the session.`:'Session snapshot saved.');
    }catch(error){Workspace.notice(error.message)}finally{busy=false;document.querySelectorAll('[data-session-action]').forEach(b=>b.disabled=false);if($('#sessionActionStatus'))$('#sessionActionStatus').textContent=''}
  }
  function draw(){
    if(!payload)return;
    const h=payload, current=h.sessions.find(s=>s.number===h.selected), active=h.sessions.find(s=>s.number===h.active);
    const earlier=h.sessions.filter(s=>s.number<h.selected);
    const existingForm=$('#historyContent .session-controls');
    const formOpen=existingForm?.dataset.active === String(h.active) ? existingForm.open : !!active;
    const restoreFocus=$('#historyContent').contains(document.activeElement) ? document.activeElement.id : '';
    const localToday=new Date();localToday.setMinutes(localToday.getMinutes()-localToday.getTimezoneOffset());
    $('#historyContent').innerHTML=`<p class="club-title">No Marty No Party · Rangers & Celtic</p>
      <details class="session-controls workspace-card" data-active="${esc(String(h.active))}" ${formOpen?'open':''}><summary>${active?`Session ${active.number} in progress`:`Start Session ${h.next_number}`}</summary><div class="session-form">
      ${!active?`<label>Play date <input id="sessionDate" type="date" min="2026-11-12" max="${localToday.toISOString().slice(0,10)}" value="${esc(draftDate || localToday.toISOString().slice(0,10))}"></label>`:''}
      <label>Session notes <textarea id="sessionNotes" maxlength="2000" placeholder="Results, signings, training decisions…">${esc(draft??active?.notes??'')}</textarea></label>
      <div class="action-row">${active?'<button class="btn ghost" data-session-action="capture">Save current snapshot</button><button class="btn" data-session-action="finish">Save & finish session</button>':`<button class="btn" data-session-action="start">Start Session ${h.next_number}</button>`}</div><p id="sessionActionStatus" role="status"></p><p class="muted">Snapshots cover both clubs, world players with PA 145+, and the local staff export (PA 170+ plus both clubs). Finishing the session locks its final snapshot.</p></div></details>
      <div class="desk-toolbar"><label class="desk-field">Population <select id="sessionClub"><option value="rangers" ${club==='rangers'?'selected':''}>Rangers · Martin</option><option value="celtic" ${club==='celtic'?'selected':''}>Celtic · Gary</option><option value="world" ${club==='world'?'selected':''}>World · PA 145+</option><option value="staff" ${club==='staff'?'selected':''}>Staff · PA 170+ & both clubs</option></select></label>${club==='staff'?`<label class="desk-field">Staff club <select id="growthStaffClub"><option value="rangers" ${staffClub==='rangers'?'selected':''}>Rangers</option><option value="celtic" ${staffClub==='celtic'?'selected':''}>Celtic</option><option value="" ${staffClub===''?'selected':''}>All tracked staff</option></select></label>`:''}<label class="desk-field">View session <select id="sessionSelected">${h.sessions.map(s=>`<option value="${s.number}" ${s.number===h.selected?'selected':''}>${sessionLabel(s.number)} · ${date(s.played_on)}${s.status==='active'?' · In progress':''}</option>`).join('')}</select></label>${earlier.length?`<label class="desk-field">Compare with <select id="sessionBaseline">${earlier.map(s=>`<option value="${s.number}" ${s.number===h.baseline?'selected':''}>${sessionLabel(s.number)} · ${date(s.played_on)}</option>`).join('')}</select></label>`:''}</div>
      <p><b>${sessionLabel(current.number)}</b> · ${current.number===0?'Recorded outside play sessions':'Played'} ${date(current.played_on)} · In-game ${esc(current.game_date||'not captured')} · ${current.status==='reference'?'Reference only':current.status==='active'?'In progress':'Completed'}</p>
      <p class="source-line">${esc(current.source||'No real snapshot available')} · Captured ${captured(current.captured)} · ${current.captures} saved snapshot${current.captures===1?'':'s'}${current.coverage?' · '+esc(current.coverage):''}${current.generated?' · Export generated '+esc(current.generated):''}</p>
      ${current.notes?`<p>${esc(current.notes)}</p>`:''}
      <p>${h.stale_source?'No newer staff export is available. Refresh FMSuperScout and save again during the active session; unchanged or older exports do not measure growth.':!current.captures?'No data has been saved for this session yet.':h.baseline_missing?'The earlier session has no real snapshot, so development cannot be calculated.':h.comparison_available?`Development from ${sessionLabel(h.baseline)} to ${sessionLabel(h.selected)}${current.status==='active'?' (so far)':''}.`:current.number===0?'This staff reference was recorded after Session 1. A newer export in your next session will show staff growth.':'Baseline recorded. A later session with a new snapshot will show development.'}</p>
      ${h.coverage_changed?'<p class="warning">Session 1 covers the first team. Later snapshots include all Rangers teams. Newly tracked players may already have been at the club.</p>':''}`;
    drawDevelopment(h);
    $('#historyLogTitle').textContent = `Session log (${h.sessions.length})`;
    $('#historyLog').innerHTML=`<div class="table-scroll"><table data-column-view="session-log"><thead><tr><th data-column-key="session" data-column-required>Session</th><th data-column-key="play_date">Play date</th><th data-column-key="game_date">Game date</th><th class="text-cell" data-column-key="status">Status</th><th data-column-key="hours" data-column-optional>Elapsed hours</th><th data-column-key="captures">Captures</th></tr></thead><tbody>${h.sessions.map(s=>`<tr><td>${sessionLabel(s.number)}</td><td data-sort-value="${s.played_on}">${date(s.played_on)}</td><td>${esc(s.game_date||'—')}</td><td>${esc(s.status)}</td><td>${s.started?num(((s.ended??Date.now()/1000)-s.started)/3600):'—'}</td><td>${s.captures}</td></tr>`).join('')}</tbody></table></div>`;
    $('#sessionClub').onchange=e=>{club=e.target.value;selected=baseline=undefined;offset=0;sort='name';direction='asc';load()};
    if ($('#sessionDate')) $('#sessionDate').oninput=e=>{draftDate=e.target.value};
    $('#sessionNotes').oninput=e=>{draft=e.target.value};
    $('#sessionSelected').onchange=e=>{selected=Number(e.target.value);baseline=undefined;offset=0;load()};
    if($('#sessionBaseline'))$('#sessionBaseline').onchange=e=>{baseline=Number(e.target.value);offset=0;load()};
    document.querySelectorAll('[data-session-action]').forEach(b=>{b.disabled=busy;b.onclick=()=>action(b.dataset.sessionAction)});
    if($('#growthStaffClub'))$('#growthStaffClub').onchange=e=>{staffClub=e.target.value;offset=0;load()};
    if (restoreFocus) document.getElementById(restoreFocus)?.focus({preventScroll:true});
  }
  function drawDevelopment(h) {
    $('#historyDevelopment').innerHTML = paged() ? populationTable(h) : clubTable(h,h.rows.filter(p=>Workspace.historyTest(p)));
    if(paged()){
      $('#growthPrevious').onclick=()=>{offset=Math.max(0,h.offset-100);load(true)};
      $('#growthNext').onclick=()=>{offset=h.offset+100;load(true)};
      document.querySelectorAll('[data-growth-sort]').forEach(b=>b.onclick=()=>{const k=b.dataset.growthSort;direction=k===sort?(direction==='asc'?'desc':'asc'):['name','club','job','kind'].includes(k)?'asc':'desc';sort=k;offset=0;load(true)});
    }
    document.querySelectorAll('[data-session-player]').forEach(b=>b.onclick=()=>detail(h.rows.find(p=>p.key===b.dataset.sessionPlayer)));

  }
  function clubTable(h, rows) {
    const body = rows.map(p => {
      const status = statusLabel(p.kind);
      return `<tr>
        <td class="text-cell"><button class="text-button" data-session-player="${esc(p.key)}">${esc(p.name)}</button></td>
        <td data-sort-value="${p.meta_development??''}" title="${esc(p.comparison_position||'No earlier position')}">${metaChange(p.meta_development)}</td>
        <td data-sort-value="${p.meta??''}">${p.meta==null?`Incomplete<small>${esc(p.rating_model||'')}</small>`:formatMeta(p.meta)}</td>
        <td>${change(p.deltas.ca)}</td><td>${num(p.ca)}</td><td>${num(p.pa)}</td><td class="text-cell">${esc(status)}</td>
        <td>${change(p.meta_growth_pct)}</td><td>${change(p.deltas.pa)}</td><td>${num(p.headroom)}</td><td>${num(p.potential_used)}</td></tr>`;
    });
    return `<p role="status">${rows.length} of ${h.rows.length} tracked players</p><div class="table-scroll"><table id="sessionDevelopment" data-column-view="session-club-development" data-column-title="Club development columns" data-sort-default="${h.comparison_available ? 1 : 0}" data-sort-direction="${h.comparison_available ? 'desc' : 'asc'}">
      <thead><tr><th class="text-cell" data-column-key="name" data-column-required>Player</th><th data-column-key="meta_development" ${h.comparison_available?'':'data-column-optional'}>Raw Meta change</th><th data-column-key="meta">Raw Meta</th>
      <th data-column-key="delta_ca" ${h.comparison_available?'':'data-column-optional'}>Δ CA</th><th data-column-key="ca">CA</th><th data-column-key="pa">PA</th><th class="text-cell" data-column-key="status">Status</th>
      <th data-column-key="growth_pct" data-column-optional>Raw Meta growth %</th><th data-column-key="delta_pa" data-column-optional>Δ PA</th><th data-column-key="headroom" data-column-optional>PA − CA</th><th data-column-key="potential_used" data-column-optional>CA / PA %</th></tr></thead>
      <tbody>${body.join('')||'<tr><td colspan="11">No players match this snapshot and its filters.</td></tr>'}</tbody></table></div>`;
  }
  function populationTable(h){
    const cols=[['name',club==='staff'?'Staff member':'Player'],['club','Club'],
      ...(club==='staff'?[['job','Role'],['attribute_gains','Attributes improved']]:[['meta_development','Raw Meta change'],['meta','Raw Meta']]),
      ['delta_ca','Δ CA'],['ca','CA'],['pa','PA'],['kind','Status'],['delta_pa','Δ PA'],['headroom','PA − CA']];
    const textClass = k => ['name','club','job','kind'].includes(k) ? ' class="text-cell"' : '';
    const optional = new Set(['delta_pa','headroom',...(!h.comparison_available ? ['meta_development','attribute_gains','delta_ca'] : [])]);
    const cell=(p,k)=>k==='name'?`<button class="text-button" data-session-player="${esc(p.key)}">${esc(p.name)}</button>`:k==='kind'?esc(statusLabel(p.kind)):['club','job'].includes(k)?esc(p[k]||(k==='club'?'Unattached':'Unknown')):k.startsWith('delta_')?change(p.deltas[k.slice(6)]):k==='meta_development'?metaChange(p[k]):k==='meta'?formatMeta(p[k]):num(p[k]);
    return `<p role="status">${h.total?`${h.offset+1}–${Math.min(h.offset+100,h.total)}`:'0'} of ${h.total.toLocaleString()} matches · ${h.population.toLocaleString()} tracked.</p><div class="table-scroll"><table id="growthTable" data-no-sort data-column-view="session-development-${club}" data-column-title="${club==='staff'?'Staff':'World player'} development columns"><thead><tr>${cols.map(([k,title])=>`<th${textClass(k)} data-column-key="${k}" data-column-label="${title}"${k==='name'?' data-column-required':optional.has(k)?' data-column-optional':''} aria-sort="${h.sort===k?(h.direction==='asc'?'ascending':'descending'):'none'}"><button class="table-sort-button" data-growth-sort="${k}">${title}${h.sort===k?(h.direction==='asc'?' ↑':' ↓'):''}</button></th>`).join('')}</tr></thead><tbody>${h.rows.map(p=>`<tr>${cols.map(([k])=>`<td${textClass(k)}>${cell(p,k)}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${cols.length}">No matching people in this snapshot.</td></tr>`}</tbody></table></div><div class="action-row"><button class="btn ghost" id="growthPrevious" ${h.offset===0?'disabled':''}>Previous</button><span>Page ${Math.floor(h.offset/100)+1} of ${Math.max(1,Math.ceil(h.total/100))}</span><button class="btn ghost" id="growthNext" ${h.offset+100>=h.total?'disabled':''}>Next</button></div>`;
  }
  function filter(){
    offset=0;
    if (paged()) {
      clearTimeout(filterTimer);
      filterTimer=setTimeout(()=>load(true),180);
    } else if (payload?.club===club) drawDevelopment(payload);
  }
  function detail(p){
    let dialog=$('#sessionPlayerDialog');if(!dialog){dialog=document.createElement('dialog');dialog.id='sessionPlayerDialog';dialog.className='workspace-dialog';dialog.setAttribute('aria-labelledby','sessionPlayerName');document.body.append(dialog)}
    dialog.innerHTML=`<div class="dialog-title"><h2 id="sessionPlayerName">${p.entity==='staff'?esc(p.name):playerLink(p,true)} · development</h2><button class="btn ghost" data-close>Close</button></div><p ${p.entity==='staff'?'hidden':''}>Raw Meta changed by ${metaChange(p.meta_development)} points (${change(p.meta_growth_pct)}%) at ${esc(p.comparison_position||p.meta_position||'unknown position')}. PA headroom is ${num(p.headroom)}.</p><div class="table-scroll"><table><thead><tr><th>Session</th><th>Game date</th><th>CA</th><th>PA</th><th>PA − CA</th>${p.entity==='staff'?'':'<th>Best raw Meta</th>'}</tr></thead><tbody>${p.trajectory.map(t=>`<tr><td>${sessionLabel(t.session)}</td><td>${esc(t.game_date)}</td><td>${num(t.ca)}</td><td>${num(t.pa)}</td><td>${num(t.headroom)}</td>${p.entity==='staff'?'':`<td>${formatMeta(t.meta)}</td>`}</tr>`).join('')}</tbody></table></div><p>${esc(p.club||'')}${p.job?' · '+esc(p.job):''}</p><h3>Attribute changes</h3><div class="table-scroll"><table><thead><tr><th>Attribute</th><th>Before / ${p.entity==='staff'?20:100}</th><th>After / ${p.entity==='staff'?20:100}</th><th>Change</th></tr></thead><tbody>${Object.entries(p.attribute_changes).map(([name,a])=>`<tr><td>${esc(name)}</td><td>${num(a.before)}</td><td>${num(a.after)}</td><td>${a.before==null||a.after==null?'—':change(a.after-a.before)}</td></tr>`).join('')||'<tr><td colspan="4">No measured attribute changes for this comparison.</td></tr>'}</tbody></table></div>`;
    if (!paged()) {
      const host=document.createElement('div');
      dialog.querySelector('h3').before(host);
      const session=payload.sessions.find(item=>item.number===payload.selected);
      DevelopmentHistory.mount(host,{key:p.key,club,through:session?.game_date,position:p.meta_position});
    }
    dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  }
  return {load,draw,filter};
})();
