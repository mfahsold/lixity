// Declared chapter groups change comparison display, never the measured book.
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-analysis-scope-'));
const fixtures = pythonFixture(`
import json
from lixity.api import dashboard
from lixity.language import get_language_profile
from tests.locales import LOCALES
def chapter(n, length, quoted):
    line = ("moss " * length).strip() + "."
    return f"## Chapter {n}\\n\\n" + (line + " ") * (20 - quoted) + ("“" + line + "” ") * quoted
text = "\\n\\n".join(chapter(n, length, quoted)
                   for n, (length, quoted) in enumerate([(8, 12), (9, 11), (10, 10), (11, 9), (70, 0)], 1))
settings = {"register_profiles": {'Letters <img src=x onerror="window.scopeInjected=true">': {}},
            "chapter_registers": {"2": 'Letters <img src=x onerror="window.scopeInjected=true">',
                                   "4": 'Letters <img src=x onerror="window.scopeInjected=true">'},
            "characters": {'Alex <script>': {"pov_in_chapters": [1, 3]},
                           "Robin": {"pov_in_chapters": [3, 5]}, "Mention only": {"aliases": ["moss"]}}}
print(json.dumps({locale: {"html": dashboard(text, language=locale, title="Synthetic chapter groups", project_config=settings),
                         "status": get_language_profile(locale).labels["analysis_scope_status"],
                         "fdr_label": get_language_profile(locale).labels["fdr_flagged"],
                         "fdr_yes": get_language_profile(locale).labels["research_value_yes"],
                         "pair": get_language_profile(locale).labels["style_pattern_dense_narrative"],
                         "exemption": get_language_profile(locale).labels["analysis_scope_exemption"]}
                  for locale in LOCALES}))
`, {root});

