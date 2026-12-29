// Explicit, read-only project inspection keeps sources and outputs separate.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {assertControlSpacing} = require('./support/control-spacing.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const {openProjectActions} = require('./support/project-actions.cjs');
const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-project-structure-'));
const token = 'a'.repeat(64), nextToken = 'b'.repeat(64);
const fixtures = pythonFixture(String.raw`
import json
from lixity.language import get_language_profile
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.ui import render_dashboard
from lixity.workspace_labels import WORKSPACE_LABELS
text = '## Synthetic chapter\n\nThe keeper waits beside the quiet river.\n'
config, _ = resolve_document_config(text, 'en')
analysis = analyze_document(text, config, FingerprintThresholds())
result = {}
for locale in ('en', 'de', 'fr', 'es', 'it', 'pt', 'nl'):
    labels = {**get_language_profile(locale).labels, **WORKSPACE_LABELS[locale]}
    options = dict(controls=True, project_overview_enabled=True, project_token='a'*64,
                   labels=labels, language_key=locale, title='Synthetic project overview',
                   publication=dict(isbn_print='9780306406157', isbn_digital='9783161484100'),
                   enabled_actions=('analyze',), research_context_token='c'*64,
                   site_publication_context_token='c'*64)
    result[locale] = {'labels': labels,
        'html': render_dashboard(analysis.chapters, analysis.paragraphs, **options)}
result['readonly'] = render_dashboard(analysis.chapters, analysis.paragraphs, **{**options, 'read_only':True})
print(json.dumps(result))
`);

function report(root = '/Synthetic project') {
  return {schema_version: 'lixity-project-structure/1', ok: true, has_errors: false, root,
    roles: [
      {role: 'manuscript', path: 'drafts/manuscript.md', state: 'available'},
      {role: 'research', path: 'research', state: 'available'},
      {role: 'outputs', path: 'exports', state: 'available'},
      {role: 'output_archive', path: 'exports/archive', state: 'missing'},
      {role: 'submissions', path: null, state: 'unassigned'},
    ],
    artifacts: [
      {name: 'Synthetic #1 %.pdf', path: 'exports/Synthetic #1 %.pdf', size_bytes: 0,
        provenance: 'unknown', downloadable: true},
      {name: '<img src=x onerror=alert(1)>.pdf', path: 'exports/<img src=x onerror=alert(1)>.pdf',
        size_bytes: null, provenance: 'unknown', downloadable: false},
      {name: 'Synthetic backup.tar.gz', path: 'exports/Synthetic backup.tar.gz', size_bytes: 123,
        provenance: 'unknown', downloadable: false},
    ], issues: [], truncated: false};
}

