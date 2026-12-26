const RolePlayer = (() => {
  function initialSlot(slots, preferredSlot) {
    const requested = slots.find(slot => slot.slot === preferredSlot);
    if (requested) return requested;
    const eligible = slots.filter(slot => slot.eligible && Number.isFinite(slot.fit));
    if (eligible.length) return eligible.reduce((a, b) => b.fit > a.fit ? b : a);
    // A player can be unfamiliar everywhere in the tactic. Start with the
    // most familiar IP position, then allow any role to be inspected.
    return slots.reduce((a, b) => b.phases[0].familiarity > a.phases[0].familiarity ? b : a);
  }

  function comparison(player, slot, club) {
    const report = player.role_performance;
    const alone = {role_performance: report};
    if (!report?.available || !club?.role_performance?.available ||
        player.snapshot == null || club.snapshot_stamp == null ||
        String(player.snapshot) !== String(club.snapshot_stamp) ||
        (player.team && player.team !== club.team) ||
        (player.tactic != null && String(player.tactic) !== String(club.tactic_index)) ||
        report.game_date !== club.role_performance.game_date) return alone;
    const peerSlot = club.shape.find(s => s.slot === slot.slot);
    if (!peerSlot || peerSlot.in_poss !== slot.phases[0].role ||
        peerSlot.out_poss !== slot.phases[1].role ||
        peerSlot.phase_positions.some((pos, i) => pos !== slot.phases[i].position)) return alone;
    // A contemporaneous but empty read for this player takes precedence
    // over an earlier club row with minutes.
    const players = {...club.role_performance.players, ...report.players};
    if (!report.players[player.key]) delete players[player.key];
    return {...club, role_performance: {...report, players}};
  }

  function projectedAttributes(player, info) {
    if (!info) return '';
    const projection=player.role_projections?.[info.role];
    if (!projection) return '';
    const groups=RoleProfiles.weightedGroups(info);
    const rows=groups.map(group=>group.attributes.map(key=>{
      const current=Math.max(5,player.raw[key])/5;
      return `<tr><th scope="row">${escapeText(key.replace(/([a-z])([A-Z])/g,'$1 $2'))}</th>
        <td>${Number(info.weights[key].toFixed(3))}</td><td>${current.toFixed(1)}</td><td>${projection[key].toFixed(1)}</td></tr>`;
    }).join('')).join('');
    return `<details class="role-projection"><summary>Projected role attributes</summary><table data-no-sort>
      <caption>Ability-growth estimate · ${escapeText(player.captured||'Date unavailable')} · /20</caption>
      <thead><tr><th scope="col">Attribute</th><th scope="col">Weight</th><th scope="col">Current</th><th scope="col">Projected</th></tr></thead>
      <tbody>${rows}</tbody></table></details>`;
  }

  function render(host, player, club, preferredSlot) {
    const slots = (player.slot_explanations || []).filter(s => s.phases?.length === 2);
    if (!slots.length) {
      host.textContent = 'Select a club tactic to inspect this player’s role performance.';
      return;
    }
    let slot = initialSlot(slots, preferredSlot);
    host.innerHTML = `<div class="desk-toolbar">
      <label class="desk-field">Tactical slot <select data-player-role-slot>
        ${slots.map((s, i) => `<option value="${i}"${s === slot ? ' selected' : ''}>${escapeText(RoleProfiles.slotLabel(s.slot, s.phases[0].role))} / ${escapeText(s.phases[1].role)}</option>`).join('')}
      </select></label>
      <label class="desk-field">Phase <select data-player-role-phase><option value="ip">In possession</option><option value="op">Out of possession</option></select></label>
      <button class="btn ghost" type="button" data-player-role-replace>Find role replacements</button>
      </div><p data-player-role-eligibility class="board-note"></p><div data-player-role-panel></div>`;
    const slotSelect = host.querySelector('[data-player-role-slot]');
    const phase = host.querySelector('[data-player-role-phase]');
    const body = host.querySelector('[data-player-role-panel]');
    const eligibility = host.querySelector('[data-player-role-eligibility]');
    const replace = host.querySelector('[data-player-role-replace]');
    const trackClub = /^celt/i.test(player.club || '') ? 'celtic' : 'rangers';
    const history = typeof CAREER !== 'undefined' && CAREER.id === 'rangers' && player.key
      ? DevelopmentHistory.mount(host,{key:player.key,club:trackClub,through:player.captured,role:slot.role_breakdown?.role,
          weightSource:slot.role_breakdown?.weight_source})
      : null;
    replace.onclick = () => Scouting.forReplacement(player, slot.slot);
    const levels = Object.fromEntries(Object.entries(player.attributes).filter(([key]) =>
      player.raw[key] > 0 && player.raw[key] <= 100));
    function redraw() {
      slot = slots[Number(slotSelect.value)];
      history?.(slot.role_breakdown?.role,slot.role_breakdown?.weight_source);
      const [ip, oop] = slot.phases;
      const active = phase.value === 'op' ? oop : ip;
      replace.disabled = !slot.eligible || slot.score_basis !== 'role';
      const basis = slot.score_basis === 'position' ? ip.position + ' position model' : ip.role + ' in possession';
      const tile=host.closest?.('#panel')?.querySelector('[data-profile-rating]');
      if (tile && slot.score_basis==='role') {
        tile.querySelector('.k').textContent=RoleProfiles.slotLabel(slot.slot,ip.role);
        tile.querySelector('.v').textContent=slot.eligible ? formatMeta(slot.fit,'—') : '—';
        tile.querySelector('.s').textContent=slot.eligible ? 'Role Meta · potential '+formatMeta(slot.pitch_potential_meta,'—') : 'Ineligible for this slot';
      } else if(tile) {
        tile.querySelector('.k').textContent='Potential position Meta';
        tile.querySelector('.v').textContent=formatMeta(player.potential_meta?.[player.research?.position],'—');
        tile.querySelector('.s').textContent=player.research?.position ? player.research.position+' · current Meta '+formatMeta(player.research.score,'—') : 'No eligible position';
      }
      const rating = slot.eligible
        ? `Role Meta ${formatMeta(slot.fit, 'incomplete')} · Potential role Meta ${formatMeta(slot.pitch_potential_meta, 'unavailable')} (${basis}).`
        : 'Ineligible for this slot.';
      eligibility.textContent = rating + ' ' +
        `${active.role} · ${active.position} familiarity ${active.familiarity}/20. ` +
        (slot.eligible ? 'Eligible for this slot.' : (slot.reasons || []).join(' '));
      const shape = {slot: slot.slot, explanation: slot, in_poss: ip.role, out_poss: oop.role,
        phase_positions: [ip.position, oop.position], choices: [{key: player.key,
          name: player.name, attribute_levels: levels}]};
      body.innerHTML = RolePerformance.panel(shape, phase.value, comparison(player, slot, club))
        + (phase.value==='ip' ? projectedAttributes(player, slot.role_breakdown) : '');
      RolePerformance.bind(body, redraw);
    }
    phase.onchange = slotSelect.onchange = redraw;
    redraw();
  }
  return {render, initialSlot, comparison};
})();

if (typeof module !== 'undefined') module.exports = RolePlayer;
