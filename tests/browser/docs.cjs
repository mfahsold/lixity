const {checkRevisionPreview, checkLedgerClue} = require('./support/revision-preview.cjs');
const {openAnalysisSettings, selectMetric, setAnalysisOption} = require('./support/analysis-controls.cjs');
const {launchChromium, playwrightModule, fullMatrix} = require('../../scripts/browser_tools.cjs');
// Validate the public static site without contacting production or loading private data.
const fs = require('node:fs');
const path = require('node:path');
const {expect} = require(path.join(playwrightModule, 'test'));
const os = require('node:os');
const http = require('node:http');
const assert = require('node:assert/strict');
const {publicDemoReports, stagePages} = require('./support/staged-pages.cjs');
const tourTiming = require('../../docs/videos/product-tour-timing.json');
const localizedTourTiming = require('../../docs/videos/product-tour-localized-timing.json');
const englishWorkspace = require('../../src/lixity/locales/en.json');
const englishAnalysis = require('../../src/lixity/locales/analysis/en.json');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-public-docs-'));
const captureScreenshots = process.env.LIXITY_BROWSER_CAPTURE === '1';
const staticAssetCache = new Map();
const UNCACHED_EXTENSIONS = new Set(['.mp4', '.webm', '.wav', '.m4a']);
function readCachedAsset(file) {
  const ext = path.extname(file);
  if (UNCACHED_EXTENSIONS.has(ext)) return fs.readFileSync(file);
  let bytes = staticAssetCache.get(file);
  if (!bytes) {
    bytes = fs.readFileSync(file);
    staticAssetCache.set(file, bytes);
  }
  return bytes;
}
async function maybeScreenshot(target, options) {
  if (captureScreenshots) await target.screenshot(options);
}
const canonicalBase = 'https://lixity.de/';
const root = stagePages({baseUrl: canonicalBase});
const demoReports = publicDemoReports();
const demoReportRoutes = new Set(Object.values(demoReports));
function htmlRoutes(directory, prefix = '') {
  return fs.readdirSync(directory, {withFileTypes: true}).flatMap(entry => {
    const relative = prefix + entry.name;
    return entry.isDirectory() ? htmlRoutes(path.join(directory, entry.name), relative + '/')
      : entry.name.endsWith('.html') ? [relative === 'index.html' ? '' : relative] : [];
  });
}
const routes = htmlRoutes(root).filter(route => {
  if (['demo/research.html', 'de/index.html'].includes(route)) return false;
  return !route.startsWith('blog/') || !fs.readFileSync(path.join(root, route), 'utf8').includes('http-equiv="refresh"');
}).sort();
const homeRoutes = new Set(['', ...['de', 'fr', 'es', 'it', 'pt', 'nl'].map(lang => `index-${lang}.html`)]);
const publicationRoutes = new Set(['demo/reader/index.html', 'demo/companion/index.html']);
const publicationAnalysisRoutes = new Set(['demo/reader/analysis.html']);
const deDemoPublicationRoutes = new Set(['demo/de/reader/index.html', 'demo/de/companion/index.html']);
const deDemoAnalysisRoutes = new Set(['demo/de/reader/analysis.html']);
const metricReferenceRoutes = new Set(['de', 'en', 'es', 'fr', 'it', 'nl', 'pt']
  .map(locale => `guides/metrics/${locale}.html`));
for (const route of publicationRoutes) assert.ok(routes.includes(route), `Missing curated public example: ${route}`);
for (const route of publicationAnalysisRoutes) assert.ok(routes.includes(route), `Missing curated analysis: ${route}`);
for (const route of metricReferenceRoutes) assert.ok(routes.includes(route), `Missing metric reference: ${route}`);
// Every content page gets all widths. Shared surface types cover theme/JS variants.
const fullMatrixRoutes = new Set([...homeRoutes, 'guides/first-look.html', 'guides/first-look-de.html', 'guides/interpretation.html', 'guides/research-pdf.html', 'demo/report.html',
  'sandbox/index.html', 'guides/installation-de.html', 'examples/effi-briest.html', 'blog/index.html', 'blog/start-a-manuscript.html', 'blog/manuscript-to-reader.html', 'blog/manuscript-reading-workbench.html', ...publicationRoutes, ...publicationAnalysisRoutes,
  ...metricReferenceRoutes]);
const returnJourneyRoutes = new Set(['', 'guides/first-look.html', 'blog/index.html',
  'blog/start-a-manuscript.html', 'examples/effi-briest.html', ...publicationRoutes, ...publicationAnalysisRoutes]);
let origin;
const demoTitle = 'The Crate at Warehouse 4';
const demoQuote = 'Someone had tried the eastern gate of Warehouse 4.';
const demoSecondQuote = 'Fresh scratches crossed the lock';
const germanHeadline = require('../../docs/locales/de.json').headline;

function manuscriptReviewItem(page, quote = demoQuote) {
  return page.locator('#research-manuscript-review .manuscript-link-review-item')
    .filter({has: page.getByText(quote, {exact: true})});
}

async function openResearchVersions(page) {
  const versions = page.locator('#research-revision-versions');
  await expect(versions).toBeVisible();
  if (!await versions.evaluate(details => details.open)) await versions.locator(':scope > summary').click();
}

async function withoutRequests(page, description, exercise, allowedStaticUrls = new Set()) {
  const requests = [];
  const record = request => {
    if (request.method() !== 'GET' || !allowedStaticUrls.has(request.url()))
      requests.push({url: request.url(), method: request.method()});
  };
  page.on('request', record);
  try {
    await exercise();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    assert.deepEqual(requests, [], description);
  } finally {
    page.off('request', record);
  }
}

async function ensureImageDecoded(image) {
  // Lazy requests can start or be replaced after a redraw. A permanent load or
  // decode failure still fails with enough state to identify the affected asset.
  await image.evaluate(node => { node.loading = 'eager'; });
  try {
    await expect.poll(() => image.evaluate(async node => {
      if (!node.isConnected || !node.complete || !node.naturalWidth) return false;
      try { await node.decode(); }
      catch (error) { if (error.name === 'EncodingError') return false; throw error; }
      return node.isConnected && node.naturalWidth > 0;
    }), {message: 'The image is loaded and decoded', timeout: 10000}).toBe(true);
  } catch (error) {
    const details = await image.evaluate(node => ({src: node.src, currentSrc: node.currentSrc,
      complete: node.complete, naturalWidth: node.naturalWidth, connected: node.isConnected})).catch(() => null);
    throw new Error('Image did not decode: ' + JSON.stringify(details), {cause: error});
  }
}

async function checkEditingGallery(page) {
  const viewer = page.locator('#photo .viewer img');
  for (const id of ['mobile', 'compare']) {
    const link = page.locator('.thumbnail[data-id="' + id + '"]');
    const source = await link.evaluate(node => node.href);
    if (id === 'mobile') await link.click();
    else await page.keyboard.press('ArrowRight');
    await expect(viewer).toBeVisible();
    await expect(viewer).toHaveAttribute('src', source);
    await expect(viewer).toHaveAttribute('alt', await link.locator('img').getAttribute('alt'));
    await ensureImageDecoded(viewer);
    const dimensions = await link.locator('img').evaluate(node => [Number(node.getAttribute('width')),
      Number(node.getAttribute('height'))]);
    assert.deepEqual(await viewer.evaluate(node => [node.naturalWidth, node.naturalHeight]), dimensions);
    assert.ok(await viewer.evaluate(node => {
      const box = node.getBoundingClientRect();
      const panel = node.parentElement.getBoundingClientRect();
      return box.left >= panel.left - 1 && box.right <= panel.right + 1 &&
        box.top >= panel.top - 1 && box.bottom <= panel.bottom + 1 &&
        Math.abs(box.height - box.width * node.naturalHeight / node.naturalWidth) < 1;
    }), source + ' fits the open viewer without cropping or stretching');
  }
  await page.keyboard.press('Escape');
  await expect(viewer).toBeHidden();
  await page.evaluate(() => window.scrollTo({top: 0, behavior: 'instant'}));
}

async function checkHomepageTourPlayback(page, portrait) {
  await page.emulateMedia({reducedMotion: 'reduce'});
  try {
    await page.goto(origin + '/lixity/#product-tour-preview');
    const video = page.locator('#product-tour');
    const toggle = page.locator('.tour-toggle');
    await expect(toggle).toBeVisible();
    assert.equal(await video.evaluate(clip => clip.paused), true, 'Reduced motion keeps the tour paused initially');
    await toggle.focus();
    await page.keyboard.press('Enter');
    await expect.poll(() => video.evaluate(clip => clip.currentTime)).toBeGreaterThan(0);
    const played = await video.evaluate(clip => ({
      file: new URL(clip.currentSrc).pathname.split('/').pop(),
      width: clip.videoWidth, height: clip.videoHeight,
      aspect: clip.clientWidth / clip.clientHeight,
    }));
    assert.match(played.file, portrait ? /^product-tour-portrait\.mp4$/ : /^product-tour\.(mp4|webm)$/);
    assert.deepEqual([played.width, played.height], portrait ? [1080, 1920] : [1440, 900]);
    assert.ok(Math.abs(played.aspect - played.width / played.height) < .01, 'The video fills its player at its own aspect ratio');
    const firstCue = await page.locator('#tour-transcript li').first().textContent();
    await expect(page.locator('.tour-caption')).toBeVisible();
    await expect(page.locator('.tour-caption span')).toHaveText(firstCue);
    if (portrait) {
      await expect(page.locator('.tour-caption')).toHaveCSS('position', 'static');
    }
    await page.keyboard.press('Enter');
    await expect.poll(() => video.evaluate(clip => clip.paused)).toBe(true);
    if (!portrait) {
      const landscapeSources = url => /\/videos\/product-tour\.(mp4|webm)$/.test(url.pathname);
      await page.route(landscapeSources, route => route.fulfill({contentType: 'application/octet-stream', body: ''}));
      try {
        await page.reload();
        await toggle.focus();
        await page.keyboard.press('Enter');
        const fallback = page.locator('.tour-error');
        await expect(fallback).toBeVisible();
        await expect(fallback.locator('a')).toHaveAttribute('href', 'demo/report.html');
      } finally {
        await page.unroute(landscapeSources);
      }
    }
  } finally {
    await page.emulateMedia({reducedMotion: null});
  }
}

async function checkLazyPreviewStability(page) {
  let release;
  const held = new Promise(resolve => { release = resolve; });
  const imagePath = '**/screenshots/dashboard-dossier-image.webp';
  const holdImage = async route => { await held; await route.fallback(); };
  await page.route(imagePath, holdImage);
  try {
    await page.goto(origin + '/lixity/guides/research-pdf.html', {waitUntil: 'domcontentloaded'});
    const image = page.locator('img[src="../screenshots/dashboard-dossier-image.webp"]');
    await image.scrollIntoViewIfNeeded();
    const before = await image.boundingBox();
    assert.ok(before.height > 100, 'A lazy screenshot reserves its bounded preview before its bytes arrive');
    const followingTop = () => page.locator('#search').evaluate(node => node.getBoundingClientRect().top + scrollY);
    const beforeTop = await followingTop();
    release();
    await ensureImageDecoded(image);
    assert.ok(Math.abs(await followingTop() - beforeTop) <= 1,
      'Loading screenshot bytes must not move the following content');
  } finally {
    release();
    await page.unroute(imagePath, holdImage);
  }
}

async function showOverview(page) {
  const open = page.locator('#workbench-overview-open');
  if (await open.isVisible()) await open.click();
  await expect(page.locator('#workbench-overview-back')).toBeVisible();
  await expect(page.locator('[data-analysis-workflow=compare]')).toBeVisible();
  await page.locator('[data-analysis-workflow=compare]').click();
  await page.locator('[data-analysis-section-target=style]').click();
}

async function openValues(page, passage) {
  const analysis = page.locator('#manuscript-analysis-toggle');
  const priorAnalysis = await analysis.getAttribute('aria-pressed');
  const actions = passage.locator('.reader-paragraph-actions');
  // A preceding chapter or strip jump can still be moving the viewport.
  // Finish positioning the target before opening its transient menu.
  await actions.scrollIntoViewIfNeeded();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await actions.press('Enter');
  await page.locator('#manuscript-context-menu [data-reader-action=values]').press('Enter');
  await expect(page.locator('#reader-inspector')).toBeVisible();
  await expect(analysis).toHaveAttribute('aria-pressed', priorAnalysis);
}

async function returnToTop(page, route) {
  const backTop = page.locator('a.site-back-top[href="#top"]');
  await backTop.focus();
  await expect(backTop).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#top$/);
  await expect(page.locator('body#top')).toBeFocused();
  await expect.poll(() => page.evaluate(() => scrollY), {
    message: `${route || 'home'} returns to the document top after keyboard activation`,
  }).toBeLessThan(2);
}

async function checkSiteNavigation(page, route) {
  const homePage = homeRoutes.has(route);
  const language = await page.locator('html').getAttribute('lang');
  const home = homePage ? route || './' : language === 'en' ? '../' : '../index-' + language + '.html';
  const section = homePage ? '' : home;
  const prefix = homePage ? '' : '../';
  const header = page.locator('.site-header');
  await expect(header.locator('.brand')).toHaveAttribute('href', home);
  const navigation = header.locator('nav.site-nav');
  await expect(navigation).toBeVisible();
  const links = navigation.getByRole('link');
  const firstLesson = {en: 'guides/first-look.html#receipt', de: 'guides/first-look-de.html#quittung'};
  const demoLink = homePage ? (firstLesson[language] || '#scene') : prefix + demoReports[language];
  assert.deepEqual(await links.evaluateAll(nodes => nodes.map(node => node.getAttribute('href'))), [
    demoLink,
    `${section}#installation`,
    `${prefix}blog/index.html`,
    `${section}#guides`,
  ]);
  await expect(navigation.locator('#nav-demo')).toHaveAttribute('hreflang', language);
  await expect(navigation.locator('a[aria-current="page"]')).toHaveCount(route === 'blog/index.html' ? 1 : 0);
  assert.deepEqual(await links.evaluateAll(nodes => nodes.filter(node => {
    const box = node.getBoundingClientRect();
    return box.left < -1 || box.right > innerWidth + 1 || box.bottom + scrollY > innerHeight + 1 ||
      node.scrollWidth > node.clientWidth + 1;
  }).map(node => node.textContent)), [], `${route || 'home'} keeps navigation visible at the top without clipping`);
}