async function settled(page) {
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function checkPublishing(page, labels, locale, width) {
  const panel = page.locator('.edition-check');
  const summary = panel.locator('summary');
  assert.equal(await summary.textContent(), labels.edition_check_title);
  await summary.press('Enter');
  const print = panel.locator('section').first(), digital = panel.locator('section').last();
  assert.match(await print.locator('h3').innerText(), /9780306406157/);
  assert.match(await digital.locator('h3').innerText(), /9783161484100/);
  const suffix = {ebook:'.epub', cover:'.png'};
  const pick = (role, data) => panel.locator('[data-edition-file=' + role + ']').setInputFiles({
    name: 'private-' + role + (suffix[role] || '.pdf'), mimeType:'application/octet-stream', buffer:Buffer.from(data),
  });
  const printProof = print.locator('input[type=checkbox]'), digitalProof = digital.locator('input[type=checkbox]');
  const notice = (section, key) => section.locator('[role=status]').filter({hasText:labels['edition_check_' + key]}).waitFor();
  await pick('interior', '%PDF-1.7 synthetic interior');
  await pick('jacket', '%PDF-1.7 synthetic interior');
  await notice(print, 'duplicate');
  assert.equal(await printProof.isVisible(), false);
  await pick('jacket', '%PDF-1.7 synthetic exterior');
  await printProof.check();
  await notice(print, 'next_print');
  await pick('ebook', '%PDF-1.7 synthetic interior');
  await notice(digital, 'mismatch');
  const first = Buffer.alloc(30);
  first.write('PK\x03\x04');
  first.writeUInt16LE(8, 26);
  first.writeUInt32LE(20, 18);
  first.writeUInt32LE(20, 22);
  await pick('ebook', Buffer.concat([first, Buffer.from('mimetypeapplication/epub+zip')]));
  await pick('cover', [137,80,78,71,13,10,26,10]);
  await digitalProof.check();
  await notice(digital, 'next_digital');
  assert.equal(await printProof.isChecked(), true);
  assert.ok(await panel.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  await panel.evaluate(node => node.scrollIntoView({block:'start',behavior:'instant'}));
  await settled(page);
  assert.ok(await summary.evaluate(node => {
    const box = node.getBoundingClientRect();
    return node.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
  }), 'Project ribbon must leave the check heading accessible');
  if (locale === 'de' || locale === 'en') await page.screenshot({path:path.join(artifacts, 'publishing-' + locale + width + '.png')});
  await pick('interior', 'renamed text');
  await notice(print, 'mismatch');
  assert.equal(await printProof.isChecked(), false);
  await digital.getByRole('button', {name:labels.edition_check_reset, exact:true}).click();
  assert.equal(await digitalProof.isChecked(), false);
  assert.equal(await digital.locator('input[type=file]').first().inputValue(), '');
  await page.locator('#settings-form').evaluate(form => {
    const saved = form.dataset.publicationInitial;
    form.dataset.publicationInitial = '{}';
    form.dataset.publicationInitial = saved;
  });
  assert.equal(await print.locator('input[type=file]').first().inputValue(), '');
  for (const [selector, key, value] of [
    ['#settings-form', 'titleInitial', 'New title'],
    ['#settings-form', 'authorInitial', 'New author'],
    ['body', 'manuscriptSourceSha256', 'a'.repeat(64)],
  ]) {
    await pick('interior', '%PDF-1.7 synthetic interior');
    await pick('jacket', '%PDF-1.7 synthetic exterior');
    await printProof.check();
    await page.locator(selector).evaluate((node, [field, next]) => {
      node.dataset[field] = next;
    }, [key, value]);
    assert.equal(await printProof.isChecked(), false, key + ' requires another proof');
    assert.equal(await print.locator('input[type=file]').first().inputValue(), '');
  }
  await summary.press('Enter');
}

async function mockedFlows(browser) {
  for (const locale of ['en', 'de', 'fr', 'es', 'it', 'pt', 'nl']) for (const width of [1440, 320]) {
    const page = await browser.newPage({viewport: {width, height: 960}, reducedMotion: 'reduce'});
    page.setDefaultTimeout(15000);
    const reads = [], writes = [], errors = [];
    let response = report(), failure = false, hold = null;
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (['error', 'warning'].includes(message.type())) errors.push(message.text()); });
    page.on('request', request => { if (request.method() !== 'GET') writes.push(request.url()); });
    await page.route('http://localhost/**', async route => {
      if (route.request().url().includes('/api/project-structure?')) {
        reads.push(new URL(route.request().url()).searchParams.get('project_token'));
        const payload = response;
        if (hold) await hold;
        await route.fulfill({status: failure ? 500 : 200, json: failure ? {ok: false} : payload}).catch(() => {});
      } else if (route.request().url().includes('/api/')) {
        await route.fulfill({json: {ok: false, initialized: false}});
      } else await route.fulfill({contentType: 'text/html', body: fixtures[locale].html});
    });
    try {
      await page.goto('http://localhost/');
      assert.match(await page.title(), /Synthetic project overview/);
      await settled(page);
      assert.deepEqual(reads, [], 'No project inventory is fetched while reading the manuscript');
      await page.locator('#tab-view-project').focus(); await page.keyboard.press('Enter');
      await page.locator('#project-overview-body:not([hidden])').waitFor();
      assert.deepEqual(reads, [token]);
      const overview = page.locator('#project-overview'), labels = fixtures[locale].labels;
      await checkPublishing(page, labels, locale, width);
      assert.equal(await overview.locator('h3').textContent(), labels.project_structure_title);
      assert.equal(await overview.locator('.project-overview-workflow [data-project-role="manuscript"] button').isVisible(), true);
      assert.equal(await overview.locator('.project-overview-workflow [data-project-role="research"] button').isVisible(), true);
      assert.equal(await overview.locator('.project-overview-technical').getAttribute('open'), null,
        'Project paths and structural details are secondary by default');
      assert.equal(await overview.locator('.project-overview-columns > section').count(), 2);
      assert.ok((await overview.textContent()).includes(labels.project_structure_provenance_unknown));
      assert.ok((await overview.textContent()).includes('<img src=x onerror=alert(1)>.pdf'));
      assert.equal(await overview.locator('img').count(), 0);
      const fileBrowser = overview.locator('.project-overview-browser');
      assert.equal(await fileBrowser.getAttribute('open'), null, 'The output inventory is collapsed initially');
      await fileBrowser.locator('summary').first().click();
      assert.equal(await fileBrowser.locator('.project-overview-output-group').count(), 2);
      assert.equal(await fileBrowser.locator('.project-overview-output-group[open]').count(), 0);
      const search = fileBrowser.locator('input[type=search]');
      await search.fill('backup');
      assert.equal(await fileBrowser.locator('.project-overview-output-group:visible').count(), 1);
      assert.equal(await fileBrowser.locator('.project-overview-row:visible').count(), 1);
      assert.ok((await fileBrowser.locator('.project-overview-row:visible').textContent()).includes('Synthetic backup.tar.gz'));
      await search.fill('nothing matches this');
      assert.ok(await fileBrowser.getByText(labels.project_structure_output_no_matches).isVisible());
      await search.fill('');
      const link = overview.locator('.project-overview-artifacts a');
      assert.equal(await link.count(), 1);
      assert.equal(await link.getAttribute('href'), '/artifact/' + encodeURIComponent('Synthetic #1 %.pdf') + '?project_token=' + token);
      assert.ok((await overview.textContent()).includes('0 B'), 'A measured zero-byte output remains zero');
      assert.equal(await page.locator('.artifacts').count(), 0, 'There is no duplicate generated-file list');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      await overview.screenshot({path: path.join(artifacts, `${locale}-${width}.png`)});
      await page.locator('#tab-view-project').click();
      await page.waitForFunction(() => document.getElementById('project-overview').getAttribute('aria-busy') !== 'true');
      assert.equal(reads.length, 2, 'Each explicit activation inspects again');

      if (locale === 'en') {
        response = {...report(), roles: report().roles.map(role => role.role === 'research' ? {...role, state: 'missing'} : role)};
        await page.locator('#project-overview-refresh').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.equal(await overview.locator('[data-project-role="research"] button').isDisabled(), true);
        assert.ok((await overview.locator('[data-project-role="research"]').textContent()).includes(labels.project_structure_state_missing));
        failure = true;
        await page.locator('#project-overview-refresh').click();
        await page.waitForFunction(text => document.getElementById('project-overview-status').textContent === text, labels.project_structure_failed);
        assert.equal(await page.locator('#project-overview-body').isHidden(), true, 'Failed reads never look like empty results');
        failure = false;
        response = {...report(), has_errors: true, truncated: true,
          issues: [{code: 'output-source-alias', severity: 'error', path: 'exports/source.pdf'},
                   {code: 'inventory-truncated', severity: 'warning', path: 'exports'}]};
        await page.locator('#project-overview-refresh').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.ok((await overview.textContent()).includes(labels.project_structure_issue_source_output));
        assert.ok((await overview.textContent()).includes(labels.project_structure_issue_limited));
        assert.equal(await overview.locator('.project-overview-findings').isVisible(), true, 'Structural warnings are visible without opening folders');
        let release;
        hold = new Promise(resolve => { release = resolve; });
        response = report('/Stale project');
        await page.locator('#project-overview-refresh').click();
        await page.waitForFunction(() => document.getElementById('project-overview').getAttribute('aria-busy') === 'true');
        await page.locator('#settings-form').evaluate((form, value) => { form.dataset.projectToken = value; }, nextToken);
        release(); hold = null;
        await page.waitForFunction(() => document.getElementById('project-overview').getAttribute('aria-busy') !== 'true');
        assert.equal(await page.locator('#project-overview-body').isHidden(), true);
        assert.ok(!(await overview.textContent()).includes('/Stale project'));
        response = report('/Fresh project');
        await page.locator('#project-overview-refresh').click();
        await page.waitForFunction(() => document.getElementById('project-overview-body').textContent.includes('/Fresh project'));
        assert.equal(reads.at(-1), nextToken, 'Retry uses the live settings token');
        assert.ok((await link.getAttribute('href')).endsWith('?project_token=' + nextToken));
      }
      assert.deepEqual(writes, []);
      assert.deepEqual(errors, locale === 'en'
        ? ['Failed to load resource: the server responded with a status of 500 (Internal Server Error)'] : []);
    } finally { await page.close(); }
  }
  const page = await browser.newPage();
  let reads = 0;
  await page.route('http://localhost/**', route => {
    if (route.request().url().includes('/api/project-structure')) reads++;
    return route.fulfill({contentType: 'text/html', body: fixtures.readonly});
  });
  try {
    await page.goto('http://localhost/');
    await page.evaluate(() => switchActiveView('project'));
    assert.equal(await page.locator('#project-overview, .edition-check, .project-backup').count(), 0);
    assert.equal(await page.locator('#view-pane-project.active').count(), 0);
    assert.equal(reads, 0);
  } finally { await page.close(); }
}

