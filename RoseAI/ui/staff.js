/* The same directory renders FM staff searches and the Rangers export. */
const Staff = (() => {
  const esc=escapeText;
  const hasSnapshot = CAREER.id === 'rangers';
  let desk, fmPool = null, filePool = null, appliedQuery=null;
  let source = hasSnapshot ? 'club' : 'recruitment';
  let request=0, page=0, payload, loadedTeam=null, timer, sort='role_rating', direction='desc';
  let assignment = null;
  let roleKey = 'at';
  function jobLabel(row) {
    if (!row.job) return row.squad || 'Unknown';
    return row.squad ? row.squad + ' ' + row.job : row.job;
  }
  const sets={
    roles:[],
    stars:[],
    coaching:['Attacking','Defending','Technical','Tactical','Authority','Determination','Motivating'],
    scouting:['Judging ability','Judging potential','Adaptability','Tactical knowledge','Data analysis'],
    medical:['Physiotherapy','Sports science','Fitness','Determination'],
    youth:['Working with youngsters','Judging potential','People management','Determination','Motivating'],
    goalkeeping:['GK distribution','GK handling','GK shot stopping','Determination','Motivating']
  };
  const abbreviations={'Judging ability':'J. ability','Judging potential':'J. potential','Working with youngsters':'Youngsters','People management':'Management','Tactical knowledge':'Tact. knowledge','Determination':'Determ.','GK distribution':'GK dist.','GK handling':'GK handling','GK shot stopping':'GK stopping'};
  const extraColumns = new Set(['age','ca','pa','wage','expires','nationality']);
  function prepareAssignment(area) {
    assignment = area;
    if (source === 'club' && !filePool) {
      source = 'archive';
      $('#staffSource').value = source;
    }
    const {fields, minimums, primary} = area.staff_search;
    const previous = Object.fromEntries(Object.entries(desk.state).filter(([k,v])=>
      !k.startsWith('attr:') && k!=='search' && !(k==='club' && v==='__mine__')));
    desk.clear();
    clearTimeout(timer);
    desk.set({...previous,...Object.fromEntries(Object.entries(minimums).map(([name,min])=>['attr:'+name,{min}]))},false);
    const view = $('#staffView');
    view.querySelector('[value="assignment"]')?.remove();
    view.add(new Option(area.name, 'assignment'));
    view.value = 'assignment';
    sets.assignment = [primary,...fields.filter(field=>field!==primary)];
    roleKey = area.key;
    if ($('#staffRole').options.length) $('#staffRole').value = roleKey;
    $('#staffMinStars').value = '';
    sort = 'role_rating';
    direction = 'desc';
    page = 0;
  }
  function init(container){
    container.innerHTML=`<section class="staff-directory-shell"><h2>Staff directory</h2>
      <div class="desk-toolbar staff-source-tools" aria-label="Staff data source">
        <div class="desk-actions"><button class="btn" id="loadFmStaff" title="Load the FM Staff Recruitment list (Ctrl+L)">Load FM staff list</button>
        ${hasSnapshot ? '<button class="btn ghost" id="staffReload">Reload staff</button>' : ''}</div></div>
      <div id="staffImportStatus" role="status"></div>
      <div class="staff-workspace"><aside id="staffFilters" class="table-sidebar"></aside><div class="table-main">
      <div class="desk-toolbar staff-view-tools"><label class="desk-field">Table view<select id="staffView"><option value="roles">Role ratings</option><option value="coaching">Coaching attributes</option><option value="scouting">Scouting & analysis</option><option value="medical">Medical & fitness</option><option value="youth">Youth development</option><option value="goalkeeping">Goalkeeping</option></select></label>
      <div id="staffRoleBar" class="staff-role-bar"><label class="desk-field">Compare for<select id="staffRole" aria-label="Compare for"><option value="at">Attacking Tactical</option></select></label>
        <label class="desk-field" id="staffMinLabel">Minimum solo stars<select id="staffMinStars"><option value="">Any</option>${Array.from({length:10},(_,i)=>(i+1)/2).map(n=>`<option value="${n}">${n}</option>`).join('')}</select></label></div></div>
      <div id="staffRoleNote" class="source-line"></div>
      <details id="staffRatingGuide"><summary>How role ratings work</summary>
        <p>Solo stars estimate a hired coach assigned to one training area full-time. Shared duties can reduce the rating. A range shows what the missing attributes allow. The minimum filter uses the lower end. Open a name to try values from the FM profile.</p>
        <p>On the 100-point scale, 50 earns 3 stars, 60 earns 3.5, 70 earns 4, 80 earns 4.5 and 90 earns 5. <a href="https://fm27database.wiki/tools/coach-calculator/" target="_blank" rel="noopener">FM27 formula and thresholds</a></p>
        <p>For other jobs, Rosebot averages the listed key attributes on the 1–20 scale. <a href="https://www.fmworkbench.com/fm27-hoyd-youth-intake-scouting-guide" target="_blank" rel="noopener">FM27 staff role guide</a></p></details>
      <div id="staffStatus" class="table-status" role="status">Loading staff…</div><div id="staffDate" class="source-line"></div><div class="table-scroll staff-scroll" tabindex="0" role="region" aria-label="Staff results"><table><thead id="staffHead"></thead><tbody id="staffRows"></tbody></table></div><div class="table-pager"><button id="staffPrevious" class="btn ghost">Previous</button><span id="staffPage"></span><button id="staffNext" class="btn ghost">Next</button></div></div></div></section>`;
    $('#staffView').add(new Option('Coaching stars', 'stars'), 1);
    if (hasSnapshot) {
      const label = document.createElement('label');
      label.textContent = 'Directory source';
      const select = document.createElement('select');
      select.id = 'staffSource';
      select.add(new Option('Current Rangers staff', 'club'));
      select.add(new Option('FM Staff Recruitment', 'recruitment'));
      select.add(new Option('Dated world snapshot', 'archive'));
      label.append(select);
      container.querySelector('.staff-source-tools').prepend(label);
      label.className = 'desk-field';
      select.onchange = () => {
        if (select.value === 'recruitment' && !fmPool) {
          select.value = source;
          return importStaff();
        }
        source = select.value;
        filePool = null;
        desk.set({club:source === 'club' ? '__mine__' : ''}, false);
        page = 0;
        $('#staffImportStatus').textContent = '';
        load();
      };
    }
    const reset=()=>{page=0;clearTimeout(timer);timer=setTimeout(load,180)};
    function quickClub(club) {
      if (hasSnapshot && !filePool && source !== 'recruitment') {
        source = club === '__mine__' ? 'club' : 'archive';
        $('#staffSource').value = source;
      }
      return {club};
    }
    const attrGroups={
      'Coaching attributes':['Attacking','Defending','Fitness','Possession','Technical','Tactical','Set pieces','Working with youngsters'],
      'Management attributes':['Authority','Determination','People management','Motivating','Negotiating','Adaptability'],
      'Recruitment & analysis':['Judging ability','Judging potential','Judging staff','Tactical knowledge','Data analysis'],
      'Medical attributes':['Physiotherapy','Sports science'],
      'Goalkeeping attributes':['Goalkeeping','GK distribution','GK handling','GK shot stopping']
    };
    desk=FilterDesk.mount($('#staffFilters'),{id:'staff',title:'Staff filters',onChange:reset,fields:[
      {key:'search',label:'Name or club',type:'text'},
      {key:'job',label:'Staff role',type:'select',group:'Staff role',options:[]},
      ...['age','ca','pa'].map(k=>FilterDesk.range(k,k==='age'?'Age':k.toUpperCase(),k==='age'?100:200)),
      FilterDesk.range('wage','Wage / week',100000000,'Financial'),
      {key:'club',label:'Club',type:'club',group:'Origin & club',options:[['__mine__','My club'],['__free__','Unattached']]},
      {key:'nationality',label:'Nationality',type:'text',group:'Origin & club'},
      {key:'contract',label:'Contract',type:'select',group:'Availability',options:[['expiring','Ends within 12 months'],['contracted','Has contract']]},
      ...Object.entries(attrGroups).flatMap(([group,attrs])=>attrs.map(a=>FilterDesk.range('attr:'+a,a,20,group)))
    ],quick:[{label:CAREER.club,state:()=>quickClub('__mine__')},...(hasSnapshot ? [{label:'Celtic',state:()=>quickClub(payload?.clubs.find(c=>/^celtic(?: fc)?$/i.test(c))||'Celtic FC')}] : []),{label:'Unattached',state:()=>quickClub('__free__')},{label:'End of contract',state:()=>({contract:'expiring'})}],note:'Contract windows use the staff snapshot date.'});
    if(hasSnapshot && (!desk.state.club || /^(rangers?(?: fc)?|__mine__)$/i.test(desk.state.club))) {
      desk.set({club:'__mine__'},false);
    } else if (hasSnapshot) {
      source = 'archive';
      $('#staffSource').value = source;
    }
    FilterDesk.mobilePanel(container.querySelector('.table-sidebar'), 'staff-directory');
    function compare() {
      page = 0;
      sort = 'role_rating';
      direction = 'desc';
      load();
    }
    $('#staffView').onchange=()=>{
      const view = $('#staffView').value;
      if (view === 'assignment') roleKey = assignment.key;
      if (view === 'roles' || view === 'assignment') return compare();
      if (view === 'stars') {
        sort = 'name'; direction = 'asc'; page = 0; return load();
      }
      sort = sets[view][0]; direction = 'desc'; page = 0; load();
    };
    $('#staffRole').onchange = event => {
      roleKey = event.target.value;
      compare();
    };
    $('#staffMinStars').onchange = compare;
    $('#loadFmStaff').onclick=importStaff;
    const files=document.createElement('div');
    files.className='action-row staff-files';
    files.innerHTML='<button type="button" class="btn ghost" data-open-file>Open staff .fmf</button><input type="file" accept=".fmf" aria-label="FM27 staff shortlist" hidden><button type="button" class="btn ghost" data-export-file disabled>Export matches to .fmf</button><button type="button" class="btn ghost" data-clear-file hidden>Leave shortlist</button>';
    container.querySelector('.staff-source-tools').append(files);
    const input=files.querySelector('input');
    files.querySelector('[data-open-file]').onclick=()=>input.click();
    files.querySelector('[data-clear-file]').onclick=()=>{filePool=null;page=0;$('#staffImportStatus').textContent='';load()};
    input.onchange=async()=>{
      const file=input.files[0];
      if (!file) return;
      try {
        if(file.size>4*1024*1024)throw Error('Choose a staff shortlist of up to 4 MB.');
        const q=sourceQuery();
        const response=await fetch('/api/staff/import-shortlist?'+q,{method:'POST',body:file}), result=await response.json();
        if(!response.ok)throw Error(result.error||'Could not open staff shortlist.');
        filePool=result.file;desk.clear();clearTimeout(timer);page=0;
        $('#staffImportStatus').textContent=file.name+' · '+result.count+' matched, '+result.missing+' missing, '+result.ambiguous+' ambiguous.';
        await load();
      }catch(error){$('#staffImportStatus').textContent=error.message}finally{input.value=''}
    };
    files.querySelector('[data-export-file]').onclick=async event=>{
      if (!appliedQuery)return;
      const button=event.currentTarget;button.disabled=true;
      try{
        const response=await fetch('/api/staff/shortlist?'+appliedQuery,{method:'POST'}), result=await response.json();
        if(!response.ok)throw Error(result.error||'Could not export staff shortlist.');
        $('#staffImportStatus').textContent='Saved '+result.filename;
      }catch(error){$('#staffImportStatus').textContent=error.message}finally{button.disabled=!appliedQuery}
    };
    if(hasSnapshot) $('#staffReload').onclick=async()=>{
      if (source === 'recruitment') return importStaff();
      if (source === 'club' && (!STATE.status?.attached || STATE.status?.process_available === false)) {
        await attach('/api/refresh');
      }
      page=0;
      $('#staffImportStatus').textContent='';
      load();
    };
    $('#staffPrevious').onclick=()=>{page=Math.max(0,page-1);load()};
    $('#staffNext').onclick=()=>{page++;load()};
    const dialog=document.createElement('dialog');dialog.id='staffDialog';dialog.className='workspace-dialog';dialog.setAttribute('aria-labelledby','staffDetailName');document.body.append(dialog);
  }
  function sourceQuery() {
    const q = new URLSearchParams({source});
    if (source === 'recruitment' && fmPool) q.set('pool', fmPool);
    return q;
  }
  async function importStaff(){
    const button=$('#loadFmStaff'), status=$('#staffImportStatus');
    if (button.disabled) return;
    button.disabled=true;
    if(hasSnapshot) $('#staffSource').disabled=$('#staffReload').disabled=true;
    status.textContent='Reading FM Staff Recruitment…';
    try {
      const response=await fetch('/api/staff/fm-list',{method:'POST'});
      const result=await response.json();
      if(!response.ok) throw Error(result.error || 'Could not read the FM staff list.');
      fmPool=result.pool;filePool=null;
      source = 'recruitment';
      if (hasSnapshot) $('#staffSource').value = source;
      desk.clear();
      $('#staffMinStars').value = '';
      clearTimeout(timer);
      page=0;
      status.textContent='Opening the FM staff list…';
      const displayed = await load();
      status.textContent = displayed ? `Loaded ${result.count.toLocaleString()} staff from FM.` : '';
    } catch(error) {
      status.textContent=error.message;
    } finally {
      button.disabled=false;
      if(hasSnapshot) $('#staffSource').disabled=$('#staffReload').disabled=false;
    }
  }
  async function load(){
    const token=++request;
    const view = $('#staffView').value;
    const comparing = view === 'roles' || view === 'assignment';
    $('#staffRoleBar').hidden = !comparing;
    $('#staffRatingGuide').hidden = !comparing && view !== 'stars';
    $('#staffRoleNote').textContent = '';
    $('#staffRole').disabled = view === 'assignment';
    appliedQuery=null;
    const exportButton=$('[data-export-file]');
    exportButton.disabled=true;
    $('[data-clear-file]').hidden=!filePool;
    $('#staffStatus').textContent='Loading staff…';$('#staffPrevious').disabled=true;$('#staffNext').disabled=true;
    try{
      const team=$('#mteam').value;
      const filters={...desk.state};
      if(source === 'archive' && !team && filters.club==='__mine__'){
        // The Rangers export names the club explicitly, including before a live team is available.
        filters.club='Rangers FC';
      }
      const changed=hasSnapshot && team!==loadedTeam;
      const q=new URLSearchParams({team,club:'*',filters:JSON.stringify(filters),sort,direction,page:changed?0:page});
      if(comparing){
        q.set('role', roleKey);
        const job = payload?.roles.find(role=>role.key===roleKey)?.unit === '/20';
        $('#staffMinLabel').hidden = job;
        if (!job && $('#staffMinStars').value) q.set('min_stars', $('#staffMinStars').value);
      }
      for (const [key, value] of sourceQuery()) q.set(key, value);
      if(filePool) q.set('file',filePool);
      const response=await fetch('/api/staff?'+q),d=await response.json();
      if(token!==request)return;
      if(!response.ok)throw Error(d.error||'Staff could not be loaded.');
      if(!d.available)throw Error(d.message);
      payload=d;page=d.page;loadedTeam=team;
      if(d.total>0){appliedQuery=q.toString();exportButton.disabled=false;}
      fmPool = d.pool || d.recruitment_pool || null;
      if(hasSnapshot) $('#staffReload').textContent=source === 'archive'?'Reload snapshot':'Reload staff';
      desk.options('club',[['__mine__',CAREER.club],...d.clubs.filter(c=>/^celtic(?: fc)?$/i.test(c)).map(c=>[c,'Celtic']),['__free__','Unattached'],...d.clubs.filter(c=>!/^celtic(?: fc)?$/i.test(c)).map(c=>[c,c])]);
      desk.options('job',d.jobs.map(j=>[j,j]));
      $('#staffStatus').textContent=`${d.total.toLocaleString()} of ${d.population.toLocaleString()} staff`;
      $('#staffDate').textContent=d.source.live ? `${d.source.name} · ${d.source.date}` : `Archived staff · ${d.source.date||'date unknown'}${d.live_date?' · Live players: '+d.live_date:''}`;
      $('#staffDate').classList.toggle('warning',!d.source.live);
      const role = d.roles.find(r=>r.key===roleKey);
      const roleSelect = $('#staffRole');
      if (roleSelect.options.length !== d.roles.length) {
        roleSelect.replaceChildren();
        for (const [unit, label] of [['stars','Coaching assignments'], ['/20','Staff jobs']]) {
          const group = document.createElement('optgroup');
          group.label = label;
          for (const item of d.roles.filter(r=>r.unit===unit)) group.append(new Option(item.name, item.key));
          roleSelect.append(group);
        }
      }
      roleSelect.value = roleKey;
      sets.roles = role.fields;
      if (comparing && role.unit === 'stars') {
        $('#staffRoleNote').textContent = roleKey === 'gk'
          ? 'Open a name to check missing values against the FM profile.'
          : 'A star range shows where missing attributes could change the result. Open a name to check the FM profile values.';
      }
      if (view === 'stars') $('#staffRoleNote').textContent = 'Estimated solo stars for each coaching assignment. A range reflects missing attributes. A dash means the rating is unavailable.';
      $('#staffMinLabel').hidden = role.unit !== 'stars';
      if (view==='assignment' && assignment?.staff_search.reference)
        $('#staffDate').textContent += ' · Lead reference: '+assignment.staff_search.reference;
      const otherAttributes = d.attributes.filter(name => !sets[view].includes(name));
      const starColumns = d.roles.filter(item=>item.unit==='stars').map(item=>['stars:'+item.key,item.name+' stars']);
      const columns = [['name','Name'],['job','Club job'],['club','Club'],...(comparing ? [['role_rating',role.unit==='stars'?'Solo stars':'Key average /20']] : []),...sets[view].map(a=>[a,abbreviations[a]||a]),...starColumns,['ca','CA'],['pa','PA'],['age','Age'],['nationality','Nationality'],['wage','Wage / week'],['expires','Contract ends'],...otherAttributes.map(a=>[a,abbreviations[a]||a])];
      const staffTable = $('#staffHead').closest('table');
      staffTable.dataset.columnView = 'staff-directory-' + (comparing ? view + '-' + roleKey : view);
      staffTable.dataset.columnTitle = $('#staffView').selectedOptions[0].textContent + ' columns';
      $('#staffHead').innerHTML='<tr>'+columns.map(([key,label])=>{
        const longLabel = d.attributes.includes(key) ? key : label;
        const flags = (key === 'name' || key === 'role_rating') ? ' data-column-required' : ((key.startsWith('stars:') && view !== 'stars') || extraColumns.has(key) && !(comparing && sets[view].includes(key)) || otherAttributes.includes(key)) ? ' data-column-optional' : '';
        const group = key.startsWith('stars:') || key==='role_rating' ? 'Ratings' : (d.attributes.includes(key) ? 'Attributes' : ['wage','expires'].includes(key) ? 'Contract' : 'Staff profile');
        return `<th scope="col" data-column-key="${esc(key)}" data-column-label="${esc(longLabel)}" data-column-group="${group}"${flags} aria-sort="${sort===key?(direction==='asc'?'ascending':'descending'):'none'}"><button data-staff-sort="${esc(key)}" title="Sort by ${esc(longLabel)}">${esc(label)}${sort===key?(direction==='asc'?' ↑':' ↓'):''}</button></th>`;
      }).join('')+'</tr>';
      const value=(r,k)=>{
        if(k.startsWith('stars:'))return ratingText(r.stars[k.slice(6)]);
        if(k==='job')return esc(jobLabel(r));
        if(k==='role_rating')return ratingText(r.role_rating);
        const v=r.attributes[k]??r[k];
        if(v==null)return '—';
        if(k==='wage')return (d.source.currency||'')+' '+Number(v).toLocaleString('en-GB');
        return esc(v === '' ? (k === 'club' ? 'Unattached' : '—') : v);
      };
      $('#staffRows').innerHTML=d.rows.map((r,i)=>'<tr>'+columns.map(([key])=>`<td ${key==='job' ? 'title="'+esc(jobLabel(r))+'"' : ''} class="${['name','club','job'].includes(key)?'text-cell':''} ${r.attributes[key]>=16?'attribute-high':''}">${key==='name'?`<button class="text-button" data-staff-detail="${i}">${esc(r.name)}</button>`:value(r,key)}</td>`).join('')+'</tr>').join('')||`<tr><td colspan="${columns.length}">No staff match these filters.</td></tr>`;
      $('#staffHead').querySelectorAll('button').forEach(b=>b.onclick=()=>{const k=b.dataset.staffSort;direction=k===sort?(direction==='asc'?'desc':'asc'):(['name','club','job','age','wage'].includes(k)?'asc':'desc');sort=k;page=0;load()});
      $('#staffRows').querySelectorAll('button').forEach(b=>b.onclick=()=>detail(d.rows[Number(b.dataset.staffDetail)], role));
      $('#staffPage').textContent=`Page ${page+1} of ${Math.max(1,Math.ceil(d.total/100))}`;
      $('#staffPrevious').disabled=page===0;$('#staffNext').disabled=(page+1)*100>=d.total;
      $('.staff-scroll').scrollTop=0;
      return true;
    }catch(error){if(token===request){$('#staffStatus').textContent=error.message;$('#staffRows').replaceChildren();$('#staffHead').replaceChildren();$('#staffDate').textContent='';$('#staffPage').textContent='';}}
  }
  function ratingText(rating) {
    if (!rating) return '—';
    return rating.low === rating.high ? String(rating.low) : rating.low + '–' + rating.high;
  }
  function roleDetail(dialog, row, role) {
    const panel = document.createElement('section');
    panel.className = 'staff-role-detail';
    const coaching = role.unit === 'stars';
    const fields = role.fields.map(key=>row.human && role.key === 'sp' && key === 'Tactical knowledge' ? 'Tactical' : key);
    const missing = fields.filter(key=>row.attributes[key] == null);
    const inputs = fields.flatMap(key=>row.attributes[key] == null ? [] :
      [esc(key) + ' ' + esc(row.attributes[key])]);
    const describe = rating => {
      if (!rating) return 'More profile attributes needed';
      if (!coaching) return rating.low + ' / 20 key attribute average';
      const points = ratingText({low:rating.points_low, high:rating.points_high});
      return ratingText(rating) + ' solo stars (' + points + '/100)';
    };
    panel.innerHTML = `<h3>${esc(role.name)}</h3><strong aria-live="polite"></strong>
      <p>${inputs.join(' · ')}</p>`;
    const result = panel.querySelector('strong');
    result.textContent = describe(row.role_rating);
    if (coaching && missing.length) {
      const attrs = Object.fromEntries(fields.filter(k=>row.attributes[k]!=null).map(k=>[k,row.attributes[k]]));
      const help = document.createElement('p');
      help.textContent = 'Try the missing values from the FM profile. This preview lasts until you close it.';
      panel.append(help);
      let requestId = 0;
      for (const field of missing) {
        const label = document.createElement('label');
        label.textContent = field;
        const select = document.createElement('select');
        select.add(new Option('Unknown', ''));
        for (const band of ['Unsuited','Reasonable','Competent','Average','Good','Very Good','Outstanding','Elite']) select.add(new Option(band, band));
        for (let n=1; n<=20; n++) select.add(new Option(n, n));
        label.append(select);
        panel.append(label);
        select.onchange = async () => {
          const token = ++requestId;
          if (select.value) attrs[field] = Number(select.value) || select.value;
          else delete attrs[field];
          result.textContent = 'Calculating…';
          try {
            const query = new URLSearchParams({role:role.key, attributes:JSON.stringify(attrs)});
            if (row.human) query.set('human','1');
            const response = await fetch('/api/staff/coach-preview?' + query);
            const data = await response.json();
            if (!response.ok) throw Error(data.error || 'Preview unavailable.');
            if (token === requestId) result.textContent = describe(data.rating);
          } catch (error) {
            if (token === requestId) result.textContent = error.message;
          }
        };
      }
    } else if (missing.length) {
      const note = document.createElement('p');
      note.textContent = 'Missing from this source: ' + missing.join(', ');
      panel.append(note);
    }
    dialog.querySelector('.table-scroll').before(panel);
  }
  function detail(r, role){
    const dialog=$('#staffDialog');
    dialog.innerHTML=`<div class="dialog-title"><h2 id="staffDetailName">${esc(r.name)}</h2><button class="btn ghost" data-close>Close</button></div><p>${esc(jobLabel(r))} · ${esc(r.club||'Unattached')} · Age ${r.age??'—'}</p><p class="muted">${esc(r.nationality)} · Contract: ${esc(r.expires||'Unknown')} · CA ${r.ca??'—'} / PA ${r.pa??'—'}</p><p class="source-line">${esc(payload.source.name)} · ${esc(payload.source.date||'Unknown date')}</p><div class="table-scroll"><table class="staff-attributes"><thead><tr><th>Attribute</th><th>Value / 20</th></tr></thead><tbody>${Object.entries(r.attributes).map(([k,v])=>`<tr><td>${esc(k)}</td><td class="${v>=16?'attribute-high':''}">${v??'—'}</td></tr>`).join('')}</tbody></table></div>`;
    if ('role_rating' in r) roleDetail(dialog, r, role);
    dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  }
  return {init,load,prepareAssignment};
})();
