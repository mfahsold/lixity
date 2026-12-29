const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {awaitHeld} = require('./support/await-held.cjs');
const {startEditorProject} = require('./support/editor-project.cjs');
const {launchChromium, launchFirefox, modShortcut} = require('../../scripts/browser_tools.cjs');

async function checkSentenceOmission(browser) {
  const opening = '# Chapter\n\nA quiet morning beside the river.\n\n';
  const paragraph = 'Mara waited. She must go. Jonas knocked.';
  const ending = '\n\nShe must go.\n';
  const original = opening + paragraph + ending;
  const project = await startEditorProject(original, {prefix:'lixity-omission-'});
  const page = await browser.newPage({viewport:{width:320,height:680}});
  page.setDefaultTimeout(30000);
  try {
    const openStarted = performance.now();
    await page.goto(project.base);
    const panel = page.locator('#chapters .ptext').nth(1);
    const actions = panel.locator('.reader-paragraph-actions');
    await actions.waitFor();
    const openReaderMs = performance.now() - openStarted;
    await actions.click();
    await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
    const trial = page.locator('#reader-inspector-body .reader-sentence-trial');
    await trial.locator('..').locator('summary').click();
    const preview = trial.locator('[data-reader-action=preview-omission]');
    const toggle = trial.locator('button[data-omitted]');
    await trial.locator('select').selectOption('1');
    assert.ok(await preview.isHidden());
    await toggle.click();
    await preview.waitFor();
    await toggle.click();
    assert.ok(await preview.isHidden());
    await toggle.click();
    await trial.locator('input[type=checkbox]').check();
    const shorter = 'Mara waited. Jonas knocked.';
    assert.equal(await trial.locator('p[aria-live]').textContent(), shorter);
    await preview.press('Enter');
    const draft = page.locator('#manuscript-comparison-draft');
    await draft.waitFor();
    const expected = opening + shorter + ending;
    assert.equal(await draft.inputValue(), expected);
    const editStarted = performance.now();
    await page.locator('#manuscript-comparison-use').click();
    await page.locator('#manuscript-editor-host .cm-content').waitFor();
    const adoptDraftMs = performance.now() - editStarted;
    assert.equal(await page.evaluate(() => window.LixityManuscriptEditor.currentLine()), 5);
    assert.equal(fs.readFileSync(project.source, 'utf8'), original);
    const saveStarted = performance.now();
    await page.locator('#manuscript-save').click();
    await page.locator('#manuscript-save-status[data-state=saved]').waitFor();
    const saveConfirmedMs = performance.now() - saveStarted;
    assert.equal(fs.readFileSync(project.source, 'utf8'), expected);
    const reopenStarted = performance.now();
    await Promise.all([page.waitForNavigation(), page.locator('#manuscript-close').click()]);
    await page.locator('.reader-revision-matches').filter({hasText:'1 → 0'}).waitFor();
    const reopenReaderMs = performance.now() - reopenStarted;
    assert.equal(await page.locator('.reader-inspector-target .ptext-inner > p').textContent(), shorter);
    console.log(JSON.stringify({
      journey: 'sentence-omission', platform: process.platform, architecture: process.arch,
      browser: browser.version(), inputBytes: Buffer.byteLength(original),
      openReaderMs: Math.round(openReaderMs), adoptDraftMs: Math.round(adoptDraftMs),
      saveConfirmedMs: Math.round(saveConfirmedMs), reopenReaderMs: Math.round(reopenReaderMs),
    }));
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkChapterOverview(browser) {
  const original = '## Tuesday\n\nA quiet morning beside the river.\n\n## Wednesday\n\nShe returned.';
  const project = await startEditorProject(original, {prefix:'lixity-chapter-', language:'de'});
  const page = await browser.newPage();
  try {
    await page.goto(project.base);
    const trigger = page.locator('[data-chapter-brief="1"]').first();
    const modal = page.locator('.chapter-brief[open]');
    for (const width of [1280,320]) {
      await page.setViewportSize({width,height:800});
      await trigger.click();
      await modal.getByText('River observation').waitFor();
      assert.ok(await modal.evaluate(d => [d, ...d.querySelectorAll('.modal-card, .modal-body')]
        .every(box => box.scrollWidth <= box.clientWidth + 1)), 'The overview must fit the dialog');
      await modal.locator('select').selectOption('2');
      await modal.locator('section').first().waitFor();
      assert.doesNotMatch(await modal.innerText(), /River observation/);
      await modal.locator('select').selectOption('1');
      await modal.locator('.brief-entry button').first().click();
      await modal.waitFor({state:'detached'});
      await page.locator('mark.motif-hit-current').first().waitFor();
    }
    await trigger.click();
    await modal.getByText('River observation').waitFor();
    fs.writeFileSync(project.source, original + '\n\nAn external edit.');
    await Promise.all([
      page.waitForResponse(r => r.url().includes('/chapter-brief?') && r.status() === 409),
      modal.locator('.brief-nav button').first().click(),
    ]);
    await modal.locator('[role=status]').filter({hasText:/neu/}).waitFor();
    assert.equal(await modal.locator('.brief-entry').count(), 0);
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkSaveConflict(browser) {
  const unchanged = ('Am Kai liegt ein Schiff. '.repeat(30) + '\n\n').repeat(86);
  const original = '# Kapitel\n\nA quiet morning beside the river.\n\n' + unchanged + 'Mara wartete.\n\n' + unchanged + 'Am Ende.';
  assert.ok(original.length * 2 > 240000, 'A local edit in a novel must fit the bounded comparison');
  const external = original.replace('wartete', 'ging');
  const project = await startEditorProject(original, {prefix:'lixity-conflict-', language:'de'});
  const page = await browser.newPage({viewport:{width:1440, height:900}});
  const posts = [];
  page.on('request', request => {
    if (request.method() === 'POST' && /\/manuscript-(?:edit|compare)$/.test(request.url())) posts.push(request.url());
  });
  try {
    await page.goto(project.base);
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').click();
    fs.writeFileSync(project.source, external);
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.insertText(' Mein Entwurf.');
    const status = page.locator('#manuscript-save-status[data-state=conflict]');
    await status.filter({hasText:'Dein Entwurf ist gesichert.'}).waitFor();
    const compare = page.locator('#manuscript-save-notice').getByRole('button', {name:'Fassungen vergleichen'});
    const later = page.getByRole('button', {name:'Später entscheiden'});
    for (const width of [840, 1024, 1280, 1380, 1440, 1600, 1920, 390, 320]) {
      await page.setViewportSize({width, height:width < 840 ? 680 : 900});
      const layout = await status.evaluate(async node => {
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        const bounds = selector => document.querySelector(selector).getBoundingClientRect();
        const message = node.getBoundingClientRect(), host = bounds('#manuscript-editor-host');
        const buttons = Array.from(node.parentElement.querySelectorAll('button'), button => button.getBoundingClientRect());
        return {
          width:message.width, height:message.height, top:message.top, editor:host.top,
          controls:buttons.length === 2 && buttons.every(b => b.left >= 0 && b.right <= innerWidth &&
            b.height > 0 && b.bottom <= host.top && (b.top >= message.bottom - 1 || b.left >= message.right - 1)),
          overflow:document.documentElement.scrollWidth > innerWidth,
        };
      });
      assert.ok(layout.width >= Math.min(width * .65, 400) && layout.height < 115 && layout.top >= 0 &&
        layout.editor < (width < 840 ? 570 : 500) && layout.controls && !layout.overflow,
      'Conflict and manuscript must fit at ' + width + 'px: ' + JSON.stringify(layout));
    }
    await compare.click();
    const changes = page.locator('#manuscript-comparison-text[open]');
    const marks = changes.locator('mark');
    await marks.first().waitFor();
    assert.ok(await marks.first().evaluate(node => {
      const body = node.closest('.modal-body'), box = node.getBoundingClientRect();
      const viewport = body.getBoundingClientRect();
      return box.top >= viewport.top && box.bottom <= viewport.bottom && body.scrollWidth <= body.clientWidth;
    }), 'The first change is visible without scrolling or horizontal overflow on a phone');
    assert.deepEqual((await marks.allTextContents()).slice(0, 2), ['wartete', 'ging']);
    await changes.locator('.manuscript-comparison-excerpt button').first().click();
    assert.ok(await page.locator('#manuscript-comparison-base').evaluate(field =>
      field.value.slice(field.selectionStart, field.selectionEnd) === 'wartete' && field.selectionStart > 60000));
    assert.equal(await page.locator('#manuscript-comparison .manuscript-comparison-grid small:visible').count(), 0);
    assert.equal(await page.locator('#manuscript-comparison-metrics').getAttribute('aria-expanded'), 'false');
    assert.equal(await page.locator('#manuscript-comparison-draft').inputValue(), original + ' Mein Entwurf.');
    await page.locator('#manuscript-comparison-cancel').click();
    await later.click();
    assert.match(await status.textContent(), /Speichern pausiert/);
    assert.ok(await compare.isVisible());
    assert.ok(await page.locator('.cm-content').evaluate(node => node === document.activeElement));
    await page.keyboard.insertText(' Weiter.');
    await page.keyboard.press(modShortcut('s'));
    await changes.waitFor();
    assert.match(await page.locator('#manuscript-comparison-draft').inputValue(), /Weiter\./);
    assert.equal(posts.length, 1, 'Deferring and comparing neither saves nor requests measurements');
    assert.equal(fs.readFileSync(project.source,'utf8'), external);
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkSharedComparison(browser) {
  const paragraph = 'A quiet morning beside the river.';
  const original = '## Arrival\n\n' + paragraph + '\n\n## Return\n\n' + paragraph + '\n';
  const project = await startEditorProject(original, {prefix:'lixity-shared-comparison-'});
  const page = await browser.newPage();
  const proposal = {number: 2, title: 'Return', original: paragraph, text: 'A noisy morning.'};
  const compare = changes => page.evaluate(
    input => window.LixityManuscriptEditor.openSharedComparison(input), {...proposal, ...changes});
  try {
    await page.goto(project.base);
    await page.locator('#manuscript-write').waitFor();
    await page.evaluate(() => window.LixityManuscriptEditor.setSharedDirty(true));
    assert.ok(await page.evaluate(() => window.LixityManuscriptEditor.isDirty()));
    assert.equal(await compare(), false);
    await page.evaluate(() => window.LixityManuscriptEditor.setSharedDirty(false));
    assert.equal(await compare({title: 'Arrival'}), false);
    assert.ok(await page.locator('#manuscript-editor').isHidden());
    assert.equal(await compare({original: 'A different morning.'}), false);
    assert.ok(await page.locator('#manuscript-editor').isHidden());
    assert.equal(await compare(), true);
    const expected = '## Arrival\n\n' + paragraph + '\n\n## Return\n\nA noisy morning.\n';
    assert.equal(await page.locator('#manuscript-comparison-draft').inputValue(), expected);
    await page.locator('#manuscript-comparison-use').click();
    assert.equal(fs.readFileSync(project.source, 'utf8'), original);
    assert.equal(await compare(), false);
    await page.locator('#manuscript-save').click();
    await page.locator('#manuscript-save-status[data-state=saved]').waitFor();
    assert.equal(fs.readFileSync(project.source, 'utf8'), expected);
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkLongPassagePreview(browser) {
  const line = 'Mara waited. She must go. Jonas knocked.';
  const prefix = '# Chapter\n\nA quiet morning beside the river.\n\n' + line + '\n\n' +
    ('A very long morning beside the river. '.repeat(30) + '\n\n').repeat(110) + '😀 Another day.\n\n';
  const original = prefix + line + '\n';
  const project = await startEditorProject(original, {prefix:'lixity-long-preview-'});
  const page = await browser.newPage({viewport:{width:320,height:568}});
  page.setDefaultTimeout(15000);
  try {
    await page.goto(project.base);
    await page.locator('#chapters .ptext').last().locator('.reader-paragraph-actions').click();
    await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
    await page.locator('#reader-inspector [data-reader-action=workshop]').click();
    await page.locator('#workshop-b-text').fill(line.replace('waited', 'slept'));
    await page.locator('#workshop-b button').first().click();
    await page.locator('#workshop-preview-draft').click();
    const text = page.locator('#manuscript-comparison-text');
    await text.locator('mark').first().waitFor();
    assert.deepEqual(await text.locator('mark').allTextContents(), ['waited', 'slept']);
    assert.ok(await text.evaluate(el => {
      const body = el.closest('.modal-body').getBoundingClientRect();
      return [...el.querySelectorAll('mark')].every(mark => {
        const rect = mark.getBoundingClientRect();
        return rect.top >= body.top && rect.bottom <= body.bottom;
      });
    }), 'Both changed words are in view on opening');
    await text.locator('.manuscript-comparison-excerpt button').last().click();
    const draft = page.locator('#manuscript-comparison-draft');
    const start = prefix.length + line.indexOf('waited');
    assert.deepEqual(await draft.evaluate(el => [el.selectionStart, el.selectionEnd]), [start, start + 5]);
    assert.ok(await draft.evaluate(el => el.scrollTop + el.clientHeight >= el.scrollHeight - 2));
    await draft.press('ArrowRight');
    await page.keyboard.type(' soundly');
    assert.deepEqual(await text.locator('mark').allTextContents(), ['waited', 'slept soundly'],
      'Manual edits replace the initial passage preview with the current bounded diff');
    await page.locator('#manuscript-comparison-use').click();
    assert.equal(await page.evaluate(() => window.LixityManuscriptEditor.currentLine()), prefix.split('\n').length);
    await page.keyboard.type(' again');
    await page.locator('.cm-focused .cm-line').filter({hasText:'Mara slept soundly again.'}).waitFor();
    assert.equal(fs.readFileSync(project.source, 'utf8'), original);
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkWorkshopProposal(browser) {
  const line = 'The letter was written. It must go. It might wait. It must arrive.';
  const original = '# Chapter\n\nA quiet morning beside the river.\n\n' + line + '\n\n' + line + '\n';
  const proposal = '😀 I noticed the ticket. I must pay $& and $1. I can wait. I must arrive.';
  const project = await startEditorProject(original, {prefix:'lixity-workshop-'});
  const page = await browser.newPage({viewport:{width:390,height:844}});
  page.setDefaultTimeout(30000);
  try {
    const file = () => fs.readFileSync(project.source, 'utf8');
    const preview = page.locator('#workshop-preview-draft');
    async function prepare() {
      await page.goto(project.base);
      await page.locator('#chapters .ptext').nth(2).locator('.reader-paragraph-actions').click();
      await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
      await page.locator('#reader-inspector [data-reader-action=workshop]').click();
      const b = page.locator('#workshop-b-text');
      assert.equal(await b.inputValue(), line);
      await page.locator('#workshop-b button').first().click();
      assert.ok(await preview.isHidden());
      await b.fill(proposal);
      await preview.waitFor();
    }
    await prepare();
    fs.writeFileSync(project.source, original + '\nAnother line.\n');
    await preview.click();
    await page.locator('#manuscript-opening-error').waitFor();
    assert.ok(await page.locator('#manuscript-comparison').isHidden());
    assert.equal(file(), original + '\nAnother line.\n');
    fs.writeFileSync(project.source, original);
    await prepare();
    await preview.click();
    await page.locator('#manuscript-comparison').waitFor();
    const expected = '# Chapter\n\nA quiet morning beside the river.\n\n' + line + '\n\n' + proposal + '\n';
    assert.equal(await page.locator('#manuscript-comparison-draft').inputValue(), expected);
    assert.equal(file(), original);
    await page.locator('#manuscript-comparison-use').click();
    assert.equal(await page.evaluate(() => window.LixityManuscriptEditor.currentLine()), 7);
    assert.equal(file(), original);
    await page.locator('#manuscript-save').click();
    await page.locator('#manuscript-save-status[data-state=saved]').waitFor();
    assert.equal(file(), expected);
    await page.addInitScript(() => {
      const key = 'lixity:editor-return:' + location.pathname + location.search;
      window.savedReturn = JSON.parse(sessionStorage.getItem(key));
    });
    const evidence = await holdRead(page, '**/paragraph-evidence?*');
    await Promise.all([page.waitForNavigation(), page.locator('#manuscript-close').click()]);
    await page.locator('#reader-inspector [data-reader-action=workshop]').waitFor();
    const summary = page.locator('#reader-inspector-body .reader-revision-matches');
    // A click before verification finishes must open the same match as a later click.
    await summary.locator('#revision-match-modal').click();
    await evidence.requested();
    await evidence.deliver();
    const earlyQuote = page.locator('#analysis-evidence-card blockquote');
    await earlyQuote.waitFor();
    assert.equal(await earlyQuote.innerText(), 'can');
    await page.keyboard.press('Escape');
    await earlyQuote.waitFor({state:'hidden'});
    await summary.getByText(/1 added · 1 removed/).waitFor();
    assert.ok(!JSON.stringify(await page.evaluate(() => window.savedReturn)).includes('might'));
    const changes = await summary.innerText();
    for (const [layer, delta] of [['passive', '1 → 0'], ['modal', '3 → 3']]) {
      const label = await page.locator('#style-layer option[value="' + layer + '"]').textContent();
      assert.ok(changes.includes(label + ' ' + delta), changes);
    }
    assert.match(changes, /0 → 1/);
    assert.ok(await summary.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
    assert.equal(await summary.locator('button').count(), 2);
    const originalLayer = await page.locator('#style-layer').inputValue();
    for (const [layer, word] of [['filter', 'noticed'], ['modal', 'can']]) {
      const match = summary.locator('#revision-match-' + layer);
      if (layer === 'modal') await match.click();
      else await match.press('Enter');
      const card = page.locator('#analysis-evidence-card');
      await card.waitFor();
      assert.equal(await card.locator('blockquote').innerText(), word);
      if (layer === 'modal') {
        assert.match(await match.innerText(), /1 added · 1 removed/);
        await card.getByRole('button', {name:'Previous match'}).click();
        assert.equal(await card.locator('blockquote').innerText(), 'must');
      }
      await page.keyboard.press('Escape');
      await card.waitFor({state:'hidden'});
      assert.ok(await match.evaluate(node => node === document.activeElement));
      assert.equal(await page.locator('#style-layer').inputValue(), originalLayer || 'filter');
    }
    const target = page.locator('#chapters .reader-inspector-target');
    assert.equal(await target.getAttribute('data-start'), '7');
    assert.equal(await target.evaluate(node => paragraphContent[node.id][0]), proposal);
    await page.locator('#reader-inspector [data-reader-action=workshop]').click();
    assert.equal(await page.locator('#workshop-a-text').inputValue(), proposal);
    await page.keyboard.press('Escape');
    // Escape cancels a pending inspection even if its comparison finishes later.
    await page.evaluate(() => {
      sessionStorage.setItem('lixity:editor-return:' + location.pathname + location.search, JSON.stringify(window.savedReturn));
    });
    const canceled = await holdRead(page, '**/paragraph-evidence?*');
    await page.reload();
    const modal = summary.locator('#revision-match-modal');
    await modal.press('Enter');
    await canceled.requested();
    await page.keyboard.press('Escape');
    await canceled.deliver();
    await summary.getByText(/1 added · 1 removed/).waitFor();
    assert.ok(await page.locator('#analysis-evidence-card').isHidden());
    assert.ok(await modal.evaluate(node => node === document.activeElement));
    // Replay the same return with a different settings identity.
    await page.evaluate(() => {
      window.savedReturn.review.before.project = 'different-settings';
      sessionStorage.setItem('lixity:editor-return:' + location.pathname + location.search, JSON.stringify(window.savedReturn));
    });
    await page.reload();
    await target.waitFor();
    assert.equal(await summary.count(), 0);
  } finally {
    await page.close();
    await project.close();
  }
}

async function holdRead(page, urlPattern) {
  let markRequested, release, markDelivered;
  const requested = new Promise(resolve => {markRequested = resolve;});
  const held = new Promise(resolve => {release = resolve;});
  const delivered = new Promise(resolve => {markDelivered = resolve;});
  const handle = async route => {
    const response = await route.fetch();
    markRequested();
    await held;
    try {await route.fulfill({response});}
    catch (_) { /* The UI may have already aborted this read. */ }
    finally {markDelivered();}
  };
  await page.route(urlPattern, handle, {times: 1});
  return {
    requested: () => awaitHeld(requested, urlPattern),
    async deliver() {
      release();
      await awaitHeld(delivered, 'delivery of ' + urlPattern);
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    },
  };
}

(async () => {
  const original = '# A synthetic chapter\n\nA **quiet** morning beside the *river*.\n';
  const project = await startEditorProject(original, {prefix: 'lixity-editor-'});
  const {base, root, source} = project;
  let browser;
  try {
    browser = await (process.argv.includes('--firefox') ? launchFirefox() : launchChromium());
    await checkSentenceOmission(browser);
    await checkChapterOverview(browser);
    await checkSaveConflict(browser);
    await checkSharedComparison(browser);
    await checkWorkshopProposal(browser);
    await checkLongPassagePreview(browser);
    const page = await browser.newPage({viewport: {width: 1440, height: 900}});
    // Match the native dialog plugin's Promise-returning cancellation.
    await page.addInitScript(() => {window.confirm = async () => false;});
    page.setDefaultTimeout(15000);
    await page.goto(base);
    assert.equal(await page.evaluate(() => Boolean(window.LixityLog && typeof window.LixityLog.event === 'function' && typeof window.setLixityDebug === 'function')), true, 'Structured browser logging API is mounted');
    assert.equal(await page.locator('#manuscript-close').isHidden(), true, 'Close writing button is hidden before entering Write mode');
    const legend = page.locator('#layer-legend');
    await page.locator('#manuscript-analysis-toggle').click();
    await page.locator('#style-layer').selectOption('asl');
    await page.locator('#reader-analysis-options > summary').click();
    await legend.locator('summary').click();
    assert.equal(await legend.isVisible(), true, 'An expanded reader legend reproduces the transition into writing');
    await page.locator('#manuscript-write').click({timeout: 5000});
    await page.locator('.cm-content').waitFor();
    await page.locator('#manuscript-recovery option').first().waitFor({state: 'attached'});
    assert.equal(await page.locator('#manuscript-close').isVisible(), true, 'Close writing button is visible while editing');
    assert.equal(await page.locator('#manuscript-write').isHidden(), true, 'Write button is replaced by Close writing while editing');
    assert.equal(await page.locator('#manuscript-reader-controls').isHidden(), true, 'Reader toolbar is hidden in Write mode so only one unified editor toolbar is shown');
    assert.equal(await legend.isHidden(), true, 'The reader analysis legend is hidden while writing');
    const appearance = page.locator('.manuscript-editor-toolbar #reader-settings');
    const appearanceTrigger = appearance.locator('summary');
    const scroller = page.locator('#manuscript-editor-host .cm-scroller');
    const typography = () => scroller.evaluate(element => {
      const style = getComputedStyle(element);
      const size = parseFloat(style.fontSize);
      return {size, leading: parseFloat(style.lineHeight) / size, width: element.clientWidth};
    });
    await page.waitForFunction(() => {
      const content = document.querySelector('#manuscript-editor-host .cm-content');
      const spans = Array.from(content.querySelectorAll('.cm-line span'));
      const styled = (text, check) => spans.some(span => span.textContent.includes(text) && check(getComputedStyle(span)));
      const bodySize = parseFloat(getComputedStyle(content).fontSize);
      return styled('A synthetic chapter', style => parseFloat(style.fontSize) > bodySize) &&
        styled('quiet', style => parseFloat(style.fontWeight) > 400) &&
        styled('river', style => style.fontStyle === 'italic') &&
        content.textContent.includes('**quiet** morning beside the *river*');
    });
    const initialTypography = await typography();
    await appearanceTrigger.press('Enter');
    const larger = appearance.locator('#reader-text-larger');
    await larger.click();
    const enlargedTypography = await typography();
    assert.ok(enlargedTypography.size > initialTypography.size, 'Text size applies to the actual editor');
    await appearance.locator('[data-reader-choice=narrow]').click();
    assert.ok((await typography()).width < enlargedTypography.width, 'Narrow text width applies to the editor');
    const compact = appearance.locator('[data-reader-choice=compact]');
    await compact.click();
    assert.ok((await typography()).leading < enlargedTypography.leading, 'Compact line spacing applies to the editor');
    await compact.press('Escape');
    assert.equal(await appearance.evaluate(node => node.open), false, 'Escape closes appearance from within the controls');
    assert.equal(await appearanceTrigger.evaluate(node => node === document.activeElement), true, 'Escape restores keyboard focus');
    assert.equal(fs.readFileSync(source, 'utf8'), original, 'Appearance changes leave manuscript bytes intact');
    const versions = page.locator('#manuscript-versions > summary');
    assert.equal(await page.locator('#manuscript-recovery').isHidden(), true);
    await versions.press('Enter');
    assert.equal(await page.locator('#manuscript-recovery').isVisible(), true, 'Versions opens with the keyboard');
    await versions.press('Escape');
    assert.equal(await page.locator('#manuscript-recovery').isHidden(), true);
    const editorToolbarBox = await page.locator('.manuscript-editor-toolbar').boundingBox();
    assert.ok(editorToolbarBox && editorToolbarBox.height <= 60, 'Unified editor toolbar fits on a single desktop row');
    assert.equal(await page.evaluate(() => Boolean(window.LixityChrome && typeof window.LixityChrome.hide === 'function' && typeof window.LixityChrome.reveal === 'function')), true, 'Central LixityChrome auto-hide controller is mounted');
    await page.locator('.cm-content').focus();
    await page.mouse.move(780, 460);
    // A normal pause in writing must not start the shared idle fade.
    await page.waitForTimeout(3900);
    assert.equal(await page.locator('.manuscript-editor-toolbar').evaluate(node => getComputedStyle(node).opacity), '1');
    for (const [width, fontSize] of [[390, '100%'], [320, '200%']]) {
      await page.setViewportSize({width, height: 844});
      await page.evaluate(size => { document.documentElement.style.fontSize = size; }, fontSize);
      await page.waitForFunction(() => document.querySelector('.manuscript-editor-toolbar').getBoundingClientRect().bottom <= innerHeight);
      assert.deepEqual(await page.evaluate(() => {
        const reachable = selector => {
          const control = document.querySelector(selector);
          const rect = control.getBoundingClientRect();
          return rect.left >= 0 && rect.right <= innerWidth && rect.top >= 0 && rect.bottom <= innerHeight &&
            control.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
        };
        const status = document.querySelector('#manuscript-save-status');
        return {
          fit: document.documentElement.scrollWidth <= innerWidth,
          actions: reachable('#manuscript-edit-actions'),
          appearance: reachable('#reader-settings > summary'),
          versions: reachable('#manuscript-versions > summary'),
          close: reachable('#manuscript-close'),
          status: status.clientWidth > 0 && status.scrollWidth <= status.clientWidth && status.scrollHeight <= status.clientHeight,
        };
      }), {fit: true, actions: true, appearance: true, versions: true, close: true, status: true}, `Writing tools at ${width}px and ${fontSize} text`);
      await appearanceTrigger.press('Enter');
      const appearanceBody = appearance.locator('.reader-settings-body');
      assert.equal(await appearanceBody.evaluate(element => {
        const bounds = element.getBoundingClientRect();
        return bounds.left >= 0 && bounds.right <= innerWidth + 1 &&
          bounds.top >= 0 && bounds.bottom <= innerHeight + 1 &&
          element.scrollWidth <= element.clientWidth + 1;
      }), true, `Appearance opens within the viewport at ${width}px and ${fontSize} text`);
      const relaxed = appearance.locator('[data-reader-choice=relaxed]');
      await relaxed.click();
      assert.equal(await relaxed.getAttribute('aria-pressed'), 'true');
      await compact.click();
      await compact.press('Escape');
      assert.equal(await appearance.evaluate(node => node.open), false);
      assert.equal(await appearanceTrigger.evaluate(node => node === document.activeElement), true);
    }
    await page.evaluate(() => { document.documentElement.style.fontSize = ''; });
    await page.setViewportSize({width: 1440, height: 900});
    assert.equal(await page.locator('.cm-content').getAttribute('spellcheck'), 'false', 'CodeMirror editor disables browser spellcheck underlines');
    assert.equal(await page.locator('.cm-content').getAttribute('tabindex'), '0', 'The editable text is reachable in the sequential tab order');
    assert.equal(await page.locator('#manuscript-recover').isHidden(), true, 'Recover button stays hidden until a recovery entry is selected');
    assert.equal(await page.locator('#manuscript-discard').isHidden(), true, 'Discard button stays hidden until a recovery entry is selected');
    await page.locator('#manuscript-undo').focus();
    await page.keyboard.press('f');
    await page.keyboard.press('d');
    assert.equal(await page.locator('body').evaluate(body => body.matches('.reader-focus, .reader-direct-speech')), false,
      'Writing controls do not activate hidden reader shortcuts');
    const modifier = await page.evaluate(() => /Mac/.test(navigator.platform) ? 'Cmd' : 'Ctrl');
    assert.equal(await page.locator('#lixity-tooltip kbd').textContent(), `${modifier}+Z`,
      'Editor undo help uses the platform modifier');
    assert.equal(await page.locator('#manuscript-read').count(), 0, 'Consolidated Read & Refresh button is removed');
    if (!process.argv.includes('--firefox')) {
      const original = fs.readFileSync(source, 'utf8');
      const cdp = await page.context().newCDPSession(page);
      await page.locator('.cm-content').click();
      await page.keyboard.press(modShortcut('End'));
      await cdp.send('Input.imeSetComposition', {text: '日本', selectionStart: 2, selectionEnd: 2});
      await page.waitForFunction(() => document.querySelector('.cm-content').textContent.includes('日本'));
      // Leave the composition uncommitted beyond the idle autosave interval.
      await page.waitForTimeout(1200);
      assert.equal(fs.readFileSync(source, 'utf8'), original, 'Autosave waits for composition to finish');
      await cdp.send('Input.insertText', {text: '日本語'});
      const saved = () => document.querySelector('#manuscript-save-status').dataset.state === 'saved';
      await page.waitForFunction(saved);
      assert.equal((fs.readFileSync(source, 'utf8').match(/日本語/g) || []).length, 1);
      await page.keyboard.press(modShortcut('z'));
      await page.waitForFunction(saved);
      assert.equal(fs.readFileSync(source, 'utf8'), original, 'Undo restores the exact manuscript');
      await cdp.detach();
    }
    // A loaded comparison has a Cancel button. A pending read has no dialog yet.
    await versions.click();
    await page.locator('#manuscript-compare').click();
    await page.locator('#manuscript-comparison-cancel').click();
    await page.locator('#manuscript-comparison').waitFor({state: 'hidden'});
    const compareRead = await holdRead(page, '**/manuscript-edit');
    await page.locator('#manuscript-compare').click();
    await compareRead.requested();
    assert.ok(await page.locator('#manuscript-comparison').isHidden());
    await versions.click();
    await page.locator('#manuscript-close').click();
    await page.waitForFunction(() => !document.body.classList.contains('manuscript-writing'));
    assert.equal(await page.locator('#manuscript-editor').isHidden(), true, 'Close writing hides the editor section');
    assert.equal(await page.locator('#manuscript-close').isHidden(), true, 'Close writing hides itself');
    assert.equal(await page.locator('#manuscript-write').isVisible(), true, 'Close writing restores the Write button');
    assert.equal(await legend.isVisible(), true, 'Closing writing restores the active reading legend');
    const readerAppearance = page.locator('#manuscript-reader-controls #reader-settings');
    assert.equal(await readerAppearance.isVisible(), true, 'Clean exit docks appearance settings back into the reader');
    assert.equal(await readerAppearance.evaluate(node => node.open), false, 'The restored appearance disclosure starts closed');
    assert.equal(await page.locator('#reader-settings').count(), 1, 'Both modes share a single appearance control');
    assert.equal(await readerAppearance.locator('#reader-width').inputValue(), 'narrow');
    assert.equal(await readerAppearance.locator('#reader-spacing').inputValue(), 'compact');
    assert.equal(await page.locator('#reader-analysis-options').evaluate(node => node.open), true);
    assert.equal(await legend.locator('details').evaluate(node => node.open), true, 'The reading disclosure keeps its state');
    await compareRead.deliver();
    assert.ok(await page.locator('#manuscript-comparison').isHidden(), 'A late comparison leaves Reader visible');
    assert.equal(await page.evaluate(() => document.activeElement && document.activeElement.id), 'manuscript-write', 'Close writing returns focus to #manuscript-write');
    // Closing after edits flushes pending changes and reloads the reading view.
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').waitFor();
    await page.locator('.cm-content').click();
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type('New sentence.');
    await Promise.all([page.waitForNavigation(), page.locator('#manuscript-close').click()]);
    await page.locator('#chapters').waitFor();
    assert.match(await page.locator('#chapters').innerText(), /New sentence\./);
    assert.match(fs.readFileSync(source, 'utf8'), /New sentence/, 'Close writing flushes dirty text before returning');
    await page.waitForFunction(() => document.activeElement?.id === 'manuscript-write');
    assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true',
      'Restoring Write focus after reload does not open its tooltip');
    await page.evaluate(() => { if (document.activeElement) document.activeElement.blur(); window.LixityChrome.hide(); });
    assert.equal(await page.evaluate(() => document.body.classList.contains('chrome-autohidden')), true, 'Auto-hidden chrome hides reader controls');
    await page.locator('#chapters .ptext').first().click();
    assert.equal(await page.evaluate(() => document.body.classList.contains('chrome-autohidden')), false, 'Clicking prose reveals auto-hidden reader navigation');
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').click();
    await page.keyboard.type(' Temp.');
    await page.keyboard.press(modShortcut('z'));
    assert.doesNotMatch(await page.locator('.cm-content').innerText(), /Temp\./, 'Undo reverts typed text in Write mode');
    fs.writeFileSync(source, '# External\n\nChanged elsewhere.\n');
    await page.keyboard.type('My retained draft.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'conflict');
    assert.equal(fs.readFileSync(source, 'utf8'), '# External\n\nChanged elsewhere.\n');
    page.on('dialog', dialog => dialog.accept());
    await page.reload();
    await page.locator('#manuscript-write').click();
    await page.locator('#manuscript-recovery option[value]:not([value=""])').first().waitFor({state: 'attached'});
    await versions.click();
    const draft = await page.locator('#manuscript-recovery option[data-kind="draft"]').first().getAttribute('value');
    await page.locator('#manuscript-recovery').selectOption(draft);
    const oldMenuRead = await holdRead(page, '**/manuscript-edit?recovery=*');
    await page.locator('#manuscript-recover').click();
    await oldMenuRead.requested();
    await versions.press('Escape');
    await versions.press('Enter');
    await oldMenuRead.deliver();
    assert.ok(await page.locator('#manuscript-recovery').isVisible(), 'Versions stays open on return');
    assert.ok(await versions.evaluate(node => node === document.activeElement), 'A closed version request cannot steal focus after reopening');
    assert.doesNotMatch(await page.locator('.cm-content').innerText(), /My retained draft/, 'Reopening Versions cannot revive an old recovery request');

    const delayedRecovery = await holdRead(page, '**/manuscript-edit?recovery=*');
    await page.locator('#manuscript-recover').click();
    await delayedRecovery.requested();
    await page.locator('.cm-content').click();
    await page.keyboard.press(modShortcut('End'));
    // One undo must reverse this entire edit even on a slow browser connection.
    await page.keyboard.insertText('Concurrent typing.');
    await delayedRecovery.deliver();
    assert.match(await page.locator('.cm-content').innerText(), /Concurrent typing/, 'Delayed recovery must not replace newer typing');
    assert.doesNotMatch(await page.locator('.cm-content').innerText(), /My retained draft/);
    await page.keyboard.press(modShortcut('z'));
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    assert.equal(fs.readFileSync(source, 'utf8'), '# External\n\nChanged elsewhere.\n', 'Undo restores the file before recovery');
    await versions.click();
    await page.locator('#manuscript-recover').click();
    await page.waitForFunction(() => document.querySelector('.cm-content').innerText.includes('My retained draft'));
    assert.match(await page.locator('.cm-content').innerText(), /My retained draft/);
    assert.equal(fs.readFileSync(source, 'utf8'), '# External\n\nChanged elsewhere.\n', 'Recovery must not auto-overwrite external changes');
    await page.screenshot({path: path.join(root, 'desktop.png')});
    await page.evaluate(() => document.documentElement.style.colorScheme = 'dark');
    assert.equal(await page.locator('.cm-editor').evaluate(el => getComputedStyle(el).color), 'rgb(238, 242, 248)');
    await page.waitForFunction(() => getComputedStyle(document.body).backgroundColor === 'rgb(12, 16, 23)');
    await page.screenshot({path: path.join(root, 'desktop-dark.png')});
    await page.setViewportSize({width: 390, height: 844});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await page.screenshot({path: path.join(root, 'mobile.png')});
    await page.locator('#manuscript-save').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    await page.setViewportSize({width: 1440, height: 900});
    await versions.click();
    const recovery = page.locator('#manuscript-recovery');
    await recovery.selectOption(draft);
    const recoveryState = async () => {
      const response = await page.request.get(base + '/api/manuscript-edit');
      assert.equal(response.ok(), true);
      return response.json();
    };
    const originalRecovery = await recoveryState();
    const originalRow = originalRecovery.recovery.find(row => row.id === draft);
    assert.match(originalRow.token, /^[a-f0-9]{64}$/);
    const discardRequests = [];
    page.on('request', request => {
      if (request.url() === base + '/api/manuscript-edit-discard') discardRequests.push(request.postDataJSON());
    });
    const recoveryPrompt = page.getByRole('dialog', {name: 'Remove recovery copy?', exact: true});
    const removeRecovery = recoveryPrompt.getByRole('button', {name: 'Remove recovery copy', exact: true});
    await page.locator('#manuscript-discard').click();
    await recoveryPrompt.waitFor();
    assert.equal(discardRequests.length, 0, 'Showing the dialog must not delete recovery data');
    assert.deepEqual(await recoveryState(), originalRecovery);
    const cancelRecovery = recoveryPrompt.getByRole('button', {name: 'Cancel', exact: true});
    assert.equal(await cancelRecovery.evaluate(button => button === document.activeElement), true);
    await cancelRecovery.click();
    await recoveryPrompt.waitFor({state: 'hidden'});
    assert.equal(await recovery.inputValue(), draft);
    assert.equal(await recovery.isVisible(), true, 'Cancel keeps Versions open');
    assert.deepEqual(await recoveryState(), originalRecovery);

    await page.locator('#manuscript-discard').click();
    await recoveryPrompt.waitFor();
    await recovery.evaluate(select => {
      select.value = '';
      select.dispatchEvent(new Event('change', {bubbles: true}));
    });
    await removeRecovery.click();
    await recoveryPrompt.waitFor({state: 'hidden'});
    assert.equal(discardRequests.length, 0, 'An outdated confirmation cannot remove a recovery copy');
    assert.deepEqual(await recoveryState(), originalRecovery);

    // Replace the exact selected row in another client while the prompt is open.
    const discardUrl = base + '/api/manuscript-edit-discard';
    await recovery.selectOption(draft);
    await page.locator('#manuscript-discard').click();
    await recoveryPrompt.waitFor();
    const removedElsewhere = await page.request.post(discardUrl, {data:{document:originalRecovery.document,id:draft}});
    assert.equal(removedElsewhere.status(), 200);
    const replacementText = '# Another recovery copy\n\nRetain this text.\n';
    const replaceElsewhere = await page.request.post(base + '/api/manuscript-edit', {data:{
      document:originalRecovery.document, revision:'0'.repeat(64), operation:draft, text:replacementText,
    }});
    assert.equal(replaceElsewhere.status(), 409);
    const replacementState = await recoveryState();
    const replacement = replacementState.recovery.find(row => row.id === draft);
    assert.match(replacement.token, /^[a-f0-9]{64}$/);
    assert.notEqual(replacement.token, originalRow.token);
    const [rejectedRemoval] = await Promise.all([
      page.waitForResponse(response => response.url() === discardUrl), removeRecovery.click(),
    ]);
    assert.equal(rejectedRemoval.status(), 409);
    assert.deepEqual(discardRequests, [{document:originalRecovery.document,id:draft,expected_token:originalRow.token}]);
    await page.locator('#manuscript-save-status').filter({hasText:'This recovery copy changed.'}).waitFor();
    await recovery.locator(`option[value="${draft}"][data-token="${replacement.token}"]`).waitFor({state:'attached'});
    const reopenedCopy = await page.request.get(base + '/api/manuscript-edit', {params:{recovery:draft}});
    assert.equal(reopenedCopy.status(), 200);
    assert.equal((await reopenedCopy.json()).text, replacementText);
    assert.equal(fs.readFileSync(source, 'utf8'), originalRecovery.text);

    await recovery.selectOption(draft);
    await page.locator('#manuscript-discard').click();
    await removeRecovery.click();
    await recovery.locator(`option[value="${draft}"]`).waitFor({state: 'detached'});
    assert.deepEqual(discardRequests[1], {document:originalRecovery.document,id:draft,expected_token:replacement.token});
    assert.equal(discardRequests.length, 2);
    const afterRemoval = await recoveryState();
    assert.deepEqual(afterRemoval.recovery, replacementState.recovery.filter(row => row.id !== draft));
    assert.equal(afterRemoval.revision, originalRecovery.revision);
    assert.equal(fs.readFileSync(source, 'utf8'), originalRecovery.text);

    await page.locator('.cm-content').click();
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type(' Read cycle.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    assert.equal(await page.locator('#manuscript-analysis-freshness').isVisible(), true, 'The original workspace must label its stale analysis after editing');
    await Promise.all([page.waitForNavigation(), page.locator('#manuscript-close').click()]);
    await page.locator('#chapters').waitFor();
    assert.match(await page.locator('#chapters').innerText(), /Read cycle/);
    assert.equal(await page.locator('#manuscript-editor').isHidden(), true, 'Closing write mode after edits returns to the refreshed reading view');
    assert.equal(await page.locator('#manuscript-write').isVisible(), true);
    assert.equal(await page.locator('#manuscript-analysis-freshness').isHidden(), true, 'Reloaded analysis is fresh after closing write mode');
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').waitFor();
    await page.locator('.cm-content').click();
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type(' Cursor kept.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    await page.screenshot({path: path.join(root, 'reading-desktop.png')});
    await page.setViewportSize({width:390, height:844});
    await page.screenshot({path: path.join(root, 'reading-mobile.png')});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    fs.writeFileSync(source, '# Externally revised while reading\n');
    await page.locator('.cm-content').click();
    await page.keyboard.type(' My retained draft.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'conflict');
    assert.match(await page.locator('.cm-content').innerText(), /My retained draft/);
    assert.equal(fs.readFileSync(source, 'utf8'), '# Externally revised while reading\n');
    await page.setViewportSize({width:1440, height:900});
    await page.keyboard.type(' Later edits.');
    assert.match(await page.locator('#manuscript-save-status[data-state=conflict]').textContent(), /latest edits are in the editor/);
    await page.keyboard.press(modShortcut('s'));
    const conflictDraft = page.locator('#manuscript-comparison-draft');
    await conflictDraft.waitFor({timeout: 5000});
    assert.match(await conflictDraft.inputValue(), /Later edits/);
    await page.locator('#manuscript-comparison-cancel').click();
    assert.equal(fs.readFileSync(source, 'utf8'), '# Externally revised while reading\n');
    await page.locator('#manuscript-save').click();
    const editorText = page.locator('.cm-content');
    const beforeReplace = await editorText.innerText();
    const proposedDraft = await conflictDraft.inputValue() + '\nComparison draft.';
    await conflictDraft.fill(proposedDraft);
    const replacePrompt = page.getByRole('dialog', {name: 'Replace the unsaved text in the editor with this draft?', exact: true});
    const useDraft = replacePrompt.getByRole('button', {name: 'Use as draft', exact: true});
    await page.locator('#manuscript-comparison-use').click();
    await replacePrompt.waitFor();
    assert.equal(await editorText.innerText(), beforeReplace);
    await replacePrompt.getByRole('button', {name: 'Cancel', exact: true}).click();
    await replacePrompt.waitFor({state: 'hidden'});
    assert.equal(await conflictDraft.inputValue(), proposedDraft);
    assert.equal(await editorText.innerText(), beforeReplace);

    await page.locator('#manuscript-comparison-use').click();
    await replacePrompt.waitFor();
    const revisedDraft = proposedDraft + '\nNew comparison edit.';
    await conflictDraft.evaluate((field, value) => {
      field.value = value;
      field.dispatchEvent(new Event('input', {bubbles: true}));
    }, revisedDraft);
    await useDraft.click();
    await replacePrompt.waitFor({state: 'hidden'});
    assert.equal(await conflictDraft.isVisible(), true, 'The changed comparison stays open');
    assert.equal(await conflictDraft.inputValue(), revisedDraft);
    assert.equal(await editorText.innerText(), beforeReplace);

    await page.locator('#manuscript-comparison-use').click();
    await useDraft.click();
    await conflictDraft.waitFor({state: 'hidden'});
    assert.match(await editorText.innerText(), /New comparison edit\./);
    assert.equal(fs.readFileSync(source, 'utf8'), '# Externally revised while reading\n');
    await page.locator('#manuscript-save').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    assert.match(fs.readFileSync(source, 'utf8'), /Later edits/);
    // Check the real nested scroller, including a second gesture after its initial scroll event.
    const scrollPage = await browser.newPage({viewport: {width: 1440, height: 900}});
    try {
      await scrollPage.addInitScript(() => {window.confirm = async () => false;});
      fs.writeFileSync(source, '# A synthetic chapter\n\n' + 'A quiet morning beside the river.\n\n'.repeat(160));
      await scrollPage.goto(base);
      await scrollPage.locator('#manuscript-write').click();
      const scroller = scrollPage.locator('#manuscript-editor-host .cm-scroller');
      await scroller.hover();
      await scrollPage.mouse.wheel(0, 585);
      await scrollPage.waitForFunction(() => document.querySelector('#manuscript-editor-host .cm-scroller').scrollTop >= 500);
      await scrollPage.mouse.wheel(0, 220);
      await scrollPage.waitForFunction(() => document.querySelector('#manuscript-editor-host .cm-scroller').scrollTop >= 750);
      await scrollPage.waitForTimeout(240);
      assert.equal(await scrollPage.locator('.manuscript-editor-toolbar').evaluate(node => getComputedStyle(node).opacity), '1');
      await scrollPage.locator('#manuscript-versions > summary').click();
      assert.equal(await scrollPage.locator('#manuscript-compare').isVisible(), true);
      // Regression: backdrop click on dirty #manuscript-comparison must trigger cancel/confirm guard.
      await scrollPage.locator('#manuscript-compare').click();
      await scrollPage.locator('#manuscript-comparison').waitFor({state: 'visible'});
      const compareEditable = scrollPage.locator('#manuscript-comparison textarea:not([readonly])');
      await compareEditable.fill(await compareEditable.inputValue() + '\nUnsaved backdrop edit.');
      const discardPrompt = scrollPage.getByRole('dialog', {name: 'Discard changes to this comparison draft?', exact: true});
      await scrollPage.mouse.click(4, 4);
      await discardPrompt.waitFor();
      await discardPrompt.getByRole('button', {name: 'Cancel', exact: true}).click();
      await discardPrompt.waitFor({state: 'hidden'});
      assert.equal(await scrollPage.locator('#manuscript-comparison').evaluate(node => node.open), true, 'Dismissing discard prompt keeps comparison dialog open');
      assert.match(await compareEditable.inputValue(), /Unsaved backdrop edit\./);
      await scrollPage.mouse.click(4, 4);
      await discardPrompt.getByRole('button', {name: 'Discard changes', exact: true}).click();
      await scrollPage.locator('#manuscript-comparison').waitFor({state: 'hidden'});
    } finally {
      await scrollPage.close();
    }
    for (const words of [50000, 150000, 300000]) {
      const manuscript = '# Synthetic scale fixture\n\n' + ('Synthetic river morning words '.repeat(25) + '\n\n').repeat(words / 100);
      const start = performance.now();
      await page.evaluate(value => {
        if (window.scaleEditor) {window.scaleEditor.destroy(); document.getElementById('scale').remove();}
        const parent = document.createElement('div'); parent.id = 'scale'; document.body.prepend(parent);
        window.scaleEditor = LixityCodeMirror.mount(parent, value, () => {}, 'en', 'Scale fixture');
        window.scaleEditor.focus();
      }, manuscript);
      await page.locator('#scale .cm-content').waitFor();
      const loadMs = Math.round(performance.now() - start);
      const typingStart = performance.now();
      await page.keyboard.type('Typed.');
      assert.equal(await page.evaluate(() => window.scaleEditor.text().length), manuscript.length + 6);
      assert.ok(await page.locator('#scale .cm-line').count() < 1000, 'Long manuscript is viewport-rendered');
      console.log(JSON.stringify({words, mountMs: loadMs, sixKeystrokesMs: Math.round(performance.now() - typingStart), bytes: Buffer.byteLength(manuscript)}));
    }
    console.log('Editor flow passed. Screenshots: ' + root);
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      await project.close();
    }
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