async function checkEditionSpacing(page, panel, controls, name) {
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({width, height: 900});
    await panel.screenshot({path: path.join(artifacts, name + '-' + width + '.png')});
    await assertControlSpacing(controls, name + ' at ' + width);
    if (name === 'edition-form' && width === 1440) {
      const tops = await controls.evaluateAll(items => items.filter(el => el.matches('input, select'))
        .map(el => el.getBoundingClientRect().top));
      assert.ok(Math.max(...tops) - Math.min(...tops) <= 1, 'Edition fields on one row must align');
    }
    for (const label of await panel.locator('label.setting-field:visible').all()) {
      const gap = await label.evaluate(el => {
        const caption = document.createRange();
        caption.selectNodeContents(el.firstChild);
        return el.querySelector('input, select').getBoundingClientRect().top - caption.getBoundingClientRect().bottom;
      });
      assert.ok(gap >= 3, name + ': label touches field at ' + width);
    }
  }
  await page.setViewportSize({width: 1280, height: 900});
}

async function backUpReviewedProject(page) {
  const panel = page.locator('.project-backup');
  await panel.locator('summary').click();
  assert.equal(await panel.locator('input:checked').count(), 0);
  await panel.locator('[name=edition_proofs]').check();
  await panel.locator('[name=settings]').check();
  const response = page.waitForResponse(r => r.url().endsWith('/api/project-backup'));
  await panel.locator('button').click();
  const receipt = await (await response).json();
  assert.equal(receipt.edition_proof_count, 1);
  assert.equal(receipt.edition_task_count, 1);
  assert.equal(Object.hasOwn(receipt, 'submission_count'), false);
  await panel.locator('p[tabindex]').waitFor();
  assert.equal(await panel.locator('p[tabindex]').textContent(), receipt.output);
  assert.ok(await panel.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  assert.equal(fs.realpathSync(path.dirname(receipt.output)), fs.realpathSync(artifacts));
  await openProjectActions(page);
  await page.locator('#btn-modal-open-project').click();
  const source = page.locator('#open-proj-path');
  await source.fill(receipt.output);
  const restore = page.locator('.project-restore');
  await restore.locator('summary').click();
  const parent = path.join(fs.realpathSync(artifacts), 'copies');
  fs.mkdirSync(parent);
  await restore.locator('input').fill(parent);
  const restored = page.waitForResponse(r => r.url().endsWith('/api/project-restore'));
  await restore.locator('button').click();
  const result = await (await restored).json();
  assert.equal(path.dirname(result.output), parent);
  await page.waitForFunction(value => document.querySelector('#open-proj-path').value === value, result.output);
  for (const key of ['backup_proof_count', 'backup_task_count', 'backup_submissions_excluded']) {
    const label = await page.evaluate(key => window.LixityComponents.uiLabel(key), key);
    assert.ok(label && label !== key);
    assert.ok((await restore.locator('[role=status]').innerText()).includes(label + (key.endsWith('_count') ? ' (1)' : '')));
  }
  assert.ok(await restore.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  assert.equal(await page.locator('#modal-project-open').isVisible(), true);
  const opened = page.waitForResponse(r => r.url().endsWith('/api/project-open'));
  await page.locator('#btn-submit-open-project').click();
  const selected = await (await opened).json();
  assert.equal(selected.workspace_root, result.output);
  assert.equal(selected.manuscript, path.join(result.output, 'drafts', 'de.md'));
  assert.equal(selected.language, 'de');
  assert.equal(result.edition_proof_count, 1);
  assert.equal(result.edition_task_count, 1);
  assert.equal(result.research_included, true);
}

async function savedReview(browser, url) {
  const page = await browser.newPage({viewport:{width:320,height:960}});
  page.setDefaultTimeout(22500);
  try {
    for (const [action, expected, interior] of [
      ['proof_compare', 'none', 'first'], ['proof_save', true, 'first'],
      ['proof_compare', 'exact', 'first'], ['proof_compare', 'cover_only', 'other'],
    ]) {
      await page.goto(url);
      await page.locator('#tab-view-project').click();
      const panel = page.locator('.edition-check');
      if (!await panel.evaluate(node => node.open)) await panel.locator('summary').click();
      const print = panel.locator('section').first();
      const listing = print.locator('[data-edition-task=listing]');
      if (expected === 'exact' || expected === 'cover_only') {
        await listing.waitFor();
        assert.equal(await listing.isChecked(), true, 'Saved task returns without selecting files');
      }
      for (const [role, content] of [['interior', interior], ['jacket', 'cover']]) {
        await print.locator('[data-edition-file=' + role + ']').setInputFiles({
          name:'private-' + role + '.pdf', mimeType:'application/pdf', buffer:Buffer.from('%PDF-1.7 ' + content),
        });
      }
      assert.equal(await listing.count(), 0);
      const checkbox = print.locator('input[type=checkbox]:not([data-edition-task])');
      if (action === 'proof_save') await checkbox.check();
      const response = page.waitForResponse(r => r.url().endsWith('/api/submission') && r.request().postDataJSON().action === action);
      await print.locator('button').first().click();
      const result = await response;
      const body = result.request().postDataJSON();
      assert.equal(body.action, action);
      assert.ok(!JSON.stringify(body).includes('private-'));
      assert.deepEqual(await result.json(), action === 'proof_save' ? {ok:true,found:true} : {ok:true,match:expected});
      if (expected !== 'none') {
        await print.locator('[data-reviewed-edition]').filter({hasText:/revision: 1/}).waitFor();
      }
      const message = expected === 'none' ? /no matching review/i :
        expected === 'cover_only' ? /book file differs/i : /review is on file/i;
      await print.getByRole('status').filter({hasText:message}).waitFor();
      assert.equal(await checkbox.isChecked(), action === 'proof_save');
      if (action === 'proof_save') {
        await listing.check();
        await print.locator('legend').filter({hasText:'1/3'}).waitFor();
      } else if (expected === 'exact') {
        await listing.waitFor();
        assert.equal(await listing.isChecked(), true);
      } else assert.equal(await listing.count(), 0);
    }
    await backUpReviewedProject(page);
  } finally { await page.close(); }
}

async function nativeFlows(browser) {
  const server = await startNativeServer(String.raw`
import json, sys, threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.research import api
from lixity.server import LixityServerHandler
base = Path(sys.argv[1]); projects = {}
for name in ('Alpha', 'Beta'):
    project = base / name.lower()
    api.init(project, title=name)
    manuscript = project / 'drafts' / 'manuscript.md'; manuscript.parent.mkdir()
    manuscript.write_text('## Synthetic chapter\n\nThe keeper watches the quiet river.\n', encoding='utf-8')
    (project / 'lixity.toml').write_text('title = "' + name + '"\nlanguage = "en"\nmanuscript = "drafts/manuscript.md"\n', encoding='utf-8')
    (manuscript.parent / 'de.md').write_text('## Beginn\n\nDer Fluss ist still. Der Fluss ist still.\n\nEs regnet.\n\nEs regnet.\n', encoding='utf-8')
    with (project / 'lixity.toml').open('a') as config:
        config.write('[manuscript_editions]\noriginal = {title="Source", path="drafts/manuscript.md", language="en"}\n')
    exports = project / 'exports'; (exports / 'archive').mkdir(parents=True)
    (exports / 'Synthetic #1 %.pdf').write_bytes(b'%PDF synthetic ' + name.encode())
    (exports / 'source-copy.md').hardlink_to(manuscript)
    api.create_dossier(project, title=name + ' synthetic dossier', body='Synthetic retained notes only.')
    projects[name] = {'root': str(project), 'manuscript': str(manuscript)}
alpha = projects['Alpha']
LixityServerHandler.workspace_root = alpha['root']; LixityServerHandler.research_dir = alpha['root']
LixityServerHandler.source_input = alpha['manuscript']; LixityServerHandler.exports_dir = str(base / 'alpha' / 'exports')
LixityServerHandler.language = 'en'; LixityServerHandler.refresh()
class DifferentArchive(LixityServerHandler):
    workspace_root = alpha['root']
    source_input = alpha['manuscript']
    exports_dir = str(base / 'alpha' / 'exports')
    research_dir = projects['Beta']['root']
DifferentArchive.refresh()
different = ThreadingHTTPServer(('127.0.0.1', 0), DifferentArchive)
threading.Thread(target=different.serve_forever, daemon=True).start()
from lixity.server.workspaces import WorkspaceRegistry
managed = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
managed.workspaces = WorkspaceRegistry(LixityServerHandler)
threading.Thread(target=managed.serve_forever, daemon=True).start()
server = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}',
    'different_url': f'http://127.0.0.1:{different.server_port}', 'managed_url': f'http://127.0.0.1:{managed.server_port}', 'projects': projects}), flush=True)
server.serve_forever()
`, artifacts);
  function filesIn(directory) {
    return fs.readdirSync(directory, {withFileTypes: true}).flatMap(entry => {
      const file = path.join(directory, entry.name);
      return entry.isDirectory() ? filesIn(file) : [file];
    });
  }
  const originals = new Map(Object.values(server.fixture.projects).flatMap(project => filesIn(project.root))
    .map(file => [file, fs.readFileSync(file)]));
  try {
    for (const width of [1440, 320]) {
      const page = await browser.newPage({viewport: {width, height: 1000}, reducedMotion: 'reduce'});
      page.setDefaultTimeout(30000);
      const errors = [], writes = [], reads = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('console', message => { if (['error', 'warning'].includes(message.type())) errors.push(message.text()); });
      try {
        const reset = await page.request.post(server.fixture.url + '/api/project-open', {data: {path: server.fixture.projects.Alpha.root}});
        assert.equal(reset.status(), 200);
        page.on('request', request => {
          const url = new URL(request.url());
          assert.equal(url.origin, server.fixture.url, 'All native requests use the disposable loopback fixture');
          const readerLookup = url.pathname.endsWith('/edition-review') && request.postDataJSON()?.action === 'reader';
          if (request.method() !== 'GET' && !readerLookup) writes.push(url.pathname);
          if (url.pathname === '/api/project-structure') reads.push(url);
        });
        await page.goto(server.fixture.url);
        await page.locator('#research-manuscript-review .ctl-note').first().waitFor({state: 'attached'});
        assert.deepEqual(reads, [], 'Native reading does not inspect project folders in the background');
        await page.locator('#tab-view-project').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        const overview = page.locator('#project-overview');
        assert.equal(await overview.locator('.project-overview-workflow [data-project-role="manuscript"] button').isVisible(), true);
        assert.equal(await overview.locator('.project-overview-workflow [data-project-role="research"] button').isVisible(), true);
        assert.equal(await overview.locator('.project-overview-technical').getAttribute('open'), null);
        assert.equal(await page.locator('#settings-speech').count(), 1, 'Native fixture enables audio');
        const audioSettings = page.locator('#project-settings #project-audio-settings');
        assert.equal(await audioSettings.locator('#runtime-open').count(), 1, 'Services live with project settings');
        assert.equal(await overview.locator('#settings-speech, #settings-speech-output, #settings-speech-mic').count(), 0,
          'Refreshing the overview cannot move configuration out of settings');
        await audioSettings.locator('#settings-speech').click();
        await page.locator('#modal-speech[open]').waitFor();
        assert.equal(await page.locator('#modal-speech[open]').count(), 1);
        assert.equal(await page.locator('#speech-title').textContent(), fixtures.en.labels.speech_profiles_title);
        await page.locator('#modal-speech button').first().click();
        await audioSettings.locator('#settings-speech-output').click();
        await page.locator('#modal-speech[open]').waitFor();
        assert.equal(await page.locator('#modal-speech[open]').count(), 1);
        assert.equal(await page.locator('#speech-title').textContent(), fixtures.en.labels.speech_chapter_output);
        await page.locator('#modal-speech button').first().click();
        await page.locator('#tab-view-project').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.ok((await overview.textContent()).includes(server.fixture.projects.Alpha.root));
        assert.ok((await overview.textContent()).includes('drafts/manuscript.md'));
        const outputs = overview.locator('.project-overview-artifacts a');
        assert.equal(await outputs.count(), 1, 'The source hardlink is listed without an output link');
        const href = await outputs.getAttribute('href');
        const downloaded = await page.request.get(server.fixture.url + href);
        assert.equal(downloaded.status(), 200);
        assert.equal((await downloaded.body()).toString(), '%PDF synthetic Alpha', 'The filename is URL-decoded exactly once');
        const oldToken = new URL(server.fixture.url + href).searchParams.get('project_token');
        assert.equal(oldToken, await page.locator('#settings-form').getAttribute('data-project-token'));
        await overview.locator('[data-project-role="manuscript"] button').click();
        assert.equal(await page.locator('#view-pane-analysis.active').count(), 1);
        await page.locator('#tab-view-project').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.equal(await audioSettings.locator('#settings-speech').count(), 1, 'Settings survive overview navigation and refresh');
        await overview.locator('[data-project-role="research"] button').click();
        assert.equal(await page.locator('#view-pane-research.active').count(), 1);
        await page.waitForFunction(() => document.querySelector('#research-tabs [data-rtab="dossiers"]').getAttribute('aria-selected') === 'true');
        await page.waitForFunction(() => document.getElementById('rtab-dossiers').textContent.includes('Alpha synthetic dossier'));
        await page.locator('#tab-view-project').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
        await overview.screenshot({path: path.join(artifacts, `native-${width}.png`)});
        assert.deepEqual(writes, [], 'Overview inspection, navigation and existing downloads write no project state');
        const opened = await page.request.post(server.fixture.url + '/api/project-open', {data: {path: server.fixture.projects.Beta.root}});
        assert.equal(opened.status(), 200);
        const stale = await page.request.get(server.fixture.url + href);
        assert.equal(stale.status(), 409, 'A formerly visible output link cannot read a newly selected project');
        const staleOverview = await page.request.get(server.fixture.url + '/api/project-structure?project_token=' + oldToken);
        assert.equal(staleOverview.status(), 409);
        await page.reload();
        await page.locator('#tab-view-project').click();
        await page.locator('#project-overview-body:not([hidden])').waitFor();
        assert.ok((await overview.textContent()).includes(server.fixture.projects.Beta.root));
        assert.ok(!(await overview.textContent()).includes(server.fixture.projects.Alpha.root));
        assert.deepEqual(errors, []);
      } finally { await page.close(); }
    }
    const different = await browser.newPage();
    different.setDefaultTimeout(30000);
    try {
      await different.goto(server.fixture.different_url);
      await different.locator('#tab-view-project').click();
      await different.locator('#project-overview-body:not([hidden])').waitFor();
      const button = different.locator('[data-project-role="research"] button');
      assert.equal(await button.isDisabled(), true, 'A different selected Research archive cannot be opened as this project’s archive');
      assert.equal(await button.getAttribute('data-switch-view'), null);
      assert.ok((await different.locator('[data-project-role="research"]').textContent()).includes(fixtures.en.labels.project_structure_research_context));
    } finally { await different.close(); }
    for (const [file, bytes] of originals) assert.deepEqual(fs.readFileSync(file), bytes, 'Read-only inspection preserves synthetic project bytes: ' + file);
    assert.deepEqual(Object.values(server.fixture.projects).flatMap(project => filesIn(project.root)).sort(), [...originals.keys()].sort());
    const editionPage = await browser.newPage();
    try {
      await editionPage.goto(server.fixture.url);
      await editionPage.locator('#tab-view-project').click();
      const editor = editionPage.locator('#project-overview form');
      await editionPage.locator('#project-overview details').filter({has: editionPage.locator('form')}).locator('summary').first().click();
      await checkEditionSpacing(editionPage, editor, editor.locator('input, select, button'), 'edition-form');
      await editor.locator('input').nth(0).fill('drafts/de.md');
      await editor.locator('input').nth(1).fill('Deutsche Ausgabe');
      await editor.locator('select').selectOption('de');
      await Promise.all([editionPage.waitForNavigation(), editor.locator('button').click()]);
      await editionPage.locator('#tab-view-project').click();
      const panel = editionPage.locator('#project-overview details').filter({has: editionPage.locator('form')});
      await panel.locator('summary').first().click();
      await Promise.all([editionPage.waitForNavigation(), panel.getByRole('button', {name: 'Deutsche Ausgabe · de'}).click()]);
      assert.ok((await editionPage.title()).includes('Deutsche Ausgabe'));
      assert.equal(await editionPage.locator('html').getAttribute('lang'), 'en');
      await editionPage.locator('#tab-view-project').click();
      const review = editionPage.locator('#project-overview details').filter({has: editionPage.locator('summary', {hasText: 'Compare chapters'})}).first();
      await review.locator('summary').first().click();
      await review.getByRole('button', {name: 'Compare chapters', exact: true}).click();
      await checkEditionSpacing(editionPage, review, review.locator('select, button'), 'chapter-comparison');
      await review.getByRole('button', {name: 'Confirm review'}).click();
      await review.getByRole('button', {name: /Reviewed/}).waitFor();
      const records = path.join(server.fixture.projects.Beta.root, 'edition-reviews');
      const record = path.join(records, fs.readdirSync(records).find(name => name.endsWith('.json')));
      const chapterReview = JSON.parse(fs.readFileSync(record, 'utf8')).links[0];
      delete chapterReview.target_body;
      delete chapterReview.decision;
      const legacy = JSON.stringify({version:1, links:[chapterReview]});
      fs.writeFileSync(record, legacy);
      await review.getByRole('button', {name:/Reviewed/}).click();
      await review.getByText(fixtures.en.labels.edition_review_missing_translation).waitFor();
      assert.equal(await review.locator('[data-edition-text=previous_translation] .edition-review-text').count(), 0);
      assert.equal(fs.readFileSync(record, 'utf8'), legacy, 'Reading an old pair does not invent its missing translation');
      await review.getByRole('combobox', {name:'Source chapter · Paragraph'}).selectOption('1');
      await review.getByRole('combobox', {name:'Translated chapter · Paragraph'}).selectOption('1');
      await review.getByRole('button', {name:'Compare chapters', exact:true}).click();
      await review.getByRole('button', {name:'Confirm review'}).click();
      await review.getByRole('button', {name:/§ 1.*Reviewed/}).waitFor();
      assert.equal(await review.getByRole('combobox', {name:'Source chapter · Paragraph'}).inputValue(), '1');
      await editionPage.reload();
      await editionPage.locator('#tab-view-project').click();
      await review.locator('summary').first().click();
      await review.getByRole('button', {name:/§ 1.*Reviewed/}).waitFor();
      assert.equal(await review.getByRole('combobox', {name:'Translated chapter · Paragraph'}).inputValue(), '1');
      const sample = review.locator('details').filter({has: editionPage.locator('summary', {hasText:'Bilingual reading sample'})});
      await sample.locator('summary').click();
      await sample.getByRole('checkbox').last().check();
      const saved = editionPage.waitForEvent('download');
      await sample.getByRole('button', {name:'Bilingual reading sample'}).click();
      const file = await saved;
      assert.equal(file.suggestedFilename(), 'edition-review.html');
      const html = fs.readFileSync(await file.path(), 'utf8');
      assert.ok(html.includes('The keeper watches the quiet river.') && html.includes('Der Fluss ist still.'));
      await sample.locator('summary').click();
      await review.getByRole('button', {name:'Compare chapters', exact:true}).click();
      await review.getByRole('button', {name:'Confirm and continue'}).click();
      await editionPage.waitForFunction(() => document.activeElement?.closest('#project-overview') !== null);
      await editionPage.locator('#tab-view-analysis').click();
      await editionPage.locator('#workbench-overview-open').click();
      await openAnalysisSection(editionPage, 'motifs');
      const echo = editionPage.locator('#motifs details.motif-occurrence-group').filter({has: editionPage.locator('[data-motif-group^="echo-"]')}).first();
      await echo.locator('summary').click();
      await echo.locator('[data-motif-jump]').first().click();
      await editionPage.locator('#motif-selection-bar').getByRole('button', {name:'Compare linked paragraphs'}).click();
      const readerReview = editionPage.locator('#reader-inspector .edition-reader-passage');
      await readerReview.locator('[data-edition-text=translation] .edition-review-text').filter({hasText:'Der Fluss ist still.'}).waitFor();
      assert.match(await readerReview.textContent(), /Source · Reviewed/);
      assert.match(await readerReview.textContent(), /The keeper watches the quiet river\./);
      for (const width of [1440, 390, 320]) {
        await editionPage.setViewportSize({width, height: 900});
        for (const colorScheme of ['light', 'dark']) {
          await editionPage.emulateMedia({colorScheme});
          assert.equal(await readerReview.evaluate(node => node.scrollWidth <= node.clientWidth + 1), true);
          await readerReview.screenshot({path: path.join(artifacts, `reader-edition-${width}-${colorScheme}.png`)});
        }
      }
      await editionPage.setViewportSize({width: 1280, height: 900});
      await readerReview.getByRole('button', {name:'Compare chapters'}).click();
      await review.locator('[data-edition-text=translation] .edition-review-text').filter({hasText:'Der Fluss ist still.'}).waitFor();
      const sourceFile = server.fixture.projects.Beta.manuscript;
      const sourceBytes = fs.readFileSync(sourceFile);
      const translationFile = path.join(server.fixture.projects.Beta.root, 'drafts', 'de.md');
      const translationBytes = fs.readFileSync(translationFile);
      try {
        fs.writeFileSync(sourceFile, sourceBytes.toString().replace('quiet river', 'rising river'));
        await review.locator('summary').first().click();
        await review.locator('summary').first().click();
        await review.getByRole('button', {name: /§ 1.*Source changed/}).click();
        await review.getByText('The keeper watches the rising river.', {exact:true}).waitFor();
        await review.getByText('The keeper watches the quiet river.', {exact:true}).waitFor();
        assert.equal(await review.locator('ins').textContent(), 'rising');
        assert.equal(await review.locator('del').textContent(), 'quiet');
        await checkEditionSpacing(editionPage, review, review.locator('select, button'), 'reviewed-comparison');
        await editionPage.locator('#tab-view-analysis').click();
        const hint = editionPage.locator('.edition-reader-review').filter({hasText:'Source changed'});
        await editionPage.evaluate(() => { window.Diff.diffWordsWithSpace = () => undefined; });
        await hint.locator('summary').click();
        await hint.getByText('Large change:', {exact:false}).waitFor();
        await hint.locator('ins').waitFor();
        assert.equal(await hint.locator('ins').textContent(), 'rising');
        const gaps = editionPage.locator('.edition-reader-gaps');
        await gaps.getByText(/2 unassigned/).waitFor();
        assert.equal(await gaps.count(), 1);
        assert.doesNotMatch(await gaps.textContent(), /§/);
        for (const width of [1280, 320]) {
          await editionPage.setViewportSize({width, height: 900});
          assert.ok(await gaps.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
        }
        await editionPage.setViewportSize({width: 1280, height: 900});
        await gaps.getByRole('button', {name:'Compare chapters'}).click();
        await editionPage.waitForFunction(() => document.querySelector('#project-overview select[aria-label="Translated chapter · Paragraph"]')?.value === '2');
        fs.writeFileSync(translationFile, translationBytes.toString().replace('Der Fluss ist still.', 'Der Fluss ist laut.'));
        await review.locator('summary').first().click();
        await review.locator('summary').first().click();
        await review.getByRole('button', {name: /§ 1.*Both editions changed/}).click();
        const grid = review.locator('.edition-review-columns');
        await grid.locator('[data-edition-text=translation] ins').waitFor();
        assert.deepEqual(await grid.locator('.edition-review-text').allTextContents(), [
          'The keeper watches the quiet river.', 'The keeper watches the rising river.',
          'Der Fluss ist still. Der Fluss ist still.', 'Der Fluss ist laut. Der Fluss ist still.',
        ]);
        assert.deepEqual(await grid.locator('del, ins').allTextContents(), ['quiet', 'rising', 'still', 'laut']);
        for (const width of [1440, 320]) {
          await editionPage.setViewportSize({width, height:900});
          await settled(editionPage);
          const layout = await grid.evaluate(node => {
            const rects = Array.from(node.children, child => child.getBoundingClientRect());
            return {rows:new Set(rects.map(r => r.top)).size, columns:new Set(rects.map(r => r.left)).size,
              fits:rects.every(r => r.left >= 0 && r.right <= innerWidth && r.height > 0) && node.scrollWidth <= node.clientWidth};
          });
          assert.deepEqual(layout, width === 1440 ? {rows:2, columns:2, fits:true} : {rows:4, columns:1, fits:true});
        }
        const independent = fixtures.en.labels.edition_review_independent;
        await review.getByRole('button', {name:independent, exact:true}).click();
        const reviewedPair = review.getByRole('button', {name:/§ 1.*Reviewed.*Independent literary/});
        await reviewedPair.click();
        await review.getByText(fixtures.en.labels.edition_review_previous_independent).waitFor();
        assert.equal(await grid.locator('del, ins').count(), 0);
        assert.equal(await grid.locator('[data-edition-text=previous_translation] p').textContent(), 'Der Fluss ist laut. Der Fluss ist still.');
        await editionPage.setViewportSize({width:1280, height:900});
      } finally {
        fs.writeFileSync(sourceFile, sourceBytes);
        fs.writeFileSync(translationFile, translationBytes);
      }
      await editionPage.locator('[data-project-role="research"] button').click();
      await editionPage.waitForFunction(() => document.getElementById('rtab-dossiers').textContent.includes('Beta synthetic dossier'));
      const managed = server.fixture.managed_url;
      const selection = {path: server.fixture.projects.Beta.root, edition: 'original'};
      const opened = await editionPage.request.post(managed + '/api/project-open', {data: selection});
      await editionPage.goto(managed + (await opened.json()).workspace_url);
      await editionPage.locator('#tab-view-project').click();
      const picker = editionPage.locator('#project-overview details').filter({has: editionPage.locator('form')});
      await picker.locator('summary').first().click();
      fs.renameSync(translationFile, translationFile + '.moved');
      async function refreshPicker() {
        await Promise.all([editionPage.waitForResponse(r => r.url().includes('/api/project-structure?')),
          editionPage.locator('#project-overview-refresh').click()]);
        const summary = picker.locator('summary').first();
        await summary.click();
      }
      try {
        await refreshPicker();
        const missing = picker.getByRole('button', {name:/Deutsche Ausgabe.*drafts\/de.md/});
        await missing.waitFor();
        assert.equal(await missing.isDisabled(), true);
      } finally { fs.renameSync(translationFile + '.moved', translationFile); }
      await refreshPicker();
      await picker.getByLabel('Open in a new window').check();
      const cachedViews = page => page.evaluate(() => Object.keys(sessionStorage)
        .filter(key => key.startsWith('lixity.edition-view:')).map(key => JSON.parse(sessionStorage[key]).api));
      const originalApi = new URL(editionPage.url()).pathname + 'api';
      assert.ok((await cachedViews(editionPage)).includes(originalApi));
      const popupEvent = editionPage.waitForEvent('popup');
      await picker.getByRole('button', {name: 'Deutsche Ausgabe · de'}).click();
      const other = await popupEvent;
      try {
        await other.waitForURL(/\/w\/[a-f0-9]{32}\/$/);
        assert.ok((await other.title()).includes('Deutsche Ausgabe'));
        assert.ok(!(await cachedViews(other)).includes(originalApi));
        assert.ok((await cachedViews(editionPage)).includes(originalApi));
        assert.ok((await editionPage.title()).includes('Source'));
        assert.notEqual(new URL(other.url()).pathname, new URL(editionPage.url()).pathname);
      } finally { await other.close(); }
      await picker.getByLabel('Open in a new window').uncheck();
      const editionUrls = new Set([new URL(editionPage.url()).pathname]);
      for (let turn = 0; turn < 18; turn++) {
        const name = turn % 2 ? 'Source · en' : 'Deutsche Ausgabe · de';
        await Promise.all([editionPage.waitForNavigation(), picker.getByRole('button', {name}).click()]);
        editionUrls.add(new URL(editionPage.url()).pathname);
        assert.equal(await editionPage.locator('#set-language').inputValue(), turn % 2 ? 'en' : 'de');
        await editionPage.locator('#tab-view-project').click();
        await picker.locator('summary').first().click();
      }
      assert.equal(editionUrls.size, 2, 'Switching in one tab reuses the two checked views');
    } finally { await editionPage.close(); }
    await savedReview(browser, server.fixture.url);
  } finally { await server.close(); }
}

(async () => {
  const browser = await launchChromium();
  try { await mockedFlows(browser); await nativeFlows(browser); }
  finally { await browser.close(); }
  console.log('Project structure: seven-locale desktop/mobile explicit reads, separate sources/outputs, retry, stale-token rejection, keyboard and read-only isolation; native source navigation, encoded output downloads, project switch and read-only project bytes passed. ' + artifacts);
})().catch(error => { console.error(error); process.exitCode = 1; });
