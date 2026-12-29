// Context requests reveal their tool and return to the requesting passage.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-workbench-transitions-'));
const html = pythonFixture(`
import json
from dashboard_fixtures import full_dashboard
from lixity.language import get_language_profile
from lixity.workspace_labels import WORKSPACE_LABELS
original = full_dashboard.__globals__['render_dashboard']
full_dashboard.__globals__['SAMPLE'] += '\\n\\n## Context return\\n\\n' + '\\n\\n'.join(
    'Synthetic passage %d. ' % number + 'The quiet garden gives this scene room to continue. ' * 6
    for number in range(40))
def render(*args, **kwargs):
    return original(*args, **{**kwargs,
        'labels': {**get_language_profile('en').labels, **WORKSPACE_LABELS['en']},
        'language_key': 'en', 'enabled_actions': ['analyze', 'research-reader'],
        'manuscript_pdf_token': 'synthetic-project', 'research_context_token': 'synthetic-research',
        'manuscript_source_sha256': 'a' * 64})
full_dashboard.__globals__['render_dashboard'] = render
print(json.dumps(full_dashboard()))
`, {root});
const dossier = {id: 'garden', project_id: 'synthetic-project', title: 'Synthetic garden dossier',
  revision: 1, body: '## Context\n\nA saved synthetic note beside the manuscript.',
  sections: ['Context'], citations: [], tags: [], claims: []};

async function settle(page) {
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function deferToolFrame(page, action) {
  await page.evaluate(actionName => {
    const nativeFrame = window.requestAnimationFrame;
    const pending = [];
    function begin(event) {
      if (!event.target.closest(`[data-reader-action="${actionName}"]`)) return;
      document.removeEventListener('click', begin, true);
      // A key event can precede the next rendered frame on a busy main thread.
      // Hold that frame explicitly rather than relying on machine load.
      window.requestAnimationFrame = callback => { pending.push(callback); return -pending.length; };
    }
    document.addEventListener('click', begin, true);
    window.releaseToolFrame = () => {
      document.removeEventListener('click', begin, true);
      window.requestAnimationFrame = nativeFrame;
      pending.forEach(callback => nativeFrame.call(window, callback));
      delete window.releaseToolFrame;
    };
  }, action);
}

async function documentState(page) {
  return page.locator('#chapters .ptext').evaluateAll(nodes => nodes.map(node => ({
    id: node.id, hash: node.dataset.paragraphSha256, start: node.dataset.start, end: node.dataset.end,
    text: node.querySelector('.ptext-inner > p')?.textContent,
  })));
}

async function createPage(browser, width, reducedMotion = 'reduce') {
  const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion});
  page.setDefaultTimeout(30000);
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {if (message.type() === 'error') errors.push(message.text());});
  await page.route('**/*', route => {
    const request = route.request(), url = new URL(request.url());
    if (request.method() !== 'GET') {
      writes.push(url.pathname);
      return route.fulfill({status: 400, json: {ok: false, message: 'Context reading cannot save'}});
    }
    if (url.origin !== 'http://lixity.test') return route.abort();
    if (url.pathname === '/api/research/dossiers') return route.fulfill({json:
      url.searchParams.has('id') ? {ok: true, ...dossier}
        : {ok: true, project_id: dossier.project_id, dossiers: [dossier]}});
    if (url.pathname.startsWith('/api/')) return route.fulfill({json: {
      ok: true, initialized: true, project_id: dossier.project_id, snapshot: 'synthetic-snapshot',
      records: [], sources: [], dossiers: [dossier], claims: [], decisions: [], candidates: [], links: [],
    }});
    return route.fulfill({contentType: 'text/html', body: html});
  });
  await page.goto('http://lixity.test/');
  await page.locator('#tab-view-analysis').click();
  return {page, errors, writes};
}

