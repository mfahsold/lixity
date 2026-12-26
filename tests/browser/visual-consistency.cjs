const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
const {openProjectActions} = require('./support/project-actions.cjs');
const {launchChromium, fullMatrix} = require('../../scripts/browser_tools.cjs');
// Shared visual roles and interaction states; synthetic data only.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {pythonFixture} = require('./support/python-fixture.cjs');
const {stagePages} = require('./support/staged-pages.cjs');
const root = path.resolve(__dirname, '../..');
const fixtures = pythonFixture(`import json
from lixity.ui import render_dashboard
from dashboard_fixtures import full_dashboard
print(json.dumps({"analysis": full_dashboard(),
    "report": render_dashboard([], [], title="Synthetic exported report"),
    "identity": render_dashboard([], [], controls=True, title="Synthetic project",
        project_author="Synthetic Writer", author_setting_enabled=True,
        identity_check={"title":{"status":"matched","value":"Synthetic project","source":"metadata:title"},
            "author_name":{"status":"mismatch","value":"Another Writer","source":"metadata:author"}})}))`, {root});
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-visual-consistency-'));
const siteRoot = stagePages();
const contrast = (first, second) => {
  const luminance = value => value.match(/[\d.]+/g).slice(0, 3).map(Number).map(v => v / 255)
    .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
  const a = luminance(first), b = luminance(second);
  return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
};
const textRole = locator => locator.evaluate(element => {
  const css = getComputedStyle(element);
  return {family: css.fontFamily, size: css.fontSize, weight: css.fontWeight,
    lineHeight: css.lineHeight, color: css.color};
});
async function checkArticleMedia(page, label) {
  await page.goto('http://lixity.test/site/blog/sentence-rhythm.html');
  const screenshot = page.locator('.article-media-card img');
  await screenshot.scrollIntoViewIfNeeded();
  await screenshot.evaluate(img => img.decode());
  const geometry = await screenshot.evaluate(img => ({
    width: img.clientWidth, height: img.clientHeight, naturalWidth: img.naturalWidth,
    naturalHeight: img.naturalHeight, x: img.getBoundingClientRect().left,
    right: img.getBoundingClientRect().right, viewport: innerWidth,
  }));
  assert.ok(geometry.x >= 0 && geometry.right <= geometry.viewport, `${label}: screenshot stays inside the page`);
  assert.ok(Math.abs(geometry.width - geometry.height * geometry.naturalWidth / geometry.naturalHeight) <= 2,
    `${label}: the border must hug the screenshot, without letterboxing: ${JSON.stringify(geometry)}`);
  await screenshot.screenshot({path: path.join(artifacts, `article-screenshot-${label}.png`)});
  await page.goto('http://lixity.test/site/blog/lixity-098-writing-and-review.html');
  const frame = page.locator('.frame-window').first();
  const radii = await frame.evaluate(element => ({
    outside: getComputedStyle(element).borderTopLeftRadius,
    inside: getComputedStyle(element.querySelector('img')).borderTopLeftRadius,
  }));
  assert.ok(parseFloat(radii.outside) > 0 && parseFloat(radii.inside) === 0,
    `${label}: only the outer window owns the rounded frame`);
}

