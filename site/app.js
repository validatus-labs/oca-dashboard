'use strict';
const data = window.OCA_DATA || {};
const validRepo = value => typeof value === 'string' && /^[A-Za-z0-9_.-]+$/.test(value) && value !== '.' && value !== '..';
const validContribution = row => row && validRepo(row.repo) && validRepo(row.fork) && Number.isSafeInteger(row.number) && row.number > 0 && typeof row.name === 'string' && typeof row.sha === 'string' && /^[0-9a-f]{40}$/.test(row.sha) && ['open','merged','closed'].includes(row.state) && row.ci && Number.isSafeInteger(row.ci.total) && Number.isSafeInteger(row.ci.success) && row.ci.total >= 0 && row.ci.success >= 0 && row.ci.success <= row.ci.total;
const dataAvailable = Array.isArray(data.contributions) && data.contributions.every(validContribution);
const all = dataAvailable ? data.contributions : [];
const $ = s=>document.querySelector(s);
const e = (tag, cls, text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=String(text);return el;};
const label = s=>({success:'Passed',failure:'Failed',error:'Error',pending:'Pending',missing:'Not reported',unknown:'Unavailable'}[s]||'Not reported');
const tone = s=>({success:'pass',failure:'fail',error:'fail',pending:'wait',missing:'unknown',unknown:'unknown'}[s]||'unknown');
const dot = (txt,type)=>e('span','status '+type,txt);
const link = (txt,url)=>{const a=e('a','',txt+' ↗');const u=new URL(url);if(u.protocol!=='https:'||u.hostname!=='github.com')throw Error('Unexpected evidence origin');a.href=u.href;return a;};
const stateName = s=>({open:'Open',merged:'Merged',closed:'Closed'}[s]||'Unknown');
const fmtDate = v=>{const d=new Date(v);return v&&!Number.isNaN(d.getTime())?d.toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short',timeZone:'UTC'})+' UTC':'Not recorded';};
const isFailed = r=>[r.ci?.state,r.cla,r.runboat].some(s=>s==='failure'||s==='error');
const matchesState = (r,s)=>s==='all'||(s==='failed'?isFailed(r):r.state===s);
const totals=all.reduce((a,r)=>{a.total+=r.ci.total||0;a.pass+=r.ci.success||0;return a;},{total:0,pass:0});
$('#total').textContent=dataAvailable?all.length:'—';$('#open').textContent=dataAvailable?all.filter(r=>r.state==='open').length:'—';$('#merged').textContent=dataAvailable?all.filter(r=>r.state==='merged').length:'—';$('#checks').textContent=totals.total?`${totals.pass}/${totals.total}`:'—';
const failedCount=all.filter(isFailed).length;
$('#failed').textContent=dataAvailable?failedCount:'—';
if(failedCount>0)$('#failed').classList.add('has-failure');
const unavailable=all.filter(r=>r.ci.state==='unknown').length;
if(unavailable)$('#checknote').textContent=`Observed only · ${unavailable} unavailable`;
$('#asof').textContent=!dataAvailable?'Snapshot unavailable':data.observed_at?'Snapshot: '+fmtDate(data.observed_at):'Verified snapshot: '+(data.observed_date||'date unavailable');
if(data.observed_at&&Date.now()-new Date(data.observed_at)>7*60*60*1000)$('#asof').textContent+=' · refresh overdue';
for(const repo of [...new Set(all.map(r=>r.repo))].sort()){const opt=e('option','',repo);opt.value=repo;$('#repo').append(opt);}
let state=window.location?.hash === '#needed' ? 'needed' : 'all';
function row(r) {
  const details = e('details', 'contribution');
  const summary = e('summary');
  const module = e('div', 'module-cell');
  module.append(e('p', 'module-name', r.name), e('p', 'module-meta', `${r.module || r.title} · Odoo ${r.version} · OCA #${r.number}`));
  if (r.head_changed) module.append(dot('Head changed', 'warn'));

  const pr = e('div', 'cell');
  pr.append(e('span', 'cell-label', 'PR state'), dot(stateName(r.state), r.state === 'merged' ? 'merged' : r.state === 'open' ? 'wait' : 'closed'));
  const ci = e('div', 'cell');
  const ciResult = r.ci.total ? `${r.ci.success}/${r.ci.total} · ${label(r.ci.state)}` : label(r.ci.state);
  ci.append(e('span', 'cell-label', 'CI checks'), dot(ciResult, tone(r.ci.state)));
  const cla = e('div', 'cell');
  cla.append(e('span', 'cell-label', 'CLA'), dot(label(r.cla), tone(r.cla)));
  const runboat = e('div', 'cell');
  runboat.append(e('span', 'cell-label', 'Runboat'), dot(label(r.runboat), tone(r.runboat)));
  const indicator = e('span', 'plus', '+');
  indicator.setAttribute('aria-hidden', 'true');
  summary.append(module, pr, ci, cla, runboat, indicator);
  details.append(summary);

  const body = e('div', 'detail-body');
  const info = e('div');
  info.append(e('h4', '', 'Public revision'), e('p', '', r.title || r.name), e('p', '', `Head SHA: ${r.sha}`), e('p', '', `Status: ${stateName(r.state)} · Base: ${r.version}`));
  if (r.created_at) info.append(e('p', '', 'Opened: ' + fmtDate(r.created_at)));
  if (r.merged_at) info.append(e('p', '', 'Merged: ' + fmtDate(r.merged_at)));
  const counts = e('div', 'checks-breakdown');
  for (const [k, v] of Object.entries(r.ci.counts || {})) counts.append(dot(`${v} ${k.replaceAll('_', ' ')}`, k === 'success' ? 'pass' : k === 'failure' ? 'fail' : k === 'pending' ? 'wait' : 'unknown'));
  info.append(counts, e('p', '', 'Statuses apply to the public PR head. They do not constitute an upstream approval.'));
  const evidence = e('div', 'evidence');
  evidence.append(e('h4', '', 'Evidence'), link(`Official OCA PR #${r.number}`, `https://github.com/OCA/${r.repo}/pull/${r.number}`), link('Exact public commit', `https://github.com/OCA/${r.repo}/commit/${r.sha}`), link('Validatus Labs fork', `https://github.com/validatus-labs/${r.fork}`));
  body.append(info, evidence);
  details.append(body);
  return details;
}
function render(){const needed=state==='needed'; $('#needed').hidden=!needed; $('#rows').hidden=needed; $('#fields').hidden=needed; $('#tracker-help').hidden=needed; if(needed){$('#count').textContent='Needed contributions: open Odoo Radar';return;} if(!dataAvailable){$('#count').textContent='Contribution snapshot unavailable';$('#rows').replaceChildren(e('div','empty','The contribution snapshot is unavailable. Please try again later.'));return;} const repo=$('#repo').value,q=$('#search').value.trim().toLowerCase();let selected=all.filter(r=>matchesState(r,state)&&(repo==='all'||r.repo===repo)&&[r.name,r.module,r.title,r.repo,String(r.number)].some(v=>String(v||'').toLowerCase().includes(q)));selected.sort((a,b)=>a.repo.localeCompare(b.repo)||b.number-a.number);$('#count').textContent=`${selected.length} of ${all.length} contributions`;const root=$('#rows');root.replaceChildren();if(!selected.length){root.append(e('div','empty','No contributions match these filters.'));return;}for(const repo of [...new Set(selected.map(r=>r.repo))]){let section=e('section','repo-group');section.append(e('h3','repo-heading',`OCA / ${repo}`));for(const r of selected.filter(x=>x.repo===repo))section.append(row(r));root.append(section);}}
$('#reset').addEventListener('click',()=>{state='all';$('#repo').value='all';$('#search').value='';for(const b of document.querySelectorAll('[data-state]'))b.setAttribute('aria-pressed',String(b.dataset.state==='all'));render();});
for(const b of document.querySelectorAll('[data-state]')) {b.setAttribute('aria-pressed',String(b.dataset.state===state)); b.addEventListener('click',()=>{state=b.dataset.state;for(const x of document.querySelectorAll('[data-state]'))x.setAttribute('aria-pressed',String(x===b));render();});} window.addEventListener?.('hashchange',()=>{if(window.location?.hash==='#needed'){state='needed';for(const b of document.querySelectorAll('[data-state]')) b.setAttribute('aria-pressed',String(b.dataset.state===state));render();}});$('#repo').addEventListener('change',render);$('#search').addEventListener('input',render);render();