async function openFromPassage(page, action, waitForLayout = true, passageIndex = 27) {
  const paragraph = page.locator('#chapters .ptext').nth(passageIndex);
  await paragraph.scrollIntoViewIfNeeded();
  await settle(page);
  const origin = {paragraph, id: await paragraph.getAttribute('id'),
    top: await paragraph.evaluate(node => node.getBoundingClientRect().top)};
  assert.ok(await page.evaluate(() => scrollY) > 1500, 'The request starts well down the manuscript');
  await paragraph.locator('.reader-paragraph-actions').click();
  await page.locator(`#manuscript-context-menu [data-reader-action="${action}"]`).click();
  if (waitForLayout) await settle(page);
  return origin;
}

async function assertPassageInterruptsChapterJump(page, chapterId, input) {
  // Both actions share a task so the pending chapter correction cannot run
  // between them, even on a busy machine.
  const result = await page.evaluate(({chapterId, input}) => {
    const picker = document.getElementById('reader-chapter');
    picker.value = chapterId;
    picker.dispatchEvent(new Event('change', {bubbles:true}));
    const pending = passageArrival;
    const scheduled = pending?.target.id === chapterId && Boolean(pending.frame);
    const panel = document.querySelectorAll('#chapters .ptext')[27];
    panel.scrollIntoView({block:'center', behavior:'instant'});
    const trigger = panel.querySelector('.reader-paragraph-actions');
    if (input === 'keyboard') {
      trigger.focus({preventScroll:true});
      trigger.dispatchEvent(new KeyboardEvent('keydown', {key:'F10', shiftKey:true, bubbles:true, cancelable:true}));
    } else if (input === 'selection') {
      const range = document.createRange();
      range.selectNodeContents(panel.querySelector('.ptext-inner > p'));
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      panel.dispatchEvent(new KeyboardEvent('keyup', {key:'Shift', bubbles:true}));
      getSelection().removeAllRanges();
    } else {
      trigger.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true}));
      const retired = passageArrival !== pending;
      trigger.dispatchEvent(new PointerEvent('pointerup', {bubbles:true}));
      trigger.click();
      return {scheduled, retired};
    }
    return {scheduled, retired: passageArrival !== pending};
  }, {chapterId, input});
  assert.deepEqual(result, {scheduled:true, retired:true}, input + ': a newer paragraph request owns the destination');
  await settle(page);
  if (input === 'selection') return;
  const menu = page.locator('#manuscript-context-menu');
  assert.ok(await menu.isVisible(), 'The current menu remains visible after the chapter jump was superseded');
  await page.keyboard.press('Escape');
  assert.ok(await menu.isHidden());
}

async function assertToolDestination(page, heading, close, width, label) {
  const box = await heading.boundingBox();
  assert.ok(box && box.y >= 0 && box.y + box.height <= 900,
    `${width}: ${label} heading must enter the viewport after a passage request; got ${JSON.stringify(box)}`);
  assert.equal(await close.evaluate(node => document.activeElement === node), true,
    `${width}: ${label} request gives the visible close control keyboard focus`);
  const target = await close.boundingBox();
  const minimum = await page.evaluate(() => matchMedia('(pointer: coarse)').matches ? 44 : 40);
  assert.ok(target && target.width >= minimum && target.height >= minimum,
    `${width}: ${label} close uses the shared pointer target; got ${JSON.stringify(target)}`);
}

async function assertPassageReturn(page, origin, width, label, focusTarget) {
  await settle(page);
  const top = await origin.paragraph.evaluate(node => node.getBoundingClientRect().top);
  assert.ok(Math.abs(top - origin.top) <= 2,
    `${width}: ${label} returns to the requesting passage position (${origin.top} -> ${top})`);
  const target = focusTarget || origin.paragraph.locator('.reader-paragraph-actions');
  assert.equal(await target.evaluate(node => document.activeElement === node), true,
    `${width}: ${label} returns keyboard focus to its origin control`);
}

