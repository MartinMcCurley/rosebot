/* Paged views supply their own column list. Local tables declare columns on their headers. */
const TableColumns = window.TableColumns = (() => {
  const STORAGE = 'rosebot.tableColumns.v1';
  let preferences = {};
  try { preferences = JSON.parse(localStorage.getItem(STORAGE) || '{}') || {}; } catch {}
  if (typeof preferences !== 'object' || Array.isArray(preferences)) preferences = {};
  const controls = new WeakMap();
  const tables = new WeakMap();
  const rowCells = new WeakMap();
  const textColumns = new Set(['name','player','coach','staff','club','job','role','slot','positions','position',
    'meta_position','nationality','watchlists','note','move','actions','status','selection','evidence']);
  let editor;

  function ordered(columns, order) {
    if (!Array.isArray(order) || !order.length) return columns;
    const byKey = new Map(columns.map(c=>[c.key,c]));
    const keys = new Set([...columns.filter(c=>c.required).map(c=>c.key), ...order, ...byKey.keys()]);
    return [...keys].map(k=>byKey.get(k)).filter(Boolean);
  }

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text) element.textContent = text;
    return element;
  }

  function button(text, action) {
    const element = node('button', 'btn ghost', text);
    element.type = 'button';
    element.onclick = action;
    return element;
  }

  function syncEditor() {
    const {options} = controls.get(editor.host);
    const selected = new Set(options.visible);
    const counts = new Map();
    for (const col of options.columns) {
      if (selected.has(col.key)) counts.set(col.group, (counts.get(col.group) || 0) + 1);
    }
    const term = editor.search.value.trim().toLocaleLowerCase();
    let matches = 0;
    for (const {col, input, label} of editor.items) {
      input.checked = selected.has(col.key) || !!col.required;
      const limit = options.groupLimits?.[col.group];
      input.disabled = !!col.required || (!input.checked && limit != null && counts.get(col.group) >= limit);
      label.title = col.required ? 'Always shown' : input.disabled ? 'Up to ' + limit + ' columns in this group' : '';
      label.hidden = !col.label.toLocaleLowerCase().includes(term);
      if (!label.hidden) matches++;
    }
    for (const group of editor.list.children) group.hidden = !group.querySelector('label:not([hidden])');
    editor.empty.hidden = !!matches;
    if (options.onOrder) {
      const list=editor.sequence, previous=list.value;
      const visible=ordered(options.columns, options.order).filter(col=>selected.has(col.key) && !col.required);
      list.replaceChildren(...visible.map(col=>new Option(col.label,col.key)));
      if (visible.some(col=>col.key===previous)) list.value=previous;
      editor.orderBox.hidden=visible.length<2;
      syncOrderButtons();
    }
  }
  function syncOrderButtons() {
    const index=editor.sequence.selectedIndex;
    editor.earlier.disabled=index<=0;
    editor.later.disabled=index<0 || index>=editor.sequence.length-1;
  }
  function moveColumn(step) {
    const {options}=controls.get(editor.host);
    const {sequence}=editor;
    const current=sequence.value, other=sequence.options[sequence.selectedIndex+step]?.value;
    if (!other) return;
    const order=ordered(options.columns,options.order).map(c=>c.key);
    const a=order.indexOf(current), b=order.indexOf(other);
    [order[a],order[b]]=[order[b],order[a]];
    options.onOrder(order);
    sequence.value=current;
    syncOrderButtons();
  }

  function buildOptions() {
    const {options} = controls.get(editor.host);
    editor.heading.textContent = options.title || 'Table columns';
    editor.search.hidden = options.columns.length <= 14;
    editor.search.value = '';
    editor.list.replaceChildren();
    editor.items = [];
    const groups = new Map();
    for (const col of options.columns) {
      const name = col.group || '';
      if (!groups.has(name)) {
        const group = node('fieldset');
        const limit = options.groupLimits?.[name];
        group.append(node('legend', name ? '' : 'sr-only', (name || 'Columns') + (limit ? ' · up to ' + limit : '')));
        editor.list.append(group);
        groups.set(name, group);
      }
      const label = node('label');
      const input = node('input');
      input.type = 'checkbox';
      input.value = col.key;
      label.append(input, document.createTextNode(col.label));
      groups.get(name).append(label);
      editor.items.push({col, input, label});
    }
    syncEditor();
  }

  function change(keys) {
    const state = controls.get(editor.host);
    const chosen = new Set(keys);
    state.options.visible = state.options.columns.filter(c => c.required || chosen.has(c.key)).map(c => c.key);
    syncEditor();
    state.options.onChange([...state.options.visible]);
  }

  function open(host) {
    const dialog = node('dialog', 'column-dialog');
    const heading = node('h2');
    heading.id = 'rose-column-title';
    dialog.setAttribute('aria-labelledby', heading.id);
    const search = node('input', 'column-find');
    search.type = 'search';
    search.placeholder = 'Find a column';
    search.setAttribute('aria-label', search.placeholder);
    const list = node('div', 'column-options');
    const empty = node('p', '', 'No matching columns.');
    const orderBox=node('details','column-order');
    const sequence=node('select');
    sequence.setAttribute('aria-label','Column to move');
    const earlier=button('Move earlier',()=>moveColumn(-1)), later=button('Move later',()=>moveColumn(1));
    orderBox.append(node('summary','','Column order'),sequence,earlier,later);
    orderBox.hidden=!controls.get(host).options.onOrder;
    sequence.onchange=syncOrderButtons;
    const footer = node('div', 'column-footer');
    const reset = button('Restore defaults', () => {
      controls.get(editor.host).options.onOrder?.([]);
      change(controls.get(editor.host).options.columns.filter(c => c.defaultVisible !== false).map(c => c.key));
    });
    const done = button('Done', () => dialog.close());
    done.className = 'btn';
    footer.append(reset, done);
    dialog.append(heading, search, list, empty, orderBox, footer);
    document.body.append(dialog);
    editor = {host, dialog, heading, search, list, empty, orderBox, sequence, earlier, later, items:[]};
    buildOptions();
    search.oninput = syncEditor;
    list.onchange = () => change(editor.items.filter(i => i.input.checked).map(i => i.col.key));
    dialog.addEventListener('keydown', event => {
      if (event.key === 'Escape') event.stopPropagation();
    });
    dialog.onclose = () => {
      const trigger = controls.get(editor.host).trigger;
      editor = null;
      dialog.remove();
      if (trigger.isConnected) trigger.focus({preventScroll:true});
    };
    dialog.showModal();
  }

  function mount(host, options) {
    let state = controls.get(host);
    if (!state) {
      const trigger = button('Columns', () => open(host));
      trigger.setAttribute('aria-haspopup', 'dialog');
      host.append(trigger);
      state = {trigger};
      controls.set(host, state);
    }
    state.options = options;
    state.trigger.title = options.title || 'Table columns';
    state.trigger.setAttribute('aria-label', 'Columns · ' + state.trigger.title);
    if (editor?.host === host) {
      const same = editor.heading.textContent === (options.title || 'Table columns') &&
        editor.items.length === options.columns.length && editor.items.every(({col}, i) => {
          const next = options.columns[i];
          return col.key === next.key && col.label === next.label && col.group === next.group && col.required === next.required;
        });
      if (same) syncEditor(); else buildOptions();
    }
  }

  function applyVisibility(table, state) {
    const {displayColumns:columns, visible} = state;
    const show = new Set(visible);
    const mask = columns.map(c => show.has(c.key));
    for (const row of table.rows) {
      if (row.cells.length === mask.length) {
        if (state.moved || rowCells.has(row)) {
          let original=rowCells.get(row);
          if (!original || original[0].parentNode!==row || original.length!==row.cells.length) {
            original=[...row.cells];
            rowCells.set(row,original);
          }
          for (let i=0;i<state.indices.length;i++) {
            const cell=original[state.indices[i]];
            if (cell!==row.cells[i]) row.insertBefore(cell,row.cells[i]);
          }
        }
        for (let i = 0; i < mask.length; i++) {
          if (row.cells[i].hidden === mask[i]) row.cells[i].hidden = !mask[i];
          if (textColumns.has(columns[i].key)) row.cells[i].classList.add('text-cell');
        }
      } else if (row.cells.length === 1 && mask.length > 1) {
        row.cells[0].colSpan = visible.length;
      }
    }
    const sorted = [...table.tHead.rows[0].cells].find(h => h.hidden && /^(ascending|descending)$/.test(h.getAttribute('aria-sort')));
    const label = sorted ? 'Sorted by ' + columns[sorted.cellIndex].label + (sorted.getAttribute('aria-sort') === 'ascending' ? ' ↑' : ' ↓') : '';
    if (state.sortNote.textContent !== label) state.sortNote.textContent = label;
  }

  function enhance(table) {
    const heads = table.tHead?.rows[0]?.cells;
    if (!heads?.length) return;
    const view = table.dataset.columnView;
    let state = tables.get(table);
    if (!state || state.head.parentNode !== heads[0].parentNode || !state.head.isConnected || state.view !== view) {
      const columns = [...heads].map(h => ({
        key:h.dataset.columnKey, label:h.dataset.columnLabel || h.dataset.sortLabel || h.textContent.trim().replace(/ [↑↓]$/, ''),
        group:h.dataset.columnGroup || '', required:h.hasAttribute('data-column-required'),
        defaultVisible:!h.hasAttribute('data-column-optional')
      }));
      if (columns.some(c => !c.key) || new Set(columns.map(c => c.key)).size !== columns.length) return;
      // A table always needs one identifying column even if its author omitted the marker.
      if (!columns.some(c => c.required)) columns[0].required = true;
      const wrap = table.parentElement.matches('.table-scroll,.club-squad-scroll,.scroll,.coach-scroll,.role-table-scroll') ? table.parentElement : table;
      let host = wrap.previousElementSibling;
      if (!host?.classList.contains('table-column-tools')) {
        host = node('div', 'table-column-tools');
        wrap.before(host);
      }
      let sortNote = host.querySelector('.column-sort-note');
      if (!sortNote) { sortNote = node('span', 'column-sort-note'); host.append(sortNote); }
      state = {head:heads[0], view, host, sortNote, columns};
      tables.set(table, state);
      if (editor && !editor.host.isConnected && controls.get(editor.host)?.options.view === view) editor.host = host;
    }
    const overrides = preferences[view] || {};
    const displayColumns=ordered(state.columns,overrides.$order);
    const visible = displayColumns.filter(c => c.required || (overrides[c.key] ?? c.defaultVisible)).map(c => c.key);
    if (state.order!==overrides.$order || !state.visible || state.visible.join('|') !== visible.join('|')) {
      state.order=overrides.$order;
      state.displayColumns=displayColumns;
      state.indices=displayColumns.map(c=>state.columns.indexOf(c));
      state.moved=state.indices.some((v,i)=>v!==i);
      state.visible = visible;
      const title = table.dataset.columnTitle || view.replace(/[-_]+/g, ' ').replace(/^./, c => c.toUpperCase()) + ' columns';
      function save(next) {
        preferences[view]=next;
        try { localStorage.setItem(STORAGE, JSON.stringify(preferences)); } catch {}
        TableSort.refresh(document.querySelectorAll('table[data-column-view="' + CSS.escape(view) + '"]'));
      }
      mount(state.host, {view, title, columns:state.columns, visible, order:state.order, onOrder:keys=>{
        save({...preferences[view],$order:keys});
      }, onChange:keys => {
        const next = {...preferences[view]};
        for (const c of state.columns) {
          const chosen = keys.includes(c.key);
          if (c.required || chosen === c.defaultVisible) delete next[c.key];
          else next[c.key] = chosen;
        }
        save(next);
      }});
    }
    applyVisibility(table, state);
  }
  function originalHeaders(table) {
    const row=table.tHead.rows[0], cached=rowCells.get(row);
    return cached && cached[0]?.parentNode===row ? cached : [...row.cells];
  }
  return {mount, enhance, ordered, originalHeaders};
})();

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
    let text = cell.dataset.sortValue ?? selected ?? cell.querySelector('input[type="number"]')?.value ?? cell.querySelector('button')?.textContent ?? primary?.textContent ?? cell.textContent;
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
    return (table.id || table.parentElement.closest('[id]')?.id || 'table') + ':' + TableColumns.originalHeaders(table).map(h=>h.dataset.sortLabel||h.textContent.trim()).join('|');
  }
  function sort(table, column, direction) {
    const body=table.tBodies[0]; if(!body)return;
    const rows=[...body.rows];
    const empty = rows.length === 1 && rows[0].cells.length === 1;
    if(!empty && rows.some(r=>[...r.cells].some(c=>c.colSpan>1)))return;
    const sorted = [...rows].sort((a,b)=>compare(value(a.cells[column]),value(b.cells[column]),direction));
    if (sorted.some((row,i)=>row!==rows[i])) body.append(...sorted);
    [...table.tHead.rows[0].cells].forEach((h,i)=>{
      if(!h.querySelector('[data-table-sort]'))return;
      h.setAttribute('aria-sort',i===column?(direction==='asc'?'ascending':'descending'):'none');
      const button = h.querySelector('[data-table-sort]');
      const label = h.dataset.sortLabel+(i===column?(direction==='asc'?' ↑':' ↓'):'');
      if (button.textContent !== label) button.textContent = label;
    });
  }
  function enhance(table) {
    if(!table.tHead?.rows.length || !table.tBodies.length || table.matches('.comparison-table,.phase-scores') || table.querySelector('#head,#staffHead,#tacticRows') || table.dataset.noSort!=null)return;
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
        saved[key(table)]={column:TableColumns.originalHeaders(table).indexOf(h),direction};
        try{localStorage.setItem('rosebot.tableSort.v1',JSON.stringify(saved))}catch{}
        pause(()=>{
          sort(table,h.cellIndex,direction);
          if (table.hasAttribute('data-column-view')) TableColumns.enhance(table);
        });
      };
    }
    const state=saved[key(table)] || (table.dataset.sortDefault ? {column:Number(table.dataset.sortDefault),direction:table.dataset.sortDirection || 'desc'} : null);
    const head=state && TableColumns.originalHeaders(table)[state.column];
    if(head?.querySelector('[data-table-sort]'))sort(table,head.cellIndex,state.direction);
  }
  const dirty = new Set();
  let pending = false;
  function queueChanges(records) {
    for (const record of records) {
      const owner = record.target.closest('table');
      if (owner) dirty.add(owner);
      for (const node of record.addedNodes) {
        if (node.nodeType !== Node.ELEMENT_NODE) continue;
        if (node.matches('table')) dirty.add(node);
        for (const table of node.querySelectorAll('table')) dirty.add(table);
      }
    }
    if (!dirty.size || pending) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      const changed = [...dirty].filter(table => table.isConnected);
      dirty.clear();
      refresh(changed);
    });
  }
  const observer = new MutationObserver(queueChanges);
  function pause(fn){
    queueChanges(observer.takeRecords());
    observer.disconnect();
    try{fn()}finally{observer.observe(document.body,{childList:true,subtree:true})}
  }
  function refresh(tables = document.querySelectorAll('table')){pause(()=>tables.forEach(table=>{
    if (table.hasAttribute('data-column-view')) TableColumns.enhance(table);
    enhance(table);
    if (table.hasAttribute('data-column-view') && table.querySelector('th[aria-sort="ascending"],th[aria-sort="descending"]')) TableColumns.enhance(table);
  }))}
  refresh();
  return {refresh,compare,value};
})();
