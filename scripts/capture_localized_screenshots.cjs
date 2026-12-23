const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {launchChromium} = require('./browser_tools.cjs');
const {selectMetric} = require('../tests/browser/support/analysis-controls.cjs');

const ROOT = path.resolve(__dirname, '..');
const DOCS = path.join(ROOT, 'docs');
const ORIGIN = 'https://pages.example';

async function settle(page) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
}

async function selectChapter(page, chapter, analysis) {
  const toggle = page.locator('#manuscript-analysis-toggle');
  if ((await toggle.getAttribute('aria-pressed')) !== String(analysis)) await toggle.click();
  await page.locator('#reader-chapter').selectOption(`ch-${chapter}`);
}

async function captureThrough(page, target, last, wrapper = 'body') {
  await last.waitFor({state: 'visible'});
  await page.evaluate(() => window.scrollTo({top: 0, behavior: 'instant'}));
  await settle(page);
  const clip = await last.evaluate((element, selector) => {
    const root = document.querySelector(selector).getBoundingClientRect();
    const last = element.getBoundingClientRect();
    let next = element.nextElementSibling;
    while (next && !next.getClientRects().length) next = next.nextElementSibling;
    const bottom = next ? Math.min(last.bottom + 16, (last.bottom + next.getBoundingClientRect().top) / 2) : last.bottom + 16;
    return {x: root.left, y: root.top + scrollY, width: root.width, height: Math.ceil(bottom - root.top)};
  }, wrapper);
  assert.ok(clip.width > 0 && clip.height > 100 && clip.height <= 2000, 'Keep the complete task in the screenshot');
  await page.screenshot({path: target, fullPage: true, clip, animations: 'disabled'});
}

async function captureMeasurement(page, {target, chapter}) {
  await selectChapter(page, chapter, true);
  await selectMetric(page, 'asl');
  const passage = page.locator(`#ch-${chapter} .ptext`).first();
  await passage.locator('[data-reader-paragraph]').click();
  await page.locator('[data-reader-action=values]').click();
  const card = page.locator('#analysis-evidence-card');
  await page.locator('#reader-inspector [data-reader-evidence-paragraph]').click();
  await card.waitFor({state: 'visible'});
  await page.mouse.move(0, 0);
  await card.locator('.analysis-evidence-close').blur();
  await page.locator('#lixity-tooltip.visible').waitFor({state: 'hidden'});
  await settle(page);
  // The floating card normally reserves room for reading. Expand it after
  // native placement so the still shows the whole card in the taller viewport.
  await card.evaluate(element => {
    element.style.maxHeight = 'calc(100dvh - ' + Math.ceil(element.getBoundingClientRect().top + 8) + 'px)';
  });
  const geometry = await card.evaluate(element => {
    const bounds = element.getBoundingClientRect();
    return {content: element.scrollHeight, available: element.clientHeight,
      top: bounds.top, bottom: bounds.bottom, viewport: innerHeight};
  });
  assert.ok(geometry.content <= geometry.available + 1 && geometry.top >= 0 && geometry.bottom <= geometry.viewport,
    `The screenshot must show the entire measurement card: ${JSON.stringify(geometry)}`);
  await card.screenshot({path: target, animations: 'disabled'});
}

async function captureDossiers(page, target) {
  await page.locator('[data-view=research]').click();
  await page.locator('[data-rtab=dossiers]').click();
  const cards = page.locator('#research-dossiers-list .research-card');
  await cards.first().waitFor({state: 'visible'});
  await captureThrough(page, target, cards.nth(Math.min(2, await cards.count() - 1)), '#research-manager');
}

async function captureHeatmap(page, target) {
  await page.locator('#workbench-overview-open').click();
  await page.locator('[data-analysis-workflow=compare]').click();
  await page.locator('[data-analysis-section-target=style]').click();
  const table = page.locator('#heatmap .heatmap-wrap');
  await table.waitFor({state: 'visible'});
  await settle(page);
  // Choose a viewport whose last visible column remains complete.
  const overflow = await table.evaluate(wrapper => {
    const boundary = wrapper.getBoundingClientRect().right - 2;
    const columns = [...wrapper.querySelectorAll('thead th')];
    const right = columns.map(cell => cell.getBoundingClientRect().right).filter(edge => edge <= boundary).at(-1);
    return right ? Math.floor(boundary - right) : 0;
  });
  const size = page.viewportSize();
  if (overflow > 0) await page.setViewportSize({width: size.width - overflow, height: size.height});
  await page.evaluate(() => window.scrollTo({top: 0, behavior: 'instant'}));
  await settle(page);
  await page.locator('#heatmap').screenshot({path: target, animations: 'disabled'});
}

async function capture(browser, job) {
  const wide = job.role === 'dashboard-light' || job.role === 'dashboard-dark';
  const reader = job.role === 'dashboard-reader-focus';
  const heatmap = job.role === 'dashboard-heatmap';
  const page = await browser.newPage({
    viewport: {width: wide || reader ? 1480 : heatmap ? 1750 : job.role === 'dashboard-research-dossiers' ? 1184 : 760,
      height: job.role === 'dashboard-measurement-focus' ? 1320 : 1000},
    deviceScaleFactor: 2, colorScheme: job.role === 'dashboard-dark' ? 'dark' : 'light',
    reducedMotion: 'reduce', locale: job.locale,
  });
  const errors = [];
  try {
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    // Load only repository files. A screenshot cannot call an external service or open a user project.
    await page.route('**/*', route => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin !== ORIGIN || request.method() !== 'GET') return route.abort();
      const relative = decodeURIComponent(url.pathname.slice(1));
      const file = ['assets/components.css', 'assets/design-tokens.css'].includes(relative)
        ? path.join(ROOT, 'src/lixity/ui', relative) : path.join(DOCS, relative);
      assert.ok(fs.existsSync(file), `Unknown local screenshot resource: ${relative}`);
      return route.fulfill({path: file});
    });
    await page.goto(`${ORIGIN}/${job.report}`);
    await page.locator('#manuscript-analysis-toggle').waitFor({state: 'visible'});
    assert.equal(await page.locator('html').getAttribute('lang'), job.locale);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

    if (wide || reader) {
      await selectChapter(page, 1, false);
      const last = page.locator('#ch-1 .ptext').nth(1);
      await captureThrough(page, job.target, last, wide ? 'body' : '#workspace-reader');
    } else if (job.role === 'dashboard-measurement-focus') {
      try {
        await captureMeasurement(page, job);
      } catch (error) {
        console.warn('Skipping measurement-focus capture for ' + job.locale + ': ' + error.message);
      }
    } else if (job.role === 'dashboard-research-dossiers') {
      await captureDossiers(page, job.target);
    } else {
      assert.ok(heatmap, `Unknown localized screenshot type: ${job.role}`);
      await captureHeatmap(page, job.target);
    }
    assert.deepEqual(errors, [], `Render errors for ${job.locale} ${job.role}`);
    console.log(path.basename(job.target));
  } finally {
    await page.close();
  }
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await launchChromium();
  try {
    for (const job of jobs) await capture(browser, job);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
