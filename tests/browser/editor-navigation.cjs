const assert = require('node:assert/strict');
const fs = require('node:fs');
const {startEditorProject} = require('./support/editor-project.cjs');
const {launchChromium, launchFirefox, modShortcut} = require('../../scripts/browser_tools.cjs');

async function holdEditResponse(page, method) {
  let receive, release, settled;
  const received = new Promise(resolve => { receive = resolve; });
  const released = new Promise(resolve => { release = resolve; });
  const delivered = new Promise(resolve => { settled = resolve; });
  let holding = false;
  await page.route('**/manuscript-edit', async route => {
    if (holding || route.request().method() !== method) return route.continue();
    holding = true;
    const response = await route.fetch();
    receive(route.request());
    await released;
    try { await route.fulfill({response}); }
    catch (_) { /* A superseded fetch may already have been aborted. */ }
    finally { settled(); }
  });
  return {received, async deliver() { release(); await delivered; }};
}

async function checkFrequentWordReturn(browser) {
  const target = 'A dried rose lay between the pages.';
  const original = [
    '## Seed', 'A quiet morning beside the river.', 'The first rose was red.',
    'The letter was folded twice.', target, '## Evening', 'The last rose was white.',
  ].join('\n\n') + '\n';
  const project = await startEditorProject(original, {prefix: 'lixity-word-return-'});
  const page = await browser.newPage({viewport: {width: 1440, height: 900}, reducedMotion: 'reduce'});
  try {
    await page.goto(project.base + '/#frequent-words');
    const group = page.locator('details.motif-words details:has([data-motif-label="rose" i])').last();
    await group.locator('summary').first().click();
    await group.locator('[data-motif-jump]').nth(1).click();
    await page.locator('mark.motif-hit-current').waitFor();
    assert.notEqual(new URL(page.url()).hash, '#frequent-words');
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-focused').waitFor();
    assert.equal(await page.evaluate(() => getSelection().anchorNode.parentElement.closest('.cm-line').textContent), target);
    await page.locator('#manuscript-close').click();
    await page.locator('mark.motif-hit-current').waitFor();
    assert.equal(fs.readFileSync(project.source, 'utf8'), original);
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkSplitReturns(browser) {
  const quote = 'Bells can ring.';
  const cases = [
    ['Unique', `A boat turned.\n\n${quote}`, quote],
    ['Ambiguous', `A boat turned. ${quote}\n\n${quote}`, null],
    ['Removed quote', 'A boat turned.\n\nThe harbour was silent.', null],
    ['Deleted paragraph', '', null],
    ['Compact', 'The harbour must close.', 'The harbour must close.'],
    ['Rewritten', 'The eastern pier must close.', 'The eastern pier must close.'],
  ];
  const original = '## Seed\n\nA quiet morning beside the river.\n\n' + cases.map(([heading]) =>
    `## ${heading}\n\nA boat turned in ${heading.toLowerCase()}. ${quote}\n\nA spare line remains. ${quote}`).join('\n\n') +
    `\n\n## Other occurrence\n\n${quote}\n`;
  const project = await startEditorProject(original, {prefix: 'lixity-split-return-'});
  const page = await browser.newPage({viewport: {width: 390, height: 844}, reducedMotion: 'reduce'});
  try {
    await page.goto(project.base);
    for (const [index, [heading, replacement, expected]] of cases.entries()) {
      if (heading === 'Compact') await page.setViewportSize({width: 320, height: 680});
      const rewritten = heading === 'Compact' || heading === 'Rewritten';
      if (heading === 'Rewritten') await page.setViewportSize({width: 1440, height: 900});
      const chapter = page.locator(`#ch-${index + 2}`);
      const passage = chapter.locator('.ptext').first();
      await page.locator('#manuscript-analysis-toggle').evaluate(button => {
        if (button.getAttribute('aria-pressed') !== 'true') button.click();
      });
      await passage.evaluate(panel => {
        scrollAndFlash(panel, {analysisVisible: true, behavior: 'instant'});
        return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      });
      assert.equal(await passage.evaluate(panel => LixityAnalysisEvidence.inspectSpan(panel, 'asl', 1)), true, heading);
      await page.locator('#analysis-evidence-edit').click();
      const editor = page.locator('.cm-content');
      await editor.waitFor();
      await page.waitForFunction(() => document.activeElement.matches('.cm-content'));
      const originalLine = `A boat turned in ${heading.toLowerCase()}. ${quote}`;
      for (const _ of originalLine) await page.keyboard.press('Shift+ArrowRight');
      assert.equal(await page.evaluate(() => getSelection().toString()), originalLine);
      if (replacement) await page.keyboard.insertText(replacement);
      else await page.keyboard.press('Backspace');
      if (heading === 'Removed quote') {
        await page.keyboard.press(modShortcut('Home'));
        for (const _ of '## Seed') await page.keyboard.press('ArrowRight');
        await page.keyboard.insertText(' revised');
      }
      await Promise.all([page.waitForNavigation(), page.locator('#manuscript-close').click()]);
      if (expected) {
        const returned = chapter.locator('.reader-inspector-target');
        await returned.waitFor();
        assert.equal(await returned.locator('.ptext-inner > p').textContent(), expected);
        assert.equal(await page.locator('#style-layer').inputValue(), 'asl');
        if (rewritten) {
          const status = page.locator('#manuscript-return-status');
          // Stacked details can leave the chapter outside the rendered viewport.
          assert.match(heading === 'Compact' ? await status.textContent() : await status.innerText(), /The wording has changed/);
          const modal = page.locator('#revision-match-modal');
          await modal.filter({hasText:'1 added · 1 removed'}).waitFor();
          assert.match(await modal.innerText(), /1 → 1/);
          if (heading === 'Compact') {
            await page.waitForFunction(() => !passageArrival);
            assert.ok(await modal.evaluate(node => {
              const rect = node.getBoundingClientRect();
              return rect.top >= 0 && rect.bottom <= innerHeight &&
                node.contains(document.elementFromPoint(rect.left + 10, rect.top + rect.height / 2));
            }), 'The stacked inspector keeps the revision control visible');
          } else {
            await page.waitForFunction(() => document.querySelector('.reader-inspector-target.flash'));
            assert.ok(await returned.locator('.ptext-inner > p').evaluate(node => {
              const rect = node.getBoundingClientRect();
              return rect.top >= readingViewportTop() && node.contains(
                document.elementFromPoint(rect.left + 10, rect.top + rect.height / 2));
            }), 'The revised sentence remains visible below the sticky controls after the inspector opens');
          }
        } else {
          assert.equal(await returned.evaluate(panel => Number(chipLayers(paragraphChips[panel.id]).asl[3])), 3);
        }
        assert.equal(await returned.evaluate(() =>
          Array.from(CSS.highlights.get('lixity-review-return') || [], range => range.toString()).join('')),
        rewritten ? '' : expected);
        if (rewritten) {
          await page.locator('#revision-match-modal').click();
          const example = page.locator('#analysis-evidence-card blockquote');
          await example.waitFor();
          assert.equal(await example.innerText(), 'must');
          await page.keyboard.press('Escape');
          await example.waitFor({state:'hidden'});
        } else {
          assert.equal(await page.locator('.reader-revision-matches').count(), 0);
        }
        await page.locator('#reader-inspector-close').click();
      } else {
        const status = page.locator('#manuscript-return-status');
        await status.waitFor({timeout: 8000});
        assert.equal(await status.evaluate(node => node.closest('.chapter')?.id), `ch-${index + 2}`);
        assert.match(await status.innerText(), /could not be identified/);
        assert.match(await status.innerText(), heading === 'Ambiguous' ? /more than once/ : /missing/);
        assert.equal(await page.locator('.reader-inspector-target').count(), 0);
      }
      console.log(`Passage return: ${heading} passed.`);
    }
  } finally {
    await page.close();
    await project.close();
  }
}

async function checkDesktopDirtySync(browser, base) {
  const page = await browser.newPage({viewport: {width: 1440, height: 900}});
  try {
    await page.addInitScript(() => {
      window.dirtyEvents = [];
      let failEditorOnce = true;
      let failResearchOnce = true;
      window.lixityDesktop = {
        setDirtyState: async state => {
          if (state.unsavedEditor === true && failEditorOnce) {
            failEditorOnce = false;
            throw new Error('Transient editor IPC failure');
          }
          if (state.source === 'research' && state.dirty === true && failResearchOnce) {
            failResearchOnce = false;
            throw new Error('Transient research IPC failure');
          }
          window.dirtyEvents.push(state);
        },
      };
    });
    await page.goto(base);
    await page.waitForFunction(() => window.dirtyEvents.length === 1);
    assert.deepEqual(await page.evaluate(() => window.dirtyEvents), [{unsavedEditor: false}]);

    // A transient IPC failure retries and delivers editor dirty=true.
    await page.locator('#manuscript-write').click();
    await page.locator('.cm-content').waitFor();
    await page.locator('#manuscript-versions > summary').click();
    await page.locator('#manuscript-compare').click();
    const candidate = page.locator('#manuscript-comparison-draft');
    await candidate.waitFor();
    await candidate.fill('Dirty retry candidate.');
    await page.waitForFunction(() => window.dirtyEvents.some(item => item.unsavedEditor === true));
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#manuscript-comparison-cancel').click();
    await page.waitForFunction(() => window.dirtyEvents.at(-1)?.unsavedEditor === false);

    // Source-keyed research dirty sync retries on transient failure and clears cleanly.
    await page.evaluate(() => {
      window.LixityDesktopBridge.setDirtySource('research', true);
    });
    await page.waitForFunction(() => window.dirtyEvents.some(item => item.source === 'research' && item.dirty === true));
    await page.evaluate(() => {
      window.LixityDesktopBridge.setDirtySource('research', false);
    });
    await page.waitForFunction(() => window.dirtyEvents.some(item => item.source === 'research' && item.dirty === false));

    // A clear may reach the host just as the author starts another edit.
    await page.evaluate(() => {
      const original = window.lixityDesktop.setDirtyState;
      window.lixityDesktop.setDirtyState = async state => {
        await original(state);
        if (state.source === 'research' && !state.dirty) {
          window.lixityDesktop.setDirtyState = original;
          window.LixityDesktopBridge.setDirtySource('research', true);
          throw new Error('Lost acknowledgement');
        }
      };
      window.dirtyEvents.length = 0;
      window.LixityDesktopBridge.setDirtySource('research', true);
    });
    await page.waitForFunction(() => window.dirtyEvents.at(-1)?.dirty === true);
    await page.evaluate(() => window.LixityDesktopBridge.setDirtySource('research', false));
    await page.waitForFunction(() => window.dirtyEvents.length === 3);
    assert.deepEqual(await page.evaluate(() => window.dirtyEvents.map(item => item.dirty)), [true, false, true]);
    await page.evaluate(() => window.LixityDesktopBridge.setDirtySource('research', false));

    // Unsaved takes from teleprompter and speech do not clobber each other.
    await page.evaluate(() => {
      window.LixityDesktopBridge.setUnsavedTakeDirty('teleprompter', true);
      window.LixityDesktopBridge.setUnsavedTakeDirty('speech', false);
    });
    await page.waitForFunction(() => window.dirtyEvents.some(item => item.source === 'unsaved_take' && item.dirty === true));
    assert.equal(
      await page.evaluate(() => window.dirtyEvents.some(item => item.source === 'unsaved_take' && item.dirty === false)),
      false,
    );
    await page.evaluate(() => {
      window.LixityDesktopBridge.setUnsavedTakeDirty('teleprompter', false);
    });
    await page.waitForFunction(() => window.dirtyEvents.some(item => item.source === 'unsaved_take' && item.dirty === false));
  } finally {
    await page.close();
  }
}

(async () => {
  const original = '# Synthetic chapter\r\n\r\nA quiet morning beside the river.\r\n\r\nGrüße 🌊 café repeated café.\r\n\r\nGrüße 🌊 café repeated café.\r\n' +
    Array.from({length: 40}, (_, index) => '\r\nSynthetic paragraph ' + (index + 1) + ' from the walking notes.\r\n').join('');
  const project = await startEditorProject(original, {prefix: 'lixity-navigation-'});
  const {base, source} = project;
  let browser;
  try {
    browser = await (process.argv.includes('--firefox') ? launchFirefox() : launchChromium());
    const page = await browser.newPage({viewport: {width: 1440, height: 900}});
    await page.addInitScript(() => {
      window.reportedDirty = [];
      window.lixityDesktop = {setDirtyState: async state => { window.reportedDirty.push(state.unsavedEditor); }};
    });
    await page.goto(base);
    // Page boot immediately clears stale desktop editor dirty state before Write opens.
    await page.waitForFunction(() => window.reportedDirty.length === 1);
    assert.deepEqual(await page.evaluate(() => window.reportedDirty), [false]);
    const initialRevision = await page.evaluate(() => document.body.dataset.manuscriptSourceSha256);
    const write = page.locator('#manuscript-write');
    const close = page.locator('#manuscript-close');
    const editor = page.locator('.cm-content');

    // Measure the synchronous reader lookup before the first editor request.
    const search = page.locator('#text-search');
    const lastLine = 'Synthetic paragraph 40 from the walking notes.';
    await search.fill(lastLine);
    await search.press('Enter');
    const hit = page.locator('#chapters .ptext:visible');
    assert.equal(await hit.count(), 1);
    const before = await hit.evaluate(node => node.getBoundingClientRect().top);
    const reads = await write.evaluate(button => {
      button.focus({preventScroll: true});
      const original = Element.prototype.getBoundingClientRect;
      let count = 0;
      Element.prototype.getBoundingClientRect = function() {
        if (this.matches('.ptext')) count++;
        return original.call(this);
      };
      try { button.click(); }
      finally { Element.prototype.getBoundingClientRect = original; }
      return count;
    });
    await page.waitForFunction(() => document.activeElement.matches('.cm-content'));
    assert.equal(await page.evaluate(() => getSelection().anchorNode.parentElement.closest('.cm-line').textContent), lastLine);
    assert.equal(reads, 1, 'Opening Write measures just the matching paragraph');
    await close.click();
    assert.ok(Math.abs(await hit.evaluate(node => node.getBoundingClientRect().top) - before) <= 1);
    await search.press('Escape');
    await page.reload();

    // The first response belongs to the view that requested it.
    const initialRead = await holdEditResponse(page, 'GET');
    await write.click();
    await initialRead.received;
    await page.locator('#tab-view-research').click();
    await initialRead.deliver();
    await page.locator('#tab-view-analysis').click();
    assert.equal(await page.locator('#manuscript-editor').isHidden(), true);

    // A failed open stays in the reader and displays actionable feedback.
    await page.route('**/manuscript-edit', route => route.fulfill({
      status: 503, json: {ok: false, message: 'Temporary fixture failure'},
    }), {times: 1});
    await write.click();
    const openError = page.locator('#manuscript-opening-error');
    await openError.waitFor();
    assert.equal(await openError.getAttribute('role'), 'alert');
    assert.equal(await page.locator('#manuscript-editor').isHidden(), true);

    const readerPassage = page.locator('#chapters .ptext').nth(16);
    await readerPassage.evaluate(node => node.scrollIntoView({behavior: 'instant', block: 'center'}));
    const readerOffset = () => readerPassage.evaluate(node => node.getBoundingClientRect().top);
    const beforeWriting = await readerOffset();
    assert.ok(await page.evaluate(() => scrollY > 0), 'The return begins below the first reader viewport');

    // Opening focuses the content; Versions refreshes the recovery journal once.
    let editorReads = 0;
    page.on('request', request => {
      if (request.method() === 'GET' && request.url().endsWith('/manuscript-edit')) editorReads++;
    });
    await write.click();
    await editor.waitFor();
    await page.waitForFunction(() => document.activeElement.matches('.cm-content'));
    assert.equal(await openError.isHidden(), true);
    assert.equal(editorReads, 1);
    const refresh = page.waitForResponse(response => response.request().method() === 'GET'
      && response.url().endsWith('/manuscript-edit'));
    await page.locator('#manuscript-versions > summary').press('Enter');
    assert.equal((await refresh).ok(), true);
    await page.locator('#manuscript-recovery option').first().waitFor({state: 'attached'});
    assert.equal(editorReads, 2);
    assert.equal(await page.locator('#manuscript-versions > summary').evaluate(node => document.activeElement === node), true);
    await page.locator('#manuscript-compare').click();
    const candidate = page.locator('#manuscript-comparison-draft');
    await candidate.waitFor();
    await candidate.fill('Candidate text that is only in the comparison.');
    assert.deepEqual(await page.evaluate(() => window.reportedDirty), [false, true]);
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#manuscript-comparison-cancel').click();
    await page.waitForFunction(() => window.reportedDirty.at(-1) === false);
    assert.deepEqual(await page.evaluate(() => window.reportedDirty), [false, true, false]);

    // Closing without edits restores reading and preserves the editor caret.
    await editor.focus();
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowRight');
    const selection = () => page.evaluate(() => {
      const selected = getSelection();
      return {
        anchor: selected.anchorNode.parentElement.closest('.cm-line').textContent,
        offset: selected.anchorOffset,
      };
    });
    const beforeClose = await selection();
    assert.equal(await page.locator('#manuscript-read').count(), 0, 'Consolidated close button replaces separate Read & Refresh button');
    await close.click();
    assert.equal(await page.locator('#manuscript-editor').isHidden(), true);
    assert.equal(await write.evaluate(node => document.activeElement === node), true);
    assert.equal(await page.evaluate(() => document.body.dataset.manuscriptSourceSha256), initialRevision);
    assert.ok(Math.abs(await readerOffset() - beforeWriting) <= 1);
    await write.click();
    await editor.waitFor();
    assert.deepEqual(await selection(), beforeClose);
    await close.click();
    await page.evaluate(() => window.LixityManuscriptEditor.openAtLine(3));
    assert.deepEqual(await selection(), {anchor: 'A quiet morning beside the river.', offset: 0});

    // A newer edit during the close save must be persisted before reload.
    const saveResponse = await holdEditResponse(page, 'POST');
    const prompts = [];
    const handleDialog = async dialog => { prompts.push(dialog.type()); await dialog.dismiss(); };
    page.on('dialog', handleDialog);
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type(' Consolidated close edit.');
    await close.click();
    const firstWrite = await saveResponse.received;
    assert.match(firstWrite.postDataJSON().text, /Consolidated close edit\./);
    await editor.focus();
    await page.keyboard.type(' Kept the next edit.');
    await Promise.all([page.waitForNavigation(), saveResponse.deliver()]);
    await page.locator('#chapters').waitFor();
    assert.match(await page.locator('#chapters').innerText(), /Consolidated close edit\. Kept the next edit\./);
    assert.deepEqual(prompts, []);
    page.off('dialog', handleDialog);
    assert.notEqual(await page.evaluate(() => document.body.dataset.manuscriptSourceSha256), initialRevision);
    await page.waitForFunction(() => document.activeElement.id === 'manuscript-write');
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    assert.ok(Math.abs(await readerOffset() - beforeWriting) <= 1);

    // Open through counted evidence, then replace exactly the reviewed passage.
    const reviewed = '#chapters .ptext[data-start="3"]';
    await page.evaluate(selector => {
      document.getElementById('style-layer').value = 'asl';
      const panel = document.querySelector(selector);
      scrollAndFlash(panel, {analysisVisible: true, behavior: 'instant'});
      LixityReader.inspectPassage(panel, null, panel);
    }, reviewed);
    await page.locator('[data-reader-evidence-paragraph]').click();
    await page.locator('#analysis-evidence-edit').click();
    await editor.waitFor();
    await page.waitForFunction(() => document.activeElement.matches('.cm-content'));
    assert.equal((await selection()).anchor, 'A quiet morning beside the river.');
    await page.keyboard.type('Near dawn, ');
    await Promise.all([page.waitForNavigation(), close.click()]);
    await page.waitForFunction(() => document.querySelector('.reader-inspector-target')?.dataset.start === '3');
    assert.match(await page.locator(reviewed).innerText(), /Near dawn, A quiet morning/);
    assert.equal(await page.locator('#style-layer').inputValue(), 'asl');
    assert.equal(await page.locator('#reader-inspector-close').evaluate(node => document.activeElement === node), true);

    // Inserting lines above a unique passage restores it at its new position.
    await page.evaluate(selector => LixityManuscriptEditor.openPassage(document.querySelector(selector), 'asl'), reviewed);
    await editor.waitFor();
    await editor.focus();
    await page.keyboard.press(modShortcut('Home'));
    await page.keyboard.insertText('## Prefatory heading\n\n');
    await Promise.all([page.waitForNavigation(), close.click()]);
    await page.waitForFunction(() => document.querySelector('.reader-inspector-target')?.dataset.start === '5');
    assert.match(await page.locator('.reader-inspector-target').innerText(), /Near dawn, A quiet morning/);
    assert.equal(await page.locator('.reader-revision-matches').count(), 0);

    // A duplicate paragraph must never be reopened as though it were unique.
    await page.setViewportSize({width: 390, height: 844});
    await page.evaluate(() => LixityManuscriptEditor.openPassage(
      document.querySelector('#chapters .ptext[data-start="7"]'), 'asl'));
    await editor.waitFor();
    await editor.focus();
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type(' Another change.');
    await Promise.all([page.waitForNavigation(), close.click()]);
    const returnStatus = page.locator('#manuscript-return-status');
    await returnStatus.waitFor();
    assert.match(await returnStatus.innerText(), /could not be identified/);
    assert.equal(await page.locator('.reader-inspector-target').count(), 0);

    // The platform save shortcut uses manuscript persistence rather than Save Page.
    await write.click();
    await editor.waitFor();
    await page.keyboard.press(modShortcut('End'));
    await page.keyboard.type(' Shortcut edit.');
    assert.match(await page.locator('#manuscript-save').getAttribute('aria-keyshortcuts'), /^(Control|Meta)\+S$/);
    await page.evaluate(() => {
      document.addEventListener('keydown', event => {
        if (event.key.toLowerCase() === 's') window.saveShortcutHandled = event.defaultPrevented;
      }, true);
    });
    await page.keyboard.press(modShortcut('s'));
    assert.equal(await page.evaluate(() => window.saveShortcutHandled), true);
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'saved');
    assert.match(fs.readFileSync(source, 'utf8'), /Shortcut edit\./);

    // External changes detected on save surface an explicit conflict without overwriting disk.
    fs.writeFileSync(source, '# Changed externally\n');
    await editor.click();
    await page.keyboard.type(' Local draft.');
    await page.waitForFunction(() => document.querySelector('#manuscript-save-status').dataset.state === 'conflict');
    assert.equal(fs.readFileSync(source, 'utf8'), '# Changed externally\n');
    await checkDesktopDirtySync(browser, base);
    await checkFrequentWordReturn(browser);
    await checkSplitReturns(browser);
    console.log('Editor navigation, comparison dirty state, caret, save shortcut, and close flow passed.');
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      await project.close();
    }
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
