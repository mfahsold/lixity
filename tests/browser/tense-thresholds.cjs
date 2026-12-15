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
    'She waits. ' * 9 + 'He waited. ' * 2 + 'He has arrived.',
    'She waits. ' * 3 + 'He waited. ' * 3,
    '## A chapter', '🧭 Café. She waits. She waits. She waits. “He waited. He waited. He waited.',
    '* * *', 'She waits. She waits. She waits.', '* * *', 'He waited. He waited. He waited.',
    '## Next', '🧭 “Then', 'He waited. I waited. She waited.',
))
config, language = resolve_document_config(source, 'en')
measured = analyze_document(source, config, FingerprintThresholds(), include_evidence=True)
assert [p.tense_priority for p in measured.paragraphs[:7]] == [
    'counts', 'context', 'alternation', 'counts', 'boundary', 'counts', 'counts']
contexts = {locale: render_analysis(measured, language, title='Synthetic tense cues', flag_min_severity=2,
                          options=DashboardOptions(controls=True, corpus_config=config, interface_language=locale))
            for locale in ('de', 'en', 'fr', 'es', 'it', 'pt', 'nl')}
print(json.dumps({'thresholds': fixtures, 'contexts': contexts}))
`, {root});

async function checkContext(page, width, locale) {
  const inspector = page.locator('#reader-inspector');
  const evidence = inspector.locator('.reader-tense-evidence');
  const label = key => page.evaluate(key => uiLabel('reading_tense_' + key), key);
  async function open(index, flagged) {
    const panel = page.locator('#p-' + index);
    if (flagged) await panel.locator('[data-reader-flag]').click();
    else {
      await panel.locator('.reader-paragraph-actions').click();
      await page.locator('#manuscript-context-menu [data-reader-action=values]').click();
      assert.equal(await evidence.count(), 0, 'Lexical evidence is deferred until Values opens');
      await inspector.locator('.paragraph-values summary').click();
    }
    await inspector.locator('.reader-tense-counts > summary').click();
    await inspector.locator('.reader-tense-positions').waitFor();
    assert.ok(await inspector.evaluate(node => [...node.querySelectorAll(
      '.reader-tense-group, .reader-tense-positions, .reader-tense-positions th, .reader-tense-jump, .reader-tense-counts'
    )].every(el => el.scrollWidth <= el.clientWidth)), 'Localized evidence fits at ' + width);
    assert.doesNotMatch(await inspector.innerText(), /reading_tense_|\{number\}|\{total\}/);
  }
  const close = () => page.locator('#reader-inspector-close').click();
  async function activate(button, index, text) {
    await button.focus();
    await button.press('Enter');
    await page.waitForFunction(([index, text]) => {
      const range = [...(CSS.highlights.get('lixity-tense-current') || [])][0];
      return range?.toString() === text && document.querySelector('#p-' + index).contains(range.startContainer);
    }, [index, text]);
    assert.ok(await button.evaluate(el => el === document.activeElement));
  }
  await open(1, false);
  assert.deepEqual(await inspector.locator('.reader-tense-positions td').allTextContents(),
    ['3', '0', '0', '3', '0', '0', '3', '3']);
  assert.equal(await inspector.locator('.reader-tense-result').innerText(), await label('outside_none'));
  const identical = evidence.locator('.reader-tense-group').last().locator('button');
  assert.equal((new Set(await identical.evaluateAll(nodes => nodes.map(n => n.getAttribute('aria-label'))))).size, 3);
  await activate(identical.last(), 1, 'was');
  assert.ok(await page.evaluate(() => {
    const range = [...CSS.highlights.get('lixity-tense-current')][0];
    return range.startOffset === range.startContainer.textContent.lastIndexOf('was');
  }), 'The third occurrence is selected exactly');
  await close();
  await open(4, true);
  assert.equal(await inspector.locator('.reader-tense-result').count(), 0, 'A switch is independent of the mixture test');
  await activate(inspector.locator('[data-tense-anchor=previous]'), 3, 'I am home. She is home.');
  await close();
  await open(5, true);
  const perfect = evidence.getByText('has arrived', {exact:true});
  await activate(perfect, 5, 'has arrived');
  const selected = evidence.locator('.reader-tense-selection:not(:empty)');
  assert.ok((await selected.innerText()).includes(await label('present_perfect')));
  assert.ok((await selected.innerText()).includes(await page.evaluate(() => uiFormat('triage_mix_sensitive', {tense:uiLabel('past')}))));
  assert.ok(await selected.evaluate(node => node.scrollWidth <= node.clientWidth));
  await close();
  await open(6, true);
  assert.equal(await inspector.locator('.reader-tense-result').innerText(), await label('outside_all'));
  await close();
  await open(7, false);
  assert.equal(await inspector.locator('.reader-tense-result').innerText(), await label('outside_undetermined'));
  await activate(inspector.locator('[data-tense-anchor=opener]'), 7, '“');
  await close();
  await open(9, true);
  assert.ok((await evidence.innerText()).includes(await label('boundary_scene')));
  assert.equal(await inspector.locator('.reader-tense-jump').count(), 0);
  await close();
  await open(11, false);
  await activate(inspector.locator('[data-tense-anchor=opener]'), 10, '“');
  await close();
  if (locale !== 'en') return;

  // A mapping gap doesn't renumber later cues or change the denominator.
  await page.evaluate(() => {
    const data = paragraphContent['p-5'];
    data[3] = structuredClone(data[3]);
    const past = data[3].tense.past;
    past.status = 'partial';
    past.mapped_count--;
    past.spans.shift();
  });
  await open(5, true);
  assert.equal(await evidence.locator('.reader-tense-group').last().locator('button').count(), 2);
  await activate(perfect, 5, 'has arrived');
  assert.match(await selected.innerText(), /Cue 3 of 3/);
  assert.deepEqual(await inspector.locator('.reader-tense-positions tfoot td').allTextContents(), ['9', '3']);
  await close();

  // Changing the destination after the link appears invalidates the jump.
  await open(4, true);
  await page.locator('#p-3 .ptext-inner > p').evaluate(el => {el.textContent = 'New text.';});
  await inspector.locator('[data-tense-anchor=previous]').click();
  await inspector.getByText(await label('anchor_unavailable'), {exact:true}).waitFor();
  assert.equal(await page.evaluate(() => CSS.highlights.has('lixity-tense-current')), false);
  await close();
  await page.evaluate(() => {
    const data = paragraphContent['p-11'];
    data[3] = structuredClone(data[3]);
    data[3].tense.context.opener.paragraph_sha256 = 'f'.repeat(64);
  });
  await open(11, false);
  assert.equal(await inspector.locator('[data-tense-anchor=opener]').count(), 0);
  assert.ok((await inspector.innerText()).includes(await label('anchor_unavailable')));
  await close();

  // Unsupported or inconsistent optional fields cannot invalidate raw counts.
  for (const kind of ['mismatch', 'version', 'missing', 'unsupported']) {
    await page.evaluate(kind => {
      const data = paragraphContent['p-6'];
      window.originalEvidence ||= data[3];
      data[3] = structuredClone(window.originalEvidence);
      const tense = data[3].tense;
      if (kind === 'mismatch') tense.context.past.inside++;
      if (kind === 'version') tense.context.schema_version = 'unknown';
      if (kind === 'missing') delete tense.context;
      if (kind === 'unsupported') Object.assign(tense.context, {status:'unavailable', reason:'unsupported_criterion'});
    }, kind);
    await page.locator('#p-6 [data-reader-flag]').click();
    await evidence.locator('.reader-tense-cue').first().waitFor();
    assert.equal(await inspector.locator('.reader-tense-positions, .reader-tense-result').count(), 0);
    assert.equal(await evidence.locator('.reader-tense-cue').count(), 6);
    if (kind === 'unsupported') assert.ok((await evidence.innerText()).includes(await label('outside_unavailable')));
    await close();
  }

  // Resolve a request for the old paragraph after a different inspector opens.
  await page.evaluate(() => {
    const previous = LixityAnalysisEvidence.tense;
    LixityAnalysisEvidence.tense = async panel => {
      if (panel.id === 'p-2') await new Promise(resolve => {window.releaseTense = resolve;});
      return previous(panel);
    };
  });
  await page.locator('#p-2 [data-reader-flag]').click();
  await page.waitForFunction(() => Boolean(window.releaseTense));
  await close();
  await open(5, true);
  await page.evaluate(() => window.releaseTense());
  await activate(perfect, 5, 'has arrived');
  assert.equal(await inspector.locator('.reader-tense-positions').count(), 1);
  await page.evaluate(() => {
    document.body.dataset.paragraphEvidenceView = 'different-view';
  });
  assert.equal(await page.evaluate(() => CSS.highlights.has('lixity-tense-current')), false);
  await perfect.press('Enter');
  assert.equal(await page.evaluate(() => CSS.highlights.has('lixity-tense-current')), false);
  await close();
}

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
      await page.route('http://localhost/**', route => route.fulfill({contentType: 'text/html', body: fixtures.contexts.en}));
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
    for (const [locale, width] of [['de', 320], ['en', 390], ['fr', 768], ['es', 1024], ['it', 1440], ['pt', 2560], ['nl', 320]]) {
      const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce', hasTouch: width < 400,
        colorScheme: ['de', 'es', 'pt'].includes(locale) ? 'dark' : 'light'});
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://localhost/**', route => route.fulfill({contentType: 'text/html', body: fixtures.contexts[locale]}));
      await page.goto('http://localhost/');
      await page.locator('#tab-view-analysis').click();
      await page.locator('#manuscript-analysis-toggle').click();
      await checkContext(page, width, locale);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
