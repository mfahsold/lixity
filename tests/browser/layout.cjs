const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const assert = require('node:assert/strict');

const root = path.resolve(__dirname, '../..');
const fixture = spawnSync(process.env.PYTHON_BIN || path.join(root, '.venv/bin/python'), ['-c', `
from dashboard_fixtures import full_dashboard as render
render.__globals__['SAMPLE'] += '\\n\\n## Dialog\\n\\n»Ich gehe zum Haus und sehe den Regen«, sagte sie.\\n' + '\\n\\nIch gehe zum Haus.\\n' * 100
print(render())
`],
  {cwd: root, env: {...process.env, PYTHONPATH: [path.join(root, 'src'), path.join(root, 'tests')].join(path.delimiter)}, encoding: 'utf8', maxBuffer: 8*1024*1024});
assert.equal(fixture.status, 0, fixture.error ? fixture.error.message : fixture.stderr);

(async () => {
  const browser = await launchChromium();
  try {
    const errors = [];
    for (const width of [1920, 1440, 768, 390, 320]) {
      // A reused page can lose its emulated coarse pointer after resizing and navigating.
      const page = await browser.newPage({hasTouch: true, viewport: {width, height: width === 390 ? 844 : 900}});
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://lixity.test/**', route => route.fulfill(route.request().url().includes('/api/')
        ? {json: {ok: true, locked: true, records: []}} : {contentType: 'text/html', body: fixture.stdout}));
      await page.goto('http://lixity.test/');
      assert.ok(await page.evaluate(() => matchMedia('(pointer: coarse)').matches && navigator.maxTouchPoints > 0),
        `Layout fixture has touch emulation at ${width}px`);
      if (width === 390) {
        const firstLine = await page.locator('#chapters .ptext-inner > p').first().boundingBox();
        assert.ok(firstLine && firstLine.y <= 844 * .6,
          `Compact reading leaves at least 40% of the viewport for prose: ${firstLine?.y}`);
      }
      if (width === 320 || width === 1440) {
        const navigation = await page.evaluate(() => {
          const components = window.LixityComponents;
          const bar = components.ensureJumpBar('layout-jump-bar', 'layout-jump-proof', document.getElementById('chapters'));
          components.renderJumpBar(bar, {visible:true, label:'One verified passage'});
          const next = bar.querySelectorAll('button')[1];
          next.focus();
          components.renderJumpBar(bar, {visible:true, label:'Another verified passage'});
          const result = {
            mountedInToolbar: Boolean(bar.closest('.toolbar')),
            retainedFocus: document.activeElement === next,
            status: bar.querySelector('[role=status]').textContent,
            insets: [getComputedStyle(bar).paddingInlineStart, getComputedStyle(bar).paddingInlineEnd],
            touchWidth: next.getBoundingClientRect().width,
            touchHeight: next.getBoundingClientRect().height,
            fits: bar.scrollWidth <= bar.clientWidth + 1,
          };
          bar.remove();
          return result;
        });
        assert.equal(navigation.mountedInToolbar, true);
        assert.equal(navigation.retainedFocus, true);
        assert.equal(navigation.status, 'Another verified passage');
        assert.equal(navigation.insets[0], navigation.insets[1]);
        assert.ok(parseFloat(navigation.insets[0]) >= 8);
        assert.ok(navigation.touchWidth >= 44 && navigation.touchHeight >= 44,
          `Passage navigation remains touchable at ${width}px: ${navigation.touchWidth} × ${navigation.touchHeight}`);
        assert.equal(navigation.fits, true);
      }
      if (width >= 1440) {
        const toolbar = await page.locator('#manuscript-reader-controls').boundingBox();
        await page.locator('#reader-focus').click();
        const chapter = await page.locator('#reader-chapter').boundingBox();
        assert.ok(chapter.width <= 240, `Chapter selector does not stretch across focus toolbar: ${chapter.width}px`);
        await page.locator('#reader-focus').click();
        assert.ok(toolbar.height <= 64, `Wide desktop reading toolbar stays one compact row: ${toolbar.height}px`);
      }
      const support = page.locator('#workspace-navigation-content').getByRole('link', {name: 'Support Lixity'});
      assert.ok(await support.isVisible(), `Project support belongs in the visible workspace at ${width}px`);
      assert.ok(await support.evaluate((link, wide) => link.scrollWidth <= link.clientWidth + 1
        && (!wide || link.getBoundingClientRect().height >= 44), width >= 1100),
        `The support link fits and stays touchable in the sidebar at ${width}px`);
      if (width === 320) {
        const entry = await page.evaluate(() => {
          const meta = document.querySelector('.workspace-product-details').getBoundingClientRect();
          const supportBox = document.getElementById('support-lixity').getBoundingClientRect();
          const paragraph = document.querySelector('#chapters p').getBoundingClientRect();
          return {
            supportInsideMeta: supportBox.top >= meta.top - 1 && supportBox.bottom <= meta.bottom + 1,
            supportHeight: Math.round(supportBox.height),
            metaHeight: Math.round(meta.height),
            firstParagraphTop: Math.round(paragraph.top),
          };
        });
        assert.equal(entry.supportInsideMeta, true, 'Support link folds into the compact metadata row on 320px');
        assert.ok(entry.supportHeight <= 28, `Support link stays inline without adding a 44px button row (${entry.supportHeight}px)`);
        assert.ok(entry.metaHeight <= 56, `Compact metadata row stays tight on 320px (${entry.metaHeight}px)`);
      }
      assert.ok(await page.locator('#license-terms').isVisible());
      assert.ok((await page.locator('#license-terms').textContent()).includes('self-publishing'));
      await page.locator('.license-badge').focus();
      await page.keyboard.press('Enter');
      await page.waitForURL('**/#license-terms');
      assert.ok(page.url().endsWith('#license-terms'));
      assert.equal(await page.locator('.license-links a').count(), 3);
      if (width === 1440) {
        const host = 'https://github.com/mfahsold/lixity/blob/main/';
        await page.context().route(host + '**', route => route.fulfill({body: 'Public licensing destination'}));
        const funding = 'https://lixity.de/guides/support.html';
        await page.context().route(funding, route => route.fulfill({body: 'Project funding information'}));
        const licensing = page.locator('.license-links');
        for (const [link, target] of [
          [licensing.getByRole('link', {name: 'Full AGPL license'}), host + 'LICENSE'],
          [licensing.getByRole('link', {name: 'Project funding'}), funding],
          [licensing.getByRole('link', {name: 'Request a commercial license'}), host + 'docs/LICENSING.md#when-to-talk-to-the-maintainer'],
          [support, funding],
        ]) {
          const opened = page.waitForEvent('popup');
          await link.press('Enter');
          const external = await opened;
          await external.waitForURL(target);
          await external.close();
        }
      }
      await page.locator('.project-header').screenshot({path: `/tmp/lixity-license-${width}.png`});
      if (width === 1440) {
        const sidebar = await page.locator('.workspace-shell').boundingBox();
        const work = await page.locator('.view-pane.active').boundingBox();
        assert.ok(sidebar.x + sidebar.width <= work.x, 'Desktop project navigation sits beside the workspace');
        const navigationToggle = page.locator('#workspace-navigation-toggle');
        for (const collapsed of [false, true]) {
          assert.equal(await navigationToggle.getAttribute('aria-expanded'), String(!collapsed));
          const header = await navigationToggle.evaluate(button => {
            const rail = button.parentElement.getBoundingClientRect();
            const icon = button.getBoundingClientRect();
            const brand = button.nextElementSibling.getBoundingClientRect();
            return {inOrder: icon.right <= brand.left, inRail: brand.right <= rail.right + 1,
              centreDifference: Math.abs(icon.y + icon.height / 2 - brand.y - brand.height / 2)};
          });
          assert.ok(header.inOrder && header.inRail && header.centreDifference <= 1,
            'Navigation toggle and product label align in the open and collapsed sidebar');
          await navigationToggle.click();
        }
        await page.locator('#tab-view-analysis').focus();
        await page.keyboard.press('ArrowDown');
        assert.equal(await page.locator('#tab-view-research').getAttribute('aria-selected'), 'true');
        await page.keyboard.press('ArrowUp');
        await page.locator('#chapters').scrollIntoViewIfNeeded();
        assert.ok(await page.locator('#tab-view-project').isVisible());
        assert.ok((await page.locator('.workspace-shell').boundingBox()).y >= 0, 'Project navigation stays reachable while reading');
        await page.evaluate(() => window.scrollTo(0, 1800));
        const readingPosition = await page.evaluate(() => window.scrollY);
        await page.locator('#tab-view-project').click();
        assert.ok((await page.locator('#view-pane-project').boundingBox()).y >= 0, 'A newly selected view opens at its beginning');
        await page.locator('#tab-view-analysis').click();
        assert.ok(Math.abs(await page.evaluate(() => window.scrollY) - readingPosition) < 2, 'Returning to the manuscript restores the reading position');
      }
      await page.locator('#tab-view-project').click();
      if (width === 320 || width === 1440) {
        const start = page.locator('#view-pane-project .pane-ribbon > .ctl-icon');
        const buttonGeometry = await start.evaluate(button => {
          const target = button.getBoundingClientRect();
          const icon = button.querySelector('svg').getBoundingClientRect();
          return {
            width: target.width, height: target.height,
            horizontalOffset: icon.x + icon.width / 2 - target.x - target.width / 2,
            verticalOffset: icon.y + icon.height / 2 - target.y - target.height / 2,
          };
        });
        assert.ok(buttonGeometry.width >= 44 && buttonGeometry.height >= 44,
          `Project ribbon icon has a 44px square touch target at ${width}px: ${JSON.stringify(buttonGeometry)}`);
        assert.ok(Math.abs(buttonGeometry.horizontalOffset) < 1 && Math.abs(buttonGeometry.verticalOffset) < 1,
          `Project ribbon icon is centred at ${width}px: ${JSON.stringify(buttonGeometry)}`);
      }
      assert.equal(await page.locator('#nda-manager, #nda-table, #nda-passphrase').count(), 0);
      assert.equal(await page.locator('#nda-draft-form').count(), 0, 'No implicit NDA capability in an embedding fixture');
      await page.locator('#tab-view-analysis').click();
      await page.locator('#workbench-overview-open').click();
      assert.equal(await page.locator('#workbench-overview-back').isVisible(), true,
        'Dense analytical panels have a visible manuscript return');
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `page overflow at ${width}`);
      assert.equal(await page.locator('.panel > table').count(), 0);
      await openAnalysisSection(page, 'dialogue');
      const panelGaps = await page.locator('.panel').evaluateAll(panels => panels.flatMap(panel => {
        const boxes = Array.from(panel.children).map(child => child.getBoundingClientRect()).filter(box => box.height > 0);
        return boxes.slice(1).map((box, index) => ({panel: panel.id, gap: box.top - boxes[index].bottom}));
      }));
      assert.ok(panelGaps.every(item => Math.abs(item.gap - 16) < 1), JSON.stringify({width, panelGaps}));
      const chartSpacing = await page.locator('#dialogue .dist').evaluate(chart => {
        const guide = chart.previousElementSibling;
        return {
          guided: guide.classList.contains('panel-guide'),
          gap: chart.getBoundingClientRect().top - guide.getBoundingClientRect().bottom,
        };
      });
      assert.ok(chartSpacing.guided && chartSpacing.gap >= 12 && chartSpacing.gap <= 24,
        `Guidance sits by the dialogue chart at ${width}: ${JSON.stringify(chartSpacing)}`);
      await page.mouse.move(0, 0);
      await openAnalysisSection(page, 'matrix');
      const headings = page.locator('#matrix th');
      assert.equal(await headings.locator('.help[data-help]').count(), await headings.count());
      const sentenceHelp = headings.locator('.help').nth(3);
      await sentenceHelp.evaluate(element => element.setAttribute('aria-describedby', 'microhint'));
      await sentenceHelp.focus();
      await page.waitForFunction(() => document.querySelector('#lixity-tooltip').classList.contains('visible'));
      assert.equal(await page.locator('#lixity-tooltip .tooltip-copy').textContent(), await sentenceHelp.getAttribute('data-help'));
      assert.equal(await sentenceHelp.getAttribute('aria-describedby'), 'microhint lixity-tooltip');
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true');
      assert.equal(await sentenceHelp.getAttribute('aria-describedby'), 'microhint');
      if (width === 1440) {
        // Escape suppresses hover help until the pointer leaves its trigger.
        await page.mouse.move(0, 0);
        await sentenceHelp.scrollIntoViewIfNeeded();
        // Wait for the report's smooth arrival and any focus-induced scroll
        // before starting a fresh pointer dwell.
        await sentenceHelp.evaluate(element => new Promise((resolve, reject) => {
          let previous = '', stableSince = performance.now(), frame;
          const timeout = setTimeout(() => {
            cancelAnimationFrame(frame);
            reject(new Error('Matrix help trigger did not settle before the hover check'));
          }, 3000);
          function watch(now) {
            const {x, y, width, height} = element.getBoundingClientRect();
            const position = [x, y, width, height, scrollX, scrollY].join(',');
            if (position !== previous) stableSince = now;
            previous = position;
            if (now - stableSince >= 100) {
              clearTimeout(timeout);
              resolve();
            } else frame = requestAnimationFrame(watch);
          }
          frame = requestAnimationFrame(watch);
        }));
        await sentenceHelp.hover();
        await page.locator('#lixity-tooltip').hover();
        assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'false', 'Hovering an explanation keeps it readable');
        await page.keyboard.press('Escape');
      }
      if (width === 320) {
        await sentenceHelp.tap();
        assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'false');
        assert.ok(await page.locator('#lixity-tooltip').evaluate(element => {
          const box = element.getBoundingClientRect();
          return box.left >= 0 && box.right <= innerWidth && box.top >= 0 && box.bottom <= innerHeight;
        }), 'Touch help stays inside the viewport');
        await sentenceHelp.tap();
        assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true');
      }
      if (width <= 390) {
        assert.ok(await page.locator('#matrix table').evaluate(table => table.getBoundingClientRect().width >= 700));
        await openAnalysisSection(page, 'dialogue');
        assert.ok(await page.locator('#dialogue .dist .label').first().evaluate(label => label.getBoundingClientRect().width >= 200));
        await openAnalysisSection(page, 'style');
        await page.locator('#style-tab-bands').click();
        assert.ok(await page.locator('.band').first().evaluate(band => band.getBoundingClientRect().width >= 150));
      }
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-thresholds > summary').click();
      await page.locator('#tab-view-analysis').click();
      await page.locator('#workbench-overview-back').click();
      if (await page.locator('#manuscript-analysis-toggle').getAttribute('aria-pressed') !== 'true') {
        await page.locator('#manuscript-analysis-toggle').click();
      }
      await page.locator('#ch-1 .chip').first().click();
      assert.equal(await page.locator('#ch-1 .ptext.open').count(), 1);
      const paragraphHelp = page.locator('#manuscript-analysis-toggle[data-help]:visible');
      await paragraphHelp.focus();
      // Enter by native Tab: programmatic focus after touch is continuity,
      // rather than a request for a keyboard explanation.
      await page.keyboard.press('Shift+Tab');
      await page.keyboard.press('Tab');
      assert.equal(await paragraphHelp.evaluate(element => element === document.activeElement && element.matches(':focus-visible')), true,
        'Keyboard traversal returns to the same help term with visible focus');
      await page.waitForFunction(() => document.querySelector('#lixity-tooltip').classList.contains('visible'));
      assert.equal(await page.locator('#lixity-tooltip .tooltip-copy').textContent(), await paragraphHelp.getAttribute('data-help'));
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#ch-1 .ptext.open').count(), 1, 'Dismissing help must not close an unrelated paragraph');
      for (const selector of ['#flags', '#dialogue', '#characters', '#pacing', '#motifs', '#showing', '#heatmap', '#bands', '#dimensions', '#markers', '#matrix', '#controls', '#ch-1']) {
        await page.locator(selector === '#controls' ? '#tab-view-project' : '#tab-view-analysis').click();
        if (selector !== '#controls' && selector !== '#ch-1' && await page.locator('#workbench-overview-open').isVisible()) {
          await page.locator('#workbench-overview-open').click();
        }
        if (selector === '#ch-1' && await page.locator('#workbench-overview-back').isVisible()) {
          await page.locator('#workbench-overview-back').click();
        }
        if (selector !== '#controls' && selector !== '#ch-1') {
          await openAnalysisSection(page, ['#heatmap', '#bands', '#dimensions'].includes(selector) ? 'style' : selector.slice(1));
        }
        if (['#heatmap', '#bands', '#dimensions'].includes(selector)) {
          await page.locator('#style-tab-' + selector.slice(1)).click();
        }
        await page.mouse.move(0, 0);
        await page.evaluate(() => document.activeElement.blur());
        await page.locator(selector).screenshot({path: `/tmp/lixity-layout-${width}-${selector.slice(1)}.png`});
        if (selector === '#markers' && (width === 1440 || width === 320)) {
          const marker = page.locator('#markers tbody tr').first();
          assert.equal(await marker.getAttribute('role'), null, 'Markers retain native table rows');
          assert.equal(await marker.getByRole('button').count(), 3);
          const resolve = marker.locator('button[data-marker-resolve]');
          const jump = marker.locator('button[data-line]');
          assert.equal(await marker.locator('button[data-marker-remove]').count(), 1,
            'Completed or open work can be cleaned up explicitly');
          assert.match(await jump.textContent(), /\S+ \d+$/);
          await resolve.press('Enter');
          await marker.locator('[data-marker-resolve-feedback].ok').waitFor();
          assert.equal(await page.locator('#markers').isVisible(), true, 'Resolving a marker does not also jump');
          await jump.press('Space');
          // This fixture's marker comment sits on line 3 before the paragraph on line 4.
          await page.waitForFunction(() => document.activeElement.id === 'ch-1');
        }
      }
      await page.close();
    }
    assert.deepEqual(errors, []);
    console.log('Layout: desktop/tablet/mobile spacing, readable overview charts and tables, tooltips, settings and paragraph diagnostics passed');
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
