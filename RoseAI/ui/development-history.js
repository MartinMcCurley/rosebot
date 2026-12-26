const DevelopmentHistory = (() => {
  const positionRoles = {GK:'BGK',DC:'BCB',DR:'AWB',DL:'AWB',WBR:'AWB',WBL:'AWB',
    DM:'DM',MC:'DLP',AMC:'FR',ST:'DLF'};
  const number = n => Number.isFinite(n) ? n.toFixed(2) : '—';

  function mount(host, {key,club,through,role,position,weightSource}) {
    const details = document.createElement('details');
    details.innerHTML = '<summary>Role score history</summary><label class="desk-field">Historical role <select disabled></select></label><div data-history-body aria-live="polite"></div>';
    details.firstElementChild.textContent = (club === 'celtic' ? 'Celtic' : 'Rangers')+' role score history';
    host.append(details);
    const select = details.querySelector('select'), body = details.lastElementChild;
    let data, loading = false, request = 0;
    let currentRole = role || positionRoles[position] || 'DLF';
    function draw() {
      if (!data) return;
      if (!data.observations.length) {
        body.textContent = 'No dated club observations for this player.';
        return;
      }
      let previous = null;
      const rows = data.observations.map(point => {
        const score = point.scores[currentRole];
        const difference = Number.isFinite(score) && Number.isFinite(previous) ? score - previous : null;
        previous = score;
        return '<tr><td>'+escapeText(point.date)+'</td><td>'+number(score)+'</td><td>'+
          (difference > 0 ? '+' : '')+number(difference)+'</td></tr>';
      }).join('');
      body.innerHTML = '<div class="table-scroll"><table data-no-sort><thead><tr><th>Game date</th><th>'+
        escapeText(RoleProfiles.roleName(currentRole))+' score /100</th><th>Change since previous date</th></tr></thead><tbody>'+
        rows+'</tbody></table></div>';
    }
    select.onchange = () => { currentRole = select.value; draw(); };
    async function load() {
      if (!details.open || data || loading) return;
      const token = ++request;
      loading = true;
      body.textContent = 'Loading role history…';
      try {
        const params = new URLSearchParams({key,club});
        if (weightSource) params.set('weight_source',weightSource);
        if (through) params.set('through', through);
        const response = await fetch('/api/sessions/role-history?'+params);
        const result = await response.json();
        if (token !== request) return;
        if (!response.ok) throw Error(result.error || 'Could not read role history.');
        data = result;
        select.replaceChildren(...data.roles.map(code => new Option(RoleProfiles.roleName(code),code)));
        if (!data.roles.includes(currentRole) && !select.parentElement.hidden) currentRole = data.roles[0];
        select.value = currentRole;
        select.disabled = !data.observations.length;
        draw();
      } catch (error) { if (token === request) body.textContent = error.message; }
      finally { if (token === request) loading = false; }
    }
    details.ontoggle = load;
    function setRole(code, source) {
      if (source !== weightSource) {
        weightSource = source;
        ++request;
        data = null;
        loading = false;
        select.replaceChildren();
        select.disabled = true;
        body.replaceChildren();
      }
      currentRole = code || currentRole;
      if (data && !code && !data.roles.includes(currentRole)) currentRole = data.roles[0];
      select.parentElement.hidden = Boolean(code);
      select.value = currentRole;
      draw();
      load();
    }
    setRole(role,weightSource);
    return setRole;
  }
  return {mount};
})();
