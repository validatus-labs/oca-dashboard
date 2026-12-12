'use strict';
(() => {
  const data = window.NEEDED_DATA;
  const items = data && data.schema === 1 && Array.isArray(data.items) && data.items.every(item => item && typeof item.title === 'string' && typeof item.repository === 'string' && typeof item.url === 'string' && Number.isSafeInteger(item.number) && item.number > 0 && ['issue', 'pull_request'].includes(item.type)) ? data.items : null;
  const $ = selector => document.querySelector(selector);
  const make = (tag, cls, value) => { const el = document.createElement(tag); if (cls) el.className = cls; if (value !== undefined) el.textContent = String(value); return el; };
  const type = $('#needed-type'), repo = $('#needed-repo'), search = $('#needed-search');
  const prev = $('#needed-prev'), next = $('#needed-next'), root = $('#needed-results');
  const pageSize = 25;
  let page = 0;
  const date = value => { if (!value || typeof value !== 'string') return 'unavailable'; const d = new Date(value); return Number.isNaN(d.getTime()) ? 'unavailable' : d.toLocaleString('en-GB', {dateStyle:'medium', timeStyle:'short', timeZone:'UTC'}) + ' UTC'; };
  const safeURL = item => {
    try {
      const u = new URL(item.url);
      if (u.protocol !== 'https:' || u.hostname !== 'github.com' || u.username || u.password || u.port || u.search || u.hash || !/^\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/(issues|pull)\/[1-9][0-9]*$/.test(u.pathname)) return null;
      return u.href;
    } catch { return null; }
  };
  function render() {
    root.replaceChildren();
    if (!items) {
      $('#needed-count').textContent = 'The Needed snapshot is unavailable. Please try again later.';
      $('#needed-page').textContent = '';
      prev.disabled = next.disabled = true;
      type.disabled = repo.disabled = search.disabled = $('#needed-reset').disabled = true;
      return;
    }
    const query = search.value.trim().toLowerCase();
    const filtered = items.filter(item => (type.value === 'all' || item.type === type.value) && (repo.value === 'all' || item.repository === repo.value) && [item.title,item.repository,item.modules,item.version,String(item.number)].some(v => String(v || '').toLowerCase().includes(query)));
    const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
    page = Math.min(page, pages - 1);
    $('#needed-count').textContent = `${filtered.length} of ${items.length} open items`;
    $('#needed-page').textContent = `Page ${page + 1} of ${pages}`;
    prev.disabled = page === 0;
    next.disabled = page >= pages - 1;
    if (!filtered.length) root.append(make('p', 'empty', 'No open items match these filters.'));
    for (const item of filtered.slice(page * pageSize, (page + 1) * pageSize)) {
      const article = make('article', 'needed-item'), info = make('div'), aside = make('div', 'needed-aside');
      const heading = make('h2'), href = safeURL(item);
      if (href) { const a = make('a', '', item.title); a.href = href; heading.append(a); }
      else heading.textContent = item.title || 'Unavailable item';
      info.append(heading, make('p', '', `${item.repository} #${item.number} · ${item.version || 'Version not reported'}`), make('p', '', `Upstream modules / remaining work: ${item.modules || 'Not reported'}`));
      const prLabels = {open:'Referenced open PR', closed:'Only closed or merged PRs', none:'No linked PR found', not_checked:'Linked PRs not checked', not_applicable:'PR'};
      aside.append(make('span', 'needed-type', item.type === 'issue' ? 'Open issue' : 'Open pull request'), make('p', '', prLabels[item.linked_pr] || 'Linked PR status unavailable'), make('p', '', `Updated: ${item.updated || 'Not recorded'}`));
      article.append(info, aside); root.append(article);
    }
  }
  if (items) {
    for (const name of [...new Set(items.map(item => item.repository))].sort((a,b) => a.localeCompare(b))) { const option = make('option', '', name); option.value = name; repo.append(option); }
    $('#needed-freshness').textContent = `Latest collection delta: ${date(data.source_collected_at)} · Snapshot generated: ${date(data.exported_at)}`;
  }
  for (const input of [type, repo, search]) input.addEventListener(input === search ? 'input' : 'change', () => {page = 0; render();});
  $('#needed-reset').addEventListener('click', () => {type.value='all'; repo.value='all'; search.value=''; page=0; render();});
  prev.addEventListener('click', () => {if (page > 0) {page--; render(); if (prev.disabled) next.focus();}});
  next.addEventListener('click', () => {page++; render(); if (next.disabled) prev.focus();});
  render();
})();
