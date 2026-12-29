const {openProjectActions} = require('./support/project-actions.cjs');
const {assertSelectGeometry} = require('./support/select-geometry.cjs');
const fs = require('node:fs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const path = require('node:path');
const assert = require('node:assert/strict');

const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const {fixtures, standalone, languageCases} = pythonFixture(`
import json
from lixity.language import get_language_profile
from lixity.workspace_labels import WORKSPACE_LABELS
from dashboard_fixtures import full_dashboard as render
original = render.__globals__['render_dashboard']
fixtures = {}
for language in ('en', 'de', 'fr', 'es', 'it', 'pt', 'nl'):
    labels = {**get_language_profile(language).labels, **WORKSPACE_LABELS[language]}
    def localized(*args, **kwargs):
        return original(*args, **{**kwargs, 'title': 'Das synthetische Stadtarchiv und die lange Geschichte seiner verschwundenen Briefe: Eine Arbeitsfassung mit ausführlichem Titel',
                        'manuscript_name': 'synthetisches_stadtarchiv_arbeitsfassung.md', 'labels': labels, 'language_key': language,
                        'current_language': language})
    render.__globals__['render_dashboard'] = localized
    fixtures[language] = {'html': render(), 'labels': labels}
def standalone(*args, **kwargs):
    return original(*args, **kwargs, language_key='en', current_language='en',
                    enabled_actions=['analyze', 'rebuild'])
render.__globals__['render_dashboard'] = standalone
standalone_html = render()
language_cases = {}
for configured in ('generic', 'auto', 'unknown'):
    def current_language_case(*args, **kwargs):
        return original(*args, **{**kwargs, 'language_key': 'en', 'current_language': configured})
    render.__globals__['render_dashboard'] = current_language_case
    language_cases[configured] = render()
print(json.dumps({'fixtures': fixtures, 'standalone': standalone_html, 'languageCases': language_cases}))
`, {root});
const screenshotDir = fs.mkdtempSync('/tmp/lixity-project-controls-');
const syntheticContent = '## Synthetic chapter\r\n\r\nThe rain stopped.\r\nA café opened.\r\n';
const retryFile = path.join(screenshotDir, 'accepted.MD');
fs.writeFileSync(retryFile, syntheticContent);
const hostileFilename = 'chapter-<img onerror=alert(1)>.markdown';
const readStateOnly = process.argv.includes('--read-state-only');

async function checkProjectNavigationOrder(browser) {
  const page = await browser.newPage();
  const first = '/w/' + 'a'.repeat(32) + '/', latest = '/w/' + 'b'.repeat(32) + '/';
  const arrivals = [];
  page.on('request', request => {if (request.isNavigationRequest() && new URL(request.url()).pathname.startsWith('/w/')) arrivals.push(new URL(request.url()).pathname);});
  try {
    await page.route('http://localhost/**', async route => {
      if (route.request().method() === 'POST') {
        const value = route.request().postDataJSON();
        if (value.path === 'latest') await new Promise(resolve => setTimeout(resolve, 100));
        return route.fulfill({json:{ok:true,reload:true,workspace_url:value.path === 'latest' ? latest : first}});
      }
      return route.fulfill({contentType:'text/html',body:fixtures.en.html});
    });
    await page.goto('http://localhost/');
    await page.evaluate(async () => {await Promise.all([
      runAction('project-open', {path:'first'}), runAction('project-open', {path:'latest'})
    ]);});
    await page.waitForURL(url => url.pathname === latest, {timeout:5000});
    assert.equal(new URL(page.url()).pathname, latest, 'Only the latest explicit project selection may navigate');
    assert.deepEqual(arrivals, [latest], 'An older selection must not trigger an intermediate navigation');
  } finally {await page.close();}
}

async function checkExplicitProjectLanguage(browser) {
  for (const [configured, html] of Object.entries(languageCases)) {
    const page = await browser.newPage({viewport:{width:320,height:900}});
    const submissions = [];
    try {
      await page.route('http://lixity.test/**', route => {
        if (route.request().method() === 'POST') {
          submissions.push(route.request().postDataJSON());
          return route.fulfill({status:400, json:{ok:false,message:'Synthetic test'}});
        }
        return route.fulfill({contentType:'text/html',body:html});
      });
      await page.goto('http://lixity.test/');
      await openProjectActions(page);
      await page.locator('#btn-modal-new-project').click();
      const importLanguage = page.locator('#import-proj-lang');
      await assertSelectGeometry(importLanguage, 'Import language');
      assert.equal(await importLanguage.inputValue(), configured === 'generic' ? 'generic' : '');
      await page.locator('#import-file-input').setInputFiles({name:'synthetic.md',mimeType:'text/markdown',
        buffer:Buffer.from('# Synthetic\n\n## First\n\nHello world.\n\n```\n## Fake\n```\n')});
      await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'synthetic.md');
      assert.ok(await page.locator('#import-fpc-stats').textContent().then(text => text.includes('Rough estimate')));
      assert.ok(await page.locator('#import-preview-box').textContent().then(text => text.includes('may count words and chapters differently')));
      if (configured !== 'generic') {
        await page.locator('#btn-submit-import-project').click();
        assert.equal(submissions.length, 0, 'Import also requires a deliberate choice');
        await importLanguage.selectOption('generic');
      }
      await page.locator('#btn-submit-import-project').click();
      await page.waitForFunction(() => document.querySelector('#import-project-status')?.textContent.includes('Synthetic test'));
      assert.equal(submissions.length, 1);
      assert.equal(submissions[0].language, 'generic');
      submissions.length = 0;
      await page.locator('#tab-btn-scratch').click();
      const select = page.locator('#new-proj-lang');
      await assertSelectGeometry(select, 'New project language');
      assert.equal(await select.inputValue(), configured === 'generic' ? 'generic' : '');
      await page.locator('#new-proj-title').fill('Synthetic project');
      if (configured !== 'generic') {
        await page.locator('#btn-submit-create-project').click();
        assert.equal(submissions.length, 0, 'Automatic or unknown language needs an explicit choice');
        await select.selectOption('generic');
      }
      await page.locator('#btn-submit-create-project').click();
      await page.waitForFunction(() => document.querySelector('#new-project-status')?.textContent.includes('Synthetic test'));
      assert.equal(submissions.length, 1);
      assert.equal(submissions[0].language, 'generic', 'The explicitly selected generic profile reaches the API unchanged');
    } finally { await page.close(); }
  }
}