async function assertToolbarDossierReturn(page, paragraph, width) {
  // The sticky reading toolbar can open a tool while prose is still visible.
  // Its passage position is retained, but the toolbar remains the focus origin.
  const dossierToggle = page.locator('#workspace-reader-toggle');
  for (const dismissal of ['Close', 'Escape']) {
    const origin = {paragraph};
    // Locator actionability may scroll ancestors before delivering the input.
    // Retain the native departure, rather than an earlier automation rectangle.
    await dossierToggle.evaluate((node, id) => node.addEventListener('pointerdown', () => {
      node._readingDeparture = document.getElementById(id).getBoundingClientRect().top;
    }, {once: true, capture: true}), await paragraph.getAttribute('id'));
    await dossierToggle.click();
    origin.top = await dossierToggle.evaluate(node => {
      const top = node._readingDeparture; delete node._readingDeparture; return top;
    });
    assert.ok(Number.isFinite(origin.top), 'The native toolbar input retains a real passage origin');
    await settle(page);
    assert.equal(await page.locator('#workspace-reader-panel').isVisible(), true);
    if (dismissal === 'Escape') {
      // Companion tabs change content without replacing the original opener.
      await page.locator('[data-context-tool="analysis"]').press('Enter');
      await page.locator('[data-context-tool="dossier"]').press('Enter');
    }
    const close = page.locator('#workspace-reader-close');
    if (dismissal === 'Close') await close.click();
    else {
      // Keyboard focus exposes the close shortcut as the innermost help layer.
      // Escape dismisses that help first, then closes the companion itself.
      await close.focus();
      await page.waitForFunction(() => document.getElementById('lixity-tooltip').getAttribute('aria-hidden') === 'false');
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true');
      assert.equal(await page.locator('#workspace-reader-panel').isVisible(), true,
        `${width}: Dismissing focused shortcut help preserves the open Dossier`);
      await page.keyboard.press('Escape');
    }
    assert.equal(await page.locator('#workspace-reader-panel').isVisible(), false,
      `${width}: Reading-toolbar Dossier ${dismissal} closes its context tool`);
    await assertPassageReturn(page, origin, width,
      `Reading-toolbar Dossier ${dismissal}`, dossierToggle);
  }
}

