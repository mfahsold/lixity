// Selection actions must retain their exact manuscript, paragraph and occurrence.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {playwrightModule} = require('../../../scripts/browser_tools.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const {startNativeServer} = require('./native-server.cjs');

const source = String.raw`
import json, sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from uuid import uuid4
from lixity.config import read_explicit_project_config
from lixity.edition_review import review
from lixity.manuscript_editing import ManuscriptStore
from lixity.research import api
from lixity.server import LixityServerHandler
base = Path(sys.argv[1]).resolve(); project = base / 'synthetic'
api.init(project, title='Synthetic passage')
manuscript = project / 'en.md'
manuscript.write_text('## Arrival\n\nThe orange lamp. The blue lamp.\n\nA bright sign.\n', encoding='utf-8')
(project / 'de.md').write_text('## Ankunft\n\nDie rote Lampe. Die blaue Lampe.\n', encoding='utf-8')
(project / 'lixity.toml').write_text('language="en"\nmanuscript="en.md"\n[terms.lamp]\n'
    '[terms."bright sign"]\naliases=["sign"]\n[manuscript_editions]\n'
    'de={title="Deutsch",path="de.md",language="de"}\nen={title="English",path="en.md",language="en"}\n', encoding='utf-8')
store = ManuscriptStore(project, manuscript)
opened = store.open()
store.save(store.document, opened["revision"], uuid4().hex, opened["text"].replace("orange", "red"))
settings = read_explicit_project_config(project)
payload = dict(source='de', target='en', action='compare', source_chapter=1, target_chapter=1,
               source_paragraph=1, target_paragraph=1)
compared = review(project, str(manuscript), settings, payload)
review(project, str(manuscript), settings, dict(payload, action='confirm', token=compared['token']))
LixityServerHandler.workspace_root = str(project); LixityServerHandler.research_dir = str(project)
LixityServerHandler.source_input = str(manuscript); LixityServerHandler.exports_dir = str(base / 'exports')
LixityServerHandler.language = 'en'; LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'project': str(project)}), flush=True)
server.serve_forever()
`;