async function checkNativeDocxPreview(browser) {
  const {startNativeServer} = require('./support/native-server.cjs');
  const server = await startNativeServer(`
import json, sys
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from tests.support import LoopbackServer, make_handler
from tests.test_manuscript_import import _create_synthetic_docx_bytes, _word_body
root = Path(sys.argv[1])
docx = root / 'preview.docx'
docx.write_bytes(_create_synthetic_docx_bytes())
(root / 'revision.docx').write_bytes(_word_body(
    '<w:p><w:r><w:t>Ich komme</w:t></w:r><w:ins><w:r><w:t> nicht</w:t></w:r></w:ins>'
    '<w:r><w:t>.</w:t></w:r></w:p><w:p><w:r><w:t>Ich bleibe</w:t><w:br/><w:t>heute hier.</w:t></w:r></w:p>'
))
(root / 'unsupported.docx').write_bytes(_word_body('<w:altChunk/>'))
manuscript = root / 'preview.md'
manuscript.write_text('## Synthetic chapter\\n\\nMira walked down to the harbour.\\n', encoding='utf-8')
with ExitStack() as running:
    urls = {}
    for language in ('en', 'de', 'fr', 'es', 'it', 'pt', 'nl'):
        handler = make_handler(root, source_input=manuscript, language=language)
        handler.refresh()
        urls[language] = running.enter_context(LoopbackServer(handler)).base
    print(json.dumps({'urls': urls, 'file': str(docx), 'manuscript': str(manuscript)}), flush=True)
    Event().wait()
`, screenshotDir);
  const before = fs.readFileSync(server.fixture.manuscript);
  const originalDocx = fs.readFileSync(server.fixture.file);
  try {
    for (const [language, url] of Object.entries(server.fixture.urls)) for (const width of [1440, 320]) {
      const page = await browser.newPage({viewport:{width,height:900},locale:language === 'en' ? 'de' : 'en'});
      try {
        await page.goto(url);
        await openImportDialog(page);
        const post = page.waitForResponse(response => response.url().endsWith('/api/manuscript-import-preview'));
        await page.locator('#import-file-input').setInputFiles(server.fixture.file);
        const response = await post;
        assert.equal(response.status(), 200);
        const preview = await response.json();
        const notes = page.locator('#import-fpc-loss li');
        await notes.last().waitFor({state:'visible'});
        const labels = fixtures[language].labels;
        const rows = await notes.allTextContents();
        assert.doesNotMatch(rows.join('\n'), /undefined/, 'The browser reads the actual diagnostic fields');
        const expected = [
          ['block', 'table', 6], ['paragraph', 'drawing', 6], ['paragraph', 'footnote', 6]
        ].map(([location, element, number]) =>
          labels['import_loss_' + location].replace('{number}', number) + ' · ' + labels['import_loss_' + element]);
        assert.deepEqual(rows, expected, `${language}/${width}: real conversion notes explain what's omitted and where`);
        assert.deepEqual(preview.loss_report.map(item => item.position), [6, 6, 6]);
        assert.ok(preview.loss_report.every(item => item.detail && item.location));
        assert.equal(await page.locator('#import-fpc-loss').evaluate(el => el.scrollWidth <= el.clientWidth), true);
        assert.deepEqual(fs.readFileSync(server.fixture.manuscript), before, 'Preview changes no existing manuscript');
        assert.deepEqual(fs.readFileSync(server.fixture.file), originalDocx, 'Preview preserves the Word source');
        const file = page.locator('#import-file-input');
        const submit = page.locator('#btn-submit-import-project');
        const choice = page.locator('#import-docx-choice');
        const text = page.locator('#import-docx-text textarea');
        const source = path.join(screenshotDir, 'revision.docx');
        const bytes = fs.readFileSync(source);
        await file.setInputFiles(source);
        await choice.waitFor({state:'visible'});
        assert.ok(await submit.isDisabled());
        assert.equal(await choice.locator('input:checked').count(), 0);
        assert.equal(await choice.locator('legend').innerText(), labels.import_docx_choice);
        assert.ok(await choice.evaluate(el => el.scrollWidth <= el.clientWidth));
        await choice.locator('[value=original]').check();
        await text.waitFor({state:'visible'});
        assert.equal(await text.inputValue(), 'Ich komme.\n\nIch bleibe\nheute hier.\n');
        assert.equal(await notes.innerText(), labels.import_loss_original);
        await choice.locator('[value=final]').check();
        await page.waitForFunction(() => document.querySelector('#import-docx-text textarea').value.includes('nicht.'));
        const selected = await text.inputValue();
        assert.equal(selected, 'Ich komme nicht.\n\nIch bleibe\nheute hier.\n');
        assert.equal(await notes.innerText(), labels.import_loss_final);
        assert.ok(await submit.isEnabled());
        if (language === 'de' && width === 320) {
          const target = path.join(screenshotDir, 'checked-word-import');
          await page.locator('#import-proj-path').fill(target);
          const creation = page.waitForResponse(r => r.url().endsWith('/api/project-create'));
          await submit.click();
          assert.equal((await creation).status(), 200);
          assert.equal(fs.readFileSync(path.join(target,'manuscript.md'), 'utf8'), selected);
        } else {
          await file.setInputFiles(path.join(screenshotDir,'unsupported.docx'));
          await page.waitForFunction(label => document.querySelector('#import-project-status').textContent === label,
            labels.import_docx_unsupported);
          assert.ok(await choice.isHidden());
          assert.ok(await submit.isDisabled());
          assert.equal(await page.evaluate(() => importedFileContent), '');
        }
        assert.deepEqual(fs.readFileSync(source), bytes);
      } finally {await page.close();}
    }
    console.log('Word import: actual native conversion notes, source locations, and unchanged sources in seven desktop/mobile locales');
  } finally {await server.close();}
}

