// Structural reading remains searchable without acquiring analysis/claim anchors.
const assert = require('node:assert/strict');
const path = require('node:path');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const html = pythonFixture(`
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from lixity.server.views import build_server_dashboard
source = '''# A voyage

Preface unique.

Second preface paragraph.

## Departure

A quiet garden gives this sentence a place to begin.

### At the quay

> İ A quotation unique.

[^n]: A note unique.

[^m]: Another note.

## Empty

## Anmerkungen und Literaturverzeichnis

Appendix unique.

Second reference.

~~~
<img src=https://example.test/never>
~~~
'''
with TemporaryDirectory() as root:
    path = Path(root) / "voyage.md"
    path.write_text(source, encoding="utf-8")
    html, _ = build_server_dashboard(str(path), title="A voyage", project_root=root)
    print(json.dumps(html))
`, {root});
(async () => {
  const browser = await launchChromium();
  try {
    for (const width of [2560, 1440, 320]) {
      const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
      const requests = [], errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: html}));
      page.on('request', request => {if (request.url().includes('example.test')) requests.push(request.url());});
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-analysis').click();
      const main = page.locator('#chapters');
      const sourceTitle = main.locator('.reader-heading').filter({hasText:'A voyage'}).first();
      const generatedTitle = page.locator('.workspace-shell .project-header h1');
      assert.equal(await sourceTitle.isVisible(), true, 'Authored manuscript title remains in the original reading tree');
      assert.equal(await page.getByRole('heading', {level:1, name:'A voyage', exact:true}).count(), 1,
        'Project identity remains the accessible top-level heading');
      const chromeBox = await generatedTitle.boundingBox();
      assert.ok(chromeBox && chromeBox.width > 1 && chromeBox.height > 1,
        'Project identity remains visible when the authored heading matches it');
      assert.equal(await page.locator('.analysis-outline-contents').isVisible(), false,
        'Analysis destinations do not occupy the reading column');
      assert.equal(await page.locator('.analysis-outline-layout').evaluate(node => getComputedStyle(node).display), 'block',
        'Reading reserves no empty column for hidden analysis destinations');
      await sourceTitle.evaluate(node => window.retainedSourceTitle = node);
      await page.locator('#tab-view-project').click();
      assert.equal(await generatedTitle.isVisible(), true, 'Project identity remains available outside the manuscript');
      await page.locator('#tab-view-research').click();
      assert.equal(await generatedTitle.isVisible(), true);
      await page.locator('#tab-view-analysis').click();
      await page.locator('#workbench-overview-open').click();
      assert.equal(await generatedTitle.isVisible(), true, 'Overview retains project context');
      assert.equal(await page.locator('.analysis-outline-contents').isVisible(), false,
        'The compact workflow chooser replaces the exhaustive destination list');
      assert.equal(await page.locator('[data-analysis-workflow]:visible').count(), 3);
      await page.locator('#workbench-overview-back').click();
      const returnedBox = await generatedTitle.boundingBox();
      assert.ok(returnedBox && returnedBox.width > 1 && returnedBox.height > 1);
      assert.equal(await page.locator('.analysis-outline-contents').isVisible(), false);
      assert.equal(await sourceTitle.evaluate(node => node === window.retainedSourceTitle), true);

      // Chapters use content-visibility: auto. Wait for rendered text after restoring the reader.
      await page.waitForFunction(() => document.querySelector("#chapters").innerText.trim().length > 0,
        null, {timeout: 3000});
      assert.match(await main.innerText(), /Preface unique/);
      assert.match(await main.innerText(), /quotation unique/);
      assert.match(await main.innerText(), /note unique/);
      assert.match(await main.innerText(), /Appendix unique/);
      assert.equal(await main.locator('.ptext').count(), 1);
      assert.equal(await main.locator('img, script').count(), 0);
      assert.equal(await main.locator('.reader-structural [data-reader-paragraph]').count(), 0);
      const notices = main.locator('.reader-coverage[role="note"]');
      assert.deepEqual(await notices.locator('span').allTextContents(), ['Front matter', 'Footnotes', 'Appendix']);
      assert.deepEqual(await notices.evaluateAll(nodes => nodes.map(n => n.nextElementSibling.textContent)),
        ['Preface unique.', 'İ A quotation unique.', '[n] A note unique.', 'Appendix unique.'],
        'Each notice precedes its group, including an unmeasured quotation');
      assert.ok(await notices.evaluateAll(nodes => nodes.every(n => n.scrollWidth <= n.clientWidth)));
      const subheading = main.locator('.reader-heading').filter({hasText: 'At the quay'});
      const fontSize = locator => locator.evaluate(node => parseFloat(getComputedStyle(node).fontSize));
      const normalHeading = await fontSize(subheading);
      const normalTitle = await fontSize(sourceTitle);
      assert.ok(normalTitle > normalHeading);
      const normalProse = await fontSize(main.locator('.ptext p'));
      await page.locator('#reader-settings > summary').click();
      await page.locator('#reader-text-larger').click();
      assert.ok(await fontSize(sourceTitle) > normalTitle, 'The book title follows the reading size');
      assert.ok(await fontSize(subheading) > normalHeading, 'Authored subheadings follow the reading size');
      assert.ok(await fontSize(main.locator('.ptext p')) > normalProse, 'Continuous prose follows the same size setting');
      await page.locator('#reader-text-smaller').click();
      await page.locator('#reader-settings > summary').click();
      const original = await main.locator('.ptext p').textContent();
      const field = page.locator('#text-search');
      for (const query of ['Preface unique', 'quotation unique', 'note unique', 'Appendix unique']) {
        await field.fill(query); await field.press('Enter');
        assert.equal(await main.locator('.reader-coverage:visible').count(), 0, 'Search only shows matching blocks');
        assert.equal(await main.locator('.reader-structural:not(.text-miss)').count(), 1);
        assert.equal(await main.locator('.reader-structural:not(.text-miss)').isVisible(), true);
        assert.equal(await main.locator('.reader-structural:not(.text-miss) mark').textContent(), query,
          'Structural search marks the original substring after case-fold-expanding characters');
        await field.press('Escape');
        assert.equal(await main.locator('.reader-coverage:visible').count(), 4);
      }
      await page.locator('#reader-chapter').selectOption({label: 'Empty'});
      assert.equal(await main.locator('h2').filter({hasText: 'Empty'}).isVisible(), true);
      assert.equal(await main.locator('.ptext p').textContent(), original);
      assert.deepEqual(requests, []); assert.deepEqual(errors, []);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      await page.close();
    }
    console.log('Source-order structural reader/search/coverage passed at 2560/1440/320.');
  } finally {await browser.close();}
})().catch(error => {console.error(error); process.exitCode = 1;});