async function checkReturnNavigation(page, route, exercise) {
  if (demoReportRoutes.has(route)) {
    await expect(page.locator('body.lixity-workspace')).toHaveCount(1);
    await expect(page.locator('.site-return, .site-breadcrumbs, .site-back-top')).toHaveCount(0);
    return;
  }
  if (publicationAnalysisRoutes.has(route) || deDemoAnalysisRoutes.has(route)) {
    const isDe = deDemoAnalysisRoutes.has(route);
    await expect(page.getByRole('navigation', {name: isDe ? 'Beispielansichten' : 'Example views'})).toBeVisible();
    const back = page.getByRole('link', {name: isDe ? 'Zurück zur Lesekopie' : 'Back to reading copy'});
    await expect(back).toBeVisible();
    await expect(back).toHaveAttribute('href', 'index.html');
    if (exercise) {
      await back.click();
      await expect(page).toHaveURL(origin + (isDe ? '/lixity/demo/de/reader/index.html' : '/lixity/demo/reader/index.html'));
      await page.goBack();
    }
    return;
  }
  const top = page.locator('body#top.site-page');
  await expect(top).toHaveAttribute('tabindex', '-1');
  const navigation = page.locator('nav.site-nav, nav.site-return');
  await expect(navigation).toBeVisible();
  const breadcrumbs = page.locator('.site-breadcrumbs');
  if (homeRoutes.has(route)) {
    await expect(page.locator('.site-header .brand')).toHaveAttribute('aria-current', 'page');
    await checkSiteNavigation(page, route);
  } else if (publicationRoutes.has(route) || deDemoPublicationRoutes.has(route)) {
    const isDe = deDemoPublicationRoutes.has(route);
    await expect(navigation).toHaveAccessibleName(isDe ? 'Beispielansichten' : 'Example views');
    await expect(navigation.locator('a')).toHaveCount(5);
    const mode = route.includes('/reader/') ? 'reader' : 'companion';
    await expect(navigation.locator('a[aria-current="page"]')).toHaveAttribute('href', `../${mode}/`);
    await expect(navigation.getByRole('link', {name: isDe ? 'Arbeitsbereich' : 'Author workspace', exact: true})).toHaveAttribute('href', '../report.html');
    await expect(navigation.getByRole('link', {name: isDe ? 'Rundgang' : 'Short tour', exact: true})).toHaveAttribute('href', isDe ? '../../../guides/first-look-de.html' : '../../guides/first-look.html');
    await expect(breadcrumbs).toHaveCount(0);
  } else {
    if (route.startsWith('examples/')) {
      await expect(navigation.locator('a[href="../"]')).toBeVisible();
      const demo = navigation.getByRole('link', {name: 'Demo', exact: true});
      await expect(demo).toHaveAttribute('href', '../demo/report.html');
      await expect(demo).not.toHaveAttribute('aria-current', /.+/);
    } else {
      await checkSiteNavigation(page, route);
      await expect(page.locator('.guide-nav')).toHaveCount(0);
    }
    await expect(breadcrumbs).toBeVisible();
    await expect(breadcrumbs.locator('[aria-current=page]')).toHaveCount(1);
    const language = await page.locator('html').getAttribute('lang');
    const parent = route.startsWith('guides/') ? (language === 'en' ? '../#guides' : '../index-' + language + '.html#guides')
      : route === 'blog/index.html' ? '../'
        : route.startsWith('blog/') ? 'index.html' : '../';
    await expect(breadcrumbs.locator('a').last()).toHaveAttribute('href', parent);
  }
  const backTop = page.locator('a.site-back-top[href="#top"]');
  await expect(backTop).toBeVisible();
  if (page.viewportSize().width <= 700 && await page.locator('body > main').count()) {
    const contentBottom = await page.locator('body > main').evaluate(node => node.getBoundingClientRect().bottom);
    const returnTop = await backTop.evaluate(node => node.getBoundingClientRect().top);
    assert.ok(returnTop >= contentBottom,
      `${route || 'home'} keeps mobile return navigation after the text instead of covering it`);
  }
  if (!exercise) return;
  const menuBefore = await navigation.boundingBox();
  // The Reading menu intentionally closes on focus leaving it. The public
  // provenance disclosure keeps the persistent native state checked here.
  const disclosure = page.locator('details:visible').filter({has: page.locator('summary:visible')}).first();
  const hasDisclosure = await disclosure.count();
  const initiallyOpen = hasDisclosure ? await disclosure.getAttribute('open') !== null : false;
  if (hasDisclosure) await disclosure.locator('summary').first().click();
  await page.evaluate(() => window.scrollTo({top: document.scrollingElement.scrollHeight, behavior: 'instant'}));
  const maxScroll = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  if (maxScroll > 50) await expect.poll(() => page.evaluate(() => scrollY), {
    message: `${route || 'home'} leaves the document top before returning`,
  }).toBeGreaterThan(50);
  await returnToTop(page, route);
  const menuAfter = await navigation.boundingBox();
  for (const dimension of ['x', 'y', 'width', 'height']) {
    assert.ok(Math.abs(menuBefore[dimension] - menuAfter[dimension]) < 1, `${route} keeps its navigation geometry after returning`);
  }
  if (hasDisclosure) {
    assert.equal(await disclosure.getAttribute('open') !== null, !initiallyOpen,
      `${route} keeps the user's native disclosure state when returning to the top`);
    await disclosure.locator('summary').first().click();
    await returnToTop(page, route);
  }
  // Expanded native controls can move the authored heading below the fold.
  // Check the normal document after restoring the original disclosure state.
  const headingView = await page.locator('h1').evaluate(generated => {
    const heading = generated;
    const box = heading.getBoundingClientRect();
    const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    const shell = heading.closest('.workspace-shell');
    return {visible: box.top >= 0 && box.bottom <= innerHeight && heading.contains(hit),
      top: box.top, bottom: box.bottom, width: innerWidth, height: innerHeight,
      shellScroll: shell && shell.scrollTop, hit: hit && hit.outerHTML.slice(0, 150)};
  });
  assert.equal(headingView.visible, true, `${route} returns to an unobscured heading: ${JSON.stringify(headingView)}`);
}

async function assertDemoReadOnly(page) {
  const writers = 'input[type=file], textarea, [data-research-revise], [data-dossier-add-image], ' +
    '[data-dossier-claim], [data-dossier-decision], [data-use-passage], [data-link-claim-evidence], ' +
    '[data-geo-add], [data-geo-remove], [data-action], [data-manuscript-link-selection], ' +
    '[data-manuscript-link-accept], #research-revision-edit-tab, #research-revision-save, ' +
    '#research-revision-batch-add, #r-dos-create-btn, #r-claim-create-btn, #r-decision-create-btn, ' +
    '#r-ingest-btn, #r-zotero-browse';
  await expect(page.locator(`:is(${writers}):visible:not(:disabled)`)).toHaveCount(0);
  await expect(page.locator('a[href^="zotero:"]')).toHaveCount(0);
  await expect(page.locator('body')).toHaveAttribute('data-read-only', 'true');
  await expect(page.locator('[data-requires-write]:visible, [data-requires-live]:visible')).toHaveCount(0);
  await expect(page.locator('.demo-local-note, [data-demo-local]')).toHaveCount(0);
  await expect(page.locator('[contenteditable=true]:visible')).toHaveCount(0);
}

async function checkPublicationExample(page, route, javaScriptEnabled, width, colorScheme) {
  const reader = route === 'demo/reader/index.html';
  await assertDemoReadOnly(page);
  await expect(page.locator('#research-manager, #manuscript-analysis-panels')).toHaveCount(0);
  await expect(page.locator('.publication-introduction')).toContainText('Keep this context beside the story');
  if (reader) {
    await expect(page.locator('.publication-novel .chapter')).toHaveCount(6);
    await expect(page.locator('.publication-novel')).toContainText(demoQuote);
  } else {
    await expect(page.locator('.publication-novel, #chapters')).toHaveCount(0);
    assert.ok(!(await page.content()).includes('A blank signature is an absence, not a name.'),
      'The chapter-three companion cap removes the late note from every byte');
  }
  if (!javaScriptEnabled) {
    await expect(page.locator('#publication-context noscript')).toBeVisible();
    await expect(page.locator('#publication-entries article')).toHaveCount(0);
    return;
  }
  if (reader) {
    const chapterAudio = page.locator('#publication-audio');
    await chapterAudio.locator(':scope > summary').click();
    const recordings = chapterAudio.locator('select');
    await expect(recordings.locator('option')).toHaveCount(2);
    const audio = chapterAudio.locator('audio');
    for (const chapter of [1, 2]) {
      await recordings.selectOption(String(chapter));
      await expect(audio).toHaveAttribute('src', /^assets\/audio\/[0-9a-f]{64}\.m4a$/);
      await expect(chapterAudio.locator('a[download]')).toHaveAttribute('download', `chapter-${chapter}.m4a`);
      await expect.poll(() => audio.evaluate(track =>
        track.currentSrc === track.src && track.readyState >= HTMLMediaElement.HAVE_METADATA),
      {message: 'Metadata for the selected chapter is loaded', timeout: 15000}).toBe(true);
      expect(await audio.evaluate(track => track.paused)).toBe(true);
      await chapterAudio.locator('.speech-player-controls > button').first().click();
      await expect.poll(() => audio.evaluate(track => track.currentTime)).toBeGreaterThan(0);
      await chapterAudio.locator('.speech-player-controls > button').first().click();
    }
    await chapterAudio.locator(':scope > summary').click();
  }
  await page.locator('#publication-progress-reset').click();
  const entries = page.locator('#publication-entries'), contents = page.locator('#publication-contents');
  await expect(entries.locator('article')).toHaveCount(3);
  await expect(contents).not.toContainText('Light and sound');
  await expect(contents).not.toContainText('The receiving signature');
  const images = await entries.locator('.dossier-image img').all();
  assert.equal(images.length, 2);
  await Promise.all(images.map(ensureImageDecoded));
  assert.ok(await images[0].evaluate(element => element.naturalWidth > 1000));
  // Playwright routing disables HTTP caching. Rerendering already visible
  // images may request their same static bytes again on some Chromium builds;
  // still reject APIs, writes and every resource not already displayed here.
  const displayedImages = new Set(await Promise.all(images.map(image => image.evaluate(element => element.src))));
  await withoutRequests(page, 'Published progress, search and preview never call an API or load hidden assets', async () => {
    await page.locator('#publication-progress').selectOption('3');
    await expect(entries.locator('article')).toHaveCount(3);
    await page.locator('#publication-progress-apply').click();
    await expect(entries.locator('article')).toHaveCount(6);
    await expect(entries.getByRole('heading', {name: 'The watchman’s statement', exact: true})).toBeVisible();
    await expect(entries.locator('video')).toHaveAttribute('src', /^assets\/sources\/[0-9a-f]{64}\.mp4$/);
    await page.locator('#publication-context-search').fill('The receiving signature');
    await expect(entries.locator('article')).toHaveCount(0);
    await page.locator('#publication-context-search').fill('');
    await expect(entries.locator('article')).toHaveCount(6);
    if (reader) {
      await page.locator('#publication-preview-open').click();
      await page.locator('#publication-preview-progress').selectOption('6');
      await page.locator('#publication-preview-form button[type=submit]').click();
      await expect(entries).toContainText('A blank signature is an absence, not a name.');
      await expect(entries.locator('article')).toHaveCount(11);
      await expect(entries).toContainText('The road or the weighbridge?');
      await expect(page.locator('#publication-progress')).toHaveValue('3');
      await page.locator('#publication-preview-close').click();
      await expect(entries).not.toContainText('The receiving signature');
    } else {
      await expect(page.locator('#publication-progress option[value="6"]')).toHaveCount(0);
    }
    await contents.getByRole('link', {name:'Light and sound', exact:true}).click();
    await expect(entries.getByRole('heading', {name:'Light and sound', exact:true})).toBeFocused();
  }, displayedImages);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.locator('#publication-progress-reset').click();
  await page.locator('#publication-context').evaluate(context => context.scrollTo({top:0, behavior:'instant'}));
  await page.evaluate(() => window.scrollTo({top:0, behavior:'instant'}));
  await maybeScreenshot(page, {path:path.join(artifacts, `publication-${reader?'reader':'companion'}-${width}-${colorScheme}.png`)});
}

async function checkGeographyInsights(page, geography) {
  await expect(geography).toContainText("Night watchman's walk");
  await expect(geography).toContainText("Customs officer's drive");
  await expect(geography).toContainText('Mara carries the dispatch');
  await expect(geography).toContainText('Possible crate transfer');
  const map = geography.locator('.geography-map.leaflet-container');
  await geography.scrollIntoViewIfNeeded();
  await expect(map).toBeVisible();
  await map.scrollIntoViewIfNeeded();
  await expect(geography.locator('[data-geo-basemap]')).toBeHidden();
  await expect(geography.locator('[data-geo-basemap]')).not.toBeChecked();
  await expect(map.locator('.leaflet-tile')).toHaveCount(0);
  await expect(geography.locator('li')).toHaveCount(9);
  await expect(geography.locator('.geography-overview')).toContainText('9 located');
  await expect(geography.locator('.geography-overview')).toContainText('0 unplaced');
  await expect(geography.locator('.geography-legend')).toContainText('Route');
  const labels = await geography.locator('.geography-sketch text').evaluateAll(nodes => nodes.map(node => [node.getAttribute('x'), node.getAttribute('y')].join(',')));
  assert.equal(new Set(labels).size, labels.length, 'Canonical point and route number markers use distinct anchors');
  const hasTouch = await page.evaluate(() => navigator.maxTouchPoints > 0);
  await withoutRequests(page, 'Map selection, context and framing stay local without tiles or writes', async () => {
    const visibleNumbers = await map.locator('.geography-map-number button:visible').count();
    assert.ok(visibleNumbers > 0, 'The map offers direct selection');
    if (!hasTouch) assert.equal(visibleNumbers, 9);
    for (let index = 0; index < 9; index++) {
      await map.scrollIntoViewIfNeeded();
      const number = map.locator('.geography-map-number button[data-geo-select="' + index + '"]');
      const entry = geography.locator('.geography-feature-list li').nth(index);
      const control = await number.isVisible() ? number : entry.locator('button[data-geo-select]');
      if (hasTouch) await control.tap();
      else await control.click();
      await expect(entry).toHaveClass(/is-selected/);
    }
    for (const index of [0, 1]) {
      await map.scrollIntoViewIfNeeded();
      const point = map.locator('svg [data-geo-select="' + index + '"]');
      if (hasTouch) await point.tap();
      else await point.click();
      await expect(geography.locator('li').nth(index)).toHaveClass(/is-selected/);
    }
    const route = geography.locator('.geography-feature-list [data-geo-feature-index="2"]');
    await route.locator('button[data-geo-select]').click();
    const selected = geography.locator('.geography-selected');
    await expect(selected).toContainText("Night watchman's walk");
    await expect(selected).toContainText('Night watchman');
    await expect(selected).toContainText(await route.locator('.geography-route-facts').innerText());
    await expect(geography.locator('[data-geo-frame]')).toBeEnabled();
    await geography.locator('[data-geo-frame]').click();
    await expect(map).toBeVisible();
    await expect(map.locator('svg [data-geo-select="2"]')).toHaveAttribute('aria-pressed', 'true');
    const focusedZoom = await map.evaluate(element => element._geographyMap.getZoom());
    await geography.locator('[data-geo-fit]').click();
    assert.ok(await map.evaluate(element => element._geographyMap.getZoom()) <= focusedZoom,
      'Fit all restores the full authored extent after framing one route');
    const method = geography.locator('.geography-method');
    await method.locator('summary').click();
    for (const paragraph of await method.locator('p').all()) await expect(paragraph).toBeVisible();
    await expect(method).toContainText('great-circle');
    await expect(method).toContainText('travel time');
    await method.locator('summary').click();
    await geography.locator('[data-geo-details]').click();
    await expect(route.locator('button[data-geo-select]')).toBeFocused();
    await geography.locator('[data-geo-clear]').click();
    await expect(geography.locator('[data-geo-frame]')).toBeDisabled();
    await expect(geography.locator('[data-geo-select][aria-pressed=true]')).toHaveCount(0);
    await route.locator('button[data-geo-select]').click();
    await expect(selected).toContainText("Night watchman's walk");
    await expect(geography.locator('[data-geo-basemap]')).toBeHidden();
    await expect(geography.locator('[data-geo-basemap]')).not.toBeChecked();
  });
}

