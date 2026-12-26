/* Portable snapshots only. This is a Rosebot format, not an FM shortlist. */
const ShortlistTools = (() => {
  const maxLists = 100, maxName = 60, maxNote = 320, maxBytes = 2*1024*1024;
  const fitsFile = text => text.length<=maxBytes && new TextEncoder().encode(text).byteLength<=maxBytes;
  function cleanName(value) {
    if (typeof value!=='string' || !value.trim() || value.trim().length>maxName)
      throw Error('Enter a watchlist name of 1–60 characters.');
    return value.trim();
  }
  function sameName(a,b) {return a.toLowerCase()===b.toLowerCase();}
  function readLists(value, keys) {
    if (!Array.isArray(value) || value.length>maxLists) throw Error('Choose at most 100 watchlists.');
    const names = new Set(), byIndex=[...keys];
    return value.map(list=>{
      const name = cleanName(list?.name);
      if (names.has(name.toLowerCase())) throw Error('Duplicate watchlist name.');
      names.add(name.toLowerCase());
      let members=list.players;
      if ('playerIndices' in list) {
        if (members!==undefined || !Array.isArray(list.playerIndices) || list.playerIndices.length>keys.size ||
            list.playerIndices.some(i=>!Number.isInteger(i) || i<0 || i>=byIndex.length))
          throw Error('Invalid indexed watchlist membership.');
        members=list.playerIndices.map(i=>byIndex[i]);
      }
      if (!Array.isArray(members) || members.length>keys.size ||
          new Set(members).size!==members.length || members.some(key=>!keys.has(key)))
        throw Error('Watchlist contains an unknown or repeated target.');
      return {name,players:[...members]};
    });
  }
  function readNotes(notes,keys) {
    if (!notes || typeof notes!=='object' || Array.isArray(notes)) throw Error('Invalid shortlist notes.');
    const result = {};
    for (const [key,value] of Object.entries(notes)) {
      if (!keys.has(key) || typeof value!=='string' || value.length>maxNote) throw Error('Invalid target or note over 320 characters.');
      if (value.trim()) result[key]=value.trim();
    }
    return result;
  }
  function decodeBundle(text) {
    if(!fitsFile(text)) throw Error('Shortlist exceeds the 2 MB limit.');
    let file; try { file=JSON.parse(text); } catch { throw Error('Choose a valid Rosebot shortlist JSON file.'); }
    if(file?.format!=='rosebot-shortlist'||file.version!==1||!Array.isArray(file.players)||file.players.length>500) throw Error('Expected a Rosebot v1 shortlist with at most 500 players.');
    const seen=new Set();
    const numeric=(v,min,max)=>v==null?null:(typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max?v:(()=>{throw Error('Shortlist contains an invalid numeric value.');})());
    const string=(v,max)=>typeof v==='string'?v.slice(0,max):'';
    const players = file.players.map(p=>{
      if(!p||typeof p!=='object'||typeof p.key!=='string'||!/^[a-f0-9]{24}$/.test(p.key)||seen.has(p.key)) throw Error('Shortlist contains an invalid or duplicate player identity.');
      seen.add(p.key);
      const map=(value,min,max)=>{
        if(value==null)return {};
        if(typeof value!=='object'||Array.isArray(value)||Object.keys(value).length>100)throw Error('Invalid player attribute data.');
        return Object.fromEntries(Object.entries(value).map(([k,v])=>{
          if(!/^[A-Za-z][A-Za-z0-9 ]{0,50}$/.test(k))throw Error('Invalid attribute name.');
          return [k,min===1&&v===0?null:numeric(v,min,max)];
        }));
      };
      const uid=numeric(p.uid,0,4294967295);
      if(!Number.isInteger(uid))throw Error('Invalid player UID.');
      return {key:p.key,uid,name:string(p.name,150)||`uid ${uid}`,club:string(p.club,100),
        ca:numeric(p.ca,0,200),pa:numeric(p.pa,0,200),age:numeric(p.age,0,120),
        value:numeric(p.value,0,1e12),wage:numeric(p.wage,0,1e9),expiry:string(p.expiry,10),
        model_version:string(p.model_version,100),model:string(p.model,40),captured:string(p.captured,40),attributes:map(p.attributes,1,20),raw:map(p.raw,1,100),
        positions:map(p.positions,0,20),meta:map(p.meta,0,Infinity),meta_scale:string(p.meta_scale,100),
        meta_snapshot:string(p.meta_snapshot,64),imported:true};
    });
    return {players,watchlists:readLists(file.watchlists ?? [],seen),notes:readNotes(file.notes ?? {},seen)};
  }
  function decode(text) {return decodeBundle(text).players;}
  function encode(players, scope, watchlists=[], notes={}) {
    if(players.length>500)throw Error('Export at most 500 targets at a time.');
    // Older saved targets contain the entire tactical explanation. The portable
    // reader recalculates those scores from the retained attributes and positions.
    const snapshots=players.map(({slot_explanations,...snapshot})=>snapshot);
    const payload={format:'rosebot-shortlist',version:1,scope,exported:new Date().toISOString(),players:snapshots,watchlists,notes};
    let file=JSON.stringify(payload);
    if(watchlists.length && !fitsFile(file)) {
      const indexes=new Map(players.map((p,i)=>[p.key,i]));
      const lists=readLists(watchlists,new Set(indexes.keys()));
      payload.watchlists=lists.map(list=>({name:list.name,playerIndices:list.players.map(key=>indexes.get(key))}));
      file=JSON.stringify(payload);
    }
    decode(file); return file;
  }
  function merge(d, incoming) {
    const known=new Set(d.shortlist.map(p=>p.key)),fresh=incoming.players.filter(p=>!known.has(p.key));
    if (d.shortlist.length+fresh.length>500) throw Error('Import would exceed 500 targets.');
    const lists = (d.watchlists||[]).map(list=>({name:list.name,players:[...list.players]}));
    for (const list of incoming.watchlists) {
      const existing = lists.find(item=>sameName(item.name,list.name));
      if (existing) existing.players=[...new Set([...existing.players,...list.players])];
      else lists.push({name:list.name,players:[...list.players]});
    }
    if (lists.length>maxLists) throw Error('Import would exceed 100 watchlists.');
    const notes={...d.playerNotes};
    let conflicts=0;
    for (const [key,note] of Object.entries(incoming.notes)) {
      if (!notes[key]) notes[key]=note;
      else if (notes[key]!==note) conflicts++;
    }
    d.shortlist.push(...fresh);d.watchlists=lists;d.playerNotes=notes;
    return {added:fresh.length,conflicts};
  }
  function removeTarget(d,key) {
    d.shortlist=d.shortlist.filter(p=>p.key!==key);
    for (const list of d.watchlists||[]) list.players=list.players.filter(k=>k!==key);
    if (d.playerNotes) delete d.playerNotes[key];
  }
  function commitment(p,years=3) { return p.value==null||p.wage==null?null:p.value+52*p.wage*years; }
  function delta(player,reference,attribute) {
    const value=player.attributes?.[attribute], base=reference?.attributes?.[attribute];
    if(value==null||base==null)return null;
    const difference=value-base, lower=['InjuryProneness','Dirtiness','Controversy'].includes(attribute);
    return {difference,preferred:lower?difference<0:difference>0};
  }
  function roleRating(ratings, shape, requestedSlot) {
    let best = null;
    for (const [slot, role] of shape) {
      if (requestedSlot && slot !== requestedSlot) continue;
      const current = ratings?.slot_scores?.[slot];
      if (Number.isFinite(current) && (!best || current > best.current)) {
        best = {slot, role, current, potential: ratings.slot_potential_scores?.[slot] ?? null};
      }
    }
    return best;
  }
  return {decode,decodeBundle,encode,merge,removeTarget,cleanName,sameName,maxName,maxNote,maxLists,commitment,delta,roleRating};
})();
if(typeof module!=='undefined')module.exports=ShortlistTools;

