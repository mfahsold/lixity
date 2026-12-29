/* One opt-in shared chapter at a time. The local manuscript has its own save path. */
(function () {
  'use strict';
  const manuscript = window.LixityManuscriptEditor;
  const enabled = document.getElementById('set-collaboration-enabled');
  const address = document.getElementById('set-collaboration-url');
  if (!manuscript || !enabled || !address) return;

  const api = new URL('.', document.currentScript.src);
  const lifecycle = window.LixityComponents;
  const L = window.uiLabel;
  const language = document.documentElement.lang.split('-')[0];
  const project = () => document.body.dataset.manuscriptProjectToken;
  const origin = () => address.defaultValue.trim();

  function node(tag, className = '', text = '') {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = text;
    return element;
  }
  function button(id, key, action, primary = false) {
    const control = node('button', primary ? 'ctl primary' : 'ctl', L(key));
    control.type = 'button';
    control.id = id;
    control.addEventListener('click', action);
    return control;
  }
  function field(id, key, type) {
    const input = node('input', 'ctl');
    input.type = type;
    input.id = id;
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.setAttribute('aria-label', L(key));
    input.placeholder = L(key);
    return input;
  }
  const launch = button('live-open', 'live_title', openRoom);
  const settingsLaunch = button('live-settings-open', 'live_title', openRoom);
  document.getElementById('manuscript-write').after(launch);
  document.getElementById('settings-collaboration').append(settingsLaunch);
  function showLaunch() {
    launch.hidden = settingsLaunch.hidden = !enabled.defaultChecked || !origin();
  }
  showLaunch();
  document.addEventListener('lixity:collaboration-settings-saved', showLaunch);

  const styles = node('style');
  styles.nonce = document.currentScript.nonce;
  styles.textContent = `
    body:is(.workbench-overview,.reader-focus,.manuscript-writing) #live-open {display:none}
    #live-open {font-size:var(--text-control); padding:.3rem .6rem}
    #live-room [hidden] {display:none!important}
    #live-room {overflow-wrap:anywhere; color:var(--fg)}
    #live-room[data-editing] {width:min(94vw,64rem);max-width:64rem;max-height:94dvh}
    #live-room[data-editing] .modal-card {max-height:93dvh}
    #live-room :is(.modal-body,.live-block)>* {flex-shrink:0;min-width:0}
    #live-room .live-block {display:grid;gap:var(--space-3);grid-template-columns:minmax(0,1fr)}
    #live-room .row {display:flex;gap:var(--space-2);align-items:center;flex-wrap:wrap}
    #live-room .row > :is(input,select) {flex:1;min-width:min(100%,10rem)}
    #live-room :is(input,select,.ctl) {max-width:100%;box-sizing:border-box}
    #live-room :is(label,button,summary) {white-space:normal;overflow-wrap:anywhere}
    #live-room :is(p,pre) {margin:0}
    #live-room summary {cursor:pointer;font-weight:var(--weight-strong)}
    #live-room details[open] > summary {margin-bottom:var(--space-3)}
    #live-room .cm-scroller {height:clamp(12rem,49dvh,42rem)}
    #live-room .live-clash .cm-scroller {height:26dvh}
    #live-room pre {white-space:pre-wrap;overflow:auto;max-height:40dvh;line-height:1.6;
      background:var(--surface-alt);padding:var(--space-3);border-radius:var(--radius-sm);font-family:var(--font-title)}
    #live-room .live-message {color:var(--muted);font-size:var(--text-note)}
    #live-room .live-message.warn {color:var(--flag)}
    #live-room .modal-footer {justify-content:space-between}
    #live-room .modal-footer .live-message {flex:1 1 12rem}
    #live-room .live-admin {border-top:1px solid var(--line);padding-block-start:var(--space-3)}
    #live-room .live-admin .row>span {flex:1;min-width:0}
    @media(max-width:38rem) {
      #live-room .modal-body {padding:var(--space-3)}
      #live-room[data-editing] {width:100vw;max-width:100vw;max-height:100dvh;border-radius:0}
      #live-room[data-editing] .modal-card {max-height:99dvh}
      #live-room .cm-content {--writing-gutter:.75rem}
    }
  `;
  document.head.append(styles);
  const dialog = node('dialog', 'lixity-modal');
  dialog.id = 'live-room';
  dialog.setAttribute('aria-labelledby', 'live-heading');
  const card = node('div', 'modal-card');
  const header = node('div', 'modal-header');
  const heading = node('h2', '', L('live_title'));
  heading.id = 'live-heading';
  const close = button('live-close', 'modal_close', leave);
  header.append(heading, close);
  const body = node('div', 'modal-body');
  const footer = node('div', 'modal-footer');
  const status = node('p', 'live-message');
  status.id = 'live-status';
  status.role = 'status';
  const discard = button('live-discard', 'research_dossier_changes_discard', discardDraft);
  footer.append(status, discard);
  card.append(header, body, footer);
  dialog.append(card);
  document.body.append(dialog);

  const login = node('form', 'live-block');
  const destination = node('p', 'ctl-note');
  const secret = field('live-token', 'live_token', 'password');
  secret.required = true;
  secret.maxLength = 64;
  secret.pattern = '[0-9a-f]{64}';
  const join = button('live-connect', 'live_connect', () => login.requestSubmit(), true);
  login.append(destination, secret, join);
  login.addEventListener('submit', event => {
    event.preventDefault();
    if (busy) return;
    const session = {origin: destination.textContent, project: project(), token: secret.value};
    secret.value = '';
    perform(async () => {
      const metadata = await requestLive(session, 'status');
      room = {...session, ...metadata};
      login.hidden = true;
      await showRoom();
    });
  });
  const publish = node('section', 'live-block');
  const choices = node('div', 'site-export-chapter-choices');
  const publishButton = button('live-publish', 'live_publish', publishSelection, true);
  publish.append(node('p', '', L('live_publish_hint')), choices, publishButton);
  choices.addEventListener('change', () => { publishButton.disabled = !choices.querySelector('input:checked'); });

  const workspace = node('div', 'live-block');
  const toolbar = node('div', 'row');
  const selector = node('select', 'ctl');
  selector.id = 'live-chapter';
  selector.setAttribute('aria-label', L('reading_chapter'));
  selector.addEventListener('change', () => loadChapter(Number(selector.value)));
  const role = node('span', 'ctl-note');
  toolbar.append(selector, role);
  const host = node('div');
  host.id = 'live-editor';
  const conflict = node('div', 'live-block');
  const remoteText = node('pre');
  remoteText.tabIndex = 0;
  remoteText.id = 'live-remote';
  const resolveActions = node('div', 'row');
  const useRemote = button('live-use-shared', 'live_accept', () => resolveConflict(false));
  const useDraft = button('live-use-draft', 'live_send_draft', () => resolveConflict(true));
  resolveActions.append(useRemote, useDraft);
  conflict.append(node('p', 'ctl-note', L('live_conflict_hint')), remoteText, resolveActions);
  const actions = node('div', 'row');
  const analyze = button('live-analyze', 'live_analyze', measure);
  const compare = button('live-compare', 'live_compare', compareLocal);
  const download = button('live-download', 'editor_download_draft', () => {
    lifecycle.downloadBlob(new Blob([draft()], {type:'text/markdown;charset=utf-8'}), 'chapter-' + base.number + '.md', 1000);
  });
  const metrics = node('p', 'ctl-note');
  metrics.role = 'status';
  actions.append(analyze, compare, download);
  workspace.append(toolbar, host, conflict, actions, metrics);
  const admin = node('details', 'live-admin');
  const members = node('div', 'live-block');
  const memberName = field('live-name', 'live_name', 'text');
  memberName.maxLength = 100;
  const permission = node('select', 'ctl');
  permission.id = 'live-role';
  permission.setAttribute('aria-label', L('live_rights'));
  for (const name of ['reader', 'editor']) permission.add(new Option(L('live_' + name), name));
  const invite = button('live-invite', 'live_invite', inviteMember);
  const inviteForm = node('div', 'row');
  inviteForm.append(memberName, permission, invite);
  const invitation = node('div', 'live-block');
  const code = field('live-code', 'live_token', 'text');
  code.readOnly = true;
  code.addEventListener('focus', () => code.select());
  const hideCode = button('live-hide-code', 'modal_close', clearCode);
  invitation.append(node('p', 'ctl-note', L('live_invite_hint')), code, hideCode);
  const adminContent = node('div', 'live-block');
  const adminMessage = node('p', 'live-message');
  adminMessage.role = 'status';
  adminContent.append(members, inviteForm, invitation, adminMessage);
  admin.append(node('summary', '', L('live_members')), adminContent);
  body.append(login, publish, workspace, admin);
  dialog.addEventListener('cancel', event => {event.preventDefault(); leave();});
  dialog.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
      event.preventDefault();
      if (base && !clash) schedule(0);
    }
    event.stopPropagation();
  });

  let room, base, editor, clash, timer, uncertain;
  let busy = false, syncing = null, composing = false, receiving = false, offline = false;
  let accessLost = false;
  let firstEdit = 0;
  function draft() { return editor ? editor.text() : base.text; }
  function pending() { return Boolean(base && (clash || uncertain || draft() !== base.text)); }
  function message(key, warn = false) {
    const text = L(key);
    if (status.textContent !== text) status.textContent = text;
    status.classList.toggle('warn', warn);
  }
  function refreshControls() {
    const dirty = pending();
    manuscript.setSharedDirty(dirty);
    selector.disabled = busy || dirty || accessLost;
    close.disabled = busy || dirty;
    discard.hidden = !dirty;
    discard.disabled = busy || Boolean(syncing);
    compare.disabled = busy || dirty || accessLost || base?.revision === 1;
    join.disabled = busy;
    publish.inert = busy;
    admin.inert = busy || accessLost;
    conflict.inert = busy;
  }
  function clearCode() {
    code.value = '';
    invite.disabled = false;
    invitation.hidden = true;
  }
  function openRoom() {
    if (dialog.open || !enabled.defaultChecked || !origin()) return;
    destination.textContent = origin();
    login.hidden = false;
    admin.hidden = publish.hidden = workspace.hidden = true;
    admin.open = false;
    memberName.value = adminMessage.textContent = '';
    permission.value = 'reader';
    clearCode();
    refreshControls();
    message('live_login_hint');
    dialog.showModal();
    secret.focus();
  }
  function leave() {
    if (busy || pending()) return;
    clearTimeout(timer);
    room = null;
    clearChapter();
    members.replaceChildren();
    choices.replaceChildren();
    selector.replaceChildren();
    clearCode();
    secret.value = '';
    dialog.removeAttribute('data-editing');
    dialog.close();
  }
  function clearChapter() {
    editor?.destroy();
    editor = base = clash = uncertain = null;
    composing = offline = accessLost = false;
    host.inert = false;
    syncing = null;
    firstEdit = 0;
    host.replaceChildren();
    workspace.classList.remove('live-clash');
    remoteText.textContent = metrics.textContent = '';
    conflict.hidden = true;
    manuscript.setSharedDirty(false);
  }
  async function discardDraft() {
    const original = base, local = draft();
    clearTimeout(timer);
    if (await lifecycle.confirmAction(L('live_discard_confirm'), discard.textContent) &&
        !syncing && !busy && base === original && draft() === local) {
      clearChapter();
      leave();
    } else schedule(500);
  }
  async function requestLive(session, action, values = {}) {
    if (origin() !== session.origin || project() !== session.project || !enabled.defaultChecked) {
      throw new Error('stale-context');
    }
    const response = await lifecycle.request(new URL('collaboration-live', api).href, {
      timeoutMs: 20000, redirect: 'error', cache: 'no-store',
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({origin: session.origin, project_token: session.project,
        token: session.token, room: session.room, action, ...values}),
    });
    const data = await response.json();
    if (!response.ok || !data.ok || data.schema_version !== 'lixity-live/1' || !data.live) {
      throw Object.assign(new Error('live-request'), {status: response.status, code: data.code});
    }
    if (origin() !== session.origin || project() !== session.project) throw new Error('stale-context');
    return data.live;
  }
  function errorKey(error) {
    if (error.status === 401 || error.status === 403) return 'live_denied';
    if (error.code === 'live-conflict') return 'live_changed';
    if (error.status === 409 || error.message === 'stale-context') return 'collaboration_stale';
    if (error.status === 413) return 'live_size';
    return 'live_failed';
  }
  function checkAccess(error) {
    if (!room) return;
    if ([401,403].includes(error.status) || error.message === 'stale-context' ||
        (error.status === 409 && error.code !== 'live-conflict')) {
      accessLost = true;
      host.inert = true;
      clearCode();
      clearTimeout(timer);
    }
  }
  async function perform(task, managing = false) {
    if (busy) return;
    busy = true;
    clearTimeout(timer);
    refreshControls();
    if (managing) adminMessage.textContent = '';
    else message('editor_loading');
    try {
      await task();
    } catch (error) {
      checkAccess(error);
      if (managing) adminMessage.textContent = L(errorKey(error));
      else message(errorKey(error), true);
    } finally {
      busy = false;
      refreshControls();
      if (base && !clash) schedule(1000);
    }
  }
  function showRoom() {
    publish.hidden = Boolean(room.chapters.length) || room.role !== 'owner';
    if (!publish.hidden) {
      choices.replaceChildren();
      for (const option of document.getElementById('reader-chapter').options) {
        const match = /^ch-([1-9]\d*)$/.exec(option.value);
        if (!match) continue;
        const label = node('label');
        const check = node('input');
        check.type = 'checkbox';
        check.value = match[1];
        label.append(check, document.createTextNode(option.textContent));
        choices.append(label);
      }
      publishButton.disabled = true;
      message('publication_export_chapters');
      return;
    }
    if (!room.chapters.length) { message('live_empty'); return; }
    dialog.dataset.editing = '';
    role.textContent = L('live_' + room.role);
    compare.hidden = admin.hidden = room.role !== 'owner';
    if (!admin.hidden) showMembers();
    selector.replaceChildren();
    for (const chapter of room.chapters) {
      selector.add(new Option(chapter.number + ' · ' + chapter.title, chapter.number));
    }
    return openChapter(room.chapters[0].number);
  }
  async function publishSelection() {
    const chapter_numbers = Array.from(choices.querySelectorAll('input:checked'), check => Number(check.value));
    if (!chapter_numbers.length || manuscript.isDirty()) { message('collaboration_stale', true); return; }
    const expected_source_sha256 = document.body.dataset.manuscriptSourceSha256;
    if (!await lifecycle.confirmAction(L('live_publish_confirm') + ' ' + chapter_numbers.join(', '), L('live_publish'))) return;
    await perform(async () => {
      const metadata = await requestLive(room, 'publish', {chapter_numbers, expected_source_sha256});
      Object.assign(room, metadata);
      await showRoom();
    });
  }
  function showMembers() {
    members.replaceChildren();
    for (const member of room.members) {
      if (member.role === 'owner') continue;
      const row = node('div', 'row');
      const revoke = button('', 'live_revoke', async () => {
        if (!await lifecycle.confirmAction(L('live_revoke') + ' · ' + member.id + '?', L('live_revoke'))) return;
        await perform(async () => {
          await requestLive(room, 'revoke', {id: member.id, grant:member.grant});
          clearCode();
          room.members = room.members.filter(item => item.id !== member.id);
          showMembers();
        }, true);
      });
      row.append(node('span', '', member.id + ' · ' + L('live_' + member.role)), revoke);
      members.append(row);
    }
  }
  async function inviteMember() {
    const id = memberName.value.trim(), role = permission.value;
    if (!id) { memberName.focus(); return; }
    await perform(async () => {
      clearCode();
      const result = await requestLive(room, 'invite', {id, role});
      room.members.push({id, role, grant:result.grant});
      memberName.value = '';
      showMembers();
      code.value = result.token;
      invitation.hidden = false;
      invite.disabled = true;
    }, true);
    code.focus();
  }

  function loadChapter(number) {
    if (busy || pending()) { selector.value = String(base.number); return; }
    perform(() => openChapter(number));
  }
  async function openChapter(number) {
    host.inert = true;
    actions.inert = true;
    try {
      const current = await requestLive(room, 'read', {number});
      if (room.role !== 'reader') await manuscript.loadEditor();
      if (accessLost) return;
      clearChapter();
      base = current;
      workspace.hidden = false;
      if (room.role === 'reader') {
        host.append(node('pre', '', current.text));
      } else {
        editor = window.LixityCodeMirror.mount(host, current.text, edited, language, L('live_title'));
      }
      synced();
    } finally {
      host.inert = accessLost;
      actions.inert = false;
      if (base) selector.value = String(base.number);
      else {
        workspace.hidden = true;
        admin.hidden = true;
      }
    }
  }
  function synced() {
    if (pending()) { message('editor_pending_changes'); return; }
    firstEdit = 0;
    const label = window.uiFormat('live_synced', {revision:base.revision});
    if (status.textContent !== label) status.textContent = label;
    status.classList.remove('warn');
  }
  function schedule(delay) {
    clearTimeout(timer);
    if (!busy && !syncing && !composing && base && !clash && !accessLost) timer = setTimeout(sync, delay);
  }
  function edited() {
    metrics.textContent = '';
    if (receiving) return;
    refreshControls();
    if (clash) return;
    if (!offline) message('editor_pending_changes');
    if (!firstEdit) firstEdit = performance.now();
    schedule(Math.min(500, firstEdit + 2000 - performance.now()));
  }
  host.addEventListener('compositionstart', () => { composing = true; clearTimeout(timer); });
  host.addEventListener('compositionend', () => { composing = false; schedule(500); });

  function replacement(local, next, offset) {
    let from = 0, to = local.length, end = next.length;
    while (from < to && local[from] === next[from]) from++;
    if (from && /[\uD800-\uDBFF]/.test(local[from - 1])) from--;
    while (to > from && end > from && local[to - 1] === next[end - 1]) { to--; end--; }
    if (/[\uDC00-\uDFFF]/.test(local[to])) { to++; end++; }
    return {from:offset + from, to:offset + to, insert:next.slice(from, end)};
  }
  // Map local undo and the caret through separate changes in one transaction.
  // A single replacement would erase history on unchanged intervening lines.
  function remoteChanges(local, next) {
    const before = local.split('\n'), after = next.split('\n');
    let offset = 0;
    const changes = [];
    if (before.length === after.length) {
      before.forEach((line,i) => {
        if (line !== after[i]) changes.push(replacement(line, after[i], offset));
        offset += line.length + 1;
      });
      return changes;
    }
    const parts = window.Diff.diffLines(local, next, {maxEditLength:512, timeout:40});
    if (!parts) return [replacement(local, next, 0)];
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      if (part.removed) {
        const inserted = parts[i+1]?.added ? parts[++i].value : '';
        changes.push(replacement(part.value, inserted, offset));
      } else if (part.added) {
        changes.push({from:offset, insert:part.value});
        continue;
      }
      offset += part.value.length;
    }
    return changes;
  }
  function receive(next) {
    if (!editor) { host.firstChild.textContent = next; return; }
    const local = draft();
    if (local === next) return;
    receiving = true;
    try {
      editor.receive(remoteChanges(local, next));
    } finally {
      receiving = false;
    }
  }

  // The reader projection separates paragraphs with blank lines. Keep wrapped
  // lines together and stop for review if either side changes paragraph count.
  function merge(before, local, incoming) {
    if (local === before || local === incoming) return incoming;
    if (incoming === before) return local;
    const prior = before.split('\n\n'), ours = local.split('\n\n'), theirs = incoming.split('\n\n');
    if (ours.length !== prior.length || theirs.length !== prior.length) return null;
    for (let index = 0; index < prior.length; index++) {
      if (theirs[index] === prior[index]) continue;
      if (ours[index] !== prior[index] && ours[index] !== theirs[index]) return null;
      ours[index] = theirs[index];
    }
    return ours.join('\n\n');
  }
  function reconcile(current) {
    if (current.revision < base.revision) throw new Error('stale-context');
    if (current.revision === base.revision) {
      uncertain = null;
      return;
    }
    // A later peer edit can hide a committed write whose receipt was lost.
    // The old baseline would then misinterpret a local undo as no edit.
    let combined;
    if (uncertain && current.text === uncertain.text) combined = draft();
    else if (uncertain && current.revision > base.revision + 1 && draft() !== current.text) combined = null;
    else combined = merge(base.text, draft(), current.text);
    uncertain = null;
    if (combined === null) {
      clash = current;
      conflict.hidden = false;
      workspace.classList.add('live-clash');
      remoteText.textContent = current.text;
      message('live_conflict', true);
      return;
    }
    if (combined !== draft()) receive(combined);
    base = current;
  }
  async function resolveConflict(send) {
    const current = clash, local = draft();
    const label = send ? 'live_send_draft' : 'live_accept';
    if (!await lifecycle.confirmAction(L(send ? 'live_send_confirm' : 'live_discard_confirm'), L(label))) return;
    if (!current || clash !== current || local !== draft()) return;
    if (!send) receive(current.text);
    base = current;
    clash = null;
    conflict.hidden = true;
    remoteText.textContent = '';
    workspace.classList.remove('live-clash');
    refreshControls();
    schedule(0);
  }
  async function sync() {
    if (busy || syncing || composing || !base || clash || accessLost) return;
    const selected = base;
    syncing = selected;
    let delay = 1200;
    try {
      if (!uncertain && pending() && !offline) {
        uncertain = {number: base.number, revision: base.revision, text: draft()};
        firstEdit = 0;
        message('editor_saving');
        refreshControls();
        const saved = await requestLive(room, 'write', uncertain);
        if (selected !== base) return;
        base = saved;
        uncertain = null;
      } else {
        // After losing a receipt, read the authoritative revision before any new write.
        const current = await requestLive(room, 'read', {number:base.number, revision:base.revision});
        if (selected !== base || composing || accessLost) return;
        reconcile(current);
      }
      offline = false;
      if (!clash) synced();
      if (pending()) delay = 350;
    } catch (error) {
      if (selected !== base) return;
      offline = true;
      if (error.code === 'live-conflict' && uncertain) {
        delay = 0;
        uncertain = null;
      } else if ([400, 401, 403, 404, 409, 413].includes(error.status) ||
                 error.message === 'stale-context') {
        uncertain = null;
        checkAccess(error);
        if (error.status === 404 || error.status === 409) host.inert = accessLost = true;
        message(errorKey(error), true);
        delay = null;
      } else {
        message('live_offline', true);
        delay = 3000;
      }
    } finally {
      if (syncing === selected) {
        syncing = null;
        refreshControls();
        if (delay !== null) schedule(delay);
      }
    }
  }
  async function measure() {
    const number = base.number, text = draft(), session = room;
    const current = () => room === session && base?.number === number && draft() === text;
    analyze.disabled = true;
    metrics.textContent = L('editor_compare_metrics_loading');
    try {
      const opened = await lifecycle.request(new URL('manuscript-edit', api).href);
      if (!opened.ok) throw new Error('analysis');
      const {document, revision} = await opened.json();
      if (!current()) return;
      const response = await lifecycle.request(new URL('manuscript-compare', api).href, {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({document, revision, base_text:text, draft_text:text}),
      });
      const result = await response.json();
      if (!response.ok || !result.measurements?.draft) throw new Error('analysis');
      if (current()) metrics.textContent = manuscript.formatMetricsLine(result.measurements.draft);
    } catch (error) {
      if (current()) metrics.textContent = L('editor_compare_metrics_unavailable');
    } finally {
      analyze.disabled = false;
    }
  }
  async function compareLocal() {
    if (pending() || busy || !base) return;
    await perform(async () => {
      const selected = base;
      const chapter = room.chapters.find(item => item.number === base.number);
      const current = await requestLive(room, 'read', {number:base.number, original:true});
      if (selected !== base || pending() || current.revision !== base.revision || current.text !== draft()) {
        message('live_changed', true);
        return;
      }
      const proposal = {...chapter, original:current.original, text:current.text};
      dialog.close();
      if (window.LixityWorkbench?.state().view !== 'analysis') document.getElementById('tab-view-analysis').click();
      window.LixityWorkbench?.dispatch({type:'surface', value:'document'});
      let opened = false;
      try {
        opened = await manuscript.openSharedComparison(proposal);
      } finally {
        if (!opened) dialog.showModal();
      }
      if (!opened) { message('live_compare_failed', true); return; }
      busy = false;
      leave();
    });
  }
})();
