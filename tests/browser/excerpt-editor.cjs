// Excerpt from the editor toolbar: paragraph resolution, dirty banner and preview.
const assert = require('node:assert/strict');
const {startEditorProject} = require('./support/editor-project.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');

async function waitForRequests(requests, count) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    if (requests.length >= count) return requests[count - 1];
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw new Error('Timed out waiting for an excerpt request');
}

(async () => {
  const manuscript = '# A synthetic chapter\n\nA quiet morning beside the river.\n\nAnother paragraph waits here.\n';
  const project = await startEditorProject(manuscript, {prefix: 'lixity-excerpt-editor-'});
  const browser = await launchChromium();
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 900}});
    page.setDefaultTimeout(15000);
    const requests = [];
    page.on('request', request => {
      if (request.method() === 'POST' && request.url().endsWith('/api/excerpt')) {
        requests.push(request.postDataJSON());
      }
    });
    await page.goto(project.base);
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').waitFor();

    const excerptButton = page.locator('[data-excerpt-editor]');
    await excerptButton.waitFor({state: 'visible'});
    await page.locator('.cm-line', {hasText: 'quiet morning'}).click();
    await excerptButton.click();

    const dialog = page.locator('#excerpt-dialog');
    await dialog.waitFor({state: 'visible'});
    const first = await waitForRequests(requests, 1);
    assert.equal(first.selection.kind, 'paragraph');
    assert.equal(first.selection.paragraph, 1);
    await page.waitForFunction(() => {
      const preview = document.querySelector('[data-excerpt-text]');
      return preview && preview.textContent.trim().length > 0;
    });

    const context = dialog.locator('[data-excerpt-context]');
    const preview = dialog.locator('[data-excerpt-text]');
    const short = JSON.parse(await preview.textContent());
    assert.equal(short.context.after, '');
    for (const count of [1, 0]) {
      await context.fill(String(count));
      await dialog.locator('[data-excerpt-download]:enabled').waitFor();
      const result = JSON.parse(await preview.textContent());
      assert.equal(result.text, short.text);
      assert.equal(result.source.sha256, short.source.sha256);
      assert.equal(result.context.after, count ? 'Another paragraph waits here.' : '');
    }
    assert.equal(await page.evaluate(() => window.LixityManuscriptEditor.isDirty()), false);

    await page.locator('#excerpt-dialog button', {hasText: 'Close'}).first().click();
    await page.locator('.cm-line', {hasText: 'quiet morning'}).click();
    await page.keyboard.type(' changed');
    assert.equal(await page.evaluate(() => window.LixityManuscriptEditor.isDirty()), true);

    await excerptButton.click();
    await dialog.waitFor({state: 'visible'});
    const banner = page.locator('.excerpt-dirty');
    assert.equal(await banner.isVisible(), true, 'Unsaved editor changes are disclosed before the excerpt');
    const next = requests.length + 1;
    await banner.locator('button').nth(1).click();
    const second = await waitForRequests(requests, next);
    assert.equal(second.selection.kind, 'paragraph');
    assert.equal(second.selection.paragraph, 1);
    await page.locator('#excerpt-dialog button', {hasText: 'Close'}).first().click();
  } finally {
    await browser.close();
    await project.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
