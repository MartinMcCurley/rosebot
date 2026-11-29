/* Accessible sorting for complete, locally rendered tables. Paged tables own their query sort. */
const TableSort = window.TableSort = (() => {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('rosebot.tableSort.v1') || '{}'); } catch {}
  if(!saved || typeof saved!=='object' || Array.isArray(saved))saved={};
  const collator = new Intl.Collator('en-GB', {numeric:true, sensitivity:'base'});
  function value(cell) {
    if (!cell) return null;
    const selection=cell.querySelector('select');
    const selected=selection ? (cell.querySelector('small')?.textContent?.replace(/^Selected:\s*/, '') || selection.selectedOptions[0]?.textContent) : null;
    const primary=[...cell.childNodes].find(n=>n.textContent.trim() && n.nodeName!=='SMALL');
    let text = cell.dataset.sortValue ?? selected ?? cell.querySelector('button')?.textContent ?? primary?.textContent ?? cell.textContent;
    text = text.trim();
    if (/^(?:|—|–|-|unknown|incomplete|n\/a|unranked|refresh profile)$/i.test(text)) return null;
    const numeric = text.replace(/[£,$%\s]/g, '').replace(/−/g, '-');
    const match = numeric.match(/^([+-]?\d+(?:\.\d+)?)([kmb])?$/i);
    if (match) return Number(match[1]) * ({k:1e3,m:1e6,b:1e9}[match[2]?.toLowerCase()] || 1);
    return text;
  }
  function compare(a,b,direction) {
    if (a == null) return b == null ? 0 : 1;
    if (b == null) return -1;
    return (typeof a === 'number' && typeof b === 'number' ? a-b : collator.compare(String(a),String(b))) * (direction==='asc'?1:-1);
  }
  function key(table) {
    return (table.id || table.parentElement.closest('[id]')?.id || 'table') + ':' + [...table.tHead.rows[0].cells].map(h=>h.dataset.sortLabel||h.textContent.trim()).join('|');
  }
  function sort(table, column, direction) {
    const body=table.tBodies[0]; if(!body)return;
    const rows=[...body.rows];
    if(rows.some(r=>[...r.cells].some(c=>c.colSpan>1)))return;
    rows.sort((a,b)=>compare(value(a.cells[column]),value(b.cells[column]),direction));
    body.append(...rows);
    [...table.tHead.rows[0].cells].forEach((h,i)=>{
      if(!h.querySelector('[data-table-sort]'))return;
      h.setAttribute('aria-sort',i===column?(direction==='asc'?'ascending':'descending'):'none');
      h.querySelector('[data-table-sort]').textContent=h.dataset.sortLabel+(i===column?(direction==='asc'?' ↑':' ↓'):'');
    });
  }
  function enhance(table) {
    if(!table.tHead || !table.tBodies.length || table.matches('.comparison-table,.phase-scores') || table.querySelector('#head,#staffHead,#tacticRows') || table.dataset.noSort!=null)return;
    const heads=[...table.tHead.rows[0].cells];
    if(heads.some(h=>h.colSpan>1))return;
    for(const [column,h] of heads.entries()) {
      if(h.querySelector('button,input,select') || !h.textContent.trim() || /^(Actions|Reasoning)$/i.test(h.textContent.trim()))continue;
      h.dataset.sortLabel=h.textContent.trim();h.scope='col';h.setAttribute('aria-sort','none');
      const b=document.createElement('button');b.type='button';b.className='table-sort-button';b.dataset.tableSort=column;
      b.textContent=h.dataset.sortLabel;b.title='Sort by '+h.dataset.sortLabel;
      h.replaceChildren(b);
      b.onclick=()=>{
        const current=h.getAttribute('aria-sort');
        const direction=current==='descending'?'asc':current==='ascending'?'desc':/player|name|position|slot|age|date|club|session|selection$|attribute|measure/i.test(h.dataset.sortLabel)?'asc':'desc';
        saved[key(table)]={column,direction};
        try{localStorage.setItem('rosebot.tableSort.v1',JSON.stringify(saved))}catch{}
        pause(()=>sort(table,column,direction));
      };
    }
    const state=saved[key(table)] || (table.dataset.sortDefault ? {column:Number(table.dataset.sortDefault),direction:table.dataset.sortDirection || 'desc'} : null);
    if(state && heads[state.column]?.querySelector('[data-table-sort]'))sort(table,state.column,state.direction);
  }
  const observer=new MutationObserver(()=>{if(!pending){pending=true;requestAnimationFrame(()=>{pending=false;refresh()})}});
  let pending=false;
  function pause(fn){observer.disconnect();try{fn()}finally{observer.observe(document.body,{childList:true,subtree:true})}}
  function refresh(){pause(()=>document.querySelectorAll('table').forEach(enhance))}
  refresh();
  return {refresh,compare,value};
})();
