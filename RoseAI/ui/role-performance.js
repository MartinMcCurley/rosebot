// The role selects measures. FM's minutes and events cover the player's whole sample.
const RolePerformance = (() => {
  const esc = escapeText;
  let minimumMinutes = 450;
  const attributeLabel = name => name.replace(/([a-z])([A-Z])/g, '$1 $2');

  function profileFor(slot, phase) {
    const defending = phase === 'op';
    return RoleProfiles.forRole(defending ? slot.out_poss : slot.in_poss,
      slot.phase_positions[defending ? 1 : 0], phase);
  }

  function value(number, digits = 0) {
    return Number.isFinite(number) ? number.toLocaleString('en-GB', {
      minimumFractionDigits: digits, maximumFractionDigits: digits
    }) : '—';
  }

  function metricValue(sample, key) {
    return value(sample?.metrics?.[key], key.endsWith('_pct') ? 1 : 2);
  }

  function sourceNote(report) {
    if (!report?.available) return report?.message || 'Match statistics unavailable.';
    return `${report.scope} · ${report.game_date}. All roles.`;
  }

  function panel(slot, phase, analysis) {
    const profile = profileFor(slot, phase);
    const report = analysis.role_performance;
    const players = slot.choices.filter(Boolean);
    const sample = p => report?.players?.[p.key];
    const candidates = analysis.candidates?.[slot.slot];
    const peers = report?.available && candidates?.length
      ? RoleComparison.summarize(candidates, report.players, profile.metrics, minimumMinutes) : null;
    const row = (label, cell, comparison = '') => `<tr><th scope="row">${esc(label)}</th>${players.map(p => `<td>${cell(p)}</td>`).join('')}${peers ? `<td>${comparison}</td>` : ''}</tr>`;
    const measures = profile.metrics.map(key => {
      const stat = peers?.byMetric[key];
      const comparison = stat ? `${value(stat.median, key.endsWith('_pct') ? 1 : 2)} <small>(${stat.count})</small>` : '';
      return row(RoleProfiles.labels[key], p => {
        const percentile=RoleComparison.percentile(peers,sample(p),key);
        return metricValue(sample(p),key)+(percentile==null?'':` <small title="Squad percentile · ${stat.count} eligible players">P${percentile}</small>`);
      }, comparison);
    }).join('');
    const roleFit = phase === 'ip' && (slot.explanation || candidates?.[0])?.role_breakdown;
    const groups = roleFit ? RoleProfiles.weightedGroups(roleFit)
      : [{label:'Attributes to review', attributes:profile.attributes}];
    const attributeTables = groups.map(group => `<tbody><tr><th colspan="${players.length+1+(peers?1:0)}">${esc(group.label)} /20</th></tr>${
      group.attributes.map(name => row(attributeLabel(name), p => value(p.attribute_levels?.[name]))).join('')
    }</tbody>`).join('');
    return `<section class="role-performance"><h3>Role performance</h3>
      ${peers && players.length ? `<div class="desk-toolbar"><label class="desk-field">Minimum minutes for squad comparison
        <select data-role-minimum>${[0,450,900].map(n => `<option value="${n}"${n===minimumMinutes?' selected':''}>${n || 'Any playing time'}</option>`).join('')}</select></label></div>` : ''}
      ${players.length ? `<div class="role-table-scroll"><table data-no-sort aria-label="Assigned players’ role performance">
        <thead><tr><th scope="col">Measure</th>${players.map(p => `<th scope="col">${esc(p.name)}</th>`).join('')}${peers ? '<th scope="col">Squad median (n)</th>' : ''}</tr></thead>
        <tbody>${row('Minutes played', p => value(sample(p)?.minutes))}${measures}</tbody>
        ${attributeTables}
        </table></div>` : `<p>${profile.metrics.map(k => esc(RoleProfiles.labels[k])).join(' · ')}</p>${
          roleFit ? groups.map(group => `<p><b>${esc(group.label)}</b> · ${group.attributes.map(name => esc(attributeLabel(name))).join(', ')}</p>`).join('') : ''
        }`}
      <p class="board-note">${esc(sourceNote(report))}</p>
      </section>`;
  }

  function candidates(slot, phase, analysis) {
    const profile = profileFor(slot, phase);
    const report = analysis.role_performance;
    const eligible = analysis.candidates[slot.slot].filter(p => p.eligible);
    if (!eligible.length || !report?.available) return '';
    const peers=RoleComparison.summarize(eligible,report.players,profile.metrics,minimumMinutes);
    const rows = eligible.map(p => {
      const sample = report.players[p.key];
      return `<tr><td>${playerLink(p, false, {slot:slot.slot})}</td><td data-sort-value="${sample?.minutes ?? ''}">${value(sample?.minutes)}</td>
        ${profile.metrics.map(key => {
          const percentile=RoleComparison.percentile(peers,sample,key);
          return `<td data-sort-value="${sample?.metrics?.[key] ?? ''}">${metricValue(sample,key)}</td><td data-sort-value="${percentile??''}">${percentile==null?'—':'P'+percentile}</td>`;
        }).join('')}</tr>`;
    });
    return `<details class="role-performance"><summary>Compare eligible players’ match output</summary>
      <p>${esc(phase === 'op' ? slot.out_poss : slot.in_poss)}</p>
      <div class="table-scroll"><table data-column-title="Match output columns" data-column-view="role-output-${esc(phase)}-${esc(phase === 'op' ? slot.out_poss : slot.in_poss)}"><thead><tr><th data-column-key="player" data-column-required>Player</th><th data-column-key="minutes">Minutes</th>
      ${profile.metrics.map(key => `<th data-column-key="${esc(key)}">${esc(RoleProfiles.labels[key])}</th><th data-column-key="${esc(key)}-percentile" data-column-optional>${esc(RoleProfiles.labels[key])} · squad percentile</th>`).join('')}</tr></thead>
      <tbody>${rows.join('')}</tbody></table></div><p class="board-note">${esc(sourceNote(report))}</p></details>`;
  }

  function bind(container, redraw) {
    const control = container.querySelector('[data-role-minimum]');
    if (control) control.onchange = () => {
      minimumMinutes = Number(control.value);
      redraw();
      container.querySelector('[data-role-minimum]')?.focus();
    };
  }

  return {panel, candidates, bind};
})();
