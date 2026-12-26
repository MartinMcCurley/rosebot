/* Persistent career decisions, kept separate from facts read from the game. */
const Workspace = window.Workspace = (() => {
  const STORAGE='rosebot.workspace.v2';
  let saved;
  try { saved=JSON.parse(localStorage.getItem(STORAGE)||'{}'); } catch { saved={}; }
  if(!saved || typeof saved!=='object' || Array.isArray(saved)) saved={};
  saved.preferences ||= {}; saved.careers ||= {};
  for(const desk of Object.values(saved.careers)) {
    for(const list of [desk?.shortlist,desk?.compare]) {
      if(Array.isArray(list))for(const player of list)if(player)delete player.slot_explanations;
    }
  }
  let planRequest=0;
  const desks={};
  const sharedCareer = CAREER.id === 'rangers';
  const navigation = {
    'Club management': {squad:'Squad', tactics:'Tactics', staff:'Staff'},
    'Scouting': {search:'Player search', recruitment:'Recruitment', shortlist:'Shortlist', clubs:'Clubs', ...(sharedCareer ? {celtic:'Celtic'} : {})},
    'Analysis': {snapshots:'Snapshots', 'the-next':'The Next', ...(sharedCareer ? {history:'Sessions', experiments:'Experiments'} : {})}
  };
  const tabs = Object.assign({}, ...Object.values(navigation));
  const offlineViews = new Set(['staff','clubs','history','shortlist','experiments','snapshots','the-next','search']);
  const routeView=()=>Object.hasOwn(tabs,location.hash.slice(1)) ? location.hash.slice(1) : 'squad';
  let currentView=routeView();
  const esc=escapeText;
  const cash=n=>n==null?'Unknown':new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:0}).format(n);
  const e=(tag,cls,html)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(html!=null)n.innerHTML=html;return n};
  function persist(){try{localStorage.setItem(STORAGE,JSON.stringify(saved));return true}catch{notice('Workspace changes are available in this tab only. Free browser storage before closing.');return false}}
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
    renderPitch();
  }
  function controls(){return data().tactics[tacticKey()] ||= {pins:{},backups:{},excluded:[]}}
  function notice(message){$('#workspaceNotice').textContent=message;$('#workspaceNotice').hidden=!message}
  function analysisError(message){notice(message);const c=controls();if(Object.keys(c.pins).length||Object.keys(c.backups).length||c.excluded.length){const reset=e('button','btn ghost','Clear saved selection decisions and retry');reset.onclick=()=>{data().tactics[tacticKey()]={pins:{},backups:{},excluded:[]};persist();$('#mgo').click()};$('#workspaceNotice').append(document.createTextNode(' '),reset)}}
  function savePreferences(){
    saved.preferences={...saved.preferences,theme:document.documentElement.dataset.theme,pitchRatingMode:STATE.pitchRatingMode,
      career:CAREER.manager,model:$('#ratingModel').value,club:$('#mteam').selectedOptions[0]?.dataset.club||saved.preferences.club,
      filters:STATE.rows ? {position:$('#fpos').value,age:$('#fage').value,ability:$('#fca').value,search:$('#fuid').value,sort:STATE.sort} : (saved.preferences.filters||{})};
    persist();
  }
  function restoreFilters(){const f=saved.preferences.filters||{};for(const [id,value] of [['fpos',f.position],['fage',f.age],['fca',f.ability],['fuid',f.search]])if(value!=null)$('#'+id).value=value;STATE.sort=f.sort||'meta'}
  function restoreTactic(){
    const d=data();
    if(CAREER.defaultTactic && d.defaultTactic!==CAREER.defaultTactic){
      d.defaultTactic=d.tactic=CAREER.defaultTactic;
      delete d.tacticName;
      d.tactics[d.tactic] ||= {pins:{},backups:{},excluded:[]};
      persist();
    }
    const t=data().tactic;if(t)$('#mtac').replaceChildren(new Option(data().tacticName||t,t));
  }
  function resetPending(){STATE.analysisRequest=(STATE.analysisRequest||0)+1;STATE.playerRequest=(STATE.playerRequest||0)+1;STATE.analysis=null;STATE.pitchAnalysis=null;planRequest++;SquadBoard.clear();$('#clubSquad').replaceChildren();$('#filteredAnalysis').replaceChildren();closePlayer();$('#candidateDialog').close();$('#dismissDialog').returnValue='cancel';$('#dismissDialog').close();$('#overviewContent').textContent='Analyse this club to see its squad and budget.';for(const id of ['clubRecruitment','targetCards','mout','squadTools','transferPlan','shortlistContent','comparisonContent','dismissedContent','historyContent','historyDevelopment','historyLog'])$('#'+id)?.replaceChildren();notice('');renderSaved();}
  function analysisQuery(){savePreferences();return '&'+new URLSearchParams({controls:JSON.stringify(controls()),model:$('#ratingModel').value,career:CAREER.manager})}
  function changeView(name){
    const previousView=currentView;
    currentView=Object.hasOwn(tabs,name)?name:'squad';
    if(previousView!==currentView)window.scrollTo(0,0);
    document.querySelectorAll('.workspace-view').forEach(n=>n.hidden=n.dataset.view!==currentView);
    document.querySelectorAll('[data-nav]').forEach(n=>{n.classList.toggle('on',n.dataset.nav===currentView);n.setAttribute('aria-current',n.dataset.nav===currentView?'page':'false')});
    if ($('#mobileWorkspace')) $('#mobileWorkspace').value=currentView;
    document.title=tabs[currentView]+' · '+CAREER.club+' | Rosebot';
    $('#splash h1').textContent=currentView==='squad' ? CAREER.club+' squad overview' : tabs[currentView];
    if(!STATE.status)return;
    const connected=STATE.status.attached && STATE.status.process_available!==false;
    $('.app-setup').hidden=!connected || !['squad','tactics','recruitment','search','shortlist'].includes(currentView);
    const available=connected || offlineViews.has(currentView) && (currentView!=='search' || !!archivedScan());
    $('#dash').hidden=!available;
    $('#splash').hidden=available;
    if(!available)return;
    savePreferences();
    if(currentView==='shortlist')renderSaved();
    if(currentView==='search')Scouting.load();
    if(currentView==='staff')(sharedCareer ? Coaching : Staff).load();
    if(currentView==='history')Sessions.load();
    if(currentView==='snapshots')SnapshotHistory.load();
    if(currentView==='the-next')TheNext.load();
    if(currentView==='celtic')Rival.load();
    if(currentView==='clubs')ClubDirectory.load();
    if(currentView==='experiments')Experiments.show();
  }
  function card(title,content=''){return e('section','workspace-card',`<h2>${esc(title)}</h2>${content}`)}
  function init(){
    const dash=$('#dash'),tiles=$('#tiles'),mcard=$('#mcard'),market=$('#feed').closest('.card'),chart=$('#chart').closest('.card'),search=$('#rows').closest('.card'),oldGrid=dash.querySelector('.grid');
    const nav=e('nav','workspace-nav');nav.setAttribute('aria-label','Workspace');
    const mobile=e('select','mobile-workspace');
    for (const [group,entries] of Object.entries(navigation)) {
      const section=e('div','nav-group');
      section.setAttribute('role','group');section.setAttribute('aria-label',group);
      const options=document.createElement('optgroup');options.label=group;
      for (const [key,label] of Object.entries(entries)) {
        const button=e('button','btn ghost');button.textContent=label;button.dataset.nav=key;
        section.append(button);options.append(new Option(label,key));
      }
      nav.append(section);mobile.append(options);
    }
    dash.prepend(nav);
    nav.querySelectorAll('button').forEach(b=>b.onclick=()=>{
      if (location.hash !== '#'+b.dataset.nav) history.pushState(null,'','#'+b.dataset.nav);
      changeView(b.dataset.nav);
    });
    window.addEventListener('hashchange',()=>changeView(routeView()));
    const notification=e('p','workspace-notice');notification.id='workspaceNotice';notification.hidden=true;notification.setAttribute('role','status');dash.prepend(notification);
    document.querySelector('.bar').insertBefore(nav,$('#attach'));
    mobile.id='mobileWorkspace';mobile.setAttribute('aria-label','Workspace section');
    mobile.onchange=()=>nav.querySelector('[data-nav="'+CSS.escape(mobile.value)+'"]').click();
    nav.after(mobile);
    const display=e('details','display-settings','<summary class="btn ghost">Display</summary>');
    const preferences=e('div','display-menu','<label>Table spacing <select><option value="compact">Compact</option><option value="comfortable">Comfortable</option></select></label>');
    const density=preferences.querySelector('select');
    density.value=saved.preferences.density==='comfortable'?'comfortable':'compact';
    document.documentElement.dataset.density=density.value;
    density.onchange=()=>{saved.preferences.density=density.value;document.documentElement.dataset.density=density.value;persist()};
    const themeChoice=$('#theme').closest('label');
    themeChoice.before(display);
    preferences.prepend(themeChoice);display.append(preferences);
    document.addEventListener('click',event=>{if(display.open&&!display.contains(event.target)) display.open=false});
    display.onkeydown=event=>{if(event.key==='Escape'){display.open=false;display.querySelector('summary').focus()}};
    const setupDetails=e('details','app-setup','<summary>Tactic & selection settings</summary>');mcard.before(setupDetails);setupDetails.append(mcard);
    const setup=e('div','workspace-settings',`<strong>${esc(CAREER.manager)} · ${esc(CAREER.club)}</strong><input id="ratingModel" type="hidden" value="matchlab">`);mcard.querySelector('.filters').before(setup);
    setup.insertAdjacentHTML('beforeend',`<label>Minimum outfield IP familiarity <select id="selectionMinimum">${Array.from({length:20},(_,i)=>`<option value="${i+1}" ${15===i+1?'selected':''}>${i+1}/20</option>`).join('')}</select></label><small>Club default 15/20. Goalkeepers require 20/20.</small>`);
    $('#selectionMinimum').onchange=async event=>{
      try {
        event.target.disabled=true;
        const response=await fetch('/api/selection-policy',{method:'POST',body:JSON.stringify({minimum:Number(event.target.value)})});
        if(!response.ok)throw Error((await response.json()).error);
        $('#mgo').click();
      } catch(error){notice(error.message);} finally {event.target.disabled=false;}
    };
    $('#mteam').hidden=true;$('#mteam').disabled=true;
    $('#ratingModel').value='matchlab';mcard.querySelector('h2').textContent=`${CAREER.club} tactics & analysis`;
    const views={};for(const name of Object.keys(tabs)){views[name]=e('div','workspace-view');views[name].dataset.view=name;dash.append(views[name]);}
    if(views.experiments) Experiments.init(views.experiments);
    SnapshotHistory.init(views.snapshots);
    TheNext.init(views['the-next']);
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
    const diagnostics=e('details','workspace-card','<summary>Data source and diagnostics</summary>');
    $('#reloadnames').textContent='Reload exported names';diagnostics.append(tiles,$('#reloadnames'));views.squad.append(diagnostics);
    const decisions=e('details','workspace-card','<summary>Selection and availability</summary><div id="squadTools"></div>');decisions.id='selectionDecisions';views.tactics.append(decisions,$('#mout'));
    (sharedCareer ? Coaching : Staff).init(views.staff);
    if(views.celtic) Rival.init(views.celtic);
    ClubDirectory.init(views.clubs);
    views.recruitment.append(card('Recommended moves','<div id="targetCards"></div>'),card('Transfer-window plan','<div id="transferPlan"></div>'),card('Squad and recruitment','<div id="clubRecruitment"></div>'),market,chart);
    views.shortlist.append(card('Saved targets','<div id="shortlistContent"></div>'),card('Compare players','<div id="comparisonContent"></div>'),card('Dismissed recommendations','<div id="dismissedContent"></div>'));
    views.search.append(search);
    if (views.history) {
      views.history.append(card('Sessions','<div id="historyContent">Loading saved sessions…</div>'),
        card('Development results','<div id="historyDevelopment"></div>'),
        e('details','workspace-card','<summary id="historyLogTitle">Session log</summary><div id="historyLog"></div>'));
    }
    oldGrid.remove();
    const candidate=e('dialog','workspace-dialog','<div class="dialog-title"><h2 id="candidateTitle">Position candidates</h2><button class="btn ghost" data-close>Close</button></div><div id="candidateContent"></div>');candidate.id='candidateDialog';candidate.setAttribute('aria-labelledby','candidateTitle');document.body.append(candidate);candidate.querySelector('[data-close]').onclick=()=>candidate.close();
    const dismiss=e('dialog','workspace-dialog','<form method="dialog"><h2>Dismiss recommendation</h2><p id="dismissName"></p><label>Reason <textarea id="dismissReason" maxlength="500" required placeholder="For example: wage demands too high"></textarea></label><div class="action-row"><button class="btn" value="save">Save reason</button><button class="btn ghost" value="cancel" formnovalidate>Cancel</button></div></form>');dismiss.id='dismissDialog';document.body.append(dismiss);
    dismiss.addEventListener('close',()=>{if(dismiss.returnValue==='save'){data().dismissed[dismiss.dataset.key]={name:dismiss.dataset.name,playerKey:dismiss.dataset.playerKey,uid:dismiss.dataset.uid,reason:$('#dismissReason').value.trim()};persist();renderRecommendations();renderSaved();}});
    $('#ratingModel').onchange=()=>{savePreferences();$('#mgo').click()};
    document.documentElement.dataset.theme=saved.preferences.theme==='light'?'light':'dark';
    $('#theme').value=document.documentElement.dataset.theme;
    window.addEventListener('unhandledrejection',event=>notice('The request could not be completed. '+(event.reason?.message||'Please retry.')));
    initFilterViews();
    for (const host of document.querySelectorAll('.filtered-view > .filter-desk,.search-sidebar')) {
      FilterDesk.mobilePanel(host,host.dataset.filters || 'search');
    }
    restoreFilters();changeView(currentView);
  }

  function playerQuick(){return [{label:'Age 21 or younger',state:()=>({age:{max:21}})},{label:'Age ≤21 · PA ≥140',state:()=>({age:{max:21},pa:{min:140}})},{label:'Contract ending',state:()=>({contract:'expiring'})}]}
  function initFilterViews(){
    const range=FilterDesk.range;
    const candidateTable=card('Position candidates','<div id="tacticCandidates"></div>');
    $('#selectionDecisions').before(candidateTable);
    const definitions={
      tactics:{target:'#tacticCandidates',title:'Candidate filters',fields:[
        ...squadFields('IP Meta'),
        {key:'slot',label:'Tactical slot',type:'select',options:[]},
        {key:'eligibility',label:'Slot eligibility',type:'select',options:[['eligible','Eligible'],['excluded','Excluded']]}
      ],quick:playerQuick(),onChange:renderTacticCandidates},
      recruitment:{target:'#targetCards',title:'Filter recommendations',fields:[
        {key:'search',label:'Name or club',type:'text'},
        {key:'slot',label:'Tactical slot',type:'select',group:'Tactical fit',options:[]},
        range('fit','Slot score',undefined,'Tactical fit'),
        {key:'kind',label:'Move type',type:'select',group:'Transfer terms',options:[['buy','Transfer'],['loan-in','Loan']]},
        range('value','Stored fee (£)',1e12,'Transfer terms'),range('wage','Wage / week (£)',1e9,'Transfer terms')
      ],onChange:renderRecommendations},
      shortlist:{target:'#shortlistContent',title:'Filter saved targets',fields:[
        {key:'role_slot',label:'Tactical role',type:'select',group:'Tactical fit',options:[]},
        range('role_meta','Role Meta',undefined,'Tactical fit'),range('potential_role_meta','Potential Role Meta',undefined,'Tactical fit'),
        ...FilterDesk.playerFields('Position Meta'),range('value','Stored fee (£)',1e12,'Financial')
      ],quick:playerQuick(),onChange:renderSaved},
      history:{target:'#historyDevelopment',title:'Development filters',fields:[{key:'search',label:'Name or club',type:'text'},{key:'kind',label:'Tracking status',type:'select',options:[['updated','Tracked'],['joined squad','Newly tracked'],['left squad','No longer tracked'],['baseline','Baseline']]}],onChange:()=>Sessions.filter()}
    };
    for(const [id,config] of Object.entries(definitions)){
      const view=$(`[data-view="${id}"]`);
      if(!view) continue;
      const main=e('div','filter-results'),aside=e('aside','table-sidebar');
      const section=config.target && view.querySelector(config.target)?.closest('.workspace-card');
      const layout=section ? e('div','filtered-view') : view;
      if(section) section.before(layout);
      main.append(...(section?[section]:view.childNodes));
      layout.append(aside,main);
      layout.classList.add('filtered-view');
      desks[id]=FilterDesk.mount(aside,{id,...config});
    }
    desks.overview=FilterDesk.mount($('#analysisFilters'),{id:'overview',title:'Squad analysis',fields:squadFields('IP Meta'),quick:playerQuick(),onChange:renderFilteredAnalysis});
  }
  function squadFields(metaLabel){
    return FilterDesk.playerFields(metaLabel).map(field=>field.key==='search' ? {...field,label:'Player name'} : field);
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
      const highest = players.reduce((best,p)=>p.pa>0 && p.pa<=200 && (!best||p.pa>best.pa)?p:best,null);
      const avgCA = average(players,'ca'), avgMeta = average(players,'meta');
      const role = a.shape.find(slot=>slot.slot===pos)?.in_poss;
      return `<tr><td data-sort-value="${index}">${esc(RoleProfiles.slotLabel(labels[pos]||pos, role))}</td><td>${players.length}</td>
        <td data-sort-value="${avgMeta??''}">${formatMeta(avgMeta)}</td><td data-sort-value="${meta??''}">${formatMeta(meta)}</td>
        <td>${highest?playerLink(highest):'—'}</td><td data-sort-value="${avgCA??''}">${formatMeta(avgCA)}</td><td>${Math.max(...players.map(p=>p.ca||0))||'—'}</td></tr>`;
    }).join('');
    const summary = rows.length===all.length ? '' : ` · Filtered average CA ${formatMeta(average(rows,'ca'))}`;
    $('#filteredAnalysis').innerHTML=`<h2>Filtered squad</h2>
      <p role="status"><strong>Whole squad average CA ${formatMeta(average(all,'ca'))}</strong> · ${rows.length} of ${all.length} club players${summary} · Average age ${formatMeta(average(rows,'age'))} · Average PA ${formatMeta(average(rows,'pa'))}</p>
      <div class="table-scroll"><table id="filteredSquadTable" data-column-view="squad-analysis" data-sort-default="0" data-sort-direction="asc"><thead><tr>
        <th data-column-key="slot" data-column-required>Rated slot</th><th data-column-key="count">Players</th>
        <th data-column-key="avgMeta">Average IP Meta</th><th data-column-key="bestMeta">Best IP Meta</th><th data-column-key="highestPotential">Highest PA player</th>
        <th data-column-key="avgAbility" data-column-optional>Average CA</th><th data-column-key="bestAbility" data-column-optional>Best CA</th>
      </tr></thead><tbody>${body||'<tr><td colspan="7">No players match these filters.</td></tr>'}</tbody></table></div>`;
  }
  function renderTacticCandidates(){
    const a=STATE.analysis;if(!a)return;
    const clubPlayers=new Map((a.club_squad||[]).map(p=>[p.key,p]));
    const rows=Object.entries(a.candidates).flatMap(([slot,rs])=>rs.map(r=>({...clubPlayers.get(r.key),...r,slot,meta:r.fit,eligibility:r.eligible?'eligible':'excluded'}))).filter(r=>desks.tactics.test(r,a.game_date));
    $('#tacticCandidates').innerHTML=`<p role="status">${rows.length} player / slot matches</p>
      <div class="table-scroll candidate-filter-scroll"><table data-column-view="tactic-candidates"><thead><tr>
        <th data-column-group="Player" data-column-key="player" data-column-required>Player</th><th class="text-cell" data-column-group="Tactical fit" data-column-key="slot" data-column-required>Rated slot and role</th>
        <th data-column-group="Tactical fit" data-column-key="meta">IP Meta</th><th data-column-group="Tactical fit" data-column-key="potentialMeta">Potential IP Meta</th><th class="text-cell" data-column-group="Tactical fit" data-column-key="eligibility">Eligibility</th>
        <th data-column-group="Player" data-column-key="age" data-column-optional>Age</th><th data-column-group="Player" data-column-key="ca" data-column-optional>CA</th><th data-column-group="Player" data-column-key="pa" data-column-optional>PA</th>
      </tr></thead><tbody>${rows.map(r=>`<tr><td>${playerLink(r)}</td>
        <td class="text-cell"><button class="text-button" data-candidate-slot="${esc(r.slot)}">${esc(RoleProfiles.slotLabel(r.slot, r.phases?.[0]?.role))}</button>${strikerReference(r.phases?.[1], true)}</td>
        <td data-sort-value="${r.fit??''}">${formatMeta(r.fit, 'Incomplete')}</td><td data-sort-value="${r.pitch_potential_meta??''}">${formatMeta(r.pitch_potential_meta)}</td>
        <td class="text-cell">${r.eligible?'Eligible':'Excluded'}</td><td>${r.age??'—'}</td><td>${r.ca>0?r.ca:'—'}</td><td>${r.pa>0&&r.pa<=200?r.pa:'—'}</td></tr>`).join('')||'<tr><td colspan="8">No candidates match these filters.</td></tr>'}</tbody></table></div>`;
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
    $('#overviewContent').innerHTML=`<p class="club-title">${esc(a.club)} <span class="muted">${esc(a.game_date)} · ${esc(a.shape_name)}</span></p><div class="workspace-metrics">${metric('Transfer budget',cash(a.budget?.transfer_budget))}${metric('Weekly wage room',cash(a.budget?.wage_headroom),'Before planned moves')}${metric('XI selected',`${a.depth.filled} / ${a.depth.slots}`,`${a.depth.covered} positions have cover`)}${metric('Suitability warnings',warnings.length)}</div><div class="overview-columns"><div><h3>Priority decisions</h3><ul>${a.depth.uncovered.map(s=>`<li>Review depth at <button class="text-button" data-slot="${esc(s)}">${esc(s)}</button>.</li>`).join('')||'<li>Every position has cover.</li>'}${warnings.map(s=>`<li>${playerLink(s)} at ${esc(s.slot)}: ${esc(s.explanation.warnings[0])}</li>`).join('')}</ul></div><div><h3>Contracts within six months</h3><ul>${expiring.map(p=>`<li>${playerLink(p)} · ${esc(p.expiry)}</li>`).join('')||'<li>No squad contracts in this window.</li>'}</ul></div></div><details><summary>Position weights</summary><p><a href="${esc(a.research_profile?.source||'')}" target="_blank" rel="noopener">Composite coefficients, post #41</a></p>${Object.entries(a.research_profile?.profiles||{}).map(([n,w])=>`<p><b>${esc(n)}</b>: ${Object.entries(w).map(([k,v])=>`${esc(k)} ${v}`).join(' · ')}</p>`).join('')}</details>`;
    $('#overviewContent').querySelectorAll('[data-slot]').forEach(b=>b.onclick=()=>showCandidates(b.dataset.slot));
    const slots=a.shape.map(s=>[s.slot,RoleProfiles.slotLabel(s.slot,s.in_poss)]);
    for (const desk of [desks.tactics,desks.recruitment]) {
      if (desk.state.slot && !slots.some(([slot])=>slot===desk.state.slot)) desk.set({slot:''},false);
      desk.options('slot',slots);
    }
    SquadBoard.render(STATE.pitchAnalysis);renderClubSquad();renderFilteredAnalysis();renderTacticCandidates();renderSquad();renderRecommendations();renderPlan();renderSaved();savePreferences();
  }
  function renderClubSquad(){
    const a=STATE.analysis;
    const host=$('#clubSquad');
    host.innerHTML=`<details class="roster-filters"><summary>Filter players</summary><div class="table-sidebar"></div></details>
      <p id="clubSquadCount" role="status"></p>
      <div class="table-scroll club-squad-scroll" tabindex="0" role="region" aria-label="All club players">
      <table id="clubRosterTable" class="club-squad-table" data-column-view="squad-roster" data-sort-default="2"><caption class="sr-only">Club roster</caption>
      <thead><tr><th data-column-group="Player" data-column-key="player" data-column-required>Player</th><th data-column-group="Tactical fit" data-column-key="slot">Rated slot and role</th>
        <th data-column-group="Tactical fit" data-column-key="roleMeta">Role Meta</th><th data-column-group="Tactical fit" data-column-key="potentialRoleMeta">Potential Role Meta</th><th data-column-group="Tactical fit" data-column-key="selection">Selection</th>
        <th data-column-group="Player" data-column-key="age">Age</th><th data-column-group="Player" data-column-key="ca" data-column-optional>CA</th><th data-column-group="Player" data-column-key="pa" data-column-optional>PA</th>
        <th data-column-group="Player" data-column-key="positions" data-column-optional>Positions</th><th data-column-group="Tactical fit" data-column-key="potentialPositionMeta" data-column-optional>Potential Position Meta</th>
        <th data-column-group="Contract" data-column-key="wage" data-column-optional>Wage / week (£)</th><th data-column-group="Contract" data-column-key="expiry" data-column-optional>Contract ends</th></tr></thead>
      <tbody id="clubSquadRows"></tbody></table></div>`;
    const sidebar=host.querySelector('.table-sidebar');
    const assigned=new Map();
    const ratedSlots=new Map(a.shape.map(s=>[s.slot, RoleProfiles.slotLabel(s.slot,s.in_poss) + (s.meta_role?'':' · position model')]));
    for(const slot of a.shape){
      slot.choices.forEach((p,i)=>{
        if(p)assigned.set(p.addr,{slot,tier:i});
      });
    }
    const players=a.club_squad;
    function draw(){
      const rows=players.filter(p=>{
        const tier=assigned.get(p.addr)?.tier;
        const selection=['xi','backup','prospect'][tier] || 'unassigned';
        return desks.squad.test({...p,
          team_status:p.loan_direction==='out'?null:p.selected_team?'selected':'other',
          loan_status:p.loan_direction||'none',
          selection:tier===0?[selection]:[selection,'outside']
        },a.game_date);
      });
      $('#clubSquadCount').textContent=`Whole squad average CA ${formatMeta(average(players,'ca'))} · ${rows.length} of ${players.length} club players · ${players.filter(p=>p.selected_team).length} in selected team`;
      $('#clubSquadRows').innerHTML=rows.map(p=>{
        const pick=assigned.get(p.addr);
        const positions=Object.entries(p.positions||{}).filter(([pos,v])=>v>=(pos==='GK'?20:15)).map(([pos])=>pos).join(' / ')||'—';
        const status=p.loan_direction==='out'?'Away on loan':controls().excluded.includes(p.key)?'Marked unavailable':pick?`${SquadBoard.tiers[pick.tier]} · ${pick.slot.slot}`:'Outside depth chart';
        return `<tr><td>${playerLink(p,false,{slot:p.meta_position})}</td><td>${esc(ratedSlots.get(p.meta_position)||'—')}</td>
          <td data-sort-value="${p.meta??''}"><b>${formatMeta(p.meta)}</b></td><td data-sort-value="${p.pitch_potential_meta??''}">${formatMeta(p.pitch_potential_meta)}</td>
          <td>${esc(status)}</td><td>${p.age??'—'}</td><td>${p.ca??'—'}</td><td>${p.pa??'—'}</td><td>${esc(positions)}</td>
          <td data-sort-value="${p.potential_meta??''}">${formatMeta(p.potential_meta)} ${p.potential_meta!=null?`<span class="muted">${esc(p.potential_meta_position)}</span>`:''}</td><td>${cash(p.wage)}</td><td>${esc(p.expiry||'—')}</td></tr>`;
      }).join('')||'<tr><td colspan="12">No club players match these filters.</td></tr>';
    }
    // Previous presets stored team, loan and depth choices in a single selection field.
    function migrateRosterFilters(filters){
      if (['selected','other'].includes(filters.selection)) {
        filters.team_status ??= filters.selection;
        delete filters.selection;
      } else if (['loan-in','loan-out'].includes(filters.selection)) {
        filters.loan_status ??= filters.selection.slice(5);
        delete filters.selection;
      }
      return filters;
    }
    desks.squad=FilterDesk.mount(sidebar,{id:'squad',title:'Players',migrateState:migrateRosterFilters,fields:[...squadFields('Role Meta'),
      {key:'meta_position',label:'Rated tactical slot',type:'select',group:'Position',options:[...ratedSlots]},
      {key:'team_status',label:'Club team',type:'select',group:'Squad status',options:[['selected','Selected team'],['other','Other club teams']]},
      {key:'selection',label:'Depth chart',type:'select',group:'Squad status',options:[['xi','Starting XI'],['backup','Backup'],['prospect','Prospect'],['unassigned','Outside depth chart'],['outside','Outside starting XI']]},
      {key:'loan_status',label:'Loan status',type:'select',group:'Availability',options:[['none','No loan'],['in','Loaned in'],['out','Away on loan']]}],quick:playerQuick(),onChange:draw});
    draw();
  }
  function setPin(sid,kind,key){const c=controls();for(const group of ['pins','backups'])for(const slot of Object.keys(c[group]))if(c[group][slot]===key&&key)delete c[group][slot];if(key){c[kind][sid]=key;c.excluded=c.excluded.filter(k=>k!==key)}else delete c[kind][sid];persist();$('#mgo').click()}
  function renderSquad(){const a=STATE.analysis,c=controls();
    const away=new Map(a.club_squad.filter(p=>p.loan_direction==='out').map(p=>[p.key,p.name]));
    const opts=(sid,kind)=>{
      const pin=c[kind][sid];
      const held=away.has(pin)?`<option value="${esc(pin)}" selected disabled>${esc(away.get(pin))} · pin paused during loan</option>`:'';
      return '<option value="">Automatic selection</option>'+held+a.candidates[sid].filter(r=>r.eligible||pin===r.key).map(r=>`<option value="${esc(r.key)}" ${pin===r.key?'selected':''}>${esc(r.name)} · ${formatMeta(r.fit, 'Incomplete')}</option>`).join('');
    };
    $('#squadTools').innerHTML=`<div class="table-scroll"><table data-column-view="selection"><thead><tr><th data-column-key="slot" data-column-required>Slot</th><th data-column-key="starter">Starter</th><th data-column-key="backup">Backup</th><th data-column-key="actions">Actions</th></tr></thead><tbody>${a.shape.map(s=>`<tr><td>${esc(s.slot)}<small>${esc(s.in_poss)} / ${esc(s.out_poss)}</small></td><td><select aria-label="Starter at ${esc(s.slot)}" data-pin="pins" data-slot="${esc(s.slot)}">${opts(s.slot,'pins')}</select><small>Selected: ${s.addr?playerLink(s):'Unassigned'}</small></td><td><select aria-label="Backup at ${esc(s.slot)}" data-pin="backups" data-slot="${esc(s.slot)}">${opts(s.slot,'backups')}</select><small>Selected: ${s.backup_addr?playerLink({name:s.backup,addr:s.backup_addr,slot:s.slot}):'Unassigned'}</small></td><td><button class="btn ghost" data-why="${esc(s.slot)}">Candidates</button>${s.explanation?.warnings?.length?'<span class="tag loan">Suitability warning</span>':''}</td></tr>`).join('')}</tbody></table></div><details><summary>Manual unavailability (${c.excluded.length})</summary><div class="availability-list">${a.squad.map(p=>`<div><input type="checkbox" aria-label="Mark ${esc(p.name)} unavailable" data-unavailable="${esc(p.key)}" ${c.excluded.includes(p.key)?'checked':''}> ${playerLink(p)}</div>`).join('')}</div></details><button class="btn ghost" id="resetSelection">Reset selection decisions</button>`;
    const usesFamiliarity = !a.tactic_document?.ignore_familiarity;
    $('#selectionMinimum').closest('label').hidden = !usesFamiliarity;
    $('#selectionMinimum').closest('label').nextElementSibling.textContent = usesFamiliarity
      ? 'Club default 15/20. Goalkeepers require 20/20.'
      : 'Outfield selection uses attribute fit and foot requirements. Goalkeepers require 20/20 at GK.';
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
    return `${r.role_breakdown?`<p>${r.eligible?'':'Attribute fit before eligibility · '}${esc(roleBreakdownText(r.role_breakdown))}</p>`:''}<table class="phase-scores"><thead><tr><th>Assignment</th><th>Position</th><th>Rating profile</th><th>Familiarity</th></tr></thead><tbody>${r.phases.map((p,i)=>`<tr><td>${i?'Out of possession':'In possession · Meta'}</td><td>${esc(p.position)} · ${esc(p.role)}</td><td>${i?'—':r.role_breakdown?esc(RoleProfiles.roleName(r.role_breakdown.role)):`${esc(p.profile)} position model`}${strikerReference(p)}</td><td>${p.familiarity}/20</td></tr>`).join('')}</tbody></table>`;
  }
  function showCandidates(sid,a=STATE.analysis,phase='ip'){
    const candidates=a?.candidates[sid];
    if(!candidates)return;
    const slot=a.shape.find(s=>s.slot===sid), content=$('#candidateContent'), dialog=$('#candidateDialog');
    $('#candidateTitle').textContent=RoleProfiles.slotLabel(sid, slot.in_poss)+' candidates';
    content.innerHTML=`${slot?.familiarity_rule?`<p>Minimum familiarity · ${esc(slot.familiarity_rule)}</p>`:''}
      ${slot?.foot_rule?`<p>${esc(slot.foot_rule)}</p>`:''}
      <button type="button" class="btn ghost" data-search-role>Search players for this role</button>

      ${RolePerformance.candidates(slot,phase,a)}
      <label>Sort by ${SquadBoard.positionSortControl(sid)}</label>
      <div class="candidate-list">${candidates.map(r=>`<details class="candidate-row" ${r.selected?'open':''}>
        <summary>${playerLink(r,false,{slot:sid})} · CA ${r.ca>0&&r.ca<=200?r.ca:'—'} / PA ${r.pa>0&&r.pa<=200?r.pa:'—'} · IP Meta ${formatMeta(r.fit)} / Potential IP Meta ${formatMeta(r.pitch_potential_meta)}
        ${r.selected?'· Selected':r.assigned?'· Starts at '+esc(r.assigned):''} ${r.eligible?'':'· Excluded'}</summary>
        <p>${r.reasons.map(esc).join(' ')||'Eligible for this slot.'}</p>${r.warnings.map(w=>`<p class="warning">${esc(w)}</p>`).join('')}
        <div class="table-scroll">${phaseTable(r)}</div><div class="action-row"><button class="btn ghost" data-player="${esc(r.addr)}">Player details</button>
        ${r.eligible?`<button class="btn" data-pin-player="${esc(r.key)}">Pin at ${esc(sid)}</button>`:''}</div></details>`).join('')}</div>`;
    content.querySelector('[data-search-role]').onclick = () => { dialog.close(); Scouting.forSlot(sid); };
    const list=content.querySelector('.candidate-list');
    const elements=new Map(candidates.map((r,i)=>[r,list.children[i]]));
    function sortList(mode){
      const ordered=[...candidates];
      SquadBoard.sortPositionPlayers(ordered,mode);
      list.append(...ordered.map(r=>elements.get(r)));
    }
    sortList(Workspace.positionSort(sid));
    content.querySelector('[data-position-sort]').onchange=event=>sortList(event.target.value);
    content.querySelectorAll('[data-player]').forEach(b=>b.onclick=()=>{dialog.close();openPlayer(b.dataset.player, sid)});
    content.querySelectorAll('[data-pin-player]').forEach(b=>b.onclick=()=>{dialog.close();setPin(sid,'pins',b.dataset.pinPlayer)});
    dialog.showModal();
  }
  function compactPlayer(p){return {key:p.key,uid:p.uid,addr:p.addr,name:p.name,club:p.club,ca:p.ca,pa:p.pa,age:p.age,value:p.value,wage:p.wage,expiry:p.expiry,positions:p.positions,attributes:p.attributes,raw:p.raw,meta:p.meta,meta_scale:p.meta_scale,meta_snapshot:p.snapshot??p.meta_snapshot,model_version:p.research?.id??p.model_version,model:p.model??STATE.analysis?.model,tactic:p.tactic??STATE.analysis?.tactic_index,captured:p.captured??STATE.status?.game_date??''}}
  function storePlayer(p){const d=data(),item=compactPlayer(p),i=d.shortlist.findIndex(x=>x.key===p.key);if(i<0)d.shortlist.push(item);else d.shortlist[i]=item;if(persist())notice(p.name+' saved to your shortlist.');renderSaved()}
  function comparePlayer(p){const d=data();if(d.compare.some(x=>x.key===p.key))return;if(d.compare.length===3){notice('Compare up to three players. Remove one to add another.');return}d.compare.push(compactPlayer(p));if(persist())notice(p.name+' added to comparison.');renderSaved()}
  async function fetchPlayer(addr){
    const initialScope=scope(), archive=archivedScan();
    const tactic=archive?.tactic.tactic_index ?? STATE.analysis?.tactic_index;
    const query=new URLSearchParams({team:$('#mteam').value,tactic:$('#mtac').value,model:'matchlab'});
    const response=await fetch(scoutingPath('player/'+encodeURIComponent(addr),query)), p=await response.json();
    if(initialScope!==scope() || archive?.stamp!==archivedScan()?.stamp) throw Error('The scouting source changed. Select the player again.');
    if(!response.ok) throw Error(p.error || 'Player unavailable');
    return {...p,model:'matchlab',tactic,captured:archive?.date || STATE.status?.game_date || ''};
  }
  function plannedMoves(player){
    const squad=STATE.analysis?.club_squad;
    if(!squad || player.archive_date)return [];
    const member=squad.find(row=>row.key===player.key);
    if(!member)return [['buy','Transfer in'],['loan-in','Loan in']];
    if(member.loan_direction==='in')return [];
    if(member.loan_direction==='out')return [['sell','Sell']];
    return [['sell','Sell'],['loan-out','Loan out']];
  }
  function playerActions(p){
    const moves=plannedMoves(p);
    const bar=e('div','player-actions','<button class="btn" data-save>Save target</button><button class="btn ghost" data-compare>Compare</button><button class="btn ghost" data-similar>Find similar</button>');
    $('#panel').children[0].after(bar);
    bar.querySelector('[data-save]').onclick=()=>storePlayer(p);
    bar.querySelector('[data-compare]').onclick=()=>comparePlayer(p);
    bar.querySelector('[data-similar]').onclick=()=>Scouting.findSimilar(p);
    if(moves.length){
      const group=e('div','profile-plan-controls','<label>Planned move<select></select></label><button class="btn ghost" data-plan>Add to plan</button>');
      const select=group.querySelector('select'),button=group.querySelector('button');
      select.append(...moves.map(([key,name])=>new Option(name,key)));
      const sync=()=>{
        select.disabled=button.disabled=data().plan.some(move=>move.key===p.key);
        button.textContent=button.disabled?'In transfer plan':'Add to plan';
      };
      button.onclick=()=>{addPlan(p,select.value);sync()};
      sync();bar.append(group);
    }
    const explanation=e('details','player-explanation','<summary>Selection by slot</summary>'+(p.slot_explanations||[]).map(r=>`<details><summary>${esc(RoleProfiles.slotLabel(r.slot, r.phases?.[0]?.role))} · ${(formatMeta(r.fit, 'Incomplete'))} · ${r.eligible?'eligible':'excluded'}</summary>${r.foot_rule?`<p>${esc(r.foot_rule)}</p>`:''}<p>${r.reasons.map(esc).join(' ')||'Eligible for this slot.'}</p>${r.warnings.map(w=>`<p class="warning">${esc(w)}</p>`).join('')}<div class="table-scroll">${phaseTable(r)}</div></details>`).join(''));bar.after(explanation);
    if(p.archive_date)return;
    for(const list of [data().shortlist,data().compare]){const i=list.findIndex(x=>x.key===p.key);if(i>=0)list[i]=compactPlayer(p)}persist();renderSaved();
  }
  function targets(){const a=STATE.analysis;if(!a)return [];return a.buys.flatMap(s=>[...(s.targets||[]).map(p=>({...p,slot:s.slot,kind:'buy'})),...(s.loan_targets||[]).map(p=>({...p,slot:s.slot,kind:'loan-in'}))])}
  function targetId(t){return `${t.uid}:${t.name}`}
  function renderRecommendations(){
    const available=targets().filter(t=>!data().dismissed[targetId(t)]&&(!desks.recruitment||desks.recruitment.test({...t,value:t.kind==='loan-in'?null:t.bid},STATE.analysis?.game_date)));
    $('#targetCards').innerHTML=`<div class="table-scroll"><table class="recruitment-table" data-column-view="recommended-moves"><thead><tr>
      <th data-column-key="player" data-column-required>Player</th><th data-column-key="slot">Rated slot and role</th><th data-column-key="positionMeta">Position Meta</th><th data-column-key="meta">Slot score</th><th data-column-key="gain" data-column-optional>Role gain</th>
      <th data-column-key="move">Move</th><th data-column-key="fee">Stored fee</th><th data-column-key="wage">Wage / week</th>
      <th data-column-key="club" data-column-optional>Club</th><th data-column-key="actions">Actions</th></tr></thead>
      <tbody>${available.map((t,i)=>`<tr><td><button class="text-button" data-target-open="${i}">${esc(t.name)}</button></td>
        <td>${esc(RoleProfiles.slotLabel(t.slot, t.phases?.[0]?.role))}${strikerReference(t.phases?.[1], true)}</td>
        <td data-sort-value="${t.position_meta??''}">${formatMeta(t.position_meta,'—')}</td><td data-sort-value="${t.meta??''}">${formatMeta(t.meta, 'Incomplete')}</td><td data-sort-value="${t.role_gain??''}">${Number.isFinite(t.role_gain)?(t.role_gain>0?'+':'')+t.role_gain.toFixed(1):'—'}${t.role_reference?'<small>vs '+esc(t.role_reference)+'</small>':''}</td><td>${t.kind==='buy'?'Transfer':'Loan'}</td>
        <td>${cash(t.kind==='loan-in'?null:t.bid)}</td><td>${cash(t.wage)}</td><td class="text-cell">${esc(t.club||'Unattached')}</td>
        <td><div class="action-row"><button class="btn ghost" data-target-save="${i}">Save</button><button class="btn" data-target-plan="${i}">Plan</button><button class="btn ghost" data-dismiss="${i}">Dismiss</button></div></td>
      </tr>`).join('')||'<tr><td colspan="10">No matching recommendations.</td></tr>'}</tbody></table></div>
      <p class="muted">Loan fees and wage shares unverified.</p>`;
    const bind=(attr,fn)=>$('#targetCards').querySelectorAll('['+attr+']').forEach(b=>b.onclick=()=>fn(available[Number(b.getAttribute(attr))]));
    bind('data-target-open',t=>openPlayer(t.addr, t.slot));bind('data-target-save',async t=>storePlayer(await fetchPlayer(t.addr)));bind('data-target-plan',async t=>addPlan(await fetchPlayer(t.addr),t.kind,t.bid));bind('data-dismiss',t=>{const dialog=$('#dismissDialog');dialog.dataset.key=targetId(t);dialog.dataset.name=t.name;dialog.dataset.playerKey=t.key||'';dialog.dataset.uid=t.uid||'';$('#dismissName').innerHTML=playerLink(t);$('#dismissReason').value='';dialog.returnValue='cancel';dialog.showModal()});
  }
  function addPlan(p,kind,bid){
    const d=data(), member=STATE.analysis?.club_squad.find(s=>s.key===p.key);
    const incoming=kind==='buy'||kind==='loan-in';
    if(member?.loan_direction==='out' && kind!=='sell'){notice(p.name+' is already away on loan.');return}
    if(member?.loan_direction==='in' && !incoming){notice(p.name+' is on loan from another club.');return}
    if(Boolean(member)===incoming){notice('Choose a club player for a departure or an external player for an arrival.');return}
    if(d.plan.some(r=>r.key===p.key)){notice(p.name+' is already in the plan. Edit the existing move.');return}
    d.plan.push({key:p.key,name:p.name,kind,fee:kind.startsWith('loan')?null:(bid??p.value??null),wage:kind.startsWith('loan')?null:(p.wage??null)});
    persist();renderPlan();notice(p.name+' added to the transfer plan. Review fees and wages.');
  }
  function renderPlan(){
    const d=data();
    const departures=(STATE.analysis?.club_squad||[]).filter(player=>
      player.loan_direction!=='in' && !d.plan.some(move=>move.key===player.key));
    $('#transferPlan').innerHTML=`<div class="plan-controls">
      <fieldset><legend>Budget assumptions</legend><label>Contingency (£)<input id="planReserve" type="number" min="0" max="1000000000000" value="${d.reserve||0}"></label>
        <label><input id="includeSales" type="checkbox" ${d.includeSales?'checked':''}> Count departure proceeds and wage savings</label></fieldset>
      <fieldset><legend>Squad departure</legend><label>Player<select id="planDeparture" ${departures.length?'':'disabled'}><option value="">${departures.length?'Choose player':'No available players'}</option>
        ${departures.map(p=>`<option value="${esc(p.addr)}">${esc(p.name)}${p.loan_direction==='out'?' (away on loan)':''}</option>`).join('')}</select></label>
        <button id="addDeparture" class="btn ghost" disabled>Add sale</button></fieldset></div><div class="table-scroll"><table data-column-view="transfer-plan"><thead><tr><th data-column-key="player" data-column-required>Player</th><th data-column-key="move">Move</th><th data-column-key="fee">Fee (£)</th><th data-column-key="wage">Weekly wage (£)</th><th data-column-key="actions">Actions</th></tr></thead><tbody>${d.plan.map((p,i)=>`<tr><td>${playerLink(p,true)}</td><td>${esc(({buy:'Transfer in',sell:'Sale','loan-in':'Loan in','loan-out':'Loan out'})[p.kind] || p.kind)}</td><td><input aria-label="Fee for ${esc(p.name)}" data-amount="fee" data-index="${i}" type="number" min="0" max="1000000000000" value="${p.fee??''}" placeholder="Unknown"></td><td><input aria-label="Wage for ${esc(p.name)}" data-amount="wage" data-index="${i}" type="number" min="0" max="1000000000000" value="${p.wage??''}" placeholder="Unknown"></td><td><button class="btn ghost" data-remove-plan="${i}">Remove</button></td></tr>`).join('')||'<tr><td colspan="5">No planned moves.</td></tr>'}</tbody></table></div><div id="planTotals" role="status"></div><div id="planPreview"></div>`;
    $('#includeSales').onchange=()=>{d.includeSales=$('#includeSales').checked;persist();calculatePlan()};$('#planReserve').onchange=()=>{if(!$('#planReserve').reportValidity())return;d.reserve=$('#planReserve').value===''?0:Number($('#planReserve').value);persist();calculatePlan()};
    $('#transferPlan').querySelectorAll('[data-amount]').forEach(i=>i.onchange=()=>{if(!i.reportValidity())return;d.plan[Number(i.dataset.index)][i.dataset.amount]=i.value===''?null:Number(i.value);persist();calculatePlan()});$('#transferPlan').querySelectorAll('[data-remove-plan]').forEach(b=>b.onclick=()=>{d.plan.splice(Number(b.dataset.removePlan),1);persist();renderPlan()});$('#planDeparture').onchange=()=>{$('#addDeparture').disabled=!$('#planDeparture').value};$('#addDeparture').onclick=async()=>{if($('#planDeparture').value)addPlan(await fetchPlayer($('#planDeparture').value),'sell')};calculatePlan();
  }
  function renderPlanPreview(preview){
    const container = $('#planPreview');
    if (!preview) { container.replaceChildren(); return; }
    const slots = preview.slots;
    const count = (phase, field) => slots.filter(row => row[phase][field]).length;
    const pick = (player, slot) => player
      ? `${playerLink(player,true,{slot,showLoanLabel:false})}<small>${formatMeta(player.meta,'')}</small>` : 'Vacant';
    const difference = (a,b) => a?.key !== b?.key;
    container.innerHTML = `<h3>Projected squad</h3><p>XI ${count('before','starter')} → ${count('after','starter')} of ${slots.length} · Slots with cover ${count('before','covered')} → ${count('after','covered')}</p>
      ${preview.notes.length ? '<ul class="plan-notes">'+preview.notes.map(n=>`<li>${esc(n)}</li>`).join('')+'</ul>' : ''}
      <div class="table-scroll"><table data-column-view="plan-depth"><thead><tr>
      <th data-column-key="slot" data-column-required>Slot</th><th data-column-key="current">Current XI</th><th data-column-key="planned">Planned XI</th>
      <th data-column-key="coverNow">Current backup</th><th data-column-key="coverNext">Planned backup</th><th data-column-key="coverage">Cover</th>
      </tr></thead><tbody>${slots.map(({slot,role,before,after})=>{
        const coverage = before.covered === after.covered ? (after.covered ? 'Covered' : 'Thin') : (after.covered ? 'Gained' : 'Lost');
        return `<tr><td>${esc(slot)}<small>${esc(role)}</small></td>
          <td>${pick(before.starter,slot)}</td><td${difference(before.starter,after.starter)?' class="plan-change"':''}>${pick(after.starter,slot)}</td>
          <td>${pick(before.backup,slot)}</td><td${difference(before.backup,after.backup)?' class="plan-change"':''}>${pick(after.backup,slot)}</td>
          <td${coverage==='Lost'?' class="warning"':''}>${coverage}</td></tr>`;
      }).join('')}</tbody></table></div>`;
  }
  async function calculatePlan(){
    if (!STATE.analysis) return;
    const id=++planRequest, d=data(), totals=$('#planTotals');
    totals.textContent='Calculating plan…';
    try {
      const response=await fetch('/api/plan/preview',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({context:STATE.analysis.plan_context,entries:d.plan,include_sales:!!d.includeSales,reserve:d.reserve||0})});
      const result=await response.json();
      if(id!==planRequest) return;
      if(!response.ok) throw Error(result.error || 'Transfer plan unavailable.');
      const p=result.budget;
      totals.innerHTML=`<p class="plan-status ${p.status==='over budget'?'warning':''}">${esc(p.status)}${p.conditional?' · depends on projected departures':''}</p>
        <div class="workspace-metrics">${metric('Remaining transfer budget',cash(p.remaining_fee))}${metric('Remaining weekly wages',cash(p.remaining_wage))}${metric('Planned incoming fees',cash(p.fees))}${metric('Projected departure receipts',cash(p.proceeds))}</div>
        ${p.unknown.length?`<p class="warning">Incomplete costs · ${p.unknown.map(esc).join(', ')}</p>`:''}`;
      renderPlanPreview(result.preview);
    } catch(error) {
      if(id===planRequest){totals.textContent=error.message;renderPlanPreview(null);}
    }
  }
  function comparisonSlotRows(analysis, players, active, selectedSlot) {
    const shape = analysis?.analysis_shape || [];
    return shape.filter(slot => !selectedSlot || slot[0] === selectedSlot).map(slot => {
      const [id, role] = slot;
      const definition = analysis.shape.find(s => s.slot === id);
      const rule = definition?.foot_rule;
      const cells = players.map(player => {
        const ratings = active(player);
        const issue = ratings?.slot_issues?.[id];
        if (issue) return `<td>Ineligible<small>${esc(issue)}</small></td>`;
        const value = ratings?.slot_scores?.[id];
        return `<td>${formatMeta(value, 'Incomplete')}<small>Potential ${formatMeta(ratings?.slot_potential_scores?.[id])}</small></td>`;
      });
      return `<tr><td>${esc(RoleProfiles.slotLabel(id, role))} · ${definition?.meta_role?'Role Meta':'IP position Meta'}${rule?`<small>${esc(rule)}</small>`:''}</td>${cells.join('')}</tr>`;
    }).join('');
  }
  const snapshotScores = new WeakMap();
  let savedRequest = 0;
  let savedRoleOptions = '';
  async function renderSaved(){
    const request = ++savedRequest, d = data(), version = STATE.status?.meta_model || STATE.analysis?.research_profile?.id;
    const archive = archivedScan();
    const snapshot = archive?.stamp ?? (STATE.status?.attached && STATE.status.process_available!==false ? STATE.status.loaded_at : null);
    const analysis = archive?.tactic || STATE.analysis;
    const tactic = analysis?.tactic_document || null;
    const shape = analysis?.analysis_shape || [];
    const slotLabels = new Map((analysis?.shape || []).map(s => [s.slot,
      RoleProfiles.slotLabel(s.slot, s.in_poss) + (s.meta_role ? '' : ' · position model')]));
    const roleOptions = [...slotLabels];
    const optionKey = JSON.stringify(roleOptions);
    const filters = desks.shortlist;
    if (filters && savedRoleOptions !== optionKey) {
      savedRoleOptions = optionKey;
      filters.options('role_slot', roleOptions);
    }
    if (analysis && filters?.state.role_slot && !shape.some(([id]) => id === filters.state.role_slot)) {
      filters.set({role_slot:''}, false);
    }
    const selectedSlot = filters?.state.role_slot || '';
    const context = JSON.stringify([version, snapshot, analysis?.model_version, analysis?.minimum_familiarity,
      analysis?.team, analysis?.tactic_index, tactic]);
    const pending = [...new Set([...d.shortlist, ...d.compare])].filter(p=>snapshot!=null && snapshotScores.get(p)?.context!==context);
    try {
      for(let i=0;i<pending.length;i+=500){
        const batch=pending.slice(i,i+500);
        const response=await fetch(archive?'/api/offline/snapshot-meta':'/api/snapshot-meta',{method:'POST',body:JSON.stringify({
          stamp:snapshot,
          tactic, team:analysis?.team, tactic_index:analysis?.tactic_index,
          players:batch.map(p=>({raw:p.raw||{},positions:p.positions||{},ca:p.ca,pa:p.pa,age:p.age}))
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
    const watchlist = d.watchlists?.find(list=>list.name===d.watchlist);
    const members = watchlist ? new Set(watchlist.players) : null;
    const visible = d.shortlist.map((p, i) => {
      const ratings = active(p);
      return {p, i, ratings, role: ShortlistTools.roleRating(ratings, shape, selectedSlot)};
    }).filter(({p})=>!members || members.has(p.key)).filter(({p, ratings, role}) => !filters || filters.test({
      ...p, meta: ratings?.meta, role_slot:role?.slot, role_meta:role?.current, potential_role_meta:role?.potential
    }, archive?.date || analysis?.game_date || STATE.status?.game_date || p.captured));
    const rows = visible.map(({p, i, ratings, role}) => `<tr>
      <td>${playerLink(p,true,{slot:role?.slot})}</td><td>${role?esc(slotLabels.get(role.slot)):'No eligible rating'}</td>
      <td data-sort-value="${role?.current??''}">${formatMeta(role?.current)}</td>
      <td data-sort-value="${role?.potential??''}">${formatMeta(role?.potential)}</td>
      <td>${esc(p.club||'Unattached')}</td><td>${cash(p.value)}</td><td>${cash(p.wage)}</td>
      <td>${p.age??'—'}</td><td>${p.ca??'—'}</td><td>${p.pa??'—'}</td>
      <td data-sort-value="${ratings?.meta??''}">${formatMeta(ratings?.meta)}<small>${esc(ratings?.position||'')}</small></td>
      <td data-sort-value="${ratings?.potential_meta??''}">${formatMeta(ratings?.potential_meta)}</td>
      <td>${esc(p.captured||'—')}</td>
      <td>${esc((d.watchlists||[]).filter(list=>list.players.includes(p.key)).map(list=>list.name).join(', ')||'—')}</td>
      <td>${esc(d.playerNotes?.[p.key]||'—')}</td>
      <td>${esc(Object.entries(p.positions||{}).filter(([pos,familiarity])=>familiarity>=(pos==='GK'?20:15)).map(([pos])=>pos).join(' / ')||'—')}</td>
      <td>${esc(p.expiry||'—')}</td><td>${p.pa!=null && p.ca!=null ? Math.max(0,p.pa-p.ca) : '—'}</td>
      <td><div class="action-row"><button class="btn ghost" data-saved-open="${i}" data-role-slot="${esc(role?.slot||'')}">Refresh / open</button><button class="btn ghost" data-saved-compare="${i}">Compare</button><button class="btn ghost" data-edit-watch="${esc(p.key)}">Lists &amp; note</button><button class="btn ghost" data-saved-remove="${i}">${watchlist?'Remove from watchlist':'Remove target'}</button></div></td>
    </tr>`).join('');
    $('#shortlistContent').innerHTML = `<div class="table-scroll"><table id="savedTargetsTable" data-column-view="shortlist" data-sort-default="2"><thead><tr>
      <th data-column-key="player" data-column-required>Player</th><th data-column-key="slot">Rated slot and role</th><th data-column-key="roleMeta">Role Meta</th>
      <th data-column-key="potentialRoleMeta">Potential Role Meta</th><th data-column-key="club">Club</th><th data-column-key="fee">Stored fee</th>
      <th data-column-key="wage" data-column-optional>Wage / week</th><th data-column-key="age" data-column-optional>Age</th>
      <th data-column-key="ca" data-column-optional>CA</th><th data-column-key="pa" data-column-optional>PA</th>
      <th data-column-key="positionMeta" data-column-optional>Position Meta</th><th data-column-key="potentialPositionMeta" data-column-optional>Potential Position Meta</th>
      <th data-column-key="captured" data-column-optional>Snapshot date</th><th data-column-key="watchlists" data-column-optional>Watchlists</th><th data-column-key="note">Scout note</th>
      <th data-column-key="positions" data-column-optional>Eligible positions</th><th data-column-key="expiry" data-column-optional>Contract expiry</th>
      <th data-column-key="headroom" data-column-optional>PA − CA</th><th data-column-key="actions">Actions</th></tr></thead>
      <tbody>${rows||`<tr><td colspan="19">${d.shortlist.length?'No saved targets match this view.':'Save players from Search or a player profile.'}</td></tr>`}</tbody></table></div>`;
    const benchmark = archive ? 'Archived benchmark · '+archive.date : snapshot!=null ? `Benchmark save · ${STATE.status.game_date}` : 'Benchmark unavailable';
    if (d.shortlist.length) $('#shortlistContent').append(e('p','source-line',esc(benchmark)));
    shortlistTools();
    const changed=focus=>{persist();renderSaved().then(()=>($(focus)||$('#shortlistWatchlist'))?.focus());};
    Watchlists.toolbar($('#shortlistContent'),d,changed);
    $('#shortlistContent').querySelectorAll('[data-edit-watch]').forEach(b=>b.onclick=()=>{
      const player=d.shortlist.find(p=>p.key===b.dataset.editWatch);
      if(player)Watchlists.editTarget(b,d,player,changed);
    });
    $('#shortlistContent').querySelectorAll('[data-saved-open]').forEach(b=>b.onclick=()=>openSaved(d.shortlist[Number(b.dataset.savedOpen)], b.dataset.roleSlot));
    $('#shortlistContent').querySelectorAll('[data-saved-compare]').forEach(b=>b.onclick=()=>comparePlayer(d.shortlist[Number(b.dataset.savedCompare)]));
    $('#shortlistContent').querySelectorAll('[data-saved-remove]').forEach(b=>b.onclick=()=>{
      const key=d.shortlist[Number(b.dataset.savedRemove)].key;
      if(watchlist)watchlist.players=watchlist.players.filter(member=>member!==key);
      else ShortlistTools.removeTarget(d,key);
      changed('#shortlistWatchlist');
    });
    const fields=[['Snapshot date',p=>p.captured||'Unknown'],['Age',p=>p.age??'Unknown'],['3-year commitment (current wage)',p=>cash(ShortlistTools.commitment(p))],['Club',p=>p.club||'Unattached'],['CA',p=>p.ca],['PA',p=>p.pa],
      ['Meta position',p=>active(p)?.position||'Unknown'],['Position Meta',p=>formatMeta(active(p)?.meta,'Incomplete')],
      ['Potential Position Meta',p=>formatMeta(active(p)?.potential_meta,'Incomplete')],
      ['Stored fee',p=>cash(p.value)],['Weekly wage',p=>cash(p.wage)],['Contract',p=>p.expiry||'Unknown']],attributes=[...new Set(d.compare.flatMap(p=>Object.keys(p.attributes||{})))];
    const incumbents=(STATE.analysis?.squad||[]).filter(p=>!d.compare.some(other=>other.key===p.key));
    $('#comparisonContent').innerHTML=`<div class="action-row"><label>Squad player <select id="compareIncumbent" ${d.compare.length>=3 || !incumbents.length?'disabled':''}><option value="">${d.compare.length>=3?'Three players selected':incumbents.length?'Choose squad player':'No available squad players'}</option>${incumbents.map(p=>`<option value="${esc(p.addr)}">${esc(p.name)}</option>`).join('')}</select></label><button class="btn ghost" id="addIncumbent" disabled>Compare</button></div>${d.compare.length?`<div class="table-scroll"><table class="comparison-table"><thead><tr><th>Measure</th>${d.compare.map((p,i)=>`<th>${playerLink(p,true,{slot:selectedSlot})}${i===0?'<small>Reference</small>':''}<button class="text-button" data-remove-compare="${i}">Remove</button></th>`).join('')}</tr></thead><tbody>${comparisonSlotRows(analysis, d.compare, active, selectedSlot)}${fields.map(([name,fn])=>`<tr><td>${esc(name)}</td>${d.compare.map(p=>`<td>${esc(fn(p))}</td>`).join('')}</tr>`).join('')}${attributes.map(k=>`<tr><td>${esc(k.replace(/([a-z])([A-Z])/g,'$1 $2'))}</td>${d.compare.map(p=>`<td class="${ShortlistTools.delta(p,d.compare[0],k)?.preferred?'comparison-preferred':''}">${p.attributes?.[k]??'Unknown'}${p!==d.compare[0]&&ShortlistTools.delta(p,d.compare[0],k)?.difference?`<small>${ShortlistTools.delta(p,d.compare[0],k).difference>0?'+':''}${ShortlistTools.delta(p,d.compare[0],k).difference} vs reference</small>`:''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'<p>Choose up to three players from your squad or shortlist.</p>'}`;
    $('#compareIncumbent').onchange=()=>{$('#addIncumbent').disabled=!$('#compareIncumbent').value};
    $('#addIncumbent').onclick=async()=>{if($('#compareIncumbent').value)comparePlayer(await fetchPlayer($('#compareIncumbent').value))};$('#comparisonContent').querySelectorAll('[data-remove-compare]').forEach(b=>b.onclick=()=>{d.compare.splice(Number(b.dataset.removeCompare),1);persist();renderSaved()});
    $('#dismissedContent').innerHTML=Object.entries(d.dismissed).map(([key,item])=>`<div class="dismissed-row"><p><b>${playerLink({...item,key:item.playerKey,uid:item.uid||key.split(':')[0]},true)}</b> · ${esc(item.reason)}</p><button class="btn ghost" data-restore="${esc(key)}">Restore</button></div>`).join('')||'<p>No dismissed recommendations.</p>';$('#dismissedContent').querySelectorAll('[data-restore]').forEach(b=>b.onclick=()=>{delete d.dismissed[b.dataset.restore];persist();renderRecommendations();renderSaved()});
  }
  async function addFromSearch(addr, kind, slot) {
    const player = await fetchPlayer(addr);
    if (kind !== 'compare') return storePlayer(player);
    if (slot && STATE.analysis?.analysis_shape.some(([id]) => id === slot)) {
      desks.shortlist.set({role_slot:slot}, false);
    }
    comparePlayer(player);
  }
  function shortlistTools(){
    const bar=e('details','shortlist-files','<summary>Import or export shortlist</summary><div class="action-row"><label>Import Rosebot shortlist (.json)<input type="file" accept=".json,application/json" data-import></label><button class="btn ghost" data-export>Export all saved targets</button></div>');
    $('#shortlistContent').prepend(bar);
    bar.querySelector('[data-export]').onclick=()=>{try{
      const d=data(),content=ShortlistTools.encode(d.shortlist,scope(),d.watchlists,d.playerNotes),url=URL.createObjectURL(new Blob([content],{type:'application/json'}));
      const a=document.createElement('a');a.href=url;a.download='rosebot-shortlist.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }catch(error){notice(error.message)}};
    bar.querySelector('[data-import]').onchange=async event=>{const file=event.target.files[0],originalScope=scope();if(!file)return;try{
      if(file.size>2*1024*1024)throw Error('Shortlist exceeds the 2 MB limit.');
      const incoming=ShortlistTools.decodeBundle(await file.text());
      if(scope()!==originalScope)throw Error('The career or club changed. Import the file again.');
      const result=ShortlistTools.merge(data(),incoming),stored=persist();renderSaved();
      if(stored)notice(`Added ${result.added} targets · ${incoming.watchlists.length} watchlists imported.`+
        (result.conflicts?` Kept ${result.conflicts} existing notes where the file differed.`:''));
    }catch(error){notice(error.message)}};
  }
  async function openSaved(p, slot){try{await openPlayer('key:'+p.key, slot)}catch(error){notice(error.message)}}
  return {setPin,canStartOffline:()=>offlineViews.has(currentView),experimentTargets:()=>data().shortlist,historyFilters:()=>desks.history?.state||{},historyTest:p=>!desks.history||desks.history.test(p),showView:()=>changeView(currentView),refreshSaved:renderSaved,addFromSearch,scoutingScope:scope,init,render,savePreferences,restoreFilters,restoreTactic,analysisQuery,resetPending,notice,analysisError,showCandidates,playerActions,positionSort};
})();
Workspace.init();
const startup = Workspace.canStartOffline() ? refresh() : attach('/api/refresh');
startup.catch(error=>Workspace.notice('Could not load Rosebot: '+error.message));
