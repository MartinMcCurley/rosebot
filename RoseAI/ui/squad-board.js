// Portrait football frame and formation markers, following PabloCorso/tactical-board's
// viewer model. Rosebot supplies its configured coordinates and squad assignments.
const SquadBoard = (() => {
  const tiers = ['First choice', 'Second choice', 'Third choice'];
  const tones = {safe: 'Safe', watch: 'Watch', danger: 'Danger'};
  const esc = escapeText;
  const pitchTiers = ['Selected XI', 'Backups', 'Prospects'];
  const combined = -1;
  const combinedLabel = 'Starter and backup';
  const squadLabel = CAREER.id==='rangers' ? 'First team' : 'Full squad';
  const available = -2;
  let tier = available, phase = 'ip', selected, slots = [];
  let summary = '';

  function forPitch(analysis) {
    if (CAREER.id!=='rangers') return analysis;
    const club_squad = analysis.club_squad.filter(p=>p.selected_team);
    const members = new Set(club_squad.map(p=>p.addr));
    const shape = analysis.shape.map(s=>({...s, choices:s.choices.map(p=>p && members.has(p.addr) ? p : null)}));
    const candidates = Object.fromEntries(Object.entries(analysis.candidates).map(([sid,rows])=>
      [sid,rows.filter(p=>members.has(p.addr))]));
    return {...analysis, shape, club_squad, candidates};
  }

  function coverage(slot, assessment) {
    const [first, second] = slot.choices;
    if (!first) return ['danger', 'This position has no assigned starter.'];
    if (!second) return ['danger', 'This position has no assigned backup. Each player can hold one place in the depth chart.'];
    if (!slot.cover_ok) return ['danger', 'The backup falls below the club’s minimum cover level (55 CA and 75% of the starter’s CA).'];
    if (assessment.need === 'upgrade') return ['watch', `Starter CA ${first.ca} is below the division median of ${assessment.league_median} for this slot.`];
    if (assessment.need === 'thin') return ['watch', 'The backup trails the starter by over 20 CA or the division’s typical backup by over 8 CA.'];
    if (assessment.need === 'improve') return ['watch', 'The starter is more than 5 CA below your starting XI average.'];
    if (second.meta < first.meta * .85) return ['watch', 'The backup’s IP Meta is below 85% of the starter’s.'];
    return ['safe', 'Both senior choices meet the cover standard and the backup has at least 85% of the starter’s IP Meta.'];
  }

  // Keep players on the same tactical line readable when coordinates bunch up.
  function layout(shape, phase, expandLists = false) {
    const xKey = 'x_' + phase, yKey = 'y_' + phase;
    const lines = [];
    for (const s of [...shape].sort((a,b) => b[yKey]-a[yKey])) {
      const line = lines.at(-1);
      if (line && line[0][yKey]-s[yKey] < 11) line.push(s);
      else lines.push([s]);
    }
    const gap = Math.min(12, 86 / Math.max(1, lines.length-1));
    let previousY = 7-gap;
    return lines.flatMap((line, i) => {
      const lineY = 100-line.reduce((sum,s)=>sum+s[yKey],0)/line.length;
      const y = Math.min(93-(lines.length-i-1)*gap, Math.max(previousY+gap,lineY));
      previousY = y;
      const ordered = line.sort((a,b) => a[xKey]-b[xKey]);
      const spacing = ordered.slice(1).map((s,j)=>s[xKey]-ordered[j][xKey]-1);
      const edgeRoom = 2*Math.min(ordered[0][xKey]-1,99-ordered.at(-1)[xKey]);
      const preferredWidth = expandLists ? 30 : Math.min(22, Math.max(16, Math.min(edgeRoom,...spacing)));
      const width = Math.min(preferredWidth, 96 / line.length - 1);
      let previous = 1-width/2;
      return ordered.map((slot,j) => {
        const right = 99-width/2-(line.length-j-1)*(width+1);
        const x = Math.min(right, Math.max(previous+width+1, slot[xKey]));
        previous = x;
        return {slot, x, y:Math.max(7, Math.min(93, y + (100-slot[yKey]-lineY))), width, line:i+1};
      });
    });
  }

  const sortLabels = {default:'Default order', ca:'CA', pa:'PA', meta:'Meta', potential_meta:'Potential Meta'};

  function positionSortControl(slotId) {
    const mode = Workspace.positionSort(slotId);
    const options = Object.entries(sortLabels).map(([value,label]) =>
      `<option value="${value}"${mode===value?' selected':''}>${label}</option>`);
    return `<select data-position-sort="${esc(slotId)}" aria-label="Sort ${esc(slotId)} players by" title="Sort ${esc(slotId)} players by">${options.join('')}</select>`;
  }

  function pitchSortButtons(slotId) {
    const mode = Workspace.positionSort(slotId);
    return `<div class="slot-sort-buttons" role="group" aria-label="Sort players at ${esc(slotId)}">
      ${['ca','pa','meta','potential_meta'].map(metric => `<button type="button" data-position-sort="${esc(slotId)}"
        data-sort-metric="${metric}" aria-pressed="${mode===metric}"
        title="Sort by ${sortLabels[metric]}, highest first. Click again for default order.">${metric==='potential_meta'?'pMeta':sortLabels[metric]}</button>`).join('')}
    </div>`;
  }

  function sortPositionPlayers(rows, mode) {
    if (mode==='default' || !Object.hasOwn(sortLabels, mode)) return rows;
    function rating(p) {
      const value = mode==='potential_meta' ? p.pitch_potential_meta : mode==='meta' ? p.fit ?? p.meta : p[mode];
      if ((mode==='ca' || mode==='pa') && !(value>=1 && value<=200)) return -Infinity;
      return Number.isFinite(value) ? value : -Infinity;
    }
    return rows.sort((a,b) => rating(b)-rating(a) || (a.name||'').localeCompare(b.name||''));
  }

  function slotPlayers(analysis, slot) {
    const rows = analysis.club_squad.filter(p => p.meta_position===slot.slot && !analysis.controls.excluded.includes(p.key));
    const mode = Workspace.positionSort(slot.slot);
    if (mode !== 'default') return sortPositionPlayers(rows, mode);
    const priority = new Map(slot.choices.map((p,i) => [p?.addr,i]));
    return rows.sort((a,b) => (priority.get(a.addr)??tiers.length) - (priority.get(b.addr)??tiers.length)
      || b.meta-a.meta || (a.name||'').localeCompare(b.name||''));
  }

  function playerItems(rows, slot) {
    return rows.map(p => {
      const fam = slot.phase_positions.map((pos,i) => (i?'OOP ':'IP ') + pos + ' ' + (p.positions[pos]??0) + '/20');
      const ratings = esc(pitchRatings(p));
      return `<li title="${pitchRatingCaption()} · ${ratings} · ${esc(fam.join(' · '))}">${playerLink(p, false, {showLoanLabel:false})} <span class="marker-ratings">${ratings}</span></li>`;
    }).join('');
  }

  function refreshPositionLists(slotId) {
    const analysis = STATE.pitchAnalysis;
    const slot = analysis?.shape.find(s => s.slot===slotId);
    if (!slot) return;
    const items = playerItems(slotPlayers(analysis, slot), slot);
    const mode = Workspace.positionSort(slotId);
    for (const card of document.querySelectorAll('.available-slot')) {
      if (card.querySelector('[data-position-slot]').dataset.positionSlot!==slotId) continue;
      for (const button of card.querySelectorAll('[data-sort-metric]')) {
        button.setAttribute('aria-pressed', String(button.dataset.sortMetric===mode));
      }
      const list = card.querySelector('ul');
      if (list) list.innerHTML = items;
    }
  }

  function squadCards(analysis, phase, coverageBySlot = {}) {
    return layout(analysis.shape, phase, true).map(({slot, x, width, line}) => {
      const rows = slotPlayers(analysis, slot);
      const heading = pitchPosition(slot,phase) + ' · ' + (phase==='ip'?slot.in_poss:slot.out_poss);
      const start = Math.round(x-width/2)+1;
      return `<section class="available-slot ${coverageBySlot[slot.slot]||''}" style="grid-row:${line};grid-column:${start} / span ${Math.round(width)}">
        <div class="slot-heading">
          <button type="button" data-position-slot="${esc(slot.slot)}" aria-label="${esc(heading)}, ${rows.length} players, position details">${esc(heading)} (${rows.length})</button>
          ${rows.length>1?pitchSortButtons(slot.slot):''}
        </div>
        ${rows.length?`<ul>${playerItems(rows, slot)}</ul>`:'<p>No players assigned</p>'}</section>`;
    }).join('');
  }

  const pitchLines = `<svg viewBox="0 0 100 140" preserveAspectRatio="none" aria-hidden="true">
    <g fill="none" stroke="currentColor" stroke-width=".36">
      <path d="M3 3H97V137H3Z M3 70H97 M21 3V23H79V3 M37 3V11H63V3 M21 137V117H79V137 M37 137V129H63V137"/>
      <circle cx="50" cy="70" r="12"/><path d="M40 23Q50 34 60 23 M40 117Q50 106 60 117"/>
    </g><g fill="currentColor"><circle cx="50" cy="70" r=".7"/><circle cx="50" cy="17" r=".65"/><circle cx="50" cy="123" r=".65"/></g>
  </svg>`;

  function init(view) {
    view.innerHTML = `<div class="rangers-heading"><h1 class="squad-title">${esc(CAREER.club)} squad overview</h1><a class="text-button" href="#clubAnalysis">Club analysis</a></div>
      <p id="squadBoardStatus" role="status">Reading the squad and tactic…</p>
      <div id="squadBoardLayout" hidden>
        <section class="formation-panel" aria-label="Formation">
          <div class="board-heading"><h2>Formation</h2><span id="formationName"></span></div>
          <div class="tier-controls" role="group" aria-label="Choice shown on the pitch">
            <button type="button" data-tier="${available}" aria-pressed="true">${squadLabel}</button>
            <button type="button" data-tier="${combined}" aria-pressed="false">${combinedLabel}</button>
            ${pitchTiers.map((name,i)=>`<button type="button" data-tier="${i}" aria-pressed="${i===tier}">${name}</button>`).join('')}
          </div>
          <div class="pitch-options">
            <div class="tier-controls" role="group" aria-label="Phase of play">
              <button type="button" data-phase="ip" aria-pressed="true">In possession</button>
              <button type="button" data-phase="op" aria-pressed="false">Out of possession</button>
            </div>
            ${pitchRatingControls()}
          </div>
          <div class="pitch-caption" id="pitchCaption"></div>
          <div id="squadPitch" class="squad-pitch" role="group" aria-label="In-possession formation with the goalkeeper at the bottom">
            ${pitchLines}<div id="formationMarkers"></div>
          </div><div id="coverageLegend" class="coverage-legend"></div>
        </section>
        <div class="squad-information">
          <section id="positionDepth" aria-label="Selected position depth"></section>
          <section class="roster-panel"><h2>Club players</h2>
            <p class="board-note">The best eligible player in the loaded save scores 99 for each tactical slot. Potential Meta on the pitch uses the same slot benchmark.</p>
            <div id="clubSquad"></div></section>
        </div>
      </div>`;
    view.querySelector('.tier-controls').onclick = event => {
      const button = event.target.closest('[data-tier]');
      if (!button) return;
      tier = Number(button.dataset.tier);
      drawMarkers();
      drawDepth();
    };
    view.querySelector('[aria-label="Phase of play"]').onclick = event => {
      const button = event.target.closest('[data-phase]');
      if (!button) return;
      phase = button.dataset.phase;
      drawMarkers();
      drawDepth();
    };
    $('#formationMarkers').onclick = event => {
      const button = event.target.closest('[data-position-slot]');
      if (!button) return;
      selected = button.dataset.positionSlot;
      markSelection();
      drawDepth();
      if (matchMedia('(max-width: 800px)').matches) {
        const offset = $('#positionDepth').getBoundingClientRect().top - $('header').getBoundingClientRect().height;
        window.scrollBy(0, offset - 8);
      }
    };
  }

  function clear(message = `Load your ${CAREER.club} career to see the squad overview.`) {
    slots = [];
    selected = null;
    $('#squadBoardLayout').hidden = true;
    $('#squadBoardStatus').textContent = message;
  }

  function render(analysis) {
    const assessments = new Map(analysis.slots.map(s=>[s.slot,s]));
    slots = analysis.shape.map(slot => {
      const [tone,reason] = coverage(slot, assessments.get(slot.slot));
      return {slot, tone, reason, minimum:analysis.minimum_familiarity};
    });
    if (!slots.length) { clear(); return; }
    if (!slots.some(s=>s.slot.slot===selected)) {
      selected = (slots.find(s=>s.tone==='danger') || slots.find(s=>s.tone==='watch') || slots[0]).slot.slot;
    }
    summary = `${squadLabel} · ${analysis.shape.filter(s=>s.choices[0]).length} starters · ${analysis.shape.filter(s=>s.choices[1]).length} backups assigned · ${analysis.game_date}`;
    $('#formationName').textContent = analysis.shape_name || 'Selected tactic';
    $('#coverageLegend').innerHTML = Object.entries(tones).map(([tone,label])=>
      `<span class="coverage-key ${tone}">${slots.filter(s=>s.tone===tone).length} ${label}</span>`).join('');
    $('#squadBoardLayout').hidden = false;
    drawMarkers();
    drawDepth();
  }

  function markSelection() {
    for (const b of $('#formationMarkers').querySelectorAll('[data-position-slot]')) b.setAttribute('aria-pressed', String(b.dataset.positionSlot===selected));
  }

  function drawMarkers() {
    document.querySelectorAll('[data-tier]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.tier)===tier)));
    document.querySelectorAll('#squadBoardLayout [data-phase]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.phase===phase)));
    const phaseName = phase==='ip'?'In possession':'Out of possession';
    $('#squadPitch').setAttribute('aria-label', phaseName + ' formation with the goalkeeper at the bottom');
    $('#squadBoardStatus').textContent = summary;
    const viewName = tier===available ? squadLabel + ' · One slot per player' : tier===combined ? combinedLabel : pitchTiers[tier];
    $('#pitchCaption').textContent = viewName + ' · ' + pitchRatingCaption();
    const host = $('#formationMarkers');
    $('#squadPitch').classList.toggle('show-available', tier===available);
    if (tier===available) {
      host.innerHTML = squadCards(STATE.pitchAnalysis, phase, Object.fromEntries(slots.map(s=>[s.slot.slot,s.tone])));
      markSelection();
      return;
    }
    if (host.firstElementChild?.classList.contains('available-slot')) host.replaceChildren();
    const positions = layout(slots.map(item=>item.slot), phase);
    const previous = new Map([...host.children].map(b=>[b.dataset.positionSlot,b]));
    for (const {slot,x,y,width} of positions) {
      const {tone} = slots.find(item=>item.slot===slot);
      const role = phase==='ip'?slot.in_poss:slot.out_poss;
      const position = pitchPosition(slot,phase);
      const rows = pitchRows(slot, tier===combined ? undefined : [tier]);
      const names = rows.map(r=>[r.name,r.ratings,r.loan?.description].filter(Boolean).join(' '));
      const label = [phaseName, position, role, viewName, pitchRatingCaption(), ...names].join(', ');
      const marker = previous.get(slot.slot) || document.createElement('button');
      previous.delete(slot.slot);
      marker.dataset.positionSlot = slot.slot;
      marker.className = 'formation-marker ' + tone;
      Object.assign(marker.style, {left:x+'%',top:y+'%',width:width+'%'});
      marker.setAttribute('aria-label',label);
      marker.title = label;
      marker.innerHTML = `<span class="marker-slot">${esc(position)} · ${esc(role)}</span>
           ${rows.map(r=>`<span class="marker-choice"><strong class="${r.loan?.className||''}">${esc(r.name)}</strong> <span class="marker-ratings">${esc(r.ratings)}</span></span>`).join('')}`;
      if (!marker.parentNode) host.append(marker);
    }
    for (const marker of previous.values()) marker.remove();
    markSelection();
  }

  function drawDepth() {
    const {slot,tone,reason,minimum} = slots.find(s=>s.slot.slot===selected);
    const filled = slot.choices.filter(Boolean);
    const familiarityRows = filled.map(p => {
      const positions = slot.phase_positions.map((pos,i) => `${i?'OOP':'IP'} ${esc(pos)} ${p.familiarity[pos]}/20`);
      const [ip,oop] = slot.phase_positions;
      const review = ip!==oop && p.familiarity[oop] < (oop==='GK'?20:minimum);
      return `<li><b>${esc(p.name)}</b><span>${positions.join(' · ')}${review?' · Review OOP assignment':''}</span></li>`;
    }).join('');
    const role = phase==='op'?slot.out_poss:slot.shadow_striker?'Shadow Striker':slot.in_poss;
    let scoringNote = `Meta uses the ${slot.phase_positions[0]} attribute profile in possession. Review familiarity separately for each assignment.`;
    if (slot.meta_role) {
      const detail = slot.choices[0] && slot.explanation?.role_breakdown;
      scoringNote = detail ? slot.choices[0].name + ' · ' + roleBreakdownText(detail)
        : `IP Meta includes a role-fit score for ${slot.meta_role}.`;
    } else if (slot.shadow_striker) {
      scoringNote = 'The SS moves from AMC to ST out of possession. AMC Meta rates the slot. When team totals tie, ST familiarity comes first, then whole-match striker Meta.';
    }
    $('#positionDepth').innerHTML = `<div class="board-heading"><h2>${esc(pitchPosition(slot,phase))} <span>· ${esc(role)}</span></h2>
      <b class="coverage-key ${tone}">${tones[tone]}</b></div>
      <p class="board-note">In possession · ${esc(slot.slot)} (${esc(slot.in_poss)})<br>Out of possession · ${esc(pitchPosition(slot,'op'))} (${esc(slot.out_poss)})</p>
      ${slot.foot_rule?`<p class="board-note">${esc(slot.foot_rule)}</p>`:''}
      ${slot.familiarity_rule?`<p class="board-note">Minimum familiarity · ${esc(slot.familiarity_rule)}</p>`:''}
      <p class="depth-reason">${esc(reason)}</p>
      <table class="depth-choices" data-no-sort><caption class="sr-only">Depth at ${esc(slot.slot)}</caption><thead><tr><th>Choice</th><th>Player</th>${STATE.pitchRatingMode==='meta'?'<th>IP Meta</th><th>Potential Meta</th>':'<th>CA</th><th>PA</th>'}</tr></thead><tbody>
      ${slot.choices.map((p,i)=>`<tr><th scope="row">${tiers[i]}${i===2?'<small>Prospect</small>':''}</th><td>${p?playerLink(p):i===2?'No qualifying prospect':'Vacant'}${p&&slot.shadow_striker?`<small>ST familiarity ${p.familiarity.ST}/20 · ST Meta ${formatMeta(p.striker_meta, 'Incomplete')}</small>`:''}</td>
      ${pitchRatingValues(p).map(value=>`<td>${value}</td>`).join('')}</tr>`).join('')}</tbody></table>
      <p class="board-note">${esc(scoringNote)}</p>
      ${filled.length ? `<details class="prospect-rule"><summary>Compare positional familiarity</summary><ul class="depth-familiarity">${familiarityRows}</ul></details>` : ''}
      <details class="prospect-rule"><summary>How third choice is picked</summary><p>A club player aged 21 or younger with at least 12 CA points to grow and higher PA than both senior choices. Projected ability ranks qualifying prospects.</p></details>
      <button type="button" class="text-button" id="compareSlotCandidates">Compare all players and eligibility</button>`;
    $('#compareSlotCandidates').onclick = () => Workspace.showCandidates(slot.slot, STATE.pitchAnalysis);
  }
  return {init, clear, render, tiers, forPitch, squadLabel, squadCards, pitchLines,
    positionSortControl, sortPositionPlayers, refreshPositionLists};
})();
