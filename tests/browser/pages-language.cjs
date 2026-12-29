const {checkSelectInset} = require('./support/select-inset.cjs');
// Exercise real generated pages: suggestions must never replace explicit URLs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const os = require('node:os');
const {publicDemoReports, stagePages} = require('./support/staged-pages.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-pages-language-'));
const captureScreenshots = process.env.LIXITY_BROWSER_CAPTURE === '1';
const assetCache = new Map();
const UNCACHED_EXTENSIONS = new Set(['.mp4', '.webm', '.wav']);
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml',
  '.webp': 'image/webp', '.mp4': 'video/mp4', '.webm': 'video/webm',
  '.wav': 'audio/wav', '.vtt': 'text/vtt; charset=utf-8', '.pdf': 'application/pdf',
};
function readCachedAsset(file) {
  const ext = path.extname(file);
  if (UNCACHED_EXTENSIONS.has(ext)) return fs.readFileSync(file);
  let bytes = assetCache.get(file);
  if (!bytes) {
    bytes = fs.readFileSync(file);
    assetCache.set(file, bytes);
  }
  return bytes;
}
const docs = stagePages();
const demoReports = publicDemoReports();
const origin = 'https://pages.example';
const homeWidths = [
  {width: 320, height: 568, hasTouch: true},
  {width: 1440, height: 900},
];
const extraHomeWidths = [
  {width: 390, height: 844, hasTouch: true},
  {width: 768, height: 1024, hasTouch: true},
  {width: 1024, height: 768},
  {width: 2560, height: 1440},
];

async function checkHomeGeometry(page, description) {
  const geometryIssues = await page.evaluate(() => {
    const issues = [];
    if (document.documentElement.scrollWidth > innerWidth) issues.push('page');
    const header = document.querySelector('.header-inner').getBoundingClientRect();
    const hero = document.querySelector('.home-hero');
    const heroBounds = hero.getBoundingClientRect();
    const heroStyle = getComputedStyle(hero);
    const contentLeft = heroBounds.left + parseFloat(heroStyle.paddingLeft);
    const contentRight = heroBounds.right - parseFloat(heroStyle.paddingRight);
    if (Math.abs(header.left - contentLeft) > 1 || Math.abs(header.right - contentRight) > 1) {
      issues.push('homepage gutters');
    }
    for (const selector of ['#scene', '#research-workspace']) {
      const link = document.querySelector(selector + ' .site-media-link');
      const image = link?.querySelector('img');
      if (!image || link.href !== image.src) {
        issues.push(selector + ' full-size screenshot link');
        continue;
      }
      const {height} = image.getBoundingClientRect();
      if (!height || height > Math.ceil(innerHeight * 0.68) || getComputedStyle(image).objectFit !== 'contain') {
        issues.push(selector + ' screenshot fit');
      }
    }
    const actionable = '.header-inner .brand, .site-nav a, .language-picker summary, .header-inner button, .hero-cta a';
    const actions = [...document.querySelectorAll(actionable)].filter(element => element.getClientRects().length);
    const controls = [
      ...actions,
      ...document.querySelectorAll('.language-picker[open] nav, .language-picker[open] a, .home-intro h1'),
    ];
    for (const element of controls) {
      const {left, right} = element.getBoundingClientRect();
      if (left < -1 || right > innerWidth + 1 || element.scrollWidth > element.clientWidth + 1) {
        issues.push(element.textContent.trim());
      }
    }
    const actionBoxes = actions.map(element => element.getBoundingClientRect());
    for (const [index, a] of actionBoxes.entries()) {
      const overlap = actionBoxes.slice(index + 1).some(b =>
        Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
        Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1);
      if (overlap) issues.push(`overlap at ${actions[index].textContent.trim()}`);
    }
    return issues;
  });
  assert.deepEqual(geometryIssues, [], `Clipping or overlapping controls in ${description}`);
}

async function checkSupportContact(page) {
  await expect(page).toHaveURL(`${origin}/lixity/guides/support.html`);
  const contact = page.getByRole('link', {name: 'info@rost-services.de'});
  await expect(contact).toBeVisible();
  await expect(contact).toHaveAttribute('href', 'mailto:info@rost-services.de');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
}

