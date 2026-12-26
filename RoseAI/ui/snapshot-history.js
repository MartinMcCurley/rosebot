const SnapshotHistory = (() => {
  const endpoint = '/api/season-snapshots';
  const esc = escapeText;
  const dateFormat = new Intl.DateTimeFormat('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
  let host, selector, summary, content, downloads;
  let snapshots = [], selectedId, request = 0;
  let selected, previous, population = 'players';

  function date(iso) {
    const parsed = new Date(String(iso).slice(0, 10) + 'T00:00:00Z');
    return Number.isNaN(parsed.valueOf()) ? String(iso) : dateFormat.format(parsed);
  }

  async function read(id) {
    const response = await fetch(id == null ? endpoint : endpoint + '?' + new URLSearchParams({id}));
    if (!response.ok) throw Error('Could not read saved snapshots (' + response.status + ').');
    return response.json();
  }

  function difference(current, earlier) {
    if (!Number.isFinite(current) || !Number.isFinite(earlier)) return '—';
    const delta = current - earlier;
    return delta > 0 ? '+' + delta : String(delta);
  }

  function renderRanking() {
    const staff = population === 'staff';
    const coverage = selected.coverage[population];
    const olderCoverage = previous?.coverage[population];
    const ranked = selected[population].filter(row => Number.isInteger(row.rank)).sort((a,b) => a.rank - b.rank);
    const older = new Map(previous?.[population].map(row => [row.key, row]));
    const sameSource = coverage.status === 'available' && olderCoverage?.status === 'available' && coverage.source === olderCoverage.source;
    const source = [coverage.source, coverage.date && date(coverage.date), coverage.message].filter(Boolean).join(' · ');
    const comparison = previous
      ? 'Compared with ' + date(previous.observed_date) + '.'
      : 'This is the first saved snapshot.';
    const query = host.querySelector('[data-ranking-search]').value.trim().toLocaleLowerCase();
    const matches = ranked.filter(row => [row.name, row.club, staff && row.job].filter(Boolean)
      .some(value => value.toLocaleLowerCase().includes(query)));
    const rows = matches.map(row => {
      const prior = older.get(row.key);
      let rankChange = '—';
      if (sameSource) rankChange = Number.isFinite(prior?.rank) ? difference(prior.rank, row.rank) : 'Entered';
      return '<tr><td>' + esc(row.rank) + '</td><td class="text-cell">' + esc(row.name) + '</td><td>' + rankChange + '</td><td class="text-cell">' + esc(row.club || 'Unknown') +
        '</td>' + (staff ? '<td class="text-cell">' + esc(row.job || 'Unknown') + '</td>' : '<td>' + esc(row.age ?? '—') + '</td>') +
        '<td>' + esc(row.ca ?? '—') + '</td><td>' + difference(row.ca, prior?.ca) +
        '</td><td>' + esc(row.pa ?? '—') + '</td></tr>';
    });
    const columns = [['rank','Rank'],['name',staff ? 'Staff member' : 'Player'],['movement','Rank movement'],['club','Club'],
      (staff ? ['job','Job'] : ['age','Age']),['ca','CA'],['ca_change','CA change'],['pa','PA']];
    const optional = new Set(['age',...(!sameSource ? ['movement'] : []),...(!previous ? ['ca_change'] : [])]);
    const table = ranked.length ? `<div class="table-scroll"><table data-column-view="archive-${population}" data-column-title="${staff ? 'Staff' : 'Player'} ranking columns"><thead><tr>` +
      columns.map(([key,label]) => `<th scope="col" data-column-key="${key}"${['name','club','job'].includes(key)?' class="text-cell"':''}${key === 'name' ? ' data-column-required' : optional.has(key)?' data-column-optional':''}>${label}</th>`).join('') +
      '</tr></thead><tbody>' + (rows.join('') || `<tr><td colspan="${columns.length}">No ranked records match this search.</td></tr>`) + '</tbody></table></div>' : '';
    const currentKeys = new Set(ranked.map(row => row.key));
    const departures = sameSource ? [...older.values()].filter(row => Number.isInteger(row.rank) && !currentKeys.has(row.key)) : [];
    const departed = departures.length ? '<details><summary>Left the ranked list (' + departures.length +
      ')</summary><ul>' + departures.map(row => '<li>' + esc(row.name) + ' · previous rank ' + esc(row.rank) + '</li>').join('') + '</ul></details>' : '';
    content.innerHTML = '<p class="source-line">' + esc(source) + '</p>' +
      (ranked.length ? '<p role="status">' + (query ? matches.length + ' of ' : '') + ranked.length.toLocaleString('en-GB') + ' ranked from ' +
       esc(coverage.population?.toLocaleString('en-GB') ?? 'an unknown population') + '. ' + esc(comparison) + '</p>' :
       '<p>No ranked records for this snapshot.</p>') + table + departed;
  }

  function renderDetails() {
    const schedule = selected.scheduled_date ? 'Scheduled for ' + date(selected.scheduled_date) : 'Initial baseline';
    summary.textContent = 'Observed ' + date(selected.observed_date) + ' · ' + schedule;
    const count = selected.players.filter(row => row.prospect).length;
    downloads.replaceChildren();
    if (count) {
      const title = document.createElement('strong');
      title.textContent = count.toLocaleString('en-GB') + (count === 1 ? ' prospect' : ' prospects') + ' for The Next';
      downloads.append(title);
      const compare = document.createElement('button');
      compare.className = 'btn ghost';
      compare.textContent = 'View comparisons';
      compare.onclick = () => TheNext.openSnapshot(selected.id);
      downloads.append(compare);
      const parts = Math.ceil(count / 500);
      for (let part = 1; part <= parts; part++) {
        const link = document.createElement('a');
        link.className = 'text-button';
        link.href = endpoint + '?' + new URLSearchParams({id:selected.id, part});
        link.download = '';
        link.textContent = parts === 1 ? 'Download shortlist JSON' : 'Download JSON part ' + part + ' of ' + parts;
        downloads.append(link);
      }
    }
    host.querySelector('[data-ranking-control]').hidden = false;
    renderRanking();
  }

  function clearDetails() {
    content.replaceChildren();
    downloads.replaceChildren();
    host.querySelector('[data-ranking-control]').hidden = true;
  }

  async function select(id) {
    const sequence = ++request;
    selectedId = String(id);
    clearDetails();
    summary.textContent = 'Reading snapshot…';
    const index = snapshots.findIndex(s => String(s.id) === selectedId);
    const baseline = snapshots[index + 1];
    try {
      const detail = await Promise.all([read(id), baseline ? read(baseline.id) : null]);
      if (sequence !== request) return;
      [selected, previous] = detail;
      renderDetails();
    } catch (error) {
      if (sequence === request) summary.textContent = error.message;
    }
  }

  async function load() {
    const sequence = ++request;
    clearDetails();
    summary.textContent = 'Reading snapshots…';
    selector.disabled = true;
    try {
      const result = await read();
      if (sequence !== request) return;
      host.querySelector('[data-capture-error]').textContent = result.error || '';
      snapshots = result.snapshots;
      selector.replaceChildren(...snapshots.map(s => new Option(date(s.observed_date), s.id)));
      if (!snapshots.length) {
        summary.textContent = 'No snapshots saved for this career. Reading a supported save establishes the first snapshot.';
        return;
      }
      selector.value = snapshots.some(s => String(s.id) === selectedId) ? selectedId : snapshots[0].id;
      selector.disabled = false;
      await select(selector.value);
    } catch (error) {
      if (sequence === request) summary.textContent = error.message;
    }
  }

  function init(view) {
    host = document.createElement('section');
    host.className = 'workspace-card';
    host.innerHTML = '<h2>Season snapshots</h2><p>Captured at baseline and on the first game date seen on or after 1 January and 1 June.</p>' +
      '<div class="desk-toolbar"><label class="desk-field">Snapshot date<select data-snapshot></select></label>' +
      '<button class="btn ghost" type="button" data-reload>Reload archive</button></div>' +
      '<p role="status" data-summary></p><p class="warning" data-capture-error></p><div class="desk-actions" data-downloads></div>' +
      '<div data-ranking-control hidden><h3>Current ability ranking</h3><div class="desk-toolbar">' +
      '<label class="desk-field">Population<select data-population><option value="players">Players</option><option value="staff">Staff</option></select></label>' +
      '<label class="desk-field"><span data-search-label>Name or club</span><input type="search" data-ranking-search></label></div></div><div data-content></div>';
    view.append(host);
    selector = host.querySelector('[data-snapshot]');
    summary = host.querySelector('[data-summary]');
    downloads = host.querySelector('[data-downloads]');
    content = host.querySelector('[data-content]');
    selector.onchange = () => select(selector.value);
    host.querySelector('[data-reload]').onclick = load;
    host.querySelector('[data-ranking-search]').oninput = renderRanking;
    host.querySelector('[data-population]').onchange = event => {
      population = event.target.value;
      host.querySelector('[data-search-label]').textContent = population === 'staff' ? 'Name, club or job' : 'Name or club';
      renderRanking();
    };
  }
  return {init, load};
})();