(async () => {
  const browser = await launchChromium();
  try {
    for (const width of [390, 320, 1440]) {
      const {page, errors, writes} = await createPage(browser, width);
      const original = await documentState(page);
      // A document destination must retire context belonging to another passage.
      await openFromPassage(page, 'values');
      const chapterId = await page.locator('#reader-chapter option').evaluateAll(options =>
        options.find(option => option.value)?.value);
      await page.locator('#reader-chapter').selectOption(chapterId);
      await page.waitForFunction(id => document.getElementById(id).classList.contains('flash'), chapterId);
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        'Choosing another chapter closes the previous passage inspector');
      await assertPassageInterruptsChapterJump(page, chapterId, 'keyboard');
      await assertPassageInterruptsChapterJump(page, chapterId, 'pointer');
      await assertPassageInterruptsChapterJump(page, chapterId, 'selection');
      await openFromPassage(page, 'values');
      const elsewhere = page.locator('#chapters .ptext').nth(28);
      await elsewhere.locator('.ptext-inner > p').click();
      await settle(page);
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        'Reading another paragraph retires the old passage context');
      await openFromPassage(page, 'values');
      await page.locator('[data-context-tool="dossier"]').click();
      await openFromPassage(page, 'companion', true, 28);
      await page.locator('[data-context-tool="analysis"]').click();
      assert.equal(await page.locator('#reader-inspector .reader-passage-context .ctl-note').first().textContent(),
        await elsewhere.evaluate(panel => {
          const heading = panel.closest('.chapter').querySelector('h2,h3');
          return heading.textContent.trim() + ' · ' + uiFormat('reading_passage_lines', {start:panel.dataset.start, end:panel.dataset.end});
        }), 'Switching tools explains the current requested passage, not a cached earlier paragraph');
      await page.locator('#reader-inspector-close').click();
      await openFromPassage(page, 'values');
      const reading = page.locator('#chapters .ptext').nth(27);
      // A real wheel journey leaves the inspected paragraph; tool scroll is separate.
      await reading.hover();
      await page.mouse.wheel(0, 1800);
      await page.waitForFunction(() => LixityWorkbench.state().contextTool === 'none');
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        'Continuing to read beyond the inspected passage closes its obsolete context');
      await page.locator('#manuscript-analysis-toggle').click();
      assert.ok(await page.locator('#style-layer').inputValue(), 'The active measure coexists with tense flags');
      const flagged = page.locator('#chapters .ptext.flagged').first();
      await flagged.scrollIntoViewIfNeeded();
      const reason = flagged.locator('[data-reader-flag]');
      assert.equal(await reason.isVisible(), true, 'A review flag has a visible labelled action');
      assert.match(await reason.textContent(), /Tense/);
      await reason.focus(); await page.keyboard.press('Enter');
      await settle(page);
      assert.equal(await page.locator('#reader-inspector .reader-passage-flag').isVisible(), true,
        'Keyboard activation reveals the independent tense explanation');
      assert.equal(await page.locator('#reader-inspector .reader-passage-flag').textContent().then(text => /Heuristic/.test(text)), true);
      await page.screenshot({path: path.join(artifacts, `${width}-flag-explained.png`)});
      await page.locator('#reader-inspector-close').click();
      await page.locator('#manuscript-analysis-toggle').click();
      const valuesOrigin = await openFromPassage(page, 'values');
      if (width <= 900) {
        await page.screenshot({path: path.join(artifacts, `${width}-values-open.png`)});
        await assertToolDestination(page, page.locator('#reader-inspector-title'),
          page.locator('#reader-inspector-close'), width, 'Values');
      } else {
        const boxes = await page.evaluate(id => ({
          passage: document.getElementById(id).getBoundingClientRect().toJSON(),
          dock: document.getElementById('workspace-context-panel').getBoundingClientRect().toJSON(),
          scrollY,
        }), valuesOrigin.id);
        assert.ok(boxes.dock.x > boxes.passage.x + boxes.passage.width,
          'Desktop context stays beside the manuscript');
        assert.ok(boxes.scrollY > 1500, 'Desktop context does not jump to the document top');
        assert.ok(Math.abs(boxes.passage.y - valuesOrigin.top) <= 2,
          'Opening desktop context preserves the passage position');
      }
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        `${width}: Escape closes the requested Values tool`);
      await assertPassageReturn(page, valuesOrigin, width, 'Values Escape');

      const dossierOrigin = await openFromPassage(page, 'companion');
      if (width <= 900) await assertToolDestination(page, page.locator('#workspace-reader-panel .workspace-reader-head'),
        page.locator('#workspace-reader-close'), width, 'Dossier');
      await page.waitForFunction(() => !document.getElementById('workspace-reader-dossier').disabled);
      await page.locator('#workspace-reader-dossier').selectOption(dossier.id);
      await page.locator('#workspace-reader-body h3').waitFor();
      assert.match(await page.locator('#workspace-reader-body').textContent(), /A saved synthetic note/);
      await page.locator('#workspace-reader-close').click();
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        `${width}: The dossier close control closes its context tool`);
      await assertPassageReturn(page, dossierOrigin, width, 'Dossier close');

      if (width === 390) {
        await openFromPassage(page, 'companion');
        await page.locator('#workspace-reader-close').focus();
        const scheduled = await page.evaluate(() => {
          const original = window.requestAnimationFrame, frames = [];
          window.requestAnimationFrame = callback => { frames.push(callback); return frames.length; };
          try {
            document.getElementById('workspace-reader-close').click();
            document.getElementById('reader-focus').focus();
          } finally { window.requestAnimationFrame = original; }
          for (const callback of frames) callback(performance.now());
          return frames.length;
        });
        assert.ok(scheduled > 0, 'closing the mobile dossier schedules a return');
        assert.equal(await page.locator('#reader-focus').evaluate(node => document.activeElement === node), true,
          'dossier return does not override a later explicit focus choice');
      }

      await assertToolbarDossierReturn(page, dossierOrigin.paragraph, width);

      if (width <= 900) {
        await openFromPassage(page, 'companion');
        // A later passage owns its explicit request even while another tool is open.
        const laterOrigin = await openFromPassage(page, 'values', true, 33);
        await assertToolDestination(page, page.locator('#reader-inspector-title'),
          page.locator('#reader-inspector-close'), width, 'Later passage Values');
        await page.keyboard.press('Escape');
        await assertPassageReturn(page, laterOrigin, width, 'Later passage cross-tool request');
      }

      if (width > 900) {
        // The desktop sidebar remains reachable without scrolling the manuscript.
        const viewTop = await dossierOrigin.paragraph.evaluate(node => node.getBoundingClientRect().top);
        await page.locator('#tab-view-research').click();
        assert.equal(await page.locator('#tab-view-research').getAttribute('aria-selected'), 'true');
        await page.locator('#tab-view-analysis').click();
        await settle(page);
        assert.equal(await page.locator('#tab-view-analysis').getAttribute('aria-selected'), 'true');
        assert.ok(Math.abs(await dossierOrigin.paragraph.evaluate(node => node.getBoundingClientRect().top) - viewTop) <= 2,
          `${width}: Manuscript / Research navigation preserves the passage origin`);
      }
      assert.deepEqual(await documentState(page), original, `${width}: Tools preserve source text and IDs`);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false,
        `${width}: Context transitions do not create horizontal overflow`);
      assert.deepEqual(errors, [], `${width}: Context transitions have no runtime or console errors`);
      assert.deepEqual(writes, [], `${width}: Context transitions never save or retain source data`);
      await page.screenshot({path: path.join(artifacts, `${width}-returned.png`)});
      await page.close();
    }
    for (const width of [1440, 390]) {
      const {page, errors, writes} = await createPage(browser, width, 'no-preference');
      const original = await documentState(page);
      // Keyboard reversal can arrive before the tool's entrance animation finishes.
      if (width > 900) await deferToolFrame(page, 'values');
      const valuesOrigin = await openFromPassage(page, 'values', false);
      await page.keyboard.press('Escape');
      if (width > 900) await page.evaluate(() => window.releaseToolFrame());
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        `${width}: Immediate Escape reverses an opening Values tool`);
      await assertPassageReturn(page, valuesOrigin, width, 'Immediate Values reversal');
      if (width > 900) await deferToolFrame(page, 'companion');
      const dossierOrigin = await openFromPassage(page, 'companion', false);
      await page.keyboard.press('Escape');
      if (width > 900) await page.evaluate(() => window.releaseToolFrame());
      assert.equal(await page.locator('#workspace-context-panel').isVisible(), false,
        `${width}: Immediate Escape reverses an opening Dossier tool`);
      await assertPassageReturn(page, dossierOrigin, width, 'Immediate Dossier reversal');
      await assertToolbarDossierReturn(page, dossierOrigin.paragraph, width);

      if (width > 900) {
        await deferToolFrame(page, 'companion');
        const layerOrigin = await openFromPassage(page, 'companion', false);
        const analysisToggle = page.locator('#manuscript-analysis-toggle');
        await analysisToggle.click();
        await analysisToggle.click();
        await page.evaluate(() => window.releaseToolFrame());
        await assertPassageReturn(page, layerOrigin, width, 'Opening Dossier and rapid Analysis display changes', analysisToggle);
        await page.locator('#workspace-reader-close').click();
        await settle(page);

        await openFromPassage(page, 'companion');
        const later = page.locator('#chapters .ptext').nth(33);
        await later.scrollIntoViewIfNeeded();
        await settle(page);
        const currentReading = {paragraph: later, top: await later.evaluate(node => node.getBoundingClientRect().top)};
        await page.locator('#workspace-reader-close').click();
        await assertPassageReturn(page, currentReading, width, 'Settled Dossier keeps later reading position',
          page.locator('#workspace-reader-toggle'));
      }

      const motionOrigin = await openFromPassage(page, 'values', false);
      // Enter activates the focused tab without waiting for an earlier entrance to finish.
      await page.locator('[data-context-tool="dossier"]').press('Enter');
      await page.locator('[data-context-tool="analysis"]').press('Enter');
      await page.locator('[data-context-tool="dossier"]').press('Enter');
      const activeEffects = await page.locator('#workspace-context-panel').evaluate(node => {
        const effects = node.getAnimations({subtree: true}).filter(effect => effect.playState === 'running');
        for (const effect of effects) {
          if (effect.id === "lixity-reveal") assertCompositorEffect(effect);
        }
        function assertCompositorEffect(effect) {
          const allowed = new Set(['opacity', 'transform', 'offset', 'computedOffset', 'easing', 'composite']);
          if (effect.effect.getKeyframes().some(frame => Object.keys(frame).some(key => !allowed.has(key)))) {
            throw new Error('Workspace entrances must only animate compositable properties');
          }
          if (effect.effect.getTiming().iterations !== 1) throw new Error('Workspace entrances must finish');
        }
        // Slow active effects only to keep the preference-change check deterministic.
        effects.forEach(effect => effect.updatePlaybackRate(.01));
        return effects.length;
      });
      assert.ok(activeEffects > 0, `${width}: Normal motion gives the newly requested context a visible reveal`);
      await page.emulateMedia({reducedMotion: 'reduce'});
      await page.waitForFunction(() => !document.getElementById('workspace-reader-dossier').disabled);
      await page.locator('#workspace-reader-dossier').selectOption(dossier.id);
      await page.locator('#workspace-reader-body h3').waitFor();
      await settle(page);
      assert.equal(await page.locator('#workspace-context-panel').evaluate(node =>
        node.getAnimations({subtree: true}).filter(effect => ['running', 'paused'].includes(effect.playState)).length),
      0, `${width}: A live reduced-motion preference cancels the active context reveal`);
      assert.equal(await page.locator('[data-context-tool="dossier"]').getAttribute('aria-pressed'), 'true',
        `${width}: Rapid tool reversals retain the final requested Dossier`);
      assert.match(await page.locator('#workspace-reader-body').textContent(), /A saved synthetic note/);
      if (width <= 900) {
        const heading = await page.locator('#workspace-reader-panel .workspace-reader-head').boundingBox();
        assert.ok(heading && heading.y >= 0 && heading.y + heading.height <= 900,
          'Rapid mobile tool reversals keep the final context heading in the viewport');
      }
      await page.locator('#workspace-reader-close').click();
      await assertPassageReturn(page, motionOrigin, width, 'Rapid context reversal');
      assert.deepEqual(await documentState(page), original, `${width}: Motion never replaces source text or IDs`);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      assert.deepEqual(errors, [], `${width}: Motion and live preferences have no runtime errors`);
      assert.deepEqual(writes, [], `${width}: Rapid transitions never save or retain source data`);
      await page.screenshot({path: path.join(artifacts, `${width}-motion-returned.png`)});
      await page.close();
    }
    console.log(`Workbench context transitions passed at 390/320/1440 pixels with reduced and normal motion; screenshots: ${artifacts}`);
  } finally {await browser.close();}
})().catch(error => {console.error(error); console.error(`Screenshots: ${artifacts}`); process.exitCode = 1;});
