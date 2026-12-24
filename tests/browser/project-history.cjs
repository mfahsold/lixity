const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pythonFixture} = require('./support/python-fixture.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-project-history-'));
const data = pythonFixture(`
import json
import tempfile
from pathlib import Path
from lixity.server import build_server_dashboard
from lixity.research import api
from lixity.workspace_labels import WORKSPACE_LABELS
with tempfile.TemporaryDirectory() as directory:
    p = Path(directory) / 'synthetic-project'
    api.init(p, title='Synthetic project history')
    dossier = api.create_dossier(p, title='Synthetic dossier', body='Original synthetic notes.')
    decision = api.record_decision(p, title='Synthetic decision', rationale='Original synthetic decision.', dossier_ids=[dossier['dossier_id']])
    record = api.get_record(p, 'decision', decision['decision_id'])
    fixtures = {}
    for language in ('en','de','fr','es','it','pt','nl'):
        html, _ = build_server_dashboard(None, language=language, title='Synthetic project history',
                                         project_create_base='/synthetic/profile/Lixity')
        fixtures[language] = {'html': html, 'labels': WORKSPACE_LABELS[language]}
    print(json.dumps({'fixtures': fixtures, 'record': record,
                     'decisions': api.list_decisions(p), 'dossiers': api.list_dossiers(p)}))
`);
const recentKey = 'lixity:recent-projects';
const hostile = '/synthetic/<img src=x onerror=alert(1)>/manuscript.md';
const history = [' /synthetic/first ', '/synthetic/first', 42, null, {path: '/wrong'}, hostile,
  ...Array.from({length: 12}, (_, index) => '/synthetic/project-' + index)];

