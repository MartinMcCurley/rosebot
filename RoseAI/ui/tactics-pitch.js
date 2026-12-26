const TacticsPitch = (() => {
  const instructions = 'Drag a player to a position, or select their move handle and then a position. Each move pins your selection.';
  let lastMove;

  function byFit(analysis) {
    const best = new Map();
    const pins = new Map();
    for (const group of [analysis.controls.pins, analysis.controls.backups]) {
      for (const [slot, key] of Object.entries(group || {})) pins.set(key, slot);
    }
    for (const slot of analysis.shape) {
      for (const row of analysis.candidates[slot.slot]) {
        if (!row.eligible || !Number.isFinite(row.fit) || (pins.has(row.key) && pins.get(row.key)!==slot.slot)) continue;
        const previous = best.get(row.key);
        if (!previous || row.fit > previous.row.fit || (row.fit === previous.row.fit && row.selected)) {
          best.set(row.key, {slot:slot.slot, row});
        }
      }
    }
    const club_squad = analysis.club_squad.map(p => {
      const match = best.get(p.key);
      return match ? {...p, meta_position:match.slot, meta:match.row.fit,
        pitch_potential_meta:match.row.pitch_potential_meta} : p;
    });
    return {...analysis, club_squad};
  }

  function bind(pitch, analysis, phase) {
    const status = document.getElementById('pitchMoveStatus');
    const cards = [...pitch.querySelectorAll('[data-pitch-slot]')];
    let player, sourceTier, target, dragging = false;
    const confirmed = lastMove && analysis.tactic_index === lastMove.tactic &&
      analysis.controls[lastMove.kind]?.[lastMove.slot] === lastMove.key &&
      analysis.candidates[lastMove.slot]?.find(p => p.key === lastMove.key);
    status.textContent = confirmed ? confirmed.name + ' · ' + lastMove.slot + ' ' +
      (lastMove.kind==='pins'?'starter':'backup') + ' · IP Meta ' + formatMeta(confirmed.fit) +
      ' · Potential Meta ' + formatMeta(confirmed.pitch_potential_meta) : instructions;

    function highlight(card) {
      target?.classList.remove('drop-target');
      target = card;
      target?.classList.add('drop-target');
    }

    function clear(message = instructions) {
      player = null;
      dragging = false;
      highlight(null);
      pitch.classList.remove('moving-player');
      for (const card of cards) {
        card.classList.remove('drop-blocked');
        card.querySelector('.drop-score').hidden = true;
      }
      pitch.querySelector('[aria-pressed="true"][data-pick-player]')?.setAttribute('aria-pressed','false');
      status.textContent = message;
    }

    function pick(row) {
      player = analysis.club_squad.find(p => p.key === row.dataset.pitchPlayer);
      if (!player) return;
      sourceTier = analysis.shape.some(s=>s.choices[1]?.key === player.key) ? 'backups' : 'pins';
      pitch.classList.add('moving-player');
      row.querySelector('[data-pick-player]').setAttribute('aria-pressed','true');
      for (const card of cards) {
        const score = candidate(card);
        const label = card.querySelector('.drop-score');
        label.hidden = false;
        label.textContent = card.dataset.pitchSlot + ' · Meta ' + formatMeta(score?.fit) +
          (score?.eligible ? '' : ' · Unavailable');
        label.title = score?.reasons.join(' ') || '';
        card.classList.toggle('drop-blocked', !score?.eligible);
      }
      status.textContent = 'Choose a position for ' + player.name + '. Each position shows their IP Meta. Press Escape to cancel.';
    }

    function candidate(card) {
      return analysis.candidates[card.dataset.pitchSlot]?.find(p => p.key === player.key);
    }

    function move(card, tier) {
      const slot = card.dataset.pitchSlot;
      const score = candidate(card);
      if (!score?.eligible) {
        clear(player.name + ' at ' + slot + ': ' + (score?.reasons.join(' ') || 'No rating available.'));
        return;
      }
      const key = player.key;
      const kind = tier || sourceTier;
      lastMove = {key, kind, slot, tactic:analysis.tactic_index};
      clear('Pinning ' + player.name + ' at ' + slot + ' as ' + (kind==='pins'?'starter':'backup') +
        ' · IP Meta ' + formatMeta(score.fit) + ' · Potential Meta ' + formatMeta(score.pitch_potential_meta));
      Workspace.setPin(slot, kind, key);
    }

    pitch.ondragstart = event => {
      const row = event.target.closest('[data-pitch-player]');
      if (!row) return;
      clear();
      pick(row);
      if (!player) return;
      dragging = true;
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', player.key);
    };
    pitch.ondragover = event => {
      const card = event.target.closest('[data-pitch-slot]');
      if (!dragging || !card) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = candidate(card)?.eligible ? 'move' : 'none';
      highlight(card);
    };
    pitch.ondrop = event => {
      const card = event.target.closest('[data-pitch-slot]');
      if (!dragging || !card) return;
      event.preventDefault();
      move(card, event.target.closest('[data-pitch-tier]')?.dataset.pitchTier);
    };
    pitch.ondragend = () => { if (dragging) clear(); };
    pitch.onkeydown = event => {
      if (event.key === 'Escape' && player) {
        pitch.querySelector('[data-pick-player][aria-pressed="true"]')?.focus();
        clear();
      }
    };
    pitch.onclick = event => {
      const handle = event.target.closest('[data-pick-player]');
      if (handle) {
        const cancel = player?.key === handle.dataset.pickPlayer;
        clear();
        if (!cancel) pick(handle.closest('[data-pitch-player]'));
        return;
      }
      const heading = event.target.closest('[data-position-slot]');
      if (heading && !player) Workspace.showCandidates(heading.dataset.positionSlot, analysis, phase);
      else if (player && !event.target.closest('[data-sort-metric]')) {
        const card = event.target.closest('[data-pitch-slot]');
        if (card) move(card, event.target.closest('[data-pitch-tier]')?.dataset.pitchTier);
      }
    };
    pitch.classList.remove('moving-player');
  }
  return {bind, byFit};
})();
