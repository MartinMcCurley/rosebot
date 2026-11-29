/* Compact, per-view filters. Filters narrow results; they never change selection decisions. */
const FilterDesk = (() => {
  const esc=escapeText, memory=new Map();
  const positions=[['ST',50,8],['AML',15,25],['AMC',50,25],['AMR',85,25],['ML',8,43],['MC',50,43],['MR',92,43],['WBL',8,62],['DM',50,61],['WBR',92,62],['DL',20,78],['DC',50,78],['DR',80,78],['GK',50,94]];
  const range=(key,label,max,group='Quality & age')=>({key,label,max,group,type:'range'});
  const playerFields=(metaLabel='Meta')=>[{key:'search',label:'Name or club',type:'text',group:''},{key:'positions',label:'Position',type:'pitch',group:'Position'},range('age','Age',120),range('ca','CA',200),range('pa','PA',200),range('meta',metaLabel),range('gap','PA − CA',200,'Development'),range('wage','Wage / week (£)',1e9,'Financial'),{key:'contract',label:'Contract',type:'select',group:'Availability',options:[['expiring','Ends within 12 months'],['contracted','Has contract']]}];
  function value(row,key){if(key==='meta'&&typeof row.meta==='object')return Math.max(...Object.values(row.meta||{}).filter(Number.isFinite),-Infinity);if(key==='gap')return row.ca!=null&&row.pa!=null?Math.max(0,row.pa-row.ca):null;return row[key];}
  function matches(row,state,today){
    for(const [key,v] of Object.entries(state)){
      if(v==null||v===''||Array.isArray(v)&&!v.length)continue;
      if(key==='search'){if(![row.name,row.club].some(x=>String(x||'').toLocaleLowerCase().includes(v.trim().toLocaleLowerCase())))return false;}
      else if(key==='positions'){if(!v.some(p=>(row.positions?.[p]||0)>=(p==='GK'?20:15)))return false;}
      else if(key==='contract'){const expiry=row.expiry||row.expires;if(v==='expiring'){const days=(Date.parse(expiry)-Date.parse(today))/86400000;if(!(days>=0&&days<=365))return false;}else if(v==='contracted'&&!expiry)return false;}
      else if(key==='nationality'){if(!String(row.nationality||'').toLowerCase().includes(v.toLowerCase()))return false;}
      else if(typeof v==='object'){if(v.min==null&&v.max==null)continue;const n=value(row,key);if(!Number.isFinite(n)||v.min!=null&&n<v.min||v.max!=null&&n>v.max)return false;}
      else if(Array.isArray(value(row,key))?!value(row,key).includes(v):value(row,key)!==v)return false;
    }return true;
  }
  function mount(host,{id,title='Filters',fields=playerFields(),quick=[],onChange=()=>{},note=''}){
    const key='rosebot.filters.v1:'+id+':'+(window.Workspace?.scoutingScope?.()||'default');
    let saved=memory.get(key);if(!saved){try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch{}if(!saved||typeof saved!=='object'||Array.isArray(saved))saved={};saved.state||={};saved.presets=Array.isArray(saved.presets)?saved.presets:[];memory.set(key,saved)}
    let state=saved.state;
    host.classList.add('filter-desk');host.dataset.filters=id;
    const fieldHTML=f=>f.type==='club'?`<div class="club-picker" data-club-picker="${f.key}"><label>${esc(f.label)}<input type="search" data-club-input role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-${f.key}-choices" placeholder="Type a club name…"></label><div id="${id}-${f.key}-choices" class="club-choices" role="listbox" hidden></div><button class="text-button" type="button" data-club-clear>All clubs</button></div>`:f.type==='pitch'?`<div class="filter-pitch" role="group" aria-label="Positions (any selected)">${positions.map(([p,x,y])=>`<button type="button" data-position="${p}" style="left:${x}%;top:${y}%" aria-label="${p} position" aria-pressed="false">${p}</button>`).join('')}</div><p>Search pool: outfield 15/20 or higher, GK 20/20.</p>`:f.type==='range'?`<div class="filter-range"><span>${esc(f.label)}</span>${['min','max'].map(b=>`<input type="number" min="0" ${f.max==null?'':`max="${f.max}"`} step="any" data-key="${f.key}" data-bound="${b}" aria-label="${b==='min'?'Minimum':'Maximum'} ${esc(f.label)}" placeholder="${b==='min'?'Min':'Max'}">`).join('')}</div>`:`<label>${esc(f.label)}${f.type==='select'?`<select data-key="${f.key}"><option value="">Any</option>${(f.options||[]).map(([v,l])=>`<option value="${esc(v)}">${esc(l)}</option>`).join('')}</select>`:`<input type="search" data-key="${f.key}" placeholder="${esc(f.label)}">`}</label>`;
    const groups=[...new Set(fields.map(f=>f.group||''))];
    host.innerHTML=`<h2>${esc(title)}</h2>${fields.filter(f=>!f.group).map(fieldHTML).join('')}<div class="filter-quick">${quick.map((q,i)=>`<button type="button" class="btn ghost" data-quick="${i}">${esc(q.label)}</button>`).join('')}</div><div class="filter-active" aria-live="polite"></div><button type="button" class="btn ghost" data-clear>Clear filters</button>${groups.filter(Boolean).map(g=>`<details ${['Position','Quality & age'].includes(g)?'open':''}><summary>${esc(g)}</summary>${fields.filter(f=>f.group===g).map(fieldHTML).join('')}</details>`).join('')}<details class="filter-presets"><summary>Saved filters</summary><label>Saved preset<select data-presets><option value="">Choose a preset</option></select></label><div class="action-row"><button class="btn ghost" data-load>Load</button><button class="btn ghost" data-delete>Delete</button></div><label>Preset name<input data-preset-name maxlength="80" placeholder="Name these filters"></label><button class="btn ghost" data-save>Save filters</button></details><p class="filter-message" role="status"></p>${note?`<p>${esc(note)}</p>`:''}`;
    const persist=()=>{saved.state=state;try{localStorage.setItem(key,JSON.stringify(saved))}catch{host.querySelector('.filter-message').textContent='Filters work, but browser storage could not save them.'}};
    function sync(){
      host.querySelectorAll('[data-club-picker]').forEach(box=>{const f=fields.find(f=>f.key===box.dataset.clubPicker);box.querySelector('input').value=f.options?.find(o=>o[0]===state[f.key])?.[1]||state[f.key]||''});
      host.querySelectorAll('[data-key]').forEach(n=>n.value=n.dataset.bound?state[n.dataset.key]?.[n.dataset.bound]??'':state[n.dataset.key]??'');
      host.querySelectorAll('[data-position]').forEach(b=>b.setAttribute('aria-pressed',String((state.positions||[]).includes(b.dataset.position))));
      host.querySelector('[data-presets]').replaceChildren(new Option('Choose a preset',''),...saved.presets.map((p,i)=>new Option(p.name,String(i))));
      const active=Object.entries(state).filter(([,v])=>v!==''&&v!=null&&(!Array.isArray(v)||v.length)&&(!(typeof v==='object'&&!Array.isArray(v))||v.min!=null||v.max!=null));
      host.querySelector('.filter-active').innerHTML=active.map(([k,v])=>{const f=fields.find(f=>f.key===k);const label=Array.isArray(v)?v.join(', '):typeof v==='object'?`${v.min??'Any'} – ${v.max??'Any'}`:f?.options?.find(o=>o[0]===v)?.[1]||v;return `<button class="filter-chip" data-remove="${esc(k)}" aria-label="Remove ${esc(f?.label||k)} filter">${esc(f?.label||k)}: ${esc(label)} ×</button>`}).join('')||'<span>No filters active</span>';
      host.querySelectorAll('[data-remove]').forEach(b=>b.onclick=()=>{delete state[b.dataset.remove];changed()});
    }
    function changed(){sync();persist();onChange(state)}
    host.querySelectorAll('[data-key]').forEach(n=>{const update=()=>{if(!n.reportValidity())return;const k=n.dataset.key;if(n.dataset.bound){const v={...state[k]};if(n.value==='')delete v[n.dataset.bound];else v[n.dataset.bound]=Number(n.value);if(v.min!=null&&v.max!=null&&v.min>v.max){host.querySelector('.filter-message').textContent='Minimum must not exceed maximum.';return}state[k]=v}else state[k]=n.value;host.querySelector('.filter-message').textContent='';changed()};n.addEventListener(n.type==='search'?'input':'change',update)});
    host.querySelectorAll('[data-position]').forEach(b=>b.onclick=()=>{const p=b.dataset.position;state.positions=(state.positions||[]).includes(p)?state.positions.filter(x=>x!==p):[...(state.positions||[]),p];changed()});
    host.querySelectorAll('[data-quick]').forEach(b=>b.onclick=()=>{Object.assign(state,quick[Number(b.dataset.quick)].state());changed()});
    host.querySelector('[data-clear]').onclick=()=>{state={};changed()};
    host.querySelector('[data-save]').onclick=()=>{const name=host.querySelector('[data-preset-name]').value.trim();if(!name){host.querySelector('.filter-message').textContent='Enter a preset name.';return}const p={name,state:structuredClone(state)},i=saved.presets.findIndex(p=>p.name===name);if(i<0)saved.presets.push(p);else saved.presets[i]=p;persist();sync();host.querySelector('.filter-message').textContent='Saved '+name;};
    host.querySelector('[data-load]').onclick=()=>{const v=host.querySelector('[data-presets]').value;if(v==='')return;state=structuredClone(saved.presets[Number(v)].state);changed()};
    host.querySelector('[data-delete]').onclick=()=>{const v=host.querySelector('[data-presets]').value;if(v==='')return;saved.presets.splice(Number(v),1);persist();sync()};
    host.querySelectorAll('[data-club-picker]').forEach(box=>{
      const f=fields.find(f=>f.key===box.dataset.clubPicker),input=box.querySelector('input'),list=box.querySelector('[role="listbox"]');
      const close=()=>{list.hidden=true;input.setAttribute('aria-expanded','false')};
      const choose=v=>{state[f.key]=v;close();changed();input.focus();close()};
      function show(){
        const needle=input.value.trim().toLocaleLowerCase(),options=f.options||[];
        const selectedLabel=options.find(o=>o[0]===state[f.key])?.[1]||'';
        const matches=options.filter(o=>!needle||input.value===selectedLabel||o[1].toLocaleLowerCase().includes(needle)).slice(0,12);
        list.replaceChildren();
        for(const [v,label] of matches){const b=document.createElement('button');b.type='button';b.role='option';b.textContent=label;b.setAttribute('aria-selected',String(state[f.key]===v));b.onclick=()=>choose(v);list.append(b)}
        if(!matches.length){const p=document.createElement('p');p.textContent='No matching clubs. Try another name.';list.append(p)}
        list.hidden=false;input.setAttribute('aria-expanded','true');
      }
      input.onfocus=show;input.oninput=show;
      input.onkeydown=event=>{if(event.key==='ArrowDown'){event.preventDefault();show();list.querySelector('button')?.focus()}if(event.key==='Escape'){close()}if(event.key==='Enter'){event.preventDefault();const option=(f.options||[]).find(o=>o[1].toLowerCase()===input.value.toLowerCase());if(option)choose(option[0]);else show()}};
      list.onkeydown=event=>{const buttons=[...list.querySelectorAll('button')],i=buttons.indexOf(document.activeElement);if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();buttons[(i+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length]?.focus()}if(event.key==='Escape'){input.focus();close()}};
      box.addEventListener('focusout',event=>{if(!box.contains(event.relatedTarget))close()});
      box.querySelector('[data-club-clear]').onclick=()=>choose('');
    });
    sync();
    return {get state(){return state},test:(row,today)=>matches(row,state,today),clear:()=>{state={};changed()},set:(patch,notify=true)=>{Object.assign(state,patch);sync();persist();if(notify)onChange(state)},options:(k,options)=>{const f=fields.find(f=>f.key===k);if(!f)return;f.options=options;const select=host.querySelector(`[data-key="${k}"]`);if(select)select.replaceChildren(new Option('Any',''),...options.map(([v,l])=>new Option(l,v)));sync()}};
  }
  return {mount,matches,range,playerFields,positions};
})();
if(typeof module!=='undefined')module.exports=FilterDesk;