async function checkWidth(browser, fixture, width) {
  const page = await browser.newPage({viewport: {width, height: 820}, reducedMotion:'reduce'});
  page.setDefaultTimeout(7000);
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (new URL(request.url()).pathname === '/api/settings') writes.push(request.postDataJSON());
  });
  const config = path.join(fixture.project, 'lixity.toml'), file = path.join(fixture.project, 'en.md');
  const original = fs.readFileSync(file, 'utf8'), saved = fs.readFileSync(config, 'utf8');
  await page.goto(fixture.url);
  await page.locator('#tab-view-analysis').click();
  const paragraph = page.locator('#chapters .ptext .ptext-inner > p').first();
  const tools = page.locator('#manuscript-selection-tools');
  const dialog = page.locator('#manuscript-term-selection');
  const save = dialog.getByRole('button', {name:'Save exclusion'});
  async function select(action, partial = false, target = paragraph) {
    await target.scrollIntoViewIfNeeded();
    await target.evaluate((element, partial) => {
      const range = document.createRange();
      range.selectNodeContents(element);
      if (partial) {
        const first = document.createTreeWalker(element, NodeFilter.SHOW_TEXT).nextNode();
        range.setStart(first, 0);
        range.setEnd(first, 1);
      }
      getSelection().removeAllRanges();
      getSelection().addRange(range);
    }, partial);
    await expect(tools).toBeVisible();
    assert.deepEqual(await tools.locator('button').evaluateAll(nodes => nodes.map(n => n.dataset.readerAction)
      .filter(name => ['link','approve','history','edition','exclude'].includes(name))), ['link','approve','history','edition','exclude']);
    assert.ok(await tools.evaluate(el => {
      const selected = getSelection().getRangeAt(0).getBoundingClientRect();
      const overlay = el.getBoundingClientRect();
      return el.scrollWidth <= el.clientWidth + 1 && (overlay.bottom <= selected.top || overlay.top >= selected.bottom) &&
        [...el.children].every(n => {
          const r = n.getBoundingClientRect();
          return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
        });
    }));
    await tools.locator('[data-reader-action=' + action + ']').click();
  }
  await select('history');
  const comparison = page.locator('#manuscript-comparison');
  await expect(comparison.locator('#manuscript-comparison-base')).toHaveValue('The orange lamp. The blue lamp.');
  await expect(comparison.locator('#manuscript-comparison-current')).toHaveValue('The red lamp. The blue lamp.');
  await expect(comparison.locator('#manuscript-comparison-use')).toBeHidden();
  assert.ok(await comparison.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
  await comparison.locator('#manuscript-comparison-cancel').click();
  await select('edition');
  await expect(page.locator('#reader-inspector .edition-reader-passage')).toContainText('Die rote Lampe.');
  await page.locator('#reader-inspector-close').click();
  await select('exclude', true);
  await expect(dialog.getByRole('status')).toContainText('No complete term match');
  await expect(save).toBeDisabled();
  await dialog.getByRole('button', {name:'Cancel'}).click();
  await select('exclude');
  await expect(dialog.locator('blockquote')).toHaveText('The red lamp.');
  await dialog.locator('select').selectOption('1');
  await expect(dialog.locator('blockquote')).toHaveText('The blue lamp.');
  await expect(dialog.locator('mark')).toHaveText('lamp');
  await expect(save).toBeEnabled();
  assert.ok(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
  await dialog.getByRole('button', {name:'Cancel'}).click();
  assert.equal(writes.length,0);
  assert.equal(fs.readFileSync(config, 'utf8'), saved);
  if (width === 1280) {
    // A proposed exclusion that reveals a nested alias cannot be approved here.
    await select('exclude', false, page.locator('#chapters .ptext .ptext-inner > p').nth(1));
    await expect(dialog.getByRole('status')).toContainText('Overlapping term match');
    await expect(save).toBeDisabled();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    assert.equal(writes.length, 0);
  }
  if (width === 320) {
    await select('exclude');
    await expect(save).toBeEnabled();
    fs.writeFileSync(file, original + '\nChanged.\n');
    const changed = page.waitForResponse(r => r.url().endsWith('/api/settings'));
    await save.click();
    assert.equal((await changed).status(),409);
    await expect(save).toBeDisabled();
    assert.equal(fs.readFileSync(config, 'utf8'), saved);
    fs.writeFileSync(file, original);
    await dialog.getByRole('button', {name:'Cancel'}).click();
    await select('exclude');
    await dialog.locator('select').selectOption('1');
    await expect(dialog.locator('blockquote')).toHaveText('The blue lamp.');
    await save.click();
    await expect(dialog).toBeHidden();
    assert.equal(writes.length, 2);
    assert.equal(writes[1].terms.lamp.exclusions.length, 1);
    assert.equal(writes[1].terms.lamp.exclusions[0].start, 'The red lamp. The blue '.length);
    assert.doesNotMatch(fs.readFileSync(config, 'utf8'), /blue lamp/);
    await page.reload();
    await page.locator('#tab-view-analysis').click();
    await select('exclude');
    await expect(dialog.locator('blockquote')).toHaveText('The red lamp.');
    await expect(dialog.locator('option')).toHaveCount(1);
  }
  assert.equal(fs.readFileSync(file, 'utf8'), original);
  assert.deepEqual(errors, []);
  await page.close();
}

module.exports = async function verifySelectedPassage(browser) {
  const server = await startNativeServer(source, fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-selection-')));
  try {
    for (const width of [1280, 320]) await checkWidth(browser, server.fixture, width);
    console.log('Selected passage history, translation and individual exclusion passed at 1280/320.');
  } finally { await server.close(); }
};
