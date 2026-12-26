const ScoutSort = (() => {
  const lowFirst = new Set(['name','club','age','value','asking_price','wage','expiry','pos','role_slot','role_name','world','commitment',
    'nationality_code','stronger_foot','loan_status']);
  const firstDirection = field => lowFirst.has(field) ? 'asc' : 'desc';
  function mount(host, apply) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn ghost';
    button.textContent = 'Sort';
    button.disabled = true;
    button.setAttribute('aria-haspopup','dialog');
    const dialog = document.createElement('dialog');
    dialog.className = 'column-dialog scout-sort-dialog';
    dialog.setAttribute('aria-label','Sort players');
    dialog.innerHTML = `<form method="dialog"><h2>Sort players</h2><div data-fields></div>
      <div class="column-footer"><button class="btn ghost" type="button" data-cancel>Cancel</button>
        <button class="btn" type="submit">Apply sort</button></div></form>`;
    host.append(button,dialog);
    const fields = dialog.querySelector('[data-fields]');
    const rows = ['Sort by','Then by','Finally by'].map(title=>{
      const line = document.createElement('div');
      line.className = 'scout-sort-key';
      const label = document.createElement('label');
      label.textContent = title;
      const select = document.createElement('select');
      select.setAttribute('aria-label',title);
      label.append(select);
      const direction = document.createElement('select');
      direction.setAttribute('aria-label',title + ' direction');
      direction.append(new Option('Descending','desc'),new Option('Ascending','asc'));
      const orderLabel = document.createElement('label');
      orderLabel.textContent = 'Direction';
      orderLabel.append(direction);
      line.append(label,orderLabel);
      fields.append(line);
      return {select,direction};
    });
    let catalog = [], order = [];
    function sync() {
      const selected = rows.map(row=>row.select.value);
      rows.forEach(({select,direction},i)=>{
        direction.disabled = !select.value;
        for (const opt of select.options)
          opt.disabled = !!opt.value && selected.some((field,j)=>i!==j && field===opt.value);
      });
    }
    rows.forEach(({select,direction})=>{
      select.onchange = () => {direction.value = firstDirection(select.value); sync()};
    });
    button.onclick = () => {
      rows.forEach(({select,direction},i)=>{
        const groups = new Map();
        for (const column of catalog) {
          if (!groups.has(column.group)) {
            const group = document.createElement('optgroup');
            group.label = column.group;
            groups.set(column.group,group);
          }
          groups.get(column.group).append(new Option(column.label,column.key));
        }
        select.replaceChildren(...groups.values());
        if (i) select.prepend(new Option('None',''));
        const saved = order[i];
        const valid = saved && catalog.some(column=>column.key===saved.field);
        select.value = valid ? saved.field : i ? '' : catalog[0].key;
        direction.value = valid ? saved.direction : firstDirection(select.value);
      });
      sync();
      dialog.showModal();
      rows[0].select.focus();
    };
    dialog.querySelector('[data-cancel]').onclick = () => dialog.close();
    dialog.querySelector('form').onsubmit = event => {
      event.preventDefault();
      const keys = rows.filter(row=>row.select.value).map(row=>({field:row.select.value,direction:row.direction.value}));
      dialog.close();
      apply(keys);
    };
    dialog.onclose = () => button.focus();
    return function update(columns,keys) {
      catalog = columns.filter(c=>c.key!=='actions');
      order = keys;
      button.disabled = !catalog.length;
    };
  }
  return {mount,firstDirection};
})();
