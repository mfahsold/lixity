// Practice edits live only in this workspace document, outside the project editor.
(() => {
  'use strict';
  const dialog = document.getElementById('writing-workshop');
  if (!dialog) return;
  const body = dialog.querySelector('#workshop');
  const copy = JSON.parse(dialog.dataset.workshop);
  const lessons = copy.exercises;
  const own = lessons.find(lesson => lesson.id === 'own');
  const drafts = new Map();
  const compact = matchMedia('(max-width: 48rem)');
  let current = lessons[0];
  let activeDraft;
  let highlighted = false;

  function element(tag, text, cls) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function button(text, run) {
    const control = element('button', text, 'ctl');
    control.type = 'button';
    control.addEventListener('click', run);
    return control;
  }
  const sidebar = element('nav', '', 'workshop-index');
  sidebar.setAttribute('aria-labelledby', 'workshop-title');
  const picker = element('select', '', 'ctl workshop-picker');
  picker.setAttribute('aria-labelledby', 'workshop-title');
  const main = element('div', '', 'workshop-main');
  const title = element('h3');
  const prompt = element('p', '', 'workshop-prompt');
  const switcher = element('div', '', 'workshop-switch');
  const columns = element('div', '', 'workshop-columns');
  const result = element('p', '', 'ctl-status');
  result.setAttribute('role', 'status');
  const compare = button(own.title, () => {
    select(own);
    controls[activeDraft.side].input.focus();
  });
  const previewDraft = button('', () => {
    const draft = activeDraft;
    if (!canPreview(draft)) return;
    dialog.close();
    void window.LixityManuscriptEditor.openParagraphComparison(passage.panel, draft.original, draft[draft.selected]);
  });
  previewDraft.id = 'workshop-preview-draft';
  function canPreview(draft) {
    return current === passage && draft.selected &&
      window.LixityManuscriptEditor?.canPreviewParagraph(passage.panel, draft.original, draft[draft.selected]);
  }
  const hint = element('p', copy.workshop_hint, 'ctl-note');
  const toggle = element('label', '', 'workshop-marks');
  const marks = element('input');
  marks.type = 'checkbox';
  toggle.append(marks, document.createTextNode(copy.echo_marks));
  const controls = {};
  const number = new Intl.NumberFormat(document.documentElement.lang);
  const words = text => (text.match(/[\p{L}\p{M}\p{N}]+(?:[’'-][\p{L}\p{M}\p{N}]+)*/gu) || []).length;
  const sentences = text => text.split(/[.!?…]+/u).filter(part => words(part)).length;

  function updateCounts() {
    const draft = activeDraft;
    for (const [key, {counts}] of Object.entries(controls)) {
      counts.textContent = dialog.dataset.words + ' ' + number.format(words(draft[key])) +
        '  ·  ' + dialog.dataset.sentences + ' ' + number.format(sentences(draft[key]));
    }
  }
  function updateChoice() {
    const draft = activeDraft;
    const selected = draft.selected;
    previewDraft.hidden = !canPreview(draft);
    if (!previewDraft.hidden) previewDraft.textContent = uiLabel('editor_compare_passage') + ' · ' + selected.toUpperCase();
    compare.hidden = current === own || current === passage || !selected;
    for (const key of ['a','b']) {
      const {keep, panel} = controls[key];
      keep.setAttribute('aria-pressed', String(selected === key));
      keep.textContent = selected === key ? copy.echo_clear : copy.echo_choose;
      panel.classList.toggle('chosen', selected === key);
    }
    const index = lessons.indexOf(current);
    const choice = selected ? '✓ ' + selected.toUpperCase() : '';
    sidebar.children[index].lastElementChild.textContent = choice;
    picker.options[index].text = choice ? choice + ' · ' + current.title : current.title;
    result.textContent = selected ? copy.echo_saved + ' · ' + selected.toUpperCase() : '';
  }
  function showSide(key) {
    activeDraft.side = key;
    for (const [id, control] of Object.entries(controls)) {
      control.panel.hidden = compact.matches && key !== id;
      control.tab.setAttribute('aria-pressed', String(key === id));
    }
    if (current.id === 'repetition' && key === 'b') dialog.dataset.compared = 'true';
  }
  function showMarks() {
    for (const {input,preview} of Object.values(controls)) {
      const offset = (input.hidden ? preview : input).scrollTop;
      preview.hidden = !highlighted;
      input.hidden = highlighted;
      preview.replaceChildren();
      if (!highlighted) {
        input.scrollTop = offset;
        continue;
      }
      for (const part of input.value.split(/([\p{L}\p{M}]+)/u)) {
        preview.append(part === copy.echo_word ? element('mark', part) : document.createTextNode(part));
      }
      preview.scrollTop = offset;
    }
  }
  function select(lesson) {
    // Capture the outgoing draft even if a different paragraph now owns the passage slot.
    if (activeDraft) {
      const {input, preview} = controls[activeDraft.side];
      activeDraft.scrollTop = (input.hidden ? preview : input).scrollTop;
      activeDraft.range = [input.selectionStart, input.selectionEnd, input.selectionDirection];
    }
    current = lesson;
    picker.value = lesson.id;
    for (const item of sidebar.children) item.setAttribute('aria-current', String(item.dataset.exercise === lesson.id));
    if (!drafts.has(lesson.id)) drafts.set(lesson.id, {a:lesson.a, b:lesson.b, selected:null});
    activeDraft = drafts.get(lesson.id);
    title.textContent = lesson.title;
    prompt.textContent = activeDraft.independent ? copy.workshop_independent : lesson.prompt;
    toggle.hidden = lesson.id !== 'repetition';
    main.classList.toggle('workshop-passage', !toggle.hidden);
    highlighted = marks.checked = false;
    for (const [key,control] of Object.entries(controls)) {
      control.input.value = activeDraft[key];
      control.input.scrollTop = control.preview.scrollTop = 0;
    }
    showSide(activeDraft.side || 'a');
    showMarks();
    if (activeDraft.range) {
      const {input} = controls[activeDraft.side];
      input.setSelectionRange(...activeDraft.range);
      input.scrollTop = activeDraft.scrollTop;
    }
    updateCounts();
    updateChoice();
    main.scrollTop = 0;
  }
  function addLesson(lesson) {
    const item = button('', () => select(lesson));
    item.append(element('span', lesson.title), element('span', '', 'workshop-choice'));
    item.dataset.exercise = lesson.id;
    sidebar.append(item);
    picker.add(new Option(lesson.title,lesson.id));
  }
  lessons.forEach(addLesson);
  picker.addEventListener('change', () => select(lessons[picker.selectedIndex]));
  marks.addEventListener('change', () => { highlighted = marks.checked; showMarks(); });
  for (const key of ['a','b']) {
    const panel = element('div', '', 'workshop-draft');
    panel.id = 'workshop-' + key;
    const label = element('label',key.toUpperCase());
    const input = element('textarea');
    label.htmlFor = input.id = panel.id + '-text';
    input.addEventListener('input', () => {
      const draft = activeDraft;
      draft[key] = input.value;
      if (current === own && !draft.independent) {
        if (key === 'a') {
          draft.b = controls.b.input.value = draft.a;
        } else {
          draft.independent = true;
          prompt.textContent = copy.workshop_independent;
        }
      }
      updateCounts();
      updateChoice();
    });
    const preview = element('div', '', 'workshop-preview-text');
    preview.tabIndex = 0;
    panel.addEventListener('focusin', () => {
      // Preserve the active editor when the two columns collapse into tabs.
      activeDraft.side = key;
      if (key === 'b' && current.id === 'repetition') dialog.dataset.compared = 'true';
    });
    const tab = button(key.toUpperCase(), () => showSide(key));
    tab.setAttribute('aria-controls',panel.id);
    switcher.append(tab);
    const keep = button(copy.echo_choose, () => {
      const draft = activeDraft;
      draft.selected = draft.selected === key ? null : key;
      if (current.id === 'repetition' && draft.selected) dialog.dataset.decided = 'true';
      updateChoice();
    });
    label.id = panel.id + '-label';
    keep.setAttribute('aria-describedby', label.id);
    const duplicate = button(dialog.dataset.copy, async () => {
      const lesson = current;
      try {
        await navigator.clipboard.writeText(input.value);
        if (lesson === current) result.textContent = dialog.dataset.copied;
      } catch {
        if (lesson !== current) return;
        highlighted = marks.checked = false;
        showMarks();
        input.focus();
        input.select();
        result.textContent = dialog.dataset.failed;
      }
    });
    duplicate.setAttribute('aria-describedby', label.id);
    const actions = element('div', '', 'row');
    actions.append(keep,duplicate);
    const heading = element('div', '', 'workshop-heading');
    const counts = element('span', '', 'ctl-note workshop-counts');
    counts.id = panel.id + '-counts';
    input.setAttribute('aria-describedby', counts.id);
    heading.append(label, counts);
    panel.append(heading,input,preview,actions);
    columns.append(panel);
    controls[key] = {panel,input,preview,tab,keep,counts};
  }
  main.append(title,prompt,toggle,switcher,columns,result,previewDraft,compare,hint);
  body.append(sidebar,picker,main);
  compact.addEventListener('change', () => { if (dialog.open) showSide(activeDraft.side); });
  function open(lesson) {
    if (!dialog.open) {
      // WebKit can leave focus on the surrounding section after a pointer click.
      opener?.focus({preventScroll:true});
      dialog.showModal();
    }
    if (lesson || !drafts.size) select(lesson || current);
    else showSide(activeDraft.side);
    (picker.offsetWidth ? picker : sidebar.querySelector('[aria-current=true]')).focus();
  }
  // The reader owns the panels. Keep one independent draft per live paragraph.
  const comparisons = new WeakMap();
  const passage = {id:'passage'};
  window.LixityWorkshop = {
    compare(panel, text, location, trigger) {
      if (!lessons.includes(passage)) {
        passage.title = trigger.textContent;
        lessons.push(passage);
        addLesson(passage);
      }
      let draft = comparisons.get(panel);
      if (!draft || draft.original !== text) {
        draft = {original:text, a:text, b:text, selected:null, side:'b'};
        comparisons.set(panel, draft);
      }
      drafts.set(passage.id, draft);
      passage.panel = panel;
      passage.prompt = location;
      opener = trigger;
      open(passage);
      controls[activeDraft.side].input.focus();
    }
  };
  const workshopHash = /^#workshop(?:-([a-z]+))?$/;
  const demoLink = document.querySelector('#demo-routes a[href="#workshop"]');
  let opener = null;
  for (const trigger of document.querySelectorAll('[data-open-workshop]')) {
    trigger.addEventListener('click', () => {
      opener = trigger;
      open();
    });
  }
  demoLink?.addEventListener('click', event => {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    // Preserve the reader entry and avoid scrolling to the hidden fragment.
    history.pushState({workshopFromReader:true}, '', demoLink.hash);
    route();
  });
  function route() {
    const match = workshopHash.exec(location.hash);
    if (!match) {
      if (dialog.open) dialog.close();
      return;
    }
    opener = history.state?.workshopFromReader ? demoLink : null;
    open(lessons.find(item => item.id === match[1]));
  }
  dialog.addEventListener('close', () => {
    if (dialog.open) return;
    const target = opener?.getClientRects().length ? opener :
      document.querySelector('#demo-routes summary') || document.getElementById('manuscript-analysis-toggle');
    opener = null;
    // The browser may already have returned focus and the writer moved on
    // before this queued event runs.
    if (document.activeElement === document.body || dialog.contains(document.activeElement)) {
      target?.focus({preventScroll:true});
    }
    if (!workshopHash.test(location.hash)) return;
    if (history.state?.workshopFromReader) history.back();
    else history.replaceState(history.state, '', location.pathname + location.search);
  });
  window.addEventListener('hashchange', route);
  route();
})();