(async () => {
  const browser = await launchChromium();
  const errors = [];
  const opens = [];
  const creates = [];
  const saves = [];
  const environmentRequests = [];
  let result = {ok: true, reload: false, message: 'Synthetic project opened'};
  let resultStatus = null;
  let exampleFails = false;
  async function open({
    language = 'en', saved = history, blocked = false, initialized = false, desktop = false, desktopRecents = [], failCleanup = false,
  } = {}) {
    const context = await browser.newContext({viewport: {width: 1440, height: 1000}});
    const nativeHistory = {entries: desktopRecents, imported: false, fail: false};
    if (desktop) {
      await context.exposeFunction('testNativeRecentProjects', (action, ...args) => {
        if (nativeHistory.fail) throw new Error('Synthetic desktop history unavailable');
        const [value, title, language] = args;
        if (action === 'list' && value?.length) nativeHistory.importAttempts = (nativeHistory.importAttempts || 0) + 1;
        if (action === 'list' && !nativeHistory.imported && value?.length) {
          const known = new Set(nativeHistory.entries.map(entry => entry.path));
          nativeHistory.entries.push(...value.filter(item => !known.has(item)).map(item => ({path: item})));
          nativeHistory.imported = true;
        } else if (action === 'record') {
          nativeHistory.entries = [{path: value, title, language}, ...nativeHistory.entries.filter(entry => entry.path !== value)];
        } else if (action === 'remove') {
          nativeHistory.entries = nativeHistory.entries.filter(entry => entry.path !== value);
          nativeHistory.imported = true;
        } else if (action === 'clear') {
          nativeHistory.entries = [];
          nativeHistory.imported = true;
        }
        return nativeHistory.entries;
      });
    }
    await context.addInitScript(({saved, blocked, recentKey, desktop, failCleanup}) => {
      if (!sessionStorage.getItem('synthetic-history-seeded')) {
        if (typeof saved === 'string') localStorage.setItem(recentKey, saved);
        else if (saved !== null) localStorage.setItem(recentKey, JSON.stringify(saved));
        sessionStorage.setItem('synthetic-history-seeded', '1');
      }
      if (failCleanup) {
        const remove = Storage.prototype.removeItem;
        Storage.prototype.removeItem = function(key) {
          if (key !== recentKey) return remove.call(this, key);
          Storage.prototype.removeItem = remove;
          throw new DOMException('Synthetic cleanup failure');
        };
      }
      if (blocked) Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('Synthetic blocked storage', 'SecurityError'); }});
      if (desktop) {
        window.desktopRecentWrites = [];
        window.desktopPendingPaths = [];
        window.desktopPreferenceWrites = [];
        window.desktopEnvironmentReads = 0;
        window.desktopUpdateChecks = 0;
        window.desktopOpenedUrls = [];
        window.lixityDesktop = {
          version: 1,
          platform: 'macos',
          appRevision: '0123456789abcdef0123456789abcdef01234567',
          setWorkspaceTitle: async title => { window.desktopTitle = title; },
          setPreference: async (...entry) => window.desktopPreferenceWrites.push(entry),
          getRuntimeEnvironment: async () => {
            ++window.desktopEnvironmentReads;
            if (window.desktopEnvironmentUnavailable) throw new Error('Synthetic native diagnostic');
            return {
              ok: true,
              app: {version: '0.9.1', desktop_mode: true},
              tools: {pdftotext: true, pdftoppm: true, tesseract: true, ffmpeg: true, spacy: true, stanza: true},
              zotero: {status: 'ready', local_api_enabled: true, safe_refresh_available: true},
              audio_workers: [],
            };
          },
          checkForUpdates: () => new Promise((resolve, reject) => {
            ++window.desktopUpdateChecks;
            window.resolveDesktopUpdate = resolve;
            window.rejectDesktopUpdate = reject;
          }),
          openExternalUrl: async url => window.desktopOpenedUrls.push(url),
          pickProjectDirectory: async () => { throw new Error('Synthetic picker failure'); },
          takeOpenPath: async () => window.desktopPendingPaths.shift() || null,
          recentProjects: paths => window.testNativeRecentProjects('list', paths),
          recordRecentProject: (...entry) => {
            window.desktopRecentWrites.push(entry);
            return window.testNativeRecentProjects('record', ...entry);
          },
          removeRecentProject: selected => window.testNativeRecentProjects('remove', selected),
          clearRecentProjects: () => window.testNativeRecentProjects('clear'),
        };
      }
    }, {saved, blocked, recentKey, desktop, failCleanup});
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    page.on('pageerror', error => errors.push(error.message));
    await page.route('http://lixity.test/**', async route => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.pathname === '/api/project-open') {
        opens.push(request.postDataJSON());
        return route.fulfill({json: result, status: resultStatus || (result.ok ? 200 : 400)});
      }
      if (url.pathname === '/api/desktop/environment') {
        environmentRequests.push(url.search);
        return route.fulfill({json: {ok: true, app: {version: '0.9.1', desktop_mode: false}}});
      }
      if (url.pathname === '/api/project-create') {
        const payload = request.postDataJSON();
        creates.push(payload);
        if (payload.template === 'warehouse-4') {
          if (exampleFails) return route.fulfill({status: 500, json: {ok: false, code: 'example-unavailable'}});
          return route.fulfill({json: {ok: true, title: 'The Crate at Warehouse 4', language: 'en',
            workspace_root: '/synthetic/profile/Lixity/warehouse-4'}});
        }
        return route.fulfill({json: {ok: true, path: '/synthetic/profile/Lixity/first-draft',
          manuscript: '/synthetic/profile/Lixity/first-draft/manuscript.md'}});
      }
      if (url.pathname === '/api/project-paths') return route.fulfill({json: {
        ok: true, path: '/synthetic', parent: '/', truncated: false,
        entries: [{name: '<img src=x onerror=alert(1)>.md', path: hostile, kind: 'manuscript'}]
      }});
      if (url.pathname === '/api/research/status') return route.fulfill({json: {
        ok: true, initialized, project_root: '/synthetic', project_id: data.record.project_id,
        sources_count: 0, dossiers_count: 1, claims_count: 0, decisions_count: 1
      }});
      if (url.pathname === '/api/research/decisions') return route.fulfill({json: {ok: true, ...data.decisions}});
      if (url.pathname === '/api/research/dossiers') return route.fulfill({json: {ok: true, ...data.dossiers}});
      if (url.pathname === '/api/research/record') return route.fulfill({json: {ok: true, ...data.record}});
      if (url.pathname === '/api/research-record-revise') {
        saves.push(request.postDataJSON());
        return route.fulfill({json: {ok: false, message: 'Synthetic conflict'}, status: 409});
      }
      if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true, sources: [], claims: [], dossiers: [], decisions: []}});
      return route.fulfill({contentType: 'text/html', body: data.fixtures[language].html});
    });
    await page.goto('http://lixity.test/');
    return {context, page, nativeHistory};
  }
  try {
    if (!process.argv.includes('--labels-only')) {
      const {context, page} = await open();
      await page.evaluate(() => window.LixityDesktopBridge.openSystemStatus());
      const browserStatus = page.locator('#modal-desktop-environment [data-desktop-env-body]');
      await browserStatus.getByText('Local Browser', {exact: false}).waitFor();
      assert.deepEqual(environmentRequests, ['?probe_zotero=1']);
      await page.keyboard.press('Escape');
      assert.ok(await page.locator('#hero-btn-example').isVisible(), 'A local browser installation can also open the bundled example');
      assert.equal(await page.locator('#welcome-project-recent-list [data-recent-project-path]').count(), 8, 'Welcome shows a bounded, deduplicated recent list');
      assert.equal(await page.locator('#welcome-project-recent-list img').count(), 0);
      const before = opens.length;
      await page.locator('#welcome-project-recent-list [data-recent-project-path]').nth(1).click();
      assert.equal(await page.locator('#open-proj-path').inputValue(), hostile);
      assert.equal(opens.length, before, 'Selecting history does not open a project');
      // Regression: clicking a recent project inside the already-open modal must not throw InvalidStateError.
      const firstModalRecent = page.locator('#open-project-recent-list [data-recent-project-path]').first();
      const firstModalPath = await firstModalRecent.getAttribute('data-recent-project-path');
      await firstModalRecent.click();
      assert.equal(await page.locator('#open-proj-path').inputValue(), firstModalPath);
      assert.equal(await page.evaluate(() => document.activeElement && document.activeElement.id), 'open-proj-path');
      assert.deepEqual(errors, [], 'Clicking a recent project inside an already-open modal must not throw');
      await page.locator('#modal-project-open [data-close-modal]').first().click();
      await page.locator('#hero-btn-open-project').click();
      assert.ok(await page.locator('#open-project-chooser').isVisible());
      await page.locator('[data-open-path-kind=manuscript]').click();
      assert.equal(await page.locator('#open-proj-path').inputValue(), hostile);
      assert.equal(opens.length, before, 'Browsing only selects a path');
      const switchToImport = page.locator('#link-switch-to-import');
      assert.equal(await switchToImport.evaluate(button => getComputedStyle(button).textDecorationLine), 'none');
      await switchToImport.press('Enter');
      await page.waitForFunction(() => document.activeElement.id === 'import-dropzone');
      assert.ok(await page.locator('#modal-project-create').isVisible());
      assert.ok(await page.locator('#modal-project-open').isHidden());
      await page.locator('#modal-project-create [data-close-modal]').first().click();
      await page.locator('#hero-btn-open-project').click();
      await page.locator('#modal-project-open [data-close-modal]').first().click();
      const unchanged = await page.evaluate(key => localStorage.getItem(key), recentKey);
      await page.locator('#hero-btn-open-project').click();
      await page.locator('#open-proj-path').fill('/synthetic/missing');
      result = {ok: false, message: 'Synthetic open failure'};
      await page.locator('#btn-submit-open-project').click();
      await page.waitForFunction(() => !document.getElementById('open-project-status').hidden);
      assert.equal(await page.evaluate(key => localStorage.getItem(key), recentKey), unchanged, 'Failed opens do not alter history');
      assert.ok(await page.locator('#modal-project-open').isVisible());
      resultStatus = 500;
      result = {ok: true, message: 'Synthetic inconsistent success envelope'};
      await page.locator('#open-proj-path').fill('/synthetic/http-failed');
      await page.locator('#btn-submit-open-project').click();
      await page.waitForFunction(() => !document.getElementById('btn-submit-open-project').disabled);
      assert.ok(await page.locator('#modal-project-open').isVisible(), 'An HTTP error cannot count as a successful open');
      assert.equal(await page.evaluate(key => localStorage.getItem(key), recentKey), unchanged);
      resultStatus = null;
      await page.evaluate(() => {
        const key = 'lixity.manuscript-edition:/synthetic/accepted';
        localStorage.setItem(key, 'obsolete');
        const original = Storage.prototype.removeItem;
        Storage.prototype.removeItem = function(item) {
          if (item !== key) return original.call(this, item);
          Storage.prototype.removeItem = original;
          throw new DOMException('Synthetic removal failure');
        };
      });
      result = {ok: false, code: 'unknown-manuscript-edition', message: 'Unknown edition'};
      await page.locator('#open-proj-path').fill('/synthetic/accepted');
      await page.locator('#btn-submit-open-project').click();
      await page.waitForFunction(() => !document.getElementById('btn-submit-open-project').disabled);
      assert.equal(opens.at(-1).edition, 'obsolete');
      result = {ok: true, reload: false, message: 'Synthetic project opened'};
      await page.locator('#btn-submit-open-project').click();
      await page.waitForFunction(() => !document.getElementById('modal-project-open').open);
      assert.deepEqual(opens.at(-1), {path: '/synthetic/accepted'});
      const saved = await page.evaluate(key => JSON.parse(localStorage.getItem(key)), recentKey);
      assert.equal(saved[0], '/synthetic/accepted');
      assert.equal(saved.length, 8);
      assert.ok(saved.every(entry => typeof entry === 'string'), 'Only paths are stored');
      await page.reload();
      assert.equal(await page.locator('#welcome-project-recent-list [data-recent-project-path]').first().getAttribute('data-recent-project-path'), '/synthetic/accepted');
      const clearWelcome = page.locator('#welcome-project-recent [data-clear-recent-projects]');
      assert.equal(await clearWelcome.evaluate(button => getComputedStyle(button).textDecorationLine), 'none');
      await clearWelcome.press('Space');
      await page.waitForFunction(() => document.activeElement.id === 'hero-btn-open-project');
      await page.reload();
      assert.ok(await page.locator('#welcome-project-recent').isHidden(), 'Clearing history survives reload');
      await page.evaluate(key => localStorage.setItem(key, JSON.stringify(['/synthetic/accepted'])), recentKey);
      await page.reload();
      await page.locator('#hero-btn-open-project').click();
      await page.locator('#open-project-recent [data-clear-recent-projects]').press('Enter');
      await page.waitForFunction(() => document.activeElement.id === 'open-proj-choose');
      assert.ok(await page.locator('#open-project-recent').isHidden());
      await context.close();
      const paths = ['/synthetic/remove', '/synthetic/keep'];
      const transient = await open({saved: paths});
      const welcome = transient.page.locator('#welcome-project-recent');
      const remove = welcome.locator('.recent-project-del').first();
      const status = welcome.locator('[data-recent-project-status]');
      for (const method of ['getItem', 'setItem']) {
        await transient.page.evaluate(({method, recentKey}) => {
          const original = Storage.prototype[method];
          Storage.prototype[method] = function(key, ...args) {
            if (key !== recentKey) return original.call(this, key, ...args);
            Storage.prototype[method] = original;
            throw new DOMException('Synthetic storage failure');
          };
        }, {method, recentKey});
        await remove.click();
        assert.deepEqual(await transient.page.evaluate(key => JSON.parse(localStorage.getItem(key)), recentKey), paths);
        assert.equal(await welcome.locator('.recent-project-del').count(), 2);
        assert.ok(await status.isVisible());
      }
      await remove.click();
      assert.ok(await status.isHidden());
      await transient.page.reload();
      assert.deepEqual(await transient.page.evaluate(key => JSON.parse(localStorage.getItem(key)), recentKey), paths.slice(1));
      await transient.context.close();
      for (const scenario of [{saved: '{broken'}, {saved: {path: '/not-an-array'}}, {blocked: true}]) {
        const check = await open(scenario);
        assert.ok(await check.page.locator('#welcome-project-recent').isHidden());
        await check.page.locator('#hero-btn-open-project').click();
        assert.ok(await check.page.locator('#open-project-chooser').isVisible(), 'Chooser remains usable without history');
        if (scenario.blocked) {
          await check.page.locator('[data-open-path-kind=manuscript]').click();
          await check.page.locator('#btn-submit-open-project').click();
          await check.page.waitForFunction(() => !document.getElementById('modal-project-open').open);
          assert.ok(await check.page.locator('#welcome-project-recent').isHidden(), 'A successful open remains usable when history cannot be stored');
        }
        await check.context.close();
      }
      const nativePath = '/synthetic/native-project';
      const legacyPath = '/synthetic/legacy-project';
      const missingPath = '/synthetic/missing-project';
      const cleanup = await open({desktop: true, saved: [legacyPath], failCleanup: true});
      await cleanup.page.locator('#welcome-project-recent [data-recent-project-status]').waitFor();
      assert.equal(await cleanup.page.locator('#welcome-project-recent .recent-project-del').count(), 1);
      await cleanup.page.locator('#hero-btn-open-project').click();
      await cleanup.page.waitForFunction(key => localStorage.getItem(key) === null, recentKey);
      assert.equal(cleanup.nativeHistory.importAttempts, 1);
      await cleanup.context.close();
      const desktop = await open({desktop: true, saved: [nativePath, legacyPath], desktopRecents: [
        {path: nativePath, title: 'Native project title'}, {path: missingPath, exists: false},
      ]});
      try {
        const page = desktop.page;
        await page.evaluate(() => window.LixityDesktopBridge.openSystemStatus());
        const environmentStatus = page.locator('#modal-desktop-environment [data-desktop-env-body]');
        await environmentStatus.getByText('Zotero Local Bridge', {exact: false}).waitFor();
        const environmentText = await environmentStatus.innerText();
        for (const label of ['Tesseract (OCR)', 'Zotero Local Bridge', 'spaCy (Grammatical Tense)', 'Stanza (Grammatical Tense)']) {
          assert.match(environmentText, new RegExp(label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ':\\s*Available'));
        }
        await page.keyboard.press('Escape');
        const workspaceRoot = '/synthetic/Manuskript über Regen';
        const configuration = `${workspaceRoot}/lixity.toml`;
        const recentList = page.locator('#welcome-project-recent-list');
        const card = selected => recentList.locator('[data-recent-project-path="' + selected + '"]');
        await card(legacyPath).waitFor();
        assert.equal(await card(nativePath).count(), 1);
        assert.ok((await card(nativePath).innerText()).includes('Native project title'));
        assert.ok(await card(missingPath).isDisabled());
        assert.ok((await card(missingPath).innerText()).includes(data.fixtures.en.labels.project_structure_state_missing));
        assert.equal(await page.evaluate(key => localStorage.getItem(key), recentKey), null, 'Successful migration removes the desktop origin copy');
        await card(legacyPath).locator('..').getByRole('button', {name: /Remove/}).click();
        await card(legacyPath).waitFor({state: 'detached'});
        await page.evaluate(({recentKey, legacyPath}) => localStorage.setItem(recentKey, JSON.stringify([legacyPath])), {recentKey, legacyPath});
        await page.reload();
        await card(nativePath).waitFor();
        assert.equal(await card(legacyPath).count(), 0, 'A stale origin cannot restore a removed entry');
        desktop.nativeHistory.fail = true;
        await page.locator('#welcome-project-recent [data-clear-recent-projects]').click();
        await page.getByText(data.fixtures.en.labels.recent_projects_clear_failed).first().waitFor();
        assert.ok(await card(nativePath).isVisible(), 'Failed native clear preserves the rendered history');
        desktop.nativeHistory.fail = false;
        await page.locator('#welcome-project-recent [data-clear-recent-projects]').click();
        await page.locator('#welcome-project-recent').waitFor({state: 'hidden'});
        await page.evaluate(({recentKey, legacyPath}) => localStorage.setItem(recentKey, JSON.stringify([legacyPath])), {recentKey, legacyPath});
        await page.reload();
        await page.waitForFunction(key => localStorage.getItem(key) === null, recentKey);
        assert.ok(await page.locator('#welcome-project-recent').isHidden(), 'Cleared native history survives reload and stale local storage');

        result = {ok: false, code: 'path-missing', message: 'PRIVATE_PATH'};
        await page.evaluate(selected => window.dispatchEvent(new CustomEvent('lixity:desktop-open-path', {detail: selected})), configuration);
        const failure = page.locator('.desktop-save-toast [role="alert"]');
        await failure.waitFor();
        assert.equal(await failure.innerText(), data.fixtures.en.labels.desktop_project_open_failed);
        assert.equal(await page.evaluate(() => desktopRecentWrites.length), 0);
        await page.locator('.desktop-save-toast button').click();
        result = {ok: true, workspace_root: workspaceRoot, title: 'Synthetic selected project', language: 'de'};
        const nativeOpen = page.waitForResponse('http://lixity.test/api/project-open');
        await page.evaluate(selected => {
          window.desktopPendingPaths.push(selected);
          window.dispatchEvent(new Event('lixity:desktop-open-path'));
        }, configuration);
        await nativeOpen;
        assert.deepEqual(opens.at(-1), {path: configuration}, 'The desktop bridge forwards the exact file selector');
        await page.waitForFunction(() => window.desktopRecentWrites.length === 1);
        result = {ok: true, reload: false, message: 'Synthetic project opened'};
        await page.locator('#hero-btn-open-project').click();
        await page.locator('#open-project-chooser:not([hidden])').waitFor();
        await page.keyboard.press('Escape');
        await page.locator('#modal-project-open[open]').waitFor({state: 'hidden'});
        await page.locator('#hero-btn-write').click();
        await page.locator('#new-proj-title:focus').waitFor();
        assert.equal(creates.length, 0, 'Opening the editor setup does not create a project');
        assert.match(await page.locator('#new-proj-path-help').textContent(), /\/synthetic\/profile\/Lixity/);
        await page.locator('#new-proj-title').fill('First draft');
        await page.locator('#btn-submit-create-project').click();
        await page.locator('#modal-project-create[open]').waitFor({state: 'hidden'});
        assert.equal(creates[0].path, '', 'The backend resolves the displayed default');
        assert.deepEqual(await page.evaluate(() => desktopRecentWrites), [
          [workspaceRoot, 'Synthetic selected project', 'de'],
          ['/synthetic/profile/Lixity/first-draft', 'First draft', 'en']
        ]);
        assert.equal(await page.evaluate(key => localStorage.getItem(key), recentKey), null, 'Native opens and creates use only the desktop store');
      } finally { await desktop.context.close(); }

      const {context: sampleContext, page: samplePage} = await open({desktop: true, saved: [], language: 'de'});
      try {
        await samplePage.waitForFunction(() => window.desktopTitle ===
          document.querySelector('.workspace-shell .project-header h1').textContent.trim());
        assert.equal(await samplePage.locator('html').getAttribute('data-desktop-platform'), 'macos');
        await samplePage.evaluate(() => window.dispatchEvent(new CustomEvent('lixity:desktop-theme', {detail: 'dark'})));
        await samplePage.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
        assert.deepEqual(await samplePage.evaluate(() => window.desktopPreferenceWrites), []);
        await samplePage.evaluate(() => window.dispatchEvent(new CustomEvent('lixity:desktop-theme', {detail: null})));
        await samplePage.waitForFunction(() => !document.documentElement.dataset.theme);
        assert.equal(await samplePage.evaluate(() => desktopUpdateChecks), 0, 'Desktop startup makes no update check');
        const updates = samplePage.locator('#modal-desktop-environment');
        const updateAction = updates.getByRole('button', {name: data.fixtures.de.labels.desktop_env_check_updates});
        const updateStatus = updates.getByRole('status');
        const menuAction = () => samplePage.evaluate(() => window.dispatchEvent(new CustomEvent('lixity:desktop-menu', {detail: 'help-check-updates'})));
        await menuAction();
        await updateAction.waitFor();
        const closeLabel = data.fixtures.de.labels.modal_close;
        await updates.locator('.modal-footer').getByRole('button', {name: closeLabel, exact: true}).waitFor();
        assert.equal(await updates.locator('.modal-close').getAttribute('aria-label'), closeLabel);
        await updates.getByText('Build-Stand', {exact: false}).waitFor();
        assert.equal(await updates.locator('code[title="0123456789abcdef0123456789abcdef01234567"]').textContent(), '01234567');
        assert.equal(await samplePage.evaluate(() => desktopEnvironmentReads), 1, 'Desktop status uses native IPC');
        assert.ok(await updateAction.isDisabled());
        await menuAction();
        assert.equal(await samplePage.evaluate(() => desktopUpdateChecks), 1, 'An in-flight check prevents duplicates');
        const reply = (status, tag) => samplePage.evaluate(({status, tag}) => window.resolveDesktopUpdate({
          status, latest_tag: tag, current_version: '0.9.1', guide_url: 'https://lixity.de/guides/installation.html#desktop',
        }), {status, tag});
        const downloadLink = updates.getByRole('button', {name: data.fixtures.de.labels.desktop_env_open_downloads});
        await reply('no_public_installer', null);
        await updateStatus.getByText(data.fixtures.de.labels.desktop_env_no_public_installer).waitFor();
        assert.equal(await downloadLink.count(), 0);
        await updateAction.press('Enter');
        await reply('no_matching_installer', 'v0.10.0');
        await updateStatus.getByText(data.fixtures.de.labels.desktop_env_no_matching_installer).waitFor();
        assert.equal(await downloadLink.count(), 0);
        await updateAction.press('Enter');
        await reply('available', 'v0.10.0');
        await updateStatus.getByText(data.fixtures.de.labels.desktop_env_update_available).waitFor();
        await downloadLink.click();
        assert.deepEqual(await samplePage.evaluate(() => desktopOpenedUrls), ['https://lixity.de/guides/installation.html#desktop']);
        await updateAction.press('Enter');
        await samplePage.evaluate(() => window.rejectDesktopUpdate(new Error('Synthetic unreachable catalog')));
        await updateStatus.getByText(data.fixtures.de.labels.desktop_env_update_failed).waitFor();
        assert.ok(await updateAction.isEnabled());
        await samplePage.keyboard.press('Escape');
        await samplePage.evaluate(() => {
          window.desktopEnvironmentUnavailable = true;
          return window.LixityDesktopBridge.openSystemStatus();
        });
        await updates.getByText(data.fixtures.de.labels.desktop_env_error).waitFor();
        assert.equal(await samplePage.evaluate(() => desktopEnvironmentReads), 2);
        assert.deepEqual(environmentRequests, ['?probe_zotero=1'], 'Desktop failures stay in the native contract');
        await samplePage.keyboard.press('Escape');
        const sampleButton = samplePage.getByRole('button', {name: data.fixtures.de.labels.welcome_sample_action});
        exampleFails = true;
        await sampleButton.press('Enter');
        await samplePage.getByText(data.fixtures.de.labels.welcome_sample_error).waitFor();
        assert.ok(await sampleButton.isEnabled());

        exampleFails = false;
        await sampleButton.press('Enter');
        await samplePage.waitForFunction(() => window.desktopRecentWrites.length === 1);
        assert.deepEqual(creates.at(-1), {template: 'warehouse-4'});
        assert.deepEqual(await samplePage.evaluate(() => desktopRecentWrites), [
          ['/synthetic/profile/Lixity/warehouse-4', 'The Crate at Warehouse 4', 'en']
        ]);
      } finally { await sampleContext.close(); }
    }
    for (const language of ['en','de','fr','es','it','pt','nl']) {
      const {context, page} = await open({language, saved: ['/synthetic/first', hostile], initialized: true, desktop: true});
      for (const width of [1440, 320]) {
        await page.setViewportSize({width, height: 1000});
        if (!process.argv.includes('--labels-only')) {
          const hero = page.locator('#welcome-hero');
          const labels = data.fixtures[language].labels;
          assert.equal(await page.locator('#project-actions').getAttribute('open'), null);
          assert.ok(await hero.getByRole('button', {name: labels.welcome_open_action}).isVisible());
          assert.ok(await hero.getByRole('link', {name: labels.welcome_example}).isVisible());
          const liveExample = hero.getByRole('link', {name: labels.welcome_example});
          const report = language === 'en' ? 'demo/report.html' : `demo/${language}/report.html`;
          assert.equal(await liveExample.getAttribute('href'), 'https://lixity.de/' + report);
          assert.equal(await hero.locator('.welcome-option:has([data-open-workshop]) p').textContent(), labels.welcome_practice_help);
          assert.ok(await hero.evaluate(node => Boolean(node.querySelector('#welcome-project-recent').compareDocumentPosition(
            node.querySelector('.welcome-actions')) & Node.DOCUMENT_POSITION_FOLLOWING)), 'Recent projects come first');
          const showSample = hero.getByRole('button', {name: labels.welcome_sample_action});
          assert.ok(await showSample.isVisible());
          assert.equal(await hero.locator('.welcome-actions > li').first().getAttribute('id'), 'welcome-sample');
          assert.ok((await showSample.getAttribute('class')).split(' ').includes('primary'));

          assert.equal(await showSample.getAttribute('aria-describedby'), 'welcome-sample-help');
          assert.equal(await hero.locator('#welcome-sample-help').textContent(), labels.welcome_sample_help);
          const write = hero.getByRole('button', {name: labels.welcome_write_action});
          await write.press('Enter');
          await page.locator('#new-proj-title:focus').waitFor();
          await page.keyboard.press('Escape');
          const importButton = hero.getByRole('button', {name: labels.welcome_import_action});
          await importButton.click();
          await page.locator('#import-dropzone:focus').waitFor();
          await page.keyboard.press('Escape');
          assert.ok(await hero.evaluate(element => element.scrollWidth <= element.clientWidth));
          assert.equal(await page.locator('#welcome-project-recent-list [data-recent-project-path]').count(), 2);
          await page.screenshot({path: path.join(artifacts, `recent-${language}-${width}.png`)});
        }
        await page.locator('#tab-view-research').click();
        await page.locator('[data-rtab=decisions]').click();
        await page.locator('[data-research-revise=decision]').click();
        await page.locator('#research-revision-field-rationale').waitFor();
        const correction = page.locator('[name=research_revision_change_kind][value=correction]');
        const supersession = page.locator('[name=research_revision_change_kind][value=supersession]');
        if (language === 'en') {
          assert.ok((await correction.locator('..').textContent()).includes('Fix an error'));
          assert.ok((await supersession.locator('..').textContent()).includes('Update the content or decision'));
          assert.ok((await page.locator('#research-revision-kind').textContent()).includes('Version 1'));
        }
        assert.ok(!(await page.locator('#research-revision-kind').textContent()).includes(data.record.record.id));
        assert.equal(await page.locator('#research-revision-technical').count(), 0);
        assert.ok(!(await page.locator('#modal-research-revision').innerText()).includes(data.record.snapshot));
        await page.screenshot({path: path.join(artifacts, `revision-${language}-${width}.png`)});
        if (language === 'en' && width === 1440) {
          await page.locator('#research-revision-field-rationale').fill('Synthetic updated rationale.');
          await supersession.check();
          await page.locator('#research-revision-reason').fill('Synthetic author update.');
          await page.locator('#research-revision-save').click();
          await page.waitForFunction(() => !document.getElementById('research-revision-status').hidden);
          assert.equal(saves.at(-1).change_kind, 'supersession', 'Friendly wording preserves the wire enum');
          assert.equal(saves.at(-1).expected_snapshot, data.record.snapshot);
          assert.equal(await page.locator('#research-revision-field-rationale').inputValue(), 'Synthetic updated rationale.');
        }
        await page.locator('#modal-research-revision [data-close-modal]').first().click();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      }
      await context.close();
    }
    assert.deepEqual(errors, []);
    console.log(`Desktop sample, recent projects and clear revision wording passed in seven locales at 1440/320. Screenshots: ${artifacts}`);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