async function checkNativeWorkspaceTabs(browser) {
  const {startNativeServer} = require('./support/native-server.cjs');
  const directory = fs.mkdtempSync('/tmp/lixity-workspace-tabs-');
  const source = String.raw`
import json, sys
from pathlib import Path
from threading import RLock
from lixity.server import LixityServerHandler
from lixity.server.runtime import _LoopbackHTTPServer
from lixity.server.workspaces import WorkspaceRegistry
import lixity.server.handler as module
root = Path(sys.argv[1])
paths = []
for name, language in [('First', 'en'), ('Second', 'de')]:
    project = root / name
    project.mkdir()
    (project / 'lixity.toml').write_text(f'title = "{name}"\nlanguage = "{language}"\n')
    source = project / 'manuscript.md'
    source.write_text(f'## {name} chapter\n\nA synthetic bird watches the {name.lower()} courtyard.\n')
    paths.append(str(source))
Handler = type('SyntheticApp', (LixityServerHandler,), {'_workspace_lock': RLock(),
    'workspace_root': str(root), 'exports_dir': str(root / 'exports'), 'source_input': None})
Handler.refresh()
server = _LoopbackHTTPServer(('127.0.0.1', 0), Handler)
server.workspaces = WorkspaceRegistry(Handler)
import lixity.speech_status as speech_status
speech_status.worker_health = lambda target, engine='qwen3': {'target': target, 'state': 'ready' if target == 'local' and engine == 'qwen3' else 'unavailable', 'transport': 'loopback' if target == 'local' else 'ssh', 'model': 'Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice' if target == 'local' and engine == 'qwen3' else None}
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'paths': paths}), flush=True)
server.serve_forever()
`;
  const server = await startNativeServer(source, directory);
  try {
    for (const width of [1440, 320]) {
      const context = await browser.newContext({viewport:{width,height:900},hasTouch:width===320,reducedMotion:'reduce'});
      try {
        const first = await context.newPage(); await first.goto(server.fixture.url);
        const opened = await first.request.post(server.fixture.url + '/api/project-open', {data:{path:server.fixture.paths[0]}});
        const firstUrl = (await opened.json()).workspace_url;
        await first.goto(server.fixture.url + firstUrl);
        const sourceText = await first.locator('#chapters').textContent();
        const second = await context.newPage(); await second.goto(server.fixture.url + firstUrl);
        await openProjectActions(second); await second.locator('#btn-modal-open-project').click();
        const ambiguous = fs.realpathSync(fs.mkdtempSync(path.join(directory, 'Ambiguous-')));
        fs.writeFileSync(path.join(ambiguous, 'Alpha.md'), '## Synthetic\n\nChoose this draft.\n');
        fs.writeFileSync(path.join(ambiguous, 'Beta.md'), '## Synthetic\n\nAnother draft.\n');
        const removed = fs.mkdirSync(path.join(ambiguous, 'Removed'), {recursive:true});
        const openPath = second.locator('#open-proj-path');
        const openSubmit = second.locator('#btn-submit-open-project');
        assert.equal(await openSubmit.getAttribute('form'), 'form-project-open');
        await openPath.fill(ambiguous);
        const refused = second.waitForResponse(response => response.url().endsWith('/api/project-open'));
        await openSubmit.click();
        assert.equal((await (await refused).json()).code, 'ambiguous-manuscript');
        await second.waitForFunction(label => document.querySelector('#open-project-status').textContent === label,
          fixtures.en.labels.wizard_path_ambiguous_manuscript);
        assert.equal(await openPath.inputValue(), ambiguous);
        await second.locator('#open-proj-choose').click();
        const removedEntry = second.locator('#open-project-chooser-list button').filter({hasText:'Removed'});
        await removedEntry.waitFor();
        fs.rmdirSync(removed);
        await removedEntry.click();
        await second.waitForFunction(label => document.querySelector('#open-project-chooser-status').textContent === label,
          fixtures.en.labels.wizard_path_missing);
        assert.equal(await second.locator('#open-project-chooser-path').textContent(), ambiguous,
          'A removed child leaves the previous folder and its selectable manuscripts in view');
        assert.equal(await second.locator('#open-project-chooser-list button').filter({hasText:'Alpha.md'}).isVisible(), true);
        await second.locator('#open-project-chooser-close').click();
        await openPath.fill(server.fixture.paths[1]);
        await openSubmit.click();
        await second.waitForURL(url => url.pathname !== firstUrl && /^\/w\/[a-f0-9]{32}\/$/.test(url.pathname));
        assert.equal(await first.locator('#chapters').textContent(), sourceText, 'Opening another project cannot replace an existing tab');
        await first.reload(); assert.equal(await first.locator('#chapters').textContent(), sourceText);
        await second.locator('#tab-view-project').click();
        assert.equal(await second.locator('.workspace-shell #runtime-open').count(), 0);
        await second.locator('#project-settings #runtime-open').click();
        await second.waitForFunction(() => document.querySelector('#runtime-content a'));
        assert.equal(await second.locator('#runtime-status').textContent(), fixtures.de.labels.runtime_status_updated,
          'A successful status request is distinct from a worker being ready');
        assert.ok(await second.locator('#runtime-content').textContent().then(text => text.includes('First') && text.includes('Second')));
        assert.equal(await second.locator('#runtime-content .runtime-section h4').first().textContent(), fixtures.de.labels.runtime_workers,
          'The status section identifies speech services without assuming a particular engine');
        assert.equal(await second.locator('#runtime-content .runtime-target').count(), 4);
        const serviceNames = await second.locator('#runtime-content .runtime-target dt').allTextContents();
        assert.match(serviceNames[0], /Qwen3-TTS \/ Coqui/);
        assert.match(serviceNames[2], /F5-TTS/);
        assert.match(serviceNames[3], /IMS-Toucan/,
          'Separate unavailable local services remain distinguishable by name');
        assert.equal(await second.locator('#runtime-services-scope').count(), 1);
        assert.equal(await second.locator('#runtime-services-scope').textContent(), fixtures.de.labels.runtime_services_scope,
          'The runtime overview explicitly says external providers are not checked');
        const footerGeometry = await second.locator('#modal-runtime > .modal-card > .modal-footer').evaluate(node => {
          const footer = node.getBoundingClientRect(), button = node.querySelector('button').getBoundingClientRect();
          return {left: button.left - footer.left, right: footer.right - button.right,
            bottom: footer.bottom - button.bottom, visible: button.bottom <= innerHeight && button.top >= 0};
        });
        assert.ok(footerGeometry.left >= 8 && footerGeometry.right >= 8 && footerGeometry.bottom >= 8 && footerGeometry.visible,
          `The pinned refresh action has a visible inset: ${JSON.stringify(footerGeometry)}`);
        const models = second.locator('#runtime-content dl dd');
        assert.match(await models.nth(0).textContent(), /Qwen\/Qwen3-TTS-12Hz-1\.7B-CustomVoice/);
        assert.match(await models.nth(1).textContent(), /Modell: Unbekannt/);
        let failRuntime = false;
        await second.route('**/api/runtime', async route => {
          if (failRuntime) return route.fulfill({status: 503, json: {ok:false, message:'Synthetic status unavailable'}});
          const response = await route.fetch();
          const data = await response.json();
          data.audio.targets[1] = {target:'jetson', state:'ready', transport:'ssh', model:'Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign' + 'x'.repeat(80)};
          data.audio.jobs = [{target:'local', state:'running'}, {target:'jetson', state:'pending', queue_position:1}];
          await route.fulfill({json:data});
        });
        await second.locator('#runtime-refresh').click();
        await second.waitForFunction(() => document.querySelectorAll('#runtime-content dl dd')[1]?.textContent.includes('VoiceDesign'));
        const queue = second.locator('#runtime-content .runtime-section').nth(1);
        assert.match(await queue.textContent(), /Vertonung läuft/);
        assert.match(await queue.textContent(), /Warteposition 1/);
        assert.equal(await queue.locator('.runtime-job-location').count(), 2);
        assert.deepEqual(await queue.locator('.runtime-job-location').allTextContents(),
          [fixtures.de.labels.runtime_job_location_unknown, fixtures.de.labels.runtime_job_location_unknown],
          'The worker target cannot be presented as the processing location of a possibly external job');
        assert.doesNotMatch(await queue.textContent(), /Diesem Computer|Konfiguriertem Jetson/);
        assert.match(await models.nth(1).textContent(), /Qwen\/Qwen3-TTS-12Hz-1\.7B-VoiceDesign/);
        assert.equal(await second.locator('#modal-runtime').evaluate(modal => modal.scrollWidth <= modal.clientWidth), true);
        assert.equal(await second.locator('.runtime-target').nth(1).evaluate(node => node.scrollWidth <= node.clientWidth), true,
          'Long model identities wrap inside their status card');
        await second.locator('#modal-runtime').screenshot({path:path.join(screenshotDir, `runtime-${width}.png`)});
        failRuntime = true;
        await second.locator('#runtime-refresh').click();
        await second.waitForFunction(() => document.querySelector('#runtime-status')?.textContent === 'Synthetic status unavailable');
        assert.equal(await second.locator('#runtime-content').textContent(), '',
          'Failed refresh must not present old worker or project data as current');
        failRuntime = false;
        await second.locator('#runtime-refresh').click();
        await second.waitForFunction(() => document.querySelectorAll('#runtime-content .runtime-target').length === 4);
        assert.equal(await second.locator('#runtime-status').textContent(), fixtures.de.labels.runtime_status_updated,
          'Retry restores the observed status');
        await second.keyboard.press('Escape');
        assert.equal(await second.locator('#runtime-open').evaluate(button => button === document.activeElement), true);
      } finally {await context.close();}
    }
  } finally {await server.close();}
}

