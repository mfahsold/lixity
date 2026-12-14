// Thresholds and metric overlays must agree on which tense signals are inspectable.
const assert = require('node:assert/strict');
const path = require('node:path');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const fixtures = pythonFixture(`
import json
from dashboard_fixtures import full_dashboard as render
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.ui.dashboard import render_analysis
from lixity.ui.render_contracts import DashboardOptions
original = render.__globals__['render_dashboard']
fixtures = {}
for threshold in (1, 2, 3):
    def override(*args, **kwargs):
        for severity, p in enumerate(args[1][:3], 1):
            p.severity = severity
            p.flag_min = 2  # Deliberately different from the dashboard threshold.
        return original(*args, **{**kwargs, 'flag_min_severity': threshold})
    render.__globals__['render_dashboard'] = override
    fixtures[threshold] = render(include_evidence=True)
source = '\\n\\n'.join((
    '## A visit', 'No doubt.',
    'She is here. He is there. I am late. "She was here. He was there. I was late."',
    'She is here. He was there. I am late. We were there.',
    'I am home. She is home.', 'I was home. She was home.',
    'She waits. ' * 9 + 'He waited. ' * 3,
    'She waits. ' * 3 + 'He waited. ' * 3,
))
config, language = resolve_document_config(source, 'en')
measured = analyze_document(source, config, FingerprintThresholds(), include_evidence=True)
assert [p.tense_priority for p in measured.paragraphs] == [
    'counts', 'context', 'alternation', 'counts', 'boundary', 'counts', 'counts']
journey = render_analysis(measured, language, title='Synthetic tense cues', flag_min_severity=2,
                          options=DashboardOptions(controls=True, corpus_config=config))
print(json.dumps({'thresholds': fixtures, 'journey': journey}))
`, {root});
(async () => {
  const browser = await launchChromium();
  try {
    for (const [threshold, html] of Object.entries(fixtures.thresholds)) for (const width of [1440, 390]) {
      const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://localhost/**', route => route.fulfill({contentType: 'text/html', body: html}));
      await page.goto('http://localhost/');
      await page.locator('#tab-view-analysis').click();
      for (let severity = 1; severity <= 3; severity++) {
        const panel = page.locator(`#p-${severity - 1}`);
        const flagged = severity >= Number(threshold);
        assert.equal(await panel.evaluate(node => node.classList.contains('flagged')), flagged,
          `Threshold ${threshold} classifies severity ${severity}`);
        assert.equal(await page.locator(`#flags .flag-row[data-target=p-${severity - 1}]`).count(), flagged ? 1 : 0,
          'The overview uses the same threshold as the manuscript');
        await panel.locator('.reader-paragraph-actions').click();
        await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
        assert.equal(await page.locator('#reader-inspector .reader-passage-flag').count(), flagged ? 1 : 0,
          `Threshold ${threshold} exposes the severity ${severity} explanation on request`);
        if (flagged) {
          const reason = await page.locator('#reader-inspector .reader-passage-flag-reason').textContent();
          assert.equal(reason, await page.locator(`#tense-reason-p-${severity - 1}`).textContent());
          assert.ok(reason.includes(`Level ${severity} · flagged from level ${threshold}`));
        }
        await page.locator('#reader-inspector-close').click();
      }
      await page.locator('#manuscript-analysis-toggle').click();
      const panel = page.locator(`#p-${Number(threshold) - 1}`);
      await page.locator('#style-layer').selectOption('asl');
      assert.equal(await panel.locator('.reader-review-flag').isVisible(), true,
        'The local tense cue remains reachable with an independent metric selected');
      await panel.locator('.reader-paragraph-actions').click();
      await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
      assert.equal(await page.locator('#reader-inspector .reader-passage-flag').isVisible(), true,
        'The passage menu retains the tense explanation with an active metric');
      await page.locator('#reader-inspector-close').click();
      await page.locator('#style-layer').selectOption('');
      assert.equal(await panel.locator('.reader-review-flag').isVisible(), true);
      assert.deepEqual(errors, []);
      await page.close();
    }
    for (const width of [320, 768, 1024, 1440, 2560]) {
      const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://localhost/**', route => route.fulfill({contentType: 'text/html', body: fixtures.journey}));
      await page.goto('http://localhost/');
      await page.locator('#tab-view-analysis').click();
      await page.locator('#manuscript-analysis-toggle').click();
      const inspector = page.locator('#reader-inspector');
      const method = await page.evaluate(() => uiLabel('reading_tense_lexical'));
      assert.equal(await page.locator('#triage-method').textContent(), method);
      for (const [index, priority] of [[0, null], [1, 'context'], [2, 'alternation'], [4, 'boundary'], [5, null], [6, null]]) {
        const panel = page.locator('#p-' + index);
        const flagged = index >= 2;
        if (flagged) {
          await panel.locator('[data-reader-flag]').click();
        } else {
          await panel.locator('.reader-paragraph-actions').click();
          await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
          await inspector.locator('.paragraph-values summary').click();
          assert.equal(await inspector.locator('.reader-passage-flag').count(), 0);
          assert.doesNotMatch(await inspector.locator('.anchor').textContent(), /review/i);
        }
        assert.ok((await inspector.innerText()).includes(method));
        if (priority) {
          const explanation = await page.evaluate(key => uiLabel('reading_tense_priority_' + key), priority);
          assert.ok((await inspector.innerText()).includes(explanation), priority);
          await inspector.locator('.reader-tense-cue').first().waitFor({state: 'visible'});
          if (index === 1) assert.equal(await inspector.locator('.reader-tense-cue').count(), 6,
            'Both sides of the quotation remain inspectable below the review threshold');
        } else if (!flagged) {
          assert.equal(await inspector.locator('.reader-tense-cue').count(), 0);
        }
        if (flagged) {
          await inspector.locator('.reader-tense-counts > summary').click();
          const reason = await inspector.locator('.reader-passage-flag-reason').innerText();
          assert.equal(reason, await page.locator('#tense-reason-p-' + index).textContent());
          if (index === 2) assert.match(reason, /one fewer cue on either side/);
          if (index === 5) {
            assert.match(reason, /Past 3 \(25\.0%\)/);
            assert.match(reason, /one fewer cue for “Past”/);
            assert.match(reason, /Shift from previous paragraph · Yes/i);
          }
          if (index === 4 || index === 6) assert.doesNotMatch(reason, /one fewer cue/);
        }
        assert.ok(await inspector.evaluate(node => node.scrollWidth <= node.clientWidth), 'Inspector fits at ' + width);
        await page.locator('#reader-inspector-close').click();
      }
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
