const {closeAnalysisSettings, openAnalysisSettings, selectMetric, setAnalysisOption} = require('./support/analysis-controls.cjs');
// Metric and comparison controls preserve canonical prose and source anchors.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-metric-overlays-'));
const generated = pythonFixture(`
import json
from lixity.language import get_language_profile, resolve_language
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document
from lixity.workspace_labels import WORKSPACE_LABELS
from lixity.style_fingerprint import FingerprintThresholds, LAYER_PARAGRAPH_ATTR, PARAGRAPH_LAYER_Z_CUTOFF, layer_stats, z_color
from lixity.ui.dashboard import render_analysis
from lixity.ui.manuscript_reader import PARAGRAPH_COMPARISON_LAYERS
from lixity.ui.render_contracts import DashboardOptions
from dashboard_fixtures import full_dashboard
reading_html = full_dashboard()
full_dashboard.__globals__['SAMPLE'] = '## Measured paragraphs\\n\\n' + '\\n\\n'.join(
    'A synthetic paragraph %d. ' % n + 'The archive holds letters beside the quiet courtyard. ' * 8
    for n in range(7)) + '\\n\\n## Constant chapter\\n\\nOne sentence.\\n\\nTwo words.\\n\\nThree words.'
original = full_dashboard.__globals__['render_dashboard']
fixtures = {}
for locale in ('en','de','fr','es','it','pt','nl'):
    labels = {**get_language_profile(locale).labels, **WORKSPACE_LABELS[locale]}
    def rendered(*args, **kwargs):
        # Controlled display fixtures exercise every metric and unavailable spread.
        for index, paragraph in enumerate(args[1]):
            for field in LAYER_PARAGRAPH_ATTR.values():
                setattr(paragraph, field, [0, 1, 2, 3, 8, 30, 60][index % 7] if paragraph.chapter_num == 1 else 0)
        expected = {key: [f'p-{i}' for i, (_, z) in layer_stats(args[1], key).items() if abs(round(z, 2)) >= PARAGRAPH_LAYER_Z_CUTOFF]
                    for key in PARAGRAPH_COMPARISON_LAYERS}
        fixtures[locale] = {'expected': expected, 'labels': labels}
        return original(*args, **{**kwargs, 'labels': labels, 'language_key': locale})
    full_dashboard.__globals__['render_dashboard'] = rendered
    fixtures[locale]['html'] = full_dashboard()
extra = {}
for kind, values in (('unavailable', [0]), ('zero', [0, 1, 2])):
    def alternate(*args, **kwargs):
        for index, paragraph in enumerate(args[1]):
            for field in LAYER_PARAGRAPH_ATTR.values():
                setattr(paragraph, field, values[index % len(values)])
        html = original(*args, **{**kwargs, 'labels': {**get_language_profile('en').labels, **WORKSPACE_LABELS['en']}, 'language_key': 'en'})
        extra[kind] = {'html': html, 'comparable': len(layer_stats(args[1], 'asl')), 'total': len(args[1])}
        return html
    full_dashboard.__globals__['render_dashboard'] = alternate
    full_dashboard()
# Deliberately large display data exercises wrapping, not statistical plausibility.
def large_value(*args, **kwargs):
    for index, paragraph in enumerate(args[1]):
        paragraph.asl = [0, 1, 2, 3, 8, 30, 6e24][index % 7]
    return original(*args, **{**kwargs, 'labels': {**get_language_profile('en').labels, **WORKSPACE_LABELS['en']}, 'language_key': 'en'})
full_dashboard.__globals__['render_dashboard'] = large_value
large_value_html = full_dashboard()
def paint_values(*args, **kwargs):
    for index, paragraph in enumerate(args[1]):
        paragraph.asl = [0, 50, 51, 52, 53, 54, 100][index % 7]
    return original(*args, **{**kwargs, 'labels': {**get_language_profile('en').labels, **WORKSPACE_LABELS['en']}, 'language_key': 'en'})
full_dashboard.__globals__['render_dashboard'] = paint_values
paint_html = full_dashboard()
sparse_text = '\\n\\n'.join((
    '## Wenige Treffer',
    'Der rote Wagen steht vor der Tür.',
    'Die Laterne flackert am alten Bahnsteig. Regen fällt.',
    'Im Treppenhaus hallen die Schritte über mehrere Stockwerke.',
    'Kalter Wind fegt durch die Fenster. Die hohe Tür fällt zu.',
    'Ich spüre den kalten Wind. Ich bringe den roten Wagen.',
    '## Verteilte Treffer',
    'Der rote Wagen steht vor der Tür.',
    'Ich bringe den roten Wagen.',
    'Ich spüre den Wind und höre den Regen.',
    'Ich bringe den roten Wagen. Ich höre den Regen. Ich spüre den Wind.',
    'Ich bringe den Wagen, höre den Regen, spüre den Wind und merke den Frost.',
))
sparse_config = CorpusConfig(language='de')
sparse_thresholds = FingerprintThresholds()
sparse = analyze_document(sparse_text, sparse_config, sparse_thresholds, include_evidence=True)
assert [row.filter_density for row in sparse.paragraphs[:5]] == [0, 0, 0, 0, 100]
assert set(layer_stats(sparse.paragraphs, 'filter')) == set(range(5, 10))
# A tense finding in the first chapter keeps the whole chapter in scope.
sparse.paragraphs[0].severity = sparse_thresholds.flag_min_severity
counted_matches = [len(sparse.evidence[index]['layers']['filter']['spans'])
                   for index in range(len(sparse.paragraphs))]
sparse_html = render_analysis(sparse, resolve_language(sparse_config), title='Synthetic sparse chapter',
    flag_min_severity=sparse_thresholds.flag_min_severity, options=DashboardOptions(controls=True))
plain = 'Der rote Wagen steht vor der Tür.'
quoted = '„' + plain + '“'
trend = analyze_document('\\n\\n'.join(['## Anfang', plain, plain, plain + ' ' + quoted, quoted, quoted,
    '## Ende', quoted, quoted, quoted, quoted, quoted]), sparse_config, sparse_thresholds, include_evidence=True)
trend_html = render_analysis(trend, resolve_language(sparse_config), title='Synthetic trend',
    flag_min_severity=sparse_thresholds.flag_min_severity, options=DashboardOptions(controls=True))
print(json.dumps({'trend': trend_html, 'locales': fixtures, 'extra': extra, 'large_value_html': large_value_html, 'reading_html': reading_html,
                  'paint_html': paint_html, 'sparse_html': sparse_html, 'counted_matches': counted_matches,
                  'palette': [z_color(z) for z in (-2.5, -1.75, -1, -.5, 0, .5, 1, 1.75, 2.5)]}))
`, {root});
const fixtures = generated.locales;
async function frames(page) {
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}
async function identity(page) {
  return page.locator('#chapters .ptext').evaluateAll(nodes => nodes.map(node => ({
    id: node.id, start: node.dataset.start, end: node.dataset.end,
    hash: node.dataset.paragraphSha256, text: node.querySelector('.ptext-inner > p').textContent,
  })));
}
async function paintedPixels(target, positions) {
  // A tall mobile paragraph scrolls underneath the sticky toolbar. Isolate its
  // paint without changing layout, rather than sampling the toolbar's pixels.
  const image = await target.screenshot({animations: 'disabled', style: '.toolbar { visibility: hidden !important; }'});
  return target.page().evaluate(async ({image, positions}) => {
    const picture = new Image(); picture.src = 'data:image/png;base64,' + image;
    await picture.decode();
    const canvas = document.createElement('canvas'); canvas.width = picture.width; canvas.height = picture.height;
    const context = canvas.getContext('2d'); context.drawImage(picture, 0, 0);
    return positions.map(position => Array.from(context.getImageData(
      Math.min(picture.width - 1, Math.floor(position * picture.width)), Math.floor(picture.height / 2), 1, 1).data));
  }, {image: image.toString('base64'), positions});
}
async function verifyComparisonPaint(browser) {
  for (const width of [1440, 320]) for (const colorScheme of ['light', 'dark']) {
    const page = await browser.newPage({viewport: {width, height: width === 320 ? 480 : 900}, colorScheme, reducedMotion: 'reduce'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    try {
      await page.route('**/*', route => route.fulfill(new URL(route.request().url()).pathname.startsWith('/api/')
        ? {json: {ok: true, locked: true, records: [], candidates: []}} : {contentType: 'text/html', body: generated.paint_html}));
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-analysis').click();
      await page.locator('#manuscript-analysis-toggle').click(); await selectMetric(page, 'asl');
      const target = page.locator('#p-0');
      for (const paragraph of [target, page.locator('#p-6')]) {
        const paint = await paragraph.evaluate(node => {
          const prose = node.querySelector('.ptext-inner > p'), style = getComputedStyle(node);
          return {gradient: style.backgroundImage, opacity: style.opacity, inkOpacity: getComputedStyle(prose).opacity,
            ink: getComputedStyle(prose).color, hue: style.getPropertyValue('--paragraph-layer-color').trim()};
        });
        assert.equal(paint.gradient, 'none', 'Paragraph comparison uses a uniform wash distinct from the statistical scale');
        assert.equal(paint.opacity, '1'); assert.equal(paint.inkOpacity, '1');
        // Hide ink only for a paint sample: the browser must composite the real
        // wash over its actual reader surface, not merely report backgroundColor.
        await paragraph.evaluate(node => node.querySelectorAll(':scope > *').forEach(child => { child.style.visibility = 'hidden'; }));
        // Sample inside the paint area: a fractional CSS left edge produces
        // an antialiased boundary pixel in a locator screenshot.
        const samples = await paintedPixels(paragraph, [.05, .325, .65, .95]);
        await paragraph.evaluate(node => {node.style.background = 'transparent';});
        const [base] = await paintedPixels(paragraph, [.325]);
        await paragraph.evaluate(node => {
          node.style.removeProperty('background');
          node.querySelectorAll(':scope > *').forEach(child => { child.style.removeProperty('visibility'); });
        });
        const hue = paint.hue.match(/\w\w/g).map(value => parseInt(value, 16));
        for (const sample of samples) {
          assert.ok(sample.slice(0, 3).every((channel, i) => Math.abs(channel - samples[0][i]) <= 1),
            'The comparison wash is uniform across the prose');
          const distance = rgb => rgb.slice(0, 3).reduce((sum, channel, i) => sum + (channel - hue[i]) ** 2, 0);
          assert.ok(distance(sample) < distance(base), 'The wash carries the direction color');
          assert.ok(sample.slice(0, 3).every((channel, i) => Math.abs(channel - base[i]) < 32),
            'The comparison tint stays restrained');
        }
        const ink = paint.ink.match(/[\d.]+/g).slice(0, 3).map(Number);
        function luminance(rgb) { return rgb.slice(0, 3).map(n => n / 255).map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4).reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0); }
        for (const sample of samples) {
          const values = [luminance(ink), luminance(sample)].sort((a, b) => a - b);
          assert.ok((values[1] + .05) / (values[0] + .05) >= 4.5, 'Prose retains contrast across the comparison wash');
        }
      }
      await target.scrollIntoViewIfNeeded(); await frames(page);
      await target.locator(':scope > .reader-comparison-value').click();
      const scale = page.locator('#analysis-evidence-card .analysis-evidence-scale');
      await scale.waitFor();
      assert.equal(await scale.evaluate(node => getComputedStyle(node).backgroundImage),
        await page.locator('#heatmap .z-gradient').first().evaluate(node => getComputedStyle(node).backgroundImage),
        'Chapter and paragraph legends share the exact statistical gradient');
      await page.locator('#analysis-evidence-card').evaluate(node => { node.scrollTop = node.scrollHeight; });
      const hideMarker = await page.addStyleTag({content: '.analysis-evidence-scale { border-radius: 0; } .analysis-evidence-scale::before, .analysis-evidence-scale span { visibility: hidden !important; }'});
      const colors = await paintedPixels(scale, [.005, .15, .3, .4, .5, .6, .7, .85, .995]);
      await hideMarker.evaluate(node => node.remove());
      generated.palette.forEach((color, index) => {
        const expected = color.match(/\w\w/g).map(value => parseInt(value, 16));
        assert.ok(expected.every((channel, i) => Math.abs(channel - colors[index][i]) <= 3), JSON.stringify({colorScheme, color, actual: colors[index]}));
      });
      await page.keyboard.press('Escape');
      await page.screenshot({path: path.join(artifacts, `comparison-wash-${width}-${colorScheme}.png`)});
      await setAnalysisOption(page, 'analysis-comparison-enabled', false);
      assert.equal(await target.evaluate(node => getComputedStyle(node).backgroundImage), 'none');
      await setAnalysisOption(page, 'analysis-comparison-enabled', true);
      await page.locator('#reader-focus').click();
      assert.equal(await target.evaluate(node => getComputedStyle(node).backgroundImage), 'none');
      await page.locator('#reader-focus').click();
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await target.evaluate(node => getComputedStyle(node).backgroundImage), 'none');
      await page.locator('#manuscript-analysis-toggle').click();
      await page.locator('#workbench-overview-open').click();
      assert.equal(await target.evaluate(node => getComputedStyle(node).backgroundImage), 'none');
      await page.locator('#workbench-overview-back').click();
      await target.locator('.reader-paragraph-actions').click();
      await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
      const selected = await target.evaluate(node => {
        const probe = document.createElement('span'); probe.style.color = 'var(--accent)'; document.body.appendChild(probe);
        const result = {gutter: getComputedStyle(node, '::before').backgroundColor, accent: getComputedStyle(probe).color,
          comparison: getComputedStyle(node.querySelector('.reader-comparison-value')).borderInlineStartColor};
        probe.remove(); return result;
      });
      assert.equal(selected.gutter, selected.accent, 'Inspection uses the separate blue selection gutter');
      assert.notEqual(selected.comparison, selected.accent, 'The comparison marker retains its statistical direction');
      await page.emulateMedia({forcedColors: 'active'});
      const forced = await target.evaluate(node => ({gradient: getComputedStyle(node).backgroundImage,
        gutter: getComputedStyle(node, '::before').backgroundColor,
        marker: getComputedStyle(node.querySelector('.reader-comparison-value')).borderInlineStartColor}));
      assert.equal(forced.gradient, 'none');
      assert.equal(forced.gutter, forced.marker, 'Forced colors preserve a visible system-color gutter and comparison edge');
      assert.match(await target.locator('.reader-comparison-value').textContent(), /^[↓↑] /);
      assert.deepEqual(errors, []);
    } catch (error) {
      await page.screenshot({path: path.join(artifacts, `comparison-paint-failure-${width}-${colorScheme}.png`)});
      throw error;
    } finally { await page.close(); }
  }
}
async function comparisonRegression(browser, width, name, check, html = fixtures.en.html) {
  const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.route('**/*', route => {
      if (route.request().method() !== 'GET') writes.push(route.request().url());
      const url = new URL(route.request().url());
      if (url.origin !== 'http://localhost') return route.abort();
      return route.fulfill(url.pathname.startsWith('/api/')
        ? {json: {ok: true, locked: true, records: [], candidates: []}}
        : {contentType: 'text/html', body: html});
    });
    await page.goto('http://localhost/');
    await page.locator('#tab-view-analysis').click();
    const original = await identity(page);
    await page.locator('#manuscript-analysis-toggle').click();
    await selectMetric(page, 'asl');
    await check(page);
    assert.deepEqual(await identity(page), original, name + ' preserves canonical prose and anchors');
    assert.deepEqual(errors, []); assert.deepEqual(writes, []);
  } finally {
    await page.screenshot({path: path.join(artifacts, name + '.png')});
    await page.close();
  }
}