async function expectVisibleFocus(target) {
  await expect(target).toBeFocused();
  await expect.poll(() => target.evaluate(node => {
    // Inline links can wrap. The center of the union can fall between lines.
    return Array.from(node.getClientRects()).some(rect =>
      node.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2)));
  })).toBe(true);
}

async function checkHeroImage(page, theme, language = 'en') {
  const image = page.locator('.hero-film img');
  const locale = language === 'en' ? '' : '-' + language;
  const expected = new RegExp(`^/lixity/screenshots/dashboard-${theme}${locale}(?:-\\d+)?\\.(?:webp|png)$`);
  await expect.poll(() => image.evaluate(node => {
    if (!node.complete || !node.naturalWidth) return '';
    return new URL(node.currentSrc).pathname;
  })).toMatch(expected);
}

(async () => {
  const browser = await launchChromium();
  async function open({languages = ['de-DE', 'en'], saved, blocked = false, javaScriptEnabled = true, route = 'index.html', width = 390, height = 900, hasTouch = false, colorScheme = 'light'} = {}) {
    const context = await browser.newContext({javaScriptEnabled, hasTouch, colorScheme, viewport: {width, height}});
    await context.addInitScript(({languages, saved, blocked}) => {
      Object.defineProperty(navigator, 'languages', {get: () => languages});
      if (saved && !localStorage.getItem('lixity-site-language')) localStorage.setItem('lixity-site-language', saved);
      if (blocked) Object.defineProperty(window, 'localStorage', {get() {throw new Error('Storage blocked');}});
    }, {languages, saved, blocked});
    await context.route('**/*', async intercepted => {
      const url = new URL(intercepted.request().url());
      assert.equal(url.origin, origin, 'Language selection makes no external requests');
      const file = path.join(docs, url.pathname.replace(/^\/lixity\//, '') || 'index.html');
      const contentType = MIME_TYPES[path.extname(file)] || 'application/octet-stream';
      await intercepted.fulfill({contentType, body: readCachedAsset(file)});
    });
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(`${origin}/lixity/${route}`);
    return {context, page, errors};
  }
  try {
    for (const language of ['de', 'en']) {
      const route = 'blog/sentence-rhythm' + (language === 'de' ? '-de' : '') + '.html';
      const {page, context} = await open({route, width: 320});
      try {
        const choices = page.locator('a[href*="practice="]');
        await expect(choices).toHaveCount(2);
        for (const side of [0, 1]) {
          await choices.nth(side).click();
          const input = page.locator('#input');
          const buttons = [page.locator('#revision-original'), page.locator('#revision-shorter')];
          await expect(buttons[side]).toHaveAttribute('aria-pressed', 'true');
          const original = await input.inputValue();
          assert.ok(original.includes((language === 'de' ? 'Kaffee' : 'Sunday') + (side ? '.' : ',')));
          await input.fill(original + ' LOCAL_EDIT');
          await buttons[1 - side].click();
          await expect(input).not.toHaveValue(/LOCAL_EDIT/);
          await buttons[side].click();
          await expect(input).toHaveValue(original + ' LOCAL_EDIT');
          assert.ok(!page.url().includes('LOCAL_EDIT'));
          await page.locator('#revision-next').click();
          await expect(page).toHaveURL(origin + '/lixity/' + route + '#compare');
        }
      } finally { await context.close(); }
    }
    const catalog = require('../../scripts/workshop.json');
    const pairs = catalog.exercises.filter(item => item.kind === 'pair');
    for (const language of Object.keys(demoReports)) {
      const route = catalog.page.replace('{language}', language);
      for (const {width, height} of homeWidths) {
        const {page, context, errors} = await open({route, width, height, blocked: true,
          colorScheme: width === 320 ? 'dark' : 'light'});
        try {
          const dialog = page.locator('#writing-workshop');
          await expect(dialog).toBeVisible();
          await expect(page).toHaveURL(origin + '/lixity/' + demoReports[language] + '#workshop');
          const lessons = require('../../src/lixity/ui/assets/workshop.json')[language].exercises;
          assert.deepEqual(lessons.slice(-4).map(lesson => lesson.id), ['plates', 'ticket', 'stairs', 'key']);
          const picker = dialog.locator('.workshop-picker');
          const a = dialog.locator('#workshop-a-text');
          const b = dialog.locator('#workshop-b-text');
          const sideA = dialog.locator('.workshop-switch [aria-controls="workshop-a"]');
          const sideB = dialog.locator('.workshop-switch [aria-controls="workshop-b"]');
          const keepA = dialog.locator('#workshop-a button[aria-pressed]');
          const keepB = dialog.locator('#workshop-b button[aria-pressed]');
          const desktop = dialog.locator('#workshop-desktop-link');
          const marks = dialog.locator('.workshop-marks input');
          await expect(picker).toBeVisible();
          await expect(picker).toHaveAccessibleName(/\S/);
          await expect(picker.locator('option')).toHaveCount(17);
          await expect(picker).toHaveValue('repetition');
          await expect(picker).toBeFocused();
          await expect(desktop).toBeHidden();
          if (width === 320) {
            await expect(picker).toBeInViewport({ratio: 1});
            await expect(sideA).toBeInViewport({ratio: 1});
            await expect(sideB).toBeInViewport({ratio: 1});
            await expect(a).toBeInViewport({ratio: 0.25});
            await expect(b).toBeHidden();
          }
          if (language === 'en' && width === 1440) {
            await page.setViewportSize({width: 1024, height: 768});
            await picker.focus();
            await expectVisibleFocus(picker);
            await page.setViewportSize({width: 1025, height: 768});
            await expectVisibleFocus(picker);
            await page.setViewportSize({width: 1024, height: 768});
            await expectVisibleFocus(picker);
            await page.setViewportSize({width, height});
          }
          await marks.check();
          await expect(dialog.locator('#workshop-a mark')).toHaveCount(3);
          await expect(dialog.locator('#workshop-b mark')).toHaveCount(2);
          if (language === 'en' && width === 320) {
            await marks.uncheck();
            await sideB.click();
            const original = await b.inputValue();
            const edited = original + '\nA private draft line.';
            await b.fill(edited);
            await marks.check();
            await expect(dialog.locator('#workshop-b mark')).toHaveCount(2);
            await page.evaluate(() => {
              Object.defineProperty(navigator, 'clipboard', {
                value: {async writeText(value) { window.copiedWorkshopText = value; }},
              });
            });
            const copy = dialog.locator('#workshop-b').getByRole('button', {
              name: await dialog.getAttribute('data-copy'), exact: true,
            });
            const status = dialog.getByRole('status', {includeHidden: true});
            await copy.click();
            await expect(status).toHaveText(await dialog.getAttribute('data-copied'));
            assert.equal(await page.evaluate(() => window.copiedWorkshopText), edited);
            await page.evaluate(() => {
              navigator.clipboard.writeText = async () => { throw new Error('Clipboard unavailable'); };
            });
            await copy.click();
            await expect(status).toHaveText(await dialog.getAttribute('data-failed'));
            await expect(marks).not.toBeChecked();
            await expect(b).toBeFocused();
            assert.deepEqual(await b.evaluate(el => [el.selectionStart, el.selectionEnd]), [0, edited.length]);
            await expect(a).toHaveValue(lessons[0].a);
            await expect(b).toHaveValue(edited);
            await b.fill(original);
          }
          for (const lesson of lessons) {
            await picker.selectOption(lesson.id);
            await expect(a).toHaveValue(lesson.a);
            await expect(b).toHaveValue(lesson.b);
            assert.ok(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
          }
          await picker.selectOption('rhythm');
          await a.fill('Private A.');
          if (!await b.isVisible()) await sideB.click();
          await b.fill('Private B. Again.');
          if (width === 1440) {
            for (const active of [b, a]) {
              await active.focus();
              await active.evaluate(el => el.setSelectionRange(2, 5));
              await page.setViewportSize({width: 320, height: 568});
              await expect(active).toBeVisible();
              await expect(active === b ? a : b).toBeHidden();
              await expect(active).toBeFocused();
              assert.deepEqual(await active.evaluate(el => [el.selectionStart, el.selectionEnd]), [2, 5]);
              await page.setViewportSize({width, height});
              await expect(active === b ? a : b).toBeVisible();
              await expect(active).toBeFocused();
            }
          }
          await expect(dialog.locator('#workshop-a-counts')).toHaveText(/2\s+·.*1$/);
          await expect(dialog.locator('#workshop-b-counts')).toHaveText(/3\s+·.*2$/);
          await keepB.click();
          await expect(keepA).toHaveAttribute('aria-pressed', 'false');
          await expect(keepB).toHaveAttribute('aria-pressed', 'true');
          const edition = catalog.editions[language];
          const guideUrl = origin + '/lixity/guides/' + edition.install + '#desktop';
          await expect(desktop).toHaveAccessibleName(edition.desktop_handoff);
          await expect(desktop).toHaveAttribute('hreflang', edition.guide_language);
          assert.equal(await desktop.evaluate(link => link.href), guideUrl);
          await expect(desktop).toBeInViewport({ratio: 1});
          assert.ok(await desktop.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
          await keepB.click();
          await expect(desktop).toBeHidden();
          await keepB.click();
          if (language === 'en' || language === 'de') {
            const [guide] = await Promise.all([page.waitForEvent('popup'), desktop.press('Enter')]);
            await expect(guide).toHaveURL(guideUrl);
            await expect(guide.locator('#desktop .desktop-download-actions a').first()).toBeVisible();
            assert.equal(await guide.evaluate(() => window.opener), null);
            await guide.close();
            await expect(dialog).toBeVisible();
            await expect(keepB).toHaveAttribute('aria-pressed', 'true');
            await expect(a).toHaveValue('Private A.');
            await expect(b).toHaveValue('Private B. Again.');
          }
          const own = lessons.find(lesson => lesson.id === 'own');
          const compare = dialog.locator('.workshop-main').getByRole('button', {name: own.title, exact: true});
          await compare.click();
          await expect(a).toBeFocused();
          await expect(a).toHaveValue('');
          await a.fill('A new paragraph.');
          await expect(b).toHaveValue('A new paragraph.');
          await a.fill('Revised original.');
          await expect(b).toHaveValue('Revised original.');
          if (!await b.isVisible()) await sideB.click();
          const independent = 'Independent text.\n'.repeat(60);
          await b.fill(independent);
          await b.evaluate(el => {
            el.setSelectionRange(182, 187, 'backward');
            el.scrollTop = 150;
          });
          await picker.selectOption('conflict');
          await expect(a).toBeVisible();
          await picker.selectOption('own');
          await expect(b).toBeVisible();
          assert.deepEqual(await b.evaluate(el => [el.selectionStart, el.selectionEnd, el.selectionDirection, el.scrollTop]),
            [182, 187, 'backward', 150]);
          if (!await a.isVisible()) await sideA.click();
          await a.fill('Another change.');
          await expect(b).toHaveValue(independent);
          if (!await b.isVisible()) await sideB.click();
          await b.fill('');
          await picker.selectOption('own');
          if (!await a.isVisible()) await sideA.click();
          await a.fill('Leave B empty.');
          await expect(b).toHaveValue('');
          await expect(compare).toBeHidden();
          assert.ok(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
          await picker.selectOption('conflict');
          await expect(keepB).toHaveAttribute('aria-pressed', 'false');
          await picker.selectOption('rhythm');
          await expect(a).toHaveValue('Private A.');
          await expect(b).toHaveValue('Private B. Again.');
          await expect(keepB).toHaveAttribute('aria-pressed', 'true');
          await page.keyboard.press('Escape');
          await expect(dialog).toBeHidden();
          await expect(page).toHaveURL(origin + '/lixity/' + demoReports[language]);
          const routes = page.locator('#demo-routes summary');
          const workshopLink = page.locator('#demo-routes a[href="#workshop"]');
          await expectVisibleFocus(routes);
          if (!await workshopLink.isVisible()) await routes.click();
          await workshopLink.focus();
          const position = await page.evaluate(() => scrollY);
          await workshopLink.press('Enter');
          await expect(a).toHaveValue('Private A.');
          await expect(dialog).toBeVisible();
          await page.goBack();
          await expect(dialog).toBeHidden();
          await expectVisibleFocus(workshopLink);
          await page.goForward();
          await expect(dialog).toBeVisible();
          await expect(b).toHaveValue('Private B. Again.');
          await dialog.locator('[data-close-modal]').click();
          await expect(dialog).toBeHidden();
          await expect(page).toHaveURL(origin + '/lixity/' + demoReports[language]);
          await expectVisibleFocus(workshopLink);
          assert.equal(await page.evaluate(() => scrollY), position);
          if (width === 320) {
            const home = origin + '/lixity/' + (language === 'en' ? '' : 'index-' + language + '.html');
            await page.goto(home);
            const guides = await page.locator('#guides .resource-links a').evaluateAll(
              links => Object.fromEntries(links.map(link => [link.textContent.trim(), link.href])));
            for (const lesson of lessons.slice(-4)) {
              await page.goto(guides[lesson.title]);
              await page.locator('a[href$="#workshop-' + lesson.id + '"]').click();
              await expect(dialog).toBeVisible();
              await expect(picker).toHaveValue(lesson.id);
              await expect(a).toHaveValue(lesson.a);
              await expect(b).toHaveValue(lesson.b);
            }
          }
          assert.deepEqual(errors, []);
        } finally { await context.close(); }
      }
    }
    const fallback = await open({route:'guides/word-echo-en.html', javaScriptEnabled:false});
    await expect(fallback.page.locator('.echo-word:visible')).toHaveCount(5);
    await expect(fallback.page.locator('#echo-controls')).toBeHidden();
    for (const {id} of pairs) {
      const section = fallback.page.locator('section[aria-labelledby="' + id + '"]');
      if (id !== catalog.featured) await section.locator('summary').press('Enter');
      await expect(section.locator('details p').first()).toBeVisible();
    }
    await fallback.context.close();
    let state = await open();
    await checkHeroImage(state.page, 'light');
    await expect(state.page.locator('html')).toHaveAttribute('lang', 'en');
    assert.equal(new URL(state.page.url()).pathname, '/lixity/index.html');
    const picker = state.page.locator('.language-picker');
    await expect(picker.locator('nav')).toBeHidden();
    await picker.locator('summary').press('Enter');
    await picker.locator('a[lang="de"]').press('Enter');
    await expect(state.page.locator('html')).toHaveAttribute('lang', 'de');
    assert.equal(await state.page.evaluate(() => localStorage.getItem('lixity-site-language')), 'de');
    await state.page.goto(`${origin}/lixity/index-fr.html#features`);
    await expect(state.page.locator('html')).toHaveAttribute('lang', 'fr');
    await expect(picker.locator('summary')).toHaveText('Français');
    await expect(picker.locator('nav')).toBeHidden();
    assert.equal(await state.page.evaluate(() => localStorage.getItem('lixity-site-language')), 'de');
    assert.deepEqual(state.errors, []);
    await state.context.close();
    state = await open({route: 'index-de.html', colorScheme: 'dark', width: 1440});
    const themeToggle = state.page.locator('#themeToggle');
    await checkHeroImage(state.page, 'dark', 'de');
    await themeToggle.click();
    await expect(state.page.locator('html')).toHaveAttribute('data-theme', 'light');
    await checkHeroImage(state.page, 'light', 'de');
    await themeToggle.click();
    await expect(state.page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await state.page.emulateMedia({colorScheme: 'light'});
    await checkHeroImage(state.page, 'dark', 'de');
    await state.page.reload();
    await checkHeroImage(state.page, 'dark', 'de');
    await themeToggle.click();
    await expect(state.page.locator('html')).toHaveAttribute('data-theme', 'auto');
    await checkHeroImage(state.page, 'light', 'de');
    await state.page.emulateMedia({colorScheme: 'dark'});
    await checkHeroImage(state.page, 'dark', 'de');
    assert.deepEqual(state.errors, []);
    await state.context.close();
    for (const options of [{blocked: true}, {javaScriptEnabled: false}]) {
      state = await open(options);
      await state.page.locator('.language-picker summary').press('Enter');
      await expect(state.page.locator('.language-picker nav a')).toHaveCount(7);
      await state.page.locator('.language-picker a[lang="de"]').press('Enter');
      await expect(state.page.locator('html')).toHaveAttribute('lang', 'de');
      if (options.javaScriptEnabled === false) {
        await state.page.emulateMedia({colorScheme: 'dark'});
        await checkHeroImage(state.page, 'dark', 'de');
        await state.page.goto(`${origin}/lixity/guides/support.html`);
        await checkSupportContact(state.page);
      }
      assert.deepEqual(state.errors, []);
      await state.context.close();
    }
    const sandbox = 'sandbox/index.html';
    for (const [route, saved, languages, expected] of [
      [sandbox, 'de', ['en'], 'de'],
      [sandbox, 'nl', ['ja', 'de-AT'], 'nl'],
      [sandbox + '?lang=en&preset=effi-briest', 'de', ['de'], 'en'],
      [sandbox + '?lang=fr&preset=pride-prejudice', 'de', ['de'], 'fr'],
    ]) {
      state = await open({route, saved, languages});
      const {page} = state;
      await expect(page.locator('html')).toHaveAttribute('lang', expected);
      await expect(page.locator('#workshop-desktop-link')).toHaveCount(0);
      const passage = await page.locator('#input').inputValue();
      const words = await page.locator('#k-words').textContent();
      if (route.includes('preset=effi-briest')) assert.match(passage, /Pfarr-/);
      const next = expected === 'de' ? 'en' : 'de';
      await page.locator('#lang-toggle').selectOption(next);
      await expect(page.locator('html')).toHaveAttribute('lang', next);
      await expect(page).toHaveTitle(next === 'de' ? /Absatz umschreibst/ : /rewrite a paragraph/);
      assert.equal(new URL(page.url()).searchParams.get('lang'), next);
      await expect(page.locator('#input')).toHaveValue(passage);
      await expect(page.locator('#k-words')).toHaveText(words);
      assert.equal(await page.evaluate(() => localStorage.getItem('lixity-site-language')), saved);
      assert.deepEqual(state.errors, []);
      await state.context.close();
    }
    const runLanguage = async language => {
      const reviewLocale = language === 'en' || language === 'de';
      const widths = reviewLocale ? [...homeWidths, ...extraHomeWidths] : homeWidths;
      for (const viewport of widths) {
        const {width, height} = viewport;
        const langState = await open({route: language === 'en' ? 'index.html' : `index-${language}.html`,
          languages: [language], ...viewport});
        const {page} = langState;
        const description = `${language} at ${width}×${height}`;
        try {
          await checkHomeGeometry(page, description);
          await checkHeroImage(page, 'light', language);
          await expect(page.locator('.language-picker a[aria-current="page"]')).toHaveAttribute('lang', language);
          if (width === 320) {
            const preference = page.locator('.language-picker summary');
            await page.locator('.header-inner .brand').press('Tab');
            await expect(page.locator('.site-nav a').first()).toBeFocused();
            await page.locator('.site-nav a').last().press('Tab');
            await expect(preference).toBeFocused();
            await preference.press('Tab');
            await expect(page.locator('#themeToggle')).toBeFocused();
          }
          if (captureScreenshots && reviewLocale && (width === 320 || width === 1440)) {
            await page.screenshot({path: path.join(artifacts, `${language}-${width}.png`), fullPage: true});
          }
          await expect(page.locator('.home-footer a[href="guides/support.html"]')).toHaveCount(0);
          const exerciseLanguage = language === 'de' ? 'de' : 'en';
          const firstLook = `guides/first-look${language === 'de' ? '-de' : ''}.html`;
          await expect(page.locator('#guides a[href="' + firstLook + '"]')).toHaveAttribute('hreflang', exerciseLanguage);
          const heroActions = page.locator('.hero-cta > a');
          assert.deepEqual(await heroActions.evaluateAll(links => links.map(link => link.id)),
            ['exercise-cta', 'download-cta']);
          const exercise = page.locator('.hero-cta .primary');
          const guidedAnchor = language === 'de' ? 'quittung' : 'receipt';
          const guidedPath = `${firstLook}#${guidedAnchor}`;
          await expect(exercise).toHaveAttribute('href', '#recover');
          await expect(page.locator('#echo-cta')).toHaveAttribute('href', demoReports[language] + '#workshop');
          if (language === 'de' && width === 320) await expect(exercise).toBeInViewport({ratio: 1});
          await expect(page.locator('#example-cta')).toHaveAttribute('href', demoReports[language]);
          await expect(page.locator('#example-cta')).toHaveAttribute('hreflang', language);
          await expect(heroActions.nth(1)).toHaveAttribute('href', language === 'de' ? 'guides/installation-de.html#desktop' : 'guides/installation.html#desktop');
          await exercise.click();
          const scene = page.locator('#recover:target');
          await expect(scene.locator('h2')).toBeInViewport();
          const restore = scene.locator('summary');
          const reason = scene.locator('.recovery-reason');
          await expect(reason).toBeHidden();
          const before = await scene.locator('mark').innerText();
          await restore.click();
          await expect(scene.locator('ins')).toHaveText(before);
          await expect(reason).toBeVisible();
          assert.deepEqual(await scene.locator('h2, h3, p, a, summary').evaluateAll(nodes =>
            nodes.filter(node => node.scrollWidth > node.clientWidth + 1).map(node => node.innerText)),
          [], 'The restored sentence and note fit ' + description);
          await restore.press('Enter');
          await expect(scene.locator('ins')).toBeHidden();
          await expect(reason).toBeHidden();
          await expect(scene.locator('a')).toHaveAttribute('href', demoReports[language] + '#workshop-plates');
          await page.goBack();
          if (reviewLocale && width === 390) {
            await page.locator('#scene-cta').click();
            await expect(page).toHaveURL(`${origin}/lixity/${guidedPath}`);
            await expect(page.locator('h1#' + guidedAnchor)).toBeVisible();
            await page.locator('#try-receipt').click();
            await expect(page).toHaveURL(`${origin}/lixity/sandbox/index.html?lang=${language}&lesson=receipt`);
            const input = page.locator('#input');
            await expect(page.locator('#practice-examples')).toBeHidden();
            await expect(page.locator('#revision-shorter')).toBeVisible();
            await expect(input).toHaveValue(language === 'de' ? /Es war erst in dem Augenblick/ : /It was only when/);
            await page.locator('#revision-shorter').click();
            await expect(input).toHaveValue(language === 'de' ? /Erst jetzt fragte sie sich/ : /Only then did she wonder/);
            await page.locator('#revision-next').click();
            await expect(page).toHaveURL(`${origin}/lixity/${guidedPath}`);
            await page.goto(`${origin}/lixity/${language === 'en' ? 'index.html' : 'index-' + language + '.html'}`);
          }
          if (width === 390) {
            await page.locator('#fontane-exercise').click();
            await expect(page).toHaveURL(`${origin}/lixity/sandbox/index.html?lang=${exerciseLanguage}&preset=effi-briest`);
            await expect(page.locator('#input')).toHaveValue(/Pfarr- und Kantorhause/);
            await page.goBack();
          }
          if (width === 390 || width === 768) {
            await page.locator('.language-picker summary').click();
            await checkHomeGeometry(page, `${description} with the language menu open`);
            await page.locator('.language-picker summary').click();
          }
          if (width === 390) {
            await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
            await checkHomeGeometry(page, `${description} at 200% text size`);
            await page.locator('.language-picker summary').click();
            await checkHomeGeometry(page, `${description} with the language menu open at 200% text size`);
            await page.locator('.language-picker summary').click();
            await page.evaluate(() => { document.documentElement.style.fontSize = ''; });
          }
          const filmGuide = page.locator('#product-tour-preview .tour-explore');
          await filmGuide.focus();
          await expect(filmGuide).toBeFocused();
          const casePath = reviewLocale ? guidedPath : demoReports[language];
          await expect(filmGuide).toHaveAttribute('href', casePath);
          if (homeWidths.includes(viewport)) {
            await filmGuide.press('Enter');
            await expect(page).toHaveURL(`${origin}/lixity/${casePath}`);
            if (reviewLocale) await expect(page.locator('h1#' + guidedAnchor)).toBeVisible();
            else await expect(page.locator('html')).toHaveAttribute('lang', language);
            await page.goBack();
            const audio = page.locator('#reading-copies a[href="demo/reader/index.html#publication-audio-player"]');
            await expect(audio).toHaveAttribute('hreflang', 'en');
            if (reviewLocale && width === 390) {
              await audio.click();
              await expect(page.locator('#publication-audio-player')).toBeVisible();
              assert.equal(await page.locator('#publication-audio-player').evaluate(player => player.paused), true);
              await page.goBack();
            }
          }
          if (homeWidths.includes(viewport)) {
            const sandboxLanguage = language;
            const anchor = guidedAnchor;
            const chapterCase = reviewLocale ? `${firstLook}#${anchor}` : `${demoReports[language]}#heatmap`;
            const chapterLink = page.locator('#scene-cta');
            await expect(chapterLink).toHaveAttribute('hreflang', language);
            await chapterLink.click();
            await expect(page).toHaveURL(`${origin}/lixity/${chapterCase}`);
            await expect(page.locator(reviewLocale ? `h1#${anchor}` : '#heatmap')).toBeVisible();
            await page.goBack();
            await expect(page.locator('#scene')).toBeVisible();
            await expect(page.locator('.home-example-finding')).toHaveCount(0);
            const film = await page.locator('.home-film').boundingBox();
            const features = await page.locator('#features').boundingBox();
            const sandboxBox = await page.locator('#sandbox').boundingBox();
            assert.ok(features.y >= film.y + film.height && sandboxBox.y >= features.y + features.height,
              `The evidence and revision workflows follow the film and precede the exercise in ${description}`);
            const question = page.locator('.home-answers details').first();
            await expect(question.locator('p')).toBeHidden();
            await question.locator('summary').press('Enter');
            await expect(question.locator('p')).toBeVisible();
            const link = page.locator('#sandbox #try-passage');
            await expect(link).toHaveAttribute('hreflang', sandboxLanguage);
            await expect(page.locator('.tour-explore')).toHaveAttribute('hreflang', language);
            await link.click();
            await expect(page).toHaveURL(`${origin}/lixity/${sandbox}?lang=${sandboxLanguage}&practice=${language}-${catalog.homePractice}`);
            await expect(page.locator('#input')).toHaveAttribute('lang', language);
            await expect(page.locator('#revision-status')).not.toBeEmpty();
            await expect(page.locator('html')).toHaveAttribute('lang', sandboxLanguage);
            await expect(page.locator('#nav-demo')).toHaveAttribute('hreflang', sandboxLanguage);
            const switcher = page.locator('#lang-toggle');
            await expect(switcher).toHaveValue(language);
            await checkSelectInset(switcher, {allLabels: true});
            await expect(page.locator('#sandbox-install')).toHaveAttribute('hreflang', catalog.editions[language].guide_language);
            await page.locator('#input').fill('Mara. Mara.');
            await page.locator('#lang-toggle').selectOption(language === 'fr' ? 'nl' : 'fr');
            await expect(page.locator('#input')).toHaveValue('Mara. Mara.');
            await expect(page.locator('#k-words')).toHaveText('2');
          }
          assert.deepEqual(langState.errors, []);
        } catch (error) {
          await page.screenshot({path: path.join(artifacts, `failure-${language}-${width}.png`)}).catch(() => {});
          throw error;
        } finally {
          await langState.context.close();
        }
      }
    };
    const languageQueue = ['en', 'de', 'fr', 'es', 'it', 'pt', 'nl'];
    await Promise.all(Array.from({length: 3}, async () => {
      while (languageQueue.length) await runLanguage(languageQueue.shift());
    }));
    state = await open({route: 'blog/index.html', width: 768, height: 1024});
    await state.page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
    const workflowCards = state.page.locator('.blog-grid > article:is(#start, #sources, #finish)');
    await expect(workflowCards).toHaveCount(3);
    for (const article of await workflowCards.all()) {
      await expect(article).toBeVisible();
      const blogOverflow = await article.evaluate(element => {
        const card = element.getBoundingClientRect();
        const grid = element.parentElement.getBoundingClientRect();
        return Math.max(document.documentElement.scrollWidth - innerWidth,
          grid.left - card.left, card.right - grid.right, element.scrollWidth - element.clientWidth);
      });
      assert.ok(blogOverflow <= 1, `Blog cards fit 768px at 200% text size (${blogOverflow}px overflow)`);
    }
    assert.deepEqual(state.errors, []);
    await state.context.close();
    for (const route of [
      'blog/lixity-093-manuscript-revision.html',
      'blog/lixity-093-one-passage-revision.html',
    ]) {
      for (const {width, height, hasTouch} of homeWidths) {
        state = await open({route, width, height, hasTouch});
        const articleVideo = state.page.locator('main video');
        await expect(articleVideo).toBeVisible();
        for (const fontSize of ['100%', '200%']) {
          const fits = await articleVideo.evaluate((video, size) => {
            document.documentElement.style.fontSize = size;
            const frame = video.getBoundingClientRect();
            return frame.left >= 0 && frame.right <= innerWidth && document.documentElement.scrollWidth <= innerWidth;
          }, fontSize);
          assert.ok(fits, `Article video and text fit ${width}px at ${fontSize} in ${route}`);
        }
        assert.deepEqual(state.errors, []);
        await state.context.close();
      }
    }
    console.log(`Screenshots: ${artifacts}`);
    console.log('Public language selection, hero actions and theme images, Sandbox presets, funding contact, storage failure and 320–2560px layouts passed, including enlarged blog text and article videos.');
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