async function checkResearchDemo(page, javaScriptEnabled, width, colorScheme) {
  const notice = page.locator('#example-context');
  const credits = page.locator('#research-source-credits');
  await expect(notice).toContainText('read-only');
  await expect(notice).toContainText('development checkout (base version');
  await expect(notice).toContainText('fictional');
  await expect(notice).toContainText('no live Zotero connection');
  await expect(notice).toContainText('retained passage, authored claim and manuscript quote are separate records');
  await expect(notice).toContainText('cannot import, edit or save');
  await expect(credits).toContainText('Richard Krause');
  await expect(credits).toContainText('Library of Congress');
  await expect(credits.locator('a[href="../assets/research/sources.json"]')).toBeVisible();
  function assertReadOnly() {
    return assertDemoReadOnly(page);
  }
  await assertReadOnly();
  if (!javaScriptEnabled) {
    await credits.locator('h2').scrollIntoViewIfNeeded();
    await expect(credits.locator('h2')).toBeInViewport();
    return;
  }
  await expect(page.locator('[data-rtab=dossiers]')).toHaveAttribute('aria-selected', 'true');
  const dossierCards = page.locator('#research-dossiers-list .research-card');
  await expect(dossierCards).toHaveCount(6);
  await expect(dossierCards.filter({hasText: 'Chapter: Morning Handover'}))
    .toContainText('Created from the manuscript by Lixity');
  await expect(dossierCards.filter({hasText: 'The road or the weighbridge?'}))
    .toContainText('Written manually');
  const exhibits = dossierCards.filter({hasText: 'Warehouse 4 exhibit book'});
  await exhibits.locator('[data-research-detail=dossier]').click();
  const exhibitDetails = exhibits.locator('.research-details-body');
  const video = exhibitDetails.locator('video');
  await expect(video).toHaveAttribute('src', /^assets\/sources\/[0-9a-f]{64}\.mp4$/);
  await expect(exhibitDetails).toContainText('When I called, they ran towards the basin.');
  await expect(exhibitDetails.locator('.dossier-image img')).toHaveCount(2);
  await Promise.all((await exhibitDetails.locator('.dossier-image img').all()).map(ensureImageDecoded));
  await video.evaluate(async clip => {
    clip.muted = true;
    await clip.play();
  });
  await expect.poll(() => video.evaluate(clip => clip.currentTime)).toBeGreaterThan(0);
  await video.evaluate(clip => clip.pause());
  const character = dossierCards.filter({hasText: 'Character: Mara'});
  await character.locator('[data-research-detail=dossier]').click();
  await expect(character.locator('.research-details-body table')).toContainText('Name mentions');
  await expect(character.locator('.research-details-body')).toContainText('Port Authority Customs Log (synthetic)');
  await expect(character.locator('[data-dossier-pdf-export]')).toHaveCount(0);
  await page.locator('[data-rtab=sources]').click();
  await expect(page.locator('#research-sources-list .research-card')).toHaveCount(11);
  await expect(page.locator('#zotero-box')).not.toHaveAttribute('open', '');
  const zoteroReturn = page.locator('#research-sources-list .research-zotero-link');
  await expect(zoteroReturn).toHaveCount(0);
  await page.locator('#r-filter-sources').fill('Hamburg free-port');
  await expect(page.locator('#research-sources-list .research-card').locator('visible=true')).toHaveCount(1);
  const source = page.locator('#research-sources-list .research-card').filter({hasText: 'Hamburg free-port area, circa 1900'});
  await source.locator('[data-research-detail=source]').click();
  await expect(source.locator('.research-details-body')).toContainText('image/jpeg');
  await expect(source.locator('.research-details-body')).toContainText('circa-1900');
  await page.locator('#r-filter-sources').fill('');
  await page.locator('[data-rtab=dossiers]').click();
  await expect(dossierCards).toHaveCount(6);
  const dossier = dossierCards.filter({hasText: 'Warehouse 4 case notes'});
  await dossier.locator('[data-research-detail=dossier]').click();
  const detail = dossier.locator('.research-details-body');
  await expect(detail.locator('[data-dossier-claim], [data-dossier-decision]')).toHaveCount(0);
  const authoredClaim = detail.locator('.research-dossier-claims-list li').filter({hasText: 'Attempted warehouse entry'});
  await expect(authoredClaim.locator('[data-manuscript-link-count="2"]')).toBeVisible();
  await expect(authoredClaim.locator('[data-claim-revision="2"]')).toBeVisible();
  await expect(detail.locator('.dossier-image img')).toHaveCount(2);
  const dossierImages = await detail.locator('.dossier-image img').all();
  await Promise.all(dossierImages.map(ensureImageDecoded));
  let imageIndex = 0;
  for (const image of dossierImages) {
    await ensureImageDecoded(image);
    assert.ok(await image.evaluate(element => element.naturalWidth > 1000 && element.naturalHeight > 1000), 'Reviewed public images decode at their original resolution');
    assert.match(await image.getAttribute('src'), /^assets\/sources\/[0-9a-f]{64}\.jpg$/);
    await image.locator('..').click();
    const enlarged = page.locator('#modal-dossier-image-enlarge');
    await expect(enlarged).toBeVisible();
    await expect(enlarged.locator('.pswp__item[aria-hidden=false] img.pswp__img')).toHaveAttribute('src', await image.evaluate(element => element.currentSrc));
    await expect(enlarged.locator('.pswp__counter')).toHaveText(`${imageIndex + 1} / 2`);
    await enlarged.locator('.pswp__button--zoom').click();
    await expect(enlarged.locator('.pswp')).toHaveClass(/pswp--zoomed-in/);
    await maybeScreenshot(page, {path: path.join(artifacts, `research-image-viewer-${imageIndex}-${width}-${colorScheme}.png`)});
    await page.keyboard.press('Escape');
    await expect(enlarged).not.toBeVisible();
    imageIndex++;
  }
  const sourceContext = detail.locator('.dossier-image figcaption details').first();
  await sourceContext.locator('summary').click();
  await expect(sourceContext).toContainText('Richard Krause');
  await expect(sourceContext.locator('a[href^="https://commons.wikimedia.org/"]')).toBeVisible();
  await sourceContext.locator('summary').click();
  const geography = detail.locator('.dossier-geography');
  await checkGeographyInsights(page, geography);
  const diagram = detail.locator('[data-research-diagram]').first();
  await diagram.scrollIntoViewIfNeeded();
  await expect(diagram).toHaveAttribute('data-diagram-state', 'ready');
  await expect(diagram.locator('.research-diagram-canvas')).toHaveAccessibleName('Diagram, scroll horizontally when needed');
  assert.ok(await diagram.locator('svg').evaluate(svg => [...svg.querySelectorAll('text')].every(text => {
    const transform = text.getScreenCTM();
    return parseFloat(getComputedStyle(text).fontSize) * Math.hypot(transform.a, transform.b) >= 12;
  })), 'Public research diagrams keep readable labels at every tested width');
  await diagram.locator('[data-diagram-enlarge]').click();
  await expect(page.locator('#modal-dossier-image-enlarge img.pswp__img')).toBeVisible();
  await expect.poll(() => page.locator('#modal-dossier-image-enlarge img.pswp__img').evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
  await page.keyboard.press('Escape');
  await assertReadOnly();
  await geography.scrollIntoViewIfNeeded();
  await maybeScreenshot(page, {path: path.join(artifacts, `research-geography-${width}-${colorScheme}.png`)});
  await dossier.locator('[data-research-history=dossier]').click();
  const history = page.locator('#research-revision-history-detail');
  await expect(history.locator('.dossier-image img')).toHaveCount(2);
  await expect(history.locator('.dossier-geography')).toContainText("Night watchman's walk");
  await assertReadOnly();
  const versions = page.locator('#research-revision-versions');
  await expect(versions).toBeVisible();
  assert.equal(await versions.evaluate(details => details.open), false,
    'The public entry opens with its version list collapsed');
  await versions.locator(':scope > summary').click();
  await page.locator('#research-revision-history-list [data-research-revision="1"]').click();
  await expect(history.locator('.dossier-image img')).toHaveCount(0);
  await expect(history.locator('.dossier-geography')).toContainText("Night watchman's walk");
  await page.keyboard.press('Escape');
  await page.locator('[data-rtab=claims]').click();
  await expect(page.locator('#research-claims-list .research-card')).toHaveCount(10);
  const claim = page.locator('#research-claims-list .research-card').filter({hasText: 'Attempted warehouse entry'});
  await claim.locator('[data-load-evidence]').click();
  await expect(claim.locator('.claim-evidence-subpanel')).toContainText('synthetic');
  await expect(claim.locator('.claim-evidence-subpanel .research-passage-card')).toHaveCount(3);
  await expect(claim.locator('.claim-evidence-subpanel')).toContainText('Qualifies');
  const inspection = page.locator('#research-claims-list .research-card').filter({hasText: 'Where the crate was opened'});
  await inspection.locator('[data-load-evidence]').click();
  await expect(inspection.locator('.claim-evidence-subpanel .research-passage-card')).toHaveCount(3);
  const contradiction = inspection.locator('.research-passage-card').filter({has: page.getByText('Contradicts', {exact: true})});
  await expect(contradiction).toContainText('The signed correction explicitly places the first opening at the station.');
  await contradiction.locator('[data-research-history=evidence_link]').click();
  await expect(page.locator('#research-revision-kind')).toContainText('Evidence link · Version 1');
  await expect(history).toContainText('Contradicts');
  await expect(history).toContainText('the crate was first opened at the customs station at six ten');
  await assertReadOnly();
  await openResearchVersions(page);
  await expect(page.locator('#research-revision-history-list [data-research-revision]')).toHaveCount(1);
  await page.locator('#research-revision-history-list [data-research-revision="1"]').click();
  await expect(history).toContainText('The signed correction explicitly places the first opening at the station.');
  await page.keyboard.press('Escape');
  const emptyClaim = page.locator('#research-claims-list .research-card').filter({hasText: 'Harbour tour research notes'});
  await emptyClaim.locator('[data-load-evidence]').click();
  await expect(emptyClaim.locator('.claim-evidence-subpanel')).toContainText('No evidence linked to this claim.');
  await expect(emptyClaim.locator('[data-link-claim-evidence]')).toHaveCount(0);
  await expect(page.locator('#r-link-composer')).toBeHidden();
  await maybeScreenshot(emptyClaim, {path: path.join(artifacts, `research-empty-evidence-${width}-${colorScheme}.png`)});
  await page.locator('#r-open-timeline').click();
  await expect(page.locator('#research-claims-timeline .research-timeline-strip-row')).toHaveCount(8);
  await expect(page.locator('#r-timeline-mode')).toBeHidden();
  await expect(page.locator('#research-claims-timeline .research-timeline-unplaced > li')).toHaveCount(2);
  await expect(page.locator('#research-claims-timeline')).toContainText('present day');
  await page.locator('#research-tab-claims').click();
  const causalLink = page.locator('#research-claim-relations .research-relation-card');
  await expect(causalLink).toHaveCount(1);
  await expect(causalLink).toContainText('The cracked lid delayed inspection');
  await expect(causalLink).toContainText('Where the crate was opened');
  await expect(causalLink).toContainText('is proposed to cause');
  await causalLink.locator('[data-research-history=claim_relation]').click();
  await expect(page.locator('#research-revision-kind')).toContainText('Cause/effect link · Version 1');
  await expect(history).toContainText('The cracked lid delayed inspection');
  await expect(history).toContainText('Where the crate was opened');
  await expect(history).toContainText('This link does not verify causality.');
  await assertReadOnly();
  await openResearchVersions(page);
  await expect(page.locator('#research-revision-history-list [data-research-revision]')).toHaveCount(1);
  await page.locator('#research-revision-history-list [data-research-revision="1"]').click();
  await expect(history).toContainText('This link does not verify causality.');
  await page.keyboard.press('Escape');
  await assertReadOnly();
  await page.locator('[data-rtab=decisions]').click();
  await expect(page.locator('#research-decisions-list .research-card')).toHaveCount(4);
  await page.locator('[data-rtab=review]').click();
  await expect(page.locator('#research-editorial-review')).not.toContainText('Loading');
  await expect(page.locator('#research-editorial-review')).toContainText('Warehouse 4 case notes');
  const decisionCard = page.locator('#research-editorial-review .research-card')
    .filter({has: page.getByText('Keep the inspection at dawn', {exact: true})});
  await expect(decisionCard).toHaveCount(1);
  if ((await decisionCard.getAttribute('open')) === null) {
    await decisionCard.locator(':scope > summary').click();
  }
  const decisionComparison = decisionCard.locator('[data-decision-review]');
  await expect(decisionComparison).toHaveCount(1);
  await decisionComparison.locator(':scope > summary').click();
  await expect(decisionComparison.locator('.research-decision-review-grid')).toBeVisible();
  await expect(decisionComparison.locator('[data-decision-review-latest="decision"]')).toContainText('Current decision · version');
  await expect(decisionComparison.locator('[data-decision-review-latest="dossier"]')).toContainText('Warehouse 4 case notes');
  await decisionComparison.locator('[data-decision-review-close]').click();
  await expect(decisionComparison).not.toHaveAttribute('open', '');
  await assertReadOnly();
  const manuscriptReview = page.locator('#research-manuscript-review');
  await expect(manuscriptReview.locator('.manuscript-link-review-item')).toHaveCount(7);
  await expect(manuscriptReview.locator('blockquote')).toHaveText([
    demoQuote, demoSecondQuote, 'One plank cracked.',
    'When I called, they ran towards the basin.',
    'The crate was first opened at the customs station at six ten.',
    'She brought the torn edges together. They did not fit.',
    'Cart seventeen: returned, six forty in the evening.',
  ]);
  const originalReview = manuscriptReviewItem(page);
  await expect(originalReview).toHaveCount(1);
  await expect(originalReview).toContainText('Attempted warehouse entry');
  await expect(originalReview).toContainText('Exact passage');
  await expect(originalReview).toContainText('Claim has a newer version');
  await expect(originalReview.locator('[data-research-history=claim]')).toHaveAttribute('data-record-revision', '1');
  await expect(originalReview.locator('[data-research-history=claim]')).toHaveText('Linked version 1');
  await originalReview.locator('[data-research-history=claim]').click();
  await expect(history).toContainText('The customs log describes an attempted entry');
  await expect(history).not.toContainText('the implement, people and launch connection remain unconfirmed');
  await page.keyboard.press('Escape');
  await manuscriptReview.scrollIntoViewIfNeeded();
  await maybeScreenshot(page, {path: path.join(artifacts, `research-manuscript-review-${width}-${colorScheme}.png`)});
  await assertReadOnly();
}

async function checkStyleInsights(page, javaScriptEnabled, width, colorScheme) {
  const dimensions = page.locator('#dimensions');
  if (javaScriptEnabled) await page.locator('#style-tab-dimensions').click();
  await expect(dimensions.locator('.dim-guide')).toContainText('chapter order');
  await expect(dimensions.locator('.dim-coverage')).toContainText('6 / 6');
  const cutoff = dimensions.locator('.dim-cutoff');
  const cutoffSummary = cutoff.locator('summary');
  await cutoffSummary.click();
  await expect(cutoff.locator('p')).toBeVisible();
  const threshold = (await cutoffSummary.innerText()).split('≥').at(-1).trim();
  await expect(cutoff.locator('p')).toHaveText(englishAnalysis.dim_cutoff.replace('{threshold}', threshold));
  await cutoffSummary.click();
  const expert = dimensions.locator('#dim-expert');
  await expert.locator('summary').click();
  await expect(expert.locator('p').first()).toBeVisible();
  await expect(expert).toContainText(englishAnalysis.dim_method);
  await expect(expert.locator('table')).toHaveCount(3);
  await expert.locator('summary').click();
  const select = dimensions.locator('#dim-chapter-select');
  const projection = dimensions.locator('#dim-projection');
  if (!javaScriptEnabled) {
    await expect(select).toBeDisabled();
    await expect(projection).toBeDisabled();
    await expect(dimensions.locator('#dim-3d-canvas')).toBeHidden();
    await expect(dimensions.locator('#dim-ctl-traj')).toBeDisabled();
    await expect(dimensions.locator('#dim-3d-view')).toContainText('requires JavaScript');
    await expect(page.locator('#heatmap-fdr-only')).toBeDisabled();
    await expect(dimensions.locator('#dim-scores tbody tr')).toHaveCount(6);
    return;
  }
  await withoutRequests(page, 'Style selection and planar views require no requests or writes', async () => {
    await select.selectOption('2');
    const selected = dimensions.locator('#dim-selection');
    await expect(selected).toHaveAttribute('data-chapter', '2');
    const row = dimensions.locator('#dim-scores tbody tr').filter({has: page.locator('a[href="#ch-2"]')});
    assert.deepEqual(await selected.locator('dd').allTextContents(), await row.locator('td.num').allTextContents(),
      'Persistent scores match the public semantic score table');
    await expect(selected).toContainText(await row.locator('td').last().innerText());
    await expect(dimensions.locator('#dim-read-chapter')).toHaveAttribute('href', '#ch-2');
    const canvas = dimensions.locator('#dim-3d-canvas');
    const spatial = await canvas.evaluate(element => element.toDataURL());
    await projection.selectOption('d1-d2');
    await expect(canvas).toHaveAttribute('data-projection', 'd1-d2');
    assert.notEqual(await canvas.evaluate(element => element.toDataURL()), spatial,
      'The public planar control changes the rendered chapter plot');
    await page.mouse.move(0, 0);
    await expect(selected).toHaveAttribute('data-chapter', '2');
    await maybeScreenshot(dimensions, {path: path.join(artifacts, `report-style-selected-${width}-${colorScheme}.png`)});
    await projection.selectOption('3d');
  });
}

async function checkReport(page, javaScriptEnabled, width, colorScheme) {
  assert.equal(await page.locator('.page').count(), 1, 'The example uses the generated report layout');
  assert.ok((await page.locator('.page').innerText()).length > 1000);
  await assertDemoReadOnly(page);
  assert.equal(await page.locator('.chapter[data-start]').count(), 6,
    'The report retains six profiled chapters alongside readable front matter');
  assert.ok(await page.locator('.chip').count() > 6, 'The report exposes actual paragraph blocks');
  if (javaScriptEnabled) {
    await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'false');
    await expect(page.locator('#chapters .ptext-inner > p').first()).toBeVisible();
    await expect(page.locator('#reader-preface')).toBeVisible();
    await showOverview(page);
  }
  await checkStyleInsights(page, javaScriptEnabled, width, colorScheme);
  if (javaScriptEnabled && (colorScheme !== 'light' || width === 390)) return;
  if (javaScriptEnabled) await page.locator('#style-tab-dimensions').click();
  else {
    assert.equal(await page.locator('#style-panels > .panel:visible').count(), 4);
    assert.equal(await page.locator('#chapters .ptext p:visible').count(), await page.locator('#chapters .ptext').count(),
      'The offline fallback keeps the complete manuscript readable without JavaScript');
  }
  const chapterLink = page.locator('#dim-scores a[href="#ch-2"]');
  assert.equal(await chapterLink.count(), 1, 'The style view has a semantic chapter link');
  await chapterLink.focus();
  await page.keyboard.press('Enter');
  if (!javaScriptEnabled) {
    await expect(page, 'Chapter anchors work without JavaScript').toHaveURL(/#ch-2$/);
    return;
  }
  // The flash lands after the smooth scroll settles (see flashOnArrival).
  await page.waitForFunction(selector => document.querySelector(selector).classList.contains('flash'),
    '#ch-2', {timeout: 2500});
  await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'false');
  await page.locator('#manuscript-analysis-toggle').click();
  const chip = page.locator('#ch-2 .chip').first();
  await expect(chip).toBeVisible();
  const target = await chip.getAttribute('data-target');
  const passage = page.locator('#' + target);
  assert.equal(await chip.getAttribute('aria-expanded'), 'false');
  await chip.focus();
  await page.keyboard.press('Enter');
  assert.equal(await chip.getAttribute('aria-expanded'), 'true');
  await expect(passage).toBeVisible();
  await expect(passage).toHaveCSS('opacity', '1');
  assert.ok((await passage.locator('.ptext-inner > p').innerText()).length > 50, 'Opening a block exposes the synthetic source paragraph');
  await openValues(page, passage);
  await expect(page.locator('#reader-inspector .paragraph-values')).not.toHaveAttribute('open', '');
  await page.locator('#reader-inspector .paragraph-values > summary').click();
  assert.ok((await page.locator('#reader-inspector .anchor').innerText()).length > 5,
    'Passage values include the selected source lines');
  await passage.locator('.ptext-inner > p').click();
  await maybeScreenshot(page, {path: path.join(artifacts, `report-passage-${width}-${colorScheme}.png`)});
  await page.locator('#reader-inspector-close').click();
  await chip.focus();
  await page.keyboard.press('Space');
  assert.equal(await chip.getAttribute('aria-expanded'), 'false');
  assert.equal(await passage.evaluate(element => element.classList.contains('open')), false);
  const countVisible = () => page.locator('.chip:visible').count();
  const allVisible = await countVisible();
  await setAnalysisOption(page, 'filter-flags', true);
  assert.equal(await page.locator('body').evaluate(element => element.classList.contains('only-flags')), true);
  const flaggedVisible = await countVisible();
  assert.ok(flaggedVisible < allVisible, 'The flag filter changes the visible paragraph blocks');
  await page.locator('#paragraph-filter-reset').click();
  assert.equal(await page.locator('#filter-flags').isChecked(), false);
  assert.equal(await countVisible(), allVisible, 'Reset restores the paragraph map');
  await selectMetric(page, 'asl');
  await openAnalysisSettings(page);
  assert.equal(await page.locator('#layer-legend').isVisible(), true);
  assert.ok(await page.locator('.chip.has-layer').count() > 0, 'Selecting a layer changes actual paragraph data');
  await setAnalysisOption(page, 'filter-flags', true);
  await page.locator('#paragraph-filter-reset').click();
  assert.equal(await page.locator('#style-layer').inputValue(), 'asl');
  await openAnalysisSettings(page);
  assert.equal(await page.locator('#layer-legend').isVisible(), true);
  await page.locator('#manuscript-analysis-toggle').click();
  assert.equal(await page.locator('#layer-legend').isVisible(), false);
  const canvas = page.locator('#dim-3d-canvas');
  await showOverview(page);
  await page.locator('#style-tab-dimensions').click();
  await canvas.scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  // Compare the rendered canvas bitmap. A locator screenshot at a fractional
  // scroll position can include one extra row of the surrounding background.
  const initial = await canvas.evaluate(element => element.toDataURL());
  await page.locator('#dim-ctl-left').focus();
  await page.keyboard.press('Enter');
  assert.notEqual(await canvas.evaluate(element => element.toDataURL()), initial, 'A keyboard control rotates the real chapter chart');
  await page.locator('#dim-ctl-reset').click();
  const reset = await canvas.evaluate(element => element.toDataURL());
  if (reset !== initial) {
    fs.writeFileSync(path.join(artifacts, `canvas-initial-${width}-${colorScheme}.png`), Buffer.from(initial.split(',')[1], 'base64'));
    fs.writeFileSync(path.join(artifacts, `canvas-reset-${width}-${colorScheme}.png`), Buffer.from(reset.split(',')[1], 'base64'));
    console.error(`Canvas reset mismatch: ${artifacts}, ${width}px, ${colorScheme}`);
  }
  assert.equal(reset, initial, 'Reset restores the chapter chart');
  await page.mouse.move(0, 0);
  await page.keyboard.press('Escape');
  await maybeScreenshot(page.locator('#dimensions'), {path: path.join(artifacts, `report-style-${width}-${colorScheme}.png`)});
}