async function checkWorkspacePublicationWrapper(page, label) {
  const appearance = () => page.locator('.manuscript-reader-controls summary').evaluateAll(elements =>
    elements.map(element => {
      const css = getComputedStyle(element), marker = getComputedStyle(element, '::before');
      return {display: css.display, color: css.color, weight: css.fontWeight,
        padding: css.padding, height: element.getBoundingClientRect().height,
        marker: marker.content, markerWidth: marker.width, markerBorder: marker.borderRightWidth};
    }));
  const native = await appearance();
  assert.ok(native.length > 0, 'The parity check inspects actual reader disclosures');
  await page.locator('body').evaluate(body => body.classList.add('site-page'));
  try {
    assert.deepEqual(await appearance(), native,
      `${label}: the Pages wrapper must not restyle native workspace controls`);
  } finally {
    await page.locator('body').evaluate(body => body.classList.remove('site-page'));
  }
}
async function checkSelectedHover(page, selector, label) {
  const control = page.locator(selector);
  await page.mouse.move(0, 0);
  const colors = () => control.evaluate(element => {
    const color = getComputedStyle(element).color;
    let background = 'rgba(0, 0, 0, 0)';
    for (let node = element; node && background === 'rgba(0, 0, 0, 0)'; node = node.parentElement) {
      background = getComputedStyle(node).backgroundColor;
    }
    return {color, background};
  });
  const normal = await colors();
  await control.hover();
  const hovered = await colors();
  assert.ok(contrast(normal.color, normal.background) >= 4.5,
    `${label} selected contrast: ${JSON.stringify(normal)}`);
  assert.ok(contrast(hovered.color, hovered.background) >= 4.5,
    `${label} selected hover contrast: ${JSON.stringify({normal, hovered})}`);
  assert.equal(hovered.color, normal.color,
    `${label} hovering keeps the selected foreground`);
}
async function checkTypography(page, label) {
  const body = await textRole(page.locator('body'));
  const prose = await textRole(page.locator('#chapters .ptext-inner > p').first());
  assert.notEqual(prose.family, body.family, `${label} manuscript prose uses the reading font`);
  for (const id of ['workshop-a-text', 'workshop-b-text']) {
    assert.equal((await textRole(page.locator('#' + id))).family, prose.family, `${label} ${id} matches manuscript prose`);
  }
  const controlFamilies = await page.locator('button, select, textarea:not(#workshop-a-text,#workshop-b-text), input.ctl:not(.ctl-code)').evaluateAll(elements =>
    elements.map(element => ({id: element.id || element.className, family: getComputedStyle(element).fontFamily})));
  assert.ok(controlFamilies.length > 0 && controlFamilies.every(control => control.family === body.family),
    `${label} UI control fonts: ${JSON.stringify(controlFamilies.filter(control => control.family !== body.family))}`);
  const settingLabel = await textRole(page.locator('.setting-field label').first());
  const formLabel = await textRole(page.locator('.form-label').first());
  assert.deepEqual(settingLabel, formLabel, `${label} Settings and modal field labels`);
  const settingsTitle = await textRole(page.locator('.settings-heading'));
  const sectionTitle = await textRole(page.locator('#research-manager .section-heading').first());
  assert.deepEqual(settingsTitle, sectionTitle, `${label} section headings`);
  const fieldHelp = await textRole(page.locator('#set-author-name-help'));
  const sharedHelp = await textRole(page.locator('#research-hint'));
  assert.deepEqual(fieldHelp, sharedHelp, `${label} field and panel helper text`);
  const code = await textRole(page.locator('code').first());
  assert.equal(await page.locator('#r-link-passage-id').getAttribute('type'), 'hidden',
    `${label} the internal passage key is not a visible editing field`);
  assert.notEqual(code.family, body.family, `${label} code keeps its reading role`);
  assert.equal((await textRole(page.locator('.project-header h1'))).family, body.family,
    `${label} project identity uses the interface font`);
}
async function checkMarkdownSchemes(page, systemTheme) {
  const schemes = await page.evaluate(() => {
    const root = document.documentElement;
    const previous = root.getAttribute('data-theme');
    const host = document.createElement('div');
    host.className = 'research-prose';
    host.style.backgroundColor = 'var(--surface)';
    host.style.boxShadow = 'var(--shadow-modal)';
    host.innerHTML = renderSafeMarkdown('A [synthetic reference](https://example.test/reference).\n\n' +
      ['NOTE', 'TIP', 'IMPORTANT', 'WARNING', 'CAUTION']
      .map(kind => `> [!${kind}]\n> A synthetic note.`).join('\n\n'));
    document.body.append(host);
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d');
    const rgb = (...colors) => {
      context.clearRect(0, 0, 1, 1);
      for (const color of colors) { context.fillStyle = color; context.fillRect(0, 0, 1, 1); }
      return `rgb(${Array.from(context.getImageData(0, 0, 1, 1).data).slice(0, 3).join(',')})`;
    };
    try {
      return Object.fromEntries(['auto', 'light', 'dark'].map(scheme => {
        root.dataset.theme = scheme;
        const colors = Array.from(host.querySelectorAll('.markdown-alert'), alert => {
          const css = getComputedStyle(alert);
          const title = getComputedStyle(alert.querySelector('.markdown-alert-title'));
          return {kind: alert.classList[1], title: rgb(title.color), body: rgb(css.color),
            fill: rgb(getComputedStyle(host).backgroundColor, css.backgroundColor)};
        });
        const link = getComputedStyle(host.querySelector('a'));
        return [scheme, {colors, shadow: getComputedStyle(host).boxShadow,
          link: {text: rgb(link.color), fill: rgb(getComputedStyle(host).backgroundColor),
            decoration: link.textDecorationLine, offset: link.textUnderlineOffset}}];
      }));
    } finally {
      host.remove();
      if (previous === null) root.removeAttribute('data-theme');
      else root.setAttribute('data-theme', previous);
    }
  });
  assert.deepEqual(schemes.auto, schemes[systemTheme], 'Auto and explicit themes resolve the same presentation colors');
  assert.notEqual(schemes.light.shadow, schemes.dark.shadow, 'Dialog shadow responds to the selected theme');
  for (const theme of ['light', 'dark']) {
    const {text, fill, decoration, offset} = schemes[theme].link;
    assert.ok(contrast(text, fill) >= 4.5, `${theme} inline link contrast: ${text} against ${fill}`);
    assert.equal(decoration, 'underline', `${theme} inline links have a non-color cue`);
    assert.ok(parseFloat(offset) > 0, `${theme} inline link underline clears the text`);
    assert.equal(schemes[theme].colors.length, 5);
    for (const {kind, title, body, fill} of schemes[theme].colors) {
      assert.ok(contrast(title, fill) >= 4.5 && contrast(body, fill) >= 4.5,
        `${theme} ${kind} text contrast: ${title} and ${body} against ${fill}`);
    }
  }
}
// The design tokens are the single source for radius and type sizes: every
// control shares one radius, badges and tags are pills, and the sampled text
// roles stay on the published ladder.
async function checkNarrowComponentProse(page, label) {
  const sizes = await page.evaluate(() => {
    const probe = document.createElement('section');
    probe.style.width = '120px';
    probe.innerHTML = '<h2>Geheimhoudingsovereenkomst</h2><p>Hoofdstuktoewijzingen</p>' +
      '<label class="form-checkbox"><input type="checkbox"/><span>Zusätzliche Hintergrundinformationen</span></label>' +
      '<div class="row"><select class="ctl field-wide"><option>A long source title</option></select>' +
      '<input class="ctl field-narrow" aria-label="Source title"/></div>';
    document.body.appendChild(probe);
    const result = {width: probe.clientWidth, overflow: probe.scrollWidth};
    probe.remove(); return result;
  });
  assert.ok(sizes.overflow <= sizes.width, `${label} long localized prose fits narrow controls: ${JSON.stringify(sizes)}`);
}
async function checkControlBoxes(page, label) {
  const tooShort = await page.locator('a.ctl:visible, button.ctl:not(.ctl-link):visible')
    .evaluateAll(elements => elements.map(element => {
      const box = element.getBoundingClientRect(), css = getComputedStyle(element);
      return {text: element.textContent.trim().slice(0, 80), height: box.height,
        minimum: parseFloat(css.minHeight)};
    }).filter(box => box.height + .5 < box.minimum));
  assert.deepEqual(tooShort, [], `${label} actionable boxes respect their minimum height`);
}
async function checkStatusUpdates(page) {
  const result = await page.evaluate(async () => {
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    const options = {prefix: true, baseClass: 'ctl-status synthetic-feedback'};
    const setStatus = LixityComponents.setStatus;
    setStatus(status, 'Loading', 'loading', options);
    const mutations = [];
    const observer = new MutationObserver(records => mutations.push(...records));
    observer.observe(status, {attributes: true, childList: true});
    try {
      setStatus(status, 'Loading', 'loading', options);
      await Promise.resolve();
      const repeats = mutations.length;
      setStatus(status, 'Saved', true, options);
      const child = document.createElement('span');
      child.textContent = status.textContent;
      status.replaceChildren(child);
      setStatus(status, 'Saved', true, options);
      return {repeats, contents: status.textContent, classes: status.className, elements: status.children.length};
    } finally {
      observer.disconnect();
    }
  });
  assert.deepEqual(result, {repeats: 0, contents: '✓ Saved', classes: 'ctl-status synthetic-feedback ok', elements: 0},
    'Repeated feedback leaves a live region untouched; banners render plain text and retain their context classes');
}
async function checkScale(page, label) {
  const ladder = await page.evaluate(() => {
    return Object.fromEntries(['--text-micro', '--text-note', '--text-small', '--text-control',
      '--text-section-title', '--text-body'].map(name => {
      const probe = document.createElement('span');
      probe.style.fontSize = `var(${name})`;
      document.body.appendChild(probe);
      const value = getComputedStyle(probe).fontSize;
      probe.remove();
      return [name, value];
    }));
  });
  assert.equal(ladder['--text-micro'], '13px', `${label} micro step`);
  assert.deepEqual(Object.keys(ladder).length, 6, `${label} ladder`);
  const radii = await page.locator('button.ctl:not(.ctl-link):visible, a.ctl:visible, select.ctl:visible, input.ctl:visible, textarea.ctl:visible, .view-nav-tab:visible, .theme-btn:visible')
    .evaluateAll(elements => Array.from(new Set(elements.map(element => getComputedStyle(element).borderRadius))));
  assert.deepEqual(radii, [await page.evaluate(() => {
    const probe = document.createElement('span');
    probe.style.borderRadius = 'var(--radius-sm)';
    document.body.appendChild(probe);
    const value = getComputedStyle(probe).borderRadius;
    probe.remove();
    return value;
  })], `${label} control radius`);
  const pillNodes = page.locator('.badge:visible, .badge-sm:visible, .research-tag:visible, .version-badge:visible, .research-badge:visible');
  if (await pillNodes.count()) {
    const pills = await pillNodes.evaluateAll(elements => Array.from(new Set(elements.map(element => getComputedStyle(element).borderRadius))));
    assert.deepEqual(pills, ['999px'], `${label} badge and tag radius`);
  }
  const textNodes = page.locator('.ctl-note:visible, .text-note:visible, table:visible, .badge:visible');
  if (await textNodes.count()) {
    const sizes = await textNodes.evaluateAll(elements => Array.from(new Set(elements.map(element => getComputedStyle(element).fontSize))));
    const allowed = Object.values(ladder);
    const strays = sizes.filter(size => !allowed.includes(size));
    assert.deepEqual(strays, [], `${label} text sizes off the token ladder (${JSON.stringify(sizes)})`);
  }
  // Inline manuscript findings and links use their own touch-sized target
  // even with a mouse. Default and compact controls each share a minimum.
  const controlSizes = await page.locator(
    'button.ctl:not(.ctl-sm, .ctl-compact, .ctl-link, .reader-review-flag, .manuscript-link-related):visible, select.ctl:not(.ctl-sm):visible, input.ctl:not(.ctl-sm):visible')
    .evaluateAll(elements => elements.map(element => ({
      id: element.id || element.className, minHeight: getComputedStyle(element).minHeight})));
  if (controlSizes.length) {
    const sizes = Array.from(new Set(controlSizes.map(box => box.minHeight)));
    assert.equal(sizes.length, 1, `${label} default control minimum heights: ${JSON.stringify(controlSizes)}`);
  }
  // The funding link uses the compact button style on desktop and is an
  // underlined metadata link in the narrow workspace.
  const narrow = page.viewportSize().width < 1100;
  const inlineSupport = '.workspace-product-details > a.workspace-support-link';
  if (narrow) {
    const link = page.locator(`${inlineSupport}:visible`);
    if (await link.count()) {
      const style = await link.evaluate(element => {
        const css = getComputedStyle(element);
        return {minimum: css.minHeight, decoration: css.textDecorationLine};
      });
      assert.deepEqual(style, {minimum: '0px', decoration: 'underline'}, `${label} inline support link`);
    }
  }
  const compactSelector = narrow ? `.ctl-sm:not(${inlineSupport}):visible` : '.ctl-sm:visible';
  const compactSizes = await page.locator(compactSelector)
    .evaluateAll(elements => elements.map(element => ({
      id: element.id || element.className, minHeight: getComputedStyle(element).minHeight})));
  if (compactSizes.length) {
    const sizes = Array.from(new Set(compactSizes.map(box => box.minHeight)));
    assert.equal(sizes.length, 1, `${label} compact control minimum heights: ${JSON.stringify(compactSizes)}`);
  }
}
(async () => {
  let browser;
  try {
    browser = await launchChromium();
    const matrix = fullMatrix
      ? [['light', false], ['light', true], ['dark', false], ['dark', true]]
      : [['light', false], ['dark', true]];
    for (const [theme, hasTouch] of matrix) {
      const context = await browser.newContext({colorScheme: theme, reducedMotion: 'reduce', hasTouch});
      context.setDefaultTimeout(30000);
      const errors = [];
      await context.route('http://lixity.test/**', route => {
        const url = new URL(route.request().url());
        if (['/app', '/identity', '/report'].includes(url.pathname)) return route.fulfill({contentType: 'text/html', body: fixtures[url.pathname === '/app' ? 'analysis' : url.pathname.slice(1)]});
        if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true, locked: true, records: []}});
        const relative = url.pathname.replace(/^\/site\//, '') || 'index.html';
        const file = path.resolve(siteRoot, relative);
        assert.ok(file.startsWith(siteRoot + path.sep));
        return route.fulfill({path: file});
      });
      const app = await context.newPage(), site = await context.newPage(), identity = await context.newPage(), report = await context.newPage();
      const article = await context.newPage();
      for (const page of [app, site, identity, report, article]) page.on('pageerror', e => errors.push(e.message));
      await report.goto('http://lixity.test/report');
      assert.notEqual((await textRole(report.locator('.project-header h1'))).family,
        (await textRole(report.locator('body'))).family, 'Exported report titles retain their literary font');
      for (const width of [1440, 320]) {
        for (const [page, route] of [[app, 'app'], [site, 'site/']]) {
          await page.setViewportSize({width, height: 1000});
          await page.goto('http://lixity.test/' + route);
          assert.ok((await page.locator('body').innerText()).length > 1000);
        }
        const roles = page => page.evaluate(() => {
          const probe = document.createElement('span');
          document.body.appendChild(probe);
          const colors = ['--bg', '--surface', '--fg', '--accent', '--action-bg', '--action-hover', '--on-action']
            .map(name => { probe.style.color = `var(${name})`; return getComputedStyle(probe).color; });
          probe.remove();
          return colors;
        });
        assert.deepEqual(await roles(app), await roles(site), `palette mismatch: ${theme}`);
        if (!hasTouch) for (const view of ['research', 'analysis', 'project']) {
          await app.locator(`#tab-view-${view}`).click();
          assert.equal(await app.locator(`#tab-view-${view}`).getAttribute('aria-selected'), 'true');
          await checkSelectedHover(app, `#tab-view-${view}`,
            `${view}-${theme}-${width}`);
          if (view === 'research') await app.locator('.view-navigation').screenshot({
            path: path.join(artifacts, `selected-hover-research-${theme}-${width}.png`)});
        }
        await checkWorkspacePublicationWrapper(app, `${theme} ${width}px`);
        await app.locator('#tab-view-project').click();
        if (width === 320) {
          const title = await app.locator('#set-title').boundingBox();
          assert.ok(title.width >= 224 && title.x >= 0 && title.x + title.width <= width,
            'Mobile project fields retain useful width instead of accumulating nested card padding');
        }
        await checkTypography(app, `${theme} ${width}px`);
        if (width === 1440) {
          await checkMarkdownSchemes(app, theme);
          await checkStatusUpdates(app);
        }
        await checkScale(app, `${theme} ${width}px app`);
        await checkScale(site, `${theme} ${width}px site`);
        await checkControlBoxes(site, `${theme} ${width}px site`);
        await checkNarrowComponentProse(site, `${theme} ${width}px site`);
        await article.setViewportSize({width, height: 1000});
        await checkArticleMedia(article, `${theme}-${width}`);
        await app.locator('#tab-view-analysis').click();
        await checkScale(app, `${theme} ${width}px analysis`);
        await identity.setViewportSize({width, height: 1000});
        await identity.goto('http://lixity.test/identity');
        await identity.locator('#tab-view-project').click();
        assert.deepEqual(await textRole(identity.locator('#project-identity-check dt').first()),
          await textRole(identity.locator('.setting-field label').first()), `${theme} ${width}px identity labels`);
        assert.ok(await identity.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
          `${theme} ${width}px identity overflow`);
        await identity.locator('#settings-identity summary').click();
        await identity.locator('#project-identity-check').screenshot({path: path.join(artifacts, `identity-${theme}-${width}-${hasTouch ? 'touch' : 'mouse'}.png`)});
        await openProjectActions(app);
        await app.locator('#btn-modal-new-project').click();
        const createDialog = app.locator('#modal-project-create');
        assert.ok(await createDialog.isVisible());
        const paint = locator => locator.evaluate(element => {
          const css = getComputedStyle(element);
          return {border: css.borderTopColor, background: css.backgroundColor};
        });
        const fieldStyle = await paint(createDialog.locator('#import-proj-title'));
        const cancelStyle = await paint(createDialog.locator('#form-project-import button[data-close-modal]'));
        assert.ok(contrast(fieldStyle.border, fieldStyle.background) >= 3,
          `${theme} editable field boundary ${JSON.stringify(fieldStyle)}`);
        assert.notEqual(cancelStyle.border, fieldStyle.border,
          `${theme} secondary actions and fields have distinct boundaries`);
        assert.notEqual(cancelStyle.background, fieldStyle.background,
          `${theme} secondary actions use the quiet control surface`);
        assert.equal(await app.locator('#research-revision-history-tab').getAttribute('aria-selected'), 'true',
          'Opening project tabs must not reset the separate research revision tabs');
        // Short windows and mobile keyboards must not clip the end of a form.
        await app.setViewportSize({width, height: 480});
        await app.locator('#import-project-options > summary').click();
        const author = app.locator('#import-proj-author');
        await author.focus();
        await author.scrollIntoViewIfNeeded();
        assert.ok(await author.evaluate(element => {
          const box = element.getBoundingClientRect();
          const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
          return hit === element;
        }), `${theme} ${width}px focused dialog field is not clipped`);
        const disabledImport = app.locator('#btn-submit-import-project');
        await disabledImport.scrollIntoViewIfNeeded();
        const disabledStyle = () => disabledImport.evaluate(element => {
          const css = getComputedStyle(element);
          return [css.color, css.backgroundColor, css.borderColor];
        });
        await app.mouse.move(0, 0);
        const disabledBefore = await disabledStyle();
        await disabledImport.hover();
        assert.deepEqual(await disabledStyle(), disabledBefore, 'Disabled actions do not advertise hover activation');
        await app.locator('#import-proj-path').focus();
        await app.keyboard.press('Tab');
        assert.ok(await app.evaluate(() => {
          const focus = document.activeElement, box = focus.getBoundingClientRect();
          return focus.closest('dialog') && box.top >= 0 && box.bottom <= innerHeight;
        }), 'Keyboard focus remains in the visible dialog');
        assert.ok(await createDialog.locator('.modal-close').evaluate(element => {
          const box = element.getBoundingClientRect();
          const minimum = matchMedia('(pointer: coarse)').matches ? 44 : 40;
          return box.width >= minimum && box.height >= minimum &&
            document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2) === element;
        }), 'Dialog Close retains its pointer target after scrolling the form');
        await app.screenshot({path: path.join(artifacts, `modal-short-${theme}-${width}-${hasTouch ? 'touch' : 'mouse'}.png`)});
        await app.setViewportSize({width, height: 1000});
        await app.locator('#tab-btn-scratch').click();
        assert.ok(await app.locator('#tab-pane-scratch').isVisible());
        await app.mouse.move(0, 0);
        const createAction = app.locator('#btn-submit-create-project');
        await createAction.focus();
        await app.keyboard.down('Space');
        try {
          const colors = await createAction.evaluate(element => {
            const css = getComputedStyle(element);
            return [css.color, css.backgroundColor];
          });
          assert.ok(contrast(...colors) >= 4.5, `${theme} primary keyboard-pressed contrast`);
        } finally {
          // Do not submit the form: this checks the held activation state.
          await app.locator('#tab-btn-scratch').focus();
          await app.keyboard.up('Space');
        }
        assert.equal((await textRole(app.locator('#tab-btn-scratch'))).family,
          (await textRole(app.locator('body'))).family, `${theme} ${width}px modal tab font`);
        assert.ok(await createDialog.evaluate(element => element.scrollWidth <= element.clientWidth),
          `${theme} ${width}px modal content overflow`);
        await app.screenshot({path: path.join(artifacts, `modal-${theme}-${width}-${hasTouch ? 'touch' : 'mouse'}.png`)});
        await createDialog.locator('.modal-close').click();
        assert.ok(!(await createDialog.isVisible()));
        assert.equal(await app.evaluate(() => document.activeElement.id), 'btn-modal-new-project',
          'Closing a dialog restores focus to its opener');
        assert.equal(await app.locator('.chip').first().evaluate(el => getComputedStyle(el).transitionDuration), '0s');
        await app.locator('#tab-view-analysis').click();
        await app.locator('#manuscript-analysis-toggle').click();
        const minimum = hasTouch ? 44 : 24;
        const paragraph = app.locator('.chip').first();
        const paragraphTargets = await app.locator('#chapters .chip').evaluateAll(elements => elements.map(element => {
          const box = element.getBoundingClientRect();
          return {width: box.width, height: box.height};
        }));
        assert.ok(paragraphTargets.length > 0 && paragraphTargets.every(box => box.width >= minimum && box.height >= minimum),
          `${theme} paragraph targets: ${JSON.stringify(paragraphTargets)}`);
        await paragraph.focus();
        await app.keyboard.down('Space');
        try {
          const pressed = await paragraph.boundingBox();
          assert.ok(pressed.width >= minimum && pressed.height >= minimum,
            `${theme} pressed paragraph target: ${JSON.stringify(pressed)}`);
        } finally { await app.keyboard.up('Space'); }
        await app.locator('#workbench-overview-open').click();
        await openAnalysisSection(app, 'style');
        await app.locator('#style-tab-dimensions').click();
        const denseTargets = await app.locator('.dim-ctl:visible').evaluateAll(elements => elements.map(element => {
          const box = element.getBoundingClientRect();
          return {width: box.width, height: box.height};
        }));
        assert.ok(denseTargets.length > 0 && denseTargets.every(box => box.width >= minimum && box.height >= minimum),
          `${theme} paragraph and dimension targets: ${JSON.stringify(denseTargets)}`);
        assert.equal(await site.locator('html').evaluate(el => getComputedStyle(el).scrollBehavior), 'auto');
        assert.equal(await site.locator('.ctl').first().evaluate(el => getComputedStyle(el).transitionDuration), '0s');
        const heatmapColors = await app.locator('td.z[style]').evaluateAll(nodes => nodes.map(node => {
          const css = getComputedStyle(node);
          return [css.color, css.backgroundColor];
        }));
        assert.ok(heatmapColors.length > 0);
        heatmapColors.forEach(([text, fill]) => assert.ok(contrast(text, fill) >= 4.5, `${theme} heatmap label contrast`));
        const tenseColors = await app.evaluate(() => {
          const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
          const context = canvas.getContext('2d');
          const rgb = color => {
            context.clearRect(0, 0, 1, 1); context.fillStyle = color; context.fillRect(0, 0, 1, 1);
            return 'rgb(' + Array.from(context.getImageData(0, 0, 1, 1).data).slice(0, 3).join(',') + ')';
          };
          return ['present', 'past', 'mixed'].map(tense => {
            const badge = document.createElement('span');
            badge.className = 'badge tense-' + tense; badge.textContent = tense;
            document.body.append(badge);
            const css = getComputedStyle(badge);
            const colors = [tense, rgb(css.color), rgb(css.backgroundColor)];
            badge.remove(); return colors;
          });
        });
        tenseColors.forEach(([tense, text, fill]) => assert.ok(contrast(text, fill) >= 4.5,
          `${theme} ${tense} badge text contrast: ${text} / ${fill}`));
        await app.locator('#tab-view-analysis').focus();
        await app.keyboard.press('Enter');
        await app.locator('#btn-modal-new-project').click();
        await createDialog.waitFor({state:'visible'});
        await app.locator('#tab-btn-scratch').click();
        for (const [page, selector, label] of [[app, '#btn-submit-create-project', 'app'], [site, '#exercise-cta', 'site']]) {
          const control = page.locator(selector).filter({visible: true}).first();
          await control.focus();
          await page.keyboard.press('Shift+Tab');
          await page.keyboard.press('Tab');
          const style = await control.evaluate(el => {
            const css = getComputedStyle(el);
            return {id: el.id, disabled: el.disabled, focused: document.activeElement === el,
              color: css.color, background: css.backgroundColor, outline: css.outlineStyle,
              height: el.getBoundingClientRect().height, animation: css.animationName,
              coarse: matchMedia('(pointer: coarse)').matches};
          });
          assert.ok(style.focused, `${label} keyboard focus target`);
          assert.ok(contrast(style.color, style.background) >= 4.5, `${label} primary contrast`);
          assert.ok(style.height >= (style.coarse ? 44 : 40), `${label} target ${JSON.stringify(style)}`);
          assert.notEqual(style.outline, 'none', `${label} keyboard focus: ${JSON.stringify(style)}`);
          assert.equal(style.animation, 'none');
          await page.screenshot({path: path.join(artifacts, `${label}-${theme}-${width}-${hasTouch ? 'touch' : 'mouse'}.png`)});
          await page.addStyleTag({content: '* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }'});
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${label} text-spacing overflow at ${width}`);
          assert.ok(await control.isVisible());
        }
        await createDialog.locator('.modal-close').click();
        await site.locator('#themeToggle').click();
        assert.equal(await site.locator('html').getAttribute('data-theme'), 'light');
        await site.evaluate(() => localStorage.removeItem('lixity-theme'));
      }
      assert.deepEqual(errors, []);
      await context.close();
    }
    console.log(`Shared typography, identity labels, palette, action contrast, touch targets, focus, text-spacing, reduced motion and theme interaction passed. Screenshots: ${artifacts}`);
  } finally {
    if (browser) await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
