/* Advanced search over the retained live population. No changes to the game. */
const Scouting = window.Scouting = (() => {
  const esc = escapeText, STORAGE = 'rosebot.scouting.v1';
  const fields = ['minage','maxca','minpa','maxpa','mingap','maxgap','minvalue','maxvalue','minwage','maxwage','minmeta','maxmeta','minpotentialmeta','maxpotentialmeta','club','contract','expiry_before','minrecruitment','maxrecruitment','maxcommitment','cost_years','wage_multiplier','extra_fees','cost_benchmark'];
  const defaults = {cost_years:'3',wage_multiplier:'1',extra_fees:'0',cost_benchmark:'10000000'};
  const playerRanges = [['height','Height (cm)',65534],['reputation_current','Current reputation',10000],
    ['reputation_home','Home reputation',10000],['reputation_world','World reputation',10000]];
  fields.push('stronger_foot','nationality_code','loan_status',...playerRanges.flatMap(([key])=>['min'+key,'max'+key]));
  const roleBounds = ['minrolemeta','maxrolemeta','minpotentialrolemeta','maxpotentialrolemeta'];
  const roleSorts = ['role_meta','potential_role_meta'];
  let requestedSlot = 'best', requestedTactic = '', searchedContext = null, replacementKey = '';
  let selectedClubUid = '';
  let appliedSearch = null, exporting = false;
  let csvPending = false;
  let fmPool = null, poolSource = '';
  function scoutSource() {
    const archive = archivedScan();
    return archive ? 'archive:'+archive.scope+':'+archive.stamp : 'live:'+scope();
  }
  let saved = {}, attributes = [], hidden = [], offset = 0, total = 0, direction = 'desc', similar = '', referenceName = '', currentScope = '';
  let columnLayout = {}, resultPage = null, columnLoadTimer;
  let conditionEditor;
  let otherSorts = [], updateSortControl;
  let matchOutput;
  function setOrder(keys) {
    STATE.sort = keys[0].field;
    direction = keys[0].direction;
    otherSorts = keys.slice(1);
    load();
  }
  try { saved = JSON.parse(localStorage.getItem(STORAGE) || '{}'); } catch {}
  if (!saved || typeof saved !== 'object' || Array.isArray(saved)) saved = {};
  const label = name => name.replace(/([a-z])([A-Z])/g, '$1 $2');
  const scope = () => window.Workspace?.scoutingScope() || 'Default career';
  const library = () => saved[scope()] ||= {searches: [], last: null};
  function persist() { try { localStorage.setItem(STORAGE, JSON.stringify(saved)); } catch { $('#scoutMessage').textContent = 'Could not save searches. Browser storage may be full.'; } }
  function init() {
    const card = $('#rows').closest('.card');
    const sidebar = document.createElement('aside'), main = document.createElement('div');
    sidebar.className = 'table-sidebar search-sidebar';
    main.className = 'table-main';
    const group = (title, controls, open=false) =>
      `<details${open?' open':''}><summary>${title}</summary>${controls}</details>`;
    const idFor = key => ({maxage:'fage', minca:'fca'})[key] || 'scout-' + key;
    const range = (key, title, max, {min=0, step='any', role=false}={}) =>
      `<div class="filter-range${key==='value'||key==='wage'?' money-range':''}"><span>${title}</span>${['min','max'].map(bound=>
        `<input type="number" id="${idFor(bound+key)}" min="${min}" ${max==null?'':`max="${max}"`} step="${step}" ${role?'disabled':''}
          aria-label="${bound==='min'?'Minimum':'Maximum'} ${title}" placeholder="${bound==='min'?'Min':'Max'}">`).join('')}</div>`;
    const number = (key,title,min,max,step) =>
      `<label>${title}<input id="scout-${key}" type="number" min="${min}" max="${max}" step="${step}" placeholder="Any"></label>`;
    const position = $('#fpos'), search = $('#fuid');
    search.type = 'search';
    search.placeholder = 'Name or UID';
    sidebar.innerHTML = `<h2>Search players</h2>
      <label data-mobile-keep data-name-field>Player</label>
      ${group('Quick searches', `<div class="filter-quick" id="scoutQuick">
        <button class="btn ghost" id="scoutTop" title="Highest current ability first">Highest CA</button><button class="btn ghost" id="scoutPromising" title="Age 21 or younger, PA 140 or higher, highest PA first">Young high potential</button>
        <button class="btn ghost" id="scoutBargains" title="CA 100 or higher, estimated commitment up to £10m, highest recruitment score first">Bargains</button><button class="btn ghost" id="scoutProspects" title="Age 18 or younger, PA 160+, stored fee up to £3m and Professionalism 15+">Under-19 prospects</button>
        <button class="btn ghost" id="scoutExpiring">Expiring contracts</button><button class="btn ghost" id="scoutMyClub">My club</button></div>`)}
      <div id="searchActive" class="filter-active" aria-live="polite"></div><button class="btn ghost" id="scoutReset">Clear filters</button>
      <form id="scoutForm">
        ${group('Position &amp; tactical role', `<label data-position-field>Position</label>
          <details class="scout-pitch-picker"><summary>Choose on pitch</summary><div class="filter-pitch" id="searchPitch" role="group" aria-label="Search position">${FilterDesk.positions.map(([p,x,y])=>
            `<button type="button" data-position="${p}" aria-label="${p} position" aria-pressed="false" style="left:${x}%;top:${y}%">${p}</button>`).join('')}</div></details>
          <label><span id="searchRoleLabel">In-possession role</span><select id="searchRole" disabled><option>Load a club tactic</option></select></label>
          <label>Compare with<select id="roleReference"></select></label>
          ${range('rolemeta','Role Meta',null,{role:true})}${range('potentialrolemeta','Potential Role Meta',null,{role:true})}`, true)}
        ${group('Age &amp; ability', range('age','Age',120,{step:1}) + range('ca','CA',200,{step:1}) + range('pa','PA',200,{step:1}) +
          range('gap','PA − CA',200,{step:1}) + range('meta','Position Meta') + range('potentialmeta','Potential Position Meta'),true)}
        ${group('Player details', `<label>Stronger foot<select id="scout-stronger_foot"><option value="">Any foot</option><option>Left</option><option>Right</option><option>Equal</option></select></label>
          <label>Primary nationality<input id="scout-nationality_code" maxlength="3" placeholder="FM code, e.g. SCO"></label>
          ${playerRanges.map(([key,title,max])=>range(key,title,max,{min:1,step:1})).join('')}`)}
        ${group('Club &amp; contract', `<label>Club name<input id="scout-club" placeholder="Any club"></label>
          <label>Contract<select id="scout-contract"><option value="">Any contract</option><option value="free">Unattached</option><option value="contracted">Has contract</option><option value="expiring">Expires in next 365 days</option></select></label>
          <label>Expires on or before<input id="scout-expiry_before" type="date"></label>
          <label>Managed-club loan<select id="scout-loan_status"><option value="">Any loan status</option><option>Loaned in</option><option>Loaned out</option></select></label>`)}
        ${group('Fees &amp; wages', range('value','Stored fee (£)',1e12) + range('wage','Wage / week (£)',1e9))}
        ${group('Recruitment &amp; cost scenario', range('recruitment','Recruitment score',100) +
          number('maxcommitment','Maximum estimated commitment (£)',0,1e12,1) + number('cost_years','Years of wages',1,5,1) +
          number('wage_multiplier','Current wage multiplier',0.1,5,0.1) + number('extra_fees','Extra fees / bonuses (£)',0,1e9,1) +
          number('cost_benchmark','Cost benchmark for score (£)',1,1e12,1))}
        ${group('Attribute conditions', '<div id="scoutAttributes"></div><button class="btn ghost" type="button" id="scoutAddAttribute">Add attribute condition</button>')}
        ${group('Filter groups','<div id="scoutConditions"></div>')}
        <button class="btn" type="submit">Apply filters</button>
      </form>
      ${group('Saved searches', `<label>Saved search<select id="scoutSaved"></select></label>
        <div class="action-row"><button class="btn ghost" id="scoutLoad">Load</button><button class="btn ghost" id="scoutDelete">Delete</button></div>
        <label>Search name<input id="scoutName" maxlength="80" placeholder="Name this search"></label><button class="btn ghost" id="scoutSave">Save search</button>`)}
      <p id="scoutMessage" role="status"></p>`;
    // The legacy controls are still referenced by refresh() and saved searches.
    card.querySelector('.filters').after(sidebar);
    sidebar.querySelector('[data-name-field]').append(search);
    sidebar.querySelector('[data-position-field]').append(position);
    position.onchange = null;
    card.querySelector('.filters').querySelectorAll('select').forEach(el=>el.remove());
    $('#scout-club').addEventListener('input',()=>{selectedClubUid=''});
    $('#searchPitch').querySelectorAll('button').forEach(button=>button.onclick=()=>{
      position.value = position.value === button.dataset.position ? '' : button.dataset.position;
      load();
    });
    $('#searchRole').onchange = event => {
      requestedSlot = event.target.value;
      replacementKey = '';
      STATE.sort = 'meta';
      direction = 'desc';
    };
    $('#roleReference').onchange = event => {
      replacementKey = event.target.value;
      referenceName = event.target.selectedOptions[0]?.dataset.name || '';
      similar = '';
      STATE.sort = replacementKey ? 'role_gain' : 'meta';
      direction = 'desc';
    };
    conditionEditor = ScoutConditions.mount($('#scoutConditions'), () => attributes, () => STATE.status?.role_key_attributes || {});
    const pager = document.createElement('div');
    pager.className = 'scout-pager';
    pager.innerHTML = '<button class="btn ghost" id="scoutPrevious">Previous</button><span id="scoutPage" aria-live="polite"></span><button class="btn ghost" id="scoutNext">Next</button>';
    card.append(pager);
    $('#scoutForm').onsubmit = event => { event.preventDefault(); load(); };
    $('#scoutAddAttribute').onclick = () => addAttribute();
    $('#scoutPrevious').onclick = () => { offset = Math.max(0,offset-100); load(true); };
    $('#scoutNext').onclick = () => { offset += 100; load(true); };
    $('#scoutReset').onclick = () => { apply({}); load(); };
    $('#scoutProspects').onclick = () => { apply({maxage:'18',minpa:'160',maxvalue:'3000000',attributes:{Professionalism:{min:15}},sort:'pa'}); load(); };
    $('#scoutTop').onclick = () => { apply({sort:'ca'}); load(); };
    $('#scoutPromising').onclick = () => { apply({sort:'pa',maxage:'21',minpa:'140'}); load(); };
    $('#scoutBargains').onclick = () => { apply({sort:'recruitment_score',minca:'100',maxcommitment:'10000000'}); load(); };
    $('#scoutExpiring').onclick = () => { apply({contract:'expiring'}); load(); };
    $('#scoutMyClub').onclick = () => {
      const club = activeTactic()?.club || STATE.analysis?.club;
      if (club) { apply({club}); load(); }
      else $('#scoutMessage').textContent = 'Analyse your club first.';
    };
    $('#scoutSaved').onchange = () => {
      const empty = !$('#scoutSaved').value;
      $('#scoutLoad').disabled = $('#scoutDelete').disabled = empty;
    };
    $('#scoutSave').onclick = () => {
      const name = $('#scoutName').value.trim();
      if (!name) { $('#scoutMessage').textContent = 'Enter a name for this search.'; $('#scoutName').focus(); return; }
      const query = capture(); if (!query) return;
      const lib = library(), existing = lib.searches.find(s => s.name === name);
      if (existing) existing.query = query; else lib.searches.push({name,query});
      persist(); renderSaved(); $('#scoutSaved').value = name; $('#scoutSaved').onchange(); $('#scoutMessage').textContent = 'Saved search: '+name;
    };
    $('#scoutLoad').onclick = () => {
      const item = library().searches.find(s => s.name === $('#scoutSaved').value);
      if (!item) return;
      const q = item.query, tactic = activeTactic();
      const roleSearch = (q.slot && q.slot !== 'best') || roleSorts.includes(q.sort) ||
        roleBounds.some(k => q[k] !== undefined && q[k] !== '');
      if (roleSearch && q.role_tactic && q.role_tactic !== String(tactic?.tactic_index ?? 'default')) {
        const option = [...$('#mtac').options].find(o => o.value === q.role_tactic);
        $('#scoutMessage').textContent = option
          ? `Choose ${option.label.trim()} in club settings to load this role search.`
          : 'The tactic for this saved role search is unavailable. Check the club and tactic settings.';
        return;
      }
      restoreColumns(q); apply(q); $('#scoutName').value = item.name; load();
    };
    $('#scoutDelete').onclick = () => { const lib = library(); lib.searches = lib.searches.filter(s => s.name !== $('#scoutSaved').value); persist(); renderSaved(); };
    for (const id of ['mteam','mtac']) $('#'+id).addEventListener('change', tacticChanged);
    const toolbar = document.createElement('div');
    toolbar.className = 'action-row';
    const exportButton = document.createElement('button');
    exportButton.id = 'exportSearchShortlist';
    exportButton.type = 'button';
    exportButton.className = 'btn ghost';
    exportButton.textContent = 'Export all to shortlist';
    exportButton.title = 'Save all matching players to an FM27 shortlist';
    exportButton.disabled = true;
    exportButton.onclick = exportShortlist;
    const csvButton = document.createElement('button');
    csvButton.id = 'exportPlayerCsv';
    csvButton.type = 'button';
    csvButton.className = 'btn ghost';
    csvButton.textContent = 'Export CSV';
    csvButton.title = 'Download all matches with the visible columns and current sort';
    csvButton.disabled = true;
    csvButton.onclick = exportCsv;
    const importButton = document.createElement('button');
    importButton.type = 'button';
    importButton.className = 'btn';
    importButton.id = 'loadFmList';
    importButton.textContent = 'Load FM list (Ctrl+L)';
    importButton.title = 'Load the results from Recruitment > Player Database in FM27';
    importButton.setAttribute('aria-keyshortcuts', 'Control+L');
    importButton.onclick = loadFmList;
    const fileButton=document.createElement('button'), fileInput=document.createElement('input');
    fileButton.type='button';
    fileButton.className='btn ghost';
    fileButton.id='importFmShortlist';
    fileButton.textContent='Open .fmf';
    fileButton.title='Search a saved FM27 player shortlist';
    fileInput.type='file'; fileInput.accept='.fmf'; fileInput.hidden=true;
    fileInput.setAttribute('aria-label','Open FM27 player shortlist');
    fileButton.onclick=()=>fileInput.click();
    fileInput.onchange=async()=>{
      const file=fileInput.files[0];
      if (!file) return;
      fileButton.disabled=true;
      const message=$('#fmListStatus');
      const source=scoutSource();
      try {
        if (file.size>4*1024*1024) throw Error('Choose a player shortlist of up to 4 MB.');
        const response=await fetch(scoutingPath('players/import-shortlist',new URLSearchParams()),{method:'POST',body:file});
        const result=await response.json();
        if (!response.ok) throw Error(result.error || 'Could not read shortlist.');
        if (source!==scoutSource()) throw Error('The player scan changed. Reopen the shortlist.');
        fmPool=result.pool;
        poolSource=source;
        all.hidden=false;
        apply({});
        const details=[[result.missing,'missing'],[result.ambiguous,'ambiguous'],[result.duplicates,'duplicates']]
          .filter(([n])=>n).map(([n,label])=>fmt(n)+' '+label);
        message.textContent=file.name+(result.date?' · '+result.date:'')+' · '+fmt(result.count)+' matched'+(details.length?' · '+details.join(', '):'');
        await load();
      } catch(error) {message.textContent=error.message;}
      finally {fileInput.value='';fileButton.disabled=false;}
    };
    const all = document.createElement('button');
    all.type = 'button';
    all.id = 'leaveFmList';
    all.className = 'btn ghost';
    all.textContent = 'Show all players';
    all.hidden = true;
    all.onclick = () => {
      fmPool = null;
      all.hidden = true;
      $('#fmListStatus').textContent = '';
      load();
    };
    document.addEventListener('keydown', event => {
      if (event.ctrlKey && !event.altKey && !event.shiftKey && event.key.toLowerCase() === 'l') {
        const current=$('[data-nav][aria-current="page"]')?.dataset.nav;
        if (!['staff','search'].includes(current) || (current==='search' && importButton.disabled)) return;
        event.preventDefault();
        if (event.repeat) return;
        if (current==='staff') {
          const directory = $('[data-staff-pane="directory"]');
          if (directory && directory.getAttribute('aria-pressed') !== 'true') directory.click();
          $('#loadFmStaff').click();
        } else if (!importButton.disabled) loadFmList();
      }
    });
    const picker=document.createElement('div');picker.id='scoutColumns';
    const sortNote=document.createElement('span');sortNote.id='scoutSortNote';sortNote.className='muted';sortNote.hidden=true;
    const sortControl = document.createElement('span');
    updateSortControl = ScoutSort.mount(sortControl,setOrder);
    const listActions=document.createElement('div'), listToggle=document.createElement('button');
    listActions.id='scoutListActions';
    const actionGroup = (label,...buttons) => {
      const group=document.createElement('div'), heading=document.createElement('strong');
      heading.textContent=label;
      group.className='scout-file-group';
      group.append(heading,...buttons);
      return group;
    };
    listActions.append(actionGroup('Player source',importButton,fileButton,fileInput),actionGroup('Export results',exportButton,csvButton));
    listToggle.type='button';
    listToggle.className='btn ghost scout-list-toggle';
    listToggle.textContent='Lists & export';
    listToggle.setAttribute('aria-controls',listActions.id);
    listToggle.setAttribute('aria-expanded','false');
    listToggle.onclick=()=>listToggle.setAttribute('aria-expanded',String(listToggle.getAttribute('aria-expanded')==='false'));
    toolbar.classList.add('search-toolbar');
    toolbar.append($('#count'),all,picker,sortControl,listToggle,listActions,sortNote);
    const poolStatus = document.createElement('div');
    poolStatus.id = 'fmListStatus';
    poolStatus.setAttribute('role', 'status');
    const exportStatus = document.createElement('div');
    exportStatus.id = 'shortlistExportStatus';
    exportStatus.setAttribute('role', 'status');
    const performance = document.createElement('details');
    performance.className = 'scouting-performance';
    matchOutput = PerformancePool.mount(performance);
    const similarity = document.createElement('div');
    similarity.id = 'scoutSimilarity'; similarity.className = 'muted'; similarity.hidden = true;
    main.append(toolbar,poolStatus,exportStatus,similarity,performance,card.querySelector('.scroll'),card.querySelector('.scout-pager'));
    card.replaceChildren(sidebar,main);card.classList.add('search-desk');
    $('#scoutForm').addEventListener('change',event=>{if(!event.target.closest('#scoutAttributes,#scoutConditions'))load()});
  }
  function renderActive(query){
    const ignore=new Set(['columnLayout','columns','sort','direction','similar','replace','club_uid','referenceName','role_tactic','team','tactic']);
    for(const [key,value] of Object.entries(defaults)) if(query[key]===value) ignore.add(key);
    if (query.slot === 'best') ignore.add('slot');
    ignore.add('conditions');
    ignore.add('then_sort');
    const items=Object.entries(query).filter(([k,v])=>!ignore.has(k)&&k!=='attributes'&&v!==''&&v!=null);
    if(Object.keys(query.attributes||{}).length)items.push(['attributes',Object.keys(query.attributes).length+' conditions']);
    if(query.conditions)items.push(['conditions',query.conditions.groups.length+' '+(query.conditions.groups.length===1?'group':'groups')]);
    const ids={slot:'searchRole',pos:'fpos',maxage:'fage',minca:'fca',uid:'fuid'};
    const names={uid:'Player',slot:'Role',pos:'Position',attributes:'Attributes',conditions:'Filter groups'};
    $('#searchActive').innerHTML=items.map(([key,value])=>{
      const control=document.getElementById(ids[key] || 'scout-'+key);
      const title=names[key] || control?.getAttribute('aria-label') || control?.labels?.[0]?.firstChild.textContent.trim() || key;
      const display=control?.selectedOptions?.[0]?.textContent || value;
      return `<button type="button" class="filter-chip" data-remove-search="${esc(key)}" aria-label="Remove ${esc(title)} filter">${esc(title)}: ${esc(display)} ×</button>`;
    }).join('')||'<span>No filters active</span>';
    $('#searchActive').querySelectorAll('button').forEach(button=>button.onclick=()=>{
      const key=button.dataset.removeSearch;
      const next=capture();
      if(!next)return;
      delete next[key];
      apply(next);
      load();
    });
    $('#searchPitch').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.position===query.pos)));
  }
  function renderSaved() { $('#scoutSaved').replaceChildren(new Option('Choose a search',''), ...library().searches.map(s => new Option(s.name,s.name))); $('#scoutSaved').onchange(); }
  function activeTactic() {
    if (archivedScan()) return archivedScan().tactic;
    const a = STATE.analysis;
    const selected = $('#mtac').value;
    if (!a?.analysis_shape?.length || a.team !== $('#mteam').value ||
        (selected && String(a.tactic_index ?? '') !== selected)) return null;
    return a;
  }
  function contextKey(a) {
    return a ? JSON.stringify([a.team,a.tactic_index,a.analysis_shape,a.minimum_familiarity,
      a.model_version,STATE.status?.loaded_at]) : '';
  }
  function configureRole(a) {
    const select = $('#searchRole');
    select.disabled = !a;
    for (const k of roleBounds) $('#scout-'+k).disabled = !a;
    if (!a) {
      select.replaceChildren(new Option('Load a club tactic',''));
      $('#roleReference').parentElement.hidden = true;
      return;
    }
    const tactic = String(a.tactic_index ?? 'default');
    if (requestedTactic && requestedTactic !== tactic) {
      replacementKey = '';
      if (STATE.sort === 'role_gain' || STATE.sort === 'similarity' && !similar) STATE.sort = 'meta';
      const remembered = library().roleFilters?.[tactic];
      requestedSlot = remembered?.slot || 'best';
      for (const k of roleBounds) $('#scout-'+k).value = remembered?.[k] || '';
    }
    requestedTactic = tactic;
    select.replaceChildren(new Option('Best eligible slot','best'), ...a.analysis_shape.map(([id,role]) =>
      new Option(RoleProfiles.slotLabel(id,role), id)));
    if (!a.analysis_shape.some(([id])=>id === requestedSlot)) requestedSlot = 'best';
    select.value = requestedSlot;
    const reference = $('#roleReference');
    const row = a.shape?.find(s=>s.slot === requestedSlot && s.meta_role);
    reference.parentElement.hidden = !row;
    reference.replaceChildren(new Option('No reference',''));
    (row?.choices || []).slice(0,2).forEach((p,i)=>{
      if (!p?.key) return;
      const option = new Option(`${i===0?'Starter':'Backup'} · ${p.name}`, p.key);
      option.dataset.name = p.name;
      reference.append(option);
    });
    if (row && replacementKey && ![...reference.options].some(o=>o.value===replacementKey)) {
      reference.add(new Option(referenceName || 'Selected player', replacementKey));
    }
    reference.value = replacementKey;
  }
  function tacticChanged() {
    if (searchedContext !== null && contextKey(activeTactic()) !== searchedContext) load();
  }
  function configure() {
    if (!attributes.length) {
      attributes = [...new Set([...(STATE.status?.attributes || []),...(STATE.status?.person_attributes || [])])].sort(); hidden = STATE.status?.hidden_attributes || [];
      conditionEditor.controls();
    }
    if (currentScope !== scope()) {
      currentScope = scope();
      resultPage = null;
      const lib = library();
      restoreColumns(lib.columnLayout ? {columnLayout:lib.columnLayout} : lib.last || {});
      renderSaved();
      apply(lib.last || {});
    }
  }
  function restoreColumns(query) {
    if (query.columnLayout && typeof query.columnLayout === 'object' && !Array.isArray(query.columnLayout)) {
      columnLayout = {...query.columnLayout};
    } else {
      const legacy = [...(Array.isArray(query.columns) ? query.columns.slice(0,12) : [])];
      if (query.details) legacy.push('pos','wage','expiry');
      if (query.intel) legacy.push('recruitment_score','commitment');
      columnLayout = Object.fromEntries(legacy.map(key=>[key,true]));
    }
  }
  function searchColumns(tactic, query) {
    const bargains = ['recruitment_score','commitment'].includes(query.sort) || !!query.maxcommitment || !!query.minrecruitment || !!query.maxrecruitment;
    const column = (key,title,group,defaultVisible=false) => ({key,label:title,group,defaultVisible,required:key==='name'});
    return [
      column('name','Player','Player',true),
      column('pos','Positions','Player',true),
      ...(query.replace ? [column('role_gain','Role gain vs reference','Ratings',true)] : []),
      ...(query.similar || query.replace ? [column('similarity',query.replace?'Role similarity':'Similarity','Ratings',true)] : []),
      column('meta','Position Meta','Ratings',true),
      ...(tactic ? [column('role_meta','Role Meta','Ratings',true),column('potential_role_meta','Potential Role Meta','Ratings',true),
        column('role_slot','Tactical slot','Ratings'),column('role_name','Role','Ratings')] : []),
      column('potential_meta','Potential Position Meta','Ratings',!tactic),
      column('world','Position world rank','Ratings'),
      column('club','Club','Player',true),
      column('age','Age','Player',true),
      column('height_cm','Height (cm)','Player'),
      column('stronger_foot','Stronger foot','Player'),
      column('nationality_code','Primary nationality','Player'),
      ...playerRanges.slice(1).map(([key,title])=>column(key,title,'Player')),
      column('ca','CA','Ability',true),
      column('pa','PA','Ability',true),
      column('headroom','PA − CA','Ability'),
      column('value','Stored fee','Contract',true),
      column('asking_price','Asking price','Contract'),
      column('wage','Wage / week','Contract'),
      column('expiry','Contract expiry','Contract'),
      column('loan_status','Managed-club loan','Contract'),
      column('recruitment_score','Recruitment score','Recruitment',bargains),
      column('commitment',`${query.cost_years || defaults.cost_years}-year commitment`,'Recruitment',bargains),
      ...attributes.map(a=>column(a,label(a) + (hidden.includes(a)?' (hidden)':''),'Attributes')),
      column('actions','Actions','Player',true)
    ];
  }
  function visibleColumns(columns) {
    return TableColumns.ordered(columns,columnLayout.$order).filter(c=>c.required || (columnLayout[c.key] ?? c.defaultVisible));
  }
  function mountColumns(columns) {
    TableColumns.mount($('#scoutColumns'), {
      title:'Player Search columns', columns, visible:visibleColumns(columns).map(c=>c.key), groupLimits:{Attributes:12},order:columnLayout.$order,
      onOrder(order) {
        columnLayout.$order=order;
        library().columnLayout={...columnLayout};
        if (library().last) library().last.columnLayout={...columnLayout};
        persist();
        mountColumns(columns);
        if (resultPage && resultPage.request===STATE.tableRequest) renderResults(resultPage);
      },
      onChange(keys) {
        const selected = new Set(keys);
        for (const c of columns) {
          if (selected.has(c.key) === c.defaultVisible || c.required) delete columnLayout[c.key];
          else columnLayout[c.key] = selected.has(c.key);
        }
        library().columnLayout = {...columnLayout};
        if (library().last) library().last.columnLayout = {...columnLayout};
        persist();
        clearTimeout(columnLoadTimer);
        if (resultPage && resultPage.request === STATE.tableRequest && keys.every(k=>!attributes.includes(k) || resultPage.attributes.includes(k))) {
          renderResults(resultPage);
        } else {
          columnLoadTimer = setTimeout(()=>load(true),200);
        }
      }
    });
  }
  function addAttribute(name = 'Professionalism', limits = {}) {
    const row = document.createElement('div'); row.className = 'scout-attribute';
    row.innerHTML = `<label>Attribute<select data-attribute>${attributes.map(a => `<option value="${esc(a)}">${esc(label(a))}${hidden.includes(a)?' (hidden)':''}</option>`).join('')}</select></label><label>Minimum<input data-min type="number" min="1" max="20" step="1" placeholder="Any"></label><label>Maximum<input data-max type="number" min="1" max="20" step="1" placeholder="Any"></label><button type="button" class="btn ghost">Remove condition</button>`;
    row.querySelector('select').value = name; row.querySelector('[data-min]').value = limits.min ?? ''; row.querySelector('[data-max]').value = limits.max ?? ''; row.querySelector('button').onclick = () => row.remove(); $('#scoutAttributes').append(row);
  }
  function capture() {
    if (!$('#scoutForm').reportValidity() || !$('#fage').reportValidity() || !$('#fca').reportValidity()) return null;
    for (const row of $('#scoutForm').querySelectorAll('.filter-range')) {
      const [minimum,maximum]=row.querySelectorAll('input');
      if (!minimum.disabled && minimum.value!=='' && maximum.value!=='' && minimum.valueAsNumber>maximum.valueAsNumber) {
        row.closest('details').open=true;
        const message=row.firstElementChild.textContent+' minimum exceeds maximum.';
        $('#scoutMessage').textContent=message;
        maximum.setCustomValidity(message);
        maximum.reportValidity();
        maximum.setCustomValidity('');
        return null;
      }
    }
    let conditions;
    try { conditions = conditionEditor.capture(); }
    catch (error) { $('#scoutMessage').textContent = error.message; return null; }
    const attrs = {};
    for (const row of $('#scoutAttributes').children) {
      const a = row.querySelector('select').value, min = row.querySelector('[data-min]').value, max = row.querySelector('[data-max]').value;
      if (!a || Object.hasOwn(attrs,a)) { $('#scoutMessage').textContent = 'Choose each attribute only once.'; return null; }
      attrs[a] = {...(min!==''?{min:Number(min)}:{}),...(max!==''?{max:Number(max)}:{})};
    }
    return {conditions,then_sort:otherSorts,club_uid:selectedClubUid,replace:replacementKey,...Object.fromEntries([...fields,...roleBounds].map(k=>[k,$('#scout-'+k).value])),slot:requestedSlot,role_tactic:requestedTactic,pos:$('#fpos').value,maxage:$('#fage').value,minca:$('#fca').value,uid:$('#fuid').value,attributes:attrs,columnLayout:{...columnLayout},sort:STATE.sort,direction,similar,referenceName};
  }
  function apply(query) {
    selectedClubUid = query.club ? query.club_uid || '' : '';
    replacementKey = query.slot && query.slot !== 'best' ? query.replace || '' : '';
    if (!replacementKey && (query.sort==='role_gain' || query.sort==='similarity' && !query.similar)) query={...query,sort:'meta'};
    referenceName = query.referenceName || '';
    if(query.sort==='scout_rating')query={...query,sort:'meta'};
    [...fields,...roleBounds].forEach(k=>$('#scout-'+k).value=query[k]??defaults[k]??'');
    requestedSlot=query.slot||'best'; requestedTactic=query.role_tactic||'';
    configureRole(activeTactic());
    for (const [id,k] of [['fpos','pos'],['fage','maxage'],['fca','minca'],['fuid','uid']]) $('#'+id).value=query[k]??'';
    STATE.sort=query.sort||'meta'; direction=query.direction||'desc'; similar=query.similar||''; referenceName=query.referenceName||'';
    otherSorts = Array.isArray(query.then_sort) ? query.then_sort.slice(0,2) : [];
    $('#scoutAttributes').replaceChildren(); Object.entries(query.attributes||{}).forEach(([a,limits])=>addAttribute(a,limits));
    conditionEditor.restore(query.conditions);
    $('#scoutMessage').textContent=''; offset=0;
  }
  async function loadFmList() {
    const button = $('#loadFmList'), status = $('#fmListStatus');
    const source=scoutSource();
    button.disabled = true;
    closePlayer();
    status.textContent = 'Reading the FM Player Database list…';
    try {
      const response = await fetch('/api/players/fm-list', {method:'POST'});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || 'Could not read the FM player list.');
      if (source!==scoutSource()) throw Error('The player scan changed. Load the FM list again.');
      fmPool = result.pool;
      poolSource = source;
      $('#leaveFmList').hidden = false;
      configure();
      apply({});
      status.textContent = 'FM Player Database · ' + fmt(result.count) + ' of ' + fmt(result.total)
        + (result.total === 1 ? ' player loaded.' : ' players loaded.')
        + (result.total > result.count ? ' Remaining records are outside the loaded scouting database.' : '');
      await load();
    } catch (error) {
      status.textContent = error.message + (fmPool ? ' The previous list is still selected.' : '');
    } finally {
      button.disabled = !!archivedScan();
    }
  }
  async function exportCsv() {
    const page = resultPage, button = $('#exportPlayerCsv'), status = $('#shortlistExportStatus');
    if (!page || page.request !== STATE.tableRequest || csvPending) return;
    const url = new URL(page.url,location.origin);
    url.pathname += '/csv';
    url.searchParams.set('snapshot', page.d.csv_snapshot || page.d.snapshot);
    url.searchParams.set('csv_columns', visibleColumns(page.catalog).map(c=>c.key).filter(k=>k!=='actions').join(','));
    csvPending = button.disabled = true;
    status.textContent = 'Preparing CSV…';
    try {
      const response = await fetch(url);
      if (!response.ok) throw Error((await response.json()).error || 'Could not export results.');
      const download = document.createElement('a');
      download.download = response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] || 'Rosebot-players.csv';
      download.href = URL.createObjectURL(await response.blob());
      document.body.append(download); download.click(); download.remove();
      setTimeout(()=>URL.revokeObjectURL(download.href),10000);
      status.textContent = `Exported ${fmt(page.d.total)} matching players.`;
    } catch (error) {status.textContent = error.message;}
    finally {
      csvPending = false;
      button.disabled = !resultPage || resultPage.request !== STATE.tableRequest;
    }
  }
  async function exportShortlist() {
    if (!appliedSearch || exporting) return;
    exporting = true;
    const button = $('#exportSearchShortlist'), status = $('#shortlistExportStatus');
    button.disabled = true;
    status.textContent = 'Exporting ' + fmt(total) + ' matching players…';
    try {
      const response = await fetch(appliedSearch, {method:'POST'});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || 'Shortlist export failed.');
      status.textContent = 'Saved ' + result.filename + ' in the FM27 shortlists folder.'
        + (result.ambiguous ? ' Skipped '+fmt(result.ambiguous)+' matches with ambiguous FM IDs.' : '')
        + (result.duplicates ? ' Shared player IDs were included once (' + fmt(result.duplicates) + ' duplicate records).' : '')
        + (result.missing ? ' Skipped ' + fmt(result.missing) + ' records without an FM player ID.' : '');
    } catch (error) {
      status.textContent = error.message;
    } finally {
      exporting = false;
      button.disabled = !appliedSearch;
    }
  }
  function renderResults({d,query,catalog}) {
    const columns = visibleColumns(catalog);
    const showCurrentRole = columns.some(c=>c.key==='role_meta');
    const showCurrentPosition = columns.some(c=>c.key==='meta');
    const textKeys = new Set(['name','pos','club','role_slot','role_name','stronger_foot','nationality_code','loan_status']);
    const align = key => textKeys.has(key) ? ' class="text-cell"' : '';
    const sortNote = $('#scoutSortNote');
    const order = [{field:query.sort,direction:query.direction},...query.then_sort];
    sortNote.hidden = order.length === 1 && columns.some(c=>c.key===query.sort);
    sortNote.textContent = sortNote.hidden ? '' : 'Sorted by ' + order.map(({field,direction})=>
      (catalog.find(c=>c.key===field)?.label || label(field))+' ('+(direction==='asc'?'ascending':'descending')+')').join(' · ');
    $('#head').innerHTML = columns.map(({key,label:title}) => {
      if (key==='actions') return '<th scope="col">Actions</th>';
      const sort = query.sort===key ? (query.direction==='asc'?'ascending':'descending') : 'none';
      const priority = order.findIndex(item=>item.field===key);
      const arrow = priority < 0 ? '' : (order[priority].direction==='asc'?' ↑':' ↓') + (order.length>1 ? String(priority+1) : '');
      return `<th${align(key)} scope="col" aria-sort="${sort}"><button class="text-button" data-sort="${esc(key)}">${esc(title)}${arrow}</button></th>`;
    }).join('');
    $('#head').querySelectorAll('[data-sort]').forEach(b=>b.onclick=event=>{
      const field = b.dataset.sort;
      const priority = order.findIndex(item=>item.field===field);
      const previous = event.shiftKey ? order[priority] : (query.sort===field ? order[0] : null);
      const next = {field,direction:previous ? (previous.direction==='asc'?'desc':'asc') : ScoutSort.firstDirection(field)};
      if (!event.shiftKey) return setOrder([next]);
      if (priority < 0 && order.length >= 3) {
        $('#scoutMessage').textContent = 'Three sort fields selected. Use Sort to change them.';
        return;
      }
      setOrder(priority < 0 ? [...order,next] : order.map((item,i)=>i===priority ? next : item));
    });
    const cell = (r,k) => {
      if(k==='asking_price') return `<td>${askingPriceText(r.asking_price)}</td>`;
      if(k==='world') return worldCell(r.world);
      if(k==='meta' || (k==='potential_meta' && !showCurrentPosition)) return `<td>${formatMeta(r[k], 'Incomplete')}<small>${esc(r.meta_pos||'No eligible position')}</small></td>`;
      if(k==='potential_meta') return `<td>${formatMeta(r.potential_meta, 'Incomplete')}</td>`;
      if(k==='role_meta' || (k==='potential_role_meta' && !showCurrentRole)) {
        const slotLabel = r.role_slot ? RoleProfiles.slotLabel(r.role_slot,r.role_name) : 'No rated slot';
        const best = !query.slot || query.slot==='best';
        const shortLabel = [r.role_slot,RoleProfiles.roleCode(r.role_name)].filter(Boolean).join(' · ') || slotLabel;
        const detail = best ? `<span class="role-full">${esc(slotLabel)}</span><span class="role-short">${esc(shortLabel)}</span>` : '';
        const context = [detail,r.role_score_basis==='position'?'Position model':''].filter(Boolean).join(' · ');
        return `<td class="search-role-score" title="${esc(slotLabel)}">${formatMeta(r[k],'—')}${context?'<small>'+context+'</small>':''}</td>`;
      }
      if(k==='potential_role_meta') return `<td>${formatMeta(r.potential_role_meta,'—')}</td>`;
      if(k==='role_gain') return `<td>${Number.isFinite(r.role_gain) ? (r.role_gain>0?'+':'')+r.role_gain.toFixed(1) : '—'}</td>`;
      if(k==='name') return `<td><button class="text-button" data-open="${esc(r.addr)}" data-role-slot="${esc(r.role_slot||'')}">${esc(r.name)}</button></td>`;
      if(k==='actions') return `<td><button class="btn ghost" data-save-player="${esc(r.addr)}">Save target</button><button class="btn ghost" data-compare-player="${esc(r.addr)}">Compare</button></td>`;
      if(k==='recruitment_score') return `<td><b>${r.recruitment_score??'Unknown'}</b><details><summary>Score breakdown</summary>${Object.entries(r.score_breakdown).map(([name,c])=>`<small>${esc(name)} (${Math.round(c.weight*100)}%): ${c.points??'Unknown'} points</small>`).join('')}</details></td>`;
      let value = attributes.includes(k)?r.attributes[k]:r[k];
      if(k==='similarity') return `<td><b>${value.toFixed(2)}</b><small>${(r.shortfalls||[]).map(s=>`${esc(label(s.attribute))} ${s.difference}`).join(' · ')||'No weighted attribute shortfalls'}</small></td>`;
      if(value==null) value='Unknown'; else if(['value','wage','commitment'].includes(k)) value=money(value); else if(k==='scout_rating') value=value.toFixed(2);
      return `<td${align(k)}>${esc(value)}</td>`;
    };
    $('#rows').innerHTML=d.rows.map(r=>`<tr>${columns.map(c=>cell(r,c.key)).join('')}</tr>`).join('')||`<tr><td colspan="${columns.length}">No matches. Try broader filters.</td></tr>`;
    $('#rows').querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>openPlayer(b.dataset.open,b.dataset.roleSlot,true));
    const compareSlot = query.slot !== 'best' ? query.slot : undefined;
    for(const kind of ['save','compare']) $('#rows').querySelectorAll(`[data-${kind}-player]`).forEach(b=>b.onclick=async()=>{b.disabled=true;try{await Workspace.addFromSearch(b.getAttribute(`data-${kind}-player`),kind,kind==='compare'?compareSlot:undefined)}catch(error){$('#scoutMessage').textContent=error.message}finally{b.disabled=false}});
    $('#scoutSimilarity').hidden=!d.reference;
    $('#scoutSimilarity').innerHTML=d.reference ? `Reference · ${playerLink(d.reference)} (${esc(d.reference.role || d.reference.position)}${d.reference.role ? ' · '+formatMeta(d.reference.role_meta) : ''})` : '';
  }
  async function load(keepPage = false) {
    clearTimeout(columnLoadTimer);
    configure(); const request = STATE.tableRequest = (STATE.tableRequest||0)+1;
    const tactic = activeTactic();
    searchedContext = contextKey(tactic);
    configureRole(tactic);
    appliedSearch = null;
    $('#exportPlayerCsv').disabled = true;
    $('#exportSearchShortlist').disabled = true;
    if (!exporting) $('#shortlistExportStatus').textContent = '';
    const query = capture(); if (!query) return;
    const searchQuery = {...query};
    const offline = !!archivedScan();
    $('#loadFmList').hidden = $('#loadFmList').disabled = offline;
    if (fmPool && poolSource !== scoutSource()) {
      $('#fmListStatus').textContent = 'The scan changed. Reopen the list or choose Show all players.';
      $('#count').textContent='Player list expired'; $('#rows').replaceChildren();
      $('#scoutPage').textContent=''; $('#scoutPrevious').disabled=$('#scoutNext').disabled=true;
      return;
    }
    delete searchQuery.role_tactic;
    delete searchQuery.columnLayout;
    if (tactic) {
      searchQuery.team = tactic.team;
      searchQuery.tactic = String(tactic.tactic_index ?? '');
    } else {
      delete searchQuery.replace;
      if (searchQuery.sort === 'role_gain' || searchQuery.sort === 'similarity' && !query.similar) searchQuery.sort = 'meta';
      delete searchQuery.slot;
      for (const k of roleBounds) delete searchQuery[k];
      if (roleSorts.includes(searchQuery.sort)) searchQuery.sort = 'meta';
    }
    const catalog = searchColumns(tactic,searchQuery);
    if (!catalog.some(column=>column.key===searchQuery.sort && column.key!=='actions')) {
      searchQuery.sort='meta';
      searchQuery.direction='desc';
    }
    searchQuery.then_sort = otherSorts.filter(item=>item && item.field!==searchQuery.sort &&
      catalog.some(c=>c.key===item.field && c.key!=='actions'));
    updateSortControl(catalog,[{field:searchQuery.sort,direction:searchQuery.direction},...searchQuery.then_sort]);
    matchOutput.configure(tactic,searchQuery,fmPool,archivedScan(),STATE.status?.loaded_at);
    mountColumns(catalog);
    const columnNames = visibleColumns(catalog).filter(c=>c.group==='Attributes').map(c=>c.key);
    renderActive(searchQuery);
    if (keepPage !== true) offset=0;
    $('#count').textContent='Searching loaded players…'; $('#scoutMessage').textContent=''; $('#scoutPrevious').disabled=true; $('#scoutNext').disabled=true;
    try {
      const params = new URLSearchParams({...searchQuery,attributes:JSON.stringify(query.attributes),columns:columnNames.join(','),limit:100,offset});
      if (query.conditions) params.set('conditions',JSON.stringify(query.conditions)); else params.delete('conditions');
      if (searchQuery.then_sort.length) params.set('then_sort',JSON.stringify(searchQuery.then_sort)); else params.delete('then_sort');
      if (fmPool) params.set('pool', fmPool);
      const url = scoutingPath('players',params);
      const response = await fetch(url), d = await response.json();
      if (request !== STATE.tableRequest) return;
      if (!response.ok) throw Error(d.error||'Player search failed.');
      STATE.rows=d.rows; offset=d.offset; total=d.total;
      const selectedRole=tactic?.shape?.find(s=>s.slot===searchQuery.slot);
      const countLabel=total===d.loaded ? fmt(total)+' players' : fmt(total)+' of '+fmt(d.loaded)+' players';
      $('#count').textContent=countLabel+(selectedRole?' · '+RoleProfiles.slotLabel(selectedRole.slot,selectedRole.in_poss):'');
      $('#scoutPage').textContent=total?`${offset+1}–${Math.min(offset+100,total)} of ${fmt(total)}`:'No matching players';
      $('#scoutPrevious').disabled=offset===0; $('#scoutNext').disabled=offset+100>=total;
      resultPage = {d, query:searchQuery, catalog, attributes:columnNames, request, url};
      $('#exportPlayerCsv').disabled = csvPending;
      renderResults(resultPage);
      if (STATE.density) drawChart(STATE.density);
      const lib = library();
      lib.columnLayout={...columnLayout};
      lib.last={...query,columnLayout:{...columnLayout}};
      if (tactic) {
        lib.roleFilters ||= {};
        lib.roleFilters[query.role_tactic] = Object.fromEntries(['slot',...roleBounds].map(k=>[k,query[k]]));
      }
      persist(); Workspace.savePreferences();
      if (total && (offline || STATE.status?.game_build?.startsWith('FM27'))) {
        const endpoint = new URL(url,location.origin);
        endpoint.pathname += '/shortlist';
        endpoint.searchParams.set('snapshot',d.csv_snapshot || d.snapshot);
        appliedSearch = endpoint;
        $('#exportSearchShortlist').disabled = exporting;
      }
    } catch(error) {
      if(request!==STATE.tableRequest)return;
      $('#count').textContent='Search failed'; $('#rows').replaceChildren(); $('#scoutPage').textContent=''; $('#scoutMessage').textContent=error.message;
    }
  }
  function findSimilar(player) {
    configure();
    const position=player.research?.position;
    apply({similar:player.key,referenceName:player.name,pos:position||'',sort:'similarity'});
    closePlayer(); $('[data-nav="search"]').click();
  }
  function forSlot(slotId) {
    configure();
    const tactic = activeTactic();
    if (!tactic?.analysis_shape.some(([id])=>id === slotId)) return;
    fmPool = null;
    $('#leaveFmList').hidden = true;
    $('#fmListStatus').textContent = '';
    apply({slot:slotId,sort:'meta'});
    $('[data-nav="search"]').click();
  }
  function forReplacement(player, slotId) {
    configure();
    if (!player?.key || !activeTactic()?.shape?.some(s=>s.slot===slotId && s.meta_role)) return;
    const costs = Object.fromEntries(['minvalue','maxvalue','minwage','maxwage','maxcommitment',...Object.keys(defaults)]
      .map(key=>[key,$('#scout-'+key).value]));
    apply({...costs,slot:slotId,replace:player.key,referenceName:player.name,sort:'role_gain'});
    closePlayer();
    $('[data-nav="search"]').click();
  }
  function resultIndex(address) {
    if (!resultPage || resultPage.request !== STATE.tableRequest) return null;
    const page=resultPage.d, index=page.rows.findIndex(row=>row.addr===address);
    return index<0 ? null : {index:page.offset+index,total:page.total};
  }
  async function neighbor(address, step) {
    const here=resultIndex(address);
    if (!here || ![-1,1].includes(step)) return null;
    const target=here.index+step;
    if (target<0 || target>=here.total) return null;
    if (target<resultPage.d.offset || target>=resultPage.d.offset+resultPage.d.rows.length) {
      offset=Math.floor(target/100)*100;
      await load(true);
      if (!resultPage || resultPage.request!==STATE.tableRequest) return null;
    }
    return resultPage.d.rows[target-resultPage.d.offset] || null;
  }
  function forClub(uid, name) {
    configure();
    fmPool = null;
    $('#leaveFmList').hidden = true;
    $('#fmListStatus').textContent = '';
    apply({club_uid:String(uid),club:name});
    $('[data-nav="search"]').click();
  }
  return {init,load,findSimilar,forSlot,forReplacement,forClub,tacticChanged,resultIndex,neighbor};
})();
Scouting.init();
