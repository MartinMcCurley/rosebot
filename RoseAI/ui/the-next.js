/* Career-scoped comparison list, player timeline and legend designations. */
const TheNext = (() => {
  const esc = escapeText;
  const statusNames = {headline:'Headline', provisional:'Scouting note', no_match:'No comparison', development:'Development'};
  const tierNames = {club_favourite:'Club favourite', club_great:'Club or national great', world_class:'World-class great', all_time:'All-time great'};
  const dateFormat = new Intl.DateTimeFormat('en-GB', {day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
  const pageSize = 30;
  const columns = [['name','Player'],['comparison','Comparison'],['pa','PA'],['score','Resemblance'],['age','Age'],['club','Club']];
  let host, dialog, archive, selectedId, page = 0, revision = 0, historyRevision = 0;
  const el = selector => host.querySelector(selector);
  const day = iso => iso ? dateFormat.format(new Date(iso + 'T00:00:00Z')) : '';
  const pct = value => Number.isFinite(value) ? value.toFixed(1) + '%' : '—';
  function sourceLink(value) {
    const source = String(value || '');
    return /^https?:\/\/\S+$/i.test(source)
      ? '<a href="' + esc(source) + '" target="_blank" rel="noopener noreferrer">Reference source</a>' : esc(source);
  }

  async function get(path, params = {}, options) {
    const search = new URLSearchParams(params).toString();
    const response = await fetch(path + (search ? '?' + search : ''), options);
    const result = await response.json();
    if (!response.ok) throw Error(result.error || 'Could not read this career archive.');
    return result;
  }

  function renderRows() {
    const rows = archive?.rows || [];
    const search = el('[data-search]').value.trim().toLocaleLowerCase();
    const status = el('[data-status]').value;
    const filtered = rows.filter(r => (!status || r.status === status) && (!search ||
      [r.name, r.club, r.closest, r.label].some(s => s && s.toLocaleLowerCase().includes(search))));
    const order = el('[data-order]').value;
    if (order) {
      filtered.sort((a,b)=>{
        if (order==='name') return a.name.localeCompare(b.name);
        if (!Number.isFinite(a[order])) return Number.isFinite(b[order]) ? 1 : 0;
        if (!Number.isFinite(b[order])) return -1;
        return order==='age' ? a.age-b.age : b[order]-a[order];
      });
    }
    page = Math.min(page, Math.max(0, Math.ceil(filtered.length / pageSize) - 1));
    const start = page * pageSize;
    el('[data-results]').innerHTML = filtered.length ? '<div class="table-scroll"><table data-no-sort data-column-view="prospect-comparisons" data-column-title="Prospect comparison columns"><thead><tr>' +
      columns.map(([key,title]) => `<th scope="col" data-column-key="${key}" ${key==='name'?'data-column-required':''}>${title}</th>`).join('') +
      '</tr></thead><tbody>' + filtered.slice(start, start + pageSize).map(r => '<tr><td><button class="text-button" data-player="' +
        esc(r.key) + '">' + esc(r.name) + '</button></td><td>' + esc(r.label || r.closest || '—') + '<small>' +
        esc(statusNames[r.status] || r.status) + '</small></td><td>' + esc(r.pa ?? '—') + '</td><td>' + pct(r.score) +
        '</td><td>' + esc(r.age ?? '—') + '</td><td>' + esc(r.club || '—') + '</td></tr>').join('') +
      '</tbody></table></div>' : '<p>No players meet these filters.</p>';
    el('[data-count]').textContent = filtered.length ? (start + 1) + '–' + Math.min(start + pageSize, filtered.length) +
      ' of ' + filtered.length.toLocaleString('en-GB') : '0 players';
    el('[data-prev]').disabled = !page;
    el('[data-next]').disabled = start + pageSize >= filtered.length;
  }

  function referenceInfo(legend) {
    const floor = legend.min_pa ?? archive.tiers?.[legend.tier];
    const used = archive.rows.filter(row => row.status === 'headline' && row.legend_id === legend.id).length;
    const allocation = legend.reference_kind !== 'illustrative' && Number.isInteger(archive.max_labels_per_legend)
      ? ' · ' + used + '/' + archive.max_labels_per_legend + ' headlines' : '';
    return '<li><strong>' + esc(legend.name) + '</strong> · ' + esc(legend.position_group) + ' · age ' +
      esc(legend.snapshot_age) + ' · ' + esc(tierNames[legend.tier] || legend.tier) +
      (Number.isFinite(floor) ? ' · PA ' + floor + '+' : '') + allocation + '<small>' +
      [esc(legend.era), sourceLink(legend.source)].filter(Boolean).join(' · ') +
      (legend.effective_after ? ' · For captures after ' + esc(day(legend.effective_after)) : '') + '</small></li>';
  }

  async function load(id) {
    const thisRevision = ++revision;
    selectedId = id ?? selectedId;
    const select = el('[data-snapshot]');
    select.disabled = true;
    el('[data-body]').hidden = true;
    el('[data-summary]').textContent = 'Reading comparisons…';
    try {
      const list = await get('/api/season-snapshots');
      if (thisRevision !== revision) return;
      const snapshots = list.snapshots || [];
      select.replaceChildren(...snapshots.map(s => new Option(day(s.observed_date), s.id)));
      const snapshot = snapshots.find(s => String(s.id) === String(selectedId)) || snapshots[0];
      if (!snapshot) {
        el('[data-summary]').textContent = 'No snapshots for this career yet. Attach Rosebot to a supported save to capture the first one.';
        return;
      }
      selectedId = snapshot.id;
      select.value = String(selectedId);
      const result = await get('/api/the-next', {id:selectedId});
      if (thisRevision !== revision) return;
      archive = result;
      const counts = Object.fromEntries(Object.keys(statusNames).map(key => [key, archive.rows.filter(r => r.status === key).length]));
      const status = el('[data-status]');
      const prior = status.options.length ? status.value : counts.headline ? 'headline' : '';
      status.replaceChildren(new Option('All players (' + archive.rows.length + ')', ''),
        ...Object.entries(statusNames).map(([key,name]) => new Option(name + ' (' + counts[key] + ')', key)));
      status.value = counts[prior] ? prior : '';
      el('[data-summary]').textContent = counts.headline + (counts.headline === 1 ? ' player earned a headline' : ' players earned a headline') +
        ' on ' + day(snapshot.observed_date) + '. ' + counts.provisional + ' scouting ' + (counts.provisional === 1 ? 'note.' : 'notes.');
      el('[data-library]').innerHTML = archive.legends?.length
        ? '<ul>' + archive.legends.map(referenceInfo).join('') + '</ul>' : '<p>No playing profiles recorded for this career.</p>';
      el('[data-limit]').textContent = Number.isInteger(archive.max_labels_per_legend) ?
        'Up to ' + archive.max_labels_per_legend + ' players can hold each headline at this date. Higher resemblance takes priority.' : '';
      el('[data-body]').hidden = false;
      page = 0;
      renderRows();
    } catch (error) {
      if (thisRevision === revision) el('[data-summary]').textContent = error.message;
    } finally {
      if (thisRevision === revision) select.disabled = select.options.length === 0;
    }
  }

  function describe(row) {
    const features = (row.drivers || []).map(v => esc(v.attribute) + ' ' + esc(v.player) + ' / ' + esc(v.legend));
    const diff = row.difference;
    return '<strong>' + esc(row.label || row.closest || statusNames[row.status]) + '</strong>' +
      (Number.isFinite(row.score) ? ' · ' + pct(row.score) : '') + '<p>' +
      [esc(statusNames[row.status]), row.reference_kind === 'illustrative' ? 'Illustrative profile' : '',
        Number.isInteger(row.min_pa) ? 'PA floor ' + row.min_pa : '',
        row.group ? esc(row.group) + ' · ' + esc(row.credible_pool_size) + ' sourced references' : ''].filter(Boolean).join(' · ') +
      '</p>' + (row.reason ? '<p>' + esc(row.reason) + '</p>' : '') +
      (row.runner_up ? '<p>Runner-up ' + esc(row.runner_up) + (Number.isFinite(row.margin) ? ' · gap ' + row.margin.toFixed(2) + ' percentage points' : '') + '</p>' : '') +
      (features.length ? '<p>Closest attributes (player / reference) · ' + features.join(', ') + '</p>' : '') +
      (diff ? '<p>Biggest weighted difference · ' + esc(diff.attribute) + ' ' + esc(diff.player) + ' / ' + esc(diff.legend) + '</p>' : '') +
      (row.source ? '<p>' + sourceLink(row.source) + '</p>' : '');
  }

  function promotion(row, tiers) {
    if (!row.groups?.length || !(row.age >= 15 && row.age <= 20)) return '';
    return '<details class="the-next-designation"><summary>Use this youth profile as a career legend</summary>' +
      '<p>Designate ' + esc(row.name) + ' using the attributes recorded at age ' + esc(row.age) +
      '. New prospects can be compared with this profile in future captures.</p>' +
      '<form class="action-row" data-promote><label>Position group <select aria-label="Position group" name="position_group">' +
      row.groups.map(group => '<option>' + esc(group) + '</option>').join('') +
      '</select></label><label>Tier <select aria-label="Tier" name="tier">' + Object.entries(tiers).map(([tier,floor]) =>
        '<option value="' + esc(tier) + '">' + esc(tierNames[tier] || tier) + ' · PA ' + esc(floor) + '+</option>').join('') +
      '</select></label><button type="submit" class="btn">Add career legend</button></form><p role="status" data-saved></p></details>';
  }

  async function showHistory(key, name, id) {
    const sequence = ++historyRevision;
    const body = dialog.querySelector('[data-timeline]');
    dialog.querySelector('h2').textContent = name;
    body.textContent = 'Reading player history…';
    if (!dialog.open) dialog.showModal();
    try {
      const result = await get('/api/the-next/history', {key});
      if (sequence !== historyRevision || !dialog.open) return;
      const history = result.history || [];
      if (!history.length) {
        body.textContent = 'This player has no archived prospect observations in this career.';
        return;
      }
      const current = history.find(row => String(row.snapshot_id) === String(id)) || history[history.length - 1];
      const first = history.find(row => row.status === 'headline' && row.date <= current.date);
      body.innerHTML = '<h3>' + esc(day(current.date)) + ' · age ' + esc(current.age ?? '—') + '</h3>' + describe(current) +
        '<h3>Comparison history</h3>' + (first ? '<p>First labelled at ' + esc(first.age) + ' · ' + esc(first.label) + ' · ' + esc(day(first.date)) + '</p>' : '') +
        '<div class="table-scroll"><table data-no-sort><thead><tr>' + ['Game date','Age','CA','PA','Comparison'].map(s => '<th scope="col">' + s + '</th>').join('') +
        '</tr></thead><tbody>' + history.map((r,i) => '<tr><td>' + (r.snapshot_id === current.snapshot_id ? esc(day(r.date)) :
          '<button type="button" class="text-button" data-observation="' + esc(r.snapshot_id) + '">' + esc(day(r.date)) + '</button>') + '</td><td>' + esc(r.age ?? '—') + '</td><td>' +
          esc(r.ca ?? '—') + '</td><td>' + esc(r.pa ?? '—') + '</td><td>' + esc(r.label || r.closest || statusNames[r.status]) +
          '<small>' + esc(statusNames[r.status]) + (i && history[i-1].model_version !== r.model_version ? ' · comparison model changed' : '') +
          '</small></td></tr>').join('') + '</tbody></table></div>' + promotion(current, result.tiers || archive?.tiers || {});
      body.querySelectorAll('[data-observation]').forEach(button => {
        button.onclick = () => showHistory(key, name, button.dataset.observation);
      });
      const form = body.querySelector('[data-promote]');
      if (form) form.onsubmit = async event => {
        event.preventDefault();
        const button = form.querySelector('button');
        const message = body.querySelector('[data-saved]');
        button.disabled = true;
        try {
          await get('/api/the-next/legends', {}, {method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({snapshot_id:current.snapshot_id, key, ...Object.fromEntries(new FormData(form))})});
          if (sequence !== historyRevision) return;
          form.hidden = true;
          message.textContent = 'Career legend saved. This youth profile is available for future snapshots.';
          if (archive) await load(selectedId);
        } catch (error) {
          message.textContent = error.message;
          button.disabled = false;
        }
      };
    } catch (error) {
      if (sequence === historyRevision) body.textContent = error.message;
    }
  }

  function playerLink(target, player) {
    if (!player.key) return;
    const button = document.createElement('button');
    button.className = 'text-button';
    button.textContent = 'View The Next comparison history';
    button.onclick = () => showHistory(player.key, player.name);
    target.replaceChildren(button);
  }

  function init(view) {
    host = document.createElement('section');
    host.className = 'workspace-card the-next';
    host.innerHTML = '<h2>The Next</h2><div class="action-row"><label>Snapshot <select aria-label="Snapshot" data-snapshot></select></label>' +
      '<button type="button" class="btn ghost" data-reload>Reload</button></div><p data-summary role="status"></p>' +
      '<div data-body hidden><div class="action-row prospect-controls"><label>Search prospects<input type="search" data-search placeholder="Player, club or legend"></label>' +
      '<label>Comparison status<select data-status></select></label><label>Order by<select data-order>' +
      '<option value="">Comparison priority</option><option value="score">Highest resemblance</option><option value="pa">Highest PA</option>' +
      '<option value="age">Youngest first</option><option value="name">Player name</option></select></label></div>' +
      '<div data-results></div><div class="action-row"><button class="btn ghost" data-prev>Previous</button>' +
      '<span data-count aria-live="polite"></span><button class="btn ghost" data-next>Next</button></div>' +
      '<details><summary>Legend profiles and PA floors</summary><p data-limit></p><div data-library></div></details></div>';
    view.append(host);
    dialog = document.createElement('dialog');
    dialog.className = 'workspace-dialog the-next';
    dialog.setAttribute('aria-labelledby','theNextName');
    dialog.innerHTML = '<div class="dialog-title"><h2 id="theNextName"></h2><button type="button" class="btn ghost">Close</button></div><div data-timeline></div>';
    document.body.append(dialog);
    dialog.querySelector('button').onclick = () => dialog.close();
    dialog.addEventListener('close', () => { historyRevision++; });
    el('[data-snapshot]').onchange = event => load(event.target.value);
    el('[data-reload]').onclick = () => load();
    el('[data-order]').onchange = el('[data-status]').onchange = el('[data-search]').oninput = () => { page = 0; renderRows(); };
    el('[data-prev]').onclick = () => { page--; renderRows(); };
    el('[data-next]').onclick = () => { page++; renderRows(); };
    el('[data-results]').onclick = event => {
      const button = event.target.closest('[data-player]');
      if (button) showHistory(button.dataset.player, button.textContent, selectedId);
    };
  }
  function openSnapshot(id) {
    selectedId = id;
    document.querySelector('[data-nav="the-next"]').click();
  }
  return {init, load, playerLink, openSnapshot};
})();