// Synthetic drag data exercises the real DOM listeners; all HTTP stays intercepted.
async function openImportDialog(page) {
  if (!(await page.locator('#import-dropzone').isVisible())) {
    await openProjectActions(page);
    await page.locator('#btn-modal-new-project').click();
    await page.locator('#import-dropzone').waitFor({state: 'visible'});
  }
}

async function chooseFile(page, name, content) {
  await openImportDialog(page);
  await page.locator('#import-file-input').setInputFiles({name, mimeType: 'text/markdown', buffer: Buffer.from(content)});
}

async function dropFiles(page, files, target) {
  // Hosts that advertise `load` keep their project-view dropzone; the native
  // and standalone flows drop into the single project dialog instead.
  let selector = target || '#manuscript-dropzone';
  if (!(await page.locator(selector).count())) {
    await openImportDialog(page);
    selector = '#import-dropzone';
  }
  return page.locator(selector).evaluate((element, items) => {
    const transfer = new DataTransfer();
    for (const item of items) transfer.items.add(new File([item.content], item.name, {type: item.type || 'text/plain'}));
    const dragover = new DragEvent('dragover', {bubbles: true, cancelable: true, dataTransfer: transfer});
    element.dispatchEvent(dragover);
    const drop = new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: transfer});
    element.dispatchEvent(drop);
    return {dragoverPrevented: dragover.defaultPrevented, dropPrevented: drop.defaultPrevented};
  }, files);
}

// Read actual synthetic bytes, but hold delivery of native completion events.
async function holdFileReadCompletions(page) {
  await page.evaluate(() => {
    window.projectControlReads = [];
    window.projectControlNativeRead = FileReader.prototype.readAsText;
    FileReader.prototype.readAsText = function(file) {
      const held = {reader: this, callback: this.onload};
      window.projectControlReads.push(held);
      this.onload = event => {held.event = event;};
      window.projectControlNativeRead.call(this, file);
    };
  });
}

async function releaseFileRead(page, index) {
  await page.waitForFunction(i => Boolean(window.projectControlReads[i].event), index);
  await page.evaluate(i => {
    const held = window.projectControlReads[i];
    held.callback.call(held.reader, held.event);
  }, index);
}

async function restoreFileReads(page) {
  await page.evaluate(() => {FileReader.prototype.readAsText = window.projectControlNativeRead;});
}

