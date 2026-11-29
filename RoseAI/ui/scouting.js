/* Advanced search over the retained live population. No changes to the game. */
const Scouting = window.Scouting = (() => {
  const esc = escapeText, STORAGE = 'rosebot.scouting.v1';
  const fields = ['minage','maxca','minpa','maxpa','mingap','maxgap','minvalue','maxvalue','minwage','maxwage','minmeta','maxmeta','minpotentialmeta','maxpotentialmeta','club','contract','expiry_before','rating','minrating','maxrating','minrecruitment','maxrecruitment','maxcommitment','cost_years','wage_multiplier','extra_fees','cost_benchmark'];
  const defaults = {cost_years:'3',wage_multiplier:'1',extra_fees:'0',cost_benchmark:'10000000'};
  let appliedSearch = null, exporting = false;
  let fmPool = null;
  let saved = {}, attributes = [], hidden = [], offset = 0, total = 0, direction = 'desc', similar = '', referenceName = '', currentScope = '', columnNames = [];
  try { saved = JSON.parse(localStorage.getItem(STORAGE) || '{}'); } catch {}
  if (!saved || typeof saved !== 'object' || Array.isArray(saved)) saved = {};
  const label = name => name.replace(/([a-z])([A-Z])/g, '$1 $2');
  const scope = () => window.Workspace?.scoutingScope() || 'Default career';
  const library = () => saved[scope()] ||= {searches: [], last: null};
  function persist() { try { localStorage.setItem(STORAGE, JSON.stringify(saved)); } catch { $('#scoutMessage').textContent = 'Could not save searches. Browser storage may be full.'; } }
  function init() {
    const card = $('#rows').closest('.card');
    card.querySelector('h2').textContent = 'Player scouting database';
    for (const [id, title, max] of [['fage','Maximum age',120],['fca','Minimum CA',200]]) {
      const input = document.createElement('input'); input.id = id; input.type = 'number'; input.min = 0; input.max = max; input.placeholder = title; input.setAttribute('aria-label',title); input.onchange = () => load();
      const wrapper = document.createElement('label'); wrapper.className = 'scout-basic'; wrapper.textContent = title; wrapper.append(input); $('#'+id).replaceWith(wrapper);
    }
    const section = document.createElement('section'); section.className = 'scout-controls';
    const number = (name,title,max) => `<label>${title}<input id="scout-${name}" type="number" min="0" ${max==null?'':`max="${max}"`} step="any" placeholder="Any"></label>`;
    section.innerHTML = `<p class="muted">Search every retained men's player, including unranked records. CA, PA and attributes are read values; Meta and similarity are Rosebot calculations. Unknown values do not pass active filters.</p>
      <div class="action-row"><label>Saved search <select id="scoutSaved"><option value="">Choose a search</option></select></label><button class="btn ghost" id="scoutLoad">Load search</button><button class="btn ghost" id="scoutDelete">Delete search</button><input id="scoutName" maxlength="80" aria-label="Search name" placeholder="Name this search"><button class="btn ghost" id="scoutSave">Save search</button><button class="btn ghost" id="scoutReset">Clear filters</button></div>
      <div class="action-row"><span>Quick lists</span><button class="btn ghost" id="scoutTop">Top players</button><button class="btn ghost" id="scoutPromising">Most promising</button><button class="btn ghost" id="scoutBargains">Bargains</button><label><input type="checkbox" id="scoutIntel"> Show recruitment scores and costs</label></div>
      <details id="scoutAdvanced"><summary>Advanced filters, ratings and cost scenarios</summary><form id="scoutForm">
        <div class="scout-fields">${number('minage','Minimum age',120)}${number('maxca','Maximum CA',200)}${number('minpa','Minimum PA',200)}${number('maxpa','Maximum PA',200)}${number('mingap','Minimum PA − CA',200)}${number('maxgap','Maximum PA − CA',200)}${number('minvalue','Minimum stored fee (£)',1e12)}${number('maxvalue','Maximum stored fee (£)',1e12)}${number('minwage','Minimum wage / week (£)',1e9)}${number('maxwage','Maximum wage / week (£)',1e9)}${number('minmeta','Minimum current Meta')}${number('maxmeta','Maximum current Meta')}${number('minpotentialmeta','Minimum Potential Meta')}${number('maxpotentialmeta','Maximum Potential Meta')}
        <label>Club name<input id="scout-club" placeholder="For example: RAN"></label><label>Contract<select id="scout-contract"><option value="">Any</option><option value="free">Unattached</option><option value="contracted">Has contract</option><option value="expiring">Expires in next 365 days</option></select></label><label>Contract expires on/before<input id="scout-expiry_before" type="date"></label></div>
        <p class="muted">Attributes use the displayed 1–20 scale. Fee 0 means unattached; a zero stored fee at a club is unknown. Wages are current contracts, not new demands. Meta uses the selected position, or the best natural/established position. The positional leader in the loaded save scores 99.</p>
        <div id="scoutAttributes"></div><div class="action-row"><button class="btn ghost" type="button" id="scoutAddAttribute">Add attribute condition</button><button class="btn" type="submit">Apply filters</button><button class="btn ghost" type="button" id="scoutProspects">Under-19 prospects</button></div>
        <h3>Role and custom attribute ratings</h3><p class="muted">Scout ratings use a weighted mean of raw attributes on a 1–100 scale. Negative weights favour lower attributes. Role presets require an established position; custom models use your position filter. Custom scout ratings are separate from positional Meta.</p>
        <div class="scout-fields"><label>Rating model<select id="scout-rating"><option value="">Current ability only</option><option value="custom">Custom attribute model</option></select></label>${number('minrating','Minimum scout rating',100)}${number('maxrating','Maximum scout rating',100)}${number('minrecruitment','Minimum recruitment score',100)}${number('maxrecruitment','Maximum recruitment score',100)}</div>
        <details id="scoutWeightsPanel"><summary>Inspect or edit attribute weights</summary><div id="scoutWeights"></div><button type="button" id="scoutAddWeight" class="btn ghost">Add weighted attribute</button><p class="muted">Editing a preset creates a custom model. Save the search to keep your weights.</p></details>
        <h3>Acquisition cost scenario</h3><div class="scout-fields">${number('cost_years','Years of wages',5)}${number('wage_multiplier','Current wage multiplier',5)}${number('extra_fees','Extra fees / bonuses (£)',1e9)}${number('cost_benchmark','Cost benchmark for score (£)',1e12)}${number('maxcommitment','Maximum total commitment (£)',1e12)}</div>
        <p class="muted">Estimated commitment = stored fee + 52 × current weekly wage × multiplier × years + extra fees. The same allowance applies to each candidate. This is a planning scenario, not a quote or a check of your club budget. Unknown fees or wages stay unknown.</p><button class="btn" type="submit">Apply ratings and costs</button>
      </form></details>
      <details><summary>Choose attribute columns (up to 12)</summary><div id="scoutColumns" class="scout-columns"></div></details>
      <p id="scoutSimilarity" class="muted" hidden></p><p id="scoutModelNote" class="muted" hidden></p><p id="scoutMessage" role="status"></p>`;
    card.querySelector('.filters').after(section);
    const pager = document.createElement('div'); pager.className = 'scout-pager'; pager.innerHTML = '<button class="btn ghost" id="scoutPrevious">Previous</button><span id="scoutPage" aria-live="polite"></span><button class="btn ghost" id="scoutNext">Next</button>'; card.append(pager);
    $('#scoutForm').onsubmit = event => { event.preventDefault(); load(); };
    $('#scoutAddAttribute').onclick = () => addAttribute();
    $('#scoutPrevious').onclick = () => { offset = Math.max(0,offset-100); load(true); };
    $('#scoutNext').onclick = () => { offset += 100; load(true); };
    $('#scoutReset').onclick = () => { apply({}); load(); };
    $('#scoutProspects').onclick = () => { apply({maxage:'18',minpa:'160',maxvalue:'3000000',attributes:{Professionalism:{min:15}},sort:'pa'}); $('#scoutAdvanced').open = true; load(); };
    $('#scoutTop').onclick = () => { apply({sort:'ca',details:true,intel:true}); load(); };
    $('#scoutPromising').onclick = () => { apply({sort:'pa',maxage:'21',minpa:'140',details:true,intel:true}); load(); };
    $('#scoutBargains').onclick = () => { apply({sort:'recruitment_score',minca:'100',maxcommitment:'10000000',details:true,intel:true}); load(); };
    $('#scoutIntel').onchange = () => load();
    $('#scout-rating').onchange = () => { renderWeights(STATE.status?.scout_profiles?.[$('#scout-rating').value]||{}); $('#scoutIntel').checked=true; };
    $('#scoutAddWeight').onclick = () => { $('#scout-rating').value='custom'; addWeight(); };
    for (const [id,min,step] of [['cost_years',1,1],['wage_multiplier',.1,.1],['cost_benchmark',1,1]]) { $('#scout-'+id).min=min; $('#scout-'+id).step=step; }
    $('#scoutSave').onclick = () => {
      const name = $('#scoutName').value.trim();
      if (!name) { $('#scoutMessage').textContent = 'Enter a name for this search.'; $('#scoutName').focus(); return; }
      const query = capture(); if (!query) return;
      const lib = library(), existing = lib.searches.find(s => s.name === name);
      if (existing) existing.query = query; else lib.searches.push({name,query});
      persist(); renderSaved(); $('#scoutSaved').value = name; $('#scoutMessage').textContent = 'Saved search: '+name;
    };
    $('#scoutLoad').onclick = () => { const item = library().searches.find(s => s.name === $('#scoutSaved').value); if (item) { apply(item.query); $('#scoutName').value = item.name; load(); } };
    $('#scoutDelete').onclick = () => { const lib = library(); lib.searches = lib.searches.filter(s => s.name !== $('#scoutSaved').value); persist(); renderSaved(); };
    arrangeFilters(card,section);
  }
  function arrangeFilters(card,section){
    const sidebar=document.createElement('aside'),main=document.createElement('div');sidebar.className='table-sidebar search-sidebar';main.className='table-main';
    const heading=document.createElement('h2');heading.textContent='Search players';$('#fuid').placeholder='Name or UID';sidebar.append(heading,$('#fuid'));
    const quick=section.children[2];quick.classList.add('filter-quick');quick.querySelector('span')?.remove();sidebar.append(quick);
    for(const [title,action] of [['End of contract',()=>{$('#scout-contract').value='expiring';load()}],['My club',()=>{const club=STATE.analysis?.club;if(club){$('#scout-club').value=club;load()}else $('#scoutMessage').textContent='Analyse your club first.'}]]){const b=document.createElement('button');b.type='button';b.className='btn ghost';b.textContent=title;b.onclick=action;quick.append(b)}
    const active=document.createElement('div');active.id='searchActive';active.className='filter-active';sidebar.append(active,$('#scoutReset'));
    const form=$('#scoutForm');
    const group=(name,nodes,open=false)=>{const d=document.createElement('details');d.open=open;const summary=document.createElement('summary');summary.textContent=name;d.append(summary,...nodes);return d};
    const input=id=>$('#'+id).closest('label')||$('#'+id);
    const pitch=document.createElement('div');pitch.className='filter-pitch';pitch.id='searchPitch';pitch.setAttribute('aria-label','Search position');pitch.innerHTML=FilterDesk.positions.map(([p,x,y])=>`<button type="button" data-position="${p}" aria-label="${p} position" aria-pressed="false" style="left:${x}%;top:${y}%">${p}</button>`).join('');
    pitch.querySelectorAll('button').forEach(b=>b.onclick=()=>{$('#fpos').value=$('#fpos').value===b.dataset.position?'':b.dataset.position;load()});
    const nodes=[group('Position',[$('#fpos'),pitch],true),group('Quality & age',['scout-minage','fage','fca','scout-maxca','scout-minpa','scout-maxpa','scout-minmeta','scout-maxmeta'].map(input),true),group('Development',['scout-mingap','scout-maxgap','scout-minpotentialmeta','scout-maxpotentialmeta'].map(input)),group('Financial',['scout-minvalue','scout-maxvalue','scout-minwage','scout-maxwage'].map(input)),group('Club & availability',['scout-club','scout-contract','scout-expiry_before'].map(input)),group('Attributes',[$('#scoutAttributes'),$('#scoutAddAttribute'),$('#scoutProspects')]),group('Role & recruitment rating',['scout-rating','scout-minrating','scout-maxrating','scout-minrecruitment','scout-maxrecruitment'].map(input).concat([$('#scoutWeightsPanel')])),group('Cost scenario',['scout-cost_years','scout-wage_multiplier','scout-extra_fees','scout-cost_benchmark','scout-maxcommitment'].map(input))];
    const applyButton=document.createElement('button');applyButton.className='btn';applyButton.type='submit';applyButton.textContent='Apply filters';nodes.find(n=>n.querySelector('summary')?.textContent==='Role & recruitment rating').hidden=true;form.replaceChildren(...nodes,applyButton);sidebar.append(form);
    const saved=group('Saved filters',[section.querySelector('.action-row')]);sidebar.append(saved);
    const columns=group('Table columns',[$('#moreColumns').closest('label'),$('#scoutColumns')]);sidebar.append(columns,$('#scoutMessage'));
    const note=document.createElement('p');note.textContent='Ranges exclude unknown values. Meta uses the selected position. Without a selection it prefers the best scorable natural position, then established outfield positions. The world leader at that position scores 99. Potential Meta uses the same benchmark and can exceed 99. Costs are estimates.';sidebar.append(note);
    const advanced=$('#scoutAdvanced');advanced.hidden=true;sidebar.append(advanced);
    const prices=document.createElement('p');prices.className='muted';prices.textContent='Value is the stored transfer value. Asking price stays blank unless Rosebot can verify the amount set by the club.';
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
    const importButton = document.createElement('button');
    importButton.type = 'button';
    importButton.className = 'btn';
    importButton.id = 'loadFmList';
    importButton.textContent = 'Load FM list (Ctrl+L)';
    importButton.title = 'Load the results from Recruitment > Player Database in FM27';
    importButton.setAttribute('aria-keyshortcuts', 'Control+L');
    importButton.onclick = loadFmList;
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
        event.preventDefault();
        if (event.repeat) return;
        if ($('[data-nav="staff"]')?.getAttribute('aria-current') === 'page') {
          const directory = $('[data-staff-pane="directory"]');
          if (directory && directory.getAttribute('aria-pressed') !== 'true') directory.click();
          $('#loadFmStaff').click();
        } else if (!importButton.disabled) loadFmList();
      }
    });
    toolbar.append($('#count'), importButton, all, exportButton);
    const poolStatus = document.createElement('div');
    poolStatus.id = 'fmListStatus';
    poolStatus.setAttribute('role', 'status');
    const exportStatus = document.createElement('div');
    exportStatus.id = 'shortlistExportStatus';
    exportStatus.setAttribute('role', 'status');
    main.append(toolbar,poolStatus,exportStatus,prices,$('#scoutSimilarity'),$('#scoutModelNote'),card.querySelector('.scroll'),card.querySelector('.scout-pager'));
    card.replaceChildren(sidebar,main);card.classList.add('search-desk');
    form.addEventListener('change',event=>{if(!event.target.closest('#scoutWeightsPanel')&&!event.target.closest('#scoutAttributes'))load()});
  }
  function renderActive(query){
    const ignore=new Set(['weights','intel','columns','sort','direction','similar','referenceName','details',...Object.keys(defaults)]);
    const items=Object.entries(query).filter(([k,v])=>!ignore.has(k)&&k!=='attributes'&&v!==''&&v!=null);
    if(Object.keys(query.attributes||{}).length)items.push(['attributes',Object.keys(query.attributes).length+' conditions']);
    $('#searchActive').innerHTML=items.map(([k,v])=>`<button type="button" class="filter-chip" data-remove-search="${esc(k)}">${esc(({pos:'Position',maxage:'Age ≤',minca:'CA ≥',uid:'Name',minpa:'PA ≥',minpotentialmeta:'Potential Meta ≥',maxpotentialmeta:'Potential Meta ≤',contract:'Contract'})[k]||k)}: ${esc(v)} ×</button>`).join('')||'<span>No filters active</span>';
    $('#searchActive').querySelectorAll('button').forEach(b=>b.onclick=()=>{const k=b.dataset.removeSearch;const q=capture();if(!q)return;q[k]=k==='attributes'?{}:'';apply(q);load()});
    $('#searchPitch').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.position===query.pos)));
  }
  function renderSaved() { $('#scoutSaved').replaceChildren(new Option('Choose a search',''), ...library().searches.map(s => new Option(s.name,s.name))); }
  function configure() {
    if (!attributes.length) {
      attributes = [...new Set([...(STATE.status?.attributes || []),...(STATE.status?.person_attributes || [])])].sort(); hidden = STATE.status?.hidden_attributes || [];
      // The community positional model supplies Meta.
      $('#scoutColumns').innerHTML = attributes.map(a => `<label><input type="checkbox" value="${esc(a)}"> ${esc(label(a))}${hidden.includes(a)?' (hidden)':''}</label>`).join('');
      $('#scoutColumns').onchange = event => {
        const chosen = [...$('#scoutColumns').querySelectorAll(':checked')];
        if (chosen.length > 12) { event.target.checked = false; $('#scoutMessage').textContent = 'Choose at most 12 attribute columns.'; return; }
        columnNames = chosen.map(n => n.value); load();
      };
    }
    if (currentScope !== scope()) { currentScope = scope(); renderSaved(); if (library().last) apply(library().last); else apply({}); }
  }
  function addAttribute(name = 'Professionalism', limits = {}) {
    const row = document.createElement('div'); row.className = 'scout-attribute';
    row.innerHTML = `<label>Attribute<select data-attribute>${attributes.map(a => `<option value="${esc(a)}">${esc(label(a))}${hidden.includes(a)?' (hidden)':''}</option>`).join('')}</select></label><label>Minimum<input data-min type="number" min="1" max="20" step="1" placeholder="Any"></label><label>Maximum<input data-max type="number" min="1" max="20" step="1" placeholder="Any"></label><button type="button" class="btn ghost">Remove condition</button>`;
    row.querySelector('select').value = name; row.querySelector('[data-min]').value = limits.min ?? ''; row.querySelector('[data-max]').value = limits.max ?? ''; row.querySelector('button').onclick = () => row.remove(); $('#scoutAttributes').append(row);
  }
  function renderWeights(weights) { $('#scoutWeights').replaceChildren(); Object.entries(weights).forEach(([a,w])=>addWeight(a,w)); }
  function addWeight(name='Pace', weight=1) {
    const row=document.createElement('div'); row.className='scout-attribute';
    row.innerHTML=`<label>Weighted attribute<select>${attributes.map(a=>`<option value="${esc(a)}">${esc(label(a))}</option>`).join('')}</select></label><label>Weight (−10 to 10)<input type="number" min="-10" max="10" step="any" aria-label="Attribute weight"></label><button class="btn ghost" type="button">Remove weight</button>`;
    row.querySelector('select').value=name; row.querySelector('input').value=weight;
    row.onchange=()=>$('#scout-rating').value='custom';
    row.querySelector('button').onclick=()=>{row.remove();$('#scout-rating').value='custom'};
    $('#scoutWeights').append(row);
  }
  function capture() {
    if (!$('#scoutForm').reportValidity() || !$('#fage').reportValidity() || !$('#fca').reportValidity()) return null;
    const attrs = {};
    for (const row of $('#scoutAttributes').children) {
      const a = row.querySelector('select').value, min = row.querySelector('[data-min]').value, max = row.querySelector('[data-max]').value;
      if (!a || Object.hasOwn(attrs,a)) { $('#scoutMessage').textContent = 'Choose each attribute only once.'; return null; }
      attrs[a] = {...(min!==''?{min:Number(min)}:{}),...(max!==''?{max:Number(max)}:{})};
    }
    const weights={};
    for(const row of $('#scoutWeights').children) { const a=row.querySelector('select').value, value=row.querySelector('input').value; if(Object.hasOwn(weights,a)||value===''){ $('#scoutMessage').textContent='Use each weighted attribute once and enter its weight.'; return null; } weights[a]=Number(value); }
    return {...Object.fromEntries(fields.map(k=>[k,$('#scout-'+k).value])),weights,intel:$('#scoutIntel').checked,pos:$('#fpos').value,maxage:$('#fage').value,minca:$('#fca').value,uid:$('#fuid').value,attributes:attrs,columns:columnNames,sort:STATE.sort,direction,similar,referenceName,details:$('#moreColumns').checked};
  }
  function apply(query) {
    query={...query,rating:'',weights:{},minrating:'',maxrating:''};if(query.sort==='scout_rating')query.sort='meta';
    fields.forEach(k=>$('#scout-'+k).value=query[k]??defaults[k]??'');
    $('#scoutIntel').checked=!!query.intel; renderWeights(query.weights||STATE.status?.scout_profiles?.[query.rating]||{});
    for (const [id,k] of [['fpos','pos'],['fage','maxage'],['fca','minca'],['fuid','uid']]) $('#'+id).value=query[k]??'';
    STATE.sort=query.sort||'meta'; direction=query.direction||'desc'; similar=query.similar||''; referenceName=query.referenceName||'';
    $('#moreColumns').checked=!!query.details; columnNames=(query.columns||[]).filter(a=>attributes.includes(a));
    $('#scoutColumns').querySelectorAll('input').forEach(n=>n.checked=columnNames.includes(n.value));
    $('#scoutAttributes').replaceChildren(); Object.entries(query.attributes||{}).forEach(([a,limits])=>addAttribute(a,limits));
    $('#scoutMessage').textContent=''; offset=0;
  }
  async function loadFmList() {
    const button = $('#loadFmList'), status = $('#fmListStatus');
    button.disabled = true;
    $('#drawer').classList.remove('open');
    $('[data-nav="search"]').click();
    status.textContent = 'Reading the FM Player Database list…';
    try {
      const response = await fetch('/api/players/fm-list', {method:'POST'});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || 'Could not read the FM player list.');
      fmPool = result.pool;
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
      button.disabled = false;
    }
  }
  async function exportShortlist() {
    if (!appliedSearch || exporting) return;
    exporting = true;
    const button = $('#exportSearchShortlist'), status = $('#shortlistExportStatus');
    button.disabled = true;
    status.textContent = 'Exporting ' + fmt(total) + ' matching players…';
    try {
      const response = await fetch('/api/players/shortlist?' + appliedSearch, {method:'POST'});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || 'Shortlist export failed.');
      status.textContent = 'Saved ' + result.filename + ' in the FM27 shortlists folder. Open Shortlists in Football Manager and load the file.'
        + (result.duplicates ? ' Shared player IDs were included once (' + fmt(result.duplicates) + ' duplicate records).' : '')
        + (result.missing ? ' Skipped ' + fmt(result.missing) + ' records without an FM player ID.' : '');
    } catch (error) {
      status.textContent = error.message;
    } finally {
      exporting = false;
      button.disabled = !appliedSearch;
    }
  }
  async function load(keepPage = false) {
    configure(); const request = STATE.tableRequest = (STATE.tableRequest||0)+1;
    appliedSearch = null;
    $('#exportSearchShortlist').disabled = true;
    if (!exporting) $('#shortlistExportStatus').textContent = '';
    const query = capture(); if (!query) return;
    renderActive(query);
    if (keepPage !== true) offset=0;
    $('#count').textContent='Searching loaded players…'; $('#scoutMessage').textContent=''; $('#scoutPrevious').disabled=true; $('#scoutNext').disabled=true;
    try {
      const params = new URLSearchParams({...query,weights:JSON.stringify(query.weights),attributes:JSON.stringify(query.attributes),columns:columnNames.join(','),limit:100,offset});
      if (fmPool) params.set('pool', fmPool);
      const response = await fetch('/api/players?'+params), d = await response.json();
      if (request !== STATE.tableRequest) return;
      if (!response.ok) throw Error(d.error||'Player search failed.');
      STATE.rows=d.rows; offset=d.offset; total=d.total;
      $('#count').textContent=fmt(total)+(total===1?' match / ':' matches / ')+fmt(d.loaded)+' loaded';
      $('#scoutPage').textContent=total?`${offset+1}–${Math.min(offset+100,total)} of ${fmt(total)}`:'No matching players';
      $('#scoutPrevious').disabled=offset===0; $('#scoutNext').disabled=offset+100>=total;
      const intel=query.intel||['scout_rating','recruitment_score','commitment'].includes(STATE.sort);
      const columns=[['name','Player'],['club','Club'],['age','Age'],['ca','CA'],['pa','PA'],['headroom','PA − CA'],['meta','Meta'],['potential_meta','Potential Meta'],['value','Value'],['asking_price','Asking price'],...(intel?[...(query.rating?[['scout_rating','Scout rating']]:[]),['recruitment_score','Recruitment score'],['commitment',`${d.recruitment.years}-year commitment`]]:[]),...(d.reference?[['similarity','Similarity']]:[]),['world','World rank'],...($('#moreColumns').checked?[['pos','Positions'],['wage','Wage / week'],['expiry','Contract expiry']]:[]),...columnNames.map(a=>[a,label(a)]),['actions','Actions']];
      $('#head').innerHTML=columns.map(([k,title])=>`<th ${['actions'].includes(k)?'':`aria-sort="${STATE.sort===k?(direction==='asc'?'ascending':'descending'):'none'}"`}>${['actions'].includes(k)?esc(title):`<button class="text-button" data-sort="${esc(k)}">${esc(title)}${STATE.sort===k?(direction==='asc'?' ↑':' ↓'):''}</button>`}</th>`).join('');
      $('#head').querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>{direction=STATE.sort===b.dataset.sort?(direction==='asc'?'desc':'asc'):['name','club','age','value','asking_price','wage','expiry','pos','world'].includes(b.dataset.sort)?'asc':'desc';STATE.sort=b.dataset.sort;load();});
      const cell = (r,k) => {
        if(k==='asking_price') return `<td>${askingPriceText(r.asking_price)}</td>`;
        if(k==='world') return worldCell(r.world);
        if(k==='meta') return `<td>${formatMeta(r.meta, 'Incomplete')}<small>${esc(r.meta_pos||'No eligible position')}</small></td>`;
        if(k==='potential_meta') return `<td>${formatMeta(r.potential_meta, 'Incomplete')}</td>`;
        if(k==='name') return `<td><button class="text-button" data-open="${esc(r.addr)}">${esc(r.name)}</button></td>`;
        if(k==='actions') return `<td><button class="btn ghost" data-save-player="${esc(r.addr)}">Save target</button><button class="btn ghost" data-compare-player="${esc(r.addr)}">Compare</button></td>`;
        if(k==='recruitment_score') return `<td><b>${r.recruitment_score??'Unknown'}</b><details><summary>Score breakdown</summary>${Object.entries(r.score_breakdown).map(([name,c])=>`<small>${esc(name)} (${Math.round(c.weight*100)}%): ${c.points??'Unknown'} points</small>`).join('')}</details></td>`;
        let value = attributes.includes(k)?r.attributes[k]:r[k];
        if(k==='similarity') return `<td><b>${value.toFixed(2)}</b><small>${(r.shortfalls||[]).map(s=>`${esc(label(s.attribute))} ${s.difference}`).join(' · ')||'No weighted attribute shortfalls'}</small></td>`;
        if(value==null) value='Unknown'; else if(['value','wage','commitment'].includes(k)) value=money(value); else if(k==='scout_rating') value=value.toFixed(2);
        return `<td>${esc(value)}</td>`;
      };
      $('#rows').innerHTML=d.rows.map(r=>`<tr>${columns.map(([k])=>cell(r,k)).join('')}</tr>`).join('')||`<tr><td colspan="${columns.length}">No matches. Broaden your filters or clear them to browse the loaded population.</td></tr>`;
      $('#rows').querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>openPlayer(b.dataset.open));
      for(const kind of ['save','compare']) $('#rows').querySelectorAll(`[data-${kind}-player]`).forEach(b=>b.onclick=async()=>{b.disabled=true;try{await Workspace.addFromSearch(b.getAttribute(`data-${kind}-player`),kind)}catch(error){$('#scoutMessage').textContent=error.message}finally{b.disabled=false}});
      $('#scoutModelNote').hidden=!intel; $('#scoutModelNote').textContent=intel?`${'Community positional Meta'} model. ${d.recruitment.note}`:'';
      $('#scoutSimilarity').hidden=!d.reference; $('#scoutSimilarity').innerHTML=d.reference?`Reference: ${playerLink(d.reference)} · ${esc(d.reference.position)}. ${esc(d.similarity_note)}`:'';
      if (STATE.density) drawChart(STATE.density);
      library().last=query; persist(); Workspace.savePreferences();
      if (total && STATE.status?.game_build?.startsWith('FM27')) {
        params.set('snapshot', d.snapshot);
        appliedSearch = params.toString();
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
    apply({similar:player.key,referenceName:player.name,pos:position||'',sort:'similarity',details:true});
    $('#drawer').classList.remove('open'); $('[data-nav="search"]').click(); load();
  }
  return {init,load,findSimilar};
})();
Scouting.init();
