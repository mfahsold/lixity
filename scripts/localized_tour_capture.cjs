// Record only the checked-in, read-only demos. The film shows the real controls and text.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {performance} = require('node:perf_hooks');
const {launchHeadlessShell} = require('./browser_tools.cjs');
const {anchoredFrames, digest, shotAnchor} = require('./product_tour_capture.cjs');

const docs = path.resolve(__dirname, '../docs');
const timing = require('../docs/videos/product-tour-localized-timing.json');
const origin = 'https://lixity-capture.test';

async function record({language, reportPath, destination, checkOnly = false}) {
  const browser = await launchHeadlessShell();
  const recordingDir = path.dirname(destination);
  fs.mkdirSync(recordingDir, {recursive: true});
  const viewport = {width: 1440, height: 900};
  const temporary = checkOnly ? null : fs.mkdtempSync(path.join(recordingDir, '.take-'));
  try {
    const context = await browser.newContext({viewport, locale: language, colorScheme: 'dark',
      reducedMotion: 'reduce', ...(temporary && {recordVideo: {dir: temporary, size: viewport}})});
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin || route.request().method() !== 'GET') return route.abort();
      const file = path.resolve(docs, url.pathname.slice(1));
      if (!file.startsWith(docs + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
        return route.fulfill({status: 404});
      }
      return route.fulfill({path: file});
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.addInitScript(() => document.addEventListener('DOMContentLoaded', () => {
      const cursor = document.createElement('div');
      cursor.style.cssText = 'position:fixed;inset:auto;width:22px;height:22px;margin:-11px 0 0 -11px;' +
        'pointer-events:none;border:2px solid #6fa7fa;border-radius:50%;background:#448aff55;' +
        'box-shadow:0 0 0 3px #448aff33;z-index:2147483647;visibility:hidden';
      document.body.appendChild(cursor);
      window.addEventListener('mousemove', event => {
        cursor.style.visibility = 'visible';
        cursor.style.left = `${event.clientX}px`;
        cursor.style.top = `${event.clientY}px`;
      }, {passive: true});
      window.addEventListener('mousedown', () => { cursor.style.transform = 'scale(.72)'; }, {passive: true});
      window.addEventListener('mouseup', () => { cursor.style.transform = 'scale(1)'; }, {passive: true});
    }));
    await page.goto(`${origin}/${reportPath}`);
    await page.evaluate(() => document.fonts.ready);
    assert.equal(await page.locator('html').getAttribute('lang'), language);
    assert.equal(await page.locator('body').getAttribute('data-read-only'), 'true');
    assert.equal(await page.locator('#manuscript-analysis-toggle').getAttribute('aria-pressed'), 'true');
    assert.equal(await page.locator('#style-layer').inputValue(), 'asl');
    const title = await page.locator('h1').innerText();
    const marker = page.locator('#ch-2 .reader-comparison-value:visible').first();
    await marker.waitFor();
    await marker.scrollIntoViewIfNeeded();
    const paragraph = await marker.locator('..').getAttribute('id');
    assert.ok(paragraph);
    const renderedDossier = page.locator('.research-dossier-body-rendered:visible').first();
    const dossierEvidence = page.locator('.research-folder-citations:visible').first();
    const click = async target => {
      await target.scrollIntoViewIfNeeded();
      const box = await target.boundingBox();
      assert.ok(box?.width && box.height, 'The tour control must be visible');
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, {steps: 12});
      if (!checkOnly) await page.waitForTimeout(380);
      await target.click();
    };
    if (!checkOnly) await shotAnchor(page);
    const started = performance.now();
    async function at(id) {
      if (checkOnly) return;
      const cue = timing.scenes.find(scene => scene.id === `localized_${id}`);
      assert.ok(cue);
      const delay = started + cue.start * 1000 + 500 - performance.now();
      assert.ok(delay > -500, `${language}: the action before ${id} exceeded its slot`);
      if (delay > 0) await page.waitForTimeout(delay);
    }
    await at('passage');
    await click(marker);
    const evidence = page.locator('#analysis-evidence-card');
    await evidence.locator('.analysis-evidence-scale').waitFor();
    const measurement = (await evidence.locator('blockquote').first().innerText()).trim();
    assert.ok(measurement);
    await at('context');
    await page.keyboard.press('Escape');
    await click(page.locator('#workbench-overview-open'));
    await page.locator('#analysis-measurements-heading').waitFor();
    await click(page.locator('[data-analysis-workflow=compare]'));
    const comparison = page.locator('#manuscript-analysis-panels > :visible').first();
    await comparison.waitFor();
    await at('research');
    await click(page.locator('#tab-view-research'));
    const originLabel = await page.evaluate(() => uiLabel('research_dossier_origin_manual'));
    const manual = page.locator('#research-dossiers-list .research-card').filter({hasText: originLabel}).first();
    await click(manual.locator('[data-research-detail=dossier]'));
    await renderedDossier.waitFor();
    const dossier = await manual.locator('.research-card-title').first().innerText();
    assert.ok(dossier);
    const evidenceId = await dossierEvidence.getAttribute('id');
    assert.ok(evidenceId, 'The localized dossier has a retained-evidence section');
    if (!checkOnly) await page.waitForTimeout(3300);
    await click(manual.locator(`[data-section-link="${evidenceId}"]`));
    const quotation = await dossierEvidence.locator('.research-passage-quote').first().innerText();
    const missingQuote = await page.evaluate(() => uiLabel('research_no_quote'));
    assert.ok(quotation.trim() && quotation.trim() !== missingQuote, 'The tour needs a displayed source quotation');
    await at('return');
    await click(page.locator('#tab-view-analysis'));
    const back = page.locator('#workbench-overview-back');
    if (await back.isVisible()) await click(back);
    await marker.scrollIntoViewIfNeeded();
    assert.equal(await marker.locator('..').getAttribute('id'), paragraph);
    await click(marker);
    await evidence.locator('.analysis-evidence-scale').waitFor();
    assert.equal((await evidence.locator('blockquote').first().innerText()).trim(), measurement);
    assert.deepEqual(errors, [], `${language}: the filmed journey has browser errors`);
    if (checkOnly) return {title, dossier, measurement};
    const end = timing.scenes.at(-1).start;
    const remaining = end * 1000 + 1800 - (performance.now() - started);
    assert.ok(remaining > 0, 'The return shot must leave a legible hold');
    await page.waitForTimeout(remaining);
    const video = page.video();
    await context.close();
    const take = await video.path();
    const [frame] = anchoredFrames(take, [{id: language, frames: end * timing.fps}]);
    fs.renameSync(take, destination);
    return {language, reportPath, title, dossier, measurement, frame, viewport,
      digests: {report: digest(fs.readFileSync(path.join(docs, reportPath))), video: digest(fs.readFileSync(destination))}};
  } finally {
    await browser.close();
    if (temporary) fs.rmSync(temporary, {recursive: true, force: true});
  }
}

const [language, reportPath, destination, check] = process.argv.slice(2);
record({language, reportPath, destination, checkOnly: check === '--check'}).then(
  result => process.stdout.write(JSON.stringify(result) + '\n'), error => {
    console.error(error);
    process.exitCode = 1;
  });