async function checkSavedPassageContext(page, width) {
  const overviewBack = page.locator('#workbench-overview-back');
  if (await overviewBack.isVisible()) await overviewBack.click();
  await expect(page.locator('#chapters')).toBeVisible();
  const passage = page.locator('#chapters .ptext').filter({hasText: demoQuote}).first();
  const prose = passage.locator('.ptext-inner > p');
  const original = await prose.textContent();
  await passage.locator('[data-reader-paragraph]').click();
  await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
  await page.locator('#reader-inspector-body [data-reader-action=research]').click();
  const context = page.locator('#workspace-context-panel [data-passage-research]');
  await expect(context).toHaveAttribute('data-state', 'ready');
  await expect(context.locator('.passage-research-item')).toHaveCount(1);
  const associations = context.locator('[data-passage-research-associations]');
  await expect(associations).not.toHaveAttribute('open', '');
  await expect(associations.locator(':scope > summary')).toHaveText('Text associations (2)');
  await expect(associations.locator('blockquote')).toHaveCount(2);
  await expect(associations.locator('blockquote').first()).toBeHidden();
  await associations.locator(':scope > summary').click();
  await expect(associations.locator('blockquote')).toHaveText([demoQuote, demoSecondQuote]);
  await expect(context).toContainText('Attempted warehouse entry');
  await expect(context).toContainText('Warehouse 4 case notes');
  const decisions = context.locator('[data-passage-research-decisions]');
  await expect(decisions).not.toHaveAttribute('open', '');
  await expect(decisions.locator(':scope > summary')).toHaveText('4 decisions in current dossier');
  await decisions.locator(':scope > summary').click();
  await expect(decisions.locator('[data-research-history=decision]')).toHaveCount(4);
  await expect(decisions).toContainText('Keep the inspection at dawn');
  await expect(decisions).toContainText('Move the discovery scene');
  await expect(decisions).toContainText('Leave the receiving signature blank');
  await context.locator('.passage-record-title[data-research-history=claim]').click();
  await expect(page.locator('#research-revision-kind')).toContainText('Claim · Version 2');
  await expect(page.locator('#research-revision-history-detail')).toContainText('the implement, people and launch connection remain unconfirmed');
  await page.keyboard.press('Escape');
  await context.locator('.passage-record-pin[data-research-history=claim][data-record-revision="1"]').click();
  await expect(page.locator('#research-revision-kind')).toContainText('Claim · Version 1');
  await expect(page.locator('#research-revision-history-detail')).toContainText('The customs log describes an attempted entry');
  await page.keyboard.press('Escape');
  await expect(context).toBeVisible();
  await maybeScreenshot(page.locator('#workspace-context-panel'), {path: path.join(artifacts, `demo-passage-research-${width}.png`)});
  await context.locator('[data-passage-research-close]').click();
  await expect(context).toBeHidden();
  const back = page.locator('#workbench-return');
  if (await back.isVisible()) await back.click();
  await expect(prose).toHaveText(original);
  await assertDemoReadOnly(page);
}

async function checkDemoCapabilities(page, width) {
  for (const selector of ['#btn-modal-new-project', '#btn-modal-open-project', '#tab-view-project', '[data-action=settings]']) {
    await expect(page.locator(selector)).toBeHidden();
  }
  await withoutRequests(page, 'The production website transport rejects every mutation before network access', async () => {
    for (const endpoint of ['/api/research-dossier', '/api/manuscript-pdf']) {
      assert.equal(await page.evaluate(async endpoint => {
        try { await fetch(endpoint, {method: 'POST', body: '{}'}); return false; }
        catch (_) { return true; }
      }, endpoint), true);
    }
  });
  await page.locator('#tab-view-analysis').click();
  await checkSavedPassageContext(page, width);

  const pdfDownload = page.waitForEvent('download');
  await page.locator('#demo-downloads a[href="warehouse-4-book.pdf"]').click();
  const pdf = await pdfDownload;
  assert.equal(pdf.suggestedFilename(), 'warehouse-4-book.pdf');
  const pdfPath = path.join(artifacts, `demo-book-${width}.pdf`);
  await pdf.saveAs(pdfPath);
  assert.deepEqual(fs.readFileSync(pdfPath), fs.readFileSync(path.join(root, 'demo/warehouse-4-book.pdf')),
    'The website downloads the exact reviewed book PDF');

  await showOverview(page);
  for (const id of ['heatmap', 'bands', 'dimensions', 'structural']) {
    const tab = page.locator(`[data-style-view="${id}"]`);
    await tab.click();
    await expect(tab).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#' + id)).toBeVisible();
    await expect(page.locator('#style-panels > .panel:visible')).toHaveCount(1);
  }
  await expect(page.locator('[data-analysis-workflow]')).toHaveCount(3);
  for (const target of ['pacing', 'scenes', 'characters', 'style']) {
    const choice = page.locator(`[data-analysis-section-target="${target}"]`);
    const workflow = await choice.getAttribute('data-analysis-section-workflow');
    await page.locator(`[data-analysis-workflow="${workflow}"]`).click();
    await choice.click();
    await expect(page.locator('#' + target)).toBeVisible();
    await expect(page.locator('#' + target)).toBeInViewport();
  }

  const suggestedPassage = page.locator('#analysis-next-passage [data-review-passage]');
  await expect(suggestedPassage).toBeHidden();
  await page.locator('#analysis-measurements-tab').click();
  await suggestedPassage.click();
  const reviewExplanation = page.locator('#reader-inspector-close');
  if (await reviewExplanation.isVisible()) await reviewExplanation.click();
  const passage = page.locator('#chapters .ptext.open').first();
  const passageId = await passage.getAttribute('id');
  const originalText = await passage.locator('p').first().innerText();
  await expect(passage.locator('[data-marker-kind]:visible')).toHaveCount(0);
  await passage.locator('.reader-paragraph-actions').click();
  await expect(page.locator('#manuscript-context-menu [data-reader-action=todo]')).toHaveCount(0);
  await page.keyboard.press('Escape');

  const toggle = page.locator('#workspace-reader-toggle');
  await expect(toggle).toBeVisible();
  await toggle.click();
  await expect(page.locator('#workspace-reader-panel')).toBeVisible();
  const select = page.locator('#workspace-reader-dossier');
  await expect(select).toBeEnabled();
  await select.selectOption({label: 'Warehouse 4 case notes'});
  const reader = page.locator('#workspace-reader-body');
  await expect(reader.locator('h3').first()).toHaveText('Warehouse 4 case notes');
  await expect(reader.locator('.dossier-image img')).toHaveCount(2);
  await expect(reader.locator('[data-research-revise], [data-dossier-add-image], [data-use-passage]')).toHaveCount(0);
  await page.locator('#workspace-reader-close').click();
  await expect(page.locator('#workspace-reader-panel')).not.toBeVisible();
  await expect(toggle).toBeFocused();
  await expect(page.locator('#chapters')).toBeVisible();
  await expect(page.locator('#workbench-overview-open')).toBeVisible();
  await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('#' + passageId + ' p').first()).toHaveText(originalText);

  await page.locator('#tab-view-research').click();
  await page.locator('[data-rtab=dossiers]').click();
  await expect(page.locator('#r-dos-composer')).toBeHidden();
  const dossier = page.locator('#research-dossiers-list .research-card').filter({hasText: 'Warehouse 4 case notes'});
  await expect(dossier.locator('[data-research-revise=dossier]')).toHaveCount(0);
  await dossier.locator('[data-workspace-dossier]').click();
  await expect(page.locator('#tab-view-analysis')).toHaveAttribute('aria-selected', 'true');
  await expect(reader.locator('h3').first()).toHaveText('Warehouse 4 case notes');
  const companionImage = reader.locator('[data-dossier-enlarge]').first();
  await companionImage.locator('..').scrollIntoViewIfNeeded();
  await ensureImageDecoded(companionImage.locator('img'));
  await companionImage.click();
  const enlarged = page.locator('#modal-dossier-image-enlarge');
  await expect(enlarged).toBeVisible();
  const enlargedImage = enlarged.locator('.pswp__item[aria-hidden=false] img.pswp__img');
  await expect(enlargedImage).toBeVisible();
  await expect.poll(() => enlargedImage.evaluate(image => image.naturalWidth)).toBeGreaterThan(0);
  await page.keyboard.press('Escape');
  await expect(enlarged).not.toBeVisible();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    `The native companion reader stays within ${width}px`);
  await page.locator('#workspace-reader').scrollIntoViewIfNeeded();
  await maybeScreenshot(page, {path: path.join(artifacts, `demo-companion-${width}.png`)});
  await page.locator('#workspace-reader-close').click();
  await expect(page.locator('#workspace-reader-panel')).not.toBeVisible();
  await expect(toggle).toBeFocused();
  await expect(page.locator('#' + passageId + ' p').first()).toHaveText(originalText);

  await page.locator('#tab-view-research').click();
  for (const tab of ['search', 'grounding']) {
    await expect(page.locator(`[data-rtab=${tab}]`)).toBeHidden();
    await expect(page.locator('#rtab-' + tab)).toBeHidden();
  }
  await page.locator('[data-rtab=claims]').click();
  const matrixButton = page.locator('#r-claim-matrix-btn');
  await expect(matrixButton).toBeVisible();
  await expect(matrixButton).toBeEnabled();
  const matrixDownload = page.waitForEvent('download');
  await matrixButton.click();
  const matrix = await matrixDownload;
  assert.equal(matrix.suggestedFilename(), 'claim-evidence-matrix.md');
  const matrixPath = path.join(artifacts, `demo-claim-matrix-${width}.md`);
  await matrix.saveAs(matrixPath);
  const markdown = fs.readFileSync(matrixPath, 'utf8');
  assert.match(markdown, /^# Research Claim-Evidence Matrix: The Crate at Warehouse 4/m);
  assert.match(markdown, /Attempted warehouse entry/);
  assert.match(markdown, /\*\*Total Evidence Citations:\*\* 15/);
  assert.match(markdown, /Warehouse 4 case notes/);
  await expect(matrixButton).toBeEnabled();
  await assertDemoReadOnly(page);
  await page.locator('[data-rtab=dossiers]').click();
  await page.locator('#tab-view-analysis').click();
}

