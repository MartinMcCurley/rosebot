/* Session numbers follow Martin and Gary's play nights, never refresh counts. */
const Sessions = (() => {
  let payload, request=0, busy=false, selected, baseline, club='rangers';
  let draft='',offset=0,sort='name',direction='asc',staffClub='rangers',filterTimer;
  const paged=()=>['world','staff'].includes(club);
  const sessionLabel=n=>n===0?'Staff reference':`Session ${n}`;
  const esc=escapeText;
  const num=n=>Number.isFinite(n)?Number(n.toFixed(2)).toLocaleString('en-GB'):'—';
  const change=n=>Number.isFinite(n)?(n>0?'+':'')+num(n):'—';
  const metaChange=n=>Number.isFinite(n)?(n>=0.05?'+':'')+formatMeta(n):'—';
  const date=s=>s?new Date(s+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):'Unknown';
  const captured=s=>s?new Date(s*1000).toLocaleString('en-GB'):'No capture yet';
  async function load(){
    const token=++request;
    try{
      const filters=Workspace.historyFilters();
      const q=new URLSearchParams({club,...(paged()?{offset,sort,direction,search:filters.search||'',kind:filters.kind||'',staff_club:club==='staff'?staffClub:''}:{})});if(selected!=null)q.set('selected',selected);if(baseline!=null)q.set('baseline',baseline);
      const response=await fetch('/api/sessions?'+q), data=await response.json();
      if(token!==request)return;
      if(!response.ok)throw Error(data.error||'Could not load sessions.');
      payload=data;draw();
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
      ++request;payload=data;selected=data.selected;baseline=undefined;draft='';
      if(club!=='rangers')await load();else draw();
      if(data.staff_warning){Workspace.notice(data.staff_warning+' Player snapshots were saved.');return}
      Workspace.notice(kind==='finish'?'Session saved and finished. Its endpoint is preserved.':kind==='start'?`Session ${data.active} started. Save snapshots as you play, then finish the session.`:'Session snapshot saved.');
    }catch(error){Workspace.notice(error.message)}finally{busy=false;document.querySelectorAll('[data-session-action]').forEach(b=>b.disabled=false);if($('#sessionActionStatus'))$('#sessionActionStatus').textContent=''}
  }
  function draw(){
    if(!payload)return;
    const h=payload, current=h.sessions.find(s=>s.number===h.selected), active=h.sessions.find(s=>s.number===h.active);
    const earlier=h.sessions.filter(s=>s.number<h.selected), rows=paged()?h.rows:h.rows.filter(p=>Workspace.historyTest(p));
    const localToday=new Date();localToday.setMinutes(localToday.getMinutes()-localToday.getTimezoneOffset());
    $('#historyContent').innerHTML=`<p class="club-title">No Marty No Party · Rangers & Celtic</p><p>Martin — Rangers · Gary — Celtic · roughly weekly, around 12 hours together. Start a session when you actually play; updates never start one automatically.</p>
      <details class="session-controls workspace-card" ${active?'open':''}><summary>${active?`Session ${active.number} in progress`:`Start Session ${h.next_number} when you next play`}</summary><div class="session-form">
      ${!active?`<label>Play date <input id="sessionDate" type="date" min="2026-11-12" max="${localToday.toISOString().slice(0,10)}" value="${localToday.toISOString().slice(0,10)}"></label>`:''}
      <label>Session notes <textarea id="sessionNotes" maxlength="2000" placeholder="Results, signings, training decisions…">${esc(draft||active?.notes||'')}</textarea></label>
      <div class="action-row">${active?'<button class="btn ghost" data-session-action="capture">Save current snapshot</button><button class="btn" data-session-action="finish">Save & finish session</button>':`<button class="btn" data-session-action="start">Start Session ${h.next_number}</button>`}</div><p id="sessionActionStatus" role="status"></p><p class="muted">Saving reads both clubs and the PA 145+ world pool, and stores the latest local staff export (PA 170+, all Rangers/Celtic staff). Finish only when your play session is over; completed endpoints are kept permanently on this computer.</p></div></details>
      <div class="action-row"><label>Track <select id="sessionClub"><option value="rangers" ${club==='rangers'?'selected':''}>Rangers · Martin</option><option value="celtic" ${club==='celtic'?'selected':''}>Celtic · Gary</option><option value="world" ${club==='world'?'selected':''}>World · PA 145+</option><option value="staff" ${club==='staff'?'selected':''}>Staff · PA 170+ & both clubs</option></select></label><label>View session <select id="sessionSelected">${h.sessions.map(s=>`<option value="${s.number}" ${s.number===h.selected?'selected':''}>${sessionLabel(s.number)} · ${date(s.played_on)}${s.status==='active'?' · In progress':''}</option>`).join('')}</select></label>${earlier.length?`<label>Compare with <select id="sessionBaseline">${earlier.map(s=>`<option value="${s.number}" ${s.number===h.baseline?'selected':''}>${sessionLabel(s.number)} · ${date(s.played_on)}</option>`).join('')}</select></label>`:''}</div>
      <p><b>${sessionLabel(current.number)}</b> · ${current.number===0?'Recorded outside play sessions':'Played'} ${date(current.played_on)} · In-game ${esc(current.game_date||'not captured')} · ${current.status==='reference'?'Reference only':current.status==='active'?'In progress':'Completed'}</p>
      <p class="source-line">${esc(current.source||'No real snapshot available')} · Captured ${captured(current.captured)} · ${current.captures} saved snapshot${current.captures===1?'':'s'}${current.coverage?' · '+esc(current.coverage):''}${current.generated?' · Export generated '+esc(current.generated):''}</p>
      ${current.notes?`<p>${esc(current.notes)}</p>`:''}
      <p>${h.stale_source?'No newer staff export is available. Refresh FMSuperScout and save again during the active session; unchanged or older exports do not measure growth.':!current.captures?'No data has been saved for this session yet.':h.baseline_missing?'The earlier session has no real snapshot, so development cannot be calculated.':h.comparison_available?`Development from ${sessionLabel(h.baseline)} to ${sessionLabel(h.selected)}${current.status==='active'?' (so far)':''}.`:current.number===0?'This staff reference was recorded after Session 1. A newer export in your next session will show staff growth.':'Baseline recorded. A later session with a new snapshot will show development.'}</p>
      ${h.coverage_changed?'<p class="warning">Session 1 retained the first team only; later snapshots include all Rangers teams. A player newly tracked here may already have been at the club.</p>':''}
      <p class="muted">${club==='staff'?'Staff growth uses CA, PA and exported attributes on a 1–20 scale. Player Meta does not apply to staff.':''}</p><p class="muted" ${club==='staff'?'hidden':''}>Meta is the current community positional index. Development and growth % use the earlier session’s position and the same current weights at both endpoints. PA − CA is remaining ability headroom; it cannot predict future Meta. Attributes below use the stored 1–100 scale.</p>
      ${paged()?populationTable(h):`<p role="status">${rows.length} of ${h.rows.length} tracked players</p><div class="table-scroll"><table id="sessionDevelopment" data-sort-default="9"><thead><tr>${['Player','Status','CA','Δ CA','PA','Δ PA','PA − CA','CA / PA %','Meta','Meta development','Meta growth %'].map(t=>`<th>${t}</th>`).join('')}</tr></thead><tbody>${rows.map(p=>`<tr><td><button class="text-button" data-session-player="${esc(p.key)}">${esc(p.name)}</button></td><td>${esc(p.kind==='updated'?'Tracked':p.kind==='joined squad'?'Newly tracked':p.kind==='left squad'?'No longer tracked':'Baseline')}</td><td>${num(p.ca)}</td><td>${change(p.deltas.ca)}</td><td>${num(p.pa)}</td><td>${change(p.deltas.pa)}</td><td>${num(p.headroom)}</td><td>${num(p.potential_used)}</td><td data-sort-value="${p.meta??''}">${p.meta==null?`Incomplete<small>${esc(p.rating_model||"")}</small>`:formatMeta(p.meta)}</td><td data-sort-value="${p.meta_development??''}" title="${esc(p.comparison_position||'No earlier position')}">${metaChange(p.meta_development)}</td><td>${change(p.meta_growth_pct)}</td></tr>`).join('')||'<tr><td colspan="11">No players to show. Save a real snapshot or clear the filters.</td></tr>'}</tbody></table></div>`}
      <details><summary>Session log (${h.sessions.length})</summary><div class="table-scroll"><table><thead><tr><th>Session</th><th>Play date</th><th>Game date</th><th>Status</th><th>Elapsed hours</th><th>Captures</th></tr></thead><tbody>${h.sessions.map(s=>`<tr><td>${sessionLabel(s.number)}</td><td data-sort-value="${s.played_on}">${date(s.played_on)}</td><td>${esc(s.game_date||'—')}</td><td>${esc(s.status)}</td><td>${s.started?num(((s.ended??Date.now()/1000)-s.started)/3600):'—'}</td><td>${s.captures}</td></tr>`).join('')}</tbody></table></div></details>`;
    $('#sessionClub').onchange=e=>{club=e.target.value;selected=baseline=undefined;offset=0;sort='name';direction='asc';load()};
    $('#sessionNotes').oninput=e=>{draft=e.target.value};
    $('#sessionSelected').onchange=e=>{selected=Number(e.target.value);baseline=undefined;offset=0;load()};
    if($('#sessionBaseline'))$('#sessionBaseline').onchange=e=>{baseline=Number(e.target.value);offset=0;load()};
    document.querySelectorAll('[data-session-action]').forEach(b=>{b.disabled=busy;b.onclick=()=>action(b.dataset.sessionAction)});
    if(paged()){
      $('#growthPrevious').onclick=()=>{offset=Math.max(0,h.offset-100);load()};
      $('#growthNext').onclick=()=>{offset=h.offset+100;load()};
      if($('#growthStaffClub'))$('#growthStaffClub').onchange=e=>{staffClub=e.target.value;offset=0;load()};
      document.querySelectorAll('[data-growth-sort]').forEach(b=>b.onclick=()=>{const k=b.dataset.growthSort;direction=k===sort?(direction==='asc'?'desc':'asc'):['name','club','job'].includes(k)?'asc':'desc';sort=k;offset=0;load()});
    }
    document.querySelectorAll('[data-session-player]').forEach(b=>b.onclick=()=>detail(h.rows.find(p=>p.key===b.dataset.sessionPlayer)));
  }
  function populationTable(h){
    const cols=[['name',club==='staff'?'Staff member':'Player'],['club','Club'],...(club==='staff'?[['job','Role']]:[]),['ca','CA'],['delta_ca','Δ CA'],['pa','PA'],['delta_pa','Δ PA'],['headroom','PA − CA'],...(club==='staff'?[['attribute_gains','Attributes improved']]:[['meta','Meta'],['meta_development','Meta development']])];
    const cell=(p,k)=>k==='name'?`<button class="text-button" data-session-player="${esc(p.key)}">${esc(p.name)}</button>`:['club','job'].includes(k)?esc(p[k]||'Unattached'):k.startsWith('delta_')?change(p.deltas[k.slice(6)]):k==='meta_development'?metaChange(p[k]):k==='meta'?formatMeta(p[k]):num(p[k]);
    return `${club==='staff'?`<label>Staff group <select id="growthStaffClub"><option value="rangers" ${staffClub==='rangers'?'selected':''}>Rangers</option><option value="celtic" ${staffClub==='celtic'?'selected':''}>Celtic</option><option value="" ${staffClub===''?'selected':''}>All tracked staff</option></select></label>`:''}<p role="status">${h.total?`${h.offset+1}–${Math.min(h.offset+100,h.total)}`:'0'} of ${h.total.toLocaleString()} matches · ${h.population.toLocaleString()} tracked. Sorting and filters apply to the whole tracked population.</p><div class="table-scroll"><table id="growthTable" data-no-sort><thead><tr>${cols.map(([k,title])=>`<th aria-sort="${h.sort===k?(h.direction==='asc'?'ascending':'descending'):'none'}"><button class="table-sort-button" data-growth-sort="${k}">${title}${h.sort===k?(h.direction==='asc'?' ↑':' ↓'):''}</button></th>`).join('')}</tr></thead><tbody>${h.rows.map(p=>`<tr>${cols.map(([k])=>`<td>${cell(p,k)}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${cols.length}">No matching people in this snapshot.</td></tr>`}</tbody></table></div><div class="action-row"><button class="btn ghost" id="growthPrevious" ${h.offset===0?'disabled':''}>Previous</button><span>Page ${Math.floor(h.offset/100)+1} of ${Math.max(1,Math.ceil(h.total/100))}</span><button class="btn ghost" id="growthNext" ${h.offset+100>=h.total?'disabled':''}>Next</button></div>`;
  }
  function filter(){offset=0;if(paged()){clearTimeout(filterTimer);filterTimer=setTimeout(load,180)}else draw()}
  function detail(p){
    let dialog=$('#sessionPlayerDialog');if(!dialog){dialog=document.createElement('dialog');dialog.id='sessionPlayerDialog';dialog.className='workspace-dialog';dialog.setAttribute('aria-labelledby','sessionPlayerName');document.body.append(dialog)}
    dialog.innerHTML=`<div class="dialog-title"><h2 id="sessionPlayerName">${p.entity==='staff'?esc(p.name):playerLink(p,true)} · development</h2><button class="btn ghost" data-close>Close</button></div><p ${p.entity==='staff'?'hidden':''}>Meta development at ${esc(p.comparison_position||p.meta_position||'unknown position')}: ${metaChange(p.meta_development)} points (${change(p.meta_growth_pct)}%). PA headroom: ${num(p.headroom)}. No future Meta is assumed.</p><div class="table-scroll"><table><thead><tr><th>Session</th><th>Game date</th><th>CA</th><th>PA</th><th>PA − CA</th>${p.entity==='staff'?'':'<th>Best Meta</th>'}</tr></thead><tbody>${p.trajectory.map(t=>`<tr><td>${sessionLabel(t.session)}</td><td>${esc(t.game_date)}</td><td>${num(t.ca)}</td><td>${num(t.pa)}</td><td>${num(t.headroom)}</td>${p.entity==='staff'?'':`<td>${formatMeta(t.meta)}</td>`}</tr>`).join('')}</tbody></table></div><p>${esc(p.club||'')}${p.job?' · '+esc(p.job):''}</p><h3>Attribute changes</h3><div class="table-scroll"><table><thead><tr><th>Attribute</th><th>Before / ${p.entity==='staff'?20:100}</th><th>After / ${p.entity==='staff'?20:100}</th><th>Change</th></tr></thead><tbody>${Object.entries(p.attribute_changes).map(([name,a])=>`<tr><td>${esc(name)}</td><td>${num(a.before)}</td><td>${num(a.after)}</td><td>${a.before==null||a.after==null?'—':change(a.after-a.before)}</td></tr>`).join('')||'<tr><td colspan="4">No measured attribute changes for this comparison.</td></tr>'}</tbody></table></div>`;
    dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  }
  return {load,draw,filter};
})();
