const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {startEditorProject} = require('./support/editor-project.cjs');
const {launchChromium, launchFirefox, modShortcut, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
(async () => {
  const wrappedProse = 'The boats set out before daybreak, while the river was still and the landing was quiet. '.repeat(5).trim();
  const original = '# Synthetic chapter\n\nA quiet morning beside the river.\n\n```\nliteral code sample\n```\n\n' +
    wrappedProse + '\n\nCafé river. Café river.\n';
  const reviewed = '# Reviewed\n\nDr. Vale waits. She turns.\n';
  const external = '# External\n\n“Rain falls.” Storm clouds bring rain again soon.\n';
  const project = await startEditorProject(original, {prefix: 'lixity-editor-features-', keepArtifacts: true});
  const {base, root, source} = project;
  let browser;
  try {
    browser = await (process.argv.includes('--firefox') ? launchFirefox() : launchChromium());
    const page = await browser.newPage({viewport:{width:1440,height:900}}); page.setDefaultTimeout(30000);
    async function checkHelp(selector, name, description) {
      const control = page.locator(selector);
      await control.focus();
      await expect(control).toHaveAccessibleName(name);
      await expect(control).toHaveAccessibleDescription(description);
      const tip = page.locator('#lixity-tooltip');
      await expect(tip).toBeVisible();
      const box = await tip.boundingBox();
      const viewport = page.viewportSize();
      assert.ok(box && box.x >= 0 && box.y >= 0 &&
        box.x + box.width <= viewport.width && box.y + box.height <= viewport.height);
      await page.keyboard.press('Escape');
      await expect(tip).toHaveAttribute('aria-hidden', 'true');
    }
    const outsideWorkspace = [];
    page.on('request', request => {
      const url = new URL(request.url());
      if (/^https?:$/.test(url.protocol) && url.origin !== new URL(base).origin) outsideWorkspace.push(url.origin);
    });
    let holdInitial = true, initialMeasured, releaseInitial, initialDelivered;
    const initialPulseMeasured = new Promise(resolve => {initialMeasured = resolve;});
    const initialPulseHeld = new Promise(resolve => {releaseInitial = resolve;});
    const initialPulseDelivered = new Promise(resolve => {initialDelivered = resolve;});
    const deltaRoute = '**/manuscript-delta';
    let deltaReads = 0;
    await page.route(deltaRoute, async route => {
      deltaReads++;
      if (!holdInitial) return route.continue();
      holdInitial = false;
      const response = await route.fetch();
      initialMeasured();
      await initialPulseHeld;
      try {await route.fulfill({response});}
      catch (error) {if (!String(error).includes('aborted')) throw error;}
      finally {initialDelivered();}
    });
    await page.goto(base);
    await checkHelp('#manuscript-write', 'Write', 'Open the manuscript for editing at your current reading position.');
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').waitFor();
    assert.equal(deltaReads, 0, 'Entering Write does not request a report');
    const content = page.locator('.cm-content');
    const editActions = page.locator('#manuscript-edit-actions');
    const editMenu = page.getByRole('menu', {name: 'Editing actions'});
    const bold = editMenu.getByRole('menuitemcheckbox', {name: 'Bold', exact: true});
    const boldButton = page.locator('#manuscript-fmt-bold');
    const italicButton = page.locator('#manuscript-fmt-italic');
    const firstCafé = content.locator('.cm-line').filter({hasText:'Café river.'});
    async function caféPoint(last = false) {
      await firstCafé.scrollIntoViewIfNeeded();
      return firstCafé.evaluate((line, last) => {
        const start = last ? line.textContent.lastIndexOf('Café') : line.textContent.indexOf('Café');
        const range = window.LixityComponents.textRangeMap(line)(start, start + 4);
        const rect = range.getBoundingClientRect();
        return {x:rect.left + rect.width / 2, y:rect.top + rect.height / 2};
      }, last);
    }
    async function selectCafé(last = false) {
      const {x, y} = await caféPoint(last);
      await page.mouse.dblclick(x, y);
    }
    async function rightClickCafé() {
      const {x, y} = await caféPoint();
      await page.mouse.click(x, y, {button:'right'});
    }
    async function checkMenuAvoidsSelection(minimumFragments) {
      const fragments = await editMenu.evaluate(menu => {
        const bounds = menu.getBoundingClientRect();
        const scroller = document.querySelector('#manuscript-editor-host .cm-scroller').getBoundingClientRect();
        return [...document.querySelectorAll('.cm-selectionBackground')].map(mark => {
          const rect = mark.getBoundingClientRect();
          return {
            left: Math.max(rect.left, scroller.left, 0), right: Math.min(rect.right, scroller.right, innerWidth),
            top: Math.max(rect.top, scroller.top, 0), bottom: Math.min(rect.bottom, scroller.bottom, innerHeight),
          };
        }).filter(rect => rect.left < rect.right && rect.top < rect.bottom).map(rect =>
          Math.max(0, Math.min(rect.right, bounds.right) - Math.max(rect.left, bounds.left)) *
          Math.max(0, Math.min(rect.bottom, bounds.bottom) - Math.max(rect.top, bounds.top)));
      });
      assert.ok(fragments.length >= minimumFragments, 'Selection fragments are visible inside the editor');
      assert.ok(fragments.every(area => area === 0), 'The Format menu leaves the selected lines visible');
    }
    const selectedText = () => page.evaluate(() => window.getSelection().toString());
    await selectCafé();
    await expect.poll(selectedText).toBe('Café');
    await rightClickCafé();
    await expect(bold).toBeFocused();
    await expect(bold).toHaveAttribute('aria-checked', 'false');
    const selectionMark = page.locator('.cm-selectionBackground').first();
    await expect(selectionMark).toBeVisible();
    await page.emulateMedia({forcedColors:'active', reducedMotion:'reduce'});
    if (await page.evaluate(() => matchMedia('(forced-colors: active)').matches)) {
      await expect(selectionMark).toHaveCSS('outline-style', 'solid');
    }
    await page.emulateMedia({forcedColors:'none', reducedMotion:'no-preference'});
    await expect(page.locator('#manuscript-context-menu')).toBeHidden();
    await page.keyboard.press('ArrowDown');
    await expect(editMenu.getByRole('menuitemcheckbox', {name:'Italic'})).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(editMenu).toBeHidden();
    await expect(content).toBeFocused();
    await expect.poll(selectedText).toBe('Café');

    await page.keyboard.press('Shift+F10');
    await expect(bold).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(content).toBeFocused();
    await expect(editMenu).toBeHidden();
    await expect(content).toContainText('**Café** river. Café river.');
    await expect.poll(() => fs.readFileSync(source, 'utf8')).toBe(original.replace('Café', '**Café**'));
    await expect(boldButton).toHaveAttribute('aria-pressed', 'true');
    await page.keyboard.press('Shift+F10');
    await expect(bold).toHaveAttribute('aria-checked', 'true');
    await page.keyboard.press('Escape');
    await page.keyboard.press('Shift+ArrowRight');
    await expect(italicButton).toHaveAttribute('aria-disabled', 'true');
    await page.keyboard.press(modShortcut('i'));
    await expect(firstCafé).toHaveText('**Café** river. Café river.');
    await selectCafé(true);
    await expect.poll(selectedText).toBe('Café');
    await expect(boldButton).toHaveAttribute('aria-disabled', 'false');
    await expect(boldButton).toHaveAttribute('aria-pressed', 'false');
    await page.keyboard.press('Shift+F10');
    await editMenu.getByRole('menuitem', {name:'Undo'}).click();
    await expect.poll(() => fs.readFileSync(source, 'utf8')).toBe(original);

    const savedText = () => fs.readFileSync(source, 'utf8');
    const undo = page.locator('#manuscript-undo'), redo = page.locator('#manuscript-redo');
    await firstCafé.click();
    await expect(boldButton).toHaveAttribute('aria-disabled', 'true');
    await expect(italicButton).toHaveAttribute('aria-disabled', 'true');
    await page.keyboard.press(modShortcut('b'));
    await page.keyboard.press(modShortcut('i'));
    await expect(firstCafé).toHaveText('Café river. Café river.');
    await expect(page.locator('#manuscript-save-status')).toHaveAttribute('data-state', 'saved');

    const code = content.getByText('literal code sample', {exact:true});
    assert.notEqual(await code.evaluate(node => getComputedStyle(node).fontFamily),
      await content.evaluate(node => getComputedStyle(node).fontFamily), 'Literal code uses the monospace face');
    await code.click();
    await expect(page.locator('#manuscript-fmt-h2')).toHaveAttribute('aria-disabled', 'true');
    await expect(page.locator('#manuscript-fmt-break')).toHaveAttribute('aria-disabled', 'true');

    await selectCafé();
    await page.keyboard.press('Shift+ArrowRight');
    await expect.poll(selectedText).toBe('Café ');
    await page.keyboard.press(modShortcut('b'));
    await expect(content).toContainText('**Café** river.');
    await expect.poll(selectedText).toBe('Café');
    await page.keyboard.press(modShortcut('i'));
    await expect(content).toContainText('***Café*** river.');
    await expect(italicButton).toHaveAttribute('aria-pressed', 'true');
    await page.keyboard.press(modShortcut('i'));
    await expect(content).toContainText('**Café** river.');
    await boldButton.click();
    await expect(content).toBeFocused();
    await expect.poll(selectedText).toBe('Café');
    await expect(content).toContainText('Café river. Café river.');
    await undo.click();
    await expect.poll(savedText).toBe(original.replace('Café', '**Café**'));
    await redo.click();
    await expect.poll(savedText).toBe(original);

    await selectCafé();
    await page.keyboard.press(modShortcut('b'));
    await page.keyboard.press('ArrowLeft');
    await page.keyboard.press('ArrowRight');
    await expect(boldButton).toHaveAttribute('aria-pressed', 'true');
    await page.keyboard.press('Shift+ArrowRight');
    await expect(boldButton).toHaveAttribute('aria-disabled', 'true');
    await page.keyboard.press(modShortcut('b'));
    await expect(firstCafé).toHaveText('**Café** river. Café river.');
    await page.keyboard.press('ArrowLeft');
    await expect(boldButton).toHaveAttribute('aria-disabled', 'false');
    await page.keyboard.press(modShortcut('b'));
    await expect(firstCafé).toHaveText('Café river. Café river.');
    await expect(boldButton).toHaveAttribute('aria-pressed', 'false');
    await expect.poll(savedText).toBe(original);

    await selectCafé();
    await expect.poll(selectedText).toBe('Café');
    await page.keyboard.press('Shift+F10');
    await editMenu.getByRole('menuitem', {name:'Scene break (---)', exact:true}).click();
    await expect(content).toBeFocused();
    await expect.poll(selectedText).toBe('Café');
    const withBreak = original.trimEnd() + '\n\n---\n\n';
    await expect.poll(savedText).toBe(withBreak);
    await undo.click();
    await expect.poll(savedText).toBe(original);
    await redo.click();
    await expect.poll(savedText).toBe(withBreak);
    await undo.click();

    const chapterLine = content.locator('.cm-line').first();
    const heading = page.locator('#manuscript-fmt-h2');
    await chapterLine.click();
    await heading.click();
    await expect(chapterLine).toHaveText('## Synthetic chapter');
    await expect(heading).toHaveAttribute('aria-pressed', 'true');
    await heading.click();
    await expect(chapterLine).toHaveText('Synthetic chapter');
    await undo.click();
    await expect(chapterLine).toHaveText('## Synthetic chapter');
    await undo.click();
    await expect.poll(savedText).toBe(original);

    await page.keyboard.down('Shift');
    await rightClickCafé();
    await page.keyboard.up('Shift');
    await expect(editMenu).toBeHidden();

    await page.setViewportSize({width:720,height:780});
    const wrapped = content.locator('.cm-line').filter({hasText:wrappedProse});
    await wrapped.scrollIntoViewIfNeeded();
    await content.focus();
    await wrapped.evaluate(line => window.getSelection().setBaseAndExtent(line.firstChild, 360, line.firstChild, 8));
    await expect.poll(selectedText).toBe(wrappedProse.slice(8, 360));
    await expect.poll(() => page.locator('.cm-selectionBackground').count()).toBeGreaterThan(2);
    await page.keyboard.press('Shift+F10');
    await expect(editMenu).toBeVisible();
    await checkMenuAvoidsSelection(3);
    await page.keyboard.press('Escape');
    await expect(content).toBeFocused();
    await expect.poll(selectedText).toBe(wrappedProse.slice(8, 360));

    await page.setViewportSize({width:320,height:570});
    await expect(editActions.getByText('Format', {exact:true})).toBeVisible();
    await expect(editActions).toHaveAccessibleName('Format');
    await selectCafé();
    await expect.poll(selectedText).toBe('Café');
    await editActions.click();
    await expect(editActions).toHaveAttribute('aria-expanded', 'true');
    const editBox = await editMenu.boundingBox();
    assert.ok(editBox && editBox.x >= 0 && editBox.y >= 0 &&
      editBox.x + editBox.width <= 320 && editBox.y + editBox.height <= 570);
    await checkMenuAvoidsSelection(1);
    await page.keyboard.press('End');
    await expect(editMenu.getByRole('menuitem', {name:'Find / replace'})).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(editActions).toBeFocused();
    await expect(editActions).toHaveAttribute('aria-expanded', 'false');
    await page.setViewportSize({width:1440,height:900});
    const versionsMenu = page.locator('#manuscript-versions > summary');
    const pulse = page.locator('#manuscript-session-pulse');
    const pulseValues = page.locator('#manuscript-pulse-popover p');
    await versionsMenu.click();
    await pulse.click();
    await initialPulseMeasured;
    await versionsMenu.click();
    await page.locator('#manuscript-search').click();
    await page.locator('.cm-search input[name=search]').fill('Café');
    await page.locator('.cm-search input[name=replace]').fill('Next morning');
    await page.locator('.cm-search button[name=replaceAll]').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state==='saved');
    assert.equal(fs.readFileSync(source,'utf8'),original.replaceAll('Café','Next morning'));
    assert.equal(deltaReads, 1, 'Autosave while writing does not request a revision report');
    await versionsMenu.click();
    const refreshedPulse = page.waitForResponse(response => response.url().endsWith('/manuscript-delta'));
    await pulse.click();
    const measured = await (await refreshedPulse).json();
    const baselineDate = await page.evaluate(createdAt => (
      new Intl.DateTimeFormat(document.documentElement.lang, {dateStyle:'medium'}).format(new Date(createdAt * 1000))
    ), measured.base.created_at);
    await pulseValues.filter({hasText: new RegExp('^' + measured.current.words + ' words')}).waitFor();
    await pulseValues.filter({hasText:'since ' + baselineDate}).waitFor();
    const expectedPulse = await pulseValues.textContent();
    releaseInitial();
    await initialPulseDelivered;
    await page.waitForLoadState('networkidle');
    assert.equal(await pulseValues.textContent(), expectedPulse, 'A late response cannot replace the acknowledged revision’s pulse');
    await page.unroute(deltaRoute);
    await page.setViewportSize({width:320,height:844});
    assert.ok(await pulseValues.evaluate(node => node.scrollWidth <= node.clientWidth));
    await page.setViewportSize({width:1440,height:900});
    await versionsMenu.click();
    await page.locator('#manuscript-undo').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state==='saved');
    assert.equal(fs.readFileSync(source,'utf8'),original,'One undo restores replace-all');
    await page.locator('.cm-search button[name=close]').click();
    fs.writeFileSync(source, external);
    await page.locator('.cm-content').click(); await page.keyboard.press(modShortcut('End')); await page.keyboard.type(' My draft.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state==='conflict');
    const recovery = page.locator('#manuscript-recovery');
    const retained = recovery.locator('option[data-kind="draft"]').first();
    await retained.waitFor({state:'attached'});
    await page.keyboard.insertText(' Newer unsaved text.');
    await page.locator('#manuscript-versions > summary').click();
    await recovery.selectOption(await retained.getAttribute('value'));
    assert.ok(await page.locator('#manuscript-recover').isDisabled());
    assert.match(await recovery.getAttribute('aria-describedby'), /manuscript-recovery-note/);
    assert.match(await page.locator('#manuscript-recovery-note').innerText(), /Compare the recovery copy/);
    await checkHelp('#manuscript-download', 'Download draft', 'Download the text currently in the editor as a separate Markdown file.');
    const [backup] = await Promise.all([
      page.waitForEvent('download'), page.locator('#manuscript-download').click(),
    ]);
    assert.match(fs.readFileSync(await backup.path(), 'utf8'), /Newer unsaved text/);
    await checkHelp('#manuscript-compare', 'Compare versions', 'Compare the file on disk with your current text or the selected recovery copy.');
    await page.locator('#manuscript-compare').click();
    await page.locator('#manuscript-comparison[open]').waitFor();
    await page.setViewportSize({width:320,height:844});
    await checkHelp('#manuscript-comparison-use', 'Use as draft',
      'Review the draft in the editor. Choose “Save this draft” to write it to the manuscript.');
    assert.equal(fs.readFileSync(source, 'utf8'), external, 'Reading draft help does not write the manuscript');
    await page.setViewportSize({width:1440,height:900});
    const textPreview = page.locator('#manuscript-comparison-text');
    await expect(textPreview.locator('summary')).toBeVisible();
    assert.ok(await textPreview.evaluate(node => node.open), 'A conflict opens with both sets of differences');
    await expect(page.locator('.manuscript-compare-metrics').first()).toBeHidden();
    await page.locator('#manuscript-comparison-metrics').click();
    const reference = page.locator('#manuscript-comparison a[href*="/guides/metrics/"]');
    assert.ok(await reference.isVisible(), 'The version comparison exposes its reference in the open dialog');
    assert.equal(await reference.getAttribute('href'), '/guides/metrics/en.html#revisions');
    assert.equal(await reference.textContent(), 'How it’s measured');
    assert.equal(await reference.getAttribute('target'), '_blank');
    assert.ok(await reference.evaluate(node => node.relList.contains('noopener')));
    assert.equal(await page.locator('#manuscript-comparison-base').inputValue(),original);
    assert.equal(await page.locator('#manuscript-comparison-current').inputValue(), external);
    assert.match(await page.locator('#manuscript-comparison-draft').inputValue(),/My draft/);
    assert.doesNotMatch(await page.locator('#manuscript-comparison-draft').inputValue(), /Newer unsaved text/);
    const editorBuffer = page.locator('#manuscript-comparison-buffer');
    await page.locator('#manuscript-comparison-buffer-label').click();
    assert.equal(await editorBuffer.getAttribute('readonly'), '');
    assert.match(await editorBuffer.inputValue(), /Newer unsaved text/);
    await page.locator('#manuscript-comparison-buffer-label').click();
    assert.equal(await page.locator('#manuscript-comparison').getByText('Unsaved — retry').count(), 0,
      'Opening the comparison uses draft language rather than a failure message');
    assert.ok((await page.locator('#manuscript-recovery option[data-kind="draft"]').allTextContents())
      .every(label => label.startsWith('Draft to review')));
    const summaries = page.locator('#manuscript-comparison .manuscript-compare-metrics');
    const baseSummary = summaries.nth(0);
    const currentSummary = summaries.nth(1);
    const draftSummary = summaries.nth(2);
    const chaptersCompare = page.locator('#manuscript-comparison-chapters');
    await baseSummary.filter({hasText:'Average words per sentence'}).waitFor();
    await currentSummary.filter({hasText:'25%'}).waitFor();
    await draftSummary.filter({hasText:'Average words per sentence'}).waitFor();
    const textChanges = page.locator('#manuscript-comparison-text .manuscript-comparison-pair');
    const equivalentDraft = external.replace('rain again', 'hail again');
    const measuredWording = page.waitForResponse(response => response.url().endsWith('/manuscript-compare') &&
      response.request().postDataJSON().draft_text === equivalentDraft);
    await page.locator('#manuscript-comparison-draft').fill(equivalentDraft);
    const wording = textChanges.last();
    assert.match(await wording.innerText(), /rain again[\s\S]*hail again/);
    assert.deepEqual(await wording.locator('mark').allTextContents(), ['rain', 'hail']);
    await wording.locator('button').last().click();
    assert.equal(await page.locator('#manuscript-comparison-draft').evaluate(field => {
      return document.activeElement === field && field.value.slice(field.selectionStart, field.selectionEnd) === 'hail';
    }), true);
    const equivalentChapter = (await (await measuredWording).json()).current_to_draft.chapter_deltas[0];
    const twoChanges = equivalentDraft.replace('soon.', 'tomorrow.');
    await page.locator('#manuscript-comparison-draft').fill(twoChanges);
    await expect(wording.getByRole('status')).toHaveText('Change 1 of 2');
    const nextChange = wording.getByRole('button', {name: 'Next change'});
    await nextChange.press('Enter');
    await expect(nextChange).toBeFocused();
    await expect(wording.getByRole('status')).toHaveText('Change 2 of 2');
    assert.deepEqual(await wording.locator('mark').allTextContents(), ['soon', 'tomorrow']);
    await wording.getByRole('button', {name: 'Previous change'}).press('Enter');
    await expect(wording.getByRole('status')).toHaveText('Change 1 of 2');
    assert.equal(equivalentChapter.match_status, 'matched');
    assert.deepEqual([equivalentChapter.words_delta, equivalentChapter.asl_delta, equivalentChapter.dialog_pct_delta], [0, 0, 0]);
    assert.equal(equivalentChapter.changed, true);
    assert.equal(equivalentChapter.text_changed, true);
    assert.equal(equivalentChapter.metrics_changed, false);
    assert.equal(equivalentChapter.moved, false);

    await page.route('**/manuscript-compare', route => route.fulfill({
      status: 503, json: {ok: false, message: 'Temporary fixture failure'},
    }), {times: 1});
    await page.locator('#manuscript-comparison-draft').fill(external.replace('rain again', 'snow again'));
    await draftSummary.filter({hasText:'Measurements could not be calculated.'}).waitFor();
    assert.match(await textChanges.last().innerText(), /snow again/);
    await page.locator('#manuscript-comparison-draft').fill('# External\n\n“Rain falls. Storm clouds” bring rain again soon.\n');
    await draftSummary.filter({hasText:'50% (Δ +25.0 percentage points)'}).waitFor();
    await chaptersCompare.filter({hasText:'+25.0 percentage points'}).waitFor();
    await page.locator('#manuscript-comparison-draft').fill('# External\n\n“Rain falls.” It was only a matter of the time that he had to go.\n');
    await draftSummary.filter({hasText:'50.0% (Δ +50.0 percentage points)'}).waitFor();
    await page.locator('#manuscript-comparison-draft').fill(reviewed);
    await draftSummary.filter({hasText:'Average words per sentence 2.5'}).waitFor();
    const confirmation = page.locator('#action-confirmation');
    await page.locator('#manuscript-comparison-cancel').click();
    await expect(confirmation).toBeVisible();
    await confirmation.locator('[value="cancel"]').click();
    assert.equal(await page.locator('#manuscript-comparison').evaluate(el=>el.open),true,'Cancelled discard keeps edited comparison');
    const comparisonGeometry = await page.locator('#manuscript-comparison').evaluate(dialog => {
      dialog.querySelector('.modal-body').scrollTop = 0;
      const top = selector => dialog.querySelector(selector).getBoundingClientRect().top;
      return {
        headerBottom: dialog.querySelector('.modal-header').getBoundingClientRect().bottom,
        referenceTop: top('.comparison-note a'),
        noteBottom: dialog.querySelector('.comparison-note p').getBoundingClientRect().bottom,
        pairInset: parseFloat(getComputedStyle(dialog.querySelector('.manuscript-comparison-pair')).paddingBlockStart),
        fieldTops: Array.from(dialog.querySelectorAll('.manuscript-comparison-grid textarea'),
          field => field.getBoundingClientRect().top),
      };
    });
    assert.ok(comparisonGeometry.referenceTop - comparisonGeometry.headerBottom >= 8);
    assert.ok(comparisonGeometry.referenceTop - comparisonGeometry.noteBottom >= 4);
    assert.ok(comparisonGeometry.pairInset >= 8);
    assert.ok(Math.max(...comparisonGeometry.fieldTops) - Math.min(...comparisonGeometry.fieldTops) <= 1);
    await textPreview.locator('summary').press('Enter');
    await page.screenshot({path:path.join(root,'comparison-desktop.png')});
    await page.setViewportSize({width:390,height:844});
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    assert.equal(await page.locator('#manuscript-comparison').evaluate(dialog => {
      const body = dialog.querySelector('.modal-body').getBoundingClientRect();
      const footer = dialog.querySelector('.modal-footer').getBoundingClientRect();
      return body.bottom <= footer.top + 1 && footer.bottom <= innerHeight;
    }), true, 'The comparison actions have their own visible area below the scrollport');
    await page.screenshot({path:path.join(root,'comparison-mobile.png')});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.setViewportSize({width:320,height:844});
    assert.equal(await summaries.evaluateAll(nodes => nodes.every(node => node.scrollWidth <= node.clientWidth)), true);
    await page.setViewportSize({width:320,height:480});
    await textPreview.locator('summary').press('Enter');
    await textChanges.last().locator('button').last().click();
    assert.equal(await page.locator('#manuscript-comparison-draft').evaluate(field => {
      const viewport = field.closest('.modal-body').getBoundingClientRect();
      const top = field.getBoundingClientRect().top;
      return document.activeElement === field && top >= viewport.top && top <= viewport.bottom - 24;
    }), true, 'A jump exposes the start of the selected text field on a short screen');
    await page.screenshot({path:path.join(root,'comparison-jump-320x480.png')});
    await page.setViewportSize({width:320,height:844});
    await page.locator('#manuscript-comparison-buffer-label').click();
    assert.equal(await editorBuffer.evaluate(node => {
      const bounds = node.getBoundingClientRect();
      const body = node.closest('.modal-body');
      return bounds.width > 0 && bounds.left >= 0 && bounds.right <= innerWidth && body.scrollWidth <= body.clientWidth;
    }), true, 'The original unsaved text remains readable at 320 CSS pixels');
    await page.locator('#manuscript-comparison-buffer-label').click();
    const useDraft = page.locator('#manuscript-comparison-use');
    await useDraft.click();
    await expect(confirmation).toContainText('Replace the unsaved text');
    await confirmation.locator('[value="cancel"]').click();
    assert.ok(await page.locator('#manuscript-comparison').isVisible(), 'Declining to replace unsaved text keeps the comparison open');
    assert.match(await page.locator('.cm-content').innerText(), /Newer unsaved text/);
    assert.equal(await page.locator('#manuscript-comparison-draft').inputValue(), reviewed);
    await useDraft.click();
    await confirmation.locator('[value="confirm"]').click();
    await expect(page.locator('#manuscript-comparison')).toBeHidden();
    assert.equal(fs.readFileSync(source,'utf8'), external, 'Comparison adoption does not write');
    await page.locator('#manuscript-save').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state==='saved');
    assert.equal(fs.readFileSync(source,'utf8'),reviewed);
    await page.locator('#manuscript-versions > summary').click();
    await recovery.selectOption('');
    await page.locator('#manuscript-compare').click();
    await page.locator('#manuscript-comparison[open]').waitFor();
    await currentSummary.filter({hasText:'Average words per sentence 2.5'}).waitFor();
    assert.equal(await page.locator('#manuscript-comparison-draft').inputValue(),reviewed);
    assert.doesNotMatch(await draftSummary.textContent(), /Δ|1\.7/, 'An abbreviation in identical prose produces no change');
    assert.match(await currentSummary.textContent(), /Average words per sentence 2\.5/);
    assert.equal(await baseSummary.textContent(), await currentSummary.textContent(), 'The same stored revision is measured consistently');
    assert.equal(await draftSummary.textContent(), await currentSummary.textContent(), 'Identical draft uses the same backend measurements');
    const delayedDraft = '# Reviewed\n\nOlder candidate now.\n';
    let olderReady, releaseOlder, olderFinished;
    const olderMeasured = new Promise(resolve => {olderReady = resolve;});
    const olderHeld = new Promise(resolve => {releaseOlder = resolve;});
    const olderReleased = new Promise(resolve => {olderFinished = resolve;});
    await page.route('**/manuscript-compare', async route => {
      if (route.request().postDataJSON().draft_text !== delayedDraft) return route.continue();
      const response = await route.fetch();
      olderReady();
      await olderHeld;
      try {await route.fulfill({response});}
      catch (_) { /* An aborted comparison may discard the response. */ }
      finally {olderFinished();}
    });
    await page.locator('#manuscript-comparison-draft').fill(delayedDraft);
    await olderMeasured;
    const compareAfterEdit = page.waitForResponse(res => res.url().includes('/manuscript-compare') && res.request().method() === 'POST');
    await page.locator('#manuscript-comparison-draft').fill('# Reviewed\n\nThe later reviewed draft stays here.\n');
    assert.equal(await draftSummary.textContent(), 'Calculating measurements…');
    await compareAfterEdit;
    await draftSummary.filter({hasText:'Average words per sentence 6.0'}).waitFor();
    releaseOlder();
    await olderReleased;
    assert.match(await draftSummary.textContent(), /Average words per sentence 6\.0/, 'An older response cannot replace a newer draft measurement');
    assert.doesNotMatch(await draftSummary.textContent(), /today/, 'Draft deltas refer to the preceding version');
    // Ambiguous chapter correspondence withholds false chapter-level deltas.
    const compareUnclear = page.waitForResponse(res => res.url().includes('/manuscript-compare') && res.request().method() === 'POST');
    await page.locator('#manuscript-comparison-draft').fill('# Chapter\n\nSame words.\n\n# Chapter\n\nDifferent words.\n');
    await compareUnclear;
    await chaptersCompare.filter({hasText:/corresponds|entspricht/i}).waitFor();
    fs.writeFileSync(source,'A newer external edit');
    await page.locator('#manuscript-comparison-draft').fill('Keep this editable after the file changes.');
    await draftSummary.filter({hasText:'The file or settings changed. Reopen the comparison.'}).waitFor();
    await page.locator('#manuscript-comparison-use').click(); await page.locator('#manuscript-save').click();
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state==='conflict');
    assert.equal(fs.readFileSync(source,'utf8'),'A newer external edit');
    assert.deepEqual(outsideWorkspace, [], 'Editor comparison remains inside the local workspace');
    console.log('Editor context actions, search/replace, single undo, comparison and stale adoption passed: '+root);
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      await project.close();
    }
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