async function checkDemoWorkspace(page, javaScriptEnabled, width, colorScheme) {
  if (width >= 1100 && javaScriptEnabled) {
    const sidebar = await page.locator('.workspace-shell').boundingBox();
    const work = await page.locator('.view-pane.active').boundingBox();
    assert.ok(sidebar.x + sidebar.width <= work.x, 'The public demo retains the native desktop sidebar');
  }
  await expect(page.locator('h1')).toHaveText(demoTitle);
  const snapshotNotice = page.locator('.workspace-shell .site-read-only-notice');
  await expect(snapshotNotice).toBeVisible();
  await expect(snapshotNotice).toContainText('Read-only snapshot');
  if (javaScriptEnabled && (width >= 1100 || width <= 390)) {
    const firstProse = page.locator('#chapters .ptext-inner > p').first();
    await expect(firstProse).toBeVisible();
    const firstProseY = await firstProse.evaluate(paragraph => paragraph.getBoundingClientRect().top + scrollY);
    const limit = width >= 1100 ? 420 : 800;
    assert.ok(firstProseY <= limit, `The workspace reaches prose within ${limit}px at ${width}px, got ${firstProseY}`);
    if (width <= 390 && await page.evaluate(() => matchMedia('(pointer: coarse)').matches)) {
      const [search, terms] = await Promise.all([
        page.locator('#text-search').boundingBox(),
        page.locator('#research-reader-terms').boundingBox(),
      ]);
      assert.ok(search.height >= 44 && terms.height >= 44 && terms.width >= 44);
      assert.equal(search.y, terms.y, 'The idle search and terms button share a narrow row without shrinking touch targets');
    }
  }
  const context = page.locator('details#example-context');
  await expect(context).not.toHaveAttribute('open', '');
  await context.locator(':scope > summary').click();
  await expect(context).toContainText('cannot import, edit or save');
  await expect(context.locator('a[href="../"]')).toBeVisible();
  await expect(context.locator('a[href="../guides/installation.html"]')).toBeVisible();
  await context.locator(':scope > summary').click();
  if (javaScriptEnabled) {
    await expect(page.locator('#tab-view-project')).toBeHidden();
    await page.locator('#workbench-overview-open').click();
    await expect(page.locator('#analysis-measurements .kpi').first()).toBeVisible();
    await expect(page.locator('#manuscript-analysis-panels > :visible')).toHaveCount(1);
    await page.locator('#workbench-overview-back').click();
    await expect(page.locator('#chapters')).toBeVisible();
  }
  for (const layout of ['editor', 'book', 'sheet', 'report', 'document']) {
    await expect(page.locator(`a[href="warehouse-4-${layout}.pdf"]`).first()).toBeVisible();
  }
  await checkReport(page, javaScriptEnabled, width, colorScheme);
  if (!javaScriptEnabled) {
    await checkResearchDemo(page, false, width, colorScheme);
    return;
  }
  await expect(page.locator('#tab-view-analysis')).toBeVisible();
  await expect(page.locator('#tab-view-research')).toBeVisible();
  await expect(page.locator('#tab-view-project')).toBeHidden();
  await expect(page.locator('body')).toHaveAttribute('data-manuscript-links', 'read');
  const quickStart = page.locator('.workspace-shell details#demo-quick-start');
  const quickStartSummary = quickStart.locator(':scope > summary');
  await expect(quickStartSummary).toHaveText('Try the draft examples');
  await expect(quickStart).not.toHaveAttribute('open', '');
  await expect(quickStart.getByRole('link', {name: 'Inspect chapter 2', exact: true})).toBeHidden();
  await quickStartSummary.focus();
  await page.keyboard.press('Enter');
  await expect(quickStart).toHaveAttribute('open', '');
  assert.ok(await quickStart.evaluate(node => node.scrollWidth <= node.clientWidth + 1),
    'The expanded exercise guide stays within the native rail');
  await expect(quickStart).toContainText('Read “A board moved. Mara turned.” aloud.');
  await expect(quickStart.locator('a[href="../sandbox/index.html"]')).toBeVisible();
  await quickStart.getByRole('link', {name: 'Inspect chapter 2', exact: true}).click();
  await expect(page.locator('#tab-view-analysis')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#view-pane-analysis')).toBeVisible();
  await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('#style-layer')).toHaveValue('asl');
  await expect(page.locator('#ch-2')).toContainText('A board moved. Mara turned.');
  await quickStart.getByRole('link', {name: 'Compare chapters 1 and 2', exact: true}).click();
  const matrix = page.locator('#matrix');
  await expect(matrix).toBeVisible();
  const averages = quickStart.locator('#demo-chapter-averages strong');
  for (const [chapter, index] of [[2, 0], [1, 1]]) {
    const measured = matrix.locator(`tr[data-jump="#ch-${chapter}"] .bar-cell`).first();
    await expect(measured).toBeVisible();
    await expect(measured).toHaveText(await averages.nth(index).textContent());
  }
  await page.locator('#workbench-overview-back').click();
  await quickStart.getByRole('link', {name: 'opening chapter', exact: true}).click();
  await expect(page.locator('#style-layer')).toHaveValue('asl');
  await page.locator('#manuscript-analysis-toggle').click();
  const tenseLink = quickStart.getByRole('link', {name: 'Find the tense slip'});
  await tenseLink.click();
  const tensePassage = page.locator(await tenseLink.getAttribute('href'));
  await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'true');
  await expect(tensePassage.locator('.reader-review-flag')).toBeVisible();
  const stickyLink = quickStart.getByRole('link', {name: 'Check a sticky sentence'});
  await stickyLink.focus();
  await page.keyboard.press('Enter');
  const stickyPassage = page.locator(await stickyLink.getAttribute('href'));
  await expect(stickyPassage).toContainText('It was only when she looked at it again');
  await expect(page.locator('#style-layer')).toHaveValue('sticky');
  await quickStart.getByRole('link', {name: 'Follow “For the time being”'}).click();
  const motif = page.locator('#motifs [data-motif-label="For the time being"]');
  await expect(motif).toBeAttached();
  assert.equal(JSON.parse(await motif.getAttribute('data-motif-occurrences')).length, 3);
  await page.locator('#workbench-overview-back').click();
  await quickStart.getByRole('link', {name: 'opening chapter', exact: true}).click();
  await expect(page.locator('#style-layer')).toHaveValue('asl');
  await page.locator('#tab-view-analysis').focus();
  const orientation = await page.locator('.view-navigation').getAttribute('aria-orientation');
  await page.keyboard.press(orientation === 'vertical' ? 'ArrowDown' : 'ArrowRight');
  await expect(page.locator('#tab-view-research')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#tab-view-research')).toBeFocused();
  await expect(page.locator('#view-pane-research')).toBeVisible();
  await expect(quickStart).toBeVisible();
  await expect(quickStart).toHaveAttribute('open', '');
  await assertDemoReadOnly(page);
  await page.locator('#tab-view-analysis').click();
  await expect(quickStart).toBeVisible();
  await expect(quickStart).toHaveAttribute('open', '');
  await quickStartSummary.click();
  await expect(quickStart).not.toHaveAttribute('open', '');
  await showOverview(page);
  await page.locator('#style-tab-heatmap').click();
  await page.locator('#heatmap [data-metric-feature=long_word_pct]').first().click();
  await expect(page.locator('#analysis-metric-context')).toBeVisible();
  await expect(page.locator('#metric-context-values tr')).toHaveCount(16);
  await expect(page.locator('#metric-context-definition')).toHaveText(englishWorkspace.help_long_words);
  await expect(page.locator('#metric-context-no-layer')).toBeVisible();
  await expect(page.locator('#metric-context-details .table-wrap')).toBeHidden();
  await page.locator('#metric-context-details > summary').click();
  if (width === 320) {
    assert.ok(await page.locator('#analysis-metric-context .table-wrap').evaluate(node =>
      node.scrollWidth > node.clientWidth), 'The demo retains readable horizontally scrolling measurement columns');
  }
  await maybeScreenshot(page, {path: path.join(artifacts, `demo-metric-context-${width}-${colorScheme}.png`)});
  const previousLayer = await page.locator('#style-layer').inputValue();
  await page.locator('#metric-context-read').click();
  await expect(page.locator('#chapters')).toBeVisible();
  await expect(page.locator('#style-layer')).toHaveValue(previousLayer);
  await assertDemoReadOnly(page);
  await page.locator('#tab-view-research').click();
  if (colorScheme !== 'light' || width === 390) {
    await page.locator('#tab-view-research').click();
    await page.locator('[data-rtab=dossiers]').click();
    const dossier = page.locator('#research-dossiers-list .research-card').filter({hasText: 'Warehouse 4 case notes'});
    await dossier.locator('[data-research-detail=dossier]').click();
    const detail = dossier.locator('.research-details-body');
    await expect(detail.locator('.dossier-geography')).toBeVisible();
    await Promise.all((await detail.locator('.dossier-image img').all()).map(ensureImageDecoded));
    await checkGeographyInsights(page, detail.locator('.dossier-geography'));
    await assertDemoReadOnly(page);
    await maybeScreenshot(detail.locator('.dossier-geography'), {path: path.join(artifacts, `research-geography-${width}-${colorScheme}.png`)});
    return;
  }
  await checkDemoCapabilities(page, width);
  // The saved research quotation belongs to the very manuscript being analysed.
  await page.locator('#text-search').fill(demoQuote);
  await page.locator('#text-search').press('Enter');
  const passage = page.locator('#chapters .ptext.open').filter({hasText: demoQuote}).first();
  await expect(passage.locator('mark.text-hit')).toHaveText(demoQuote);
  await expect(page.locator('#text-search-status')).toContainText('1 matching blocks');
  await expect.poll(() => passage.locator('mark.text-hit').evaluate(node => node.classList.contains('flash')), {
    message: 'The manuscript search reaches its marked passage before opening Values',
  }).toBe(true);
  await openValues(page, passage);
  const inspectedValues = await page.locator('#reader-inspector-body').textContent();
  await selectMetric(page, 'asl');
  const passageId = await passage.getAttribute('id');
  const paragraphText = await passage.locator('p').first().innerText();
  await passage.locator('p').first().evaluate(node => {
    const range = document.createRange(); range.selectNodeContents(node);
    getSelection().removeAllRanges(); getSelection().addRange(range);
    document.dispatchEvent(new Event('selectionchange'));
  });
  await page.keyboard.press('Alt+l');
  await expect(page.locator('#manuscript-link-dialog, [data-manuscript-link-selection]')).toHaveCount(0);
  await page.evaluate(() => getSelection().removeAllRanges());
  await page.locator('#tab-view-analysis').focus();
  await page.keyboard.press('End');
  await expect(page.locator('#tab-view-research')).toBeFocused();
  await expect(page.locator('#tab-view-research')).toHaveAttribute('aria-selected', 'true');
  await page.keyboard.press(width >= 1100 ? 'ArrowUp' : 'ArrowLeft');
  await expect(page.locator('#tab-view-analysis')).toBeFocused();
  await page.keyboard.press(width >= 1100 ? 'ArrowDown' : 'ArrowRight');
  await expect(page.locator('#tab-view-research')).toBeFocused();
  await expect(page.locator('#tab-view-research')).toHaveAttribute('aria-selected', 'true');
  await checkResearchDemo(page, true, width, colorScheme);
  await page.locator('#tab-view-analysis').click();
  await expect(page.locator('#text-search')).toHaveValue(demoQuote);
  await expect(page.locator('#style-layer')).toHaveValue('asl');
  await expect(page.locator('#reader-inspector')).toBeVisible();
  await expect(page.locator('#reader-inspector .paragraph-values')).not.toHaveAttribute('open', '');
  assert.equal(await page.locator('#reader-inspector-body').textContent(), inspectedValues,
    'Returning from research preserves the selected passage values');
  await expect(page.locator('#' + passageId + ' p').first()).toHaveText(paragraphText);
  await expect(page.locator('#' + passageId + ' mark.manuscript-claim-hit')).toHaveText([demoQuote, demoSecondQuote]);
  await page.locator('#tab-view-research').click();
  await expect(page.locator('[data-rtab=review]')).toHaveAttribute('aria-expanded', 'true');
  const originalReview = manuscriptReviewItem(page);
  await expect(originalReview.locator('blockquote')).toHaveText(demoQuote);
  await originalReview.locator('[data-manuscript-link-jump]').click();
  await expect(page.locator('#tab-view-analysis')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#' + passageId)).toBeFocused();
  await expect.poll(() => page.locator('#' + passageId).evaluate(panel => {
    const toolbar = document.querySelector('#manuscript-reader-controls');
    const top = panel.getBoundingClientRect().top;
    const boundary = getComputedStyle(toolbar).position === 'sticky'
      ? toolbar.getBoundingClientRect().bottom : 0;
    return top >= boundary && top < innerHeight;
  })).toBe(true);
  await page.locator('#view-pane-analysis, .view-nav-tab').evaluateAll(async nodes => {
    await Promise.all(nodes.flatMap(node => node.getAnimations().map(animation => animation.finished.catch(() => {}))));
  });
  await expect(page.locator('#view-pane-analysis')).toHaveCSS('opacity', '1');
  await expect(page.locator('#tab-view-analysis')).toBeEnabled();
  await expect(page.locator('#tab-view-research')).toBeEnabled();
  await page.locator('#' + passageId + ' p').first().scrollIntoViewIfNeeded();
  await expect(page.locator('#' + passageId + ' p').first()).toBeInViewport();
  await maybeScreenshot(page, {path: path.join(artifacts, `demo-roundtrip-${width}.png`)});
}

async function checkDemoLanding(page, url) {
  await expect(page).toHaveURL(url);
  await expect(page.locator('#tab-view-analysis')).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#view-pane-research')).toBeHidden();
  await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('#style-layer')).toHaveValue('asl');
  await expect(page.locator('#analysis-evidence-card')).toBeHidden();
  const marker = page.locator('#ch-2 .reader-comparison-value:visible').first();
  await expect(marker).toBeInViewport({ratio: 1});
  await expect(marker.locator('..').locator('.ptext-inner > p')).toBeInViewport();
  return marker;
}

