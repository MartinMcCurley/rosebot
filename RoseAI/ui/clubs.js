const ClubDirectory = (() => {
  const pageSize = 75;
  const columns = [
    ['name','Club'],['roster_size','Listed players'],['median_age','Median age'],
    ['first_team_ca','Mean first-team CA'],['first_team_size','First-team players'],
    ['weekly_wages','Known player wages / week'],['wage_known','Wages recorded'],['uid','FM club ID'],
    ['bank_balance','Bank balance'],['transfer_budget','Transfer budget left'],['wage_ceiling','Wage budget / week'],
    ['wage_committed','Wage spending / week'],['wage_headroom','Wage headroom / week'],
    ['corporate_facilities','Corporate facilities /20'],
  ];
  const financeKeys = ['bank_balance','transfer_budget','wage_ceiling','wage_committed','wage_headroom'];
  const optional = new Set(['uid','first_team_size','corporate_facilities',...financeKeys]);
  let host, source, request = 0, page = 0, sort = 'roster_size', descending = true;
  const fold = value => String(value).normalize('NFKD').replace(/\p{M}/gu,'').toLocaleLowerCase();
  const escape = value => escapeText(String(value));
  const format = new Intl.NumberFormat('en-GB', {maximumFractionDigits:1});
  const find = selector => host.querySelector(selector);

  function init(node) {
    host = node;
    host.innerHTML = `<div class="table-main workspace-card"><h2>Clubs</h2>
      <form class="desk-toolbar clubs-toolbar" aria-label="Club filters">
      <label class="desk-field">Club name or FM ID<input data-query type="search" placeholder="Search clubs"></label>
      <label class="desk-field">Minimum listed players<input data-min-size type="number" min="0" step="1" placeholder="Any"></label>
      <label class="desk-field">Minimum mean first-team CA<input data-min-ca type="number" min="1" max="200" step="0.1" placeholder="Any"></label>
      <label class="club-budget-filter"><input data-budgets-only type="checkbox"> Recorded transfer budget</label>
      <button type="reset" class="btn ghost" disabled>Clear filters</button></form>
      <p data-status role="status"></p><div class="table-scroll" role="region" tabindex="0" aria-label="Club results"><table data-no-sort data-column-view="club-directory">
      <thead><tr>${columns.map(([key,title])=>`<th data-column-key="${key}" ${key==='name'?'data-column-required':''}
        data-column-group="${financeKeys.includes(key)||['wage_known','weekly_wages'].includes(key)?'Finances':key==='name'||key==='uid'?'Identity':key==='corporate_facilities'?'Facilities':'Squad'}" data-column-label="${title}"
        ${optional.has(key)?'data-column-optional':''} scope="col"><button type="button"
        class="table-sort-button" data-sort="${key}">${title}</button></th>`).join('')}</tr></thead>
      <tbody></tbody></table></div><div class="table-pager">
      <button type="button" class="btn ghost" data-prev>Previous</button><span data-page></span>
      <button type="button" class="btn ghost" data-next>Next</button></div></div>`;
    const form = find('form');
    form.onsubmit = event => event.preventDefault();
    form.oninput = () => {
      find('[type="reset"]').disabled = ![...form.querySelectorAll('input')].some(input =>
        input.type === 'checkbox' ? input.checked : input.value !== '' || input.validity.badInput);
      if (form.reportValidity()) { page = 0; draw(); }
    };
    form.onreset = () => requestAnimationFrame(() => {
      page = 0;
      find('[type="reset"]').disabled = true;
      draw();
    });
    host.querySelectorAll('[data-sort]').forEach(button=>button.onclick=()=>{
      const key = button.dataset.sort;
      descending = key === sort ? !descending : !['name','uid','median_age'].includes(key);
      sort = key; page = 0; draw();
    });
    find('[data-prev]').onclick=()=>{page--;draw()};
    find('[data-next]').onclick=()=>{page++;draw()};
    find('tbody').onclick=event=>{
      const button = event.target.closest('[data-club-uid]');
      if (button) Scouting.forClub(button.dataset.clubUid, button.textContent);
    };
  }

  async function load() {
    const token = ++request;
    find('[data-status]').textContent = 'Loading clubs…';
    try {
      // A direct Clubs link can render before the initial status response.
      const status = STATE.status || await (await fetch('/api/status')).json();
      if(token !== request)return;
      const archive = (!status.attached || status.process_available===false) && status.offline;
      const response = await fetch(archive ? '/api/offline/club-directory?stamp='+encodeURIComponent(archive.stamp)
                                          : '/api/club-directory');
      const data = await response.json();
      if (token !== request) return;
      if (!response.ok) throw Error(data.error || 'Could not load clubs.');
      source = data;
      source.crests = new Set(data.crests || []);
    } catch (error) {
      if (token !== request) return;
      source = {rows:[], message:error.message};
    }
    draw();
  }

  function draw() {
    if (!source) return;
    const term = fold(find('[data-query]').value.trim());
    const minSize = find('[data-min-size]').valueAsNumber, minCA = find('[data-min-ca]').valueAsNumber;
    const budgetsOnly = find('[data-budgets-only]').checked;
    const rows = source.rows.filter(row=>(fold(row.name).includes(term) || String(row.uid).includes(term))
      && (!Number.isFinite(minSize) || row.roster_size >= minSize)
      && (!Number.isFinite(minCA) || row.first_team_ca != null && row.first_team_ca >= minCA)
      && (!budgetsOnly || row.transfer_budget != null));
    rows.sort((a,b)=>{
      const av=a[sort], bv=b[sort];
      if (av==null || bv==null) return (av==null)-(bv==null) || a.uid-b.uid;
      const d = typeof av === 'string' ? av.localeCompare(bv, 'en') : av-bv;
      return (descending?-d:d) || a.uid-b.uid;
    });
    page = Math.max(0, Math.min(page, Math.ceil(rows.length/pageSize)-1));
    const known = rows.filter(row=>row.transfer_budget!=null).length;
    const count = `${format.format(rows.length)} ${rows.length===1?'club':'clubs'}`;
    find('[data-status]').textContent=source.message || `${count} of ${format.format(source.rows.length)} · ${format.format(known)} with recorded transfer budgets · ${source.source} · ${source.date}`;
    host.querySelectorAll('[data-sort]').forEach(b => {
      const active = b.dataset.sort === sort;
      b.parentElement.setAttribute('aria-sort', active ? (descending ? 'descending' : 'ascending') : 'none');
      b.textContent = b.parentElement.dataset.columnLabel + (active ? (descending ? ' ↓' : ' ↑') : '');
    });
    function cell(row,key) {
      if (key==='name') return `<button type="button" class="text-button" data-club-uid="${row.uid}">${escape(row.name)}</button>`;
      if (key==='wage_known') return `${row.wage_known} / ${row.roster_size}`;
      if (row[key]==null) return '—';
      if (key==='uid') return row.uid;
      if (key==='first_team_ca') return `<span title="${row.ca_known} of ${row.first_team_size} first-team players with recorded CA">${format.format(row[key])}</span>`;
      if (key==='weekly_wages') return `<span title="Current wages of listed players with a recorded figure, before loan cost sharing">£${format.format(row[key])}</span>`;
      if (financeKeys.includes(key)) return (row[key]<0?'−£':'£')+format.format(Math.abs(row[key]));
      return format.format(row[key]);
    }
    const visible=rows.slice(page*pageSize,(page+1)*pageSize);
    find('tbody').innerHTML=visible.map(row=>`<tr>${columns.map(([key])=>`<td>${cell(row,key)}</td>`).join('')}</tr>`).join('')
      || `<tr><td colspan="${columns.length}">${source.rows.length ? 'No clubs match these filters.' : 'No clubs to show.'}</td></tr>`;
    find('[data-prev]').disabled=page===0;
    LocalArt.clubs(find('tbody'),source.crests);
    find('[data-next]').disabled=(page+1)*pageSize>=rows.length;
    find('[data-page]').textContent=rows.length?`${page*pageSize+1}–${Math.min((page+1)*pageSize,rows.length)} of ${format.format(rows.length)}`:'';
  }
  return {init,load};
})();
