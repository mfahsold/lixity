/* Native-only manuscript authoring. CodeMirror is fetched only on entering Write. */
(function () {
  'use strict';
  const script = document.currentScript, nonce = script.nonce;
  const api = new URL('.', script.src).href.replace(/\/$/, '');
  const controls = document.getElementById('manuscript-reader-controls');
  const chapters = document.getElementById('chapters');
  if (!controls || !chapters) return;
  const language = (document.documentElement.lang || 'en').split('-')[0];
  const L = key => (typeof window.uiLabel === 'function' ? window.uiLabel(key) : key);
  const macKeyboard = /Mac/.test(navigator.platform);
  const editorShortcut = key => (macKeyboard ? 'Meta+' : 'Control+') + key;
  const redoShortcut = macKeyboard ? 'Meta+Shift+Z' : /Linux/.test(navigator.platform) ? 'Control+Y Control+Shift+Z' : 'Control+Y';
  const {formatSigned, visibleChange, percentagePointChange, chapterChanges, baselineLabel} = LixityRevisionMeasurements;
  const words = [
    'editor_write', 'editor_read_refresh', 'editor_undo', 'editor_redo',
    'editor_saving', 'editor_saved_locally', 'editor_unsaved_retry', 'editor_conflict_retained',
    'editor_recovery', 'editor_load_draft', 'editor_download_draft', 'editor_save_draft',
    'editor_discard_recovery', 'editor_manuscript', 'editor_analysis_outdated',
    'editor_recovery_loaded', 'editor_choose_recovery', 'editor_loading',
  ];
  const text = i => L(words[i]);
  function button(label, id, action, help, opts) {
    opts = opts || {};
    const b = document.createElement('button');
    b.type = 'button';
    b.className = opts.className || 'ctl ctl-sm';
    b.id = id;
    b.setAttribute('aria-label', opts.accessibleName || label);
    b.setAttribute('title', help || label);
    if (opts.icon && window.LixityIcons && typeof window.LixityIcons.svg === 'function') {
      const iconWrap = document.createElement('span');
      iconWrap.className = 'reader-control-icon';
      iconWrap.setAttribute('aria-hidden', 'true');
      iconWrap.innerHTML = window.LixityIcons.svg(opts.icon, {size: 16});
      const labelWrap = document.createElement('span');
      labelWrap.className = opts.labelClass || 'editor-tool-label';
      labelWrap.textContent = label;
      b.append(iconWrap, labelWrap);
      if (opts.iconOnly) b.classList.add('editor-icon-only');
    } else {
      b.textContent = label;
    }
    if (opts.shortcut) b.setAttribute('aria-keyshortcuts', opts.shortcut);
    b.setAttribute('data-help', help || label);
    b.addEventListener('click', action);
    return b;
  }
  function setButtonLabel(b, newLabel, help = newLabel) {
    b.setAttribute('aria-label', newLabel);
    b.setAttribute('title', help);
    b.setAttribute('data-help', help);
    const span = b.querySelector('.reader-control-label, .editor-tool-label');
    if (span) span.textContent = newLabel;
    else b.textContent = newLabel;
  }
  let saveConflict = null, sharedDirty = false;
  let editor, snapshot, dirty = false, paused = false, inflight = null, pending = null, timer, maximum;
  let composing = false, closing = false, opening = null, editorBundle = null;
  let generation = 0, workspaceGeneration = 0, lastState = '', readerPosition = null;
  const closeWords = [L('editor_close_writing'), L('editor_close_writing_help')];
  const writeHelp = L('editor_write_help');
  const openButton = button(text(0), 'manuscript-write', open, writeHelp, {icon: 'pen-line', className: 'ctl reader-compact-control', labelClass: 'reader-control-label'});
  const closeButton = button(closeWords[0], 'manuscript-close', close, closeWords[1], {icon: 'book-open', className: 'ctl ctl-sm reader-compact-control', labelClass: 'reader-control-label'});
  closeButton.hidden = true;
  const companionControls = controls.querySelector('.reader-controls');
  const companionNext = companionControls?.nextSibling;
  const appearance = controls.querySelector('#reader-settings');
  const appearanceNext = appearance?.nextSibling;
  const appearanceGroup = appearance?.getAttribute('name');
  controls.insertBefore(openButton, controls.querySelector('#reader-teleprompter') || companionControls);
  const openingError = document.createElement('p');
  openingError.id = 'manuscript-opening-error';
  openingError.className = 'ctl-note warn';
  openingError.setAttribute('role', 'alert');
  openingError.hidden = true;
  const returnStatus = document.createElement('p');
  returnStatus.id = 'manuscript-return-status';
  returnStatus.className = 'ctl-note';
  returnStatus.setAttribute('role', 'status');
  chapters.before(returnStatus);
  returnStatus.hidden = true;
  openButton.after(openingError);
  const section = document.createElement('section'); section.id = 'manuscript-editor'; section.hidden = true;
  section.setAttribute('aria-label', text(13)); chapters.before(section);
  const tools = document.createElement('div'); tools.className = 'manuscript-edit-tools manuscript-editor-toolbar';
  tools.setAttribute('role', 'group');
  tools.setAttribute('aria-label', text(0));
  section.append(tools);
  const historyGroup = document.createElement('div'); historyGroup.className = 'editor-tool-group editor-group-history';
  const formatGroup = document.createElement('div'); formatGroup.className = 'editor-tool-group editor-group-format';
  formatGroup.setAttribute('role', 'group'); formatGroup.setAttribute('aria-label', L('editor_formatting'));
  const versions = document.createElement('details'); versions.id = 'manuscript-versions'; versions.className = 'panel-disclosure';
  const versionsSummary = document.createElement('summary'); versionsSummary.className = 'ctl ctl-sm'; versionsSummary.textContent = L('editor_versions');
  const versionsGroup = document.createElement('div'); versionsGroup.className = 'panel editor-versions-panel';
  const versionActions = document.createElement('div'); versionActions.className = 'row';
  versions.append(versionsSummary, versionsGroup);
  const contextGroup = document.createElement('div'); contextGroup.className = 'editor-tool-group editor-group-context';
  const statusGroup = document.createElement('div'); statusGroup.className = 'editor-tool-group editor-group-status';
  tools.append(historyGroup, formatGroup, contextGroup, versions, statusGroup);
  const formatting = new Map(['bold', 'italic', 'heading', 'scene'].map(name => [name, {}]));
  const writingCommands = {
    bold: {label: L('editor_bold'), help: L('editor_fmt_bold'), shortcut: editorShortcut('B'), run: () => editor.emphasis('bold')},
    italic: {label: L('editor_italic'), help: L('editor_fmt_italic'), shortcut: editorShortcut('I'), run: () => editor.emphasis('italic')},
    heading: {label: L('editor_fmt_h2'), run: () => editor.heading()},
    scene: {label: L('editor_fmt_break'), run: () => editor.insertBreak()},
    undo: {label: text(2), shortcut: editorShortcut('Z'), run: () => editor.undo()},
    redo: {label: text(3), shortcut: redoShortcut, run: () => editor.redo()},
    find: {label: L('editor_find_replace'), shortcut: editorShortcut('F'), run: () => editor.search()},
  };
  function runWritingCommand(command) {
    if (!editor || section.hidden || composing) return;
    editor.focus();
    command.run();
  }
  function writingCommandButton(name, id, label, options) {
    const command = writingCommands[name];
    const control = button(label || command.label, id, event => {
      if (event.currentTarget.getAttribute('aria-disabled') !== 'true') runWritingCommand(command);
    }, command.help || command.label, {
      ...options, shortcut: command.shortcut, accessibleName: command.label,
    });
    const format = formatting.get(name);
    if (format) format.button = control;
    return control;
  }
  function showFormatting(state) {
    for (const [name, {button, item}] of formatting) {
      const {active, available} = state[name];
      button.setAttribute('aria-disabled', String(!available));
      item.setAttribute('aria-disabled', String(!available));
      if (name !== 'scene') {
        button.setAttribute('aria-pressed', String(active));
        item.setAttribute('aria-checked', String(active));
      }
    }
  }
  const formatClass = 'ctl ctl-sm editor-fmt-btn';
  formatGroup.append(
    writingCommandButton('heading', 'manuscript-fmt-h2', 'H2', {className: formatClass}),
    writingCommandButton('bold', 'manuscript-fmt-bold', 'B', {className: formatClass + ' editor-fmt-bold'}),
    writingCommandButton('italic', 'manuscript-fmt-italic', 'I', {className: formatClass + ' editor-fmt-italic'}),
    writingCommandButton('scene', 'manuscript-fmt-break', '—', {className: formatClass}),
  );
  const status = document.createElement('span'); status.id = 'manuscript-save-status'; status.setAttribute('role', 'status');
  const freshness = document.createElement('aside'); freshness.id = 'manuscript-analysis-freshness'; freshness.className = 'status-strip'; freshness.hidden = true; freshness.setAttribute('role', 'status'); const freshnessText = document.createElement('span'); freshnessText.className = 'warn'; freshnessText.textContent = text(14); freshness.append(freshnessText);
  document.body.prepend(freshness);
  const host = document.createElement('div'); host.id = 'manuscript-editor-host'; host.setAttribute('spellcheck', 'false');
  const recoveryDate = new Intl.DateTimeFormat(language, {dateStyle: 'medium', timeStyle: 'medium'});
  const pulse = document.createElement('details'); pulse.className = 'panel-disclosure';
  const pulseSummary = document.createElement('summary');
  pulseSummary.id = 'manuscript-session-pulse'; pulseSummary.textContent = L('editor_pulse_title');
  const pulsePopover = document.createElement('div'); pulsePopover.id = 'manuscript-pulse-popover';
  pulsePopover.setAttribute('aria-live', 'polite');
  pulse.append(pulseSummary, pulsePopover);
  let versionRead = null;
  function cancelVersionRead() {
    versionRead?.abort();
    versionRead = null;
  }
  async function readVersion(action) {
    if (!editor || section.hidden || !versions.open || inflight || versionRead) return;
    const controller = new AbortController();
    const before = generation, revision = snapshot.revision, selected = recovery.value;
    versionRead = controller;
    const isCurrent = () => versionRead === controller && versions.open && !section.hidden &&
      !inflight && generation === before && snapshot.revision === revision && recovery.value === selected;
    try {
      return await action({signal: controller.signal, revision, selected, isCurrent});
    } catch (error) {
      if (isCurrent()) show('error', error.message);
    } finally {
      if (versionRead === controller) versionRead = null;
    }
  }
  function readRecovery(selected, signal) {
    return request('/manuscript-edit?recovery=' + encodeURIComponent(selected), null, {signal});
  }
  // Escape and the native summary both mutate `open`, and toggle events can be coalesced.
  new MutationObserver(records => {
    if (records.some(record => record.oldValue !== null)) cancelVersionRead();
  }).observe(versions, {attributeFilter: ['open'], attributeOldValue: true});
  pulse.addEventListener('toggle', () => {
    if (pulse.open && versions.open && snapshot) refreshPulse();
    else cancelPulse();
  });
  versions.addEventListener('toggle', () => {
    if (!versions.open) {
      pulse.open = false;
      cancelPulse();
    } else if (snapshot) {
      appearance?.removeAttribute('open');
      refreshRecovery().catch(error => show('error', error.message));
    }
  });
  const recovery = document.createElement('select'); recovery.className = 'ctl ctl-sm'; recovery.id = 'manuscript-recovery'; recovery.setAttribute('aria-label', text(8));
  const recoveryNote = document.createElement('p'); recoveryNote.id = 'manuscript-recovery-note'; recoveryNote.className = 'ctl-note';
  recoveryNote.textContent = L('editor_recovery_unsaved');
  const recoverySummary = document.createElement('p'); recoverySummary.id = 'manuscript-recovery-summary'; recoverySummary.className = 'ctl-note';
  const retry = button(text(11), 'manuscript-save', saveDraft, null, {icon: 'save', shortcut: editorShortcut('S'), className: 'ctl ctl-sm primary'});
  const notice = document.createElement('div'); notice.id = 'manuscript-save-notice'; notice.hidden = true;
  const later = button(L('editor_conflict_later'), 'manuscript-conflict-later', () => {
    if (!saveConflict) return;
    saveConflict.deferred = true;
    showConflict();
    editor.focus();
  });
  notice.append(later);
  const undoBtn = writingCommandButton('undo', 'manuscript-undo', null, {icon: 'undo', iconOnly: true});
  const redoBtn = writingCommandButton('redo', 'manuscript-redo', null, {icon: 'redo', iconOnly: true});
  historyGroup.append(undoBtn, redoBtn);
  statusGroup.append(status, retry, closeButton);
  const reload = button(text(1), 'manuscript-reload', () => {if (dirty) download(); location.reload();}, null, {icon: 'rotate-cw'});
  reload.hidden = true;
  const recoverBtn = button(text(9), 'manuscript-recover', () => {
    if (dirty || !recovery.value) return;
    return readVersion(async ({selected, signal, isCurrent}) => {
      const recovered = await readRecovery(selected, signal);
      if (!isCurrent() || dirty) return;
      if (recovered.document !== snapshot.document) throw new Error(L('editor_compare_changed'));
      paused = true; pending = null; editor.replace(recovered.text); dirty = true;
      show('unsaved', text(15)); versions.open = false; editor.focus();
    });
  }, L('editor_review_draft_help'), {icon: 'rotate-ccw'});
  const downloadBtn = button(text(10), 'manuscript-download', download, L('editor_download_draft_help'), {icon: 'download'});
  const recoveryToken = () => recovery.selectedOptions[0]?.dataset.token;
  const discardBtn = button(text(12), 'manuscript-discard', () => {
    const expectedToken = recoveryToken();
    if (!recovery.value || !expectedToken) return;
    return readVersion(async ({selected, isCurrent}) => {
      const manuscript = snapshot.document, identity = projectIdentity();
      const current = () => isCurrent() && snapshot.document === manuscript && projectIdentity() === identity;
      if (!await LixityComponents.confirmAction(text(12) + '?', text(12)) || !current() ||
          recoveryToken() !== expectedToken) return;
      try {
        await request('/manuscript-edit-discard', {document: manuscript, id: selected, expected_token: expectedToken});
      } catch (error) {
        if (!error.conflict) throw error;
        if (current()) show('error', L('editor_recovery_changed'));
      }
      if (current()) await refreshRecovery();
    });
  }, text(12), {icon: 'trash-2'});
  function syncRecoveryActions() {
    const hasSelection = Boolean(recovery.value);
    recoverBtn.hidden = !hasSelection;
    recoverBtn.disabled = dirty;
    discardBtn.hidden = !hasSelection || !recoveryToken();
    recoveryNote.hidden = !hasSelection || !dirty;
    if (recoveryNote.hidden) recovery.removeAttribute('aria-describedby');
    else recovery.setAttribute('aria-describedby', recoveryNote.id);
  }
  recovery.addEventListener('change', () => {
    cancelVersionRead();
    syncRecoveryActions();
  });
  syncRecoveryActions();
  const comparisonWords = [
    'editor_find_replace', 'editor_compare_versions', 'editor_compare_base',
    'editor_compare_current', 'editor_compare_draft', 'editor_compare_use_draft',
    'editor_compare_cancel', 'editor_compare_note', 'editor_compare_changed',
  ].map(L);
  const searchBtn = writingCommandButton('find', 'manuscript-search', null, {icon: 'search'});
  historyGroup.append(searchBtn);
  const comparison = document.createElement('dialog'); comparison.id = 'manuscript-comparison'; comparison.className = 'lixity-modal'; comparison.setAttribute('closedby', 'any'); comparison.setAttribute('aria-label', comparisonWords[1]);
  const comparisonCard = document.createElement('div'); comparisonCard.className = 'modal-card';
  const comparisonHeader = document.createElement('div'); comparisonHeader.className = 'modal-header';
  const comparisonTitle = document.createElement('h2'); comparisonTitle.textContent = comparisonWords[1];
  const comparisonClose = document.createElement('button'); comparisonClose.type = 'button'; comparisonClose.className = 'modal-close'; comparisonClose.textContent = '✕'; comparisonClose.setAttribute('aria-label', comparisonWords[6]); comparisonClose.title = comparisonWords[6];
  const comparisonBody = document.createElement('div'); comparisonBody.className = 'modal-body';
  const comparisonNote = document.createElement('div'); comparisonNote.className = 'comparison-note';
  const historyControls = document.createElement('div');
  historyControls.id = 'manuscript-passage-history';
  historyControls.hidden = true;
  const explanation = document.createElement('p'); explanation.className = 'ctl-note';
  explanation.textContent = comparisonWords[7] + ' ' + L('editor_compare_metrics_reference');
  comparisonNote.append(explanation);
  const metricGuide = document.body.dataset.metricGuide;
  if (metricGuide) {
    const reference = document.createElement('a');
    reference.className = "ctl metric-guide-action";
    reference.href = metricGuide + '#revisions';
    reference.target = '_blank';
    reference.rel = 'noopener noreferrer';
    reference.textContent = L('metric_reference_link');
    comparisonNote.append(reference);
  }
  const comparisonBuffer = document.createElement('details'); comparisonBuffer.className = 'panel-disclosure';
  const comparisonBufferSummary = document.createElement('summary');
  comparisonBufferSummary.id = 'manuscript-comparison-buffer-label';
  comparisonBufferSummary.textContent = L('editor_compare_unsaved_text');
  const comparisonBufferText = document.createElement('textarea'); comparisonBufferText.id = 'manuscript-comparison-buffer';
  comparisonBufferText.className = 'ctl'; comparisonBufferText.readOnly = true; comparisonBufferText.rows = 5;
  comparisonBufferText.setAttribute('aria-labelledby', comparisonBufferSummary.id);
  comparisonBuffer.append(comparisonBufferSummary, comparisonBufferText);
  const comparisonGrid = document.createElement('div'); comparisonGrid.className = 'manuscript-comparison-grid';
  const comparisonFields = ['base','current','draft'].map((name, index) => {
    const label = document.createElement('label');
    const nameLabel = document.createElement('span'); nameLabel.textContent = comparisonWords[index+2];
    const identity = document.createElement('small');
    const summary = document.createElement('small'); summary.className = 'manuscript-compare-metrics';
    const field = document.createElement('textarea'); field.id = 'manuscript-comparison-' + name; field.readOnly = index !== 2;
    label.append(nameLabel,identity,summary,field); comparisonGrid.append(label); return {field,identity,summary,nameLabel};
  });
  const comparisonText = document.createElement('details');
  comparisonText.className = 'panel-disclosure';
  comparisonText.id = 'manuscript-comparison-text';
  const comparisonTextHeading = document.createElement('summary');
  comparisonTextHeading.textContent = L('editor_compare_text_changes');
  const comparisonTextPairs = document.createElement('div');
  comparisonText.append(comparisonTextHeading, comparisonTextPairs);
  const comparisonMetrics = button(L('editor_compare_metrics_measured'), 'manuscript-comparison-metrics', () => {
    const reveal = comparisonMetrics.getAttribute('aria-expanded') === 'false';
    setComparisonMetrics(reveal);
    if (reveal) refreshComparisonMeasurements();
    else cancelComparisonMeasurements();
  });
  comparisonMetrics.hidden = true;
  function setComparisonMetrics(expanded) {
    comparisonMetrics.setAttribute('aria-expanded', String(expanded));
    comparison.classList.toggle('comparison-text-only', !expanded);
  }

  const comparisonTextLimit = 240_000;
  let passageChanges = null;
  let draftCaret = null;
  // Each change holds [starts, ends] for [current, draft].
  const draftEnd = ([, ends]) => ends[1];
  function changeRanges(before, after, offset = 0) {
    if (before.length + after.length > comparisonTextLimit) {
      // Bound the word diff by the changed lines, keeping absolute textarea offsets.
      const limit = Math.min(before.length, after.length);
      let first = 0, last = 0;
      while (first < limit && before[first] === after[first]) first++;
      while (last < limit - first && before[before.length - last - 1] === after[after.length - last - 1]) last++;
      const start = first ? before.lastIndexOf('\n', first - 1) + 1 : 0;
      const newline = before.indexOf('\n', before.length - last);
      const tail = newline < 0 ? 0 : before.length - newline - 1;
      if (before.length + after.length - 2 * (start + tail) > comparisonTextLimit) return null;
      offset += start;
      before = before.slice(start, before.length - tail);
      after = after.slice(start, after.length - tail);
    }
    const parts = window.Diff.diffWordsWithSpace(before, after, {maxEditLength: 512, timeout: 40});
    if (!parts) return null;
    const changes = [];
    const end = [offset, offset];
    let start = null;
    for (const part of parts) {
      if (!part.added && !part.removed) {
        if (start) changes.push([start, end.slice()]);
        start = null;
        end[0] += part.value.length;
        end[1] += part.value.length;
      } else {
        start ??= end.slice();
        end[part.added ? 1 : 0] += part.value.length;
      }
    }
    if (start) changes.push([start, end]);
    return changes;
  }

  function changeExcerpt(value, start, end) {
    const excerpt = document.createElement('code');
    const lineStart = start === 0 ? 0 : value.lastIndexOf('\n', start - 1) + 1;
    const newline = value.indexOf('\n', end);
    const lineEnd = newline < 0 ? value.length : newline;
    const first = Math.max(lineStart, start - 44);
    const last = Math.min(lineEnd, end + 44);
    const mark = document.createElement('mark');
    mark.textContent = start === end ? L('editor_compare_empty_change') :
      value.slice(start, Math.min(start + 200, end)) + (end - start > 200 ? '…' : '');
    excerpt.append((first > lineStart ? '…' : '') + value.slice(first, start), mark,
      value.slice(end, last) + (last < lineEnd ? '…' : ''));
    return excerpt;
  }

  function revealComparisonRange(field, start, end) {
    field.focus({preventScroll: true});
    field.setSelectionRange(start, end);
    if (field.scrollHeight <= field.clientHeight) return;
    // Selection alone does not scroll a textarea. Measure the wrapped prefix
    // at its actual text width without modifying the draft or its undo stack.
    const probe = document.createElement('textarea');
    const style = getComputedStyle(field);
    const width = field.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    probe.style.cssText = 'position:absolute;visibility:hidden;box-sizing:content-box;height:0;min-height:0;overflow:hidden';
    probe.style.width = width + 'px';
    probe.value = field.value.slice(0, start + 1);
    field.after(probe);
    const height = probe.scrollHeight;
    probe.remove();
    field.scrollTop = Math.max(0, height - field.clientHeight / 2);
  }

  function renderTextComparison() {
    comparisonTextPairs.replaceChildren();
    const [base, current, draft] = comparisonFields.map(({field}) => field.value);
    comparisonText.hidden = base === current && current === draft;
    if (comparisonText.hidden || !comparisonText.open) return;
    for (const [left, right] of (historyOrigin ? [[0, 1]] : [[0, 1], [1, 2]])) {
      const fields = [comparisonFields[left].field, comparisonFields[right].field];
      const [before, after] = fields.map(field => field.value);
      if (before === after) continue;
      const changes = right === 2 && passageChanges ? passageChanges : changeRanges(before, after);
      const pair = document.createElement('div');
      pair.className = 'manuscript-comparison-pair';
      pair.setAttribute('role', 'group');
      const title = document.createElement('h4');
      title.id = 'manuscript-comparison-pair-' + left;
      pair.setAttribute('aria-labelledby', title.id);
      title.textContent = `${comparisonFields[left].nameLabel.textContent} → ${comparisonFields[right].nameLabel.textContent}`;
      pair.append(title);
      if (!changes || !changes.length) {
        const note = document.createElement('p');
        note.textContent = L('editor_compare_changes_unavailable');
        pair.append(note);
      } else {
        let index = 0;
        const excerpts = document.createElement('div');
        const counter = document.createElement('span');
        counter.setAttribute('role', 'status');
        const navigation = document.createElement('div');
        navigation.className = 'manuscript-comparison-navigation';
        const move = (label, direction) => {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'ctl';
          button.textContent = L(label);
          button.addEventListener('click', () => {
            if (button.getAttribute('aria-disabled') === 'true') return;
            index += direction;
            if (right === 2) draftCaret = draftEnd(changes[index]);
            showChange();
          });
          return button;
        };
        const previous = move('editor_compare_previous_change', -1);
        const next = move('editor_compare_next_change', 1);
        function showChange() {
          const [starts, ends] = changes[index];
          counter.textContent = L('editor_compare_change_position')
            .replace('{current}', String(index + 1)).replace('{total}', String(changes.length));
          previous.setAttribute('aria-disabled', String(index === 0));
          next.setAttribute('aria-disabled', String(index + 1 === changes.length));
          excerpts.replaceChildren(...fields.map((field, side) => {
            const start = starts[side], end = ends[side];
            const jump = document.createElement('button');
            jump.type = 'button';
            jump.className = 'ctl';
            jump.textContent = comparisonFields[side ? right : left].nameLabel.textContent;
            jump.addEventListener('click', () => {
              revealComparisonRange(field, start, end);
              const padding = parseFloat(getComputedStyle(comparisonBody).scrollPaddingBlockStart) || 0;
              comparisonBody.scrollBy({
                top: field.getBoundingClientRect().top - comparisonBody.getBoundingClientRect().top - padding,
                behavior: 'instant',
              });
            });
            const row = document.createElement('div');
            row.className = 'manuscript-comparison-excerpt';
            row.append(jump, changeExcerpt(field.value, start, end));
            return row;
          }));
        }
        navigation.append(previous, counter, next);
        if (changes.length > 1) pair.append(navigation);
        pair.append(excerpts);
        showChange();
      }
      comparisonTextPairs.append(pair);
    }
  }
  const comparisonChapters = document.createElement('div');
  comparisonChapters.id = 'manuscript-comparison-chapters';
  comparisonChapters.className = 'manuscript-comparison-chapters';
  comparisonChapters.hidden = true;
  let comparisonSnapshot = null, comparisonOriginal = '';
  let historyOrigin = null;
  let comparisonTimer = 0, comparisonRequest = null, comparisonSettings = null;
  const comparisonDirty = () => comparison.open && comparisonFields[2].field.value !== comparisonOriginal;
  async function confirmComparison(question, action) {
    const compared = comparisonSnapshot, draft = comparisonFields[2].field.value;
    const workspace = workspaceGeneration, identity = projectIdentity();
    return await LixityComponents.confirmAction(question, action) && comparison.open &&
      comparisonSnapshot === compared && comparisonFields[2].field.value === draft &&
      workspaceGeneration === workspace && projectIdentity() === identity;
  }
  async function closeComparison() {
    if (!comparison.open) return;
    if (comparisonDirty() && !await confirmComparison(
      L('editor_compare_discard_confirm'), L('research_dossier_changes_discard'))) return;
    comparison.close();
    if (versions.open && !section.hidden) compareBtn.focus({preventScroll: true});
  }
  comparisonClose.addEventListener('click', closeComparison);
  comparison.addEventListener('cancel', event => {event.preventDefault(); closeComparison();});
  comparison.addEventListener('close', () => {
    cancelComparisonMeasurements();
    comparisonMetrics.hidden = true;
    setComparisonMetrics(true);
    if (historyOrigin) {
      const origin = historyOrigin;
      historyOrigin = null;
      historyControls.hidden = true;
      historyControls.replaceChildren();
      comparisonGrid.hidden = false;
      comparisonTitle.textContent = comparisonWords[1];
      comparison.classList.remove('comparison-history');
      comparison.setAttribute('aria-label', comparisonWords[1]);
      comparisonFields[0].nameLabel.textContent = comparisonWords[2];
      comparisonUse.hidden = false;
      comparisonFields[2].field.parentElement.hidden = false;
      if (origin.isConnected) origin.focus({preventScroll:true});
    }
    notifyDesktopDirty();
  });
  const comparisonUse = button(comparisonWords[5], 'manuscript-comparison-use', async () => {
    if (!comparison.open || !editor || section.hidden || !comparisonSnapshot || inflight) return;
    const proposed = comparisonFields[2].field.value;
    if (dirty && editor.text() !== proposed) {
      const before = generation, original = snapshot, revision = snapshot.revision;
      const save = pending, conflict = saveConflict;
      if (!await confirmComparison(L('editor_compare_replace_unsaved'), comparisonWords[5]) ||
          inflight || closing || section.hidden || generation !== before || snapshot !== original ||
          snapshot.revision !== revision || pending !== save || saveConflict !== conflict) return;
    }
    paused = true; pending = null; saveConflict = null; snapshot = comparisonSnapshot; comparisonSnapshot = null;
    editor.replace(proposed); dirty = true;
    // Collapse the preview highlight so typing continues after the change.
    if (draftCaret !== null) editor.selectRange(draftCaret, draftCaret);
    comparison.close(); versions.open = false; show('unsaved', L('editor_pending_changes')); editor.focus();
  }, L('editor_review_draft_help'), {icon: 'check', className: 'ctl primary'});
  const comparisonCancel = button(comparisonWords[6], 'manuscript-comparison-cancel', closeComparison, comparisonWords[6], {icon: 'x', shortcut: 'Escape', className: 'ctl'});
  const comparisonActions = document.createElement('div'); comparisonActions.className = 'modal-footer'; comparisonActions.append(comparisonCancel,comparisonUse);
  comparisonHeader.append(comparisonTitle, comparisonClose);
  comparisonBody.append(historyControls, comparisonNote, comparisonText, comparisonBuffer, comparisonMetrics, comparisonGrid, comparisonChapters);
  comparisonCard.append(comparisonHeader, comparisonBody, comparisonActions);
  comparison.append(comparisonCard); document.body.append(comparison);
  function openReviewComparison(data, origin, currentRevision, reviewedRevision) {
    const unavailable = 'triage_unavailable';
    if (!data?.ok || data.schema_version !== 'lixity-analysis-review-history/1') return unavailable;
    if (data.state === 'revision-unavailable') return 'triage_history_revision_unavailable';
    if (data.state === 'anchor-unavailable') return 'triage_history_anchor_unavailable';
    if (data.state !== 'ready' || data.current_revision !== currentRevision ||
        data.reviewed_revision !== reviewedRevision || !/^[0-9a-f]{64}$/.test(reviewedRevision || '') ||
        typeof data.reviewed_text !== 'string' || typeof data.current_text !== 'string') return unavailable;

    const startLine = data.anchor?.start_line, endLine = data.anchor?.end_line;
    if (!Number.isSafeInteger(startLine) || startLine < 1 ||
        !Number.isSafeInteger(endLine) || endLine < startLine) return unavailable;
    // Keep the line separators used by the source parser to select textarea offsets.
    const parts = data.reviewed_text.split(/([\n\v\f\x1c-\x1e\x85\u2028\u2029])/);
    if (endLine * 2 - 2 >= parts.length) return unavailable;
    const start = parts.slice(0, (startLine - 1) * 2).join('').length;
    const end = start + parts.slice((startLine - 1) * 2, endLine * 2 - 1).join('').length;

    const workbench = LixityWorkbench.state();
    const evidenceOrigin = workbench.surface === 'document' && origin.closest('#analysis-evidence-card');
    if (comparison.open || !section.hidden || workbench.view !== 'analysis' ||
        (workbench.surface !== 'overview' && !evidenceOrigin)) return unavailable;
    prepareHistory(origin, L('triage_history_open'), L('triage_history_reviewed'));
    displayHistory(data, false);
    comparison.showModal();
    const field = comparisonFields[0].field;
    revealComparisonRange(field, start, end);
    field.scrollIntoView({block:'nearest', behavior:'instant'});
    return '';
  }
  function prepareHistory(origin, title, earlier) {
    historyOrigin = origin;
    comparisonSnapshot = null;
    comparison.classList.add('comparison-history');
    comparisonTitle.textContent = title;
    comparison.setAttribute('aria-label', comparisonTitle.textContent);
    comparisonFields[0].nameLabel.textContent = earlier;
    comparisonUse.hidden = true;
    comparisonBuffer.hidden = true;
    comparisonChapters.hidden = true;
    comparisonFields[2].field.parentElement.hidden = true;
    comparisonFields[2].field.value = comparisonOriginal = '';
  }
  function displayHistory(data, expand) {
    comparisonFields[2].field.value = data.current_text;
    comparisonOriginal = data.current_text;
    [data.reviewed_text, data.current_text].forEach((value, index) => {
      comparisonFields[index].field.value = value;
      comparisonFields[index].identity.textContent = (index === 0 ? data.reviewed_revision : data.current_revision).slice(0, 12);
      comparisonFields[index].summary.textContent = '';
    });
    comparisonText.open = expand;
    renderTextComparison();
  }
  function openPassageHistory(panel, origin) {
    if (comparison.open || !section.hidden || !chapters.contains(panel)) return;
    const project = document.body.dataset.manuscriptProjectToken;
    const source = document.body.dataset.manuscriptSourceSha256;
    const hash = panel.dataset.paragraphSha256;
    const params = {project_token:project, source_sha256:source, start_line:panel.dataset.start, paragraph_sha256:hash};
    prepareHistory(origin || panel, L('editor_passage_history'), L('trace_earlier'));
    const revisions = document.createElement('select');
    revisions.className = 'ctl';
    revisions.setAttribute('aria-label', L('trace_revisions'));
    revisions.hidden = true;
    const notice = document.createElement('p');
    notice.setAttribute('role','status');
    historyControls.hidden = false;
    historyControls.replaceChildren(revisions, notice);
    comparison.showModal();
    let serial = 0;
    async function read() {
      const current = ++serial;
      const valid = () => current === serial && comparison.open && notice.isConnected;
      const base = revisions.value;
      comparisonGrid.hidden = comparisonText.hidden = true;
      notice.textContent = L('editor_loading');
      try {
        const query = new URLSearchParams(params);
        if (base) query.set('base', base);
        const result = await request('/analysis-review-history?' + query);
        if (!valid()) return;
        if (result.schema_version !== 'lixity-passage-history/1' || source !== result.current_revision ||
            document.body.dataset.manuscriptProjectToken !== project || document.body.dataset.manuscriptSourceSha256 !== source ||
            panel.dataset.paragraphSha256 !== hash || !chapters.contains(panel) ||
            (base && result.reviewed_revision !== base)) throw new Error();
        if (!base) {
          for (const item of result.revisions) {
            const date = recoveryDate.format(new Date(item.created_at * 1000));
            revisions.add(new Option(date + ' · ' + item.revision.slice(0,8), item.revision));
          }
          revisions.hidden = !revisions.length;
        }
        if (result.state !== 'ready') {
          notice.textContent = L(!revisions.length ? 'trace_nosave' :
            result.state === 'revision-unavailable' ? 'trace_missing' : 'triage_history_anchor_unavailable');
          return;
        }
        notice.textContent = L(result.match === 'exact' ? 'editor_passage_same' : 'editor_passage_position');
        displayHistory(result, true);
        comparisonGrid.hidden = false;
      } catch {
        if (valid()) notice.textContent = L('editor_compare_metrics_stale');
      }
    }
    revisions.onchange = read;
    void read();
  }
  function proposedText(current, buffer, proposal) {
    const {panel, quote, replacement, revision} = proposal;
    if (dirty || buffer !== current.text || current.revision !== revision ||
        revision !== snapshot.revision || !panel.isConnected || !chapters.contains(panel)) {
      throw new Error(L('editor_compare_changed'));
    }
    const span = proposal.number ? current.shared_chapter : panel.dataset;
    if (proposal.number && (span?.number !== proposal.number || span.title !== proposal.title)) return null;
    const start = Number(span.start), end = Number(span.end);
    const lines = buffer.split('\n');
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start || end > lines.length ||
        !quote || lines.slice(start - 1, end).join('\n') !== quote) {
      if (proposal.number) return null;
      throw new Error(L('editor_compare_passage_mismatch'));
    }
    // Only this verified span can differ. Keep textarea offsets absolute even
    // when the same paragraph occurs elsewhere in a book-length manuscript.
    let offset = 0;
    for (let i = 0; i < start - 1; i++) offset += lines[i].length + 1;
    const changes = changeRanges(quote, replacement, offset);
    lines.splice(start - 1, end - start + 1, replacement);
    return {text: lines.join('\n'), changes, offset};
  }
  const compareVersions = (proposal) => readVersion(async ({signal, revision, selected, isCurrent}) => {
    const query = proposal?.number ? '?shared_chapter=' + proposal.number : '';
    const current = await request('/manuscript-edit' + query, null, {signal});
    if (!isCurrent()) return;
    const recovered = selected && !proposal ? await readRecovery(selected, signal) : null;
    if (!isCurrent()) return;
    if (current.document !== snapshot.document || recovered && recovered.document !== snapshot.document) throw new Error(comparisonWords[8]);
    const buffer = editor.text();
    const passage = proposal ? proposedText(current, buffer, proposal) : null;
    if (proposal && !passage) return false;
    const draft = passage?.text ?? recovered?.text ?? buffer;
    passageChanges = passage?.changes ?? null;
    draftCaret = passageChanges?.length ? draftEnd(passageChanges[0]) : passage?.offset ?? null;
    if (proposal && readerPosition.review) readerPosition.review.preview = draft;
    comparisonSnapshot = current;
    comparisonBuffer.open = false;
    comparisonBuffer.hidden = !dirty || Boolean(saveConflict && buffer === draft);
    comparisonBufferText.value = comparisonBuffer.hidden ? '' : buffer;
    comparisonFields[0].field.value = snapshot.text; comparisonFields[0].identity.textContent = revision.slice(0,12);
    comparisonFields[1].field.value = current.text; comparisonFields[1].identity.textContent = current.revision.slice(0,12);
    comparisonFields[2].field.value = draft;
    comparisonFields[2].identity.textContent = recovered ? recovered.revision.slice(0,12) : '';
    comparisonFields[2].identity.hidden = !recovered;
    comparisonOriginal = comparisonFields[2].field.value;
    comparisonSettings = null;
    comparisonFields.forEach(({summary}) => {summary.textContent = L('editor_compare_metrics_loading');});
    comparisonChapters.hidden = true;
    comparisonMetrics.hidden = !saveConflict;
    if (saveConflict) comparisonMetrics.after(comparisonNote);
    else comparisonBody.prepend(comparisonNote);
    setComparisonMetrics(!saveConflict);
    comparisonText.open = Boolean(saveConflict || passageChanges?.length);
    renderTextComparison();
    comparison.showModal();
    if (saveConflict && !selected) versions.open = false;
    refreshComparisonMeasurements();
    if (window.LixityMotion && window.LixityMotion.surface) window.LixityMotion.surface(comparisonGrid);
    if (comparisonText.open && !comparisonText.hidden) {
      comparisonTextHeading.focus({preventScroll: true});
      comparisonTextHeading.scrollIntoView({block:'start', behavior:'instant'});
    } else comparisonCancel.focus();
    return true;
  });
  const compareBtn = button(comparisonWords[1], 'manuscript-compare', () => compareVersions(),
    L('editor_compare_versions_help'), {icon: 'git-compare'});
  versionActions.append(recoverBtn, discardBtn, compareBtn, downloadBtn, reload);
  versionsGroup.append(recovery, recoveryNote, recoverySummary, versionActions, pulse);
  document.addEventListener('click', event => {
    // Save opens Versions for a conflict. Let its comparison request finish.
    if (saveConflict && retry.contains(event.target)) return;
    if (event.target.closest?.('#action-confirmation')) return;
    if (versions.open && !versions.contains(event.target) && !comparison.contains(event.target)) versions.open = false;
  });
  function dockCompanionTools(intoEditor) {
    if (companionControls) {
      if (intoEditor) contextGroup.prepend(companionControls);
      else controls.insertBefore(companionControls, companionNext);
    }
    if (!appearance) return;
    appearance.open = false;
    if (intoEditor) {
      // The writer's appearance disclosure must leave the reader legend open.
      appearance.removeAttribute('name');
      versions.before(appearance);
    } else {
      controls.insertBefore(appearance, appearanceNext);
      if (appearanceGroup) appearance.setAttribute('name', appearanceGroup);
    }
  }
  section.append(notice, host);
  function revealWritingTools() {
    if (section.hidden || document.body.dataset.workspaceView !== 'analysis') return;
    const bounds = tools.getBoundingClientRect();
    const draftBelow = !notice.hidden && bounds.top > 0 && host.getBoundingClientRect().top + 200 > window.innerHeight;
    if (bounds.bottom <= 0 || (bounds.bottom > window.innerHeight && bounds.top > 0) || draftBelow) {
      section.scrollIntoView({block: 'start', behavior: 'instant'});
    }
  }
  function keepFocusedWritingToolsInView() {
    if (section.contains(document.activeElement)) revealWritingTools();
  }
  window.addEventListener('resize', keepFocusedWritingToolsInView, {passive: true});
  if (typeof ResizeObserver === 'function') {
    const observer = new ResizeObserver(keepFocusedWritingToolsInView);
    observer.observe(tools);
    observer.observe(notice);
  }
  const editMenuLabel = L('editor_edit_actions');
  const editMenu = document.createElement('div');
  editMenu.id = 'manuscript-edit-menu';
  editMenu.className = 'manuscript-context-menu';
  editMenu.setAttribute('role', 'menu');
  editMenu.setAttribute('aria-label', editMenuLabel);
  editMenu.hidden = true;
  document.body.append(editMenu);
  const formatLabel = L('editor_format_label');
  const editActions = button(formatLabel, 'manuscript-edit-actions', () => {
    if (!editMenu.hidden) closeEditMenu(true);
    else openEditMenu(editActions.getBoundingClientRect(), editActions);
  }, L('editor_edit_actions_help'), {shortcut: 'Shift+F10'});
  const moreIcon = document.createElement('span');
  moreIcon.className = 'editor-more-icon';
  moreIcon.textContent = '…';
  moreIcon.setAttribute('aria-hidden', 'true');
  const compactFormatLabel = document.createElement('span');
  compactFormatLabel.className = 'editor-tool-label';
  compactFormatLabel.textContent = formatLabel;
  editActions.replaceChildren(moreIcon, compactFormatLabel);
  editActions.setAttribute('aria-haspopup', 'menu');
  editActions.setAttribute('aria-controls', editMenu.id);
  editActions.setAttribute('aria-expanded', 'false');
  versions.before(editActions);
  let editMenuOpener;
  const menuItems = Object.entries(writingCommands).map(([name, command]) => {
    const item = document.createElement('button');
    item.type = 'button';
    item.className = 'ctl';
    item.id = 'manuscript-edit-menu-' + name;
    const format = formatting.get(name);
    const toggle = format && name !== 'scene';
    item.setAttribute('role', toggle ? 'menuitemcheckbox' : 'menuitem');
    if (command.shortcut) item.setAttribute('aria-keyshortcuts', command.shortcut);
    item.tabIndex = -1;
    item.textContent = command.label;
    if (toggle) {
      const check = document.createElement('span');
      check.className = 'editor-format-check';
      check.textContent = '✓';
      check.setAttribute('aria-hidden', 'true');
      item.append(check);
    }
    if (format) format.item = item;
    item.addEventListener('click', () => {
      if (item.getAttribute('aria-disabled') === 'true') return;
      closeEditMenu(false);
      runWritingCommand(command);
    });
    return item;
  });
  editMenu.append(...menuItems);
  function closeEditMenu(restoreFocus) {
    if (editMenu.hidden) return;
    editMenu.hidden = true;
    editActions.setAttribute('aria-expanded', 'false');
    if (restoreFocus && !section.hidden) {
      if (editMenuOpener) editMenuOpener.focus({preventScroll: true});
      else editor.focus();
    }
    editMenuOpener = null;
  }
  function focusEditMenuItem(index) {
    menuItems.forEach((item, i) => {item.tabIndex = i === index ? 0 : -1;});
    menuItems[index].focus();
  }
  function placeEditMenu(anchor) {
    const gutter = 8, gap = 4;
    const visual = window.visualViewport;
    const viewportLeft = visual?.offsetLeft ?? 0, viewportTop = visual?.offsetTop ?? 0;
    const left = Math.max(viewportLeft, LixityComponents.workspaceLeft()) + gutter;
    const top = viewportTop + gutter;
    const right = viewportLeft + (visual?.width ?? document.documentElement.clientWidth) - gutter;
    const bottom = viewportTop + (visual?.height ?? document.documentElement.clientHeight) - gutter;
    editMenu.style.maxWidth = Math.max(0, right - left) + 'px';
    editMenu.style.minWidth = 'min(13rem, ' + editMenu.style.maxWidth + ')';
    editMenu.style.maxHeight = Math.max(0, bottom - top) + 'px';
    const {width, height} = editMenu.getBoundingClientRect();
    const clamp = (x, y) => ({
      x: Math.max(left, Math.min(x, right - width)),
      y: Math.max(top, Math.min(y, bottom - height)),
    });
    const below = anchor.bottom + gap, above = anchor.top - height - gap;
    let position = clamp(anchor.left, below + height <= bottom || anchor.top < (top + bottom) / 2 ? below : above);
    // CodeMirror keeps painting its selection when the toolbar takes focus.
    // Only the parts visible inside the editor's scrollport can be covered.
    const scroller = host.querySelector('.cm-scroller').getBoundingClientRect();
    const fragments = [...host.querySelectorAll('.cm-selectionBackground')].map(mark => {
      const rect = mark.getBoundingClientRect();
      return {
        left: Math.max(rect.left, scroller.left, left), right: Math.min(rect.right, scroller.right, right),
        top: Math.max(rect.top, scroller.top, top), bottom: Math.min(rect.bottom, scroller.bottom, bottom),
      };
    }).filter(rect => rect.left < rect.right && rect.top < rect.bottom);
    const covered = ({x, y}) => fragments.reduce((area, rect) => area +
      Math.max(0, Math.min(rect.right, x + width) - Math.max(rect.left, x)) *
      Math.max(0, Math.min(rect.bottom, y + height) - Math.max(rect.top, y)), 0);
    let overlap = covered(position);
    if (overlap > 0) {
      const selectionTop = Math.min(...fragments.map(rect => rect.top));
      const selectionBottom = Math.max(...fragments.map(rect => rect.bottom));
      const selectionLeft = Math.min(...fragments.map(rect => rect.left));
      const selectionRight = Math.max(...fragments.map(rect => rect.right));
      const candidates = [
        clamp(anchor.left, selectionBottom + gap),
        clamp(anchor.left, selectionTop - height - gap),
        clamp(selectionRight + gap, position.y),
        clamp(selectionLeft - width - gap, position.y),
      ];
      for (const candidate of candidates) {
        const area = covered(candidate);
        if (area < overlap) {
          position = candidate;
          overlap = area;
          if (overlap === 0) break;
        }
      }
    }
    LixityComponents.placeOverlay(editMenu, position.x, position.y);
  }
  function openEditMenu(anchor, opener = null, last = false) {
    if (!editor || section.hidden || composing) return;
    versions.open = false;
    appearance?.removeAttribute('open');
    editMenuOpener = opener;
    editActions.setAttribute('aria-expanded', 'true');
    LixityComponents.measureOverlay(editMenu, () => {
      editMenu.hidden = false;
      placeEditMenu(anchor);
    });
    focusEditMenuItem(last ? menuItems.length - 1 : 0);
  }
  host.addEventListener('contextmenu', event => {
    // The native clipboard menu remains available with Shift+right-click.
    if (!event.target.closest('.cm-content') || event.shiftKey || !editor || composing) return;
    event.preventDefault();
    openEditMenu({left: event.clientX, top: event.clientY, bottom: event.clientY});
  });
  function isEditMenuKey(event) {
    return event.key === 'ContextMenu' || (event.key === 'F10' && event.shiftKey);
  }
  host.addEventListener('keydown', event => {
    if (!isEditMenuKey(event) || event.isComposing || !event.target.closest('.cm-content')) return;
    event.preventDefault();
    const selection = window.getSelection();
    let anchor = host.getBoundingClientRect();
    if (selection?.focusNode && event.target.contains(selection.focusNode)) {
      const caret = document.createRange();
      caret.setStart(selection.focusNode, selection.focusOffset);
      caret.collapse(true);
      if (caret.getClientRects().length) anchor = caret.getBoundingClientRect();
    }
    openEditMenu(anchor);
  });
  editActions.addEventListener('keydown', event => {
    if (!isEditMenuKey(event) && event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    openEditMenu(editActions.getBoundingClientRect(), editActions, event.key === 'ArrowUp');
  });
  editMenu.addEventListener('keydown', event => {
    if (event.key === 'Tab' || event.key === 'Escape') {
      if (event.key === 'Escape') event.preventDefault();
      event.stopPropagation();
      closeEditMenu(true);
      return;
    }
    const current = menuItems.indexOf(document.activeElement);
    let next;
    if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = menuItems.length - 1;
    else if (event.key === 'ArrowDown') next = (current + 1) % menuItems.length;
    else if (event.key === 'ArrowUp') next = (current - 1 + menuItems.length) % menuItems.length;
    else return;
    event.preventDefault();
    event.stopPropagation();
    focusEditMenuItem(next);
  });
  function closeEditMenuOutside(event) {
    if (!editMenu.contains(event.target) && !editActions.contains(event.target)) closeEditMenu(false);
  }
  document.addEventListener('pointerdown', closeEditMenuOutside);
  document.addEventListener('focusin', closeEditMenuOutside);
  document.addEventListener('scroll', event => {
    if (event.target !== editMenu) closeEditMenu(true);
  }, {capture: true, passive: true});
  window.addEventListener('resize', () => closeEditMenu(true));
  document.addEventListener('lixity:workbench-change', () => closeEditMenu(false));
  new MutationObserver(() => {
    if (section.hidden) closeEditMenu(false);
  }).observe(section, {attributeFilter: ['hidden']});
  const css = document.createElement('style'); css.textContent = `
    #manuscript-comparison {width:min(1200px,95vw);max-width:min(1200px,95vw);max-height:min(92dvh,56rem);}
    #manuscript-comparison .modal-card {max-height:min(calc(92dvh - 2px),calc(56rem - 2px));}
    #manuscript-comparison .comparison-note {display:grid;justify-items:start;gap:var(--space-2);}
    #manuscript-comparison .comparison-note a {max-inline-size:100%;white-space:normal;}
    #manuscript-comparison .comparison-note p {margin:0;}
    #manuscript-comparison-text {margin:0;}
    #manuscript-comparison-text[open] > div {margin-block-start:var(--space-2);}
    .manuscript-comparison-pair {min-inline-size:0;border:1px solid var(--line);border-radius:var(--radius-sm);margin-block-end:var(--space-2);padding:var(--separator-space);}
    .manuscript-comparison-pair h4 {font-size:var(--text-small,.875rem);margin:0 0 var(--space-2);overflow-wrap:anywhere;}
    .manuscript-comparison-navigation {display:flex;flex-wrap:wrap;align-items:center;gap:var(--space-2);margin-block-end:var(--space-2);}
    .manuscript-comparison-navigation button[aria-disabled=true] {opacity:.65;cursor:default;}
    .manuscript-comparison-excerpt {display:grid;grid-template-columns:minmax(0,12rem) minmax(0,1fr);align-items:baseline;gap:var(--space-1) var(--space-3);margin-block:var(--space-1);}
    .manuscript-comparison-excerpt code {overflow-wrap:anywhere;white-space:pre-wrap;}
    .manuscript-comparison-excerpt .ctl {white-space:normal;text-align:start;justify-self:start;}
    @media(max-width:480px) {.manuscript-comparison-excerpt {grid-template-columns:minmax(0,1fr);}}
    #manuscript-comparison.comparison-history .comparison-note {display:none;}
    #manuscript-comparison .manuscript-comparison-grid[hidden] {display:none;}
    #manuscript-passage-history select {max-inline-size:100%;}
    #manuscript-comparison.comparison-text-only :is(.comparison-note,.manuscript-comparison-grid small,.manuscript-comparison-chapters) {display:none;}
    #manuscript-comparison-metrics {justify-self:start;align-self:start;}
    #manuscript-comparison.comparison-history .manuscript-comparison-grid {grid-template-columns:repeat(2,minmax(0,1fr));}
    #manuscript-comparison.comparison-history .manuscript-comparison-grid label[hidden] {display:none;}
    @media(max-width:760px) {#manuscript-comparison.comparison-history .manuscript-comparison-grid {grid-template-columns:1fr;}}
    #manuscript-comparison-buffer {inline-size:100%;box-sizing:border-box;}
    .manuscript-comparison-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 var(--space-4);}
    .manuscript-comparison-grid label {display:grid;grid-row:span 4;grid-template-rows:subgrid;min-width:0;font-weight:var(--weight-semibold,600);font-size:var(--text-small,.875rem);}
    .manuscript-comparison-grid small {color:var(--muted);font-family:var(--font-mono);margin-block-start:var(--space-1);}
    .manuscript-comparison-grid .manuscript-compare-metrics {grid-row:3;}
    .manuscript-comparison-grid textarea {grid-row:4;display:block;box-sizing:border-box;width:100%;flex:1 1 auto;min-height:clamp(14rem,42dvh,30rem);margin-block-start:var(--space-4);padding:var(--separator-space);background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:var(--radius-sm);font-family:var(--font-title);font-size:var(--text-body);line-height:var(--line-body);resize:vertical;}
    @media(max-width:760px) {.manuscript-comparison-grid {grid-template-columns:1fr;row-gap:var(--space-2);}.manuscript-comparison-grid label {grid-row:auto;grid-template-rows:auto;}.manuscript-comparison-grid :is(textarea,.manuscript-compare-metrics) {grid-row:auto;}.manuscript-comparison-grid textarea {min-height:clamp(9rem,22dvh,15rem);}}
    #manuscript-analysis-freshness {position:relative;z-index:20;margin:0;padding:.2rem .5rem;background:transparent;border:0;box-shadow:none;font-size:var(--text-note,.8125rem);color:var(--muted);}
    #manuscript-analysis-freshness[hidden] {display:none;}
    #manuscript-editor {container:editor-tools / inline-size;min-width:0;padding:4px 0 24px;width:100%;}
    .manuscript-edit-tools {display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:0;}
    .manuscript-editor-toolbar {position:sticky;top:0;z-index:14;flex-wrap:nowrap;gap:6px;padding:5px 8px;margin-bottom:14px;background:color-mix(in srgb,var(--surface) 92%,transparent);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid var(--line);border-radius:var(--radius-sm,8px);box-shadow:var(--shadow);box-sizing:border-box;max-width:100%;}
    .editor-tool-group {display:inline-flex;align-items:center;gap:4px;min-width:0;flex:0 1 auto;}
    .editor-group-history,.editor-group-format {flex-shrink:0;}
    .editor-group-context {padding-inline-start:var(--space-2);border-inline-start:1px solid var(--line);}
    .editor-group-context:not(:has(> :not([hidden]))) {display:none;}
    #manuscript-versions > summary {min-block-size:2rem;gap:var(--space-2);padding:var(--space-1) var(--space-2);white-space:nowrap;}
    .editor-versions-panel {position:absolute;inset-block-start:calc(100% + var(--space-1));inset-inline-end:0;width:min(27rem,100%);margin:0;display:grid;gap:var(--space-2);max-height:60dvh;overflow:auto;}
    /* A fixed appearance panel needs to escape the toolbar's filter box. */
    .manuscript-editor-toolbar:has(#reader-settings[open]) {background:var(--surface);backdrop-filter:none;-webkit-backdrop-filter:none;}
    .manuscript-editor-toolbar #reader-settings > summary {min-block-size:2rem;padding-block:var(--space-1);white-space:nowrap;}
    .manuscript-editor-toolbar .reader-shortcuts {display:none;}
    .manuscript-editor-toolbar .editor-versions-panel button.ctl {white-space:normal;text-align:start;line-height:var(--line-control);}
    #manuscript-recovery-note {margin:0;}
    #manuscript-recovery-summary {margin:0;font-variant-numeric:tabular-nums;}
    .editor-group-status {margin-inline-start:auto;padding-inline-start:6px;gap:6px;}
    .editor-group-status > button {flex-shrink:0;}
    .manuscript-editor-toolbar .reader-controls {display:inline-flex;align-items:center;flex-basis:auto;gap:4px;}
    .manuscript-editor-toolbar button.ctl {padding:.25rem .5rem;min-height:2rem;white-space:nowrap;}
    .manuscript-editor-toolbar button.editor-icon-only .editor-tool-label {display:none;}
    .manuscript-editor-toolbar button.editor-icon-only {padding-inline:.45rem;min-width:2rem;justify-content:center;}
    .manuscript-editor-toolbar button.ctl:not(.primary) {border-color:transparent;background:transparent;}
    .manuscript-editor-toolbar button.ctl:not(.primary):hover {background:var(--surface-hover);border-color:var(--line);color:var(--fg);}
    #manuscript-save-status {min-width:0;flex:0 1 auto;font-size:var(--text-micro,.8125rem);color:var(--muted);padding:3px 10px;border-radius:var(--radius-pill,999px);background:var(--surface-raised,var(--bg));border:1px solid var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:12rem;}
    #manuscript-save-status[data-state=saved] {color:var(--status-success-fg,var(--present-ink));background:var(--status-success-bg,var(--present-light));border-color:var(--status-success-border,transparent);}
    #manuscript-save-notice:not([hidden]) {display:flex;align-items:center;flex-wrap:wrap;gap:var(--space-2);margin-block-end:var(--space-3);padding:var(--space-2) var(--space-3);border:1px solid color-mix(in srgb,var(--flag) 30%,transparent);border-radius:var(--radius-sm);background:var(--flag-light);}
    #manuscript-save-notice #manuscript-save-status {flex:1 1 26rem;max-width:none;white-space:normal;overflow-wrap:anywhere;overflow:visible;padding:0;border:0;background:transparent;color:var(--fg);font-size:var(--text-small);line-height:var(--line-body);}
    #manuscript-save-notice button.ctl {white-space:normal;overflow-wrap:anywhere;max-inline-size:100%;}
    #manuscript-save[data-compare] .reader-control-icon {display:none;}
    #manuscript-recovery {width:100%;min-width:0;}
    .manuscript-editor-toolbar button.editor-fmt-btn {min-width:2rem;padding-inline:.45rem;font-size:var(--text-note);font-weight:var(--weight-strong);}
    .manuscript-editor-toolbar button.editor-fmt-italic {font-style:italic;font-family:var(--font-title,serif);}
    .manuscript-editor-toolbar button.editor-fmt-btn[aria-pressed=true] {color:var(--accent);border-color:var(--accent);background:var(--accent-light);box-shadow:inset 0 -2px currentColor;}
    .manuscript-editor-toolbar button.editor-fmt-btn[aria-disabled=true],#manuscript-edit-menu button[aria-disabled=true] {color:var(--muted);cursor:default;}
    #manuscript-edit-actions .editor-tool-label {display:none;}
    #manuscript-edit-menu .editor-format-check {margin-inline-start:auto;visibility:hidden;color:var(--accent);}
    #manuscript-edit-menu [aria-checked=true] .editor-format-check {visibility:visible;}
    .manuscript-editor-toolbar .editor-group-format {padding-inline-start:6px;border-inline-start:1px solid var(--line);}
    #manuscript-save-status[data-state="saved"] {background:transparent!important;border-color:transparent!important;color:var(--muted)!important;font-weight:400!important;box-shadow:none!important;}
    #manuscript-editor-host {--writing-gutter:clamp(.75rem,4vw,2rem);font-family:var(--font-title);font-size:var(--reader-font-size,var(--text-subhead));min-width:0;max-inline-size:min(100%,calc(var(--reader-measure,68ch) + 2 * var(--writing-gutter)));margin:0 auto;overflow:hidden;border-radius:var(--radius-lg,16px);box-shadow:0 6px 24px rgba(0,0,0,.05);}
    #manuscript-pulse-popover {padding:var(--space-2);font-size:var(--text-small);color:var(--muted);overflow-wrap:anywhere;}
    #manuscript-pulse-popover svg {display:block;margin-block-start:var(--space-2);color:var(--accent);max-inline-size:100%;}
    .manuscript-compare-metrics {font-weight:400;color:var(--muted);margin-top:2px;}
    .manuscript-comparison-chapters {margin-top:var(--space-3,12px);padding-top:var(--space-3,12px);border-top:1px solid var(--line);font-size:var(--text-small,.875rem);}
    .manuscript-comparison-chapters h3 {margin:0 0 6px;font-size:var(--text-small,.875rem);font-weight:var(--weight-semibold,600);}
    .manuscript-comparison-chapters ul {margin:4px 0 0;padding-inline-start:18px;display:grid;gap:4px;}
    .manuscript-comparison-chapters li {color:var(--fg);}
    .manuscript-comparison-chapters li small {color:var(--muted);margin-inline-start:6px;}
    #manuscript-editor-host .cm-line.lixity-session-edited {box-shadow:inset 2px 0 0 var(--accent,#2f5aa8);}
    @media (forced-colors: active) {
      #manuscript-editor-host .cm-selectionBackground {forced-color-adjust:none;background:transparent;outline:1px solid Highlight;outline-offset:-1px;}
    }
    @media (prefers-reduced-motion: reduce) {
      #manuscript-editor-host .cm-cursorLayer {animation:none;}
    }
    @container editor-tools (max-width: 76rem) {
      .manuscript-editor-toolbar #reader-settings .reader-control-label {display:none;}
    }
    @container editor-tools (max-width: 60rem) {
      #manuscript-search .editor-tool-label,
      .manuscript-editor-toolbar #workspace-reader-toggle .reader-control-label {display:none;}
      #manuscript-search,
      .manuscript-editor-toolbar #workspace-reader-toggle {padding-inline:.45rem;min-width:2rem;justify-content:center;}
      .manuscript-editor-toolbar #manuscript-save .editor-tool-label,
      .manuscript-editor-toolbar #manuscript-close .reader-control-label {display:none;}
      #manuscript-save,.manuscript-editor-toolbar #manuscript-close {padding-inline:.45rem;min-width:2rem;justify-content:center;}
      .editor-tool-group {gap:var(--space-1);}
      .manuscript-editor-toolbar .editor-group-format,.editor-group-context,.editor-group-status {padding-inline-start:var(--space-1);}
      #manuscript-save-status {padding-inline:var(--space-1);}
    }
    @container editor-tools (max-width: 48rem) {
      #manuscript-save-notice #manuscript-save-status {flex-basis:100%;}
    }
    @container editor-tools (max-width: 42rem) {
      .manuscript-editor-toolbar .editor-tool-group > button,
      .manuscript-editor-toolbar .editor-tool-group .reader-controls > button {min-inline-size:2rem;padding-inline:var(--space-1);}
      #manuscript-versions > summary {gap:var(--space-1);padding-inline:var(--space-1);}
      #manuscript-save-status[data-state=saved] {flex-shrink:0;}
    }
    @container editor-tools (max-width: 36rem) {
      .manuscript-editor-toolbar {flex-wrap:wrap;}
      .editor-tool-group {flex-wrap:wrap;flex-shrink:1;max-width:100%;}
      .editor-group-context {padding-inline-start:0;border-inline-start:0;}
      .editor-group-status {flex:1 1 100%;margin-inline-start:0;padding-inline-start:0;}
      .editor-group-status:has(#manuscript-close:only-child) {flex:0 0 auto;}
      #manuscript-save-status {flex:1 1 0;max-inline-size:none;white-space:normal;overflow-wrap:anywhere;}
      #manuscript-save-status[data-state=saved] {flex-shrink:1;}
    }
    @container editor-tools (max-width: 24rem) {
      /* Editing actions exposes these commands when the direct buttons no longer fit. */
      .manuscript-editor-toolbar:has(#manuscript-edit-actions) :is(.editor-group-history,.editor-group-format) {display:none;}
      .manuscript-editor-toolbar #manuscript-edit-actions .editor-tool-label {display:inline;}
      .manuscript-editor-toolbar #manuscript-edit-actions .editor-more-icon {display:none;}
      .manuscript-editor-toolbar:has(#manuscript-versions[open]) {position:relative;}
      #manuscript-versions[open] {flex:1 1 100%;min-inline-size:0;}
      .editor-versions-panel {position:static;box-sizing:border-box;inline-size:100%;margin-block-start:var(--space-2);}
    }
    @container editor-tools (max-width: 16rem) {
      .manuscript-editor-toolbar .reader-segmented {grid-auto-flow:row;}
    }
    @media(max-width:600px) {
      .manuscript-editor-toolbar button.ctl, #manuscript-versions > summary, .manuscript-editor-toolbar #reader-settings > summary {min-height:2.75rem;}
      #manuscript-comparison {width:calc(100vw - 16px);max-width:calc(100vw - 16px);}
    }
    body.manuscript-writing #chapters,body.manuscript-writing #text-search,body.manuscript-writing .toolbar {display:none!important;}
    body.manuscript-writing #manuscript-reader-controls {display:none!important;}
    body.workbench-overview #manuscript-write, body.reader-focus #manuscript-write {display:none!important;}
  `; document.head.append(css);
  const hasUnsavedDraft = () => Boolean(dirty || inflight || sharedDirty);
  const hasUnsavedText = () => hasUnsavedDraft() || comparisonDirty();
  let desktopDirtyState, desktopDirtyRequest, desktopDirtyRetryTimer = 0, desktopDirtyRetries = 0;
  function notifyDesktopDirty(isRetry) {
    const bridge = window.lixityDesktop;
    const next = hasUnsavedText();
    if (!bridge || typeof bridge.setDirtyState !== 'function' || desktopDirtyState === next || desktopDirtyRequest) return;
    if (!isRetry) desktopDirtyRetries = 0;
    if (desktopDirtyRetryTimer) { clearTimeout(desktopDirtyRetryTimer); desktopDirtyRetryTimer = 0; }
    const failed = () => {
      desktopDirtyRequest = null;
      desktopDirtyState = undefined;
      if (desktopDirtyRetries < 3) {
        desktopDirtyRetries += 1;
        desktopDirtyRetryTimer = setTimeout(() => {
          desktopDirtyRetryTimer = 0;
          notifyDesktopDirty(true);
        }, 250 * desktopDirtyRetries);
      } else {
        window.LixityLog?.warn('Desktop editor dirty state sync failed');
      }
    };
    try {
      desktopDirtyState = next;
      desktopDirtyRequest = Promise.resolve(bridge.setDirtyState({unsavedEditor: next})).then(() => {
        desktopDirtyRequest = null;
        desktopDirtyRetries = 0;
        notifyDesktopDirty();
      }, failed);
    } catch (_) { failed(); }
  }
  function show(state, message) {
    freshness.hidden = !dirty && (!snapshot || snapshot.revision === document.body.dataset.manuscriptSourceSha256);
    const changed = lastState !== state;
    lastState = state;
    if (changed) {
      status.dataset.state = state;
      const needsAttention = state === 'conflict' || state === 'error';
      if (needsAttention !== !notice.hidden) {
        notice.hidden = !needsAttention;
        (needsAttention ? notice : statusGroup).prepend(status, retry);
      }
      retry.toggleAttribute('data-compare', Boolean(saveConflict));
      setButtonLabel(retry, saveConflict ? comparisonWords[1] : text(11));
    }
    later.hidden = !saveConflict || saveConflict.deferred;
    if (status.textContent !== message) status.textContent = message;
    if (changed && window.LixityMotion && window.LixityMotion.status) window.LixityMotion.status(status);
    retry.hidden = state === 'saved' || state === 'saving';
    reload.hidden = !paused;
    syncRecoveryActions();
    notifyDesktopDirty();
  }
  function showConflict() {
    const retained = generation === saveConflict.generation && Array.from(recovery.options).some(
      option => option.dataset.kind === 'draft' && option.value === saveConflict.operation);
    show('conflict', saveConflict.deferred ? L('editor_conflict_paused') : retained ? text(7) : L('editor_conflict_compare'));
  }
  let pulseRequest = null;
  let sessionBaselineLines = [];
  let gutterRaf = 0;
  function markEditedLines() {
    gutterRaf = 0;
    if (!editor || !sessionBaselineLines.length) return;
    const currentLines = editor.text().split('\n');
    const domLines = host.querySelectorAll('.cm-content > .cm-line');
    domLines.forEach((node, idx) => {
      // Match rendered lines against session baseline to highlight modified paragraphs subtly.
      const txt = node.textContent || '';
      const changed = idx < currentLines.length && currentLines[idx] !== sessionBaselineLines[idx] && txt === currentLines[idx];
      node.classList.toggle('lixity-session-edited', changed);
    });
  }
  function scheduleGutterMark() {
    if (!gutterRaf) gutterRaf = requestAnimationFrame(markEditedLines);
  }
  function fmtNum(v, digits) {
    if (v === null || v === undefined || Number.isNaN(v)) return '–';
    return Number(v).toLocaleString(language, {minimumFractionDigits: digits, maximumFractionDigits: digits});
  }
  function fmtPercent(value, digits) {
    return (value / 100).toLocaleString(language, {
      style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
  }
  function formatMetricsLine(snap, deltas) {
    if (!snap) return '';
    const parts = [fmtNum(snap.words, 0) + ' ' + L(snap.words === 1 ? 'words_one' : 'words')];
    if (visibleChange(deltas?.words, 0)) {
      parts[0] += ' (Δ ' + formatSigned(deltas.words, 0) + ')';
    }
    if (snap.asl !== null && snap.asl !== undefined) {
      let aslPart = L('measurement_words_per_sentence') + ' ' + fmtNum(snap.asl, 1);
      if (visibleChange(deltas?.asl, 1)) {
        aslPart += ' (Δ ' + formatSigned(deltas.asl, 1) + ')';
      }
      parts.push(aslPart);
    }
    if (snap.dialogue_ratio !== null && snap.dialogue_ratio !== undefined) {
      let dialoguePart = L('editor_pulse_dialogue') + ' ' + fmtPercent(snap.dialogue_ratio, 0);
      if (visibleChange(deltas?.dialogue_ratio, 1)) {
        dialoguePart += ' (Δ ' + percentagePointChange(deltas.dialogue_ratio) + ')';
      }
      parts.push(dialoguePart);
    }
    if (snap.length_entropy !== null && snap.length_entropy !== undefined) {
      let entPart = L('editor_pulse_entropy') + ' ' + fmtNum(snap.length_entropy, 2);
      if (visibleChange(deltas?.length_entropy, 2)) {
        entPart += ' (Δ ' + formatSigned(deltas.length_entropy, 2) + ')';
      }
      parts.push(entPart);
    }
    if (snap.sticky_pct !== null && snap.sticky_pct !== undefined) {
      let stickyPart = L('editor_pulse_sticky') + ' ' + fmtPercent(snap.sticky_pct, 1);
      if (visibleChange(deltas?.sticky_pct, 1)) {
        stickyPart += ' (Δ ' + percentagePointChange(deltas.sticky_pct) + ')';
      }
      parts.push(stickyPart);
    }
    if (snap.indirect_speech_per_1000 !== null && snap.indirect_speech_per_1000 !== undefined) {
      let indPart = L('editor_pulse_indirect') + ' ' + fmtNum(snap.indirect_speech_per_1000, 1);
      if (visibleChange(deltas?.indirect_speech_per_1000, 1)) {
        indPart += ' (Δ ' + formatSigned(deltas.indirect_speech_per_1000, 1) + ')';
      }
      parts.push(indPart);
    }
    return parts.join(' · ');
  }
  function formatChapterDelta(ch) {
    const {words_delta: words, asl_delta: average, dialog_pct_delta: dialogue} = chapterChanges(ch);
    return [
      words && words + ' ' + L(Math.abs(ch.words_delta) === 1 ? 'words_one' : 'words'),
      average && L('measurement_words_per_sentence') + ' Δ ' + average,
      dialogue && L('editor_pulse_dialogue') + ' Δ ' + dialogue,
    ].filter(Boolean).join(' · ');
  }
  function renderComparisonResults(data) {
    const m = (data && data.measurements) || {};
    const b2c = data && data.base_to_current ? data.base_to_current.deltas : null;
    const c2d = data && data.current_to_draft ? data.current_to_draft.deltas : null;
    const pairs = [
      [m.base, null],
      [m.current, b2c],
      [m.draft, c2d],
    ];
    comparisonFields.forEach(({summary}, index) => {
      const [metrics, deltas] = pairs[index];
      summary.textContent = metrics
        ? L('editor_compare_metrics_measured') + ' · ' + formatMetricsLine(metrics, deltas)
        : L('editor_compare_metrics_unavailable');
    });
    const diffKey = data && data.primary_diff;
    const diff = diffKey && data[diffKey] ? data[diffKey] : null;
    comparisonChapters.replaceChildren();
    if (!diff || !Array.isArray(diff.chapter_deltas) || !diff.chapter_deltas.length) {
      comparisonChapters.hidden = true;
      return;
    }
    const matched = diff.chapter_deltas.filter(ch => ch.match_status === 'matched' && (ch.changed || ch.text_changed === null));
    const {ambiguous, unmatched} = diff.chapter_matching || {};
    if (!matched.length && !ambiguous && !unmatched) {
      comparisonChapters.hidden = true;
      return;
    }
    const heading = document.createElement('h3');
    const [from, to] = diffKey === 'base_to_current' ? [2, 3] : [3, 4];
    heading.textContent = `${L('editor_compare_chapters_heading')} · ${comparisonWords[from]} → ${comparisonWords[to]}`;
    comparisonChapters.append(heading);
    if (matched.length) {
      const list = document.createElement('ul');
      matched.forEach(ch => {
        const li = document.createElement('li');
        const numText = ch.base_num && ch.base_num !== ch.num
          ? `${ch.base_num} → ${ch.num}`
          : String(ch.num);
        const titlePart = ch.title ? ` · ${ch.title}` : '';
        const strong = document.createElement('strong');
        strong.textContent = `${L('chapter')} ${numText}${titlePart}`;
        li.append(strong);
        const textStatus = ch.text_changed == null ? 'unknown' : ch.text_changed ? 'changed' : 'unchanged';
        const deltaText = [L('revision_text_' + textStatus),
          L('revision_metrics_' + (ch.metrics_changed ? 'changed' : 'unchanged')), formatChapterDelta(ch)].filter(Boolean).join(' · ');
        if (deltaText) {
          const detail = document.createElement('small');
          detail.textContent = deltaText;
          li.append(detail);
        }
        list.append(li);
      });
      comparisonChapters.append(list);
    }
    if (ambiguous) {
      const noteEl = document.createElement('p');
      noteEl.className = 'ctl-note';
      noteEl.textContent = L('editor_compare_chapters_unclear');
      comparisonChapters.append(noteEl);
    }
    if (unmatched) {
      const noteEl = document.createElement('p');
      noteEl.className = 'ctl-note';
      noteEl.textContent = L('editor_compare_chapters_unmatched');
      comparisonChapters.append(noteEl);
    }
    comparisonChapters.hidden = false;
  }
  function cancelComparisonMeasurements() {
    clearTimeout(comparisonTimer);
    if (comparisonRequest) comparisonRequest.abort();
    comparisonRequest = null;
  }
  async function refreshComparisonMeasurements() {
    if (!comparison.open || !comparisonSnapshot || comparisonMetrics.getAttribute('aria-expanded') === 'false') return;
    const controller = new AbortController();
    comparisonRequest = controller;
    try {
      const data = await request('/manuscript-compare', {
        document: comparisonSnapshot.document,
        revision: comparisonSnapshot.revision,
        settings_sha256: comparisonSettings,
        base_text: comparisonFields[0].field.value,
        draft_text: comparisonFields[2].field.value,
      }, {signal: controller.signal});
      if (comparisonRequest !== controller || !comparison.open) return;
      comparisonSettings = data.settings_sha256;
      renderComparisonResults(data);
    } catch (error) {
      if (comparisonRequest !== controller || !comparison.open) return;
      comparisonFields.forEach(({summary}) => {
        summary.textContent = L(error.conflict ? 'editor_compare_metrics_stale' : 'editor_compare_metrics_unavailable');
      });
      comparisonChapters.hidden = true;
    } finally {
      if (comparisonRequest === controller) comparisonRequest = null;
    }
  }
  comparisonText.addEventListener('toggle', () => {
    if (comparisonText.open && !comparisonTextPairs.childElementCount) renderTextComparison();
  });
  comparisonFields[2].field.addEventListener('blur', event => {
    draftCaret = event.target.selectionEnd;
  });
  comparisonFields[2].field.addEventListener('input', () => {
    if (!comparison.open || !comparisonSnapshot) return;
    passageChanges = null;
    notifyDesktopDirty();
    renderTextComparison();
    cancelComparisonMeasurements();
    comparisonFields[2].summary.textContent = L('editor_compare_metrics_loading');
    comparisonChapters.hidden = true;
    comparisonTimer = setTimeout(refreshComparisonMeasurements, 300);
  });
  function renderSparklineSvg(revisions) {
    if (!revisions || revisions.length < 2) return '';
    const w = 220, h = 40, pad = 4;
    const vals = revisions.map(r => Number(r.words || 0));
    const min = Math.min(...vals), max = Math.max(...vals);
    const span = max - min || 1;
    const pts = vals.map((v, i) => {
      const x = pad + (i / (vals.length - 1)) * (w - pad * 2);
      const y = h - pad - ((v - min) / span) * (h - pad * 2);
      return x.toFixed(1) + ',' + y.toFixed(1);
    }).join(' ');
    return '<svg width="220" height="40" viewBox="0 0 220 40" aria-hidden="true">' +
      '<polyline fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="' + pts + '"/>' +
      '</svg>';
  }
  function cancelPulse() {
    pulseRequest?.abort();
    pulseRequest = null;
  }
  async function refreshPulse() {
    cancelPulse();
    const controller = new AbortController();
    pulseRequest = controller;
    const {document: documentId, revision} = snapshot;
    const isCurrent = () => pulseRequest === controller && pulse.open && versions.open &&
      snapshot.document === documentId && snapshot.revision === revision;
    pulsePopover.textContent = L('editor_compare_metrics_loading');
    try {
      const [deltaRes, tlRes] = await Promise.all([
        request('/manuscript-delta', null, {signal: controller.signal}),
        request('/manuscript-timeline?limit=14', null, {signal: controller.signal}),
      ]);
      if (!isCurrent()) return;
      if (deltaRes.document !== documentId || tlRes.document !== documentId ||
          deltaRes.current?.revision !== revision || !Array.isArray(tlRes.revisions)) {
        pulsePopover.textContent = L('editor_compare_metrics_stale');
        return;
      }
      const revisions = tlRes.revisions;
      const values = document.createElement('p');
      values.textContent = formatMetricsLine(deltaRes.current, deltaRes.has_baseline ? deltaRes.deltas : null);
      const since = deltaRes.has_baseline ? baselineLabel(deltaRes.base) : '';
      if (since) values.append(' · ' + since);
      const head = document.createElement('div');
      head.textContent = L('editor_pulse_title') + ' (' + fmtNum(revisions.length, 0) + ' ' + L('editor_pulse_revisions') + ')';
      pulsePopover.replaceChildren(values, head);
      if (revisions.length >= 2) {
        const chart = document.createElement('div');
        chart.innerHTML = renderSparklineSvg(revisions);
        pulsePopover.append(chart);
      } else if (revisions.length === 1) {
        const noteEl = document.createElement('div');
        noteEl.textContent = L('editor_pulse_baseline');
        pulsePopover.append(noteEl);
      }
    } catch (_) {
      if (isCurrent()) pulsePopover.textContent = L('editor_compare_metrics_unavailable');
    } finally {
      if (pulseRequest === controller) pulseRequest = null;
    }
  }
  async function request(path, payload, {signal} = {}) {
    const options = payload ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)} : {};
    const response = await window.LixityComponents.request(api + path, {...options, signal});
    const data = await response.json();
    if (!response.ok || !data.ok) {
      const error = new Error(data.message || text(6));
      error.conflict = response.status === 409;
      error.recoveryFull = response.status === 400 && data.code === 'recovery-full';
      throw error;
    }
    return data;
  }
  function changes() {
    generation++;
    dirty = true;
    if (saveConflict) showConflict();
    else show('unsaved', L('editor_pending_changes'));
    scheduleGutterMark();
    scheduleSave();
  }
  function scheduleSave() {
    if (paused || composing) return;
    clearTimeout(timer); timer = setTimeout(flush, 800);
    if (!maximum) maximum = setTimeout(flush, 4000);
  }
  host.addEventListener('compositionstart', () => {
    composing = true;
    clearTimeout(timer); clearTimeout(maximum); maximum = null;
  }, true);
  host.addEventListener('compositionend', () => {
    composing = false;
    if (dirty) scheduleSave();
  }, true);
  function saveDraft() {
    if (composing || comparison.open) return;
    if (saveConflict) {
      // A rejected revision needs review. A transport failure still retries the same operation.
      cancelVersionRead();
      recovery.value = '';
      syncRecoveryActions();
      if (!versions.open) versions.open = true;
      return compareVersions();
    }
    paused = false;
    return flush();
  }
  function flush() {
    if (inflight) return inflight;
    clearTimeout(timer); clearTimeout(maximum); maximum = null;
    if (!editor || !dirty || paused || composing) return;
    if (!pending) pending = {document: snapshot.document, revision: snapshot.revision,
      operation: crypto.randomUUID().replaceAll('-', ''), text: editor.text()};
    inflight = save(pending);
    show('saving', text(4));
    return inflight;
  }
  async function save(sent) {
    try {
      const result = await request('/manuscript-edit', sent);
      snapshot.revision = result.revision; snapshot.text = sent.text; pending = null; dirty = editor.text() !== sent.text;
      show(dirty ? 'unsaved' : 'saved', dirty ? L('editor_pending_changes') : text(5));
      if (versions.open && pulse.open) refreshPulse();
    } catch (error) {
      paused = true;
      if (error.conflict || error.recoveryFull) pending = null;
      if (error.conflict) {
        // Confirm this exact operation in recovery before claiming the editor text is backed up.
        saveConflict = {operation: sent.operation, generation: editor.text() === sent.text ? generation : -1, deferred: false};
        showConflict();
      } else if (error.recoveryFull) {
        versions.open = true;
        show('error', L('editor_recovery_full'));
      } else {
        show('error', text(6) + ': ' + error.message);
      }
      // Keep the primary save error visible and retain the last recovery list.
      refreshRecovery().catch(() => window.LixityLog?.warn('Recovery refresh failed after save error'));
    }
    finally {
      inflight = null;
      document.dispatchEvent(new CustomEvent('lixity:editor-saved', {detail: {dirty: dirty}}));
      notifyDesktopDirty();
      if (dirty) scheduleSave();
    }
  }
  function download() {
    if (!editor) return;
    const blob = new Blob([editor.text()], {type: 'text/markdown;charset=utf-8'});
    if (window.LixityComponents && typeof window.LixityComponents.downloadBlob === 'function') {
      window.LixityComponents.downloadBlob(blob, 'manuscript-draft.md', 1000);
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'manuscript-draft.md'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function recoverySize(bytes) {
    if (typeof bytes !== 'number') return '';
    const unit = bytes < 1e6 ? 'kilobyte' : 'megabyte';
    return new Intl.NumberFormat(language, {
      style: 'unit', unit, unitDisplay: 'short', maximumFractionDigits: 1,
    }).format(bytes / (unit === 'kilobyte' ? 1e3 : 1e6));
  }
  function renderRecoverySummary(summary) {
    if (!summary || summary.state !== 'available') {
      recoverySummary.hidden = true; recoverySummary.textContent = '';
      return;
    }
    recoverySummary.textContent = L('editor_recovery_store')
      .replace('{drafts}', String(summary.drafts))
      .replace('{versions}', String(summary.versions))
      .replace('{documents}', String(summary.documents))
      .replace('{size}', recoverySize(summary.bytes));
    recoverySummary.hidden = false;
  }
  function showRecovery(current) {
    const selected = recovery.value;
    recovery.replaceChildren(new Option(text(16), ''));
    current.recovery.forEach(row => {
      const name = row.kind === 'draft' ? L('editor_compare_draft') : text(8);
      const option = new Option(name + ' · ' + recoveryDate.format(new Date(row.created * 1000)) + ' · ' + row.id.slice(0, 8), row.id);
      option.dataset.kind = row.kind;
      if (typeof row.token === 'string') option.dataset.token = row.token;
      recovery.append(option);
      if (row.id === selected) recovery.value = selected;
    });
    renderRecoverySummary(current.recovery_store);
    syncRecoveryActions();
    if (saveConflict && lastState === 'conflict') showConflict();
  }
  let recoveryRefresh = null;
  async function refreshRecovery() {
    recoveryRefresh?.abort();
    const controller = new AbortController();
    recoveryRefresh = controller;
    const requestedDocument = snapshot?.document;
    try {
      const current = await request('/manuscript-edit', null, {signal: controller.signal});
      if (recoveryRefresh === controller && snapshot?.document === requestedDocument &&
          current.document === requestedDocument) showRecovery(current);
    } catch (error) {
      if (!controller.signal.aborted) throw error;
    } finally {
      if (recoveryRefresh === controller) recoveryRefresh = null;
    }
  }
  function captureReaderPosition() {
    const boundary = controls.getBoundingClientRect().bottom;
    const mark = chapters.querySelector('mark.motif-hit-current');
    const rect = mark?.getBoundingClientRect();
    const target = rect?.height && rect.bottom > boundary && rect.top < innerHeight && mark.closest('.ptext[data-start]');
    const visible = target ? {panel: target, top: target.getBoundingClientRect().top}
      : window.LixityReader.visibleParagraph(boundary);
    return {
      line: visible ? Number(visible.panel.dataset.start) : 1,
      offset: visible ? visible.top : null,
      left: window.scrollX,
      top: window.scrollY,
    };
  }
  // Compare marked occurrences, not densities or a judgement about the prose.
  function passageMatches(panel) {
    const entry = paragraphContent[panel.id];
    const project = document.body.dataset.manuscriptProjectToken;
    if (!project || !(entry?.[4]?.counts || entry?.[3]?.layers)) return null;
    const counts = {};
    for (const key of ['passive', 'modal', 'nominal', 'filter', 'sensory']) {
      const option = document.querySelector('#style-layer option[value="' + key + '"]');
      if (option && option.dataset.available !== '0') counts[key] = paragraphEvidenceCount(panel.id, key);
    }
    return {project, counts};
  }
  async function rememberMatches(panel, review) {
    const evidence = window.LixityAnalysisEvidence;
    if (!evidence || !review.before) return;
    try {
      for (const [key, count] of Object.entries(review.before.counts)) {
        // Bound lookup work and the browser's temporary return record.
        if (!count || count > 512) continue;
        const spans = await evidence.verifiedMatches(panel, key);
        if (spans) review.quotes[key] = spans.map(span => span.quote);
      }
    } catch (error) {
      window.LixityLog?.debug?.('revision:counts-only', {reason: error.name});
    }
  }
  // Keep the selected excerpt for relocation; store match comparisons as offsets.
  async function savedReview(review, text) {
    const after = text.split('\n');
    const result = resolveReview(review, text, after);
    if (!review.before || result.line === null || (result.exact && text !== review.preview)) return result;
    result.before = review.before;
    if (!Object.keys(review.quotes).length) return result;
    const replacement = after.slice(result.line - 1, result.last).join('\n');
    if (replacement.length > comparisonTextLimit) return result;
    try {
      const hash = await window.LixityAnalysisEvidence.paragraphHash(replacement);
      const positions = {};
      for (const [key, quotes] of Object.entries(review.quotes)) {
        // The first occurrence is a dictionary reference, not a location claim.
        positions[key] = quotes.map(quote => [replacement.indexOf(quote), quote.length]);
      }
      result.before.matches = {hash, positions};
    } catch (error) {
      window.LixityLog?.debug?.('revision:counts-only', {reason: error.name});
    }
    return result;
  }
  async function compareMatches(panel, key, previous, count, matches, inspect) {
    if (matches?.hash !== panel.dataset.paragraphSha256 || !previous || !count) return;
    const positions = matches?.positions?.[key];
    if (!Array.isArray(positions) || positions.length !== previous) return;
    const spans = await window.LixityAnalysisEvidence.verifiedMatches(panel, key);
    if (!spans || spans.length !== count || !inspect.isConnected) return;
    const text = paragraphContent[panel.id][0];
    const remaining = new Map();
    for (const [start, length] of positions) {
      if (start === -1) continue;
      const quote = text.slice(start, start + length);
      remaining.set(quote, (remaining.get(quote) || 0) + 1);
    }
    let kept = 0, first;
    for (const {quote, start} of spans) {
      const left = remaining.get(quote);
      if (left) {
        remaining.set(quote, left - 1);
        kept++;
      } else if (!remaining.has(quote) && !first) {
        first = {hash: matches.hash, offset: start};
      }
    }
    if (kept < Math.min(previous, count)) {
      const change = L('editor_review_changes').replace('{added}', count - kept).replace('{removed}', previous - kept);
      setButtonLabel(inspect, inspect.textContent + ' · ' + change, L('evidence_inspect'));
      inspect.setAttribute('aria-label', inspect.textContent + ' · ' + L('evidence_inspect'));
    }
    return first;
  }
  function showPassageChanges(panel, {before, line, last}) {
    // Returning to a quote within a split paragraph does not identify a comparable whole.
    if (Number(panel.dataset.start) !== line || Number(panel.dataset.end) !== last) return;
    if (!before || !panel.classList.contains('reader-inspector-target')) return;
    const after = passageMatches(panel);
    if (!after || after.project !== before.project) return;
    const changes = [];
    for (const [key, count] of Object.entries(after.counts)) {
      const previous = before.counts?.[key];
      if (!Number.isSafeInteger(previous) || previous < 0 || !(previous || count)) continue;
      const label = document.querySelector('#style-layer option[value="' + key + '"]').textContent;
      changes.push({key, count, previous, text: label + ' ' + previous + ' → ' + count});
    }
    if (!changes.length) return;
    const summary = document.createElement('div');
    summary.className = 'reader-revision-matches';
    summary.setAttribute('aria-live', 'polite');
    const heading = document.createElement('strong');
    heading.textContent = L('editor_review_matches');
    const tools = document.createElement('div');
    tools.className = 'reader-passage-tools';
    const evidence = window.LixityAnalysisEvidence;
    const source = paragraphContent[panel.id];
    summary.append(heading);
    for (const {key, count, previous, text} of changes) {
      if (!count || !evidence?.available()) {
        const line = document.createElement('p');
        line.textContent = text;
        summary.append(line);
        continue;
      }
      const inspect = button(text, 'revision-match-' + key, () => {
        if (inspect.isConnected && panel.isConnected && panel.classList.contains('reader-inspector-target') &&
            paragraphContent[panel.id] === source && document.body.dataset.manuscriptProjectToken === after.project) {
          const layer = document.getElementById('style-layer');
          if (!layer.value) window.LixityComponents.changeSelectOption(layer, key);
          void evidence.inspect(panel, inspect, point, null, key);
        }
      }, L('evidence_inspect'), {className: 'ctl', accessibleName: text + ' · ' + L('evidence_inspect')});
      inspect.dataset.readerEvidenceParagraph = panel.id;
      inspect.setAttribute('aria-haspopup', 'dialog');
      tools.append(inspect);
      const point = compareMatches(panel, key, previous, count, before.matches, inspect).catch(error => {
        window.LixityLog?.debug?.('revision:counts-only', {reason: error.name});
      });
    }
    if (tools.childElementCount) summary.append(tools);
    document.querySelector('#reader-inspector-body .reader-passage-context > .ctl-note')?.after(summary);
  }
  function captureReviewPassage(panel, metric, selection, position, returnOnCleanClose = true) {
    if (!panel) return;
    position.review = {
      start: Number(panel.dataset.start),
      end: Number(panel.dataset.end),
      chapter: Number(panel.closest('.chapter')?.dataset.start),
      metric,
      selection,
      returnOnCleanClose,
      source: snapshot.text,
      before: returnOnCleanClose ? passageMatches(panel) : null,
      quotes: {},
    };
    void rememberMatches(panel, position.review);
  }
  function uniqueLine(lines, text) {
    // Include line boundaries so a substring in a different block is never a match.
    const documentText = '\n' + lines.join('\n') + '\n';
    const needle = '\n' + text + '\n';
    const first = documentText.indexOf(needle);
    if (first < 0 || documentText.indexOf(needle, first + 1) >= 0) return null;
    return documentText.slice(0, first).split('\n').length;
  }
  function nearestUniqueAnchor(before, after, boundary, direction) {
    // Keep the search local and include intervening blank lines in the anchor.
    const maximumAnchorLines = 8;
    for (let count = 1; count <= maximumAnchorLines; count++) {
      const first = direction < 0 ? boundary - count : boundary;
      const last = first + count;
      if (first < 0 || last > before.length) return null;
      if (!before[direction < 0 ? first : last - 1].trim()) continue;
      const anchor = before.slice(first, last).join('\n');
      if (uniqueLine(before, anchor) !== first + 1) continue;
      const current = uniqueLine(after, anchor);
      if (current !== null) return direction < 0 ? current + count : current;
    }
    return null;
  }
  function replacementBounds(before, after, start, end, chapterLine) {
    const prefix = before.slice(0, start - 1), suffix = before.slice(end);
    const replacementEnd = after.length - suffix.length;
    if (replacementEnd >= start - 1 && prefix.every((value, index) => after[index] === value) &&
        suffix.every((value, index) => after[replacementEnd + index] === value)) {
      return {start, end: replacementEnd};
    }
    // An unrelated edit can shift the passage without changing its immediate
    // surroundings. Require unique anchors on both sides in both versions.
    if (chapterLine === null) return null;
    const first = nearestUniqueAnchor(before, after, start - 1, -1);
    const right = nearestUniqueAnchor(before, after, end, 1);
    return first !== null && right !== null && right >= first ? {start: first, end: right - 1} : null;
  }
  function resolveReview(review, text, after = text.split('\n')) {
    const {start, end, chapter, source, metric, selection} = review;
    const before = source.split('\n');
    const original = before.slice(start - 1, end).join('\n');
    const chapterLine = chapter > 0 && before[chapter - 1]?.trim()
      ? uniqueLine(after, before[chapter - 1]) : null;
    if (source === text) return {line: start, last: end, chapterLine, metric, selection, exact: true};
    // A verified paragraph splice identifies the occurrence even if the original
    // repeats. Any further edit requires the usual conservative relocation.
    if (text === review.preview) {
      return {line: start, last: end + after.length - before.length, chapterLine, metric, exact: true};
    }
    const originalIsUnique = original.trim() && uniqueLine(before, original) === start;
    let line = originalIsUnique ? uniqueLine(after, original) : null;
    let last = line === null ? null : line + end - start;
    const exact = line !== null;
    let replacement = null;
    if (line === null && originalIsUnique) {
      const bounds = replacementBounds(before, after, start, end, chapterLine);
      if (bounds) {
        const replacementText = after.slice(bounds.start - 1, bounds.end).join('\n');
        if (selection) replacement = bounds;
        if (replacementText.trim() && uniqueLine(after, replacementText) === bounds.start) {
          line = bounds.start;
          last = bounds.end;
        }
      }
    }
    return {line, last, chapterLine, metric, selection, exact, replacement};
  }
  function findReturnedQuote(panels, quote) {
    const startsWord = /^[\p{L}\p{M}\p{N}_]/u.test(quote);
    const endsWord = /[\p{L}\p{M}\p{N}_]$/u.test(quote);
    let match = null;
    for (const panel of panels) {
      const text = paragraphContent[panel.id]?.[0] ?? '';
      let offset = text.indexOf(quote);
      while (offset >= 0) {
        const end = offset + quote.length;
        // Two UTF-16 units cover an adjacent Unicode code point.
        const joinsBefore = startsWord && /[\p{L}\p{M}\p{N}_]$/u.test(text.slice(Math.max(0, offset - 2), offset));
        const joinsAfter = endsWord && /^[\p{L}\p{M}\p{N}_]/u.test(text.slice(end, end + 2));
        if (!joinsBefore && !joinsAfter) {
          if (match) return {reason: 'ambiguous'};
          match = {panel, offset};
        }
        offset = text.indexOf(quote, offset + 1);
      }
    }
    return match ?? {reason: 'missing'};
  }
  function restoreReview(review) {
    let panel = review.line === null ? null : chapters.querySelector(
      `.ptext[data-start="${review.line}"][data-end="${review.last}"]`);
    if (panel && !review.exact && review.chapterLine !== null &&
        Number(panel.closest('.chapter')?.dataset.start) !== review.chapterLine) panel = null;
    const {quote, offset} = review.selection ?? {};
    let match = null;
    if (panel && quote) {
      const text = paragraphContent[panel.id]?.[0] ?? '';
      match = review.exact && text.slice(offset, offset + quote.length) === quote
        ? {panel, offset}
        : findReturnedQuote([panel], quote);
      // The full replacement can be bounded and uniquely identified even
      // after the selected words were rewritten. Reopen that paragraph
      // without highlighting a different quote.
      if (review.replacement && match.reason === 'missing') {
        returnStatus.textContent = L('editor_review_selection_rewritten');
        panel.before(returnStatus);
        returnStatus.hidden = false;
        match = null;
      } else {
        panel = match.panel ?? null;
      }
    }
    if (!panel && quote && review.replacement) {
      const {start, end} = review.replacement;
      const candidates = [...chapters.querySelectorAll('.ptext[data-start][data-end]')].filter(candidate =>
        Number(candidate.dataset.start) >= start && Number(candidate.dataset.end) <= end);
      // The unchanged source outside this range binds the split to the reviewed
      // passage. Use only rendered paragraphs within that range and chapter.
      const chapter = candidates[0]?.closest('.chapter');
      if (!candidates.length || (chapter && candidates.every(candidate => candidate.closest('.chapter') === chapter) &&
          (review.chapterLine === null || Number(chapter.dataset.start) === review.chapterLine))) {
        match = findReturnedQuote(candidates, quote);
        panel = match.panel ?? null;
      }
    }
    if (panel) {
      const select = document.getElementById('style-layer');
      if (select && [...select.options].some(option => option.value === review.metric)) {
        window.LixityComponents.changeSelectOption(select, review.metric);
      }
      scrollAndFlash(panel, {analysisVisible: true, behavior: 'instant'});
      panel.tabIndex = -1;
      const point = match ? {
        hash: panel.dataset.paragraphSha256,
        offset: match.offset,
      } : null;
      window.LixityReader?.inspectPassage(panel, point, panel, {keepVisible: true});
      showPassageChanges(panel, review);
      if (match) window.LixityAnalysisEvidence?.highlightReturnedText(panel, match.offset, quote);
      return;
    }
    const chapter = review.chapterLine === null ? null :
      chapters.querySelector(`.chapter[data-start="${review.chapterLine}"]`);
    returnStatus.textContent = L(chapter ? 'editor_review_return_chapter' : 'editor_review_return_unavailable');
    if (match?.reason === 'ambiguous') returnStatus.textContent += ' ' + L('editor_review_selection_ambiguous');
    if (match?.reason === 'missing') returnStatus.textContent += ' ' + L('editor_review_selection_missing');
    returnStatus.hidden = false;
    if (chapter) chapter.prepend(returnStatus);
    scrollAndFlash(returnStatus, {behavior: 'instant'});
    returnStatus.tabIndex = -1;
    returnStatus.focus({preventScroll: true});
  }
  const readerReturnKey = 'lixity:editor-return:' + location.pathname + location.search;
  function restoreReaderPosition(position) {
    openButton.focus({preventScroll: true});
    const passage = position.offset === null ? null :
      chapters.querySelector('.ptext[data-start="' + position.line + '"]');
    const top = passage?.getClientRects().length
      ? window.scrollY + passage.getBoundingClientRect().top - position.offset
      : position.top;
    window.scrollTo({top, left: position.left, behavior: 'instant'});
  }
  window.addEventListener('pageshow', () => {
    try {
      const position = JSON.parse(sessionStorage.getItem(readerReturnKey) || 'null');
      sessionStorage.removeItem(readerReturnKey);
      if (!position || position.revision !== document.body.dataset.manuscriptSourceSha256) return;
      const before = workspaceGeneration, identity = projectIdentity(), focused = document.activeElement;
      // Browser and workspace navigation settle their scroll positions after pageshow.
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (before === workspaceGeneration && identity === projectIdentity() &&
            focused === document.activeElement && writingContextAvailable()) {
          // Restoring keyboard focus after a reload is not a request for help.
          document.body.dataset.restoringReaderFocus = '';
          try {
            if (position.review) restoreReview(position.review);
            else restoreReaderPosition(position);
          } finally {
            delete document.body.dataset.restoringReaderFocus;
          }
        }
      }));
    } catch (_) { /* The reader remains usable with browser storage disabled. */ }
  });
  function writingContextAvailable(state = window.LixityWorkbench?.state()) {
    return !state || state.view === 'analysis' && state.surface === 'document' && !state.focus;
  }
  function projectIdentity() {
    const {manuscriptProjectToken, manuscriptSourceSha256} = document.body.dataset;
    return [manuscriptProjectToken, manuscriptSourceSha256].join(':');
  }
  function showWritingMode(position, requestedLine, shouldFocus) {
    const samePosition = readerPosition && (readerPosition.line === position.line ||
      Math.abs(readerPosition.top - position.top) <= 1);
    const moveToLine = requestedLine ?? (samePosition ? null : position.line);
    readerPosition = position;
    returnStatus.hidden = true;
    dockCompanionTools(true);
    section.hidden = false;
    document.body.classList.add('manuscript-writing');
    openButton.hidden = true;
    closeButton.hidden = false;
    window.LixityChrome?.reveal?.();
    window.LixityMotion?.surface?.(section);
    revealWritingTools();
    if (moveToLine !== null) editor.line(moveToLine);
    else editor.revealSelection();
    if (shouldFocus) editor.focus();
  }
  function setOpening(value) {
    if (value) {
      openButton.setAttribute('aria-disabled', 'true');
      openButton.setAttribute('aria-busy', 'true');
      openButton.removeAttribute('aria-describedby');
      openingError.hidden = true;
    } else {
      openButton.removeAttribute('aria-disabled');
      openButton.removeAttribute('aria-busy');
    }
    setButtonLabel(openButton, text(value ? 17 : 0), value ? text(17) : writeHelp);
  }
  function cancelOpening() {
    if (!opening) return;
    opening.abort();
    opening = null;
    setOpening(false);
  }
  window.LixityWorkbench?.subscribe((current, previous) => {
    if (current.view !== previous.view || current.surface !== previous.surface || current.focus !== previous.focus) {
      workspaceGeneration++;
      cancelOpening();
      cancelVersionRead();
    }
  });
  function loadScript(name) {
    return new Promise((resolve, reject) => {
      const bundle = document.createElement('script');
      bundle.nonce = nonce;
      bundle.src = api + '/' + name;
      bundle.onload = resolve;
      bundle.onerror = () => {
        bundle.remove();
        reject(new Error('Editor bundle unavailable'));
      };
      document.head.append(bundle);
    });
  }
  function loadEditor() {
    if (!editorBundle) editorBundle = loadScript('editor-bundle.js').catch(error => {
      editorBundle = null;
      throw error;
    });
    return editorBundle;
  }
  function checkReviewRevision(panel, revision) {
    if (!panel || revision === document.body.dataset.manuscriptSourceSha256) return true;
    openingError.textContent = L('editor_analysis_outdated');
    openingError.hidden = false;
    openButton.setAttribute('aria-describedby', openingError.id);
    openButton.focus({preventScroll: true});
    return false;
  }
  async function open(targetLine, reviewPanel, metric, selection) {
    if (!writingContextAvailable() || closing) return;
    const requestedLine = Number.isInteger(targetLine) && targetLine > 0 ? targetLine : null;
    if (opening && requestedLine === null) return;
    const position = captureReaderPosition();
    const range = requestedLine === null ? window.LixityReadRanges?.current(position.line) : null;
    const panel = reviewPanel ?? range?.panel;
    const selected = selection ?? range?.selection;
    if (editor) {
      if (!checkReviewRevision(panel, snapshot.revision)) return;
      captureReviewPassage(panel, metric, selected, position, !range);
      showWritingMode(position, requestedLine, true);
      return true;
    }
    cancelOpening();
    const controller = new AbortController(), identity = projectIdentity();
    const focused = document.activeElement;
    const current = () => opening === controller && identity === projectIdentity() && writingContextAvailable();
    opening = controller;
    setOpening(true);
    try {
      const result = await request('/manuscript-edit', null, {signal: controller.signal});
      if (!current() || !checkReviewRevision(panel, result.revision)) return;
      await loadEditor();
      if (!current()) return;
      snapshot = result;
      captureReviewPassage(panel, metric, selected, position, !range);
      const shouldFocus = document.activeElement === focused;
      editor = window.LixityCodeMirror.mount(host, snapshot.text, changes, language, text(13), showFormatting);
      sessionBaselineLines = snapshot.text.split('\n');
      showRecovery(snapshot);
      showWritingMode(position, requestedLine, shouldFocus);
      show('saved', text(5));
      return true;
    } catch (_) {
      if (current()) {
        openingError.textContent = L('editor_open_error');
        openingError.hidden = false;
        openButton.setAttribute('aria-describedby', openingError.id);
      }
    } finally {
      if (opening === controller) { opening = null; setOpening(false); }
    }
  }
  async function close() {
    if (!editor || section.hidden || closing || comparison.open || composing) return;
    const before = workspaceGeneration, identity = projectIdentity();
    const current = () => before === workspaceGeneration && identity === projectIdentity() && writingContextAvailable();
    closing = true;
    cancelVersionRead();
    try {
      while (current() && !composing && !paused && (inflight || dirty)) await flush();
      if (!current() || composing || paused) return;
      if (snapshot.revision !== document.body.dataset.manuscriptSourceSha256) {
        const {review, ...position} = readerPosition;
        const revision = snapshot.revision;
        const returned = review && await savedReview(review, snapshot.text);
        if (!current() || composing || paused || dirty || inflight || comparison.open || snapshot.revision !== revision) return;
        try {
          sessionStorage.setItem(readerReturnKey, JSON.stringify({...position, revision, review: returned}));
        } catch (_) { /* Browser storage is optional. */ }
        location.reload();
        return;
      }
      // Keep the document, selection and undo history mounted across a clean exit.
      versions.open = false;
      section.hidden = true; document.body.classList.remove('manuscript-writing');
      dockCompanionTools(false);
      closeButton.hidden = true; openButton.hidden = false;
      window.LixityChrome?.reveal?.();
      window.LixityMotion?.surface?.(chapters);
      window.LixityLog?.debug?.('manuscript-editor:close', {dirty, paused});
      if (readerPosition.review?.returnOnCleanClose) restoreReview(resolveReview(readerPosition.review, snapshot.text));
      else restoreReaderPosition(readerPosition);
      // Compare the next entry with the rendered reader, whose chrome can reflow on return.
      readerPosition = captureReaderPosition();
    } finally {
      closing = false;
    }
  }
  let nudgeTimer = 0;
  function nudgeWriteButton() {
    if (document.body.classList.contains('manuscript-writing')) return;
    if (openButton.hidden || openButton.getClientRects().length === 0) return;
    const sel = window.getSelection();
    if (sel && !sel.isCollapsed) return;
    openButton.classList.remove('write-nudge');
    void openButton.offsetWidth;
    openButton.classList.add('write-nudge');
    clearTimeout(nudgeTimer);
    nudgeTimer = setTimeout(() => openButton.classList.remove('write-nudge'), 1250);
  }
  chapters.addEventListener('click', event => {
    if (!event.target.closest('#chapters .ptext p')) return;
    if (event.target.closest('a, button, input, select, textarea')) return;
    nudgeWriteButton();
  });
  document.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (!event.key || event.key.length !== 1) return;
    const t = event.target;
    if (t && t.closest && t.closest('input, textarea, select, [contenteditable]')) return;
    if (!t || !t.closest || (!t.closest('#chapters') && t !== document.body)) return;
    nudgeWriteButton();
  });
  document.addEventListener('keydown', event => {
    if (section.hidden || !section.contains(event.target) || !writingContextAvailable() ||
        !(macKeyboard ? event.metaKey : event.ctrlKey) || event.shiftKey || event.altKey ||
        event.key.toLowerCase() !== 's') return;
    event.preventDefault();
    if (!event.isComposing) saveDraft();
  }, true);
  window.addEventListener('beforeunload', event => {if (hasUnsavedText()) {event.preventDefault(); event.returnValue = '';}});
  notifyDesktopDirty();
  document.addEventListener('visibilitychange', () => {if (document.hidden) flush();});
  // Keep shortcuts from the read-only manuscript layer away from the editor.
  host.addEventListener('keydown', event => event.stopPropagation());
  function canPreviewParagraph(panel, original, draft) {
    return Boolean(panel?.isConnected && chapters.contains(panel) && document.body.dataset.manuscriptSourceSha256 &&
      !dirty && !inflight && draft?.trim() && draft !== original);
  }
  window.LixityManuscriptEditor = {
    canPreviewParagraph,
    loadEditor,
    formatMetricsLine,
    setSharedDirty(value) {
      sharedDirty = Boolean(value);
      notifyDesktopDirty();
    },
    async openSharedComparison({number, title, original, text}) {
      const revision = document.body.dataset.manuscriptSourceSha256;
      if (!Number.isSafeInteger(number) || number < 1 || typeof original !== 'string' ||
          typeof text !== 'string' || original === text || !revision || hasUnsavedDraft() ||
          opening || closing || comparison.open) return false;
      const panel = document.getElementById('ch-' + number);
      const fromReader = section.hidden;
      if (!panel || !await open(Number(panel.dataset.start))) return false;
      if (section.hidden || hasUnsavedDraft() || snapshot.revision !== revision) return false;
      if (!versions.open) versions.open = true;
      const opened = await compareVersions({panel, number, title, quote: original, replacement: text, revision});
      if (opened === false && fromReader && !hasUnsavedDraft()) await close();
      return Boolean(opened);
    },
    openAtLine: line => open(line),
    openReviewComparison,
    openPassageHistory,
    async openParagraphComparison(panel, quote, replacement) {
      const revision = document.body.dataset.manuscriptSourceSha256;
      if (!canPreviewParagraph(panel, quote, replacement) || !await open(Number(panel.dataset.start), panel)) return;
      if (section.hidden || dirty || inflight) return;
      versions.open = true;
      await compareVersions({panel, quote, replacement, revision});
    },
    openPassage: (panel, metric, selection) => open(Number(panel.dataset.start), panel, metric, selection),
    isDirty: hasUnsavedDraft,
    saveNow: () => saveDraft(),
    currentLine: () => (editor && typeof editor.currentLine === 'function' ? editor.currentLine() : null),
  };
  function enableLiveEditing() {
    if (!document.getElementById('set-collaboration-enabled')?.defaultChecked ||
        !document.getElementById('set-collaboration-url')?.defaultValue) return;
    document.removeEventListener('lixity:collaboration-settings-saved', enableLiveEditing);
    loadScript('editor-live.js').catch(() => {
      document.addEventListener('lixity:collaboration-settings-saved', enableLiveEditing);
      openingError.textContent = L('editor_open_error');
      openingError.hidden = false;
    });
  }
  document.addEventListener('lixity:collaboration-settings-saved', enableLiveEditing);
  enableLiveEditing();
})();
