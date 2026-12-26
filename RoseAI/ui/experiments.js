/* Controlled match research, kept separate from the default selection model. */
const Experiments = window.Experiments = (() => {
  const esc = escapeText;
  let root, selected, experiment, scenarios = [], experiments = [], saveId, saveClub;
  let generation = 0, viewRequest = 0, sourceRequest = 0, polling = false, initialized = false;
  const $l = selector => root.querySelector(selector);
  const text = (selector, value) => { $l(selector).textContent = value; };
  const human = value => String(value || '').replace(/^(IP|OP)/, '').replace(/([a-z])([A-Z])/g, '$1 $2');
  const number = value => value == null ? 'Not available' : Number(value).toFixed(3);
  function scope() { return $l('#labScope').value.trim() || 'Default career'; }
  async function api(path, data) {
    const response = await fetch('/api/lab/' + path, data === undefined ? {} : {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
    const value = await response.json();
    if (!response.ok) throw Error(value.error || 'Experiment request failed.');
    return value;
  }
  function message(value, error = false) {
    text('#labMessage', value); $l('#labMessage').classList.toggle('warning', error);
  }
  function action(selector, handler) {
    $l(selector).onclick = async event => {
      const button = event.currentTarget; button.disabled = true;
      const token = generation;
      try { await handler(event); }
      catch (error) { if (token === generation) message(error.message, true); }
      finally { button.disabled = false; updateActions(); }
    };
  }
  function download(value, filename) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], {type: 'application/json'}));
    const link = document.createElement('a'); link.href = url; link.download = filename; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function status() {
    const value = await api('status');
    $l('#labUrl').value = value.url;
    const issue = value.error || 'Engine compatibility needs attention.';
    text('#labConnection', value.ready ? 'Verified native engine connected · ' + value.native.engine_compatibility.adapter_version
      : issue.startsWith('Cannot reach Tactics Lab.') ? 'Simulator offline. Start Tactics Lab or check the local URL.' : issue);
    $l('#labConnection').title = value.ready ? '' : issue;
    $l('#labConnection').classList.toggle('warning', !value.ready);
    $l('#labOpenNative').href = value.url;
    return value;
  }
  async function reload() {
    const token = generation, data = await api('list?' + new URLSearchParams({scope: scope()}));
    if (token !== generation) return;
    scenarios = data.scenarios; experiments = data.experiments;
    const attributes = $l('#labAttributes');
    const picked = attributes.options.length
      ? new Set([...attributes.selectedOptions].map(o=>o.value)) : new Set(['Pace','Positioning']);
    attributes.replaceChildren(...(data.attributes || []).map(key=>new Option(human(key),key,false,picked.has(key))));
    $l('#labSources').innerHTML = scenarios.length ? scenarios.map(s => `<button class="lab-source ${selected?.id === s.id ? 'selected' : ''}" data-source="${esc(s.id)}"><strong>${esc(s.name)}</strong><span>${s.verified ? 'Verified for planning' : 'Needs review'}</span></button>`).join('') : '<p class="muted">Import a saved tactic, full scenario or FMF to begin.</p>';
    $l('#labSources').querySelectorAll('[data-source]').forEach(b => b.onclick = () => openScenario(b.dataset.source).catch(e => message(e.message, true)));
    const checked = new Set([...root.querySelectorAll('[data-fixture]:checked')].map(n => n.value));
    $l('#labFixtures').innerHTML = scenarios.filter(s => s.verified).map(s => `<label class="lab-check"><input type="checkbox" data-fixture value="${esc(s.id)}" ${checked.has(s.id) ? 'checked' : ''}>${esc(s.name)}</label>`).join('') || '<p class="muted">Verified fixtures will appear here.</p>';
    $l('#labHistory').innerHTML = experiments.length ? experiments.map(e => `<button class="lab-source" data-experiment="${esc(e.id)}" aria-current="${experiment?.id===e.id}"><strong>${esc(e.name)}</strong><span>${esc(e.status)} · ${e.valid_matches}/${e.total_matches} valid matches</span></button>`).join('') : '<p>No saved experiments.</p>';
    $l('#labHistory').querySelectorAll('[data-experiment]').forEach(b => b.onclick = () => openExperiment(b.dataset.experiment).catch(e => message(e.message, true)));
    const donor = $l('#labDonor'), previous = donor.value;
    donor.replaceChildren(new Option('Choose verified source', ''));
    scenarios.filter(s => s.verified).forEach(s => donor.add(new Option(s.name, s.id)));
    donor.value = scenarios.some(s=>s.verified && s.id===previous) ? previous : '';
    if (!donor.value) $l('#labDonorPlayers').replaceChildren();
    fixtureChange();
    updateActions();
  }

  function fixtureChange() {
    const fixture = scenarios.find(s=>s.id === $l('[data-fixture]:checked')?.value);
    const slot = $l('#labSlot'), previous = slot.value;
    const starters = fixture?.starters || [];
    slot.replaceChildren(...starters.map((p,i)=>new Option(`${i+1} · ${p.name} · ${p.position}`,i)));
    if (!starters.length) slot.add(new Option('Choose a verified fixture',''));
    else if (previous !== '' && Number(previous) < starters.length) slot.value = previous;
    slot.disabled = !starters.length;
    $l('#labPlan').disabled = !fixture;
  }

  function updateActions() {
    const file = $l('#labFile').files[0];
    const fmf = file?.name.toLowerCase().endsWith('.fmf');
    $l('#labImportSide').parentElement.hidden = !fmf;
    $l('#labAsOpponent').parentElement.hidden = !file || fmf;
    $l('#labAsOpponent').disabled = !selected;
    $l('#labImport').disabled = !file;
    $l('#labSaveCheck').disabled = !saveId;
    $l('#labSaveLoad').disabled = !$l('#labSaveTactic').value;
    $l('#labOpponents').disabled = !saveClub;
    $l('#labOpponentLoad').disabled = !selected || !$l('#labSaveOpponent').value;
  }
  function table(headers, rows, view) {
    const headings = headers.map((col, index) => {
      if (!view) return `<th>${esc(col)}</th>`;
      const [key, label, optional] = col;
      return `<th data-column-key="${esc(key)}"${index===0?' data-column-required':optional?' data-column-optional':''}>${esc(label)}</th>`;
    });
    return `<div class="table-scroll"><table${view?` data-column-view="${esc(view)}"`:''}><thead><tr>${headings.join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function instructionList(team, catalog) {
    return catalog.team_instructions.map(g => {
      const choice = g.options.find(o => o.id === team.instructions[String(g.id)]);
      return `<li>${esc(human(g.name))}: ${esc(choice?.source_gif || choice?.label || team.instructions[String(g.id)])}</li>`;
    }).join('');
  }
  async function openScenario(id) {
    const token = generation, request = ++sourceRequest, record = await api('scenario?' + new URLSearchParams({id}));
    if (token !== generation || request !== sourceRequest || record.scope !== scope()) return;
    selected = record;
    $l('#labPreview').innerHTML = `<h3>${esc(record.name)}</h3><p>${record.verified ? 'Verified' : 'Review both teams before verifying.'} · Source: ${esc(record.source.name)}</p>
      <p class="muted">${esc(record.source.notice || 'Imported full scenario. Confirm that the roster, phases and instructions match your intended experiment.')}</p>
      <p class="lab-condition">Starting conditions · full condition and sharpness, zero fatigue, morale 20, team cohesion 80, club cohesion 100.</p>
      ${record.scenario.teams.map((team, side) => `<details ${side === 0 ? 'open' : ''}><summary>${side ? 'Opponent' : 'Tested team'}: ${esc(team.name)} · ${team.roster_size || team.players.length} players · ${esc(team.tactic_name || 'Unnamed tactic')}</summary>
      ${table(['Slot', 'Starter', 'In possession', 'Out of possession'], team.lineup.map((index, slot) => [slot+1, `<button type="button" class="text-button" data-lab-player="${side}:${index}">${esc(team.players[index].name)}</button>`, ...team.phases.map(phase => `${esc(phase[slot].position)} · ${esc(human(phase[slot].role))}<small>Duty bits: ${esc(phase[slot].duty || '0')}</small>`)]))}
      <details><summary>Team instructions and mentality (${team.mentality})</summary><ul>${instructionList(team, record.catalog)}</ul></details>
      <details><summary>Individual instructions, set pieces, feet and hidden attributes</summary><pre>${esc(JSON.stringify({phases: team.phases, setpieces: team.setpieces, captains: team.captains, takers: team.takers, players: team.players.slice(0, team.roster_size || team.players.length)}, null, 2))}</pre></details></details>`).join('')}
      <details><summary>Provenance and exact input hash</summary><pre>${esc(JSON.stringify({hash: record.hash, source: record.source}, null, 2))}</pre></details>
      <div class="action-row"><button class="btn" id="labVerify">${record.verified ? 'Reconfirm reviewed inputs' : 'Verify reviewed inputs'}</button><button class="btn ghost" id="labExportSource">Export full scenario</button><button class="btn ghost" id="labRefreshRoster">Refresh attributes from live save</button></div>
      <div class="action-row"><label>FM27 club UID <input id="labClubUid" type="number" min="1" placeholder="1570 for Rangers" value="${esc(record.source.career_save?.club_uid || '')}"></label><button class="btn ghost" id="labApply">Use imported shape in club analysis</button></div>`;
    $l('#labPreview').querySelectorAll('[data-lab-player]').forEach(button=>button.onclick=()=>{
      const [side,index]=button.dataset.labPlayer.split(':').map(Number), player=record.scenario.teams[side].players[index];
      let dialog=document.querySelector('#labPlayerDetail');if(!dialog){dialog=document.createElement('dialog');dialog.id='labPlayerDetail';dialog.className='workspace-dialog';document.body.append(dialog)}
      const attributes=[...record.catalog.attributes].sort((a,b)=>a.id-b.id);
      dialog.innerHTML=`<div class="dialog-title"><h2>${esc(player.name)}</h2><button class="btn ghost" data-close>Close</button></div><p>Frozen experiment player · ${esc(record.scenario.teams[side].name)} · ${esc(record.name)}</p>${table(['Attribute','Stored value'],attributes.map((a,i)=>[esc(human(a.name)),esc(player.attributes[i])]))}<details><summary>Native profile</summary><pre>${esc(JSON.stringify(player.native_profile||{},null,2))}</pre></details>`;
      dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
    });
    action('#labVerify', async () => { await api('verify', {id: record.id, hash: record.hash}); await openScenario(record.id); await reload(); message('Inputs verified. Select this fixture in the experiment design.'); });
    action('#labExportSource', () => download(record.scenario, 'rosebot-scenario.json'));
    action('#labRefreshRoster', async () => { const value = await api('refresh-roster', {id: record.id}); await openScenario(value.id); await reload(); message('A new snapshot was created. Review it before use.'); });
    action('#labApply', async () => { const value = await api('apply-tactic', {id: record.id, club_uid: Number($l('#labClubUid').value)}); message('Saved ' + value.name + '. Re-analyse the club and choose the imported tactic.'); });
    await reload();
  }
  async function importFile(file) {
    if (file.size > 24*1024*1024) throw Error('File exceeds 24 MB. Use a full scenario JSON or tactic FMF.');
    let data = {scope: scope(), name: file.name.slice(0, 120), filename: file.name};
    if (file.name.toLowerCase().endsWith('.fmf')) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (bytes.length > 4*1024*1024) throw Error('FMF files must be at most 4 MB.');
      let binary = ''; for (let i=0; i<bytes.length; i+=8192) binary += String.fromCharCode(...bytes.subarray(i, i+8192));
      data = {...data, file_base64: btoa(binary), base_id: selected?.id, side: Number($l('#labImportSide').value)};
    } else {
      data.scenario = JSON.parse(await file.text());
      if ($l('#labAsOpponent').checked) {
        if (!selected) throw Error('Select the baseline source before importing another opponent.');
        data.base_id = selected.id; data.as_opponent = true;
      }
    }
    const token = generation, value = await api('import', data);
    if (token !== generation) return;
    await openScenario(value.id); message('Import accepted by the native validator. Review the preview before verifying.');
  }
  async function openExperiment(id, withReport = true) {
    const request = ++viewRequest, token = generation, value = await api('experiment?' + new URLSearchParams({id, report: withReport ? '1' : '0'}));
    if (token !== generation || request !== viewRequest || value.scope !== scope()) return;
    experiment = value;
    renderExperiment(value);
    if (value.live) poll();
  }
  function renderExperiment(value) {
    $l('#labRunControls').hidden = value.status === 'complete' || value.live;
    for (const item of $l('#labHistory').querySelectorAll('[data-experiment]')) {
      const current = item.dataset.experiment === value.id;
      item.setAttribute('aria-current',String(current));
      if (current) item.querySelector('span').textContent = `${value.status} · ${value.valid_matches}/${value.total_matches} valid matches`;
    }
    $l('#labExperiment').innerHTML = `<h3>${esc(value.name)}</h3><p><strong>${esc(value.status)}</strong> · ${value.valid_matches}/${value.total_matches} valid matches${value.task_progress ? ` · current ${esc(value.task_progress.stage)} batch ${value.task_progress.completed}/${value.task_progress.total}` : ''}</p>
      <progress max="${value.total_matches}" value="${value.valid_matches}" aria-label="Valid experiment matches"></progress>
      ${value.error ? `<p class="warning">${esc(value.error)}</p>` : ''}
      <p>${value.variants.length} variants across ${value.contexts.length} opponent/venue contexts. Exploration: ${value.stages.exploration.count} seeds (${value.stages.exploration.first}–${value.stages.exploration.last}); validation: ${value.stages.validation.count} fresh seeds (${value.stages.validation.first}–${value.stages.validation.last}).</p>
      <details><summary>Frozen inputs, lineup changes and assumptions</summary><pre>${esc(JSON.stringify({hash: value.hash, variants: value.variants, contexts: value.contexts, policy: value.policy, engine: value.engine}, null, 2))}</pre></details>
      <div class="action-row"><button class="btn" id="labRun" ${value.live || value.status === 'complete' ? 'disabled' : ''}>${value.status === 'planned' ? 'Run frozen experiment' : 'Resume missing matches'}</button><button class="btn ghost" id="labPause" ${value.live ? '' : 'disabled'}>Pause and retain results</button><button class="btn ghost" id="labReport">Refresh evidence</button><button class="btn ghost" id="labExport">Export plan and evidence</button></div>
      <div id="labReportBody">${value.report ? renderReport(value.report) : '<p>Refresh evidence to load the report.</p>'}</div>
      <details><summary>Task exports and external result import</summary><p>Import a complete native job export for the selected task. Seeds, scenario and engine hashes must match.</p><label>Task <select id="labResultTask">${value.tasks.map(t => `<option value="${esc(t.id)}">${esc(t.stage)} · ${esc(t.context)} · ${esc(t.variant)}${t.received ? ' (received)' : ''}</option>`).join('')}</select></label><div class="action-row"><button class="btn ghost" id="labTaskExport">Export task request</button><label>Native job export JSON <input type="file" id="labResultFile" accept=".json"></label></div></details>`;
    action('#labRun', async () => { if (!$l('#labWorkers').reportValidity()) return; await api('run', {id: value.id, workers: Number($l('#labWorkers').value)}); await openExperiment(value.id, false); });
    action('#labPause', async () => { await api('pause', {id: value.id}); message('Pausing the native batch; completed matches will be retained.'); });
    action('#labReport', () => openExperiment(value.id));
    action('#labExport', async () => download(await api('export?id=' + value.id), 'rosebot-experiment-' + value.id + '.json'));
    action('#labTaskExport', async () => download(await api('task?' + new URLSearchParams({id: value.id, task: $l('#labResultTask').value})), 'rosebot-task.json'));
    $l('#labResultFile').onchange = async event => {
      const file = event.target.files[0]; if (!file) return;
      try { if (file.size > 24*1024*1024) throw Error('Result file exceeds 24 MB.'); await api('import-results', {id: value.id, task: $l('#labResultTask').value, package: JSON.parse(await file.text())}); await openExperiment(value.id); }
      catch (error) { message(error.message, true); }
    };
  }
  function renderReport(report) {
    const outcomes = [['name','Lineup / change'],['matches','Matches'],['record','W / D / L'],['points','Points / match'],
      ['goals_for','Goals for / match'],['goals_against','Goals against / match'],['xg','xG for / match',true],['xga','xG against / match',true]];
    const changes = [['name','Change vs baseline'],['validation','Validation ΔxGD'],['interval','Adjusted interval'],
      ['points','Δ points / match'],['evidence','Evidence'],['exploration','Exploration ΔxGD',true]];
    return `<p>${report.valid_matches} valid · ${report.missing_matches} missing · ${report.failed_attempts} failed attempts · ${report.rejected_matches} rejected matches</p>
      <h4>Validation outcomes</h4>${table(outcomes, (report.absolute || []).filter(r => r.stage === 'validation').map(r =>
        [esc(r.name), `${r.n}/${r.expected}`, `${r.wins} / ${r.draws} / ${r.losses}`, number(r.metrics.points),
          number(r.metrics.goals_for), number(r.metrics.goals_against), number(r.metrics.xg), number(r.metrics.xga)]), 'experiment-outcomes')}
      <h4>Paired changes and uncertainty</h4>
      ${table(changes, report.rows.map(r => [esc(r.name), number(r.validation.mean), `${number(r.validation.lower)} to ${number(r.validation.upper)}`,
        number(r.validation.metrics.points), esc(r.evidence), number(r.exploration.mean)]), 'experiment-changes')}
      ${report.rows.map(r => `<details><summary>${esc(r.name)} · ${r.validation.n}/${r.validation.expected_seed_clusters} validation seed clusters</summary><p>${r.validation.paired_matches}/${r.validation.expected_pairs} matched validation pairs. Change per attribute/familiarity point: ${number(r.validation.per_point)}.</p>
      ${table(['Opponent', 'Venue', 'Pairs', 'ΔxGD'], r.validation.contexts.map(c => [esc(c.opponent), esc(c.venue), c.n, number(c.xg_difference)]))}
      <ul>${r.warnings.map(w => `<li>${esc(w)}</li>`).join('')}</ul>${r.change.cost ? `<p>Stored fee: ${esc(r.change.cost.stored_fee ?? 'Unknown')}; current weekly wage: ${esc(r.change.cost.weekly_wage ?? 'Unknown')}. These are snapshot costs, not an agreed deal.</p>` : ''}<pre>${esc(JSON.stringify(r.validation.metrics, null, 2))}</pre></details>`).join('')}
      <p class="muted">${esc(report.interval)}</p><p class="muted">${esc(report.note)}</p>`;
  }
  async function poll() {
    if (polling) return; polling = true;
    try {
      while (experiment?.live) {
        await new Promise(resolve => setTimeout(resolve, 2500));
        if (!experiment) break;
        await openExperiment(experiment.id, false);
      }
      if (experiment) {
        await openExperiment(experiment.id); await reload();
        if (experiment?.status === 'complete') message('Experiment complete.');
      }
    } catch (error) { message(error.message, true); }
    finally { polling = false; }
  }
  async function plan() {
    const kind = $l('#labKind').value;
    for (const input of root.querySelectorAll('#labDesign input[type=number]')) {
      if (!input.reportValidity()) return;
    }
    if (kind !== 'selection' && !$l('#labSlot').value) throw Error('Choose a verified fixture and starter slot.');
    const data = {scope: scope(), name: $l('#labName').value, kind,
      fixtures: [...root.querySelectorAll('[data-fixture]:checked')].map(n => n.value),
      roster_size: Number($l('#labRoster').value), first_seed: Number($l('#labSeed').value),
      exploration: Number($l('#labExplore').value), validation: Number($l('#labValidate').value),
      minimum_effect: Number($l('#labEffect').value), venues: $l('#labVenue').value === 'both' ? ['home', 'away'] : [$l('#labVenue').value]};
    if (kind === 'attributes' || kind === 'familiarity') {
      data.slots = [Number($l('#labSlot').value)];
      if (kind === 'attributes') data.attributes = [...$l('#labAttributes').selectedOptions].map(option=>option.value);
      if (kind === 'familiarity') data.position = $l('#labPosition').value;
      data.levels = $l('#labLevels').value.split(',').map(v => Number(v.trim()));
    }
    if (kind === 'replacement') {
      data.slot = Number($l('#labSlot').value);
      data.replacements = [...$l('#labDonorPlayers').selectedOptions].map(o => ({scenario_id: $l('#labDonor').value, side: Number(o.dataset.side), index: Number(o.value)}));
      data.shortlist_keys = [...$l('#labShortlist').selectedOptions].map(o => o.value);
    }
    message('Validating and freezing every scenario. No matches have started.');
    const token = generation, value = await api('plan', data);
    if (token !== generation) return;
    await openExperiment(value.id); await reload();
    message('Plan frozen. Review its match count, variants and assumptions before running.');
  }
  function kindChange() {
    const kind = $l('#labKind').value;
    $l('#labIntervention').hidden = kind === 'selection';
    $l('#labSweep').hidden = !['attributes', 'familiarity'].includes(kind);
    $l('#labAttributeLabel').hidden = kind !== 'attributes';
    $l('#labPositionLabel').hidden = kind !== 'familiarity';
    $l('#labReplacement').hidden = kind !== 'replacement';
    const levels = $l('#labLevels');
    if (levels.dataset.kind) levels.dataset[levels.dataset.kind] = levels.value;
    if (kind === 'attributes' || kind === 'familiarity') {
      levels.dataset.kind = kind;
      levels.value = levels.dataset[kind] ?? (kind === 'familiarity' ? '1,10,15,20' : '9,12,15,18');
    } else delete levels.dataset.kind;
    const list = window.Workspace?.experimentTargets?.() || [];
    const shortlist = $l('#labShortlist'), chosen = new Set([...shortlist.selectedOptions].map(o=>o.value));
    shortlist.replaceChildren(...list.map(p => new Option(p.name + ' · ' + (p.club || 'Unattached'), p.key,false,chosen.has(p.key))));
  }
  async function saveStatus() {
    if (!saveId) return;
    const id = saveId, value = await api('save-status?id=' + id);
    if (id !== saveId) return;
    text('#labSaveStatus', value.status === 'complete' ? `Save ready · ${value.date} · ${value.build}` : (value.stage || value.status));
    $l('#labSaveChoices').hidden = value.status !== 'complete';
    if (value.status === 'error') {
      message('Tactics Lab could not read this save: ' + (value.stage || 'Unknown parser error') + '. Import a full scenario JSON or FMF instead. FMF contains tactics only; it cannot recover the save roster.', true);
    }
    if (value.status !== 'complete') return;
    const select = $l('#labSaveClub'); select.replaceChildren(new Option('Choose club', ''));
    (value.clubs || []).forEach(c => select.add(new Option(c.name, c.uid)));
    if (saveClub && [...select.options].some(o => o.value === String(saveClub))) select.value = String(saveClub);
    else clearClub();
    $l('#labSaveChoices').hidden = false;
  }
  function clearClub() {
    saveClub = null;
    $l('#labSaveTactic').replaceChildren();
    $l('#labSaveOpponent').replaceChildren();
    updateActions();
  }
  async function chooseClub() {
    clearClub();
    if (!$l('#labSaveClub').value) return;
    const club = saveClub = Number($l('#labSaveClub').value), id = saveId;
    const value = await api('save-club', {id,club_uid:club});
    if (id !== saveId || club !== saveClub) return;
    const tactics = value.tactics.filter(t=>t.available && t.index !== 'board');
    $l('#labSaveTactic').replaceChildren(...tactics.map(t=>new Option(t.name,t.index)));
    if (!tactics.length) $l('#labSaveTactic').add(new Option('No saved tactics',''));
    updateActions();
  }
  async function chooseDonor() {
    const id = $l('#labDonor').value, token = generation;
    const select = $l('#labDonorPlayers');
    select.replaceChildren();
    if (!id) return;
    const source = await api('scenario?' + new URLSearchParams({id}));
    if (id !== $l('#labDonor').value || token !== generation) return;
    for (const [side,team] of source.scenario.teams.entries()) {
      const group = document.createElement('optgroup');
      group.label = team.name;
      team.players.slice(0,team.roster_size || team.players.length).forEach((p,i)=>{
        const option = new Option(p.name,i);
        option.dataset.side = side;
        group.append(option);
      });
      select.append(group);
    }
  }
  function init(node) {
    if (initialized) return; initialized = true; root = node; root.classList.add('lab-workspace');
    root.innerHTML = `<div class="lab-heading"><div><h2>Match experiments</h2></div><label>Experiment workspace <input id="labScope" maxlength="250" value="Default career"></label></div>
      <p id="labMessage" role="status" aria-live="polite"></p>
      <details class="workspace-card" open><summary>Local simulator connection</summary><p id="labConnection">Checking connection…</p><div class="desk-toolbar"><label class="desk-field">Loopback URL <input id="labUrl" value="http://127.0.0.1:18765"></label><button class="btn ghost" id="labConnect">Check connection</button><button class="btn ghost" id="labSetup">Set up / start v1114</button><a class="btn ghost" id="labOpenNative" href="http://127.0.0.1:18765" target="_blank" rel="noopener">Open Tactics Lab</a></div><p class="muted">Requires a compatible FM27 installation and an active Steam session.</p></details>
      <div class="lab-columns"><section class="workspace-card"><h3>1. Import and verify</h3><div class="desk-toolbar"><label class="desk-field">Scenario JSON or tactic FMF <input type="file" id="labFile" accept=".json,.fmf"></label><label class="desk-field" hidden>Apply FMF to <select id="labImportSide"><option value="0">Tested team</option><option value="1">Opponent</option></select></label><label class="lab-check" hidden><input type="checkbox" id="labAsOpponent">Use opponent with selected baseline</label><button class="btn" id="labImport" disabled>Import file</button></div>
      <details><summary>Read a career save directly</summary><label>Local .fm path <input id="labSavePath" placeholder="C:\\...\\games\\career.fm"></label><div class="action-row"><button class="btn ghost" id="labSaveRead">Read save</button><button class="btn ghost" id="labSaveCheck">Check save progress</button></div><p id="labSaveStatus"></p><div id="labSaveChoices" hidden><label>Club <select id="labSaveClub"></select></label><div class="desk-toolbar"><label class="desk-field">Saved tactic <select id="labSaveTactic"></select></label><button class="btn ghost" id="labSaveLoad">Import tactic and roster</button></div><button class="btn ghost" id="labOpponents">Find opponents</button><div class="desk-toolbar"><label class="desk-field">Opponent <select id="labSaveOpponent"></select></label><button class="btn ghost" id="labOpponentLoad">Add to selected baseline</button></div></div></details>
      <div id="labSources" class="lab-source-list"></div><div id="labPreview"></div></section>
      <section id="labDesign" class="workspace-card"><h3>2. Design an experiment</h3><label>Name <input id="labName" maxlength="120" value="Rangers tactical comparison"></label><label>Question <select id="labKind"><option value="selection">Which XI? GRF vs role profiles vs community Meta</option><option value="attributes">Which attribute levels help this role?</option><option value="familiarity">How much does positional familiarity matter?</option><option value="replacement">Which signing improves this XI?</option></select></label><fieldset><legend>Verified opponent fixtures</legend><div id="labFixtures"></div></fieldset>
      <div id="labIntervention" hidden><label>Starter slot <select id="labSlot" disabled><option value="">Choose a verified fixture</option></select></label><div id="labSweep" class="lab-fields"><label id="labAttributeLabel">Attributes (choose up to 12)<select id="labAttributes" multiple size="5"></select></label><label id="labPositionLabel" hidden>Familiarity position <select id="labPosition">${['GK','DL','DC','DR','DM','ML','MC','MR','AML','AMC','AMR','ST','WBL','WBR'].map(p => `<option>${p}</option>`).join('')}</select></label><label>Target levels (1–20, comma separated)<input id="labLevels" value="9,12,15,18"></label></div><div id="labReplacement" hidden><label>Verified replacement source<select id="labDonor"></select></label><label>Players (select one or more)<select id="labDonorPlayers" multiple size="5"></select></label><label>Live shortlist targets<select id="labShortlist" multiple size="4"></select></label><p class="muted">Import each target’s native profile to retain traits. Fees and wages are estimates. Check availability in FM.</p></div></div>
      <fieldset><legend>Match conditions</legend><div class="lab-fields"><label>Venue <select id="labVenue"><option value="both">Home and away</option><option value="home">Home only</option><option value="away">Away only</option></select></label><label>Equal roster size <input required id="labRoster" type="number" min="11" max="23" value="23"></label></div></fieldset><fieldset><legend>Sampling and evidence</legend><div class="lab-fields"><label>First seed <input required id="labSeed" type="number" min="0" max="4294967295" value="1000"></label><label>Exploration seeds per context <input required id="labExplore" type="number" min="2" max="1000" value="50"></label><label>Fresh validation seeds <input required id="labValidate" type="number" min="2" max="1000" value="50"></label><label>Minimum useful ΔxGD <input required id="labEffect" type="number" min="0" max="5" step="0.01" value="0.02"></label></div></fieldset>
      <details><summary>Simulation conditions</summary><p>Both teams use equal roster sizes. Variants use neutral opponent instructions and specific marking. Hidden attributes and feet carry over. Only selected players retain taker priorities.</p></details><button class="btn" id="labPlan">Preview frozen experiment</button></section></div>
      <section class="workspace-card"><h3>3. Run and assess evidence</h3><div id="labHistory" class="lab-history"></div><div id="labRunControls" hidden><label class="desk-field">Native workers<input id="labWorkers" type="number" min="1" max="8" value="2" required></label></div><div id="labExperiment"></div></section>`;
    $l('#labScope').value = localStorage.getItem('rosebot.experiment.scope') || 'Default career';
    $l('#labScope').onchange = () => { generation++; selected = experiment = saveId = null;
      clearClub(); scenarios=[]; $l('#labSaveChoices').hidden = true; $l('#labRunControls').hidden = true;
      for (const id of ['labDonor','labDonorPlayers','labFixtures','labHistory','labSources','labSaveStatus']) $l('#'+id).replaceChildren();
      $l('#labAsOpponent').checked = false; fixtureChange(); updateActions(); localStorage.setItem('rosebot.experiment.scope', scope()); text('#labPreview', 'Select an import in this workspace.'); text('#labExperiment', 'Select an experiment in this workspace.'); reload().catch(e => message(e.message, true)); };
    action('#labConnect', async () => { await api('settings', {url: $l('#labUrl').value}); await status(); message('Connector verified.'); });
    action('#labSetup', async () => { const value = await api('setup', {}); message(value.message || 'Local service is already connected.'); await status(); });
    $l('#labFile').onchange = updateActions;
    action('#labImport', async () => {
      const file = $l('#labFile').files[0];
      if (!file) return;
      message('Importing and checking inputs…');
      await importFile(file);
      $l('#labFile').value = '';
    });
    $l('#labKind').onchange = kindChange;
    $l('#labFixtures').onchange = fixtureChange;
    $l('#labDonor').onchange = () => chooseDonor().catch(error=>message(error.message,true));
    action('#labPlan', plan);
    action('#labSaveRead', async () => { const token = generation; saveId = null; clearClub(); $l('#labSaveChoices').hidden = true;
      const value = await api('save-import', {path: $l('#labSavePath').value}); if (token !== generation) return; saveId = value.id; message('Save reader started. Use Check save progress.'); await saveStatus(); });
    action('#labSaveCheck', saveStatus);
    $l('#labSaveClub').onchange = () => chooseClub().catch(error=>message(error.message,true));
    action('#labSaveLoad', async () => { const option = $l('#labSaveTactic').selectedOptions[0]; if (!option) throw Error('No saved tactic is available for this club. Import its FMF instead.'); const value = await api('save-load', {id: saveId, club_uid: saveClub, tactic_index: Number(option.value), scope: scope(), name: option.text}); await openScenario(value.id); });
    action('#labOpponents', async () => { const id = saveId, club = saveClub; const value = await api('save-opponents', {id,club_uid:club}); if (id !== saveId || club !== saveClub) return; message(value.status === 'complete' ? 'Opponent previews ready. Add and verify each fixture.' : value.stage || value.status); $l('#labSaveOpponent').replaceChildren(...(value.opponents || []).map(o => new Option(o.opponent_name || o.name || o.club || o.key, o.key))); });
    action('#labOpponentLoad', async () => { if (!selected) throw Error('Select the tested team’s baseline first.'); const value = await api('save-opponent', {id: saveId, club_uid: saveClub, key: $l('#labSaveOpponent').value, base_id: selected.id}); await openScenario(value.id); });
    kindChange(); fixtureChange(); updateActions();
  }
  async function show() {
    await Promise.all([status().catch(error=>text('#labConnection',error.message)),
      reload().catch(error=>message(error.message,true))]);
  }
  return {init, show};
})();
