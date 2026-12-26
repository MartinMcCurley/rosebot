const PerformancePool = (() => {
  const esc = escapeText;
  function mount(host) {
    host.innerHTML = `<summary>Scout by match output</summary>
      <div class="desk-toolbar"><label class="desk-field">Player pool<select data-source></select></label>
      <label class="desk-field">Tactical slot<select data-slot></select></label>
      <button class="btn" type="button" data-load>Load match output</button></div>
      <div data-review hidden><div class="desk-toolbar"><label class="desk-field">Match measure<select data-metric></select></label>
      <label class="desk-field">Minimum minutes<input type="number" data-minutes min="0" step="1" value="450"></label>
      <label class="desk-field">Minimum percentile<input type="number" data-floor min="0" max="100" step="1" placeholder="Any"></label></div>
      <div data-table></div></div><p data-status role="status"></p>`;
    const get = k=>host.querySelector('[data-'+k+']');
    const source = get('source'), slot = get('slot'), metric = get('metric');
    const minutes = get('minutes'), floor = get('floor'), load = get('load');
    let context = {}, report, stamp, request = 0;

    function reset() {
      ++request; report = null;
      get('review').hidden = true;
      get('table').replaceChildren();
      get('status').textContent = '';
      load.disabled = !slot.value;
    }
    function configure(tactic, query, pool, archive, version) {
      const shape = tactic?.analysis_shape || [];
      const choices = [['club',archive?.club || tactic?.club || 'Managed club']];
      if (pool) choices.push(['pool',archive?'Saved FM shortlist':'Imported FM list']);
      if (query.club_uid && !archive) choices.push(['selected',query.club || 'Selected club']);
      const catalog = JSON.stringify([version,archive?.stamp,shape,choices,pool,query.club_uid,query.slot]);
      if (catalog === stamp) return;
      const previousSlot = slot.value, previousSource = source.value;
      const newClub = query.club_uid && query.club_uid !== context.query?.club_uid && !archive;
      const newPool = pool && pool !== context.pool;
      stamp = catalog;
      context = {tactic,query,pool,archive,shape};
      source.replaceChildren(...choices.map(([k,name])=>new Option(name,k)));
      if (newClub) source.value = 'selected';
      else if (newPool) source.value = 'pool';
      else source.value = choices.some(([k])=>k===previousSource) ? previousSource : choices[choices.length-1][0];
      slot.replaceChildren(...shape.map(s=>new Option(RoleProfiles.slotLabel(s[0],s[1]),s[0])));
      const selected = query.slot && query.slot!=='best' ? query.slot : previousSlot;
      if (shape.some(s=>s[0]===selected)) slot.value = selected;
      reset();
      if (!slot.value) get('status').textContent = 'Load a club tactic to choose a role.';
    }
    function show() {
      if (!report) return;
      if (!minutes.checkValidity() || !floor.checkValidity()) {
        get('table').replaceChildren();
        get('status').textContent = !minutes.checkValidity() ? 'Enter a whole number of minutes of zero or more.' : 'Enter a whole percentile from 0 to 100.';
        return;
      }
      const minimum = Number(minutes.value), key = metric.value;
      const samples = Object.fromEntries(report.rows.map(row=>[row.key,row]));
      const peers = RoleComparison.summarize(report.rows.map(row=>({key:row.key,eligible:true})),samples,[key],minimum);
      const rows = report.rows.filter(row=>row.minutes>0 && row.minutes>=minimum && Number.isFinite(row.metrics[key]))
        .map(row=>({row,rank:RoleComparison.percentile(peers,row,key)}))
        .filter(item=>floor.value==='' || (item.rank!=null && item.rank>=Number(floor.value)))
        .sort((a,b)=> (key==='goals_conceded_p90'?1:-1)*(a.row.metrics[key]-b.row.metrics[key]) || a.row.name.localeCompare(b.row.name));
      const title = RoleProfiles.labels[key];
      get('table').innerHTML = `<div class="table-scroll"><table data-column-view="scouting-match-output" data-column-title="Match output columns"><thead><tr>
        <th data-column-key="player" data-column-required>Player</th><th data-column-key="minutes">Minutes</th>
        <th data-column-key="measure">${esc(title)}</th><th data-column-key="percentile">Percentile</th>
        <th data-column-key="rating">Slot rating</th><th data-column-key="club" data-column-optional>Club</th></tr></thead>
        <tbody>${rows.map(({row,rank})=>`<tr><td><button type="button" class="text-button" data-player="${esc(row.key)}">${esc(row.name)}</button></td>
        <td>${row.minutes}</td><td data-sort-value="${row.metrics[key]}">${row.metrics[key].toFixed(key.endsWith('_pct')?1:2)}</td>
        <td data-sort-value="${rank??''}">${rank??'—'}</td><td data-sort-value="${row.rating??''}">${formatMeta(row.rating,'—')}</td><td>${esc(row.club||'—')}</td></tr>`).join('')
        || '<tr><td colspan="6">No players meet these thresholds.</td></tr>'}</tbody></table></div>`;
      get('status').textContent = `${report.cohort} · ${report.eligible} role-eligible · ${peers.byMetric[key].count} with this measure · ${report.date} · league, cup and continental minutes across all roles.`;
      get('table').querySelectorAll('[data-player]').forEach(button=>button.onclick=()=>openPlayer('key:'+button.dataset.player,slot.value));
    }
    async function read() {
      const id = ++request;
      load.disabled = true;
      get('review').hidden = true; get('status').textContent='Loading match output…';
      const q = new URLSearchParams({slot:slot.value,team:context.tactic.team,tactic:String(context.tactic.tactic_index ?? '')});
      if (source.value==='pool') q.set('pool',context.pool);
      if (source.value==='selected') q.set('club_uid',context.query.club_uid);
      try {
        const res = await fetch(scoutingPath('players/performance-pool',q)), data = await res.json();
        if (id!==request) return;
        if (!res.ok || !data.available) throw Error(data.error || data.message || 'Match output unavailable.');
        report = data;
        const s = context.shape.find(row=>row[0]===slot.value);
        const available = Object.keys(RoleProfiles.labels).filter(key =>
          report.rows.some(row => Number.isFinite(row.metrics?.[key])));
        if (!available.length) {
          get('status').textContent = report.cohort + ' · No recorded match measures for the eligible players.';
          return;
        }
        const recommended = RoleProfiles.forRole(s[1],s[3][0],'ip').metrics.filter(key=>available.includes(key));
        const recommendedGroup = document.createElement('optgroup'), all = document.createElement('optgroup');
        recommendedGroup.label = RoleProfiles.roleName(s[1]); all.label = 'Other measures';
        recommended.forEach(k=>recommendedGroup.append(new Option(RoleProfiles.labels[k],k)));
        available.filter(k=>!recommended.includes(k)).forEach(k=>all.append(new Option(RoleProfiles.labels[k],k)));
        metric.replaceChildren(...[recommendedGroup,all].filter(group=>group.children.length));
        get('review').hidden = false;
        show();
      } catch(error) {
        if (id===request) {report=null; get('status').textContent=error.message}
      } finally {if (id===request) load.disabled=false}
    }
    source.onchange = reset; slot.onchange = reset;
    minutes.oninput = show; floor.oninput = show; metric.onchange = show; load.onclick = read;
    return {configure};
  }
  return {mount};
})();
