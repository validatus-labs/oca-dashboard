'use strict';
// Buttons are enabled only after setup; without JavaScript both sections remain available.
const switcher = document.querySelector('.view-switch');
const viewButtons = [...switcher.querySelectorAll('button[data-view]')];
const viewPanels = {needed: document.getElementById('needed'), tracked: document.getElementById('contributions')};
function showView(view) {
  for (const [name, panel] of Object.entries(viewPanels)) panel.hidden = name !== view;
  for (const button of viewButtons) button.setAttribute('aria-pressed', String(button.dataset.view === view));
}
function viewFromHash() {
  if (location.hash === '#needed') showView('needed');
  else if (location.hash === '#contributions') showView('tracked');
}
for (const button of viewButtons) button.addEventListener('click', () => showView(button.dataset.view));
window.addEventListener('hashchange', viewFromHash);
showView(location.hash === '#needed' ? 'needed' : 'tracked');
switcher.hidden = false;
