/* Persistent career decisions, kept separate from facts read from the game. */
const Workspace = window.Workspace = (() => {
  const STORAGE='rosebot.workspace.v2';
  let saved;
  try { saved=JSON.parse(localStorage.getItem(STORAGE)||'{}'); } catch { saved={}; }
  if(!saved || typeof saved!=='object' || Array.isArray(saved)) saved={};
  saved.preferences ||= {}; saved.careers ||= {};
  let planRequest=0, currentView='squad';
  const desks={};
  const sharedCareer = CAREER.id === 'rangers';
  const tabs = {squad:CAREER.club, staff:'Staff', search:'Search', tactics:'Tactics', recruitment:'Recruitment', shortlist:'Shortlist', ...(sharedCareer ? {history:'Sessions', celtic:'Celtic', experiments:'Experiments'} : {})};
  const esc=escapeText;
  const cash=n=>n==null?'Unknown':new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:0}).format(n);
  const e=(tag,cls,html)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(html!=null)n.innerHTML=html;return n};
  function persist(){try{localStorage.setItem(STORAGE,JSON.stringify(saved))}catch{notice('Workspace changes could not be saved. Free browser storage before closing this page.')}}
  function scope(){return `${CAREER.manager}:FM27:${CAREER.club}`}
  // Copy Martin's existing Rangers decisions once; retain the legacy storage untouched.
  if(sharedCareer && !saved.careers[scope()]){
    const legacy=['No Marty No Party:FM27:Ranger','Default career:FM27:Ranger','Default career:FM27:Rangers'].find(k=>saved.careers[k]);
    if(legacy)saved.careers[scope()]=JSON.parse(JSON.stringify(saved.careers[legacy]));
  }
  function data(){return saved.careers[scope()] ||= {tactics:{},shortlist:[],dismissed:{},compare:[],plan:[],reserve:0,includeSales:false}}
  function tacticKey(){return $('#mtac').value||data().tactic||'default'}
  function positionSort(slotId) {
    const tactic = STATE.analysis?.tactic_index ?? 'default';
    return data().positionSorts?.[tactic]?.[slotId] || 'default';
  }
  function setPositionSort(slotId, mode) {
    if (!STATE.analysis) return;
    const tactic = STATE.analysis.tactic_index ?? 'default';
    const sorts = data().positionSorts ||= {};
    const slots = sorts[tactic] ||= {};
    if (mode==='default') delete slots[slotId];
    else slots[slotId] = mode;
    persist();
    SquadBoard.refreshPositionLists(slotId);
  }
  function controls(){return data().tactics[tacticKey()] ||= {pins:{},backups:{},excluded:[]}}
  function notice(message){$('#workspaceNotice').textContent=message;$('#workspaceNotice').hidden=!message}
  function analysisError(message){notice(message);const c=controls();if(Object.keys(c.pins).length||Object.keys(c.backups).length||c.excluded.length){const reset=e('button','btn ghost','Clear saved selection decisions and retry');reset.onclick=()=>{data().tactics[tacticKey()]={pins:{},backups:{},excluded:[]};persist();$('#mgo').click()};$('#workspaceNotice').append(document.createTextNode(' '),reset)}}
  function savePreferences(){
    saved.preferences={...saved.preferences,theme:document.documentElement.dataset.theme,pitchRatingMode:STATE.pitchRatingMode,
      career:CAREER.manager,model:$('#ratingModel').value,club:$('#mteam').selectedOptions[0]?.dataset.club||saved.preferences.club,
      filters:STATE.rows ? {position:$('#fpos').value,age:$('#fage').value,ability:$('#fca').value,search:$('#fuid').value,details:$('#moreColumns').checked,sort:STATE.sort} : (saved.preferences.filters||{})};
    persist();
  }
  function restoreFilters(){const f=saved.preferences.filters||{};for(const [id,value] of [['fpos',f.position],['fage',f.age],['fca',f.ability],['fuid',f.search]])if(value!=null)$('#'+id).value=value;$('#moreColumns').checked=!!f.details;STATE.sort=f.sort||'meta'}
  function restoreTactic(){
    const d=data();
    if(sharedCareer && CAREER.defaultTactic && d.defaultTactic!==CAREER.defaultTactic){
      d.defaultTactic=d.tactic=CAREER.defaultTactic;
      delete d.tacticName;
      d.tactics[d.tactic] ||= {pins:{},backups:{},excluded:[]};
      persist();
    }
    const t=data().tactic;if(t)$('#mtac').replaceChildren(new Option(data().tacticName||t,t));
  }
  function resetPending(){STATE.analysisRequest=(STATE.analysisRequest||0)+1;STATE.playerRequest=(STATE.playerRequest||0)+1;STATE.analysis=null;STATE.pitchAnalysis=null;planRequest++;SquadBoard.clear();$('#clubSquad').replaceChildren();$('#filteredAnalysis').replaceChildren();$('#drawer').classList.remove('open');$('#candidateDialog').close();$('#dismissDialog').returnValue='cancel';$('#dismissDialog').close();$('#overviewContent').textContent='Analyse this club to see its squad and budget.';for(const id of ['clubRecruitment','targetCards','mout','squadTools','transferPlan','shortlistContent','comparisonContent','dismissedContent','historyContent'])$('#'+id)?.replaceChildren();notice('');renderSaved();}
  function analysisQuery(){savePreferences();return '&'+new URLSearchParams({controls:JSON.stringify(controls()),model:$('#ratingModel').value,career:CAREER.manager})}
  function changeView(name){
    const previousView=currentView;
    currentView=Object.hasOwn(tabs,name)?name:'squad';
    if(previousView!==currentView)window.scrollTo(0,0);
    document.querySelectorAll('.workspace-view').forEach(n=>n.hidden=n.dataset.view!==currentView);
    document.querySelectorAll('[data-nav]').forEach(n=>{n.classList.toggle('on',n.dataset.nav===currentView);n.setAttribute('aria-current',n.dataset.nav===currentView?'page':'false')});
    if(STATE.status){
      $('.app-setup').hidden=!STATE.status.attached;
      if(!STATE.status.attached){$('#dash').hidden=!['staff','history','celtic','experiments'].includes(currentView);$('#splash').hidden=['staff','history','celtic','experiments'].includes(currentView);}
    }
    savePreferences();
    if(currentView==='shortlist')renderSaved();
    if(currentView==='staff')(sharedCareer ? Coaching : Staff).load();
    if(currentView==='history')Sessions.load();
    if(currentView==='celtic')Rival.load();
    if(currentView==='experiments')Experiments.show();
  }
  function card(title,content=''){return e('section','workspace-card',`<h2>${esc(title)}</h2>${content}`)}
  function init(){
    const dash=$('#dash'),tiles=$('#tiles'),mcard=$('#mcard'),market=$('#feed').closest('.card'),chart=$('#chart').closest('.card'),search=$('#rows').closest('.card'),oldGrid=dash.querySelector('.grid');
    const nav=e('nav','workspace-nav');nav.setAttribute('aria-label','Workspace');nav.innerHTML=Object.entries(tabs).map(([key,label])=>`<button class="btn ghost" data-nav="${key}">${label}</button>`).join('');dash.prepend(nav);
    nav.querySelectorAll('button').forEach(b=>b.onclick=()=>changeView(b.dataset.nav));
    const notification=e('p','workspace-notice');notification.id='workspaceNotice';notification.hidden=true;notification.setAttribute('role','status');dash.prepend(notification);
    document.querySelector('.bar').insertBefore(nav,$('#attach'));
    const setupDetails=e('details','app-setup','<summary>Club, tactic & selection settings</summary>');mcard.before(setupDetails);setupDetails.append(mcard);
    const setup=e('div','workspace-settings',`<strong>${esc(CAREER.manager)} · ${esc(CAREER.club)}</strong><span>${sharedCareer?'Martin’s FM27 workspace · Gary manages Celtic':'Martin’s FM27 career'}</span><input id="ratingModel" type="hidden" value="matchlab">`);mcard.querySelector('.filters').before(setup);
    setup.insertAdjacentHTML('beforeend',`<label>Minimum outfield IP familiarity <select id="selectionMinimum">${Array.from({length:20},(_,i)=>`<option value="${i+1}" ${15===i+1?'selected':''}>${i+1}/20</option>`).join('')}</select></label><small>Club selection policy. Default 15/20. Goalkeepers require 20/20.</small>`);
    $('#selectionMinimum').onchange=async event=>{
      try {
        event.target.disabled=true;
        const response=await fetch('/api/selection-policy',{method:'POST',body:JSON.stringify({minimum:Number(event.target.value)})});
        if(!response.ok)throw Error((await response.json()).error);
        $('#mgo').click();
      } catch(error){notice(error.message);} finally {event.target.disabled=false;}
    };
    $('#mteam').hidden=true;$('#mteam').disabled=true;
    $('#ratingModel').value='matchlab';mcard.querySelector('h2').textContent=`${CAREER.club} tactics & analysis`;mcard.querySelector('.sub').textContent='Your configured tactic and selection decisions for No Marty No Party.';
    const views={};for(const name of Object.keys(tabs)){views[name]=e('div','workspace-view');views[name].dataset.view=name;dash.append(views[name]);}
    if(views.experiments) Experiments.init(views.experiments);
    STATE.pitchRatingMode = saved.preferences.pitchRatingMode === 'meta' ? 'meta' : 'ability';
    SquadBoard.init(views.squad);
    document.addEventListener('change', event => {
      const select = event.target.closest('select[data-position-sort]');
      if (select) setPositionSort(select.dataset.positionSort, select.value);
    });
    document.addEventListener('click', event => {
      const button = event.target.closest('button[data-sort-metric]');
      if (!button) return;
      const {positionSort:slotId, sortMetric} = button.dataset;
      setPositionSort(slotId, positionSort(slotId)===sortMetric ? 'default' : sortMetric);
    });
    document.addEventListener('click', event => {
      const button = event.target.closest('[data-pitch-ratings]');
      if (!button || button.dataset.pitchRatings===STATE.pitchRatingMode) return;
      STATE.pitchRatingMode = button.dataset.pitchRatings;
      document.querySelectorAll('[data-pitch-ratings]').forEach(b=>
        b.setAttribute('aria-pressed', String(b.dataset.pitchRatings===STATE.pitchRatingMode)));
      if (STATE.pitchAnalysis) {
        SquadBoard.render(STATE.pitchAnalysis);
        renderPitch();
      }
      savePreferences();
    });
    const analysis=card('Club analysis','<div id="overviewContent">Load your career to see the club analysis.</div><details class="roster-filters"><summary>Filter squad analysis</summary><aside id="analysisFilters" class="table-sidebar"></aside></details><div id="filteredAnalysis"></div>');
    analysis.id='clubAnalysis';
    views.squad.append(analysis);
    const diagnostics=e('details','workspace-card','<summary>Data source and diagnostics</summary>');diagnostics.append(tiles);views.squad.append(diagnostics);
    const decisions=e('details','workspace-card','<summary>Selection decisions: pin players, choose backups and mark unavailable</summary><div id="squadTools"></div>');decisions.id='selectionDecisions';views.tactics.append(decisions,$('#mout'));
    (sharedCareer ? Coaching : Staff).init(views.staff);
    if(views.celtic) Rival.init(views.celtic);
    views.recruitment.append(card('Recommended moves','<p class="muted">Estimates to investigate in FM. Saving a target or planning a move never changes your game.</p><div id="targetCards"></div>'),card('Transfer-window plan','<div id="transferPlan"></div>'),card('Squad and recruitment tables','<div id="clubRecruitment"></div>'),market,chart);
    views.shortlist.append(card('Saved targets','<div id="shortlistContent"></div>'),card('Compare players','<div id="comparisonContent"></div>'),card('Dismissed recommendations','<div id="dismissedContent"></div>'));
    views.search.append(search);views.history?.append(card('Sessions & player development','<div id="historyContent">Loading saved sessions…</div>'));oldGrid.remove();
    const candidate=e('dialog','workspace-dialog','<div class="dialog-title"><h2 id="candidateTitle">Position candidates</h2><button class="btn ghost" data-close>Close</button></div><div id="candidateContent"></div>');candidate.id='candidateDialog';candidate.setAttribute('aria-labelledby','candidateTitle');document.body.append(candidate);candidate.querySelector('[data-close]').onclick=()=>candidate.close();
    const dismiss=e('dialog','workspace-dialog','<form method="dialog"><h2>Dismiss recommendation</h2><p id="dismissName"></p><label>Reason <textarea id="dismissReason" maxlength="500" required placeholder="For example: wage demands too high"></textarea></label><div class="action-row"><button class="btn" value="save">Save reason</button><button class="btn ghost" value="cancel" formnovalidate>Cancel</button></div></form>');dismiss.id='dismissDialog';document.body.append(dismiss);
    dismiss.addEventListener('close',()=>{if(dismiss.returnValue==='save'){data().dismissed[dismiss.dataset.key]={name:dismiss.dataset.name,playerKey:dismiss.dataset.playerKey,uid:dismiss.dataset.uid,reason:$('#dismissReason').value.trim()};persist();renderRecommendations();renderSaved();}});
    $('#ratingModel').onchange=()=>{savePreferences();$('#mgo').click()};
    document.documentElement.dataset.theme=saved.preferences.theme||'dark';const label='Switch to '+(document.documentElement.dataset.theme==='dark'?'light':'dark')+' theme';$('#theme').title=label;$('#theme').setAttribute('aria-label',label);
    window.addEventListener('unhandledrejection',event=>notice('The request could not be completed. '+(event.reason?.message||'Please retry.')));
    initFilterViews();restoreFilters();changeView(currentView);
  }

  function playerQuick(){return [{label:'Under 21',state:()=>({age:{max:21}})},{label:'High potential',state:()=>({age:{max:21},pa:{min:140}})},{label:'End of contract',state:()=>({contract:'expiring'})}]}
  function initFilterViews(){
    const range=FilterDesk.range;
    const definitions={
      tactics:{title:'Find candidates',fields:[...FilterDesk.playerFields('IP Meta'),{key:'slot',label:'Tactical slot',type:'select',group:'Tactical fit',options:[]}],quick:playerQuick(),onChange:renderTacticCandidates,note:'Filters narrow the candidate table. Your complete formation stays visible below.'},
      recruitment:{title:'Recommendations',fields:[{key:'search',label:'Name or club',type:'text'},{key:'slot',label:'Tactical slot',type:'select',group:'Position',options:[]},{key:'kind',label:'Move',type:'select',group:'Availability',options:[['buy','Transfer'],['loan-in','Loan']]},range('fit','IP Meta'),range('value','Stored fee (£)',1e12,'Financial'),range('wage','Wage / week (£)',1e9,'Financial')],onChange:renderRecommendations,note:'Filters apply to recommended moves. The transfer plan and budget totals include every planned move.'},
      shortlist:{title:'Saved targets',fields:[...FilterDesk.playerFields(),range('value','Stored fee (£)',1e12,'Financial')],quick:playerQuick(),onChange:renderSaved,note:'Filters use the saved attributes. Current and Potential Meta share the loaded save’s world benchmark. Open a player to refresh their attributes.'},
      history:{title:'Player changes',fields:[{key:'search',label:'Name or club',type:'text'},{key:'kind',label:'Change',type:'select',group:'Change type',options:[['updated','Tracked'],['joined squad','Newly tracked'],['left squad','No longer tracked'],['baseline','Baseline']]}],onChange:()=>Sessions.filter(),note:'Compare saved sessions using raw Meta to measure attribute development.'}
    };
    for(const [id,config] of Object.entries(definitions)){
      const view=$(`[data-view="${id}"]`);
      if(!view) continue;
      const main=e('div','filter-results'),aside=e('aside','table-sidebar');
      main.append(...view.childNodes);view.append(aside,main);view.classList.add('filtered-view');desks[id]=FilterDesk.mount(aside,{id,...config});
    }
    desks.overview=FilterDesk.mount($('#analysisFilters'),{id:'overview',title:'Squad analysis',fields:FilterDesk.playerFields('IP Meta'),quick:playerQuick(),onChange:renderFilteredAnalysis});
    const candidateTable=card('Filtered candidates','<div id="tacticCandidates"></div>');$('#selectionDecisions').before(candidateTable);
  }
  function average(players, key){
    const values = players.map(p=>p[key]).filter(Number.isFinite);
    return values.length ? values.reduce((sum,v)=>sum+v,0) / values.length : null;
  }
  function renderFilteredAnalysis(){
    if(!STATE.analysis)return;
    const a=STATE.analysis, all=a.club_squad||[], rows=all.filter(p=>desks.overview.test(p,a.game_date));
    const labels = {WBL:'LWB', WBR:'RWB', DCL:'CBL', DC:'CB', DCR:'CBR'};
    const lines = {GK:0, DL:1, WBL:1, DC:1, DR:1, WBR:1, DM:2, ML:3, MC:3, MR:3,
                   AML:4, AMC:4, AMR:4, ST:5};
    const order = [...a.shape].sort((a,b) =>
      lines[a.phase_positions[0]] - lines[b.phase_positions[0]] || a.x_ip - b.x_ip
    ).map(s=>s.slot);
    const groups = new Map(order.map(pos=>[pos,[]]));
    for (const p of rows) {
      const pos = p.meta_position || 'Unassigned';
      if (!groups.has(pos)) groups.set(pos,[]);
      groups.get(pos).push(p);
    }
    const ordered = [...groups.keys()].filter(pos=>pos!=='Unassigned').concat('Unassigned');
    const body = ordered.map((pos,index)=>{
      const players = groups.get(pos);
      if (!players?.length) return '';
      const metas = players.map(p=>p.meta).filter(Number.isFinite);
      const meta = metas.length ? Math.max(...metas) : null;
      const highest = players.reduce((best,p)=>(p.pa||0)>(best.pa||0)?p:best);
      const avgCA = average(players,'ca'), avgMeta = average(players,'meta');
      return `<tr><td data-sort-value="${index}">${esc(labels[pos]||pos)}</td><td>${players.length}</td>
        <td data-sort-value="${avgCA??''}">${formatMeta(avgCA)}</td><td data-sort-value="${avgMeta??''}">${formatMeta(avgMeta)}</td>
        <td data-sort-value="${meta??''}">${formatMeta(meta)}</td><td>${Math.max(...players.map(p=>p.ca||0))||'—'}</td><td>${playerLink(highest)}</td></tr>`;
    }).join('');
    const summary = rows.length===all.length ? '' : ` · Filtered average CA ${formatMeta(average(rows,'ca'))}`;
    $('#filteredAnalysis').innerHTML=`<h2>Filtered squad</h2>
      <p role="status"><strong>Whole squad average CA ${formatMeta(average(all,'ca'))}</strong> · ${rows.length} of ${all.length} club players${summary} · Average age ${formatMeta(average(rows,'age'))} · Average PA ${formatMeta(average(rows,'pa'))}</p>
      <div class="table-scroll"><table id="filteredSquadTable" data-sort-default="0" data-sort-direction="asc"><thead><tr><th>Rated slot</th><th>Players</th><th>Average CA</th><th>Average IP Meta</th><th>Best IP Meta</th><th>Best CA</th><th>Highest potential</th></tr></thead><tbody>${body||'<tr><td colspan="7">No players match these filters.</td></tr>'}</tbody></table></div>
      <p class="muted">Each player counts once, in their rated slot. Position averages use the players matching your filters. A dash means no rating is available.</p>`;
  }
  function renderTacticCandidates(){
    const a=STATE.analysis;if(!a)return;
    const slots=a.shape.map(s=>[s.slot,s.slot]);desks.tactics.options('slot',slots);desks.recruitment.options('slot',slots);
    const rows=Object.entries(a.candidates).flatMap(([slot,rs])=>rs.map(r=>({...a.club_squad?.find(p=>p.key===r.key),...r,slot,pitch_potential_meta:r.pitch_potential_meta}))).filter(r=>desks.tactics.test(r,a.game_date));
    $('#tacticCandidates').innerHTML=`<p role="status">${rows.length} player / slot matches. One player may qualify for several slots.</p><div class="table-scroll candidate-filter-scroll"><table><thead><tr><th>Player</th><th>Slot</th><th>Age</th><th>CA</th><th>PA</th><th>IP Meta</th><th>Potential Meta</th><th>Eligibility</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${playerLink(r)}</td><td><button class="text-button" data-candidate-slot="${esc(r.slot)}">${esc(r.slot)}</button>${strikerReference(r.phases?.[1], true)}</td><td>${r.age??'—'}</td><td>${r.ca>0?r.ca:'—'}</td><td>${r.pa>0&&r.pa<=200?r.pa:'—'}</td><td data-sort-value="${r.fit??''}">${formatMeta(r.fit, 'Incomplete')}</td><td data-sort-value="${r.pitch_potential_meta??''}">${formatMeta(r.pitch_potential_meta)}</td><td>${r.eligible?'Eligible':'Excluded'}</td></tr>`).join('')||'<tr><td colspan="8">No candidates match these filters.</td></tr>'}</tbody></table></div>`;
    $('#tacticCandidates').querySelectorAll('[data-candidate-slot]').forEach(b=>b.onclick=()=>showCandidates(b.dataset.candidateSlot));
  }

  function metric(label,value,note=''){return `<div class="tile"><div class="k">${esc(label)}</div><div class="v">${esc(value)}</div><div class="s">${esc(note)}</div></div>`}
  function render(){
    const a=STATE.analysis;if(!a)return;notice('');const d=data();
    if(!d.tactics[a.tactic_index]&&d.tactics.default)d.tactics[a.tactic_index]=d.tactics.default;
    d.tactic=a.tactic_index;d.tacticName=a.shape_name;
    const moved=$('#clubRecruitment');moved.replaceChildren();const division=$('#mout .division-grid');
    if(division){let n=division.nextSibling,instructions=false;while(n){const next=n.nextSibling;if(n.nodeType===1&&n.matches('h3')&&n.textContent.includes("Rose Bot's instructions"))instructions=true;if(!instructions)moved.append(n);else n.remove();n=next;}}
    const warnings=a.shape.filter(s=>s.explanation?.warnings?.length),expiring=a.squad.filter(p=>p.expiry&&(Date.parse(p.expiry)-Date.parse(a.game_date))/86400000<=180);
    $('#overviewContent').innerHTML=`<p class="club-title">${esc(a.club)} <span class="muted">${esc(a.game_date)} · ${esc(a.shape_name)}</span></p><div class="workspace-metrics">${metric('Transfer budget',cash(a.budget?.transfer_budget),'Read from the game')}${metric('Weekly wage room',cash(a.budget?.wage_headroom),'Before planned moves')}${metric('XI selected',`${a.depth.filled} / ${a.depth.slots}`,`${a.depth.covered} positions have cover`)}${metric('Suitability warnings',warnings.length,'Review flagged assignments')}</div><div class="overview-columns"><div><h3>Priority decisions</h3><ul>${a.depth.uncovered.map(s=>`<li>Review depth at <button class="text-button" data-slot="${esc(s)}">${esc(s)}</button>.</li>`).join('')||'<li>Every position has cover.</li>'}${warnings.map(s=>`<li>${playerLink(s)} at ${esc(s.slot)}: ${esc(s.explanation.warnings[0])}</li>`).join('')}</ul></div><div><h3>Contracts within six months</h3><ul>${expiring.map(p=>`<li>${playerLink(p)} · ${esc(p.expiry)}</li>`).join('')||'<li>No squad contracts in this window.</li>'}</ul></div></div><details><summary>How these scores are calculated</summary><p>${esc(a.selection_note)} The default minimum outfield IP familiarity is ${a.minimum_familiarity}/20. Goalkeepers require 20/20.</p><p>Both familiarity ratings appear in position details. A low out-of-possession rating prompts a suitability review.</p><details><summary>Match Lab source, weights and limitations</summary><p><a href="${esc(a.research_profile?.source||'')}" target="_blank" rel="noopener">Composite coefficients, post #41</a></p><p>${esc(a.research_profile?.method||'')}</p><p>${esc(a.research_profile?.limitations||'')}</p>${Object.entries(a.research_profile?.profiles||{}).map(([n,w])=>`<p><b>${esc(n)}</b>: ${Object.entries(w).map(([k,v])=>`${esc(k)} ${v}`).join(' · ')}</p>`).join('')}</details></details>`;
    $('#overviewContent').querySelectorAll('[data-slot]').forEach(b=>b.onclick=()=>showCandidates(b.dataset.slot));
    SquadBoard.render(STATE.pitchAnalysis);renderClubSquad();renderFilteredAnalysis();renderTacticCandidates();renderSquad();renderRecommendations();renderPlan();renderSaved();savePreferences();changeView(currentView);
  }
  function renderClubSquad(){
    const a=STATE.analysis;
    const host=$('#clubSquad');
    host.innerHTML=`<details class="roster-filters"><summary>Filter players</summary><div class="table-sidebar"></div></details>
      <p id="clubSquadCount" role="status"></p>
      <p class="muted">Potential Meta estimates the score at full PA for the player’s current best position, shown beside the estimate.</p>
      <div class="table-scroll club-squad-scroll" tabindex="0" role="region" aria-label="All club players">
      <table id="clubRosterTable" class="club-squad-table" data-sort-default="4"><caption class="sr-only">Club players by tactical slot, ability, IP Meta and Potential Meta</caption>
      <thead><tr><th>Player</th><th>Rated at</th><th>CA</th><th>PA</th><th>IP Meta</th><th>Potential Meta</th><th>Selection</th><th>Age</th><th>Positions</th><th>Wage / week</th></tr></thead>
      <tbody id="clubSquadRows"></tbody></table></div>`;
    const sidebar=host.querySelector('.table-sidebar');
    const assigned=new Map();
    for(const slot of a.shape){
      slot.choices.forEach((p,i)=>{
        if(p)assigned.set(p.addr,{slot,tier:i});
      });
    }
    const players=a.club_squad;
    function draw(){
      const rows=players.filter(p=>desks.squad.test({...p,selection:[p.selected_team?'selected':'other',assigned.get(p.addr)?.tier===0?'xi':'outside']},a.game_date));
      $('#clubSquadCount').textContent=`Whole squad average CA ${formatMeta(average(players,'ca'))} · ${rows.length} of ${players.length} club players · ${players.filter(p=>p.selected_team).length} in selected team`;
      $('#clubSquadRows').innerHTML=rows.map(p=>{
        const pick=assigned.get(p.addr);
        const positions=Object.entries(p.positions||{}).filter(([,v])=>v>=15).map(([pos])=>pos).join(' / ')||'Unknown';
        const status=controls().excluded.includes(p.key)?'Marked unavailable':pick?`${SquadBoard.tiers[pick.tier]} · ${pick.slot.slot}`:'Outside depth chart';
        return `<tr><td>${playerLink(p)}</td><td>${esc(p.meta_position||'—')}</td><td>${p.ca??'—'}</td><td>${p.pa??'—'}</td><td data-sort-value="${p.meta??''}"><b>${formatMeta(p.meta)}</b></td><td data-sort-value="${p.potential_meta??''}">${formatMeta(p.potential_meta)} ${p.potential_meta!=null?`<span class="muted">${esc(p.potential_meta_position)}</span>`:''}</td><td>${esc(status)}</td><td>${p.age??'—'}</td><td>${esc(positions)}</td><td>${cash(p.wage)}</td></tr>`;
      }).join('')||'<tr><td colspan="10">No club players match these filters.</td></tr>';
    }
    desks.squad=FilterDesk.mount(sidebar,{id:'squad',title:'Players',fields:[...FilterDesk.playerFields('IP Meta'),{key:'selection',label:'Selection',type:'select',group:'Availability',options:[['selected','Selected team'],['other','Other club teams'],['xi','Starting XI'],['outside','Outside starting XI']]}],quick:playerQuick(),onChange:draw});
    draw();
  }
  function setPin(sid,kind,key){const c=controls();for(const group of ['pins','backups'])for(const slot of Object.keys(c[group]))if(c[group][slot]===key&&key)delete c[group][slot];if(key){c[kind][sid]=key;c.excluded=c.excluded.filter(k=>k!==key)}else delete c[kind][sid];persist();$('#mgo').click()}
  function renderSquad(){const a=STATE.analysis,c=controls();const opts=(sid,kind)=>'<option value="">Automatic selection</option>'+a.candidates[sid].filter(r=>r.eligible||c[kind][sid]===r.key).map(r=>`<option value="${esc(r.key)}" ${c[kind][sid]===r.key?'selected':''}>${esc(r.name)} · ${(formatMeta(r.fit, 'Incomplete'))}</option>`).join('');
    $('#squadTools').innerHTML=`<p>${esc(a.selection_note)}</p><p class="muted">Availability is your override; injuries and suspensions are not automatically detected.</p><div class="table-scroll"><table><thead><tr><th>Slot</th><th>Starter</th><th>Backup</th><th>Reasoning</th></tr></thead><tbody>${a.shape.map(s=>`<tr><td>${esc(s.slot)}<small>${esc(s.in_poss)} / ${esc(s.out_poss)}</small></td><td><select aria-label="Starter at ${esc(s.slot)}" data-pin="pins" data-slot="${esc(s.slot)}">${opts(s.slot,'pins')}</select><small>Selected: ${s.addr?playerLink(s):'Unassigned'}</small></td><td><select aria-label="Backup at ${esc(s.slot)}" data-pin="backups" data-slot="${esc(s.slot)}">${opts(s.slot,'backups')}</select><small>Selected: ${s.backup_addr?playerLink({name:s.backup,addr:s.backup_addr}):'Unassigned'}</small></td><td><button class="btn ghost" data-why="${esc(s.slot)}">Why / alternatives</button>${s.explanation?.warnings?.length?'<span class="tag loan">Suitability warning</span>':''}</td></tr>`).join('')}</tbody></table></div><details><summary>Unavailable players (${c.excluded.length})</summary><div class="availability-list">${a.squad.map(p=>`<div><input type="checkbox" aria-label="Mark ${esc(p.name)} unavailable" data-unavailable="${esc(p.key)}" ${c.excluded.includes(p.key)?'checked':''}> ${playerLink(p)}</div>`).join('')}</div></details><button class="btn ghost" id="resetSelection">Reset selection decisions</button>`;
    $('#selectionMinimum').value=String(a.minimum_familiarity);
    $('#squadTools').querySelectorAll('[data-pin]').forEach(s=>s.onchange=()=>setPin(s.dataset.slot,s.dataset.pin,s.value));$('#squadTools').querySelectorAll('[data-why]').forEach(b=>b.onclick=()=>showCandidates(b.dataset.why));
    $('#squadTools').querySelectorAll('[data-unavailable]').forEach(i=>i.onchange=()=>{const key=i.dataset.unavailable;c.excluded=c.excluded.filter(k=>k!==key);if(i.checked){c.excluded.push(key);for(const group of ['pins','backups'])for(const sid of Object.keys(c[group]))if(c[group][sid]===key)delete c[group][sid];}persist();$('#mgo').click()});
    $('#resetSelection').onclick=()=>{data().tactics[tacticKey()]={pins:{},backups:{},excluded:[]};persist();$('#mgo').click()};
  }
  function strikerReference(phase, showFamiliarity=false) {
    return phase && 'striker_meta' in phase
      ? `<small>${showFamiliarity?`SS · ST familiarity ${phase.familiarity}/20 · `:''}ST Meta ${formatMeta(phase.striker_meta, 'Incomplete')} · whole-match profile</small>` : '';
  }
  function phaseTable(r) {
    return `${r.role_breakdown?`<p>${esc(roleBreakdownText(r.role_breakdown))}</p>`:''}<table class="phase-scores"><thead><tr><th>Assignment</th><th>Position</th><th>Family</th><th>Familiarity</th></tr></thead><tbody>${r.phases.map((p,i)=>`<tr><td>${i?'Out of possession':'In possession · Meta'}</td><td>${esc(p.position)} · ${esc(p.role)}</td><td>${esc(p.profile)}${strikerReference(p)}</td><td>${p.familiarity}/20</td></tr>`).join('')}</tbody></table>`;
  }
  function showCandidates(sid,a=STATE.analysis){
    const candidates=a?.candidates[sid];
    if(!candidates)return;
    const slot=a.shape.find(s=>s.slot===sid), content=$('#candidateContent'), dialog=$('#candidateDialog');
    $('#candidateTitle').textContent=sid+' candidates';
    content.innerHTML=`${slot?.familiarity_rule?`<p>Minimum familiarity · ${esc(slot.familiarity_rule)}</p>`:''}
      ${slot?.foot_rule?`<p>${esc(slot.foot_rule)}</p>`:''}
      <p>Selections maximise the complete XI. A higher individual score may be used in another position. Backups are assigned after the XI.</p>
      <label>Sort by ${SquadBoard.positionSortControl(sid)}</label>
      <div class="candidate-list">${candidates.map(r=>`<details class="candidate-row" ${r.selected?'open':''}>
        <summary>${playerLink(r)} · CA ${r.ca>0&&r.ca<=200?r.ca:'—'} / PA ${r.pa>0&&r.pa<=200?r.pa:'—'} · Meta ${formatMeta(r.fit)} / Potential Meta ${formatMeta(r.pitch_potential_meta)}
        ${r.selected?'· Selected':r.assigned?'· Starts at '+esc(r.assigned):''} ${r.eligible?'':'· Excluded'}</summary>
        <p>${r.reasons.map(esc).join(' ')||'Eligible for this slot.'}</p>${r.warnings.map(w=>`<p class="warning">${esc(w)}</p>`).join('')}
        <div class="table-scroll">${phaseTable(r)}</div><div class="action-row"><button class="btn ghost" data-player="${esc(r.addr)}">Player details</button>
        ${r.eligible?`<button class="btn" data-pin-player="${esc(r.key)}">Pin at ${esc(sid)}</button>`:''}</div></details>`).join('')}</div>`;
    const list=content.querySelector('.candidate-list');
    const elements=new Map(candidates.map((r,i)=>[r,list.children[i]]));
    function sortList(mode){
      const ordered=[...candidates];
      SquadBoard.sortPositionPlayers(ordered,mode);
      list.append(...ordered.map(r=>elements.get(r)));
    }
    sortList(Workspace.positionSort(sid));
    content.querySelector('[data-position-sort]').onchange=event=>sortList(event.target.value);
    content.querySelectorAll('[data-player]').forEach(b=>b.onclick=()=>{dialog.close();openPlayer(b.dataset.player)});
    content.querySelectorAll('[data-pin-player]').forEach(b=>b.onclick=()=>{dialog.close();setPin(sid,'pins',b.dataset.pinPlayer)});
    dialog.showModal();
  }
  function compactPlayer(p){return {key:p.key,uid:p.uid,addr:p.addr,name:p.name,club:p.club,ca:p.ca,pa:p.pa,age:p.age,value:p.value,wage:p.wage,expiry:p.expiry,positions:p.positions,attributes:p.attributes,raw:p.raw,meta:p.meta,meta_scale:p.meta_scale,meta_snapshot:p.snapshot??p.meta_snapshot,slot_explanations:p.slot_explanations,model_version:p.research?.id??p.model_version,model:p.model??STATE.analysis?.model,tactic:p.tactic??STATE.analysis?.tactic_index,captured:p.captured??STATE.status?.game_date??''}}
  function storePlayer(p){const d=data(),item=compactPlayer(p),i=d.shortlist.findIndex(x=>x.key===p.key);if(i<0)d.shortlist.push(item);else d.shortlist[i]=item;persist();renderSaved();notice(p.name+' saved to your shortlist.')}
  function comparePlayer(p){const d=data();if(d.compare.some(x=>x.key===p.key))return;if(d.compare.length===3){notice('Remove a comparison before adding another player; up to three can be compared.');return}d.compare.push(compactPlayer(p));persist();renderSaved();notice(p.name+' added to comparison.')}
  async function fetchPlayer(addr){const originalScope=scope(),originalTactic=STATE.analysis?.tactic_index,query=new URLSearchParams({team:$('#mteam').value,tactic:$('#mtac').value,model:'matchlab'});const response=await fetch('/api/player/'+encodeURIComponent(addr)+'?'+query);const p=await response.json();if(originalScope!==scope())throw Error('The club or career changed. Select the player again.');if(!response.ok)throw Error(p.error||'Player unavailable');return {...p,model:query.get('model'),tactic:originalTactic,captured:STATE.status?.game_date||''}}
  function playerActions(p){const bar=e('div','player-actions','<button class="btn" data-save>Save target</button><button class="btn ghost" data-compare>Compare</button><button class="btn ghost" data-similar>Find similar</button><select aria-label="Planned move"><option value="buy">Buy</option><option value="loan-in">Loan in</option><option value="sell">Sell</option><option value="loan-out">Loan out</option></select><button class="btn ghost" data-plan>Add to plan</button>');$('#panel').children[0].after(bar);bar.querySelector('[data-save]').onclick=()=>storePlayer(p);bar.querySelector('[data-compare]').onclick=()=>comparePlayer(p);bar.querySelector('[data-similar]').onclick=()=>Scouting.findSimilar(p);bar.querySelector('[data-plan]').onclick=()=>addPlan(p,bar.querySelector('select').value);
    const explanation=e('details','player-explanation','<summary>Why this player is selected or excluded</summary>'+(p.slot_explanations||[]).map(r=>`<details><summary>${esc(r.slot)} · ${(formatMeta(r.fit, 'Incomplete'))} · ${r.eligible?'eligible':'excluded'}</summary>${r.foot_rule?`<p>${esc(r.foot_rule)}</p>`:''}<p>${r.reasons.map(esc).join(' ')||'Eligible for this slot.'}</p>${r.warnings.map(w=>`<p class="warning">${esc(w)}</p>`).join('')}<div class="table-scroll">${phaseTable(r)}</div></details>`).join(''));bar.after(explanation);
    for(const list of [data().shortlist,data().compare]){const i=list.findIndex(x=>x.key===p.key);if(i>=0)list[i]=compactPlayer(p)}persist();renderSaved();
  }
  function targets(){const a=STATE.analysis;if(!a)return [];return a.buys.flatMap(s=>[...(s.targets||[]).map(p=>({...p,slot:s.slot,kind:'buy'})),...(s.loan_targets||[]).map(p=>({...p,slot:s.slot,kind:'loan-in'}))])}
  function targetId(t){return `${t.uid}:${t.name}`}
  function renderRecommendations(){const available=targets().filter(t=>!data().dismissed[targetId(t)]&&(!desks.recruitment||desks.recruitment.test({...t,value:t.kind==='loan-in'?null:t.bid},STATE.analysis?.game_date)));$('#targetCards').innerHTML=`<div class="table-scroll"><table class="recruitment-table"><thead><tr><th>Player</th><th>Club</th><th>Slot</th><th>Move</th><th>IP Meta</th><th>Stored fee</th><th>Wage / wk</th><th>Actions</th></tr></thead><tbody>${available.map((t,i)=>`<tr><td><button class="text-button" data-target-open="${i}">${esc(t.name)}</button></td><td class="text-cell">${esc(t.club||'Unattached')}</td><td>${esc(t.slot)}${strikerReference(t.phases?.[1], true)}</td><td>${t.kind==='buy'?'Transfer':'Loan'}</td><td data-sort-value="${t.meta??''}">${formatMeta(t.meta, 'Incomplete')}</td><td>${cash(t.kind==='loan-in'?null:t.bid)}</td><td>${cash(t.wage)}</td><td><div class="action-row"><button class="btn ghost" data-target-save="${i}">Save</button><button class="btn" data-target-plan="${i}">Plan</button><button class="btn ghost" data-dismiss="${i}">Dismiss</button></div></td></tr>`).join('')||'<tr><td colspan="8">No remaining targets. Review saved targets or search the loaded players.</td></tr>'}</tbody></table></div><p class="muted">Interest, availability and negotiated costs need checking in FM. Loan fees and wage contributions are unknown.</p>`;
    const bind=(attr,fn)=>$('#targetCards').querySelectorAll('['+attr+']').forEach(b=>b.onclick=()=>fn(available[Number(b.getAttribute(attr))]));
    bind('data-target-open',t=>openPlayer(t.addr));bind('data-target-save',async t=>storePlayer(await fetchPlayer(t.addr)));bind('data-target-plan',async t=>addPlan(await fetchPlayer(t.addr),t.kind,t.bid));bind('data-dismiss',t=>{const dialog=$('#dismissDialog');dialog.dataset.key=targetId(t);dialog.dataset.name=t.name;dialog.dataset.playerKey=t.key||'';dialog.dataset.uid=t.uid||'';$('#dismissName').innerHTML=playerLink(t);$('#dismissReason').value='';dialog.returnValue='cancel';dialog.showModal()});
  }
  function addPlan(p,kind,bid){const d=data(),own=STATE.analysis?.squad.some(s=>s.key===p.key);if(own&&['buy','loan-in'].includes(kind)||!own&&['sell','loan-out'].includes(kind)){notice('Use departures for your own players, and purchases or loans in for external players.');return}if(d.plan.some(r=>r.key===p.key)){notice(p.name+' is already in the plan. Edit the existing move.');return}d.plan.push({key:p.key,name:p.name,kind,fee:kind.startsWith('loan')?null:(bid??p.value??null),wage:kind.startsWith('loan')?null:(p.wage??null)});persist();renderPlan();notice(p.name+' added to the transfer plan. Review fees and wages.')}
  function renderPlan(){const d=data();$('#transferPlan').innerHTML=`<p>Enter the planned fee and weekly wage commitment (or release for departures). Blank means unknown; zero means no cost. Enter loan fees and wage shares explicitly. Proposed departures are conditional.</p><div class="action-row"><label><input id="includeSales" type="checkbox" ${d.includeSales?'checked':''}> Include projected departures</label><label>Contingency (£) <input id="planReserve" type="number" min="0" step="1000" value="${d.reserve||0}"></label><label>Squad departure <select id="planDeparture"><option value="">Choose player</option>${(STATE.analysis?.squad||[]).map(p=>`<option value="${esc(p.addr)}">${esc(p.name)}</option>`).join('')}</select></label><button id="addDeparture" class="btn ghost">Add sale</button></div><div class="table-scroll"><table><thead><tr><th>Player</th><th>Move</th><th>Fee (£)</th><th>Weekly wage (£)</th><th></th></tr></thead><tbody>${d.plan.map((p,i)=>`<tr><td>${playerLink(p,true)}</td><td>${esc(p.kind)}</td><td><input aria-label="Fee for ${esc(p.name)}" data-amount="fee" data-index="${i}" type="number" min="0" value="${p.fee??''}" placeholder="Unknown"></td><td><input aria-label="Wage for ${esc(p.name)}" data-amount="wage" data-index="${i}" type="number" min="0" value="${p.wage??''}" placeholder="Unknown"></td><td><button class="btn ghost" data-remove-plan="${i}">Remove</button></td></tr>`).join('')||'<tr><td colspan="5">Add targets or squad departures to build a plan.</td></tr>'}</tbody></table></div><div id="planTotals" role="status"></div>`;
    $('#includeSales').onchange=()=>{d.includeSales=$('#includeSales').checked;persist();calculatePlan()};$('#planReserve').onchange=()=>{d.reserve=$('#planReserve').value===''?0:Number($('#planReserve').value);persist();calculatePlan()};
    $('#transferPlan').querySelectorAll('[data-amount]').forEach(i=>i.onchange=()=>{d.plan[Number(i.dataset.index)][i.dataset.amount]=i.value===''?null:Number(i.value);persist();calculatePlan()});$('#transferPlan').querySelectorAll('[data-remove-plan]').forEach(b=>b.onclick=()=>{d.plan.splice(Number(b.dataset.removePlan),1);persist();renderPlan()});$('#addDeparture').onclick=async()=>{if($('#planDeparture').value)addPlan(await fetchPlayer($('#planDeparture').value),'sell')};calculatePlan();
  }
  async function calculatePlan(){if(!STATE.analysis)return;const id=++planRequest,d=data();$('#planTotals').textContent='Calculating shared budget…';try{const response=await fetch('/api/plan?'+new URLSearchParams({team:$('#mteam').value,entries:JSON.stringify(d.plan),include_sales:d.includeSales,reserve:d.reserve||0}));const p=await response.json();if(id!==planRequest)return;if(!response.ok)throw Error(p.error);$('#planTotals').innerHTML=`<p class="plan-status ${p.status==='over budget'?'warning':''}">${esc(p.status)}${p.conditional?' · depends on projected departures':''}</p><div class="workspace-metrics">${metric('Remaining transfer budget',cash(p.remaining_fee))}${metric('Remaining weekly wages',cash(p.remaining_wage))}${metric('Planned incoming fees',cash(p.fees))}${metric('Projected departure receipts',cash(p.proceeds))}</div>${p.unknown.length?`<p class="warning">Incomplete costs: ${p.unknown.map(esc).join(', ')}.</p>`:''}<p class="muted">${esc(p.note)}</p>`}catch(error){if(id===planRequest)$('#planTotals').textContent=error.message}}
  function comparisonSlotRows(analysis, players, active) {
    return (analysis?.analysis_shape || []).map(slot => {
      const [id, role] = slot;
      const rule = analysis.shape.find(s => s.slot === id)?.foot_rule;
      const cells = players.map(player => {
        const ratings = active(player);
        const issue = ratings?.slot_foot_issues?.[id];
        if (issue) return `<td>Ineligible<small>${esc(issue)}</small></td>`;
        const value = ratings?.slot_scores?.[id];
        return `<td>${formatMeta(value, 'Incomplete')}</td>`;
      });
      return `<tr><td>${esc(id)} · ${esc(role)} IP Meta${rule?`<small>${esc(rule)}</small>`:''}</td>${cells.join('')}</tr>`;
    }).join('');
  }
  const snapshotScores = new WeakMap();
  let savedRequest = 0;
  async function renderSaved(){
    const request = ++savedRequest, d = data(), version = STATE.status?.meta_model || STATE.analysis?.research_profile?.id;
    const snapshot = STATE.status?.attached ? STATE.status.loaded_at : null;
    const analysis = STATE.analysis;
    const tactic = analysis?.tactic_document || null;
    const context = JSON.stringify([version, snapshot, analysis?.model_version, analysis?.minimum_familiarity,
      analysis?.team, analysis?.tactic_index, tactic]);
    const pending = [...new Set([...d.shortlist, ...d.compare])].filter(p=>snapshot!=null && snapshotScores.get(p)?.context!==context);
    try {
      for(let i=0;i<pending.length;i+=500){
        const batch=pending.slice(i,i+500);
        const response=await fetch('/api/snapshot-meta',{method:'POST',body:JSON.stringify({
          tactic, team:analysis?.team, tactic_index:analysis?.tactic_index,
          players:batch.map(p=>({raw:p.raw||{},positions:p.positions||{},ca:p.ca,pa:p.pa}))
        })});
        if(!response.ok)throw Error('Could not recalculate saved Meta.');
        const result=await response.json();
        if(request!==savedRequest)return;
        if(Number(result.snapshot)!==Number(snapshot))throw Error('The loaded save changed. Update Rosebot to refresh the benchmark for saved players.');
        batch.forEach((p,j)=>snapshotScores.set(p,{context,...result.rows[j]}));
      }
    }catch(error){if(request===savedRequest)notice(error.message);}
    if(request!==savedRequest)return;
    const active=p=>snapshot!=null && snapshotScores.get(p)?.context===context?snapshotScores.get(p):null;
    const visible=d.shortlist.map((p,i)=>({p,i})).filter(({p})=>!desks.shortlist||desks.shortlist.test({...p,meta:active(p)?.meta??null},STATE.analysis?.game_date));$('#shortlistContent').innerHTML=visible.length?`<div class="table-scroll"><table><thead><tr><th>Player</th><th>Club</th><th>Best Meta</th><th title="Estimated Meta at full PA in the same position">Potential Meta</th><th>CA / PA</th><th>Stored fee</th><th>Current wage</th><th>Actions</th></tr></thead><tbody>${visible.map(({p,i})=>`<tr><td>${playerLink(p,true)}<small>Saved ${esc(p.captured)} · ${esc(active(p)?.meta!=null?version:(p.model_version||(p.model==="matchlab"?"matchlab-13b-gd-v1":p.model)||"Unversioned historical snapshot"))}</small></td><td>${esc(p.club||'Unattached')}</td><td data-sort-value="${active(p)?.meta??''}">${formatMeta(active(p)?.meta, 'Incomplete')}<small>${esc(active(p)?.position||'')}</small></td><td data-sort-value="${active(p)?.potential_meta??''}">${formatMeta(active(p)?.potential_meta, 'Incomplete')}</td><td>${p.ca} / ${p.pa}</td><td>${cash(p.value)}</td><td>${cash(p.wage)}</td><td><div class="action-row"><button class="btn ghost" data-saved-open="${i}">Refresh / open</button><button class="btn ghost" data-saved-compare="${i}">Compare</button><button class="btn ghost" data-saved-remove="${i}">Remove</button></div></td></tr>`).join('')}</tbody></table></div>`:'<p>No saved targets match. Clear filters or save players from Search.</p>';
    const benchmarkNote = document.createElement('p');
    benchmarkNote.className = 'muted';
    benchmarkNote.textContent = snapshot!=null ? `Saved player attributes are rated against the world leaders in the loaded save (${STATE.status.game_date}). Each leader scores 99.`
      : 'Load a save to rate saved players against its world leaders.';
    if (d.shortlist.length) $('#shortlistContent').prepend(benchmarkNote);
    shortlistTools();
    $('#shortlistContent').querySelectorAll('[data-saved-open]').forEach(b=>b.onclick=()=>openSaved(d.shortlist[Number(b.dataset.savedOpen)]));$('#shortlistContent').querySelectorAll('[data-saved-compare]').forEach(b=>b.onclick=()=>comparePlayer(d.shortlist[Number(b.dataset.savedCompare)]));$('#shortlistContent').querySelectorAll('[data-saved-remove]').forEach(b=>b.onclick=()=>{d.shortlist.splice(Number(b.dataset.savedRemove),1);persist();renderSaved()});
    const fields=[['Snapshot date',p=>p.captured||'Unknown'],['Age',p=>p.age??'Unknown'],['3-year commitment (current wage)',p=>cash(ShortlistTools.commitment(p))],['Club',p=>p.club||'Unattached'],['CA',p=>p.ca],['PA',p=>p.pa],
      ['Meta position',p=>active(p)?.position||'Unknown'],['Current Meta',p=>formatMeta(active(p)?.meta,'Incomplete')],
      ['Potential Meta (at full PA)',p=>formatMeta(active(p)?.potential_meta,'Incomplete')],
      ['Stored fee',p=>cash(p.value)],['Weekly wage',p=>cash(p.wage)],['Contract',p=>p.expiry||'Unknown']],attributes=[...new Set(d.compare.flatMap(p=>Object.keys(p.attributes||{})))];
    $('#comparisonContent').innerHTML=`<div class="action-row"><label>Add an incumbent <select id="compareIncumbent"><option value="">Choose squad player</option>${(STATE.analysis?.squad||[]).map(p=>`<option value="${esc(p.addr)}">${esc(p.name)}</option>`).join('')}</select></label><button class="btn ghost" id="addIncumbent">Compare</button></div><p class="muted">The first player is the reference. Attribute differences are highlighted; lower injury proneness, dirtiness and controversy are preferred. Other attribute preferences depend on your tactic. Up to three players. Attributes come from each player's saved profile. ${esc(benchmarkNote.textContent)}</p>${d.compare.length?`<div class="table-scroll"><table class="comparison-table"><thead><tr><th>Measure</th>${d.compare.map((p,i)=>`<th>${playerLink(p,true)}<button class="text-button" data-remove-compare="${i}">Remove</button></th>`).join('')}</tr></thead><tbody>${fields.map(([name,fn])=>`<tr><td>${esc(name)}</td>${d.compare.map(p=>`<td>${esc(fn(p))}</td>`).join('')}</tr>`).join('')}${comparisonSlotRows(STATE.analysis, d.compare, active)}${attributes.map(k=>`<tr><td>${esc(k.replace(/([a-z])([A-Z])/g,'$1 $2'))}</td>${d.compare.map(p=>`<td class="${ShortlistTools.delta(p,d.compare[0],k)?.preferred?'comparison-preferred':''}">${p.attributes?.[k]??'Unknown'}${p!==d.compare[0]&&ShortlistTools.delta(p,d.compare[0],k)?.difference?`<small>${ShortlistTools.delta(p,d.compare[0],k).difference>0?'+':''}${ShortlistTools.delta(p,d.compare[0],k).difference} vs reference</small>`:''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'<p>Add an incumbent or use Compare in a player profile.</p>'}`;
    $('#addIncumbent').onclick=async()=>{if($('#compareIncumbent').value)comparePlayer(await fetchPlayer($('#compareIncumbent').value))};$('#comparisonContent').querySelectorAll('[data-remove-compare]').forEach(b=>b.onclick=()=>{d.compare.splice(Number(b.dataset.removeCompare),1);persist();renderSaved()});
    $('#dismissedContent').innerHTML=Object.entries(d.dismissed).map(([key,item])=>`<div class="dismissed-row"><p><b>${playerLink({...item,key:item.playerKey,uid:item.uid||key.split(':')[0]},true)}</b> · ${esc(item.reason)}</p><button class="btn ghost" data-restore="${esc(key)}">Restore</button></div>`).join('')||'<p>No dismissed recommendations.</p>';$('#dismissedContent').querySelectorAll('[data-restore]').forEach(b=>b.onclick=()=>{delete d.dismissed[b.dataset.restore];persist();renderRecommendations();renderSaved()});
  }
  async function addFromSearch(addr,kind){const p=await fetchPlayer(addr);if(kind==='compare')comparePlayer(p);else storePlayer(p)}
  function shortlistTools(){
    const bar=e('div','action-row','<button class="btn ghost" data-export>Export Rosebot shortlist</button><label class="btn ghost">Import Rosebot shortlist<input type="file" accept=".json,application/json" data-import aria-label="Import Rosebot shortlist"></label>');
    $('#shortlistContent').prepend(bar);
    bar.querySelector('[data-export]').onclick=()=>{try{
      const content=ShortlistTools.encode(data().shortlist,scope()),url=URL.createObjectURL(new Blob([content],{type:'application/json'}));
      const a=document.createElement('a');a.href=url;a.download='rosebot-shortlist.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }catch(error){notice(error.message)}};
    bar.querySelector('[data-import]').onchange=async event=>{const file=event.target.files[0],originalScope=scope();if(!file)return;try{
      if(file.size>2*1024*1024)throw Error('Shortlist exceeds the 2 MB limit.');
      const incoming=ShortlistTools.decode(await file.text());
      if(scope()!==originalScope)throw Error('The career or club changed. Import the file again.');
      const d=data(),known=new Set(d.shortlist.map(p=>p.key)),fresh=incoming.filter(p=>!known.has(p.key));
      if(d.shortlist.length+fresh.length>500)throw Error('Import would exceed 500 targets. Remove some targets first.');
      d.shortlist.push(...fresh);persist();renderSaved();notice(`Imported ${fresh.length} snapshots; skipped ${incoming.length-fresh.length} existing targets. Refresh profiles to verify them against this save. This format is not an FM shortlist.`);
    }catch(error){notice(error.message)}};
  }
  async function openSaved(p){try{await openPlayer('key:'+p.key)}catch(error){notice(error.message)}}
  return {experimentTargets:()=>data().shortlist,historyFilters:()=>desks.history?.state||{},historyTest:p=>!desks.history||desks.history.test(p),showView:()=>changeView(currentView),refreshSaved:renderSaved,addFromSearch,scoutingScope:scope,init,render,savePreferences,restoreFilters,restoreTactic,analysisQuery,resetPending,notice,analysisError,showCandidates,playerActions,positionSort};
})();
Workspace.init();
attach('/api/refresh').catch(error=>Workspace.notice('Could not load Rosebot: '+error.message));
