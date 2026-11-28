(() => {
  const controls = document.querySelector('.gallery-filter');
  const select = document.querySelector('#gallery-species');
  const shape = document.querySelector('#gallery-shape');
  const cushion = document.querySelector('#gallery-cushion');
  const grid = document.querySelector('main.gallery-index > .rl-gallery');
  const all = document.querySelector('#gallery-all-items');
  if (!controls || !select || !grid || !all) return;
  const original = [...grid.childNodes].map(node => node.cloneNode(true));
  const pager = document.querySelector('.gallery-pager');
  const status = controls.querySelector('[role="status"]');
  const inventory = [...all.content.querySelectorAll('.rl-item')];
  const total = inventory.length;
  // Option labels are fixed; counts depend on the other active filters.
  const optionsFor = field => field ? [...field.options].map(option => ({
    option, label: option.textContent.replace(/（[0-9]+）$/, ''),
  })) : [];
  const speciesOptions = optionsFor(select);
  const shapeOptions = optionsFor(shape);
  function updateCounts(options, facet, candidates) {
    const counts = new Map();
    for (const {dataset} of candidates) {
      const value = dataset[facet];
      if (value) counts.set(value, (counts.get(value) || 0) + 1);
    }
    for (const {option, label} of options) {
      const count = option.value ? (counts.get(option.value) || 0) : candidates.length;
      const text = `${label}（${count}）`;
      if (option.textContent !== text) option.textContent = text;
    }
  }
  const page = Number(location.pathname.match(/^\/gallery\/page-([1-9]\d*)(?:\.html)?\/?$/)?.[1] || 1);
  function apply() {
    const key = select.value;
    const outline = shape?.value || '';
    const cushionOnly = Boolean(cushion?.checked);
    const eligible = cushionOnly ? inventory.filter(card => card.dataset.cushion === '1') : inventory;
    const byShape = eligible.filter(card => !outline || card.dataset.shape === outline);
    const bySpecies = eligible.filter(card => !key || card.dataset.species === key);
    updateCounts(speciesOptions, 'species', byShape);
    updateCounts(shapeOptions, 'shape', bySpecies);
    if (key || outline || cushionOnly) {
      const cards = byShape.filter(card => !key || card.dataset.species === key);
      grid.replaceChildren(...cards.map(card => card.cloneNode(true)));
      if (pager) pager.hidden = true;
      status.textContent = cards.length ? `${cards.length}点 / 全${total}点から絞り込み` : `条件に合う石はありません（全${total}点）`;
    } else {
      grid.replaceChildren(...original.map(node => node.cloneNode(true)));
      if (pager) pager.hidden = false;
      status.textContent = `全${total}点 / ${page}ページ目・${grid.querySelectorAll('.rl-item').length}点を表示`;
    }
    const url = new URL(location.href);
    if (key) url.searchParams.set('species', key); else url.searchParams.delete('species');
    if (shape) {
      if (outline) url.searchParams.set('shape', outline); else url.searchParams.delete('shape');
    }
    if (cushion) {
      if (cushionOnly) url.searchParams.set('cushion', '1'); else url.searchParams.delete('cushion');
    }
    history.replaceState(null, '', url);
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    for (const [field, key] of [[select, 'species'], [shape, 'shape']]) {
      if (!field) continue;
      const value = params.get(key) || '';
      field.value = [...field.options].some(option => option.value === value) ? value : '';
    }
    if (cushion) cushion.checked = params.get('cushion') === '1';
    apply();
  }
  select.addEventListener('change', apply);
  shape?.addEventListener('change', apply);
  cushion?.addEventListener('change', apply);
  window.addEventListener('popstate', restore);
  controls.hidden = false;
  restore();
})();