(async () => {
  const browser = await launchChromium();
  try {
    for (const [locale, fixture] of Object.entries(fixtures)) {
      for (const width of [1440, 320]) {
        const page = await browser.newPage({viewport: {width, height: width === 320 ? 480 : 1000},
          reducedMotion: width === 320 ? 'reduce' : 'no-preference',
          colorScheme: width === 320 ? 'dark' : 'light', hasTouch: width === 320});
        page.setDefaultTimeout(21000);
        const errors = [], writes = [];
        page.on('pageerror', error => errors.push(error.message));
        page.on('console', message => {if (['error', 'warning'].includes(message.type())) errors.push(message.text());});
        await page.route('http://lixity.test/**', route => {
          if (route.request().method() !== 'GET') writes.push(route.request().method());
          return route.fulfill({contentType: 'text/html', body: fixture.html});
        });
        await page.goto('http://lixity.test/?scope=synthetic');
        assert.match(await page.title(), /^Synthetic chapter groups/);
        await page.locator('#style-tab-heatmap').click();
        assert.equal(await page.locator('#analysis-scope').isVisible(), true);
        const register = page.locator('#analysis-scope-register'), pov = page.locator('#analysis-scope-pov');
        const fdr = page.locator('#heatmap-fdr-only');
        assert.equal(await fdr.isEnabled(), true, 'The initialized filter is interactive');
        const selectedCell = page.locator('#heatmap td.z').filter({has:page.locator('.fdr-marker')}).first();
        assert.ok(await selectedCell.count(), 'The fixture includes an FDR selection');
        assert.ok((await selectedCell.getAttribute('aria-label')).includes(fixture.fdr_label));
        assert.ok((await selectedCell.getAttribute('aria-label')).includes(fixture.fdr_yes));
        const exemptCell = page.locator('#heatmap-ch-2 td.z[aria-label*="z*"]').first();
        assert.ok((await exemptCell.getAttribute('aria-label')).includes(fixture.exemption));
        const rows = page.locator('#heatmap tbody tr[data-chapter-num]');
        const visible = () => rows.evaluateAll(nodes => nodes.filter(node => !node.hidden).map(node => Number(node.dataset.chapterNum)));
        const measured = () => page.evaluate(() => ({
          rows: Array.from(document.querySelectorAll('#heatmap tbody tr')).map(row => ({
            chapter: row.dataset.chapterNum, fdr: row.dataset.fdrCount,
            cells: Array.from(row.cells).map(cell => ({text: cell.textContent, title: cell.title,
              chapter: cell.dataset.chapter, layer: cell.dataset.layer})),
          })),
          bands: document.querySelector('#bands').innerHTML,
          globalCounts: document.querySelector('#heatmap > .heatmap-method > .hint').textContent,
          prose: paragraphContent,
        }));
        const before = await measured();
        assert.ok(before.globalCounts.includes(fixture.fdr_label), 'The method disclosure includes the book-wide FDR count');
        assert.deepEqual(await visible(), [1, 2, 3, 4, 5]);
        assert.equal(await register.locator('option').count(), 3);
        assert.equal(await pov.locator('option').count(), 3, 'Name mentions create no inferred POV group');
        await register.selectOption('r-0');
        assert.deepEqual(await visible(), [2, 4]);
        const patterns = page.locator('#heatmap .style-coupled-patterns');
        assert.equal(await patterns.locator('strong').textContent(), fixture.pair);
        assert.equal(await patterns.locator('a').getAttribute('href'), '#ch-5',
          'Whole-manuscript exploratory links remain independent of comparison table filters');
        assert.ok(await patterns.locator('h3, p, strong, a').evaluateAll(nodes =>
          nodes.every(node => node.scrollWidth <= node.clientWidth)), `${locale}/${width}: pattern labels fit`);
        await pov.selectOption('p-0');
        assert.deepEqual(await visible(), [], 'Independent declarations combine by intersection');
        assert.equal(await page.locator('#heatmap-empty').isVisible(), true);
        const expectedEmpty = fixture.status.replace('{shown}', '0').replace('{total}', '5');
        assert.equal(await page.locator('#analysis-scope-status').textContent(), expectedEmpty);
        await register.selectOption('');
        assert.deepEqual(await visible(), [1, 3]);
        await pov.selectOption('p-1');
        assert.deepEqual(await visible(), [3, 5]);
        await fdr.check();
        assert.deepEqual(await visible(), [5]);
        await register.selectOption('r-0');
        assert.deepEqual(await visible(), []);
        await fdr.uncheck();
        assert.deepEqual(await visible(), [], 'Changing FDR cannot overwrite the group intersection');
        await pov.selectOption('');
        assert.deepEqual(await visible(), [2, 4]);
        await fdr.check();
        assert.deepEqual(await visible(), [], 'Registered chapter exemption remains in effect');
        await page.locator('#analysis-scope-reset').click();
        assert.deepEqual(await visible(), [1, 2, 3, 4, 5]);
        assert.equal(await fdr.isChecked(), false);
        assert.equal(await register.inputValue(), '');
        assert.equal(await pov.inputValue(), '');
        await register.selectOption('unassigned');
        assert.deepEqual(await visible(), [1, 3, 5]);
        await page.evaluate(() => {location.hash = 'heatmap-ch-2';});
        await page.waitForFunction(() => !document.querySelector('#heatmap-ch-2').hidden);
        assert.equal(await register.inputValue(), '', 'A genuine fragment reveals a filtered-out comparison row');
        assert.equal(await page.evaluate(() => location.hash), '#heatmap-ch-2');
        await pov.selectOption('p-0');
        await page.evaluate(() => scrollAndFlash(document.getElementById('heatmap-ch-4'), {behavior: 'auto'}));
        assert.equal(await pov.inputValue(), '', 'Existing programmatic jumps use the same reveal owner');
        assert.deepEqual(await measured(), before, 'Display filters preserve all measured content and book-reference rendering');
        assert.equal(await page.locator('#chapters .chapter[hidden]').count(), 0, 'The continuous manuscript is not filtered');
        assert.equal(await page.evaluate(() => Boolean(window.scopeInjected)), false);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
        assert.deepEqual(errors, []);
        assert.deepEqual(writes, []);
        if (locale === 'de') {
          await page.locator('#analysis-scope').scrollIntoViewIfNeeded();
          await page.screenshot({path: path.join(artifacts, `scope-${width}.png`), animations: 'disabled'});
        }
        await patterns.locator('a').click();
        await page.locator('#ch-5.flash').waitFor();
        assert.deepEqual(errors, []);
        await page.close();
      }
    }
    const nojs = await browser.newPage({javaScriptEnabled: false});
    await nojs.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: fixtures.en.html}));
    await nojs.goto('http://lixity.test/');
    assert.equal(await nojs.locator('#heatmap-fdr-only').isDisabled(), true,
      'A static report cannot claim to filter when scripting is unavailable');
    assert.equal(await nojs.locator('#text-search').isVisible(), false);
    assert.equal(await nojs.locator('#filter-flags').isVisible(), false);
    assert.equal(await nojs.locator('#paragraph-filter-reset').isVisible(), false);
    assert.equal(await nojs.locator('[data-chapter-toggle]').first().isVisible(), false);
    assert.equal(await nojs.locator('#heatmap tbody tr[data-chapter-num]').count(), 5);
    await nojs.close();
    console.log(`Analysis scope: ${Object.keys(fixtures).length} locales × desktop/short mobile, declared groups/FDR/reset/fragment/jump/source/reference checks passed; ${artifacts}`);
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
