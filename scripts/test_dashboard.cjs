'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

class Element {
  constructor() {
    this.children = [];
    this.attributes = {};
    this.handlers = {};
    this.value = '';
    this.textContent = '';
    this.classList = { add: name => { this.classes.add(name); } };
    this.classes = new Set();
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, fn) { this.handlers[name] = fn; }
  setAttribute(name, value) { this.attributes[name] = value; }
}

function dashboard(contributions, observedAt = null) {
  const elements = new Map();
  const element = selector => {
    if (!elements.has(selector)) elements.set(selector, new Element());
    return elements.get(selector);
  };
  element('#repo').value = 'all';
  const tabs = ['all','open','merged','closed','failed','needed'].map(state => {
    const b = new Element();
    b.dataset = {state};
    return b;
  });
  const doc = {
    querySelector: element,
    querySelectorAll: () => tabs,
    createElement: () => new Element()
  };
  const ctx = {window:{OCA_DATA:{observed_at:observedAt,contributions}},document:doc,URL};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../site/app.js'),'utf8'),ctx);
  return {element,tabs};
}
function pr(number,ci,cla,runboat,state='open',repo='demo') {
  return {number,repo,fork:repo,state,version:'19.0',name:'Module '+number,
    module:'module_'+number,title:'Contribution '+number,sha:'a'.repeat(40),
    ci:{state:ci,total:2,success:ci==='success'?2:1},cla,runboat};
}

test('failed KPI counts PRs, not failed checks; pending and absent evidence are not failures',()=>{
  const d=dashboard([
    pr(1,'failure','failure','success'),
    pr(2,'pending','missing','pending'),
    pr(3,'missing','unknown','missing'),
    pr(4,'success','success','success','merged'),
    pr(5,'success','success','error','closed','other')
  ]);
  assert.equal(d.element('#total').textContent,5);
  assert.equal(d.element('#open').textContent,3);
  assert.equal(d.element('#merged').textContent,1);
  assert.equal(d.element('#failed').textContent,2);
  assert.ok(d.element('#failed').classes.has('has-failure'));
  const failed=d.tabs.find(t=>t.dataset.state==='failed');
  failed.handlers.click();
  assert.equal(failed.attributes['aria-pressed'],'true');
  assert.equal(d.element('#count').textContent,'2 of 5 contributions');
  d.element('#repo').value='demo';
  d.element('#repo').handlers.change();
  assert.equal(d.element('#count').textContent,'1 of 5 contributions');
  d.element('#search').value='no-match';
  d.element('#search').handlers.input();
  assert.equal(d.element('#count').textContent,'0 of 5 contributions');
});
test('all successful or unavailable checks show zero failed PRs',()=>{
  const d=dashboard([pr(1,'success','success','success'),pr(2,'unknown','missing','pending')]);
  assert.equal(d.element('#failed').textContent,0);
  assert.ok(!d.element('#failed').classes.has('has-failure'));
});
test('the public HTML contains the KPI and filter',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../site/index.html'),'utf8');
  assert.match(html,/id="failed"/);
  assert.match(html,/data-state="failed"/);
});

test('reset restores all filters and announces the result count',()=>{
  const d=dashboard([pr(1,'success','success','success'),pr(2,'failure','missing','pending')]);
  d.tabs.find(t=>t.dataset.state==='failed').handlers.click();
  d.element('#search').value='nothing';
  d.element('#repo').value='other';
  d.element('#reset').handlers.click();
  assert.equal(d.element('#search').value,'');
  assert.equal(d.element('#repo').value,'all');
  assert.equal(d.element('#count').textContent,'2 of 2 contributions');
  assert.equal(d.tabs[0].attributes['aria-pressed'],'true');
});


test('needed filter shows the radar link and returning restores tracked filters', () => {
  const d=dashboard([pr(1,'success','success','success')]);
  d.tabs.find(t=>t.dataset.state==='needed').handlers.click();
  assert.equal(d.element('#needed').hidden,false);
  assert.equal(d.element('#rows').hidden,true);
  assert.equal(d.element('#fields').hidden,true);
  assert.equal(d.element('#count').textContent,'Needed contributions: open Odoo Radar');
  d.tabs.find(t=>t.dataset.state==='all').handlers.click();
  assert.equal(d.element('#needed').hidden,true);
  assert.equal(d.element('#rows').hidden,false);
  assert.equal(d.element('#count').textContent,'1 of 1 contributions');
});


test('snapshot is overdue only after the six-hour schedule and grace period',()=>{
  const recentlyObserved = dashboard([], new Date(Date.now() - 6.5 * 60 * 60 * 1000).toISOString());
  assert.ok(!recentlyObserved.element('#asof').textContent.includes('refresh overdue'));
  const overdue = dashboard([], new Date(Date.now() - 7.5 * 60 * 60 * 1000).toISOString());
  assert.ok(overdue.element('#asof').textContent.includes('refresh overdue'));
});


test('missing contribution data is reported as unavailable, not zero',()=>{
  const d=dashboard(undefined);
  assert.equal(d.element('#total').textContent,'—');
  assert.equal(d.element('#failed').textContent,'—');
  assert.equal(d.element('#asof').textContent,'Snapshot unavailable');
  assert.equal(d.element('#count').textContent,'Contribution snapshot unavailable');
});


test('malformed contribution evidence fails closed instead of crashing or showing false counts',()=>{
  const broken=pr(1,'success','success','success');
  broken.ci=null;
  const d=dashboard([broken]);
  assert.equal(d.element('#total').textContent,'—');
  assert.equal(d.element('#count').textContent,'Contribution snapshot unavailable');
});

test('invalid snapshot date does not crash the dashboard',()=>{
  const d=dashboard([pr(1,'success','success','success')], 'not-a-date');
  assert.equal(d.element('#asof').textContent,'Snapshot: Not recorded');
});
