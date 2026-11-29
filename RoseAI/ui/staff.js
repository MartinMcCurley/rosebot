/* The same directory renders FM staff searches and the Rangers export. */
const Staff = (() => {
  const esc=escapeText;
  const hasSnapshot = CAREER.id === 'rangers';
  let desk, fmPool = null;
  let request=0, page=0, payload, loadedTeam=null, timer, sort='name', direction='asc';
  const sets={
    coaching:['Attacking','Defending','Technical','Tactical','Determination','Motivating'],
    scouting:['Judging ability','Judging potential','Adaptability','Tactical knowledge','Data analysis'],
    medical:['Physiotherapy','Sports science','Fitness','Determination'],
    youth:['Working with youngsters','Judging potential','People management','Determination','Motivating'],
    goalkeeping:['GK distribution','GK handling','GK shot stopping','Determination','Motivating']
  };
  const abbreviations={'Judging ability':'J. ability','Judging potential':'J. potential','Working with youngsters':'Youngsters','People management':'Management','Tactical knowledge':'Tact. knowledge','Determination':'Determ.','GK distribution':'GK dist.','GK handling':'GK handling','GK shot stopping':'GK stopping'};
  function init(container){
    container.innerHTML=`<section class="staff-workspace"><aside class="table-sidebar"><button class="btn" id="loadFmStaff">Load FM staff list (Ctrl+L)</button><div id="staffImportStatus" role="status"></div><div id="staffFilters"></div><label>Table view<select id="staffView"><option value="coaching">Coaching</option><option value="scouting">Scouting & analysis</option><option value="medical">Medical & fitness</option><option value="youth">Youth development</option><option value="goalkeeping">Goalkeeping</option></select></label><details><summary>Data source</summary><p id="staffProvenance">${hasSnapshot ? "FMSuperScout local snapshot." : "FM Staff Recruitment."}</p></details>${hasSnapshot ? '<button class="btn ghost" id="staffReload">Reload snapshot</button>' : ''}</aside><div class="table-main"><div id="staffStatus" class="table-status" role="status">Loading staff…</div><div id="staffDate" class="source-line"></div><div class="table-scroll staff-scroll" tabindex="0" role="region" aria-label="Staff results"><table><thead id="staffHead"></thead><tbody id="staffRows"></tbody></table></div><div class="table-pager"><button id="staffPrevious" class="btn ghost">Previous</button><span id="staffPage"></span><button id="staffNext" class="btn ghost">Next</button></div></div></section>`;
    const reset=()=>{page=0;clearTimeout(timer);timer=setTimeout(load,180)};
    const attrs=['Attacking','Defending','Fitness','Possession','Technical','Tactical','Set pieces','Determination','People management','Motivating','Judging ability','Judging potential','Judging staff','Negotiating','Tactical knowledge','Physiotherapy','Sports science','Data analysis','Working with youngsters','GK distribution','GK handling','GK shot stopping','Adaptability'];
    desk=FilterDesk.mount($('#staffFilters'),{id:'staff',title:'Staff',onChange:reset,fields:[
      {key:'search',label:'Name or club',type:'text'},
      {key:'job',label:'Staff role',type:'select',group:'Staff role',options:[]},
      ...['age','ca','pa'].map(k=>FilterDesk.range(k,k==='age'?'Age':k.toUpperCase(),k==='age'?100:200)),
      FilterDesk.range('wage','Wage / week',100000000,'Financial'),
      {key:'club',label:'Club',type:'club',group:'Origin & club',options:[['__mine__','My club'],['__free__','Unattached']]},
      {key:'nationality',label:'Nationality',type:'text',group:'Origin & club'},
      {key:'contract',label:'Contract',type:'select',group:'Availability',options:[['expiring','Ends within 12 months'],['contracted','Has contract']]},
      ...attrs.map(a=>FilterDesk.range('attr:'+a,a,20,'Staff attributes'))
    ],quick:[{label:CAREER.club,state:()=>({club:'__mine__'})},...(hasSnapshot ? [{label:'Celtic',state:()=>({club:payload?.clubs.find(c=>/^celtic(?: fc)?$/i.test(c))||'Celtic FC'})}] : []),{label:'Unattached',state:()=>({club:'__free__'})},{label:'End of contract',state:()=>({contract:'expiring'})}],note:'Contract windows use the staff snapshot date. Unknown values do not pass active ranges.'});
    if(hasSnapshot && !Object.keys(desk.state).length)desk.set({club:'__mine__'},false);
    $('#staffView').onchange=()=>{sort=sets[$('#staffView').value][0];direction='desc';reset()};
    $('#loadFmStaff').onclick=importStaff;
    if(hasSnapshot) $('#staffReload').onclick=()=>{
      fmPool=null;
      page=0;
      $('#staffImportStatus').textContent='';
      load();
    };
    $('#staffPrevious').onclick=()=>{page=Math.max(0,page-1);load()};
    $('#staffNext').onclick=()=>{page++;load()};
    const dialog=document.createElement('dialog');dialog.id='staffDialog';dialog.className='workspace-dialog';dialog.setAttribute('aria-labelledby','staffDetailName');document.body.append(dialog);
  }
  async function importStaff(){
    const button=$('#loadFmStaff'), status=$('#staffImportStatus');
    button.disabled=true;
    if(hasSnapshot) $('#staffReload').disabled=true;
    status.textContent='Reading FM Staff Recruitment…';
    try {
      const response=await fetch('/api/staff/fm-list',{method:'POST'});
      const result=await response.json();
      if(!response.ok) throw Error(result.error || 'Could not read the FM staff list.');
      fmPool=result.pool;
      desk.clear();
      clearTimeout(timer);
      page=0;
      status.textContent=`Loaded ${result.count.toLocaleString()} staff from FM.`;
      await load();
    } catch(error) {
      status.textContent=error.message + (fmPool ? ' Your previous staff list is still selected.' : '');
    } finally {
      button.disabled=false;
      if(hasSnapshot) $('#staffReload').disabled=false;
    }
  }
  async function load(){
    const token=++request,team=$('#mteam').value;
    const changed=hasSnapshot && !fmPool && team!==loadedTeam;
    const q=new URLSearchParams({team,club:'*',filters:JSON.stringify(desk.state),sort,direction,page:changed?0:page});
    if(fmPool) q.set('pool',fmPool);
    $('#staffStatus').textContent='Loading staff…';$('#staffPrevious').disabled=true;$('#staffNext').disabled=true;
    try{
      const response=await fetch('/api/staff?'+q),d=await response.json();
      if(token!==request)return;
      if(!response.ok)throw Error(d.error||'Staff could not be loaded.');
      if(!d.available)throw Error(d.message);
      payload=d;page=d.page;loadedTeam=team;
      fmPool=d.pool||null;
      if(hasSnapshot) $('#staffReload').textContent=fmPool?'Show staff snapshot':'Reload snapshot';
      desk.options('club',[['__mine__',CAREER.club],...d.clubs.filter(c=>/^celtic(?: fc)?$/i.test(c)).map(c=>[c,'Celtic']),['__free__','Unattached'],...d.clubs.filter(c=>!/^celtic(?: fc)?$/i.test(c)).map(c=>[c,c])]);
      desk.options('job',d.jobs.map(j=>[j,j]));
      $('#staffStatus').textContent=`${d.total.toLocaleString()} of ${d.population.toLocaleString()} staff`;
      $('#staffDate').textContent=d.source.live ? `FM Staff Recruitment · ${d.source.date}` : `Staff snapshot: ${d.source.date||'date unknown'}${d.live_date?' · Live players: '+d.live_date:''}${d.date_mismatch?' · Different snapshot dates':''}`;
      $('#staffDate').classList.toggle('warning',d.date_mismatch);
      $('#staffProvenance').textContent=d.source.live ? d.source.note : d.source.note+' Exported '+(d.source.generated||'at an unknown time')+'.';
      const attrs=sets[$('#staffView').value],columns=[['name','Name'],['age','Age'],['ca','CA'],['pa','PA'],['job','Club job'],['club','Club'],...attrs.map(a=>[a,abbreviations[a]||a]),['wage','Wage / wk']];
      $('#staffHead').innerHTML='<tr>'+columns.map(([key,label])=>`<th scope="col" aria-sort="${sort===key?(direction==='asc'?'ascending':'descending'):'none'}"><button data-staff-sort="${esc(key)}" title="Sort by ${esc(key)}">${esc(label)}${sort===key?(direction==='asc'?' ↑':' ↓'):''}</button></th>`).join('')+'</tr>';
      const value=(r,k)=>{const v=r.attributes[k]??r[k];if(v==null)return '—';if(k==='wage')return (d.source.currency||'')+' '+Number(v).toLocaleString('en-GB');return esc(v === '' ? (k === 'club' ? 'Unattached' : '—') : v)};
      $('#staffRows').innerHTML=d.rows.map((r,i)=>'<tr>'+columns.map(([key])=>`<td class="${['name','club','job'].includes(key)?'text-cell':''} ${r.attributes[key]>=16?'attribute-high':''}">${key==='name'?`<button class="text-button" data-staff-detail="${i}">${esc(r.name)}</button>`:value(r,key)}</td>`).join('')+'</tr>').join('')||`<tr><td colspan="${columns.length}">No staff match these filters.</td></tr>`;
      $('#staffHead').querySelectorAll('button').forEach(b=>b.onclick=()=>{const k=b.dataset.staffSort;direction=k===sort?(direction==='asc'?'desc':'asc'):(['name','club','job','age','wage'].includes(k)?'asc':'desc');sort=k;page=0;load()});
      $('#staffRows').querySelectorAll('button').forEach(b=>b.onclick=()=>detail(d.rows[Number(b.dataset.staffDetail)]));
      $('#staffPage').textContent=`Page ${page+1} of ${Math.max(1,Math.ceil(d.total/100))}`;
      $('#staffPrevious').disabled=page===0;$('#staffNext').disabled=(page+1)*100>=d.total;
      $('.staff-scroll').scrollTop=0;
    }catch(error){if(token===request){$('#staffStatus').textContent=error.message;$('#staffRows').replaceChildren();$('#staffHead').replaceChildren();$('#staffDate').textContent='';$('#staffPage').textContent='';}}
  }
  function detail(r){
    const dialog=$('#staffDialog');
    dialog.innerHTML=`<div class="dialog-title"><h2 id="staffDetailName">${esc(r.name)}</h2><button class="btn ghost" data-close>Close</button></div><p>${esc(r.job||'—')} · ${esc(r.club||'Unattached')} · Age ${r.age??'—'}</p><p class="muted">${esc(r.nationality)} · Contract: ${esc(r.expires||'Unknown')} · CA ${r.ca??'—'} / PA ${r.pa??'—'}</p><p class="source-line">${esc(payload.source.name)} · ${esc(payload.source.date||'Unknown date')}</p><div class="table-scroll"><table class="staff-attributes"><thead><tr><th>Attribute</th><th>Value / 20</th></tr></thead><tbody>${Object.entries(r.attributes).map(([k,v])=>`<tr><td>${esc(k)}</td><td class="${v>=16?'attribute-high':''}">${v??'—'}</td></tr>`).join('')}</tbody></table></div>`;
    dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  }
  return {init,load};
})();
