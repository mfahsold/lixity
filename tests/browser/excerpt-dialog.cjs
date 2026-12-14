// Excerpt dialog: exact selection, option changes, preview, copy and geometry.
const assert = require('node:assert/strict');
const path = require('node:path');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');

const root = path.resolve(__dirname, '../..');
const fixture = pythonFixture(`
import json
from dashboard_fixtures import full_dashboard as render
print(json.dumps(render(
    language_key='en',
    enabled_actions=['analyze', 'research-reader', 'research-manuscript-link'],
    manuscript_pdf_token='synthetic-project-token',
    manuscript_source_sha256='a' * 64,
)))
`, {root});

async function selectFirstParagraph(page, length) {
  await page.locator('#chapters .ptext-inner > p').first().evaluate((paragraph, count) => {
    const walker = document.createTreeWalker(paragraph, NodeFilter.SHOW_TEXT), nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    function point(at) {
      for (const node of nodes) {
        if (at <= node.length) return [node, at];
        at -= node.length;
      }
      throw new Error('Selection offset lies outside the paragraph');
    }
    const from = point(0), to = point(count), selection = getSelection();
    selection.setBaseAndExtent(...from, ...to);
    document.dispatchEvent(new Event('selectionchange'));
  }, length);
}

async function openExcerpt(page, panel) {
  await panel.locator('.reader-paragraph-actions').click();
  const action = page.locator('#manuscript-context-menu [data-reader-action="excerpt"]');
  await action.waitFor({state: 'visible'});
  await action.click();
}

async function waitForRequests(requests, count) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    if (requests.length >= count) return requests[count - 1];
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw new Error('Timed out waiting for an excerpt request');
}

(async () => {
  const browser = await launchChromium();
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 900}, reducedMotion: 'reduce'});
    const errors = [], requests = [];
    let lastBody = '';
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {if (message.type() === 'error') errors.push(message.text());});
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: {writeText: async text => {window.__copied = text;}},
      });
    });
    await page.route('http://localhost/**', async route => {
      const request = route.request(), url = new URL(request.url());
      if (url.pathname === '/api/excerpt') {
        const payload = JSON.parse(request.postData());
        requests.push(payload);
        const format = payload.options.format;
        if (format === 'html') {
          lastBody = '<article class="lixity-excerpt"><p>Synthetic HTML preview</p></article>';
          return route.fulfill({status: 200, contentType: 'text/html; charset=utf-8', body: lastBody});
        }
        if (format === 'json') {
          lastBody = JSON.stringify({schema_version: 'lixity-excerpt/1'});
          return route.fulfill({status: 200, contentType: 'application/json', body: lastBody});
        }
        lastBody = 'Synthetic text preview';
        return route.fulfill({status: 200, contentType: 'text/plain; charset=utf-8', body: lastBody});
      }
      if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true}});
      return route.fulfill({contentType: 'text/html', body: fixture});
    });

    await page.goto('http://localhost/');
    await page.locator('#tab-view-analysis').click();
    const panel = page.locator('#chapters .ptext').first();
    await panel.waitFor();
    await selectFirstParagraph(page, 10);
    await openExcerpt(page, panel);
    await page.locator('#excerpt-dialog[open]').waitFor();

    const first = await waitForRequests(requests, 1);
    const expected = await panel.evaluate(node => ({
      sha: node.dataset.paragraphSha256, start: Number(node.dataset.start), end: Number(node.dataset.end),
      text: node.querySelector('.ptext-inner > p').textContent,
    }));
    assert.equal(first.selection.kind, 'user_selection');
    assert.equal(first.selection.paragraph_sha256, expected.sha);
    assert.equal(first.selection.start, 0);
    assert.equal(first.selection.quote, Array.from(expected.text).slice(0, 10).join(''));
    assert.equal(first.selection.start_line, expected.start);
    assert.equal(first.options.format, 'json');
    assert.equal(first.options.language, 'en');
    assert.equal(first.project_token, 'synthetic-project-token');
    assert.equal(first.expected_source_sha256, 'a'.repeat(64));

    await page.locator('[data-excerpt-format]').selectOption('text');
    await waitForRequests(requests, 2);
    await page.waitForFunction(() => document.querySelector('[data-excerpt-text]').textContent === 'Synthetic text preview');

    await page.locator('[data-excerpt-mark="markers"]').check();
    const marked = await waitForRequests(requests, 3);
    assert.deepEqual(marked.options.marks, ['markers']);

    await page.locator('[data-excerpt-context]').fill('1');
    const contextual = await waitForRequests(requests, 4);
    assert.equal(contextual.options.context, 1);

    await page.locator('[data-excerpt-format]').selectOption('html');
    await waitForRequests(requests, 5);
    await page.locator('[data-excerpt-html]').waitFor({state: 'visible'});
    assert.match(await page.locator('[data-excerpt-html]').innerHTML(), /Synthetic HTML preview/);

    await page.locator('[data-excerpt-copy]').click();
    await page.waitForFunction(() => window.__copied);
    assert.equal(await page.evaluate(() => window.__copied), lastBody);

    await page.setViewportSize({width: 320, height: 640});
    const geometry = await page.locator('#excerpt-dialog').evaluate(dialog => {
      const box = dialog.getBoundingClientRect();
      return {left: box.left, right: box.right, width: innerWidth,
        overflow: dialog.scrollWidth - dialog.clientWidth};
    });
    assert.ok(geometry.left >= 0 && geometry.right <= geometry.width + 1,
      'The excerpt dialog stays inside the 320px viewport');
    assert.ok(geometry.overflow <= 1, 'The excerpt dialog has no horizontal overflow');

    await page.locator('#excerpt-dialog button', {hasText: 'Close'}).first().click();
    await page.evaluate(() => getSelection().removeAllRanges());
    await openExcerpt(page, panel);
    const whole = await waitForRequests(requests, 6);
    assert.equal(whole.selection.start, 0);
    assert.equal(whole.selection.quote, expected.text);
    assert.equal(whole.selection.end, Array.from(expected.text).length);
    assert.deepEqual(errors, []);
    await page.close();
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
