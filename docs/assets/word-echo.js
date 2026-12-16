// Fixed excerpts only. Never persist the reader's decision or dispatch its value.
(() => {
  'use strict';
  const study = document.getElementById('echo-study');
  if (!study || study.dataset.ready) return;
  const byId = id => document.getElementById(id);
  const versions = [...study.querySelectorAll('button[aria-controls]')];
  const result = byId('echo-result');
  const keep = byId('echo-keep');
  const reset = byId('echo-reset');
  let active = versions[0];
  let choice = null;

  function render() {
    for (const button of versions) {
      const current = button === active;
      button.setAttribute('aria-pressed', String(current));
      byId(button.getAttribute('aria-controls')).hidden = !current;
    }
    keep.disabled = choice === active;
    reset.hidden = !choice;
    result.textContent = choice ? result.dataset.label + ' · ' + choice.textContent : '';
  }
  for (const button of versions) {
    button.addEventListener('click', () => {
      active = button;
      render();
      if (active !== versions[0]) {
        byId('echo-reading').hidden = false;
        byId('echo-decision').hidden = false;
        study.dataset.compared = 'true';
      }
    });
  }
  const swap = byId('echo-swap');
  swap.addEventListener('click', () => {
    versions.find(button => button !== active).click();
    active.focus({preventScroll: true});
    study.scrollIntoView({block: 'start'});
  });
  swap.hidden = false;
  const marks = byId('echo-marks');
  const highlight = () => study.classList.toggle('show-echo', marks.checked);
  marks.addEventListener('change', highlight);
  keep.addEventListener('click', () => {
    choice = active;
    study.dataset.decided = 'true';
    render();
    reset.focus({preventScroll: true});
  });
  reset.addEventListener('click', () => {
    choice = null;
    render();
    keep.focus({preventScroll: true});
  });
  highlight();
  render();
  byId('echo-reading').hidden = true;
  byId('echo-controls').hidden = false;
  study.dataset.ready = 'true';
})();