(async () => {
  const browser = await launchChromium();
  try {
    if (process.argv.includes('--runtime-only')) {await checkNativeWorkspaceTabs(browser); return;}
    if (process.argv.includes('--language-only')) {await checkExplicitProjectLanguage(browser); return;}
    if (process.argv.includes('--docx-only')) {await checkNativeDocxPreview(browser); return;}
    const page = await browser.newPage({viewport: {width: 1440, height: 900}});
    // Keep chooser interception enabled between waits: removing the last listener
    // makes Playwright toggle it asynchronously and race the next activation.
    page.on('filechooser', () => {});
    const errors = [];
    const submissions = [];
    const projectSubmissions = [];
    const posts = [];
    let language = 'en';
    let isStandalone = false;
    let response = {ok: true, message: 'Synthetic manuscript loaded', reload: false};
    let pendingLoad = null;
    let pendingCreate = null;
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {if (message.type() === 'error') errors.push(message.text());});
    await page.route('http://lixity.test/**', async route => {
      const request = route.request();
      if (request.method() === 'POST') posts.push(request.url());
      if (request.url().endsWith('/api/load')) {
        submissions.push(request.postDataJSON());
        if (pendingLoad) await pendingLoad;
        await route.fulfill({json: response});
      } else if (request.url().endsWith('/api/project-create')) {
        projectSubmissions.push(request.postDataJSON());
        if (pendingCreate) await pendingCreate;
        await route.fulfill({json: {ok: false, message: 'Synthetic import rejected'}});
      } else if (request.url().includes('/api/')) {
        await route.fulfill({json: {ok: false, locked: true, records: [], message: 'Synthetic locked store'}});
      } else await route.fulfill({contentType: 'text/html', body: isStandalone ? standalone : fixtures[language].html});
    });

    // Project tasks use one reversible native disclosure; navigation stays visible.
    if (!readStateOnly) for (const locale of Object.keys(fixtures)) {
      language = locale;
      for (const [width, height] of [[1440, 900], [1024, 900], [320, 900], [320, 480]]) {
        await page.setViewportSize({width, height});
        await page.goto('http://lixity.test/');
        const disclosure = page.locator('#project-actions');
        assert.equal(await disclosure.count(), 1, 'Project tasks have one disclosure');
        assert.equal(await disclosure.evaluate(el => el.open), false);
        const summary = disclosure.locator(':scope > summary');
        assert.equal((await summary.textContent()).trim(), fixtures[locale].labels.project_actions);
        assert.equal(await page.locator('#btn-modal-new-project').isVisible(), false);
        assert.equal(await page.locator('.view-nav-tab:visible').count(), 3);
        const nav = await page.locator('.view-navigation').boundingBox();
        const box = await summary.boundingBox();
        assert.ok(nav.y + nav.height <= box.y + 1, 'Destinations precede project actions');
        const identity = await page.locator('.workspace-shell h1').boundingBox();
        assert.ok(nav.y + nav.height <= identity.y, 'Primary destinations precede long project identity');
        assert.ok(nav.y < 100, 'Long project titles cannot push primary navigation down');
        assert.equal(await page.locator('.workspace-shell h1').evaluate(el => el.scrollHeight <= el.clientHeight + 1), true,
          'The complete project title wraps without clipping');
        assert.ok(await page.locator('.workspace-shell .project-meta').textContent().then(text => text.includes('synthetisches_stadtarchiv_arbeitsfassung.md')));
        assert.equal(await page.locator('#tab-view-project').evaluate(el => Boolean(el.compareDocumentPosition(document.querySelector('.workspace-shell h1')) & Node.DOCUMENT_POSITION_FOLLOWING)), true,
          'Keyboard and visual hierarchy share the same DOM order');
        assert.ok(box.height >= 44, 'Project tasks retain a touch target');
        await summary.focus(); await page.keyboard.press('Enter');
        assert.equal(await page.locator('#btn-modal-new-project').isVisible(), true);
        await page.locator('#btn-modal-new-project').focus();
        await page.locator('#lixity-tooltip[aria-hidden="false"]').waitFor();
        await page.keyboard.press('Escape');
        assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true', 'Escape dismisses help before its parent disclosure');
        assert.equal(await disclosure.evaluate(el => el.open), true);
        await page.keyboard.press('Escape');
        assert.equal(await disclosure.evaluate(el => el.open), false);
        assert.equal(await summary.evaluate(el => document.activeElement === el), true);
        await page.keyboard.press('Space');
        assert.equal(await disclosure.evaluate(el => el.open), true);
        await page.keyboard.press('Space');
        assert.equal(await disclosure.evaluate(el => el.open), false);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
        await page.screenshot({path: path.join(screenshotDir, `project-actions-${locale}-${width}x${height}.png`)});
      }
    }
    language = 'en';

    for (const width of readStateOnly ? [] : [1440, 320]) {
      await page.setViewportSize({width, height: 900});
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-project').click();
      // Removing file-selection state or accidental auto-upload breaks these checks.
      assert.equal(await page.locator('#manuscript-dropzone').count(), 1, 'A manuscript drop target is available');
      const dropzone = page.locator('#manuscript-dropzone');
      const loadButton = page.locator('[data-action="load"]');
      assert.equal(await loadButton.isDisabled(), true, 'Loading waits for a file selection');
      assert.equal(await dropzone.evaluate(element => element.tagName), 'BUTTON');
      assert.equal(await dropzone.getAttribute('type'), 'button');
      assert.equal(await page.getByRole('button', {name: fixtures.en.labels.wizard_drop_aria, exact: true}).getAttribute('id'), 'manuscript-dropzone');
      assert.ok(await dropzone.getAttribute('aria-label'), 'The file chooser has an accessible name');
      assert.equal(await page.locator('#manuscript-file-name').getAttribute('aria-live'), 'polite');
      assert.equal(await page.locator('#ms-file').getAttribute('accept'), '.md,.markdown,.txt');
      assert.deepEqual(errors, [], 'Project control listeners initialize without runtime errors');
      const beforeSelection = submissions.length;

      for (const key of ['Space', 'Enter']) {
        await dropzone.focus();
        assert.equal(await dropzone.evaluate(element => document.activeElement === element), true, `Dropzone focused for ${key} at ${width}`);
        const [chooser] = await Promise.all([page.waitForEvent('filechooser').catch(async error => {
          const state = await page.evaluate(() => ({active: document.activeElement.id, input: manuscriptInput && manuscriptInput.id}));
          throw new Error(`${key} at ${width}px: ${error.message}; focus/input ${JSON.stringify(state)}`);
        }), page.keyboard.press(key)]);
        await chooser.setFiles({name: 'keyboard.txt', mimeType: 'text/plain', buffer: Buffer.from(syntheticContent)});
        assert.equal(await loadButton.isDisabled(), false);
        assert.equal((await page.locator('#manuscript-file-name').textContent()).trim(), 'keyboard.txt');
      }
      await page.locator('#ms-file').setInputFiles({name: 'picker.md', mimeType: 'text/markdown', buffer: Buffer.from(syntheticContent)});
      assert.equal((await page.locator('#manuscript-file-name').textContent()).trim(), 'picker.md');
      assert.equal(submissions.length, beforeSelection, 'Choosing a manuscript does not upload it');

      const beforeDropURL = page.url();
      const dropResult = await dropFiles(page, [{name: hostileFilename, content: syntheticContent}]);
      assert.deepEqual(dropResult, {dragoverPrevented: true, dropPrevented: true}, 'Dropping files cannot navigate the page');
      assert.equal((await page.locator('#manuscript-file-name').textContent()).trim(), hostileFilename);
      assert.equal(await page.locator('#manuscript-file-name img').count(), 0, 'A filename stays inert text');
      assert.equal(submissions.length, beforeSelection, 'Dropping a manuscript does not upload it');

      // Invalid inputs must keep the last valid selection available for explicit retry.
      for (const invalidFiles of [
        [{name: 'scan.pdf', type: 'application/pdf', content: '%PDF-synthetic'}],
        [],
        [{name: 'one.md', content: 'One'}, {name: 'two.txt', content: 'Two'}],
      ]) {
        const outcome = await dropFiles(page, invalidFiles);
        assert.equal(outcome.dropPrevented, true);
        assert.equal((await page.locator('#manuscript-file-name').textContent()).trim(), hostileFilename);
        assert.equal(await loadButton.isDisabled(), false);
        assert.equal(submissions.length, beforeSelection);
        if (invalidFiles.length) {
          assert.ok((await page.locator('#ctl-status').textContent()).includes(fixtures.en.labels.manuscript_file_invalid), 'Rejected file types have a clear localized explanation');
        }
      }
      assert.equal(page.url(), beforeDropURL, 'Dropping valid or invalid files preserves the current workspace URL');

      response = {ok: false, message: 'Synthetic duplicate filename', reload: false};
      let releaseLoad;
      pendingLoad = new Promise(resolve => {releaseLoad = resolve;});
      const buttonGeometry = () => loadButton.evaluate(node => {
        const {paddingInlineStart, paddingInlineEnd} = getComputedStyle(node);
        return [node.getBoundingClientRect().width, paddingInlineStart, paddingInlineEnd];
      });
      const idleGeometry = await buttonGeometry();
      await loadButton.focus();
      await Promise.all([page.waitForRequest(request => request.url().endsWith('/api/load')), page.keyboard.press('Enter')]);
      assert.equal(await loadButton.isDisabled(), true, 'The load action cannot be submitted twice while running');
      assert.equal(await loadButton.getAttribute('aria-busy'), 'true');
      assert.deepEqual(await buttonGeometry(), idleGeometry, 'The pending state keeps the button width and padding');
      assert.deepEqual(submissions.at(-1), {name: hostileFilename, content: syntheticContent}, 'The existing load contract preserves the selected filename and decoded text');
      releaseLoad();
      pendingLoad = null;
      await page.waitForFunction(() => document.querySelector('#ctl-status').textContent.includes('Synthetic duplicate filename'));
      assert.equal(await loadButton.isDisabled(), false, 'A failed load can be retried');
      assert.equal(await loadButton.evaluate(button => button === document.activeElement), true, 'Keyboard focus returns to retry');
      assert.equal((await page.locator('#manuscript-file-name').textContent()).trim(), hostileFilename);
      response = {ok: true, message: 'Synthetic manuscript loaded', reload: false};
      await Promise.all([page.waitForResponse(result => result.url().endsWith('/api/load')), loadButton.click()]);
      await page.waitForFunction(() => document.querySelector('#ctl-status').textContent.includes('Synthetic manuscript loaded'));
      assert.deepEqual(submissions.at(-1), {name: hostileFilename, content: syntheticContent});
      assert.equal(await loadButton.isDisabled(), false);

      assert.equal(await page.locator('#nda-manager, #nda-table, #nda-passphrase').count(), 0);
      assert.equal(await page.locator('#nda-draft-form').count(), 0, 'Embedding hosts explicitly advertise nda-draft');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `No page overflow at ${width}px`);
      await page.locator('#controls').screenshot({path: path.join(screenshotDir, `controls-${width}.png`)});
    }

    if (!readStateOnly) {
      // Embeddings may link to analysis from another pane through the shared hook.
      await page.locator('#tab-view-project').click();
      await page.locator('#view-pane-project').evaluate(element => {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.jump = '#ch-1';
        button.textContent = 'Review synthetic chapter';
        element.appendChild(button);
      });
      await page.getByRole('button', {name: 'Review synthetic chapter'}).click();
      assert.equal(await page.locator('#tab-view-analysis').getAttribute('aria-selected'), 'true', 'A cross-view chapter link reveals the analysis pane');
      assert.ok(await page.locator('#ch-1').isVisible());
    }

    // Selecting another file during the read phase cannot start a second load.
    await page.goto('http://lixity.test/');
    await page.locator('#tab-view-project').click();
    await page.locator('#ms-file').setInputFiles({name: 'reading-a.md', mimeType: 'text/markdown', buffer: Buffer.from(syntheticContent)});
    await holdFileReadCompletions(page);
    const beforeRead = submissions.length;
    const readButton = page.locator('[data-action="load"]');
    await readButton.focus();
    await page.keyboard.press('Space');
    assert.equal(await readButton.getAttribute('aria-busy'), 'true', 'The load action is busy while reading the file');
    assert.equal(await page.locator('#ctl-status').textContent(), fixtures.en.labels.research_ingesting_reading);
    await page.locator('#ms-file').setInputFiles({name: 'reading-b.md', mimeType: 'text/markdown', buffer: Buffer.from('## New selection\n\nB content.\n')});
    assert.equal(await page.locator('[data-action="load"]').isDisabled(), true, 'A new selection cannot unlock an in-flight read');
    assert.equal(await page.locator('#ctl-status').textContent(), fixtures.en.labels.research_ingesting_reading);
    assert.equal(submissions.length, beforeRead);
    await releaseFileRead(page, 0);
    await page.waitForFunction(() => document.querySelector('#ctl-status').textContent.includes('Synthetic manuscript loaded'));
    assert.equal(submissions.length, beforeRead + 1);
    assert.deepEqual(submissions.at(-1), {name: 'reading-a.md', content: syntheticContent});
    assert.equal(await readButton.isDisabled(), false);
    assert.equal(await readButton.evaluate(button => button === document.activeElement), true, 'Focus survives reading and submission');
    await restoreFileReads(page);
    await page.evaluate(() => {
      FileReader.prototype.readAsText = function () { this.dispatchEvent(new ProgressEvent('abort')); };
    });
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#ctl-status').textContent(), fixtures.en.labels.manuscript_read_failed);
    assert.equal(submissions.length, beforeRead + 1, 'Aborting a read does not load another file');
    assert.equal(await readButton.isDisabled(), false, 'The load action is available after a read abort');
    assert.equal(await readButton.evaluate(button => button === document.activeElement), true);
    await restoreFileReads(page);

    await page.setViewportSize({width: 320, height: 900});
    for (language of readStateOnly ? [] : Object.keys(fixtures)) {
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-project').click();
      assert.equal(await page.locator('#nda-manager, #nda-draft-form').count(), 0);
      await dropFiles(page, [{name: 'scan.pdf', type: 'application/pdf', content: '%PDF-synthetic'}]);
      assert.ok((await page.locator('#ctl-status').textContent()).includes(fixtures[language].labels.manuscript_file_invalid), `Localized rejected-file explanation: ${language}`);
      assert.equal(await page.locator('[data-action="load"]').isDisabled(), true);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `No page overflow: ${language}`);
      await page.locator('#controls').screenshot({path: path.join(screenshotDir, `controls-${language}-320.png`)});
    }

    // The new-project dialog must reject unsupported or ambiguous selections,
    // including when a prior valid read has not finished yet.
    for (language of readStateOnly ? ['en'] : Object.keys(fixtures)) {
      for (const width of [1440, 320]) {
        await page.setViewportSize({width, height: 900});
        await page.goto('http://lixity.test/');
        await openImportDialog(page);
        await page.locator('#import-file-input').setInputFiles(retryFile);
        await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'accepted.MD');
        const beforeInvalid = posts.length;
        for (const files of [
          [{name: 'scan.pdf', content: '%PDF-synthetic'}],
          [{name: 'one.md', content: syntheticContent}, {name: 'two.txt', content: 'Second manuscript'}],
        ]) {
          await dropFiles(page, files, '#import-dropzone');
          await page.waitForFunction(() => document.querySelector('#import-project-status').classList.contains('err'));
          assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true);
          assert.equal(await page.locator('#import-preview-box').isVisible(), false);
          assert.equal(await page.evaluate(() => importedFileContent), '');
          assert.equal(await page.locator('#import-project-status').innerText(), fixtures[language].labels.import_file_invalid);
          assert.ok(await page.locator('#import-project-status').evaluate(el => {
            const box = el.getBoundingClientRect(), dialog = el.closest('dialog').getBoundingClientRect();
            return box.top >= dialog.top && box.bottom <= dialog.bottom;
          }), 'Rejected-file guidance is visible beside the file picker without scrolling');
        }
        await page.locator('#import-file-input').setInputFiles(retryFile);
        await page.waitForFunction(() => !document.querySelector('#btn-submit-import-project').disabled);
        assert.equal(await page.locator('#import-preview-box').isVisible(), true, 'The same file can be selected again after a rejected drop');
        await holdFileReadCompletions(page);
        await chooseFile(page, 'pending.md', syntheticContent);
        await chooseFile(page, 'image.png', 'synthetic image bytes');
        await releaseFileRead(page, 0);
        assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true, 'A late valid read cannot undo a rejected selection');
        assert.equal(await page.locator('#import-preview-box').isVisible(), false);
        assert.equal(await page.evaluate(() => importedFileContent), '');
        await restoreFileReads(page);
        assert.equal(posts.length, beforeInvalid, 'Rejected selections cannot create a project or request conversion');
        assert.ok(await page.locator('#import-project-status').isVisible());
        assert.ok(await page.locator('#modal-project-create').evaluate(el => el.scrollWidth <= el.clientWidth));
        if (language === 'de') await page.locator('#modal-project-create').screenshot({path: path.join(screenshotDir, `import-rejected-${width}.png`)});
        await chooseFile(page, 'recovered.txt', syntheticContent);
        await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'recovered.txt');
        assert.equal(await page.locator('#btn-submit-import-project').isEnabled(), true);
        assert.equal(await page.locator('#import-project-status').isVisible(), false);
      }
    }
    language = 'en';
    isStandalone = true;
    for (const width of readStateOnly ? [] : [1440, 320]) {
      await page.setViewportSize({width, height: 900});
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-project').click();
      assert.equal(await page.locator('#set-fdr-method').count(), 1, 'The threshold section offers the FDR method');
      assert.deepEqual(await page.locator('#set-fdr-method option').evaluateAll(nodes => nodes.map(node => node.value)),
        ['bh', 'by'], 'Both documented FDR methods are selectable');
      assert.ok((await page.locator('#set-fdr-method-help').textContent()).includes('Benjamini'),
        'The method control explains the selection');
      assert.ok((await page.locator('#settings-form .panel-guide').first().textContent()).length > 40,
        'The settings page explains its scope');
      assert.equal(await page.locator('#ms-file, [data-action="load"]').count(), 0, 'Standalone hosts retain their advertised action boundary');
      assert.equal(await page.locator('#manuscript-dropzone, #manuscript-import-file').count(), 0,
        'The Project view keeps one import entry point: the project dialog');
      const beforeImport = posts.length;
      await chooseFile(page, 'standalone.md', syntheticContent);
      await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'standalone.md');
      assert.equal(await page.locator('#btn-submit-import-project').isEnabled(), true);
      await dropFiles(page, [{name: 'standalone-dropped.txt', content: syntheticContent}]);
      assert.equal(posts.length, beforeImport, 'Standalone selection stays local until explicit dialog submission');
      await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'standalone-dropped.txt');
      assert.ok(await page.locator('#modal-project-create').isVisible());
      assert.equal(await page.locator('#tab-btn-import').getAttribute('aria-selected'), 'true');
      assert.ok(await page.locator('#import-preview-box').isVisible());
      assert.ok((await page.locator('#modal-project-create .modal-intro').innerText()).length > 40, 'The create dialog explains its scope in one line');
      assert.equal(await page.locator('#import-proj-author').isVisible(), true, 'The import dialog offers the optional author name');
      assert.equal(await page.locator('#import-proj-lang').inputValue(), 'en', 'Import starts with the current analysis language');
      await page.locator('#import-proj-title').fill('Synthetic import review');
      await page.locator('#import-proj-author').fill('Synthetic Author');
      await page.locator('#import-proj-lang').selectOption('fr');
      await page.locator('#import-project-options > summary').click();
      await page.locator('#import-proj-path').fill('/tmp/synthetic-review-project');
      await page.locator('#import-proj-research').check();
      assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), false);
      assert.equal(posts.length, beforeImport, 'Editing import options cannot mutate the project');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `Standalone import has no overflow at ${width}px`);
      await page.locator('#modal-project-create').screenshot({path: path.join(screenshotDir, `standalone-import-${width}.png`)});
      await page.locator('#form-project-import [data-close-modal]').click();
      assert.equal(await page.locator('#modal-project-create').isVisible(), false);
      assert.equal(posts.length, beforeImport, 'Cancelling the import leaves the project untouched');
    }

    // A cancelled preview must not remain confirmable while another file reads.
    await page.goto('http://lixity.test/');
    await page.locator('#tab-view-project').click();
    await chooseFile(page, 'preview-a.md', syntheticContent);
    await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'preview-a.md');
    await page.locator('#form-project-import [data-close-modal]').click();
    const beforePendingImport = posts.length;
    await holdFileReadCompletions(page);
    await chooseFile(page, 'preview-b.md', '## Pending B\n\nB content.\n');
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true, 'Previous import content cannot be confirmed during a new read');
    assert.equal(await page.locator('#import-preview-box').isVisible(), false);
    assert.equal(await page.evaluate(() => importedFileContent), '');
    // A platform read error cannot revive the previous successful preview.
    await page.evaluate(() => window.projectControlReads[0].reader.dispatchEvent(new ProgressEvent('error')));
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true);
    assert.ok((await page.locator('#import-project-status').textContent()).includes(fixtures.en.labels.manuscript_read_failed));
    assert.equal(await page.locator('#import-preview-box').isVisible(), false);
    assert.equal(await page.evaluate(() => importedFileContent), '');
    const contentB = '## Retry B\n\nNew B content.\n';
    const contentC = '## Latest C\n\nNew C content.\n';
    await page.locator('#import-file-input').setInputFiles({name: 'retry-b.md', mimeType: 'text/markdown', buffer: Buffer.from(contentB)});
    await page.locator('#import-file-input').setInputFiles({name: 'latest-c.md', mimeType: 'text/markdown', buffer: Buffer.from(contentC)});
    await releaseFileRead(page, 2);
    assert.equal((await page.locator('#import-fpc-filename').textContent()).trim(), 'latest-c.md');
    assert.equal(await page.evaluate(() => importedFileContent), contentC);
    await releaseFileRead(page, 1);
    assert.equal((await page.locator('#import-fpc-filename').textContent()).trim(), 'latest-c.md', 'A slower obsolete read cannot replace the latest selection');
    assert.equal(await page.evaluate(() => importedFileContent), contentC);
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), false);
    assert.equal(posts.length, beforePendingImport);
    await restoreFileReads(page);
    // A new file choice cannot replace or unlock an import already being saved.
    let releaseCreate;
    pendingCreate = new Promise(resolve => {releaseCreate = resolve;});
    await page.locator('#import-proj-author').fill('Synthetic Author');
    await Promise.all([page.waitForRequest(request => request.url().endsWith('/api/project-create')), page.locator('#btn-submit-import-project').click()]);
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true);
    await page.locator('#import-file-input').setInputFiles({name: 'pending-replacement.md', mimeType: 'text/markdown', buffer: Buffer.from(contentB)});
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), true);
    assert.equal((await page.locator('#import-fpc-filename').textContent()).trim(), 'latest-c.md');
    assert.equal(await page.evaluate(() => importedFileContent), contentC);
    assert.equal(projectSubmissions.length, 1);
    assert.equal(projectSubmissions[0].content, contentC);
    assert.equal(projectSubmissions[0].author_name, 'Synthetic Author', 'The optional author name is submitted with the project');
    releaseCreate();
    pendingCreate = null;
    await page.waitForFunction(() => document.querySelector('#import-project-status').textContent.includes('Synthetic import rejected'));
    assert.ok(await page.locator('#import-project-status').evaluate(el => {
      const box = el.getBoundingClientRect(), dialog = el.closest('dialog').getBoundingClientRect();
      return box.top >= dialog.top && box.bottom <= dialog.bottom;
    }), 'A failed save brings its explanation into view');
    assert.equal(await page.locator('#btn-submit-import-project').isDisabled(), false);
    await page.locator('#import-file-input').setInputFiles({name: 'retry-after-save.md', mimeType: 'text/markdown', buffer: Buffer.from(contentB)});
    await page.waitForFunction(() => document.querySelector('#import-fpc-filename').textContent === 'retry-after-save.md');
    assert.equal(await page.evaluate(() => importedFileContent), contentB);
    assert.equal(projectSubmissions.length, 1);
    await page.locator('#form-project-import [data-close-modal]').click();
    // The reused dialog keeps its own file chooser reachable by pointer and keyboard.
    await openProjectActions(page);
    await page.locator('#btn-modal-new-project').click();
    const importDropzone = page.locator('#import-dropzone');
    for (const method of ['click', 'Space', 'Enter']) {
      await importDropzone.focus();
      assert.equal(await importDropzone.evaluate(element => document.activeElement === element), true);
      const [chooser] = await Promise.all([
        page.waitForEvent('filechooser'),
        method === 'click' ? importDropzone.click() : page.keyboard.press(method),
      ]);
      assert.deepEqual(errors, [], `The import dialog ${method} file-picker action is error-free`);
      const filename = `dialog-${method.toLowerCase()}.md`;
      await chooser.setFiles({name: filename, mimeType: 'text/markdown', buffer: Buffer.from(syntheticContent)});
      await page.waitForFunction(name => document.querySelector('#import-fpc-filename').textContent === name, filename);
    }
    assert.equal(projectSubmissions.length, 1, 'Using the modal file chooser never submits the import');
    await page.locator('#form-project-import [data-close-modal]').click();
    assert.deepEqual(errors, []);
    console.log(readStateOnly
      ? 'Project controls: pending reads/imports, latest-selection protection, read-error recovery and modal file-picker keyboard access passed'
      : `Project controls: explicit selection/drop/load, keyboard access, pending reads/imports, retry, NDA capability gating and seven mobile locales passed; screenshots: ${screenshotDir}`);
    if (!readStateOnly) {
      await checkProjectNavigationOrder(browser);
      await checkNativeWorkspaceTabs(browser);
      await checkExplicitProjectLanguage(browser);
      await checkNativeDocxPreview(browser);
    }
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
