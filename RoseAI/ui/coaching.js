/* Local planning choices are scoped to Martin's Rangers career. */
const Coaching = (() => {
  const esc = escapeText;
  const storageKey = 'rosebot.coaching.FM27.1570.NoMartyNoParty.v1';
  let pane = 'plan', report, request = 0, selected = 'sp', choices = {};
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (saved && typeof saved === 'object' && !Array.isArray(saved)) choices = saved;
  } catch { /* A fresh profile starts with the recorded first-team pool. */ }

  const score = value => Number.isInteger(value) ? String(value) : value.toFixed(1);
  const range = rating => rating.low === rating.high ? score(rating.low) : score(rating.low) + '–' + score(rating.high);
  function stars(value) {
    return `<span class="coach-stars" aria-hidden="true"><span style="width:${value * 20}%">★★★★★</span>★★★★★</span><span class="coach-number">${score(value)}</span>`;
  }
  function delta(rating, current) {
    if (rating.low === current && rating.high === current) return 'No change';
    const signed = n => n > 0 ? '+' + score(n) : score(n);
    return rating.low === rating.high ? signed(rating.low-current) :
      signed(rating.low-current) + ' to ' + signed(rating.high-current);
  }

  function init(container) {
    container.innerHTML = `<nav aria-label="Staff views" class="coach-tabs">
      <button class="btn ghost on" data-staff-pane="plan" aria-pressed="true">Coaching assignments</button>
      <button class="btn ghost" data-staff-pane="directory" aria-pressed="false">Staff directory</button>
      </nav><section id="coachDesk" class="coach-desk">
      <div class="coach-title"><div><h2 id="coachTitle">First-team coaching assignments</h2>
      <p id="coachDates" class="muted"></p></div><button class="btn ghost" id="coachReload">Reload staff</button></div>
      <p id="coachStatus" role="status"></p><div id="coachReport" hidden>
      <details id="coachPool"><summary>Coaching pool</summary><p>Choose the coaches available for first-team training. First-team coaches are included by default in the live plan.</p><div id="coachMembers"></div></details>
      <h3>Suggested leads</h3>
      <div class="coach-scroll" tabindex="0" role="region" aria-label="Suggested coaching leads"><table class="coach-leads" data-column-view="coaching-leads" data-column-title="Suggested lead columns">
      <thead><tr><th data-column-key="area" data-column-required>Training area</th><th data-column-key="recorded">Historical stars</th><th data-column-key="lead">Suggested lead</th><th data-column-key="projected">Projected solo stars</th><th data-column-key="change">Vs. historical stars</th></tr></thead>
      <tbody id="coachLeads"></tbody></table></div>
      <div id="coachComparison" class="coach-comparison"></div>
      <details id="coachMatrix"><summary>Historical assignments and workload</summary><div class="coach-scroll" tabindex="0" role="region" aria-label="Recorded assignment matrix" id="coachRecorded"></div></details>
      </div></section><section id="staffDirectory" hidden></section>`;
    Staff.init($('#staffDirectory'));
    container.querySelectorAll('[data-staff-pane]').forEach(button => {
      button.onclick = () => {
        pane = button.dataset.staffPane;
        container.querySelectorAll('[data-staff-pane]').forEach(b => {
          b.classList.toggle('on', b === button);
          b.setAttribute('aria-pressed', String(b === button));
        });
        $('#coachDesk').hidden = pane !== 'plan';
        $('#staffDirectory').hidden = pane !== 'directory';
        load();
      };
    });
    $('#coachReload').onclick = async event => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        if (report && !report.live) {
          $('#coachStatus').textContent = 'Reading Football Manager…';
          await attach('/api/refresh');
        }
        await load();
      } finally { button.disabled = false; }
    };
    $('#coachComparison').onclick = event => {
      if (!event.target.closest('[data-find-coach]')) return;
      const area = report.categories.find(a=>a.key===selected);
      if (!area?.staff_search) return;
      Staff.prepareAssignment(area);
      container.querySelector('[data-staff-pane="directory"]').click();
    };
    $('#coachLeads').onclick = event => {
      const button = event.target.closest('[data-area]');
      if (button) { selected = button.dataset.area; showSelection(); }
    };
    $('#coachMembers').onchange = event => {
      const check = event.target.closest('[data-member]');
      if (!check) return;
      choices[check.dataset.member] = check.checked;
      try { localStorage.setItem(storageKey, JSON.stringify(choices)); } catch { /* Still usable this session. */ }
      load(check.dataset.member);
    };
  }

  async function load(focusId) {
    if (pane === 'directory') return Staff.load();
    const token = ++request, params = new URLSearchParams();
    Object.entries(choices).forEach(([id, included]) => {
      if (typeof included === 'boolean') params.append(included ? 'include' : 'exclude', id);
    });
    $('#coachStatus').textContent = 'Loading coaching assignments…';
    try {
      const response = await fetch('/api/staff/coaching?' + params);
      const data = await response.json();
      if (token !== request) return;
      if (!response.ok) throw Error(data.error || 'Coaching assignments could not be loaded.');
      report = data;
      render();
      if (typeof focusId === 'string') {
        Array.from($('#coachMembers').querySelectorAll('input')).find(b => b.dataset.member === focusId)?.focus({preventScroll:true});
      }
    } catch (error) {
      if (token !== request) return;
      $('#coachReport').hidden = true;
      $('#coachDates').textContent = '';
      $('#coachStatus').textContent = error.message;
    }
  }

  function render() {
    const {coaches, categories} = report;
    const included = coaches.filter(c => c.included);
    $('#coachTitle').textContent = report.live ? 'First-team coaching assignments' : 'Archived coaching plan';
    $('#coachReload').textContent = report.live ? 'Reload staff' : 'Load current staff from FM';
    $('#coachDates').textContent = `Rangers · ${report.source} · ${report.source_date} · Historical stars recorded ${report.date}`;
    $('#coachStatus').textContent = `${included.length} of ${coaches.length} coaches in plan` +
      (report.live ? '' : ' · Read the game to load current Rangers staff.');
    $('#coachMatrix summary').textContent = 'Historical assignments and workload · ' + report.date;
    $('#coachLeads').innerHTML = categories.map(area => {
      const coach = coaches.find(c => c.id === area.lead), rating = coach?.ratings[area.key];
      const missingGrade = area.key === 'gk' && included.some(c=>c.job === 'Goalkeeping coach');
      return `<tr data-lead-row="${area.key}"><th scope="row"><button class="text-button" data-area="${area.key}">${esc(area.name)}</button></th>
        <td class="numeric" data-sort-value="${area.current}">${stars(area.current)}</td><td>${coach ? esc(coach.name) : missingGrade ? 'Goalkeeping rating unavailable' : 'No dedicated lead'}${coach && coach.squad !== 'First team' ? ' <small>' + esc(coach.squad) + '</small>' : ''}</td>
        <td class="numeric" data-sort-value="${rating?.low ?? ''}">${rating ? range(rating) : '—'}</td><td data-sort-value="${rating ? rating.low-area.current : ''}" class="numeric ${rating?.low > area.current ? 'coach-gain' : ''}">${rating ? delta(rating,area.current) : '—'}</td></tr>`;
    }).join('');
    const recorded = report.recorded_coaches;
    $('#coachRecorded').innerHTML = `<table class="coach-matrix" data-column-view="coaching-assignments"><caption>Rangers · ${esc(report.date)} · Recorded stars</caption>
      <thead><tr><th data-column-key="coach" data-column-required>Coach</th>${categories.map(a => `<th data-column-key="${esc(a.key)}">${esc(a.name)}</th>`).join('')}</tr></thead>
      <tbody>${recorded.map(c => `<tr><th scope="row">${esc(c.name)}<small>${esc(c.squad)} · ${esc(c.job)}</small></th>
        ${categories.map(a => `<td data-sort-value="${c.assigned[a.key] ?? ''}">${c.assigned[a.key] != null ? stars(c.assigned[a.key]) : '—'}</td>`).join('')}</tr>`).join('')}</tbody>
      <tfoot><tr><th>Lead coach rating</th>${categories.map(a => `<td>${stars(a.current)}</td>`).join('')}</tr>
      <tr><th>Coach workload</th>${categories.map(a => `<td>${esc(a.workload)}</td>`).join('')}</tr></tfoot></table>`;
    $('#coachMembers').innerHTML = coaches.map(c => `<label><input type="checkbox" data-member="${esc(c.id)}" ${c.included ? 'checked' : ''}>
      <span>${esc(c.name)}<small>${esc(c.squad)} · ${esc(c.job)}</small></span></label>`).join('');
    showSelection();
    $('#coachReport').hidden = false;
  }

  function showSelection() {
    const area = report.categories.find(a => a.key === selected);
    $('#coachLeads').querySelectorAll('[data-area]').forEach(b => {
      const active = b.dataset.area === selected;
      b.setAttribute('aria-pressed', String(active));
      b.closest('tr').classList.toggle('coach-selected', active);
    });
    const candidates = report.coaches.filter(c => c.included && c.ratings[selected])
      .sort((a,b) => b.ratings[selected].low-a.ratings[selected].low || b.ratings[selected].high-a.ratings[selected].high || a.name.localeCompare(b.name));
    const staff = report.coaches.filter(c => c.assigned[selected] != null);
    const lead = report.coaches.find(c => c.id === area.lead);
    const release = lead ? report.categories.filter(a => a.key !== selected && lead.assigned[a.key] != null) : [];
    $('#coachComparison').innerHTML = `<h3>${esc(area.name)}</h3>
      ${area.staff_search ? '<button type="button" class="btn ghost" data-find-coach>Find staff for this area</button>' :
        '<span class="muted">The staff directory has no recorded '+esc(area.name)+' attribute.</span>'}
      ${lead ? `<p>Give <b>${esc(lead.name)}</b> this area alone.${release.length ? ' Remove ' + release.map(a => esc(a.name)).join(' and ') + ' from this coach’s recorded duties.' : ''}</p>` : '<p>No projected lead. Check eligibility and missing coaching attributes in FM.</p>'}
      ${staff.length ? `<p><b>Recorded ${esc(report.date)}</b> · ${staff.map(c => esc(c.name) + ' (' + score(c.assigned[selected]) + ')').join(', ')} · ${esc(area.workload)} workload</p>` : ''}
      ${report.live && selected === 'gk' ? `<p><b>First-team goalkeeping coaches</b> · ${esc(report.coaches.filter(c=>c.job === 'Goalkeeping coach' && c.squad === 'First team').map(c=>c.name).join(', ') || 'None listed')}.</p>` : ''}
      <p><b>Attribute weights</b> · ${Object.entries(area.weights).map(([key,value]) => esc(key) + ' ×' + value).join(' · ')}</p>
      <details><summary>Compare eligible coaches (${candidates.length})</summary><div class="coach-scroll" tabindex="0" role="region" aria-label="Eligible coaches">
      <table data-column-view="coaching-candidates-${esc(area.key)}" data-column-title="${esc(area.name)} coach columns"><thead><tr><th data-column-key="coach" data-column-required>Coach</th><th data-column-key="stars">Solo stars</th><th data-column-key="evidence">Evidence</th>${Object.keys(area.weights).map(k => `<th data-column-key="${esc(k)}">${esc(k)}</th>`).join('')}</tr></thead>
      <tbody>${candidates.map(c => `<tr><th scope="row">${esc(c.name)}<small>${esc(c.squad)} · ${esc(c.job)}</small></th><td data-sort-value="${c.ratings[selected].low}">${range(c.ratings[selected])}</td>
      <td>${c.ratings[selected].observed ? 'Recorded solo' : 'Attribute estimate'}</td>${Object.keys(area.weights).map(k => `<td>${esc(c.attributes[k] ?? 'Unknown')}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  }
  return {init, load};
})();