async function verifyComparisonRegressions(browser) {
  // Independent cases keep layout, magnification and state failures visible together.
  const checks = await Promise.allSettled([
    ...[1440, 320].map(width => comparisonRegression(browser, width, `comparison-prose-retention-${width}`, async page => {
      if (width === 320) await page.setViewportSize({width, height: 480});
      const target = page.locator('#p-4');
      assert.equal(await target.locator(':scope > .reader-comparison-value').isVisible(), true);
      await target.evaluate(node => {
        const prose = node.querySelector('.ptext-inner > p');
        window.retainedMetricProse = prose;
        window.retainedMetricText = prose.firstChild;
        getSelection().setBaseAndExtent(prose.firstChild, 12, prose.firstChild, 2);
      });
      for (const action of ['focus on', 'focus off', 'analysis off', 'analysis on']) {
        // Each transition starts with this marked passage directly below the
        // current toolbar; Focus can expose an earlier panel after its resize.
        await target.evaluate(node => {
          setPassageScrollMargin(node);
          node.scrollIntoView({block: 'start', behavior: 'instant'});
        });
        await frames(page);
        const before = await page.evaluate(() => {
          const anchor = window.LixityReader.capture();
          const prose = anchor.panel.querySelector('.ptext-inner > p');
          return {panel: anchor.panel.id, top: prose.getBoundingClientRect().top};
        });
        assert.equal(before.panel, 'p-4', action + ' captures the visible marked passage');
        // Dispatch through the real control without a pointer clearing the selection.
        const control = action.startsWith('focus') ? '#reader-focus' : '#manuscript-analysis-toggle';
        await page.locator(control).evaluate(node => node.click());
        await frames(page);
        const after = await page.evaluate(id => {
          const prose = document.querySelector('#' + id + ' .ptext-inner > p');
          const selection = getSelection();
          return {top: prose.getBoundingClientRect().top,
            sameProse: prose === window.retainedMetricProse,
            sameSelection: selection.anchorNode === window.retainedMetricText && selection.focusNode === window.retainedMetricText,
            anchor: selection.anchorOffset, focus: selection.focusOffset};
        }, before.panel);
        assert.ok(Math.abs(after.top - before.top) <= 2, JSON.stringify({width, action, before, after}));
        assert.deepEqual({...after, top: undefined}, {top: undefined, sameProse: true, sameSelection: true, anchor: 12, focus: 2});
      }
      // Existing callers can still explicitly request the panel's original position.
      const manualTop = await target.evaluate(node => node.getBoundingClientRect().top);
      await page.locator('#reader-focus').evaluate(node => node.click());
      await frames(page);
      await target.evaluate((node, top) => window.LixityReader.restore({panel: node, top}), manualTop);
      await frames(page);
      assert.ok(Math.abs((await target.boundingBox()).y - manualTop) <= 2, 'Manual panel/top anchors retain their existing meaning');
    }, generated.reading_html)),
    comparisonRegression(browser, 1100, 'comparison-badge-inspector', async page => {
      await setAnalysisOption(page, 'analysis-evidence-enabled', false);
      await page.locator('#chapters [data-reader-paragraph]').first().click();
      await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
      await page.locator('#reader-inspector').waitFor({state: 'visible'});
      const marker = page.locator('#' + fixtures.en.expected.asl[0] + ' > .reader-comparison-value');
      await marker.scrollIntoViewIfNeeded(); await frames(page);
      // Use a normal pointer click: a visible badge covered by navigation is unusable.
      await marker.click({timeout: 2000});
      await page.locator('#analysis-evidence-card').waitFor({state: 'visible'});
      assert.equal(await page.locator('#analysis-evidence-title').textContent(), fixtures.en.labels.layer_asl);
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), false,
        'Explaining a comparison does not enable counted-text marks');
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#analysis-evidence-card').isVisible(), false);
      assert.equal(await marker.evaluate(node => node === document.activeElement), true,
        'Escape returns focus to the comparison badge');
    }),
    comparisonRegression(browser, 1440, 'comparison-off-chip-semantics', async page => {
      const chip = page.locator('.chip[data-target="' + fixtures.en.expected.asl[0] + '"]');
      const unavailableChip = page.locator('.chip[data-target="p-7"]');
      const metric = await chip.getAttribute('data-tip');
      assert.ok(metric);
      assert.ok((await unavailableChip.getAttribute('aria-label')).includes(fixtures.en.labels.layer_asl),
        'An unscored chip still describes the selected measurement');
      assert.equal(await unavailableChip.evaluate(node => node.classList.contains('has-layer')), false,
        'An unscored chip does not imply a statistical comparison');
      assert.equal(await unavailableChip.evaluate(node => getComputedStyle(node).borderTopStyle), 'solid',
        'One chapter explanation replaces repeated missing-comparison markers');
      await setAnalysisOption(page, 'analysis-comparison-enabled', false);
      await page.locator('#workbench-overview-open').click();
      assert.equal(await page.locator('body').evaluate(node => node.classList.contains('comparison-on')), false);
      const base = await chip.getAttribute('title');
      assert.ok(base && base !== metric && base.includes(fixtures.en.labels.cmd_layer_tense_hint),
        'Comparison-off changes the chip from a reading metric to a tense description');
      assert.ok(!base.includes(fixtures.en.labels.reading_tense_flag),
        'An ordinary measurement does not ask the author to review a flag');
      assert.equal(await chip.getAttribute('aria-label'), base, 'Comparison-off chips describe their displayed tense colors');
      assert.equal(await chip.getAttribute('title'), base);
      assert.equal(await chip.getAttribute('data-tip'), null);
      assert.equal(await unavailableChip.getAttribute('aria-label'), await unavailableChip.getAttribute('title'),
        'Turning comparison off restores the independent tense description');
      await page.locator('#workbench-overview-back').click();
      await setAnalysisOption(page, 'analysis-comparison-enabled', true);
      await page.locator('#workbench-overview-open').click();
      assert.equal(await page.locator('body').evaluate(node => node.classList.contains('comparison-on')), true);
      assert.equal(await chip.getAttribute('aria-label'), metric, 'Re-enabling comparison restores its selected metric description');
      assert.equal(await chip.getAttribute('data-tip'), metric);
      assert.equal(await chip.getAttribute('title'), null);
    }),
    ...[1440, 1100].flatMap(width => [
      {name: 'enlarged', target: fixtures.en.expected.asl[0], html: fixtures.en.html},
      {name: 'large-value', target: 'p-6', html: generated.large_value_html},
    ].map(value => comparisonRegression(browser, width, `comparison-badge-${value.name}-${width}`, async page => {
      await setAnalysisOption(page, 'analysis-evidence-enabled', false);
      const marker = page.locator('#' + value.target + ' > .reader-comparison-value');
      if (value.name === 'large-value') assert.ok((await marker.textContent()).length > 30, 'The fixture has a long formatted value to wrap');
      for (const scale of [200, 100]) {
        await page.evaluate(value => { document.documentElement.style.fontSize = value + '%'; }, scale);
        for (const inspector of [false, true]) {
          if (inspector) {
            await page.locator('#chapters [data-reader-paragraph]').first().click();
            await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
            await page.locator('#reader-inspector').waitFor({state: 'visible'});
          }
          await marker.scrollIntoViewIfNeeded(); await frames(page);
          await marker.click({timeout: 2000});
          await page.locator('#analysis-evidence-card').waitFor({state: 'visible'});
          await page.keyboard.press('Escape');
          assert.equal(await marker.evaluate(node => node === document.activeElement), true);
          const bounds = await marker.evaluate(node => {
            const box = node.getBoundingClientRect(), panel = node.parentNode.getBoundingClientRect();
            return {inside: box.left >= panel.left - .5 && box.right <= panel.right + .5,
              textFits: node.scrollWidth <= node.clientWidth, height: box.height,
              coarse: matchMedia('(pointer: coarse)').matches};
          });
          assert.ok(bounds.inside && bounds.textFits && bounds.height >= (bounds.coarse ? 44 : 24),
            JSON.stringify({width, scale, inspector, bounds}));
          if (value.name === 'large-value' && width === 1100 && scale === 200 && inspector) {
            assert.ok(bounds.height > 44, 'The long value wraps within the enlarged split pane');
          }
          assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), false);
          await page.screenshot({path: path.join(artifacts, `comparison-${value.name}-${width}-${scale}-${inspector ? 'inspector' : 'plain'}.png`)});
          if (inspector) await page.locator('#reader-inspector-close').click();
        }
      }
    }, value.html))),
    comparisonRegression(browser, 1440, 'comparison-focus-chapter-reading', async page => {
      assert.equal(await page.locator('#chapters .strip').first().isVisible(), true);
      assert.equal(await page.locator('#chapters .chapter-head .meta').first().isVisible(), true);
      await page.locator('#reader-focus').click();
      assert.equal(await page.locator('#chapters .strip:visible').count(), 0, 'Focus hides paragraph-comparison strips');
      assert.equal(await page.locator('#chapters .chapter-head .meta:visible').count(), 0, 'Focus hides chapter measurements');
      await page.locator('#reader-focus').click();
      assert.equal(await page.locator('#chapters .strip').first().isVisible(), true);
      assert.equal(await page.locator('#chapters .chapter-head .meta').first().isVisible(), true);
    }),
    ...[1440, 320].map(width => comparisonRegression(browser, width, `reader-trend-${width}`, async page => {
      await selectMetric(page, 'dialogue');
      const menu = page.locator('#reader-trend');
      assert.equal(await menu.locator('select option').count(), 21);
      assert.equal(await page.locator('#ch-1 .trend-point').count(), 5);
      assert.deepEqual(await page.locator('#ch-1 .trend-badge').allTextContents(),
        ['0 % · 0 / 7 Wörter', '0 % · 0 / 7 Wörter', '50 % · 7 / 14 Wörter',
          '100 % · 7 / 7 Wörter', '100 % · 7 / 7 Wörter']);
      assert.match(await page.locator('#ch-1 .trend-section').innerText(), /50 % · 21 \/ 42/);
      assert.match(await page.locator('#ch-2 .trend-section').innerText(), /100 % · 35 \/ 35/);
      await menu.locator('summary').click();
      assert.match(await menu.locator('.trend-total').innerText(), /56 \/ 77/);
      await menu.locator('input[type=checkbox]').uncheck();
      assert.equal(await page.locator('.trend-badge').count(), 0);
      assert.equal(await page.locator('.trend-point').count(), 10);
      await menu.locator('input[type=checkbox]').check();
      await menu.locator('select').selectOption('custom');
      await menu.locator('input[type=text]').fill('Wagen, Tür');
      await page.waitForFunction(() => document.querySelector('.trend-total').textContent.endsWith('22'));
      await menu.locator('.trend-link').last().click();
      assert.equal(await page.evaluate(() => document.activeElement.id), 'p-5');
      const points = page.locator('#ch-2 .trend-point');
      await points.first().press('ArrowRight');
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(() => document.activeElement.id), 'p-6');
      await page.locator('#reader-inspect-current').click();
      assert.equal(await page.locator('.reader-inspector-target').getAttribute('id'), 'p-6');
      await page.locator('#reader-inspector-close').click();
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await page.locator('.trend-badge:visible').count(), 0);
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await menu.locator('select').inputValue(), 'custom');
      assert.equal(await page.locator('.trend-badge:visible').count(), 10);
      await menu.locator('summary').click();
      await menu.locator('select').selectOption('');
      assert.equal(await page.locator('.trend-badge').count(), 0);
    }, generated.trend)),
    ...[1440, 320].map(width => comparisonRegression(browser, width, `comparison-sparse-chapter-${width}`, async page => {
      if (width === 320) await page.setViewportSize({width, height: 480});
      await page.emulateMedia({colorScheme: 'dark'});
      await selectMetric(page, 'filter');
      const chapter = page.locator('#ch-1');
      const status = chapter.locator('.chapter-comparison-status');
      const labels = fixtures.de.labels;
      const question = page.locator('#reader-analysis-question');
      await openAnalysisSettings(page);
      for (const [control, help] of [
        ['analysis-evidence-enabled', 'reading_help_counted'],
        ['analysis-comparison-enabled', 'reading_help_comparison'],
        ['filter-flags', 'reading_help_tense_filter'],
      ]) {
        const option = page.locator('.reader-analysis-option').filter({has: page.locator('#' + control)});
        const description = option.locator('#' + await option.locator('#' + control).getAttribute('aria-describedby'));
        assert.equal(await description.isVisible(), true);
        assert.equal(await description.textContent(), labels[help]);
      }
      assert.equal(await question.isVisible(), true);
      assert.equal(await question.textContent(), labels.evidence_review_filter);
      await closeAnalysisSettings(page);
      await status.waitFor({state: 'visible'});
      assert.equal(await page.locator('.chapter-comparison-status:visible').count(), 2);
      assert.ok((await status.textContent()).includes(labels.paragraph_comparison_zero_spread));
      const caution = page.locator('#ch-2 .chapter-comparison-status');
      assert.equal(await caution.locator('p').textContent(), labels.paragraph_comparison_near_zero_majority);
      assert.equal(await caution.evaluate(node => node.scrollWidth <= node.clientWidth), true);
      assert.equal(await chapter.locator('.chip.has-layer').count(), 0);
      assert.equal(await page.locator('#ch-2 .chip.has-layer').count(), 5);
      assert.match(await chapter.locator('.chip[data-target="p-0"]').getAttribute('data-tip'), /\b0,0\b/);
      const chip = chapter.locator('.chip[data-target="p-4"]');
      assert.match(await chip.getAttribute('data-tip'), /\b100,0\b/);
      assert.ok(!(await chip.getAttribute('data-tip')).includes(labels.comparison_missing_mark));
      await chip.scrollIntoViewIfNeeded(); await frames(page);
      await chip.press('Enter');
      const paragraph = page.locator('#p-4');
      await paragraph.locator('.reader-paragraph-actions').click();
      await page.locator('#manuscript-context-menu [data-reader-action="values"]').click();
      await page.locator('#reader-inspector-body [data-reader-action="evidence"]').click();
      const card = page.locator('#analysis-evidence-card');
      await card.waitFor({state: 'visible'});
      assert.equal(await card.locator('.analysis-evidence-number').textContent(), '1');
      assert.match(await card.locator('.analysis-evidence-paragraph').textContent(), /\b100,0\b/);
      const reason = card.locator('.analysis-evidence-unavailable');
      assert.equal(await reason.isVisible(), true);
      assert.ok((await reason.textContent()).includes(labels.paragraph_comparison_zero_spread));
      assert.equal(await card.locator('.analysis-evidence-scale').count(), 0);
      await reason.scrollIntoViewIfNeeded();
      assert.equal(await reason.evaluate(node => {
        const box = node.getBoundingClientRect(), card = node.closest('[role="dialog"]').getBoundingClientRect();
        return box.top >= Math.max(0, card.top) && box.bottom <= Math.min(innerHeight, card.bottom) + 1;
      }), true, 'The reason is readable inside the card at both viewport sizes');
      await card.screenshot({path: path.join(artifacts, `comparison-sparse-card-${width}.png`)});
      await page.keyboard.press('Escape');
      await selectMetric(page, 'asl');
      assert.equal(await status.isVisible(), false);
      assert.equal(await caution.isVisible(), false, 'The warning belongs only to the affected measure');
      assert.equal(await chapter.locator('.chip.has-layer').count(), 5);
      await openAnalysisSettings(page);
      assert.equal(await question.isVisible(), true);
      assert.equal(await question.textContent(), labels.evidence_review_asl);
      await closeAnalysisSettings(page);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    }, generated.sparse_html)),
    ...[1440, 320].map(width => comparisonRegression(browser, width, `counted-results-${width}`, async page => {
      if (width === 320) await page.setViewportSize({width, height: 480});
      await selectMetric(page, 'filter');
      const counted = page.locator('#analysis-evidence-enabled');
      const allResults = page.locator('#reader-counted-results');
      const noResults = page.locator('#reader-counted-empty');
      const chapterResults = page.locator('#ch-1 button[data-chapter-counted-results]');
      const card = page.locator('#analysis-evidence-card');
      const bar = page.locator('#craft-jump-bar');
      const next = bar.getByRole('button', {name: fixtures.de.labels.evidence_next, exact: true});
      const close = bar.getByRole('button', {name: fixtures.de.labels.evidence_close, exact: true});
      const countMatches = counts => counts.reduce((sum, count) => sum + count, 0);
      const total = countMatches(generated.counted_matches);
      const chapterTotal = countMatches(generated.counted_matches.slice(0, 5));
      async function assertCount(button, count) {
        await button.waitFor({state: 'visible'});
        assert.match(await button.textContent(), new RegExp(`\\b${count}\\b`));
        assert.equal(await button.isDisabled(), count === 0);
      }
      async function assertJump(index, size, quote) {
        await bar.waitFor({state: 'visible'});
        assert.match(await bar.getByRole('status').textContent(), new RegExp(`\\b${index}\\s*/\\s*${size}\\b`));
        await card.locator('blockquote').filter({hasText: quote}).waitFor({state: 'visible'});
        assert.equal(await card.locator('blockquote').textContent(), quote);
        assert.equal(await counted.isChecked(), false, 'opening a counted result keeps the underline preference');
        assert.equal(await page.evaluate(() => Boolean(window.CSS?.highlights?.get('lixity-analysis-evidence')?.size)), false);
      }

      assert.equal(await counted.isChecked(), false);
      await assertCount(allResults, total);
      await assertCount(chapterResults, chapterTotal);
      await assertCount(page.locator('#ch-2 button[data-chapter-counted-results]'), total - chapterTotal);
      await chapterResults.scrollIntoViewIfNeeded(); await frames(page);
      await chapterResults.press('Enter');
      await assertJump(1, chapterTotal, 'spüre');
      await close.press('Enter');
      await bar.waitFor({state: 'hidden'});
      await card.waitFor({state: 'hidden'});
      assert.equal(await chapterResults.evaluate(node => node === document.activeElement), true);

      await allResults.press('Enter');
      await assertJump(1, total, 'spüre');
      await card.getByRole('button', {name: fixtures.de.labels.evidence_next, exact: true}).press('Enter');
      await assertJump(2, total, 'spüre');
      // The first two results share the same spelling. Wait for the new chapter's evidence.
      await card.getByText(fixtures.de.labels.paragraph_comparison_near_zero_majority).waitFor({state: 'visible'});
      assert.equal(await card.locator('.analysis-evidence-scale').isVisible(), true,
        'A comparison near the zero majority still has its calculated scale');
      await next.press('Enter');
      await assertJump(3, total, 'höre');
      await close.press('Enter');
      await bar.waitFor({state: 'hidden'});
      await card.waitFor({state: 'hidden'});
      assert.equal(await allResults.evaluate(node => node === document.activeElement), true);

      await setAnalysisOption(page, 'filter-flags', true);
      await assertCount(allResults, chapterTotal);
      assert.equal(await page.locator('#ch-2').isVisible(), false);
      const search = page.locator('#text-search');
      await search.fill('den Frost'); await search.press('Enter');
      await assertCount(allResults, generated.counted_matches[9]);
      assert.equal(await page.locator('#ch-2').isVisible(), true, 'live search temporarily takes precedence over the tense filter');
      await search.fill('Kalter Wind fegt'); await search.press('Enter');
      await noResults.waitFor({state: 'visible'});
      assert.ok(await allResults.isHidden());
      assert.equal(await noResults.textContent(), fixtures.de.labels.reader_evidence_results_filtered);
      assert.equal(await chapterResults.isVisible(), false);
      await search.press('Escape');
      await assertCount(allResults, chapterTotal);
      assert.ok(await noResults.isHidden());
      assert.equal(await page.locator('#ch-2').isVisible(), false);
      assert.equal(await counted.isChecked(), false);
      if (width === 320) {
        await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
        await allResults.scrollIntoViewIfNeeded();
        const fits = await allResults.evaluate(node => {
          const button = node.getBoundingClientRect();
          const toolbar = node.closest('.manuscript-reader-controls').getBoundingClientRect();
          // Scroll positions round to whole pixels while control bounds retain fractions.
          const top = Math.max(0, toolbar.top), bottom = Math.min(innerHeight, toolbar.bottom);
          return node.scrollWidth <= node.clientWidth && Math.round(button.top) >= Math.round(top) &&
            Math.round(button.bottom) <= Math.round(bottom);
        });
        assert.equal(fits, true, 'The counted results button fits the toolbar viewport at 200% text');
        await allResults.click();
        await assertJump(1, chapterTotal, 'spüre');
        await close.press('Enter');
        await card.waitFor({state: 'hidden'});
        await page.evaluate(() => { document.documentElement.style.fontSize = ''; });
      } else {
        for (const desktopWidth of [1024, 1100, 1280]) {
          await page.setViewportSize({width: desktopWidth, height: 900});
          await frames(page);
          const layout = await page.locator('#reader-analysis-settings').evaluate(row => {
            const controls = Array.from(row.children).filter(node => node.getClientRects().length);
            const bounds = controls.map(node => node.getBoundingClientRect());
            return {oneRow: Math.max(...bounds.map(box => box.top)) < Math.min(...bounds.map(box => box.bottom)),
              fits: controls.every(node => node.scrollWidth <= node.clientWidth)};
          });
          assert.deepEqual(layout, {oneRow: true, fits: true}, `Analysis controls fit one row at ${desktopWidth}`);
        }
        await page.setViewportSize({width, height: 900});
      }
      await selectMetric(page, 'dialogue');
      await noResults.waitFor({state: 'visible'});
      assert.ok(await allResults.isHidden());
      assert.equal(await noResults.textContent(), fixtures.de.labels.reader_evidence_results_empty);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    }, generated.sparse_html)),
  ]);
  const failed = checks.filter(check => check.status === 'rejected').map(check => check.reason);
  if (failed.length) throw new AggregateError(failed, 'Paragraph comparison regressions failed');
}
(async () => {
  const browser = await launchChromium();
  try {
    await verifyComparisonPaint(browser);
    if (process.env.LIXITY_PAINT_ONLY) { console.log('Comparison paint: composited gradients, prose contrast, exact statistical palette and independent states passed. ' + artifacts); return; }
    await verifyComparisonRegressions(browser);
    const cases = Object.keys(fixtures).flatMap(locale => [1440, 320].map(width => ({locale, width, height: width === 320 ? 480 : 900, colorScheme: 'light', reducedMotion: 'reduce'})));
    for (const colorScheme of ['light', 'dark']) for (const reducedMotion of ['no-preference', 'reduce']) {
      cases.push({locale: 'en', width: 1440, height: 900, colorScheme, reducedMotion});
    }
    for (const options of cases) {
      const {locale, ...viewportOptions} = options, fixture = fixtures[locale];
      const {width, height, colorScheme, reducedMotion} = viewportOptions;
      const page = await browser.newPage({viewport: {width, height}, colorScheme, reducedMotion, hasTouch: width === 320});
      const errors = [], writes = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('**/*', route => {
        if (route.request().method() !== 'GET') writes.push(route.request().url());
        const url = new URL(route.request().url());
        if (url.origin !== 'http://lixity.test') return route.abort();
        if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true, locked: true, records: [], candidates: []}});
        return route.fulfill({contentType: 'text/html', body: fixture.html});
      });
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-analysis').click();
      const original = await identity(page);
      await page.evaluate(() => { window.originalMetricProse = document.querySelector('#chapters .ptext-inner > p'); });
      assert.equal(await page.locator('#style-layer').isVisible(), false, 'Reading starts unpainted');
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await page.locator('#analysis-comparison-enabled').isVisible(), false, 'Paragraph comparison settings start collapsed');
      assert.equal(await page.locator('#analysis-evidence-enabled').isVisible(), false, 'Counted marks settings start collapsed');
      assert.equal(await page.locator('#style-layer').isVisible(), true, 'The active metric is a direct control');
      assert.equal(await page.locator('#style-layer option:checked').textContent(), fixture.labels.layer_asl);
      await openAnalysisSettings(page);
      assert.equal(await page.locator('#style-layer').isVisible(), true, 'the selector needs no settings disclosure');
      assert.equal(await page.locator('#analysis-comparison-enabled').isVisible(), true);
      assert.equal(await page.locator('#analysis-evidence-enabled').isVisible(), true);
      await setAnalysisOption(page, 'analysis-evidence-enabled', true);
      for (const key of Object.keys(fixture.expected)) {
        await selectMetric(page, key);
        await frames(page);
        assert.deepEqual(await page.locator('#chapters .metric-notable').evaluateAll(nodes => nodes.map(node => node.id)), fixture.expected[key]);
        assert.ok((await page.locator('#layer-legend-count').textContent()).includes(String(fixture.expected[key].length)));
        assert.equal(await page.locator('#chapters .metric-notable [data-layer-symbol]').count(), fixture.expected[key].length);
        const painted = page.locator('#' + fixture.expected[key][0]);
        await painted.evaluate(node => Promise.all(node.getAnimations().map(animation => animation.finished.catch(() => {}))));
        const style = await painted.evaluate(node => {
          const prose = node.querySelector('.ptext-inner > p'), css = getComputedStyle(node), ink = getComputedStyle(prose);
          const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
          const ctx = canvas.getContext('2d');
          ctx.fillStyle = getComputedStyle(document.body).backgroundColor; ctx.fillRect(0, 0, 1, 1);
          ctx.fillStyle = css.backgroundColor; ctx.fillRect(0, 0, 1, 1);
          const background = [...ctx.getImageData(0, 0, 1, 1).data];
          ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = ink.color; ctx.fillRect(0, 0, 1, 1);
          const foreground = [...ctx.getImageData(0, 0, 1, 1).data];
          function lum(rgb) { return rgb.slice(0, 3).map(n => n / 255).map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4).reduce((sum, n, i) => sum + n * [.2126, .7152, .0722][i], 0); }
          const a = lum(background), b = lum(foreground);
          return {background: ink.backgroundColor, opacity: ink.opacity, contrast: (Math.max(a, b) + .05) / (Math.min(a, b) + .05)};
        });
        assert.equal(style.background, 'rgba(0, 0, 0, 0)', 'Paragraph comparison leaves the prose background clear');
        assert.equal(await painted.locator(':scope > .reader-comparison-value').isVisible(), true);
        assert.match(await painted.locator(':scope > .reader-comparison-value').textContent(), /^[↓↑] /);
        assert.equal(style.opacity, '1');
        assert.ok(style.contrast >= 4.5, JSON.stringify({options, key, style}));
      }
      const retainedSelection = await page.evaluate(() => {
        const prose = window.originalMetricProse, text = prose.firstChild;
        const selection = getSelection(); selection.setBaseAndExtent(text, 12, text, 2);
        const control = document.getElementById('style-layer');
        control.value = 'asl'; control.dispatchEvent(new Event('change', {bubbles: true}));
        const intact = {same: selection.anchorNode === text && selection.focusNode === text, anchor: selection.anchorOffset, focus: selection.focusOffset};
        control.value = 'passive'; control.dispatchEvent(new Event('change', {bubbles: true}));
        return intact;
      });
      assert.deepEqual(retainedSelection, {same: true, anchor: 12, focus: 2});
      const expected = fixture.expected.passive;
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), false, 'Counted text remains off for a newly selected metric');
      assert.equal(await page.locator('#layer-evidence-legend').isVisible(), false);
      await setAnalysisOption(page, 'analysis-evidence-enabled', true);
      await selectMetric(page, 'asl');
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), true, 'Sentence length retains its earlier choice');
      await setAnalysisOption(page, 'analysis-evidence-enabled', false);
      await selectMetric(page, 'passive');
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), true, 'Changing sentence length does not change passive');
      await selectMetric(page, 'asl');
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), false, 'The new sentence-length choice is remembered');
      await selectMetric(page, 'passive');
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), true, 'Passive retains its separate choice');
      await setAnalysisOption(page, 'analysis-comparison-enabled', false);
      assert.equal(await page.locator('.reader-comparison-value:visible').count(), 0);
      assert.equal(await page.locator('#layer-comparison-legend').isVisible(), false);
      assert.equal(await page.locator('#layer-evidence-legend').isVisible(), true);
      assert.equal(await page.locator('#layer-next').isEnabled(), false);
      await setAnalysisOption(page, 'analysis-comparison-enabled', true);
      await setAnalysisOption(page, 'analysis-evidence-enabled', false);
      assert.equal(await page.locator('#layer-comparison-legend').isVisible(), true);
      assert.equal(await page.locator('#layer-evidence-legend').isVisible(), false);
      await setAnalysisOption(page, 'analysis-evidence-enabled', true);
      await page.locator('#reader-focus').click();
      assert.equal(await page.locator('#layer-legend').isVisible(), false, 'Focus hides both analysis legends');
      assert.equal(await page.locator('.reader-comparison-value:visible').count(), 0, 'Focus hides comparison markers');
      assert.equal(await page.locator('#chapters .strip:visible').count(), 0, 'Focus hides paragraph-comparison strips');
      assert.equal(await page.locator('#chapters .chapter-head .meta:visible').count(), 0, 'Focus hides chapter measurements');
      await page.locator('#reader-focus').click();
      assert.equal(await page.locator('#chapters .strip').first().isVisible(), true);
      assert.equal(await page.locator('#chapters .chapter-head .meta').first().isVisible(), true);
      assert.equal(await page.locator('#analysis-comparison-enabled').isChecked(), true);
      assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), true);
      assert.equal(await page.locator('.reader-comparison-value:visible').count(), expected.length);
      if (locale === 'en' || locale === 'de') await page.locator('#chapters').screenshot({path: path.join(artifacts, `painted-${locale}-${width}-${colorScheme}-${reducedMotion}.png`)});
      await page.locator('#layer-next').click();
      await frames(page);
      assert.equal(await page.locator('#' + expected[0]).isVisible(), true);
      await page.locator('#' + expected[0] + ' [data-reader-paragraph]').click();
      assert.ok((await page.locator('#manuscript-context-menu').textContent()).includes(fixture.labels.reading_explore_passage));
      await page.keyboard.press('Escape');
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await page.locator('#layer-legend').isVisible(), false);
      assert.equal(await page.locator('#style-layer').isVisible(), false);
      assert.equal(await page.locator('[data-layer-symbol]').count(), 0);
      assert.equal(await page.locator('#' + expected[0] + ' [data-reader-paragraph]').getAttribute('aria-label'), fixture.labels.reading_actions);
      assert.equal(await page.locator('#' + expected[0] + ' [data-reader-paragraph]').getAttribute('data-help'), fixture.labels.reading_help_actions);
      assert.equal(await page.locator('#' + expected[0]).evaluate(node => getComputedStyle(node).backgroundColor), 'rgba(0, 0, 0, 0)');
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await page.locator('#style-layer').inputValue(), 'passive');
      await page.locator('#manuscript-analysis-toggle').click();
      assert.equal(await page.locator('#style-layer').isVisible(), false);
      // Analysis Off preserves the metric and suppresses its paint.
      const retained = page.locator('#chapters .metric-notable');
      assert.deepEqual(await retained.evaluateAll(nodes => nodes.map(node => node.id)), fixture.expected.passive);
      assert.ok(await retained.evaluateAll(nodes => nodes.every(node =>
        getComputedStyle(node).backgroundColor === 'rgba(0, 0, 0, 0)')));
      assert.equal(await page.locator('[data-layer-symbol]').count(), 0);
      assert.equal(await page.locator('#layer-legend').isVisible(), false);
      assert.deepEqual(await identity(page), original);
      assert.equal(await page.evaluate(() => window.originalMetricProse === document.querySelector('#chapters .ptext-inner > p')), true);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      assert.deepEqual(errors, []); assert.deepEqual(writes, []);
      if (locale === 'en' && width === 1440) {
        await page.locator('#manuscript-analysis-toggle').click();
        await selectMetric(page, 'passive');
        await setAnalysisOption(page, 'analysis-comparison-enabled', false);
        await setAnalysisOption(page, 'analysis-evidence-enabled', false);
        await page.reload();
        await page.locator('#manuscript-analysis-toggle').click();
        assert.equal(await page.locator('#style-layer').inputValue(), 'passive');
        assert.deepEqual(await page.locator('#chapters .metric-notable').evaluateAll(nodes => nodes.map(node => node.id)), fixture.expected.passive, 'restored metric reapplies the same shared paragraph comparison');
        assert.equal(await page.locator('#layer-legend').isVisible(), false);
        assert.equal(await page.locator('#style-layer option:checked').textContent(), fixture.labels.layer_passive);
        assert.equal(await page.locator('#analysis-comparison-enabled').isChecked(), false);
        assert.equal(await page.locator('#analysis-evidence-enabled').isChecked(), false);
        await setAnalysisOption(page, 'analysis-comparison-enabled', true);
        await openAnalysisSettings(page);
        assert.equal(await page.locator('#layer-comparison-legend').isVisible(), true);
      }
      if (locale === 'en' || locale === 'de') await page.screenshot({path: path.join(artifacts, `${locale}-${width}-${colorScheme}-${reducedMotion}.png`)});
      await page.close();
    }
    for (const [kind, fixture] of Object.entries(generated.extra)) {
      const page = await browser.newPage({viewport: {width: 320, height: 480}, reducedMotion: 'reduce'});
      await page.route('**/*', route => route.fulfill(new URL(route.request().url()).pathname.startsWith('/api/')
        ? {json: {ok: true, locked: true, records: [], candidates: []}}
        : {contentType: 'text/html', body: fixture.html}));
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-analysis').click();
      await page.locator('#manuscript-analysis-toggle').click();
      await selectMetric(page, 'asl');
      assert.equal(await page.locator('#layer-next').isDisabled(), true);
      assert.equal(await page.locator('.metric-notable').count(), 0);
      assert.equal(await page.locator('#layer-only').isDisabled(), kind === 'unavailable');
      assert.equal(await page.locator('#layer-legend-count').textContent(), kind === 'unavailable'
        ? fixtures.en.labels.layer_unavailable
        : fixtures.en.labels.layer_coverage.replace('{notable}', '0').replace('{comparable}', String(fixture.comparable)).replace('{total}', String(fixture.total)));
      await page.close();
    }
    console.log('Metric overlays: seven locales, desktop/short touch mobile, themes/motion, all seven metrics, exact prose/anchors, 200% text and large-value clicks, sparse chapter measurements, Focus, coverage, clear and Analysis states passed. ' + artifacts);
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
