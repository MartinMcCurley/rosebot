/* The ordinary search filters also apply to every result from these groups. */
const ScoutConditions = (() => {
  const fields = {age:['Age',120],ca:['CA',200],pa:['PA',200],headroom:['PA − CA',200],
    value:['Value (£)',1e12],wage:['Weekly wage (£)',1e9],height_cm:['Height (cm)',65534],
    reputation_current:['Current reputation',10000],reputation_home:['Home reputation',10000],reputation_world:['World reputation',10000]};
  const roleNames = {W:'Winger',P:'Poacher',DLF:'Deep-Lying Forward',FR:'Free Role',DM:'Defensive Midfielder',
    DLP:'Deep-Lying Playmaker',AWB:'Advanced Wing-Back',BCB:'Ball-Playing Defender',BGK:'Ball-Playing Goalkeeper'};
  const maxGroups = 8, maxRules = 48;
  const human = value => value.replace(/([a-z])([A-Z])/g,'$1 $2');

  function mount(host, attributes, roleKeys) {
    host.innerHTML = `<label data-combine>Match groups<select aria-label="Combine filter groups"><option value="all">All groups</option><option value="any">Any group</option></select></label>
      <div data-groups></div><button class="btn ghost" type="button" data-add-group>Add group</button>
      <div class="action-row" data-presets><label>Role template<select data-template></select></label>
      <label>Minimum attribute<select data-threshold></select></label>
      <button class="btn ghost" type="button" data-template-add>Add key attributes</button></div>`;
    const groups = host.querySelector('[data-groups]');
    const combine = host.querySelector('[data-combine]');
    const outerMode = combine.querySelector('select');
    const addGroupButton = host.querySelector('[data-add-group]');
    const templateButton = host.querySelector('[data-template-add]');
    const template = host.querySelector('[data-template]');
    const threshold = host.querySelector('[data-threshold]');
    for (let level = 1; level <= 20; level++) threshold.append(new Option(String(level),String(level)));
    threshold.value = '14';
    let templateOptions = '';

    function controls() {
      const count = groups.querySelectorAll('[data-rule]').length;
      combine.hidden = groups.children.length < 2;
      addGroupButton.disabled = groups.children.length >= maxGroups || count >= maxRules;
      const roles = roleKeys();
      const keys = Object.keys(roles);
      if (keys.join('|') !== templateOptions) {
        const selected = template.value || 'DLF';
        template.replaceChildren(...keys.map(key=>new Option(roleNames[key] || key,key)));
        if (keys.includes(selected)) template.value = selected;
        templateOptions = keys.join('|');
      }
      host.querySelector('[data-presets]').hidden = !keys.length;
      const chosen = roles[template.value] || [];
      templateButton.disabled = !chosen.length || groups.children.length >= maxGroups || count + chosen.length > maxRules;
      Array.from(groups.children).forEach((group,i) => {
        group.querySelector('legend').textContent = 'Group ' + (i+1);
        group.querySelector('[data-add-rule]').disabled = count >= maxRules;
        const minimum = group.querySelector('[data-count]');
        minimum.parentElement.hidden = group.querySelector('[data-mode]').value !== 'at_least';
        minimum.disabled = minimum.parentElement.hidden;
        minimum.max = group.querySelectorAll('[data-rule]').length;
      });
    }
    function addRule(group, rule) {
      const line = document.createElement('div');
      line.dataset.rule = '';
      line.className = 'scout-condition';
      line.innerHTML = `<select aria-label="Condition field"></select><div class="condition-bounds">
        <input data-low type="number" step="1" aria-label="Minimum" placeholder="Min">
        <input data-high type="number" step="1" aria-label="Maximum" placeholder="Max">
        <button type="button" class="btn ghost" aria-label="Remove condition">×</button></div>`;
      const select = line.querySelector('select'), low = line.querySelector('[data-low]'), high = line.querySelector('[data-high]');
      const list = attributes();
      const fieldGroup = (label, options) => {
        const set = document.createElement('optgroup');
        set.label = label;
        for (const [key,name] of options) set.append(new Option(name,key));
        select.append(set);
      };
      fieldGroup('Attributes',list.map(a=>[a,human(a)]));
      fieldGroup('Player',Object.entries(fields).map(([key,[name]])=>[key,name]));
      // Preserve a saved field while the career's attribute list is loading.
      if (rule.field && !list.includes(rule.field) && !Object.hasOwn(fields,rule.field))
        select.append(new Option(human(rule.field),rule.field));
      select.value = rule.field;
      low.value = rule.min ?? '';
      high.value = rule.max ?? '';
      function limits() {
        const field = fields[select.value];
        for (const input of [low,high]) {
          input.min = field ? 0 : 1;
          input.max = field ? field[1] : 20;
        }
      }
      limits();
      select.onchange = limits;
      line.querySelector('button').onclick = () => {
        const groupRemains = group.querySelectorAll('[data-rule]').length > 1;
        if (groupRemains) line.remove(); else group.remove();
        controls();
        (groupRemains ? group.querySelector('[data-add-rule]') : addGroupButton).focus();
      };
      group.querySelector('[data-rules]').append(line);
      return select;
    }
    function unusedRule(group) {
      const used = new Set(Array.from(group.querySelectorAll('[data-rule] select'), select => select.value));
      const field = [...attributes(),...Object.keys(fields)].find(f=>!used.has(f));
      return {field:field || 'age'};
    }
    function addGroup(spec) {
      const group = document.createElement('fieldset');
      group.innerHTML = `<legend></legend><label>Match<select data-mode><option value="all">All conditions</option>
        <option value="any">Any condition</option><option value="at_least">At least</option></select></label>
        <label>Required matches<input type="number" min="1" step="1" value="1" data-count required></label>
        <div data-rules></div><div class="action-row"><button type="button" class="btn ghost" data-add-rule>Add condition</button>
        <button type="button" class="btn ghost" data-remove-group>Remove group</button></div>`;
      group.querySelector('[data-mode]').value = spec.mode;
      group.querySelector('[data-count]').value = spec.count ?? 1;
      group.querySelector('[data-mode]').onchange = controls;
      group.querySelector('[data-remove-group]').onclick = () => {group.remove(); controls(); addGroupButton.focus()};
      group.querySelector('[data-add-rule]').onclick = () => {const select = addRule(group,unusedRule(group)); controls(); select.focus()};
      for (const rule of spec.rules) addRule(group,rule);
      groups.append(group);
      controls();
      return group;
    }
    function restore(spec) {
      groups.replaceChildren();
      outerMode.value = spec?.mode === 'any' ? 'any' : 'all';
      for (const group of Array.isArray(spec?.groups) ? spec.groups.slice(0,maxGroups) : []) {
        if (Array.isArray(group?.rules) && group.rules.length) addGroup(group);
      }
      controls();
    }
    function capture() {
      if (!groups.children.length) return null;
      return {
        mode:outerMode.value,
        groups:Array.from(groups.children,group=>{
          const mode = group.querySelector('[data-mode]').value;
          const rules = Array.from(group.querySelectorAll('[data-rule]'),line=>{
            const field = line.querySelector('select').value;
            const min = line.querySelector('[data-low]').value, max = line.querySelector('[data-high]').value;
            if (min === '' && max === '') throw Error('Enter a minimum or maximum for ' + (fields[field]?.[0] || human(field)) + '.');
            if (min !== '' && max !== '' && Number(min) > Number(max)) throw Error('A minimum cannot exceed its maximum.');
            return {field,...(min !== '' ? {min:Number(min)} : {}),...(max !== '' ? {max:Number(max)} : {})};
          });
          if (new Set(rules.map(r=>r.field)).size !== rules.length) throw Error('Choose each field once per group.');
          return {mode,...(mode === 'at_least' ? {count:Number(group.querySelector('[data-count]').value)} : {}),rules};
        })
      };
    }
    addGroupButton.onclick = () => addGroup({mode:'all',rules:[{field:attributes()[0] || 'age'}]}).querySelector('select').focus();
    template.onchange = controls;
    templateButton.onclick = () => {
      const keys = roleKeys()[template.value] || [];
      if (keys.length) addGroup({mode:'at_least',count:Math.max(1,keys.length-1),
        rules:keys.map(field=>({field,min:Number(threshold.value)}))}).querySelector('select').focus();
    };
    controls();
    return {capture,restore,controls};
  }
  return {mount};
})();