async function checkPublicDemoEntries(page, javaScriptEnabled, width, hasTouch) {
  const site = origin + '/lixity/';
  for (const [locale, report] of Object.entries(demoReports)) {
    const establishedDemo = locale === 'en' || locale === 'de';
    if (width === 320 && !establishedDemo) continue;
    const home = locale === 'en' ? '' : `index-${locale}.html`;
    const url = site + report;
    await page.goto(url);
    await expect(page.locator('html')).toHaveAttribute('lang', locale);
    await expect(page.locator('body')).toHaveAttribute('data-read-only', 'true');
    const brand = page.locator('a.product-name[data-demo-home]');
    const destination = site + home;
    assert.equal(await brand.evaluate(a => a.href), destination);
    if (!javaScriptEnabled) {
      await expect(page.locator('#chapters .ptext p').first()).toBeVisible();
      await expect(page.locator('#view-pane-research')).toBeHidden();
      await expect(page.locator('#chapters .reader-comparison-value:visible')).toHaveCount(0);
      continue;
    }
    await checkDemoLanding(page, url);
    const exit = width === 1440 ? brand : page.locator('a.demo-reader-home[data-demo-home]');
    await expect(exit).toBeInViewport({ratio:1});
    await expect(exit).toHaveAccessibleName(/Lixity/);
    if (hasTouch) await exit.tap();
    else await exit.click();
    await expect(page).toHaveURL(destination);
    await page.goBack();
    await checkDemoLanding(page, url);
    const routes = page.locator('#demo-routes');
    await routes.locator('summary').click();
    const correction = routes.locator('a[href^="#p-"]').last();
    const target = await correction.getAttribute('href');
    await correction.click();
    await expect(page.locator(`${target} mark.manuscript-claim-hit`).first()).toBeVisible();
    await routes.locator('a[href="#matrix"]').click();
    await expect(page.locator('#matrix')).toBeVisible();
    await page.goto(`${url}#research-manager`);
    await expect(page).toHaveURL(`${url}#research-manager`);
    await expect(page.locator('#tab-view-research')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#research-manager')).toBeVisible();
    if (width === 1440 && !establishedDemo) {
      const dossier = page.locator('#research-dossiers-list .research-card').first();
      await dossier.locator('[data-research-detail=dossier]').click();
      await expect(dossier.locator('.research-dossier-body-rendered')).toBeVisible();
      const harbourPhoto = dossier.locator('.dossier-image img');
      await expect(harbourPhoto).toHaveCount(1);
      await ensureImageDecoded(harbourPhoto);
      await assertDemoReadOnly(page);
    }
    await page.goto(site + home);
    const example = page.locator('#example-cta');
    if (hasTouch) await example.tap();
    else await example.click();

    const marker = await checkDemoLanding(page, url);
    await maybeScreenshot(page, {path: path.join(artifacts, `demo-entry-${locale}-${width}.png`)});
    if (hasTouch) await marker.tap();
    else await marker.click();
    await expect(page.locator('#analysis-evidence-card .analysis-evidence-scale')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.locator('#analysis-evidence-card')).toBeHidden();
    await expect(marker).toBeFocused();
    const analysis = page.locator('#manuscript-analysis-toggle');
    await analysis.click();
    await expect(analysis).toHaveAttribute('aria-pressed', 'false');
    await expect(page.locator('#chapters .reader-comparison-value:visible')).toHaveCount(0);

    if (establishedDemo) await checkRevisionPreview(page);
    if (establishedDemo && width === 320) await checkLedgerClue(page);
    if (width === 1440 && establishedDemo) {
      await page.goto(site + home);
      await page.goto(`${url}#ch-2`);
      await expect(page).toHaveURL(`${url}#ch-2`);
      await expect(page.locator('#ch-2 h2')).toBeInViewport();
      await expect(page.locator('#manuscript-analysis-toggle')).toHaveAttribute('aria-pressed', 'false');
    }
  }
}

async function checkLegacyResearchURL(page, javaScriptEnabled) {
  await page.goto(origin + '/lixity/demo/research.html');
  await expect(page).toHaveURL(origin + '/lixity/demo/report.html#research-manager');
  await expect(page.locator('h1')).toHaveText(demoTitle);
  await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href', canonicalBase + 'demo/report.html');
  if (javaScriptEnabled) {
    await expect(page.locator('#tab-view-research')).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#research-manager')).toBeVisible();
  } else {
    await expect(page.locator('#chapters .ptext p').first()).toBeVisible();
    await expect(page.locator('#research-source-credits')).toContainText('Library of Congress');
  }
}

async function checkSandboxReferences(page, locale) {
  const references = {
    rhythm: ['pacing', 'Satzlängen messen', 'How sentence lengths are measured'],
    echo: ['measure-echo', 'Wiederholungen in der App', 'Repetitions in the app'],
    dialogue: ['measure-dialogue', 'Wörter in Zitaten zählen', 'How words in quotes are counted'],
    sticky: ['measure-sticky', 'Funktionswortfilter erklärt', 'How the function-word filter works']
  };
  for (const [key, [section, de, en]] of Object.entries(references)) {
    const link = page.locator(`[data-metric-reference="${key}"]`);
    await expect(link).toBeVisible();
    await expect(link).toHaveText(locale === 'de' ? de : en);
    await expect(link).toHaveAttribute('href', `../guides/metrics/${locale}.html#${section}`);
    await expect(link).toHaveAttribute('target', '_blank');
  }
}

async function checkSandboxDraft(page, locale) {
  const german = locale === 'de';
  const word = german ? 'flur' : 'hall';
  const preset = german ? 'rough-draft' : 'rough-draft-en';
  const opening = german ? /^Mara hatte den Schlüssel/ : /^Mara had put the key/;
  const quotes = german ? ['„Hast du abgeschlossen?“', '„Ich habe den Schlüssel zweimal gedreht.“']
    : ['“Did you lock it?”', '“I turned the key twice.”'];
  await page.locator('#preset-draft').press('Enter');
  assert.equal(new URL(page.url()).searchParams.get('preset'), preset);
  const echo = page.locator('#echo-list').getByRole('button', {name: word + ' ×3', exact: true});
  await echo.press('Enter');
  await expect(echo).toHaveAttribute('aria-pressed', 'true');
  await expect(echo).toBeFocused();
  await expect(page.locator('#preview mark.focus-echo')).toHaveCount(3);
  await expect(page.locator('#preview .sticky-sent').first()).toHaveText(opening);
  await expect(page.locator('#preview .dlg-seg')).toHaveText(quotes);
  await expect(page.locator('#k-dlg')).toHaveText('17 %');
  await expect(page.locator('#preview mark.indirect')).toHaveText(german ? 'sagte, dass' : 'said that');
  const draft = await page.locator('#input').inputValue();
  await expect(page.locator('#preview')).toHaveText(draft);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang', locale);
  await expect(page.locator('#input')).toHaveValue(draft);
}

async function checkSandboxOverlappingHighlights(page) {
  const indirect = 'Er sagte, dass wir es in der Stadt gestern gesehen haben';
  const quotation = '"den alten Flur"';
  const quoteSentence = `In der Stadt haben wir ${quotation} auch gestern gesehen`;
  const passage = `${indirect}. ${indirect}. ${quoteSentence}. quot quot quot & <weiter>.`;
  await page.locator('#input').fill(passage);
  const preview = page.locator('#preview');
  const sticky = preview.locator('.sticky-sent');
  await expect(page.locator('#k-sticky')).toHaveText('3');
  await expect(page.locator('#k-indirect')).toHaveText('2');
  await expect(sticky).toHaveText([indirect, indirect, 'In der Stadt haben wir', quotation, 'auch gestern gesehen']);
  await expect(preview.locator('.dlg-seg > .sticky-sent')).toHaveText(quotation);
  await expect(sticky.locator('mark.indirect')).toHaveText(['sagte, dass', 'sagte, dass']);
  assert.equal(await preview.textContent(), passage, 'Layering highlights retains the original passage');
  assert.equal((await preview.locator('mark.echo').allTextContents()).filter(word => word === 'quot').length, 3,
    'Echo highlights match source words and leave escaped quotation marks intact');

  const stickyFilter = page.locator('#flt-sticky');
  const indirectFilter = page.locator('#flt-indirect');
  const indirectMark = sticky.locator('mark.indirect').first();
  const indirectColor = await indirectMark.evaluate(mark => getComputedStyle(mark).backgroundColor);
  await expect(sticky.first()).toHaveCSS('text-decoration-line', 'underline');
  await stickyFilter.click();
  await expect(sticky.first()).toHaveCSS('text-decoration-line', 'none');
  await expect(indirectMark).toHaveCSS('background-color', indirectColor);
  await indirectFilter.click();
  await expect(indirectMark).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await stickyFilter.click();
  await expect(sticky.first()).toHaveCSS('text-decoration-line', 'underline');
  await indirectFilter.click();
}

async function checkSandboxFileAndReport(page) {
  const input = page.locator('#input');
  const file = page.locator('#file-input');
  const status = page.locator('#file-status');
  const text = 'Mara keeps her draft.';
  await file.setInputFiles({name: 'draft.md', mimeType: 'text/markdown', buffer: Buffer.from(text)});
  await expect(input).toHaveValue(text);
  await file.setInputFiles({name: 'broken.txt', mimeType: 'text/plain', buffer: Buffer.from([255])});
  await expect(status).toContainText('UTF-8');
  await expect(input).toHaveValue(text);
  await file.setInputFiles({name: 'large.md', mimeType: 'text/markdown', buffer: Buffer.alloc(120_001, 'a')});
  await expect(status).toHaveText(/120[.,]000/);
  await expect(input).toHaveValue(text);

  await page.evaluate(() => {
    const read = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = function () {
      File.prototype.arrayBuffer = read;
      return new Promise(resolve => {
        window.finishWorkshopRead = async () => resolve(await read.call(this));
      });
    };
  });
  await file.setInputFiles({name: 'slow.txt', mimeType: 'text/plain', buffer: Buffer.from('Old file.')});
  await input.fill('Mara keeps these words.');
  await page.evaluate(() => window.finishWorkshopRead());
  await expect(input).toHaveValue('Mara keeps these words.');

  const report = await page.evaluate(() => {
    let copied;
    const previous = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
    Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
      writeText: async text => { copied = text; },
    }});
    try {
      const input = document.querySelector('#input');
      input.value = 'Mara keeps all six words here.';
      input.dispatchEvent(new Event('input'));
      document.querySelector('#copy-md-btn').click();
      return copied;
    } finally {
      if (previous) Object.defineProperty(navigator, 'clipboard', previous);
      else delete navigator.clipboard;
    }
  });
  assert.match(report, /(?:Words|Wörter): 6/);
  await page.evaluate(async () => {
    const previous = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
    let attempted;
    const attempt = new Promise(resolve => { attempted = resolve; });
    Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{
      writeText: async () => { attempted(); throw new Error('Clipboard denied'); },
    }});
    try {
      document.querySelector('#copy-md-btn').click();
      await attempt;
    } finally {
      if (previous) Object.defineProperty(navigator, 'clipboard', previous);
      else delete navigator.clipboard;
    }
  });
  await expect(page.locator('#copy-status')).toHaveText(/Clipboard access failed|Zwischenablage ist fehlgeschlagen/);
}

async function checkSandboxQuotationPairs(page) {
  const input = page.locator('#input');
  const preview = page.locator('#preview');
  const quote = page.locator('#k-dlg');
  const segments = ['"To the gate."', '„Bleib hier“', '“Stay here,”', '»Geh jetzt.«'];
  const passage = `${segments[0]} ${segments[1]}, sagte Mara. ${segments[2]} she said. ${segments[3]}`;
  await input.fill(passage);
  await expect(quote).toHaveText(/^69\s*%$/);
  const filter = page.locator('#direct-speech-btn');
  await filter.click();
  await expect(filter).toHaveAttribute('aria-pressed', 'true');
  await expect(preview.locator('.dlg-seg')).toHaveText(segments);
  assert.equal(await preview.textContent(), passage);
  await input.fill("I can't go. She can't stay. „Offen”");
  await expect(quote).toHaveText(/^0\s*%$/);
  await expect(preview.locator('.dlg-seg')).toHaveCount(0);
  await filter.click();
}

