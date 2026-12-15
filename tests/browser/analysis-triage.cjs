const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
// Real native review decisions are project-local and never manuscript tasks.
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const {expect} = require(require('node:path').join(playwrightModule, 'test'));
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-analysis-triage-'));
const python = process.env.PYTHON_BIN || path.join(root, '.venv/bin/python');

(async () => {
  const server = await startNativeServer(`
import json, sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.manuscript_editing import ManuscriptStore
from lixity.server import LixityServerHandler
base = Path(sys.argv[1]); project = base / 'project'; project.mkdir()
text = '## First\\n\\nShe walks. She waits. She watches.\\n\\n> The gate remained shut.\\n\\nShe walks. She waits. She walked. She watches. She waited. “She watched.”\\n\\n## Second\\n\\nHe walks. He waits. He watches. He walked. He waited. He watched.\\n'
text = text.replace('\\n\\n## Second', '\\n\\n' + 'Brass lamps on granite. ' * 30 + '\\n\\n## Second')
text += '\\n' + 'Silver dust. Granite gates. Silent fog. ' * 30 + '\\n'
source = project / 'manuscript.md'; source.write_text(text.replace('She walks. She waits. She watches.', '“She walks.”', 1))
store = ManuscriptStore(project, source)
opened = store.open()
store.save(opened['document'], opened['revision'], 'a' * 32, text)
(project / 'lixity.toml').write_text('manuscript = "manuscript.md"\\nlanguage = "en"\\n')
LixityServerHandler.workspace_root = str(project); LixityServerHandler.source_input = str(source)
LixityServerHandler.exports_dir = str(project / 'exports'); LixityServerHandler.language = 'en'
LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'source': str(source), 'project': str(project)}), flush=True)
server.serve_forever()
`, artifacts);
  let browser;
  try {
    browser = await launchChromium();
    const page = await browser.newPage({viewport:{width:1440,height:950}, reducedMotion:'reduce'});
    const errors = [], markerWrites = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => {
      if (request.method() === 'POST' && request.url().includes('/api/marker-')) markerWrites.push(request.url());
    });
    const original = fs.readFileSync(server.fixture.source);
    const rows = page.locator('#flags .flag-row');
    async function overview() {
      await page.locator('#tab-view-analysis').click();
      await page.locator('#workbench-overview-open').click();
      await openAnalysisSection(page, 'flags');
      await page.locator('#flags').scrollIntoViewIfNeeded();
      await rows.first().locator('.triage-read-cell button').scrollIntoViewIfNeeded();
      await expect(rows.first().locator('.triage-read-cell button')).toBeVisible();
      await expect(page.locator('#flags .triage-choice').first()).toBeEnabled();
    }
    await page.goto(server.fixture.url);
    const sourceRevision = createHash('sha256').update(original).digest('hex');
    const projectToken = await page.locator('body').getAttribute('data-manuscript-project-token');
    let staleDelta = true;
    const deltaURL = /\/api\/manuscript-delta\?project_token=[a-f0-9]{64}$/;
    const reviewURL = '**/api/analysis-review?project_token=*';
    const chapterDelta = page.locator('#matrix tr[data-chapter-num="1"] .chapter-revision-delta');
    const baseline = page.locator('#matrix-revision-baseline');
    let measured;
    await page.route(deltaURL, async route => {
      assert.equal(new URL(route.request().url()).searchParams.get('project_token'), projectToken);
      const response = await route.fetch();
      measured = await response.json();
      assert.equal(measured.current.revision, sourceRevision);
      const current = staleDelta ? {...measured.current, revision:'0'.repeat(64)} : measured.current;
      return route.fulfill({response, json:{...measured, current}});
    });
    await page.route(reviewURL, route => route.fulfill({status:503, json:{ok:false}}));
    const staleResponse = page.waitForResponse(response => deltaURL.test(response.url()));
    await openAnalysisSection(page, 'matrix');
    await staleResponse;
    await expect(baseline).toBeHidden();
    await expect(chapterDelta).toHaveCount(0);
    await openAnalysisSection(page, 'flags');
    await expect(page.locator('#triage-save-status')).toContainText('could not be confirmed');
    staleDelta = false;
    await openAnalysisSection(page, 'matrix');
    await expect(baseline).toContainText('Chapter changes · since ');
    await expect(baseline.locator('a')).toHaveAttribute('href', '/guides/metrics/en.html#revisions');
    assert.deepEqual(measured.chapter_deltas.map(row => [row.num, row.match_status, row.words_delta]), [[1, 'matched', 4], [2, 'matched', 0]]);
    const displayedWords = page.locator('#matrix tr[data-chapter-num="1"] [data-revision-metric="words_delta"]');
    assert.equal(Number(await displayedWords.evaluate(cell => cell.firstChild.textContent)), measured.chapter_deltas[0].words,
      'The chapter matrix and retained revisions count the same passage including the blockquote');
    await expect(chapterDelta).toHaveCount(3);
    await expect(chapterDelta.first()).toHaveText('+4');
    await expect(chapterDelta.last()).toContainText('percentage points');
    await expect(page.locator('#matrix tr[data-chapter-num="2"] .chapter-revision-delta')).toHaveCount(0);
    const matrixLink = page.locator('#matrix tr[data-chapter-num="1"] a.chapter-link');
    await matrixLink.click();
    await expect(page.locator('#chapters')).toBeVisible();
    await page.unroute(reviewURL);
    await page.unroute(deltaURL);
    await overview();
    assert.ok(await rows.count() >= 2);
    await expect(page.locator('#flags .flag-row[role="button"]')).toHaveCount(0);
    await expect(page.locator('#flags [data-marker-kind]')).toHaveCount(0);
    await expect(page.locator('#triage-method')).toHaveText('Heuristic word patterns · quotations included');
    await expect(page.locator('#flags')).toContainText('Word forms can be ambiguous.');
    await expect(page.locator('#flags')).toContainText('A flashback or a change of voice may explain a shift.');
    await rows.first().locator('.triage-reason summary').click();
    await expect(rows.first().locator('.triage-reason')).toContainText('Present 3 (50.0%) · Past 3 (50.0%)');
    await expect(page.locator('#manuscript-analysis-panels')).toBeVisible();
    assert.equal(await page.locator('#flags [data-triage-pill-group], #flags .triage-quick-actions').count(), 0);
    const reasonFilter = page.locator('#triage-signal');
    const chapterFilter = page.locator('#triage-chapter');
    const savedFilter = page.locator('#triage-status-filter');
    const reset = page.locator('#triage-reset');
    const noMatches = page.locator('#triage-empty');
    await reasonFilter.selectOption('outside_all');
    await expect(page.locator('.flag-row:visible')).toHaveCount(2);
    await savedFilter.selectOption('pending');
    await chapterFilter.selectOption('2');
    await expect(page.locator('.flag-row:visible')).toHaveCount(1);
    await expect(page.locator('#triage-selection')).toContainText('2. Second');
    await expect(page.locator('#triage-selection')).toContainText('Still mixed outside quotes');
    await expect(page.locator('#filter-flags')).toBeChecked(); // The previous chapter drill is preserved.
    await savedFilter.selectOption('kept');
    await expect(noMatches).toBeVisible();
    await expect(page.locator('#flags .flags-wrap')).toBeHidden();
    await expect(page.locator('#triage-next')).toBeDisabled();
    await reset.press('Enter');
    await expect(chapterFilter).toBeFocused();
    for (const control of [chapterFilter, reasonFilter, savedFilter]) await expect(control).toHaveValue('');
    await expect(noMatches).toBeHidden();
    await expect(page.locator('.flag-row:visible')).toHaveCount(2);
    await rows.nth(1).locator('.triage-choice').selectOption('later');
    const initialDecision = await rows.first().locator('.triage-saved-state').textContent();
    await rows.first().locator('.triage-choice').selectOption('kept');
    await expect(rows.first().locator('.triage-saved-state')).toHaveText(initialDecision);
    await rows.first().locator('[data-triage-save]').click();
    await expect(rows.first().locator('.triage-saved-state')).toHaveText('Deliberately kept');
    await expect(page.locator('#triage-progress')).toContainText('1 /');
    await expect(rows.first().locator('[data-triage-save]')).toBeFocused();
    await expect(rows.nth(1).locator('.triage-choice')).toHaveValue('later');
    await expect(rows.nth(1).locator('.triage-saved-state')).toHaveText('Not reviewed');
    const nextOpen = page.locator('#analysis-next-passage [data-review-tense]');
    await expect(nextOpen).toHaveAttribute('data-target', await rows.nth(1).getAttribute('data-target'));
    await expect(nextOpen).toHaveText('Review next pending cue');
    const target = await rows.first().getAttribute('data-target');
    await rows.first().locator('.triage-read-cell button').click();
    assert.equal(await page.evaluate(id => {
      const passage = document.getElementById(id), original = passage.dataset.paragraphSha256;
      passage.dataset.paragraphSha256 = '0'.repeat(64);
      const available = LixityAnalysisReview.available(passage);
      passage.dataset.paragraphSha256 = original;
      return available;
    }, target), false, 'A changed passage cannot select an old decision');
    await page.locator('#workbench-overview-open').click();
    await openAnalysisSection(page, 'analysis-measurements');
    await page.locator('#workbench-overview-back').click();
    await expect(page.locator('#flags')).toBeHidden();
    await page.locator('#triage-status-filter').selectOption('unreviewed', {force:true});
    await page.locator(`#${target} .reader-paragraph-actions`).click();
    await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
    const comparison = page.locator('#reader-inspector-body .reader-tense-counts');
    await comparison.locator('summary').click();
    const inside = page.locator('#reader-inspector-body .reader-tense-filter [value="inside"]');
    await inside.check();
    const selectedCue = page.locator('#reader-inspector-body .reader-tense-cue').last();
    await expect(selectedCue).toHaveText('watched');
    await selectedCue.click();
    await expect(selectedCue).toHaveAttribute('aria-current', 'true');
    const selectedQuote = await selectedCue.textContent();
    const top = () => page.locator(`#${target} .ptext-inner > p`).evaluate(el => el.getBoundingClientRect().top);
    const previousTop = await top();
    await page.locator('#reader-inspector-body [data-reader-action="review"]').click();
    await expect(page.locator('#flags')).toBeVisible();
    await expect(rows.first().locator('.triage-saved-state')).toHaveText('Deliberately kept');
    await expect(rows.first().locator('.triage-choice')).toBeFocused();
    assert.equal(await page.locator('#triage-status-filter').inputValue(), '', 'A conflicting filter cannot hide the selected decision');
    await page.locator('#workbench-overview-back').click();
    await expect(comparison.locator('.reader-tense-positions')).toBeVisible();
    await expect(inside).toBeChecked();
    await expect(page.locator('#reader-inspector-body [data-reader-action="review"]')).toBeFocused();
    await expect(selectedCue).toHaveAttribute('aria-current', 'true');
    await page.waitForFunction(([target, quote]) => {
      const range = [...(CSS.highlights.get('lixity-tense-current') || [])][0];
      return range?.toString() === quote && document.getElementById(target).contains(range.startContainer);
    }, [target, selectedQuote]);
    await expect.poll(async () => Math.abs(await top() - previousTop)).toBeLessThan(2);
    // Saving an echo or passive example invalidates the review snapshot. Open the
    // selected tense decision before the replacement snapshot reaches the UI.
    for (const status of ['kept', 'unreviewed']) {
      await page.locator('#reader-inspector-body [data-reader-action="review"]').press('Enter');
      await reasonFilter.selectOption('outside_all');
      await savedFilter.selectOption(status);
      await page.locator('#workbench-overview-back').click();
      await page.evaluate(() => document.dispatchEvent(new Event('lixity:passage-decision-saved')));
      let resume;
      const gate = new Promise(resolve => { resume = resolve; });
      await page.route(reviewURL, async route => { await gate; await route.continue(); }, {times: 1});
      try {
        const request = page.waitForRequest(reviewURL);
        await page.locator('#reader-inspector-body [data-reader-action="review"]').press('Enter');
        await request;
        await expect(savedFilter).toBeDisabled();
        await expect(rows.first()).toBeVisible();
      } finally { resume(); }
      await expect(savedFilter).toBeEnabled();
      await expect(savedFilter).toHaveValue(status === 'kept' ? 'kept' : '');
      await expect(reasonFilter).toHaveValue('outside_all');
      await expect(rows.first()).toBeVisible();
      await expect(rows.first().locator(':focus')).toHaveCount(1);
      await expect(rows.nth(1).locator('.triage-choice')).toHaveValue('later');
      await expect(rows.nth(1).locator('.triage-saved-state')).toHaveText('Not reviewed');
      await expect(nextOpen).toHaveAttribute('data-target', await rows.nth(1).getAttribute('data-target'));
      await page.locator('#workbench-overview-back').click();
    }
    await page.reload(); await overview();
    await expect(rows.first().locator('.triage-saved-state')).toHaveText('Deliberately kept');
    await page.locator('#triage-status-filter').selectOption('unreviewed');
    assert.equal(await page.locator('#flags .flag-row:not([hidden])').count(), await rows.count() - 1);
    await page.locator('#triage-next').click();
    await expect(page.locator('#chapters')).toBeVisible();
    await expect(page.locator('#filter-flags')).not.toBeChecked(); // Opening an individual cue after reload.
    await page.locator('#workbench-overview-open').click();
    await expect(page.locator('#analysis-measurements .kpi').first()).toBeVisible();
    await openAnalysisSection(page, 'flags');
    await expect(page.locator('#triage-status-filter')).toHaveValue('unreviewed');
    await rows.nth(1).locator('.triage-choice').selectOption('later');
    await rows.nth(1).locator('[data-triage-save]').click();
    await expect(rows.nth(1).locator('.triage-saved-state')).toHaveText('Review later');
    await expect(noMatches).toBeVisible();
    await expect(reset).toBeFocused();
    await savedFilter.selectOption('pending');
    await expect(page.locator('.flag-row:visible')).toHaveCount(1);
    await rows.nth(1).locator('.triage-choice').selectOption('changed');
    await rows.nth(1).locator('[data-triage-save]').click();
    await expect(page.locator('#review-passage-reason')).toHaveText('All tense cues have been reviewed.');
    await expect(nextOpen).toHaveAttribute('hidden', '');
    await reset.click();
    await rows.nth(1).locator('.triage-choice').selectOption('later');
    await rows.nth(1).locator('[data-triage-save]').click();
    await expect(rows.nth(1).locator('.triage-saved-state')).toHaveText('Review later');
    await expect(page.locator('#triage-progress')).toContainText('1 /');
    for (const width of [1440, 320]) {
      await page.setViewportSize({width,height:950});
      await openAnalysisSection(page, 'flags');
      await page.locator('#flags').scrollIntoViewIfNeeded();
      if (width === 320) {
        const positions = await rows.first().evaluate(row => ({
          read:row.querySelector('.triage-read-cell').getBoundingClientRect().bottom,
          decision:row.querySelector('.triage-decision-cell').getBoundingClientRect().top,
        }));
        assert.ok(positions.read <= positions.decision, 'Reading precedes decisions without overlapping mobile cards');
        const mobileTarget = await rows.first().getAttribute('data-target');
        await rows.first().locator('.triage-read-cell button').click();
        await page.locator(`#${mobileTarget} .reader-paragraph-actions`).click();
        await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
        await expect(page.locator('#reader-inspector-body [data-reader-action="review"]')).toBeVisible();
        await page.screenshot({path:path.join(artifacts, 'review-passage-320.png')});
        await page.locator('#reader-inspector-body [data-reader-action="review"]').click();
        await expect(rows.first().locator('.triage-choice')).toBeFocused();
      }
      await page.screenshot({path:path.join(artifacts,`review-${width}.png`)});
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    assert.deepEqual(fs.readFileSync(server.fixture.source), original);
    execFileSync(python, ['-c', [
      'from pathlib import Path', 'from uuid import uuid4', 'import sys',
      'from lixity.manuscript_editing import ManuscriptStore',
      'p=Path(sys.argv[1])', 'store=ManuscriptStore(p.parent,p)', 'opened=store.open()',
      "store.save(store.document,opened['revision'],uuid4().hex,opened['text']+'\\nNew unrelated text.\\n')",
    ].join(';'), server.fixture.source]);
    await page.reload(); await overview();
    await expect(rows.first().locator('.triage-saved-state')).toHaveText('Earlier decision is stale');
    const earlier = rows.first().locator('.triage-previous');
    await expect(earlier).toContainText('Previous decision: Deliberately kept');
    await expect(earlier).toContainText('The manuscript changed after this decision.');
    await expect(earlier.locator('time')).toHaveAttribute('datetime', /T/);
    const previousVersion = earlier.getByRole('button', {name:'Compare reviewed version'});
    const history = page.locator('#manuscript-comparison[open]');
    const historyRoute = '**/api/analysis-review-history?*';
    for (const invalid of [{reviewed_revision:'0'.repeat(64)}, {anchor:{start_line:1,end_line:999999}}]) {
      await page.route(historyRoute, async route => {
        const response = await route.fetch();
        await route.fulfill({response, json:{...await response.json(), ...invalid}});
      }, {times:1});
      await previousVersion.click();
      await expect(earlier.getByRole('status')).toContainText('could not be confirmed');
      await expect(history).toBeHidden();
    }
    await previousVersion.click();
    await expect(history).toBeVisible();
    await expect(history.locator('#manuscript-comparison-use')).toBeHidden();
    assert.match(await history.locator('#manuscript-comparison-base').evaluate(field =>
      field.value.slice(field.selectionStart, field.selectionEnd)), /walk/i);
    await history.locator('#manuscript-comparison-cancel').click();
    await expect(previousVersion).toBeFocused();
    await expect(rows.first().locator('.triage-choice')).toHaveValue('');
    await expect(page.locator('#triage-progress')).toContainText('0 /');
    const refine = page.locator('#triage-refine');
    await expect(savedFilter).toBeHidden();
    await refine.press('Enter');
    await expect(refine).toHaveAttribute('aria-expanded', 'true');
    await savedFilter.selectOption('stale');
    await refine.press('Enter');
    await expect(savedFilter).toBeHidden();
    await expect(page.locator('#triage-selection')).toContainText('Earlier decision is stale');
    assert.ok(await page.locator('#flags .flag-row:not([hidden])').count() >= 2);
    await rows.first().locator('.triage-choice').selectOption('kept');
    let release;
    const held = new Promise(resolve => {release=resolve;});
    await page.route('**/api/analysis-review', async route => {
      await held;
      await route.fulfill({status:409,json:{ok:false,message:'Synthetic stale state'}});
    });
    await rows.first().locator('[data-triage-save]').click();
    await expect(rows.first().locator('.triage-choice')).toBeDisabled();
    release();
    await expect(page.locator('#triage-save-status')).toContainText('could not be confirmed');
    await expect(page.locator('#triage-reload')).toBeVisible();
    execFileSync(python, ['-c', "from pathlib import Path; import sys; Path(sys.argv[1]).write_text('## First\\n\\nShe walks. She waits.\\n')", server.fixture.source]);
    await page.reload();
    await page.locator('#tab-view-analysis').click();
    await page.locator('#workbench-overview-open').click();
    await openAnalysisSection(page, 'flags');
    await expect(page.locator('#triage-progress')).toContainText('2 previously saved decisions');
    await expect(page.locator('#triage-progress')).toContainText('for this manuscript');
    await expect(page.locator('#triage-progress')).toContainText('retained');
    const unmatched = page.locator('#triage-progress + details');
    await unmatched.locator('summary').click();
    await expect(unmatched.locator('li')).toHaveCount(2);
    await unmatched.getByRole('button', {name:'Compare reviewed version'}).first().click();
    await expect(history).toBeVisible();
    await history.locator('#manuscript-comparison-cancel').click();
    await unmatched.locator('summary').click();
    assert.equal(await rows.count(), 0);
    assert.equal(JSON.parse(fs.readFileSync(path.join(server.fixture.project, '.lixity/analysis-review.json'))).decisions.length, 2);
    for (const width of [1440, 320]) {
      await page.setViewportSize({width,height:950});
      await openAnalysisSection(page, 'flags');
      await page.locator('#flags').scrollIntoViewIfNeeded();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.screenshot({path:path.join(artifacts,`review-unmatched-${width}.png`)});
    }
    assert.deepEqual(markerWrites, []);
    assert.deepEqual(errors, []);
    console.log(`Native analysis triage: explicit decisions, reload, no manuscript/task writes, deferred count, stale source, filters, next-passage, conflict recovery and desktop/mobile passed. Screenshots: ${artifacts}`);
  } finally {
    if (browser) await browser.close();
    await server.close();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
