// Exercise two independent local workspaces through the installed editor's own bootstrap.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync, spawn} = require('node:child_process');
const {once} = require('node:events');
const {createInterface} = require('node:readline');
const {launchChromium, playwrightModule} = require('../../../scripts/browser_tools.cjs');
const {awaitHeld} = require('../../../tests/browser/support/await-held.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const {randomBytes} = require('node:crypto');

const first = 'A quiet morning beside the river.';
const last = 'The red lantern was lit.';
const original = '## Arrival\n\n' + first + '\n\n' + last + '\n\n## Private\n\nDo not share this.\n\n## Return\n\nThe boat moved.\n';
// Match the Tauri startup and one-time handshake, with a separate cookie jar per client.
async function desktop(page, directory, servers) {
  const interpreter = process.env.PYTHON_BIN || path.resolve('.venv/bin/python');
  const nonce = randomBytes(32).toString('hex');
  const server = spawn(interpreter, ['-I', '-B', '-m', 'lixity', 'serve', '--_desktop-mode',
    '--host', '127.0.0.1', '--port', '0', path.join(directory, 'lixity.toml')], {
    cwd:directory, stdio:['pipe', 'pipe', 'ignore'], env:{...process.env, LIXITY_LANG:'en'},
  });
  servers.push(server);
  server.stdin.end(JSON.stringify({parent_pid: process.pid, secret:randomBytes(32).toString('hex'), handshake_nonce:nonce}) + '\n');
  const lines = createInterface({input:server.stdout});
  const ready = JSON.parse((await awaitHeld(lines[Symbol.asyncIterator]().next(), 'desktop startup')).value);
  assert.equal(ready.schema_version, 'lixity-desktop-ready/1');
  assert.equal(ready.host, '127.0.0.1');
  const base = 'http://127.0.0.1:' + ready.port;
  assert.equal((await fetch(base + '/')).status, 403);
  const handshake = await page.request.get(base + '/_desktop/handshake?nonce=' + nonce, {maxRedirects:0});
  assert.equal(handshake.status(), 303);
  await page.goto(base + '/');
}

async function connect(page, token) {
  await page.locator('#live-open').click();
  await page.locator('#live-token').fill(token);
  await page.locator('#live-connect').click();
}
async function confirm(page) {
  await page.locator('#action-confirmation [value="confirm"]').click();
}
async function invite(page, name, role) {
  await page.locator('#live-name').fill(name);
  await page.locator('#live-role').selectOption(role);
  await page.locator('#live-invite').click();
  await page.locator('#live-code').waitFor();
  const token = await page.locator('#live-code').inputValue();
  await page.locator('#live-hide-code').click();
  return token;
}
const content = page => page.locator('#live-editor .cm-content');
async function replace(page, value) {
  await content(page).focus();
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.insertText(value);
}
async function synced(page, revision) {
  await expect(page.locator('#live-status')).toHaveText('Synced · Revision ' + revision, {timeout:12000});
}
async function verifyLayout(page) {
  assert.ok(await page.locator('#live-room').evaluate(dialog =>
    [dialog, ...dialog.querySelectorAll('.modal-card, .modal-body, .row, .modal-footer')].every(element =>
      element.scrollWidth <= element.clientWidth + 2)));
}

async function run() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-live-'));
  const binary = process.argv[2];
  const servers = [], errors = [];
  let service, browser;
  try {
    let owner, origin;
    if (binary) {
      const room = path.join(root, 'room');
      owner = JSON.parse(execFileSync(binary, ['init-live', room])).token;
      service = spawn(binary, ['live', room, '0'], {stdio:['ignore', 'pipe', 'inherit']});
      const [address] = await awaitHeld(once(createInterface({input:service.stdout}), 'line'), 'live room startup');
      assert.match(address, /^127\.0\.0\.1:\d+$/);
      origin = 'http://' + address;
    } else {
      // The private harness can forward a disposable Pi room over an SSH loopback.
      ({owner, origin} = JSON.parse(fs.readFileSync(0, 'utf8')));
      assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
    }
    browser = await launchChromium();
    async function workspace(name, width, text) {
      const directory = path.join(root, name);
      fs.mkdirSync(directory);
      fs.writeFileSync(path.join(directory, 'book.md'), text);
      fs.writeFileSync(path.join(directory, 'lixity.toml'),
        'manuscript="book.md"\nlanguage="en"\n[collaboration]\nenabled=true\nreview_url="' + origin + '"\n');
      const page = await browser.newPage({viewport:{width, height:800}});
      page.on('pageerror', error => errors.push(error.message));
      page.setDefaultTimeout(7500);
      await desktop(page, directory, servers);
      return page;
    }
    const author = await workspace('author', 1280, original);
    const editor = await workspace('editor', 320, '## Local\n\nA different local project.\n');
    await connect(author, owner);
    await author.locator('#live-room input[value="1"]').check();
    await author.locator('#live-room input[value="3"]').check();
    await author.locator('#live-publish').click();
    await confirm(author);
    await synced(author, 1);
    await author.locator('.live-admin summary').click();
    const token = await invite(author, 'Editor', 'editor');
    const readOnly = await invite(author, 'Reader', 'reader');
    await author.locator('.live-admin summary').click();
    await connect(editor, '0'.repeat(64));
    await expect(editor.locator('#live-status')).toContainText('Access denied');
    await editor.locator('#live-token').fill(readOnly);
    await editor.locator('#live-connect').click();
    await synced(editor, 1);
    await expect(editor.locator('#live-editor pre')).toContainText(first);
    await expect(content(editor)).toHaveCount(0);
    await editor.locator('#live-close').click();
    let release, started;
    const wait = new Promise(resolve => { release = resolve; });
    const held = new Promise(resolve => { started = resolve; });
    await editor.route('**/api/collaboration-live', async route => {
      if (route.request().postDataJSON().action === 'read') {
        started();
        await wait;
      }
      return route.continue();
    });
    try {
      await connect(editor, token);
      await awaitHeld(held, 'initial shared chapter');
      await expect(editor.locator('#live-close')).toBeDisabled();
      await expect(editor.locator('#live-analyze')).toBeHidden();
    } finally { release(); }
    await synced(editor, 1);
    await editor.unroute('**/api/collaboration-live');
    assert.deepEqual(await editor.locator('#live-chapter option').evaluateAll(all => all.map(item => item.value)), ['1','3']);
    await verifyLayout(editor);
    await verifyLayout(author);
    const changed = 'Über dem Fluss. 🌅';
    await replace(author, changed + '\n\n' + last);
    await synced(editor, 2);
    await expect(content(editor)).toContainText(changed);
    await editor.locator('#live-chapter').selectOption('3');
    await expect(content(editor)).toHaveText('The boat moved.');
    await author.locator('#live-chapter').selectOption('3');
    await expect(content(author)).toHaveText('The boat moved.');
    await replace(author, 'First.\n\nMiddle.\n\nLast.');
    await synced(editor, 2);
    await content(editor).locator('.cm-line').nth(2).click();
    await editor.keyboard.press('End');
    await editor.keyboard.insertText('!');
    await synced(author, 3);
    await replace(author, 'New first.\n\nMiddle.!\n\nNew last.');
    await synced(editor, 4);
    await editor.keyboard.press('ControlOrMeta+z');
    await synced(author, 5);
    assert.deepEqual(await content(author).locator('.cm-line').allTextContents(),
      ['New first.', '', 'Middle.', '', 'New last.']);
    await author.locator('#live-chapter').selectOption('1');
    await synced(author, 2);
    await editor.locator('#live-chapter').selectOption('1');
    await expect(content(editor)).toContainText(changed);
    await editor.locator('#live-analyze').click();
    await expect(editor.locator('#live-room .ctl-note[role=status]')).toContainText('words');
    // Keep the editor offline while the author commits a change in a different paragraph.
    await editor.context().setOffline(true);
    await replace(editor, changed + '\n\nThe light went out.');
    await expect(editor.locator('#live-status')).toContainText('Disconnected');
    await replace(author, first + '\n\n' + last);
    await synced(author, 3);
    await editor.context().setOffline(false);
    await synced(author, 4);
    await expect(content(author)).toContainText('The light went out.');
    await expect(content(author)).toContainText(first);
    // Drop a successful receipt after the host has committed. Read before retrying.
    let dropped = false, writes = 0;
    await editor.route('**/api/collaboration-live', async route => {
      if (route.request().postDataJSON().action !== 'write') return route.continue();
      writes++;
      const response = await route.fetch();
      if (dropped) return route.fulfill({response});
      dropped = true;
      return route.abort();
    });
    await replace(editor, 'A gust came.\n\nThe light went out.');
    await synced(editor, 5);
    assert.equal(writes, 1);
    await editor.unroute('**/api/collaboration-live');
    await synced(author, 5);
    // The write lands, the author changes a different paragraph, and the
    // editor returns to the pre-write draft before receiving any receipt.
    let committed, drop;
    const written = new Promise(resolve => { committed = resolve; });
    const receipt = new Promise(resolve => { drop = resolve; });
    await editor.route('**/api/collaboration-live', async route => {
      if (route.request().postDataJSON().action !== 'write') return route.continue();
      const response = await route.fetch();
      assert.equal(response.status(), 200);
      committed();
      await receipt;
      return route.abort();
    });
    try {
      await replace(editor, 'A strong gust came.\n\nThe light went out.');
      await awaitHeld(written, 'committed change with delayed receipt');
      await replace(editor, 'A gust came.\n\nThe light went out.');
      await synced(author, 6);
      await replace(author, 'A strong gust came.\n\nThe light came back.');
      await synced(author, 7);
    } finally { drop(); }
    await expect(editor.locator('#live-remote')).toContainText('The light came back.', {timeout:10000});
    await expect(content(editor)).toContainText('A gust came.');
    await editor.unroute('**/api/collaboration-live');
    await editor.locator('#live-use-shared').click();
    await confirm(editor);
    await synced(editor, 7);
    await editor.context().setOffline(true);
    await replace(editor, 'My local draft.');
    await expect(editor.locator('#live-status')).toContainText('Disconnected');
    await replace(author, 'The author changed the same line.');
    await synced(author, 8);
    await editor.context().setOffline(false);
    await expect(editor.locator('#live-remote')).toHaveText('The author changed the same line.', {timeout:10000});
    await expect(content(editor)).toHaveText('My local draft.');
    await verifyLayout(editor);
    await expect(editor.locator('#live-close')).toBeDisabled();
    await replace(editor, 'Both versions reviewed.');
    await editor.locator('#live-use-draft').click();
    await confirm(editor);
    await synced(author, 9);
    await expect(content(author)).toHaveText('Both versions reviewed.');
    await author.locator('.live-admin summary').click();
    await author.locator('.live-admin .row').filter({hasText:'Editor'}).locator('button').click();
    await confirm(author);
    await expect(editor.locator('#live-status')).toContainText('Access denied');
    await expect(editor.locator('#live-editor')).toHaveJSProperty('inert', true);
    await author.locator('#live-compare').click();
    const draft = author.locator('#manuscript-comparison-draft');
    await expect(draft).toHaveValue(original.replace(first + '\n\n' + last, 'Both versions reviewed.'));
    assert.equal(fs.readFileSync(path.join(root, 'author/book.md'), 'utf8'), original);
    await author.locator('#manuscript-comparison-use').click();
    assert.equal(fs.readFileSync(path.join(root, 'author/book.md'), 'utf8'), original);
    await author.locator('#manuscript-save').click();
    await author.locator('#manuscript-save-status[data-state=saved]').waitFor();
    assert.equal(fs.readFileSync(path.join(root, 'author/book.md'), 'utf8'),
      original.replace(first + '\n\n' + last, 'Both versions reviewed.'));
    assert.equal(fs.readFileSync(path.join(root, 'editor/book.md'), 'utf8'), '## Local\n\nA different local project.\n');
    assert.deepEqual(errors, []);
    console.log('Live editing passed across two workspaces, including reader, reconnect, lost receipt, conflict, revocation and comparison.');
  } finally {
    if (browser) await browser.close();
    if (service) servers.push(service);
    await Promise.all(servers.map(async server => {
      if (server.exitCode !== null || server.signalCode !== null) return;
      const exited = once(server, 'exit');
      server.kill();
      await exited;
    }));
    fs.rmSync(root, {recursive:true, force:true});
  }
}
run().catch(error => {console.error(error); process.exitCode = 1;});