(async () => {
  let browser;
  // Chromium's native download requests bypass Playwright routing. Serve only
  // the staged local files so a download cannot escape to a public hostname.
  const staticRequests = [];
  const server = http.createServer((request, response) => {
    // Chromium can ask for its default tab icon outside page routing.
    if (request.method === 'GET' && request.url === '/favicon.ico') {
      response.writeHead(204);
      response.end();
      return;
    }
    staticRequests.push({method: request.method, path: request.url});
    const url = new URL(request.url, 'http://localhost');
    const relative = decodeURIComponent(url.pathname).replace(/^\/lixity\//, '');
    const file = path.resolve(root, relative);
    if (request.method !== 'GET' || !url.pathname.startsWith('/lixity/') ||
        !file.startsWith(root + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      response.writeHead(404); response.end(); return;
    }
    response.writeHead(200, {'Content-Type': {'.pdf': 'application/pdf', '.txt': 'text/plain',
      '.jpg': 'image/jpeg', '.png': 'image/png', '.mp4': 'video/mp4', '.wav': 'audio/wav', '.m4a': 'audio/mp4'}[path.extname(file)] || 'application/octet-stream'});
    response.end(fs.readFileSync(file));
  });
  try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    origin = 'http://127.0.0.1:' + server.address().port;
    // The report can restore a saved workspace view in the URL fragment.
    const isDemoReportURL = url => url.origin === origin && url.pathname === '/lixity/demo/report.html' && !url.search;
    browser = await launchChromium();
    const modes = fullMatrix
      ? [[true, 'light'], [false, 'light'], [true, 'dark'], [false, 'dark'], [true, 'light', true]]
      : [[true, 'light'], [false, 'light'], [true, 'dark', true]];
    const runMode = async ([javaScriptEnabled, colorScheme, hasTouch = false]) => {
      const context = await browser.newContext({javaScriptEnabled, colorScheme, hasTouch});
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
      await context.route('**/*', async route => {
        const request = route.request();
        const url = new URL(request.url());
        assert.equal(request.method(), 'GET', 'The public journey must make only static GET requests');
        assert.equal(url.origin, origin, 'The website never requests external map tiles or private APIs');
        assert.ok(url.pathname.startsWith('/lixity/'), 'The public journey must not call an API');
        const relative = decodeURIComponent(url.pathname).replace(/^\/lixity\//, '') || 'index.html';
        let file = path.resolve(root, relative);
        if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
        assert.ok(file.startsWith(root + path.sep));
        assert.ok(fs.existsSync(file), `Missing public asset ${relative}`);
        const contentType = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.pdf': 'application/pdf', '.mp4': 'video/mp4', '.wav': 'audio/wav', '.m4a': 'audio/mp4', '.webm': 'video/webm', '.webp': 'image/webp'}[path.extname(file)];
        await route.fulfill({contentType, body: readCachedAsset(file)});
      });
      try {
      for (const width of hasTouch ? [320] : [1440, 390, 320]) {
        await page.setViewportSize({width, height: 900});
        if (!hasTouch && width === 1440 && javaScriptEnabled && colorScheme === 'light') {
          await page.goto(origin + '/lixity/de/');
          await expect(page).toHaveURL(origin + '/lixity/index-de.html');
          await expect(page.locator('html')).toHaveAttribute('lang', 'de');
        }
        if (hasTouch && width === 320) {
          await page.emulateMedia({colorScheme: 'light'});
          await page.setViewportSize({width: 390, height: 844});
          await checkPublicDemoEntries(page, javaScriptEnabled, 390, hasTouch);
          await page.emulateMedia({colorScheme});
          await page.setViewportSize({width, height: 900});
        }
        if ((colorScheme === 'light' && !hasTouch && width === 1440) || (hasTouch && width === 320)) {
          await checkPublicDemoEntries(page, javaScriptEnabled, width, hasTouch);
        }
        for (const route of routes) {
          if (hasTouch && route !== 'demo/report.html') continue;
          if (!(javaScriptEnabled && colorScheme === 'light') && !fullMatrixRoutes.has(route)) continue;
          if (!route && javaScriptEnabled && colorScheme === 'light' && !hasTouch && width !== 390) {
            await checkLazyPreviewStability(page);
          }
          // The detailed workspace checks exercise the unannotated opening view.
          // The bare, annotated entry is checked separately in both languages.
          const entry = route === 'demo/report.html' ? route + '#view-analysis' : route;
          await page.goto(origin + '/lixity/' + entry);
          if (javaScriptEnabled && route.startsWith('guides/word-echo-')) {
            const language = path.basename(route, '.html').split('-').pop();
            await expect(page).toHaveURL(origin + '/lixity/' + demoReports[language] + '#workshop');
            await expect(page.locator('#writing-workshop')).toBeVisible();
            await expect(page.locator('#writing-workshop .workshop-picker option')).toHaveCount(17);
            continue;
          }
          assert.equal(await page.locator('h1').count(), 1);
          const headings = await page.locator('h1,h2,h3,h4,h5,h6').evaluateAll(nodes => nodes.map(node => Number(node.tagName[1])));
          headings.forEach((level, index) => {
            if (index) assert.ok(level <= headings[index - 1] + 1, `${route} skips a heading level`);
          });
          assert.deepEqual(await page.locator('main img').evaluateAll(nodes => nodes
            // A closed gallery has no image until a reader opens one of the source links.
            .filter(node => !node.matches('dialog#photo:not([open]) .viewer img:not([src]):not([srcset])'))
            .filter(node => !(Number(node.getAttribute('width')) > 0 && Number(node.getAttribute('height')) > 0))
            .map(node => node.getAttribute('src'))), [], `${route} has images without dimensions`);
          if (javaScriptEnabled && ['blog/edit-with-your-editor.html', 'blog/gemeinsam-lektorieren-de.html'].includes(route)) {
            await checkEditingGallery(page);
          }
          // Lazy images are measured after the user reaches them, not while
          // their intrinsic bytes are still unavailable below the viewport.
          for (const image of await page.locator('figure:is(.frame, .walkthrough, .article-media-card) img').all()) {
            if (!await image.evaluate(node => node.getClientRects().length > 0)) continue;
            await image.scrollIntoViewIfNeeded();
            await ensureImageDecoded(image);
          }
          const previews = await page.locator('figure:is(.frame, .walkthrough, .article-media-card) :is(img, video)').evaluateAll(nodes =>
            nodes.filter(node => node.getClientRects().length > 0).map(node => {
              const box = node.getBoundingClientRect();
              return {source: node.getAttribute('src') || node.getAttribute('poster'),
                width: box.width, height: box.height, left: box.left, right: box.right,
                containerWidth: node.closest("figure").clientWidth,
                aspect: Number(node.getAttribute('width')) / Number(node.getAttribute('height')),
                fit: getComputedStyle(node).objectFit,
                detail: node.closest("figure").classList.contains('article-media-card'),
                detailHeight: Math.min(26 * parseFloat(getComputedStyle(document.documentElement).fontSize), innerHeight * .6),
                fullSize: node.tagName !== 'IMG' || node.closest('a')?.getAttribute('href') === node.getAttribute('src')};
            }));
          for (const preview of previews) {
            assert.ok(preview.width > 0 && preview.height > 0 && preview.left >= -1 &&
              preview.right <= width + 1 && preview.width <= preview.containerWidth + 1,
              `${route}: product preview stays within the page and figure: ${JSON.stringify(preview)}`);
            assert.ok(Math.abs(preview.width / preview.height - preview.aspect) < .01 || preview.fit === 'contain',
              `${route}: the complete image fits without cropping or stretching: ${JSON.stringify(preview)}`);
            assert.equal(preview.fullSize, true, `${route}: screenshot keeps a native full-size link`);
            if (preview.aspect < 1) assert.ok(preview.detail, `${route}: portrait previews use the detail card`);
            if (preview.detail) {
              assert.ok(preview.height <= preview.detailHeight + 1 &&
                Math.abs(preview.width / preview.height - preview.aspect) < .02,
              `${route}: detail previews stay compact and keep their proportions: ${JSON.stringify(preview)}`);
            }
          }
          assert.ok(await page.locator('.blog-card-media img').evaluateAll(images => images.every(image =>
            Math.abs(image.getBoundingClientRect().height - image.parentElement.clientHeight) <= 1)),
          `${route}: article thumbnails fill their preview boxes`);
          if (previews.length) await page.evaluate(() => window.scrollTo({top: 0, behavior: 'instant'}));
          assert.ok((await page.title()).length > 10);
          // Plain reports retain lazy paragraph payloads; the interactive demo
          // mounts continuous prose. Content pages need a readable article.
          const dashboard = demoReportRoutes.has(route) || route.startsWith('examples/');
          const publication = publicationRoutes.has(route) || publicationAnalysisRoutes.has(route) ||
            deDemoPublicationRoutes.has(route) || deDemoAnalysisRoutes.has(route);
          const metricReference = metricReferenceRoutes.has(route);
          if (route === 'guides/first-look-de.html' && width === 320) {
            const resized = await page.locator('.guide > p').first().evaluate(prose => {
              const root = document.documentElement;
              const previous = root.style.fontSize;
              const ordinary = parseFloat(getComputedStyle(prose).fontSize);
              root.style.fontSize = '200%';
              try {
                return {
                  scale: parseFloat(getComputedStyle(prose).fontSize) / ordinary,
                  fits: root.scrollWidth <= innerWidth,
                };
              } finally {
                root.style.fontSize = previous;
              }
            });
            assert.deepEqual(resized, {scale: 2, fits: true}, 'Guide prose follows text size without horizontal overflow');
          }
          if (route === 'sandbox/index.html') {
            await expect(page.locator('.site-header .brand img')).toBeVisible();
            await expect(page.locator('.site-breadcrumbs [aria-current="page"]')).toHaveText(javaScriptEnabled ? /Schreibwerkstatt|Writing workshop/ : 'Sandbox');
            const suffix = await page.locator('html').getAttribute('lang') === 'de' ? '-de' : '';
            await checkSiteNavigation(page, route);
            await expect(page.locator('#sandbox-install')).toHaveAttribute('href', `../guides/installation${suffix}.html#desktop`);
            await expect(page.locator('#content .metric-context-comparison')).toHaveCount(3);
            if (!javaScriptEnabled) await expect(page.locator('#themeToggle')).toBeHidden();
            await checkSandboxReferences(page, await page.locator('html').getAttribute('lang'));
          }
          if (route === 'sandbox/index.html' && javaScriptEnabled) {
            await expect(page.locator('#direct-speech-btn')).toBeVisible();
            await expect(page.locator('#k-sticky')).toBeVisible();
            await expect(page.locator('#lead')).toContainText(/Vergleiche zwei Fassungen|Compare two versions/);
            await expect(page.locator('#l-asl')).toHaveText(/Wörter pro Satz im Schnitt|Average words per sentence/);
            await expect(page.locator('#k-entropy')).toBeHidden();
            await page.locator('#more-title').click();
            await expect(page.locator('#k-entropy')).toBeVisible();
            await page.locator('#more-title').click();
            const german = await page.locator('html').getAttribute('lang') === 'de';
            await expect(page.locator('#k-words')).toHaveText(german ? '42' : '31');
            await page.locator('#revision-shorter').press('Enter');
            await expect(page.locator('#k-words')).toHaveText(german ? '15' : '12');
            await expect(page.locator('#revision-status')).toHaveText(german ? /15/ : /12/);
            await expect(page.locator('#input')).toHaveValue(german ? /Erst jetzt fragte sie sich/ : 'Only then did she wonder why he had left the line blank.');
            await page.reload();
            await expect(page.locator('#k-words')).toHaveText(german ? '15' : '12');
            await page.locator('#revision-original').press('Enter');
            await expect(page.locator('#k-words')).toHaveText(german ? '42' : '31');
            await expect(page.locator('#revision-next')).toHaveAttribute('href', /first-look(?:-de)?[.]html#(?:passage|beleg)$/);
            await checkSandboxDraft(page, await page.locator('html').getAttribute('lang'));
            await checkSandboxOverlappingHighlights(page);
            const passage = 'In der Stadt haben wir ihn gestern gesehen. In der Stadt haben wir ihn gesehen.';
            await page.locator('#input').fill(passage);
            await expect(page.locator('#k-sticky')).toHaveText('1');
            await expect(page.locator('#preview .sticky-sent')).toHaveText('In der Stadt haben wir ihn gestern gesehen');
            const language = await page.locator('html').getAttribute('lang');
            const switchedLanguage = language === 'de' ? 'en' : 'de';
            const themeControl = page.locator('#themeToggle');
            await expect(themeControl).toBeVisible();
            const previousTheme = await page.locator('html').getAttribute('data-theme');
            await themeControl.click();
            const selectedTheme = await page.locator('html').getAttribute('data-theme');
            assert.notEqual(selectedTheme, previousTheme);
            await page.locator('#lang-toggle').selectOption(switchedLanguage);
            await expect(page.locator('html')).toHaveAttribute('lang', switchedLanguage);
            await checkSiteNavigation(page, route);
            await expect(page.locator('#nav-demo')).toHaveAttribute('hreflang', switchedLanguage);
            await expect(themeControl).toHaveText(switchedLanguage === 'de' ? /^Darstellung:/ : /^Theme:/);
            await expect(page.locator('html')).toHaveAttribute('data-theme', selectedTheme);
            await themeControl.click();
            await themeControl.click();
            await expect(page.locator('html')).toHaveAttribute('data-theme', previousTheme);
            await checkSandboxReferences(page, switchedLanguage);
            const [guide] = await Promise.all([page.waitForEvent('popup'),
              page.locator('[data-metric-reference="sticky"]').click()]);
            try {
              await expect(guide).toHaveURL(origin + `/lixity/guides/metrics/${switchedLanguage}.html#measure-sticky`);
              await expect(guide.locator('#measure-sticky:target')).toBeVisible();
              assert.equal(await guide.evaluate(() => window.opener), null);
              await expect(page.locator('#input')).toHaveValue(passage);
            } finally {
              await guide.close();
            }
            await checkSandboxQuotationPairs(page);
            await checkSandboxFileAndReport(page);
          }
          if (metricReference) {
            await expect(page.locator('html')).toHaveAttribute('lang', path.basename(route, '.html'));
            await expect(page.locator('script')).toHaveCount(0);
            const section = page.locator('nav a[href="#sticky"]');
            await section.focus();
            await page.keyboard.press('Enter');
            await expect(page.locator('#sticky:target')).toBeVisible();
          } else if (!dashboard && !publication && route !== 'sandbox/index.html') {
            const themeControl = page.locator('#themeToggle');
            if (javaScriptEnabled) await expect(themeControl).toBeVisible();
            else await expect(themeControl).toBeHidden();
            if (route === 'guides/first-look-de.html') {
              await expect(page.locator('html')).toHaveAttribute('lang', 'de');
              await expect(page.getByRole('link', {name: 'Vollständigen Arbeitsbereich öffnen'}))
                .toHaveAttribute('href', '../demo/de/report.html');
              const ownDraft = page.getByRole('region', {name: 'Mit einem eigenen Manuskript arbeiten'});
              const download = ownDraft.locator('a[href="installation-de.html#desktop"]');
              await expect(download).toBeVisible();
              await page.locator('#weitere-anleitungen > summary').click();
              await expect(page.getByRole('link', {name: 'Englische Demo (Warehouse 4)', exact: true}))
                .toHaveAttribute('hreflang', 'en');
              await expect(page.locator('a[hreflang=en][href="first-look.html"]')).toBeVisible();
              if (javaScriptEnabled) {
                const themeName = /Darstellung: (Hell|Dunkel|System)/;
                await expect(themeControl).toHaveAccessibleName(themeName);
                const initialTheme = await page.locator('html').getAttribute('data-theme');
                for (let index = 0; index < 3; index++) {
                  await themeControl.click();
                  await expect(themeControl).toHaveAccessibleName(themeName);
                }
                await expect(page.locator('html')).toHaveAttribute('data-theme', initialTheme);
              }
            }
          }
          if (dashboard) {
            assert.ok(await page.locator('.chapter').count() > 0, `${route} renders chapters`);
            assert.ok(await page.locator('.chip').count() > 0, `${route} renders paragraph chips`);
          } else if (publicationAnalysisRoutes.has(route) || deDemoAnalysisRoutes.has(route)) {
            await expect(page.locator('body')).toHaveAttribute('data-read-only', 'true');
            assert.ok(await page.locator('#analysis-section-chapters .reader-analysis-chapter').count() > 0,
              `${route} renders chapter analysis`);
          } else if (['guides/first-look.html', 'guides/first-look-de.html'].includes(route)) {
            await expect(page.locator('#try-receipt')).toBeVisible();
            await expect(page.locator('.demo-view-list a')).toHaveCount(3);
          } else if (!publication) {
            assert.ok((await page.locator('main').innerText()).length > 1000,
              `${route} has too little visible text`);
          }
          assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'), canonicalBase + route);
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${route} overflows at ${width}px`);
          if (route === 'guides/installation-de.html') {
            await expect(page.locator('html')).toHaveAttribute('lang', 'de');
            await expect(page.locator('#install')).toHaveText('Lixity im lokalen Browser einrichten');
            await expect(page.locator('#desktop .desktop-download-actions a').first()).toContainText('Herunterladen');
            const check = page.locator('#installer-check');
            if (javaScriptEnabled) {
              await expect(check).toBeVisible();
              await check.locator('input').setInputFiles({
                name: 'wrong-size.exe', mimeType: 'application/octet-stream', buffer: Buffer.from('not an installer'),
              });
              await expect(check.getByRole('status')).toContainText('Die Dateigröße passt zu keinem Installer');
            } else {
              await expect(check).toBeHidden();
            }
          }
          if (['guides/installation.html', 'guides/installation-de.html'].includes(route)) {
            const markWidth = await page.locator('.install-heading img').evaluate(img => img.getBoundingClientRect().width);
            assert.ok(markWidth >= 40 && markWidth <= 64, `The installation mark stays icon-sized at ${width}px`);
          }
          const overflowingCells = await page.locator('.guide table td, .guide table th').evaluateAll(cells =>
            cells.filter(cell => cell.scrollWidth > cell.clientWidth + 1).map(cell => cell.textContent));
          assert.deepEqual(overflowingCells, [], `${route}: guide table text must stay inside its own column at ${width}px`);
          if (route !== 'sandbox/index.html' && !metricReference) {
            await checkReturnNavigation(page, route,
              colorScheme === 'light' && width !== 390 && returnJourneyRoutes.has(route));
          }
          if (javaScriptEnabled && colorScheme === 'light' && width !== 390 &&
              (route === '' || route === 'guides/first-look.html' || route === 'guides/first-look-de.html' || (route === 'demo/report.html' && width === 320))) {
            await maybeScreenshot(page, {path: path.join(artifacts, `navigation-${route ? path.basename(route, '.html') : 'home'}-${width}-light.png`)});
          }
          if (width === 320 && ['guides/interpretation.html', 'guides/research-pdf.html', 'guides/manuscript-analysis-tools.html'].includes(route)) {
            for (const table of await page.locator('.feature-table-wrapper').all()) {
              assert.ok(await table.evaluate(element => element.scrollWidth > element.clientWidth), 'Wide reference tables scroll inside the page');
              assert.ok(await table.locator('th').first().evaluate(element => element.getBoundingClientRect().width >= 120), 'Table columns remain readable on mobile');
              await table.scrollIntoViewIfNeeded();
              await table.focus();
              await page.keyboard.press('ArrowRight');
              await expect.poll(() => table.evaluate(element => element.scrollLeft), {
                message: 'Focused tables scroll with the keyboard even when page scripts are disabled',
              }).toBeGreaterThan(0);
            }
            await page.locator('h1').scrollIntoViewIfNeeded();
          }
          if (route === 'guides/interpretation.html') {
            await page.locator('a[href="first-look.html#passage"]').click();
            await expect(page).toHaveURL(/first-look\.html#passage$/);
            await page.goto(origin + '/lixity/' + route);
          }
          if (route === 'guides/research-pdf.html') {
            await page.locator('.guide-toc a[href="#search"]').click();
            await expect(page).toHaveURL(/#search$/);
            await page.locator('h1').scrollIntoViewIfNeeded();
          }
          if (homeRoutes.has(route)) {
            const locale = route ? route.slice(6, 8) : 'en';
            await expect(page.locator('html')).toHaveAttribute('lang', locale);
            const sandboxLanguage = locale;
            await expect(page.locator('.hero-cta a.primary')).toHaveAttribute('href', '#recover');
            await expect(page.locator('#example-cta')).toHaveAttribute('href', demoReports[locale]);
            await expect(page.locator('#example-cta')).toHaveAttribute('hreflang', locale);
            await expect(page.locator(`#research-workspace a[href="${demoReports[locale]}#research-manager"]`))
              .toHaveAttribute('hreflang', locale);
            await expect(page.locator('#fontane-exercise')).toHaveAttribute('href',
              `sandbox/index.html?lang=${sandboxLanguage}&preset=effi-briest`);
            assert.deepEqual(await page.locator('.hero-cta a').evaluateAll(links =>
              links.filter(link => link.scrollWidth > link.clientWidth + 1 ||
                link.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
                .map(link => link.textContent)), [], `${route || 'home'} keeps navigation and action labels visible at ${width}px`);
            await expect(page.locator('#sandbox #try-passage')).toHaveAttribute('href', 'sandbox/index.html?lang=' + sandboxLanguage +
              '&practice=' + locale + '-' + require('../../scripts/workshop.json').homePractice);
            await expect(page.locator('#examples')).toHaveAttribute('href', '#product-tour-preview');
            const installGuide = locale === 'de' ? 'installation-de.html' : 'installation.html';
            await expect(page.locator('#installation a.primary')).toHaveAttribute('href', `guides/${installGuide}#desktop`);
            await expect(page.locator('.language-picker nav a')).toHaveCount(7);
            await expect(page.locator('head link[hreflang]')).toHaveCount(8);
            await expect(page.locator('.language-picker nav a[aria-current=page]')).toHaveAttribute('lang', locale);
            const picker = page.locator('.language-picker');
            await picker.locator('summary').focus();
            await page.keyboard.press('Enter');
            await expect(picker.locator('nav')).toBeVisible();
            await picker.locator('a[hreflang=de]').click();
            await expect(page).toHaveURL(origin + '/lixity/index-de.html');
            await expect(page.locator('h1')).toHaveText(germanHeadline, {useInnerText: true});
            await page.goto(origin + '/lixity/' + route);
            const video = page.locator('.product-preview video');
            const portrait = locale === 'en' && width <= page.viewportSize().height;
            if (portrait && javaScriptEnabled) await video.scrollIntoViewIfNeeded();
            const posterStem = locale !== 'en' ? `product-tour-${locale}.webp`
              : javaScriptEnabled && portrait ? 'product-tour-portrait.png' : 'product-tour.webp';
            await expect(video).toHaveAttribute(
              'poster',
              new RegExp(`^videos/${posterStem.replace(/\./g, '\\.')}\\?v=[0-9a-f]{12}$`),
            );
            await expect(video).toHaveAttribute('preload', 'none');
            await expect.poll(() => video.evaluate(el => el.clientWidth / el.clientHeight))
              .toBeCloseTo(portrait ? 9 / 16 : 8 / 5, 2);
            const cues = page.locator('#tour-transcript li');
            const scenes = (locale === 'en' ? tourTiming : localizedTourTiming).scenes;
            await expect(cues).toHaveCount(scenes.length);
            assert.deepEqual(await cues.evaluateAll(nodes => nodes.map(node => Number(node.dataset.start))),
              scenes.map(scene => scene.start));
            await page.locator('#impressum > summary').click();
            await expect(page.locator('#impressum address')).toContainText('ROST Services GmbH');
            await page.locator('#impressum > summary').click();
            await page.locator('h1').scrollIntoViewIfNeeded();
          }
          await maybeScreenshot(page, {path: path.join(artifacts, `${route ? path.basename(route, '.html') : 'home'}-${width}-${colorScheme}${javaScriptEnabled ? '' : '-js-off'}.png`), fullPage: route === '' || route === 'guides/first-look.html'});
          if (route === 'demo/report.html') await checkDemoWorkspace(page, javaScriptEnabled, width, colorScheme);
          if (publicationRoutes.has(route)) await checkPublicationExample(page, route, javaScriptEnabled, width, colorScheme);
        }
        await page.goto(origin + '/lixity/');
        await page.locator('.site-header a[href="#installation"]').focus();
        await page.keyboard.press('Enter');
        await expect(page).toHaveURL(origin + '/lixity/#installation');
        await expect(page.locator('#installation h2')).toBeInViewport();
        await page.locator('#download-cta').click();
        await expect(page, 'An eager visitor can reach installation from the hero')
          .toHaveURL(origin + '/lixity/guides/installation.html#desktop');
        const downloads = page.locator('#desktop');
        await expect(page.locator('#desktop:target')).toHaveCount(1);
        await expect(downloads.getByRole('heading', {name: 'Desktop preview downloads'})).toBeInViewport();
        const firstDownload = downloads.locator('.desktop-download-actions a').first();
        await expect(firstDownload).toBeInViewport();
        assert.ok(await firstDownload.evaluate(link => link.getBoundingClientRect().top < 230),
          'The desktop link opens at the download controls even on narrow screens');
        const platformLinks = downloads.getByRole('navigation', {name: 'Desktop installation by operating system'});
        await expect(page.locator('.install-heading img')).toBeVisible();
        assert.equal(await page.locator('.install-heading img').evaluate(img => img.naturalWidth > 0), true);
        for (const [label, anchor] of [['Mac', 'macos'], ['Windows', 'windows'], ['Linux', 'linux']]) {
          await platformLinks.getByRole('link', {name: label, exact: true}).click();
          await expect(page).toHaveURL(origin + '/lixity/guides/installation.html#' + anchor);
          await expect(page.locator('#' + anchor)).toBeInViewport();
        }
        await page.goto(origin + '/lixity/');
        await page.locator('#example-cta').focus();
        await page.keyboard.press('Enter');
        await expect(page).toHaveURL(isDemoReportURL);
        await page.goto(origin + '/lixity/');
        await page.locator('#exercise-cta').click();
        await expect(page.locator('#recover:target')).toBeInViewport();
        const recover = page.locator('#recover');
        await expect(recover.locator('ins')).toBeHidden();
        await recover.locator('summary').press('Enter');
        await expect(recover.locator('ins')).toBeVisible();
        await expect(recover.locator('.recovery-reason')).toBeVisible();
        await recover.locator('summary').press('Space');
        await expect(recover.locator('ins')).toBeHidden();
        await recover.locator('a').click();
        if (javaScriptEnabled) await expect(page.locator('.workshop-picker')).toHaveValue('plates');
        else await expect(page.locator('#plates:target')).toBeVisible();
        await page.goto(origin + '/lixity/');
        await page.locator('#scene-cta').click();
        await expect(page).toHaveURL(origin + '/lixity/guides/first-look.html#receipt');
        await expect(page.locator('#try-receipt')).toBeVisible();
        await page.goto(origin + '/lixity/');
        await page.locator('#examples').click();
        await expect(page).toHaveURL(origin + '/lixity/#product-tour-preview');
        await expect(page.locator('#product-tour-preview')).toBeInViewport();
        if (javaScriptEnabled && colorScheme === 'light' && !hasTouch && width !== 320) {
          await checkHomepageTourPlayback(page, width <= page.viewportSize().height);
        }
        await page.locator('#guides a[href="guides/first-look.html"]').click();
        await expect(page, 'Written guidance remains available in documentation')
          .toHaveURL(origin + '/lixity/guides/first-look.html');
        await page.locator('.demo-view-list').getByRole('link', {name: 'Open the full workspace', exact: true}).click();
        await expect(page).toHaveURL(isDemoReportURL);
        await page.locator('#example-context > summary').click();
        await page.locator('#example-context a[href="../guides/first-look.html"]').click();
        await expect(page, 'The report returns to the walkthrough').toHaveURL(origin + '/lixity/guides/first-look.html');
        await page.locator('.site-breadcrumbs a[href="../#guides"]').click();
        await expect(page).toHaveURL(origin + '/lixity/#guides');
        await expect(page.locator('#guides h2').first()).toBeInViewport();
        await returnToTop(page, 'Guides parent');
        await page.locator('.site-header .brand[href="./"]').click();
        await expect(page).toHaveURL(origin + '/lixity/');
        await page.locator('#examples').click();
        await expect(page).toHaveURL(origin + '/lixity/#product-tour-preview');
        await page.locator('.tour-explore[href="guides/first-look.html#receipt"]').click();
        await expect(page, 'The tour opens the same guided example')
          .toHaveURL(origin + '/lixity/guides/first-look.html#receipt');
        await expect(page.locator('#receipt')).toBeInViewport();
        await page.locator('.demo-view-list').getByRole('link', {name: 'Open the full workspace', exact: true}).click();
        await expect(page, 'The instructions open the full, read-only example').toHaveURL(isDemoReportURL);
        await expect(page.locator('h1')).toHaveText(demoTitle);
        await page.locator('#example-context > summary').click();
        await page.locator('#example-context a[href="../"]').click();
        await expect(page).toHaveURL(origin + '/lixity/');
        if (javaScriptEnabled) {
          await page.locator('#themeToggle').click();
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
        }
        await page.locator('#guides a[href="guides/research-pdf.html"]').click();
        await expect(page).toHaveURL(origin + '/lixity/guides/research-pdf.html');
        if (javaScriptEnabled) {
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
          await page.reload();
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
        }
        await page.locator('.site-header .site-nav a[href="../#guides"]').click();
        await expect(page).toHaveURL(origin + '/lixity/#guides');
        await page.locator('#guides a[href="guides/interpretation.html"]').click();
        await expect(page).toHaveURL(origin + '/lixity/guides/interpretation.html');
        if (javaScriptEnabled) {
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
          await page.locator('.site-header .brand, .site-return a[href="../"]').first().click();
          await expect(page).toHaveURL(origin + '/lixity/');
          await page.locator('#themeToggle').click();
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
          await page.locator('#themeToggle').click();
          await expect(page.locator('html')).toHaveAttribute('data-theme', 'auto');
          await page.evaluate(() => localStorage.removeItem('lixity-theme'));
        }
        // Topic headings group the articles. Follow the first title and return via its breadcrumb.
        await page.locator('.site-header #nav-articles').click();
        await expect(page).toHaveURL(origin + '/lixity/blog/index.html');
        const firstArticle = page.locator('article h3 a').first();
        const articleURL = new URL(await firstArticle.getAttribute('href'), page.url());
        await firstArticle.click();
        await expect(page).toHaveURL(articleURL.href);
        assert.equal(await page.locator('link[rel="canonical"]').getAttribute('href'),
          canonicalBase + articleURL.pathname.slice('/lixity/'.length), 'Canonical URL matches the published page');
        await page.locator('.site-breadcrumbs a[href="index.html"]').click();
        await expect(page).toHaveURL(origin + '/lixity/blog/index.html');
        await expect(page.locator('article h3 a').first()).toHaveAttribute('href', path.basename(articleURL.pathname));
        await page.locator('.site-header .brand, .site-return a[href="../"]').first().click();
        await expect(page).toHaveURL(origin + '/lixity/');
      }
      if (colorScheme === 'light') await checkLegacyResearchURL(page, javaScriptEnabled);
      assert.deepEqual(errors, []);
      assert.deepEqual(staticRequests.filter(request => request.method !== 'GET' || !request.path.startsWith('/lixity/')), [],
        'Native downloads use only the disposable local static server');
      } catch (error) {
        const tag = `${javaScriptEnabled ? 'js-on' : 'js-off'}-${colorScheme}${hasTouch ? '-touch' : ''}`;
        await page.screenshot({path: path.join(artifacts, `failure-${tag}.png`)}).catch(() => {});
        throw error;
      } finally {
        await context.close();
      }
    };
    // These journeys exercise focus and visibility in the same browser.
    // Opening another mode can hide the active page and close its evidence card.
    for (const mode of modes) await runMode(mode);
    console.log(`Public docs: ${routes.length} selected HTML pages at desktop/390/320, representative surfaces in light/dark and JS on/off, static GET-only navigation, one six-chapter demo Analysis/Research state roundtrip with evidence/quote and PDF links, legacy research redirect, case-study rendering, keyboard/focus/console passed. Screenshots: ${artifacts}`);
  } finally {
    try { if (browser) await browser.close(); }
    finally { await new Promise(resolve => server.close(resolve)); }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
