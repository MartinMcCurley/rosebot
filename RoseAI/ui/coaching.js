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
      <div class="coach-title"><div><h2>First-team coaching assignments</h2>
      <p id="coachDates" class="muted"></p></div><button class="btn ghost" id="coachReload">Reload staff</button></div>
      <p id="coachStatus" role="status"></p><div id="coachReport" hidden>
      <h3>Suggested leads</h3><p>Give each lead one training area. Keep supporting coaches where needed and check workload in FM.</p>
      <div class="coach-scroll" tabindex="0" role="region" aria-label="Suggested coaching leads"><table class="coach-leads">
      <thead><tr><th>Training area</th><th>Recorded stars</th><th>Suggested lead</th><th>Projected solo stars</th><th>Change</th></tr></thead>
      <tbody id="coachLeads"></tbody></table></div>
      <div id="coachComparison" class="coach-comparison"></div>
      <details id="coachMatrix"><summary>Recorded assignments and workload</summary><div class="coach-scroll" tabindex="0" role="region" aria-label="Recorded assignment matrix" id="coachRecorded"></div></details>
      <details id="coachPool"><summary>Coaching pool</summary><p>Include coaches eligible for first-team training in FM. Eligible U21 coaches can lead the same areas as senior coaches.</p><div id="coachMembers"></div></details>
      <details><summary>How stars are estimated</summary><p>FM Calc’s FM27 model uses the category weights shown above. Every 30 weighted points adds half a star, starting at half a star and capped at five. For example, 180 points gives 3½ stars and 270 gives five.</p>
      <p>FM’s attribute descriptions cover ranges. Solo estimates use both ends of each range. Missing Authority or Tactical Knowledge spans 1–20. A coach already working in just one area uses the recorded solo rating when it is the most recent evidence. An earlier staff export fills missing attributes. A newer export takes precedence for the attributes it supplies.</p>
      <p>The plan covers as many categories as possible with different leads, minimises estimated losses against the recorded stars, then maximises the lower end of estimated stars. FM calculates the final stars and workload after you assign the coaches.</p><a href="https://fmcalc.com/" target="_blank" rel="noopener noreferrer">FM27 Coach Calculator</a></details>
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
    $('#coachReload').onclick = load;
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
    $('#coachDates').textContent = `Rangers · FM assignments recorded ${report.date}` +
      (report.source_date ? ' · Staff export ' + report.source_date : ' · Staff export unavailable') +
      (report.live_date ? ' · Game date ' + report.live_date : '');
    $('#coachStatus').textContent = `${included.length} coaches in plan · ${included.filter(c => c.squad === 'U21').length} confirmed U21`;
    $('#coachLeads').innerHTML = categories.map(area => {
      const coach = coaches.find(c => c.id === area.lead), rating = coach?.ratings[area.key];
      return `<tr data-lead-row="${area.key}"><th scope="row"><button class="text-button" data-area="${area.key}">${esc(area.name)}</button></th>
        <td>${stars(area.current)}</td><td>${coach ? esc(coach.name) : 'No dedicated lead'}${coach?.squad === 'U21' ? ' <small>U21</small>' : ''}</td>
        <td>${rating ? range(rating) : '—'}</td><td class="${rating?.low > area.current ? 'coach-gain' : ''}">${rating ? delta(rating,area.current) : '—'}</td></tr>`;
    }).join('');
    const recorded = coaches.filter(c => c.captured);
    $('#coachRecorded').innerHTML = `<table class="coach-matrix"><caption>Rangers · ${esc(report.date)} · Stars shown for each assigned coach</caption>
      <thead><tr><th>Coach</th>${categories.map(a => `<th>${esc(a.name)}</th>`).join('')}</tr></thead>
      <tbody>${recorded.map(c => `<tr><th scope="row">${esc(c.name)}<small>${esc(c.squad)} · ${esc(c.job)}</small></th>
        ${categories.map(a => `<td>${c.assigned[a.key] != null ? stars(c.assigned[a.key]) : '—'}</td>`).join('')}</tr>`).join('')}</tbody>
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
      ${lead ? `<p>Give <b>${esc(lead.name)}</b> this area alone.${release.length ? ' Remove ' + release.map(a => esc(a.name)).join(' and ') + ' from this coach’s recorded duties.' : ''}</p>` : '<p>Add an eligible coach to the pool to cover this area with a dedicated lead.</p>'}
      <p><b>Recorded</b> · ${staff.map(c => esc(c.name) + ' (' + score(c.assigned[selected]) + ')').join(', ')} · ${esc(area.workload)} workload</p>
      <p><b>Attribute weights</b> · ${Object.entries(area.weights).map(([key,value]) => esc(key) + ' ×' + value).join(' · ')}</p>
      <details><summary>Compare eligible coaches (${candidates.length})</summary><div class="coach-scroll" tabindex="0" role="region" aria-label="Eligible coaches">
      <table><thead><tr><th>Coach</th><th>Solo stars</th><th>Evidence</th>${Object.keys(area.weights).map(k => `<th>${esc(k)}</th>`).join('')}</tr></thead>
      <tbody>${candidates.map(c => `<tr><th>${esc(c.name)}${c.squad === 'U21' ? ' · U21' : ''}</th><td>${range(c.ratings[selected])}</td>
      <td>${c.ratings[selected].observed ? 'Recorded solo' : 'Attribute estimate'}</td>${Object.keys(area.weights).map(k => `<td>${esc(c.attributes[k] ?? 'Unknown')}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  }
  return {init, load};
})();