const Watchlists = (() => {
  function button(text,click) {
    const b=document.createElement('button');
    b.type='button';b.className='btn ghost';b.textContent=text;b.onclick=click;
    return b;
  }
  function dialog(title,opener,save,changed,focusAfter) {
    const box=document.createElement('dialog');
    box.className='column-dialog';
    box.setAttribute('aria-label',title);
    box.innerHTML='<form><h2></h2><div class="column-options"></div><p role="alert"></p><div class="column-footer"><button class="btn ghost" type="button">Cancel</button><button class="btn" type="submit">Save</button></div></form>';
    const form=box.firstElementChild;
    form.querySelector('h2').textContent=title;
    form.querySelector('button').onclick=()=>box.close();
    form.onsubmit=event=>{
      event.preventDefault();
      try {
        save();
        box.close('saved');
        changed(focusAfter);
      } catch(error) { form.querySelector('[role="alert"]').textContent=error.message; }
    };
    box.onclose=()=>{box.remove();if(box.returnValue!=='saved')opener?.focus();};
    document.body.append(box);
    return {box,body:form.querySelector('.column-options')};
  }
  function toolbar(host,d,changed) {
    d.watchlists ||= [];
    const selected=d.watchlists.find(item=>item.name===d.watchlist);
    const bar=document.createElement('div');bar.className='action-row watchlist-controls';
    const label=document.createElement('label');label.textContent='Watchlist ';
    const select=document.createElement('select');select.id='shortlistWatchlist';
    select.append(new Option('All saved targets ('+d.shortlist.length+')',''));
    for(const list of d.watchlists)select.append(new Option(list.name+' ('+list.players.length+')',list.name));
    select.value=selected?.name || '';
    select.onchange=()=>{d.watchlist=select.value;changed('#shortlistWatchlist');};
    label.append(select);bar.append(label);
    function edit(opener,existing) {
      const input=document.createElement('input');
      input.required=true;input.maxLength=ShortlistTools.maxName;input.value=existing?.name || '';
      const {box,body}=dialog(existing?'Rename watchlist':'New watchlist',opener,()=>{
        const name=ShortlistTools.cleanName(input.value);
        if(d.watchlists.some(list=>list!==existing && ShortlistTools.sameName(name,list.name)))throw Error('That watchlist name is already in use.');
        if(!existing && d.watchlists.length>=ShortlistTools.maxLists)throw Error('Choose at most 100 watchlists.');
        if(existing)existing.name=name;else d.watchlists.push({name,players:[]});
        // Stay on all targets after creating a list so its first members can be chosen.
        d.watchlist=existing?name:'';
      },changed,'#shortlistWatchlist');
      const label=document.createElement('label');label.textContent='Name ';label.append(input);body.append(label);
      box.showModal();input.focus();
    }
    bar.append(button('New watchlist',event=>edit(event.currentTarget)));
    if(selected) {
      bar.append(button('Rename',event=>edit(event.currentTarget,selected)));
      bar.append(button('Delete watchlist',event=>{
        const {box,body}=dialog('Delete '+selected.name+'?',event.currentTarget,()=>{
          d.watchlists=d.watchlists.filter(list=>list!==selected);d.watchlist='';
        },changed,'#shortlistWatchlist');
        body.textContent='All saved targets and their notes will remain available.';
        box.querySelector('[type="submit"]').textContent='Delete watchlist';
        box.showModal();box.querySelector('[type="button"]').focus();
      }));
    }
    host.prepend(bar);
  }
  function editTarget(opener,d,p,changed) {
    const controls=[], note=document.createElement('textarea');
    note.rows=3;note.maxLength=ShortlistTools.maxNote;note.value=d.playerNotes?.[p.key]||'';
    const {box,body}=dialog(p.name+' · lists and note',opener,()=>{
      for(const [list,input] of controls) {
        list.players=list.players.filter(key=>key!==p.key);
        if(input.checked)list.players.push(p.key);
      }
      d.playerNotes ||= {};
      if(note.value.trim())d.playerNotes[p.key]=note.value.trim();else delete d.playerNotes[p.key];
    },changed,'[data-edit-watch="'+p.key+'"]');
    const label=document.createElement('label');label.textContent='Scout note ';label.append(note);body.append(label);
    if(d.watchlists?.length) {
      const field=document.createElement('fieldset'),legend=document.createElement('legend');legend.textContent='Watchlists';field.append(legend);
      for(const list of d.watchlists) {
        const input=document.createElement('input'),option=document.createElement('label');
        input.type='checkbox';input.checked=list.players.includes(p.key);
        option.append(input,document.createTextNode(' '+list.name));field.append(option);controls.push([list,input]);
      }
      body.append(field);
    }
    box.showModal();note.focus();
  }
  return {toolbar,editTarget};
})();
