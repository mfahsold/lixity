const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const assert = require('node:assert/strict');
const path = require('node:path');
const os = require('node:os');
const {pythonFixture} = require('./support/python-fixture.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-ui-'));
const {locales, pairs, workspace} = pythonFixture(`
from lixity.api import dashboard
from lixity.server.views import build_server_dashboard
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.locales import LOCALES
import json
# Three varying chapters above the diversity floor expose optional style axes.
text = "## First chapter\\n\\n" + (
    "I see the rain. I walk to the window. I drink my coffee. "
) * 10
text += "\\n\\n## Second chapter\\n\\n" + (
    "The house was sold and the door had been locked. The decision regarding "
    "the description of the property was difficult and the rent was high. "
) * 6
text += "\\n\\n## Third chapter\\n\\n" + (
    'Rain falls. "Come closer!" A bird crosses the garden while the river rises. '
) * 10
text += "\\n\\nI walk home." * 100
text = text.replace("First chapter", '<img src=x onerror="window.tooltipInjected=true">', 1)
pair_text = text.split("## Third chapter")[0]
with TemporaryDirectory(prefix="lixity-style-workspace-") as directory:
    manuscript = Path(directory) / "manuscript.md"
    manuscript.write_text(text, encoding="utf-8")
    workspace = build_server_dashboard(str(manuscript))[0]
print(json.dumps({"locales": {language: dashboard(text, language=language, title="Browser regression")
                              for language in LOCALES},
                  "pairs": {language: dashboard(pair_text, language=language, title="Two chapters")
                            for language in LOCALES}, "workspace": workspace}))
`);

(async () => {
  const browser = await launchChromium();
  try {
  const page = await browser.newPage({viewport: {width: 1280, height: 900}, hasTouch: true});
  const errors = [];
  const results = [];
  page.on('pageerror', error => errors.push(error.message));
  const original = locales.en;
  const payload = {threshold:2.5,axes:[{idx:1},{idx:2},{idx:3}],labels:{status_flagged:'Deviation candidate',not_flagged:'Not a candidate'},points:[{ch:1,title:'<img src=x onerror="window.tooltipInjected=true">',x:0,y:0,z:0,flagged:false},{ch:2,title:'Second chapter',x:3,y:0,z:0,flagged:true}]};
  const encoded = JSON.stringify(payload).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const html = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${encoded}"`);
  await page.addInitScript(() => {
    window.frameCount = 0;
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = callback => frame(time => { window.frameCount++; callback(time); });
    window.styleSpaceStrokes = [];
    const originalClear = CanvasRenderingContext2D.prototype.clearRect;
    const originalBegin = CanvasRenderingContext2D.prototype.beginPath;
    const originalArc = CanvasRenderingContext2D.prototype.arc;
    const originalStroke = CanvasRenderingContext2D.prototype.stroke;
    CanvasRenderingContext2D.prototype.clearRect = function(...args) {
      if (this.canvas.id === 'dim-3d-canvas') window.styleSpaceStrokes = [];
      return originalClear.apply(this, args);
    };
    CanvasRenderingContext2D.prototype.beginPath = function(...args) {
      this._styleSpaceArc = null;
      return originalBegin.apply(this, args);
    };
    CanvasRenderingContext2D.prototype.arc = function(x, y, radius, ...rest) {
      this._styleSpaceArc = {x, y, radius};
      return originalArc.call(this, x, y, radius, ...rest);
    };
    CanvasRenderingContext2D.prototype.stroke = function(...args) {
      if (this.canvas.id === 'dim-3d-canvas' && this._styleSpaceArc) {
        window.styleSpaceStrokes.push({...this._styleSpaceArc, color: this.strokeStyle});
      }
      return originalStroke.apply(this, args);
    };
  });
  await page.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: html}));
  await page.goto('http://lixity.test/');
  await page.locator('#style-tab-dimensions').click();
  await page.locator('#dimensions').scrollIntoViewIfNeeded();
  page.setDefaultTimeout(15000);
  async function check(name, run) {
    try { await run(); results.push({name, passed: true}); }
    catch (error) { results.push({name, passed: false, error: error.message}); }
  }
  async function canvasDigest() {
    const bitmap = await page.locator('#dim-3d-canvas').evaluate(async canvas => {
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      return canvas.toDataURL();
    });
    return createHash('sha256').update(bitmap).digest('hex');
  }
  await check('invalid cutoffs disable the plot and explain unavailability without replacing chapter evidence', async () => {
    for (const threshold of [undefined, 0, -1, '2.5', null, NaN, Infinity]) {
      for (const width of [320, 1280]) {
        const invalid = {...payload, threshold, labels: {...payload.labels,
          invalid_threshold: 'Plot unavailable: invalid cutoff. Use the chapter score table.'}};
        const encoded = JSON.stringify(invalid).replaceAll('&','&amp;').replaceAll('"','&quot;')
          .replaceAll('<','&lt;').replaceAll('>','&gt;');
        const content = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${encoded}"`);
        const unavailable = await browser.newPage({viewport: {width, height: 900}});
        const requests = [];
        try {
          unavailable.on('request', request => requests.push(request.url()));
          await unavailable.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:content}));
          await unavailable.goto('http://lixity.test/');
          await unavailable.locator('#style-tab-dimensions').click();
          const fallback = unavailable.locator('#dim-fallback');
          assert.equal(await fallback.isVisible(), true, `cutoff ${String(threshold)} at ${width}px`);
          assert.equal(await fallback.textContent(), invalid.labels.invalid_threshold);
          assert.equal(await fallback.getAttribute('role'), 'status');
          assert.equal(await unavailable.locator('#dim-3d-canvas').getAttribute('aria-label'), invalid.labels.invalid_threshold);
          assert.ok((await unavailable.locator('#dim-3d-canvas').getAttribute('aria-describedby'))
            .split(/\s+/).includes('dim-fallback'));
          assert.equal(await unavailable.locator('#dimensions.dim-ready').count(), 0);
          assert.equal(await unavailable.locator('#dim-3d-view button:enabled, #dim-projection:enabled, #dim-chapter-select:enabled').count(), 0);
          assert.equal(await unavailable.locator('#dim-next-threshold').isVisible(), false);
          assert.equal(await unavailable.locator('#dim-scores').isVisible(), true);
          assert.ok(await unavailable.locator('#dim-scores tbody tr').count() > 0);
          assert.equal(await unavailable.locator('#dim-read-chapter').getAttribute('href'), '#ch-1');
          assert.deepEqual(requests, ['http://lixity.test/'], 'Standalone plots must not fetch replacement thresholds');
          await unavailable.locator('#dim-scores').scrollIntoViewIfNeeded();
          if (threshold === undefined) {
            await unavailable.screenshot({path:path.join(artifacts, `invalid-cutoff-${width}.png`)});
          }
        } finally { await unavailable.close(); }
      }
    }
  });
  await check('custom cutoffs preserve backend flags even when coordinates suggest a different classification', async () => {
    const authoritative = {...payload, threshold: 0.75,
      points: [{...payload.points[0], flagged:true}, {...payload.points[1], flagged:false}]};
    const encoded = JSON.stringify(authoritative).replaceAll('&','&amp;').replaceAll('"','&quot;')
      .replaceAll('<','&lt;').replaceAll('>','&gt;');
    const content = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${encoded}"`);
    const custom = await browser.newPage();
    try {
      await custom.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:content}));
      await custom.goto('http://lixity.test/');
      await custom.locator('#style-tab-dimensions').click();
      assert.equal(await custom.locator('#dim-fallback').isVisible(), false);
      assert.equal(await custom.locator('#dim-selection > p').textContent(), payload.labels.status_flagged);
      await custom.locator('#dim-chapter-select').selectOption('2');
      assert.equal(await custom.locator('#dim-selection > p').textContent(), payload.labels.not_flagged);
      await custom.locator('#dim-next-threshold').click();
      assert.equal(await custom.locator('#dim-selection').getAttribute('data-chapter'), '1');
    } finally { await custom.close(); }
  });
  await check('legend and independent selection for a chapter beyond the cutoff', async () => {
    const legend = page.locator('#dim-legend');
    assert.equal(await legend.isVisible(), true);
    assert.equal(await legend.locator('li').count(), 3);
    const descriptions = (await page.locator('#dim-3d-canvas').getAttribute('aria-describedby')).split(/\s+/);
    assert.ok(descriptions.includes('dim-legend'));
    assert.ok(descriptions.includes('dim-legend-note'), 'The canvas describes its cutoff caveat for assistive technology');
    assert.equal(await page.evaluate(() => {
      const plot = document.querySelector('.dim-canvas-wrap');
      return Boolean(document.getElementById('dim-legend').compareDocumentPosition(plot) & Node.DOCUMENT_POSITION_FOLLOWING) &&
        Boolean(plot.compareDocumentPosition(document.getElementById('dim-legend-note')) & Node.DOCUMENT_POSITION_FOLLOWING);
    }), true, 'The plot follows its legend while the fuller cutoff note stays available below');
    await page.locator('#dim-chapter-select').selectOption('2');
    assert.equal(await page.locator('#dim-selection').getAttribute('data-chapter'), '2');
    const originalTheme = await page.locator('html').getAttribute('data-theme');
    try {
      for (const theme of ['light', 'dark']) {
        const rings = await page.evaluate(async theme => {
          document.documentElement.setAttribute('data-theme', theme);
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          const probe = document.createElement('span'); document.body.append(probe);
          const normalize = property => {
            probe.style.color = `var(${property})`;
            const color = getComputedStyle(probe).color;
            const ctx = document.createElement('canvas').getContext('2d');
            ctx.strokeStyle = color; return ctx.strokeStyle;
          };
          const cutoff = normalize('--style-space-threshold'), selection = normalize('--style-space-selection');
          probe.remove();
          const strokes = window.styleSpaceStrokes;
          return {cutoff, selection, matched: strokes.some(outer => outer.color === selection &&
            strokes.some(inner => inner.color === cutoff && inner.x === outer.x && inner.y === outer.y && inner.radius < outer.radius))};
        }, theme);
        assert.notEqual(rings.cutoff, rings.selection, `${theme}: cutoff and selected states need distinct semantic colors`);
        assert.equal(rings.matched, true, `${theme}: the selected flagged chapter retains both outlines`);
      }
    } finally {
      await page.evaluate(value => value === null ? document.documentElement.removeAttribute('data-theme') :
        document.documentElement.setAttribute('data-theme', value), originalTheme);
    }
  });
  async function settledScreenshot(target, name) {
    await target.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    await target.screenshot({path:path.join(artifacts,name), animations:'disabled'});
  }
  async function observeCanvasLabels(target) {
    await target.addInitScript(() => {
      window.canvasLabels = [];
      const clear = CanvasRenderingContext2D.prototype.clearRect;
      const paint = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.clearRect = function(...args) {
        if (this.canvas.id === 'dim-3d-canvas') window.canvasLabels = [];
        return clear.apply(this, args);
      };
      CanvasRenderingContext2D.prototype.fillText = function(text, x, y, ...args) {
        if (this.canvas.id === 'dim-3d-canvas') {
          const metrics = this.measureText(text);
          window.canvasLabels.push({text, font: this.font,
            left: x - metrics.actualBoundingBoxLeft, right: x + metrics.actualBoundingBoxRight,
            top: y - metrics.actualBoundingBoxAscent, bottom: y + metrics.actualBoundingBoxDescent});
        }
        return paint.call(this, text, x, y, ...args);
      };
    });
  }
  async function checkCanvasLabels(target) {
    const {labels, width, height} = await target.evaluate(() => {
      const canvas = document.querySelector('#dim-3d-canvas');
      return {labels: window.canvasLabels, width: canvas.clientWidth, height: canvas.clientHeight};
    });
    // Either endpoint can be omitted when no collision-free position remains;
    // the inspector above still exposes both meanings of the axis.
    assert.ok(labels.some(label => /^[+−]D1$/.test(label.text)), JSON.stringify(labels));
    assert.ok(labels.some(label => /^\d+$/.test(label.text)), JSON.stringify(labels));
    for (const [index, label] of labels.entries()) {
      assert.ok(Number(label.font.match(/(\d+)px/)[1]) >= 12, JSON.stringify(label));
      assert.match(label.text, /^(?:[+−]D[123]|\d+)$/);
      assert.ok(label.left >= 0 && label.right <= width && label.top >= 0 && label.bottom <= height,
        JSON.stringify({label, width, height}));
      for (const previous of labels.slice(0, index)) {
        assert.ok(label.right <= previous.left || label.left >= previous.right ||
          label.bottom <= previous.top || label.top >= previous.bottom,
        'Canvas labels overlap: ' + JSON.stringify({label, previous}));
      }
    }
  }
  await check('chapter selection persists independently of hover and reading', async () => {
    const selector = page.locator('#dim-chapter-select');
    await selector.selectOption('2');
    assert.equal(await page.locator('#dim-selection').getAttribute('data-chapter'), '2');
    assert.equal(await page.locator('#dim-read-chapter').getAttribute('href'), '#ch-2');
    await page.mouse.move(0, 0);
    assert.equal(await selector.inputValue(), '2');
    await page.locator('#dim-read-chapter').click();
    await page.waitForFunction(() => document.querySelector('#ch-2').classList.contains('flash'));
  });
  await check('cutoff navigation cycles measured chapter marks without ranking', async () => {
    const review = await browser.newPage({viewport: {width: 320, height: 900}, reducedMotion: 'reduce'});
    const reviewPayload = {...payload, points: [payload.points[0], payload.points[1],
      {ch:3, title:'Third chapter', x:0, y:0, z:-3, flagged:true}]};
    const reviewEncoded = JSON.stringify(reviewPayload).replaceAll('&','&amp;').replaceAll('"','&quot;')
      .replaceAll('<','&lt;').replaceAll('>','&gt;');
    const reviewHtml = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${reviewEncoded}"`);
    try {
      await review.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:reviewHtml}));
      await review.goto('http://lixity.test/');
      await review.locator('#style-tab-dimensions').click();
      const next = review.locator('#dim-next-threshold');
      assert.equal(await next.isVisible(), true);
      await next.focus();
      for (const chapter of ['2', '3', '2']) {
        await review.keyboard.press('Enter');
        assert.equal(await review.locator('#dim-selection').getAttribute('data-chapter'), chapter);
        assert.equal(await review.locator('#dim-chapter-select').inputValue(), chapter);
        assert.equal(await review.locator('#dim-read-chapter').getAttribute('href'), '#ch-' + chapter);
        assert.equal(await next.evaluate(node => node === document.activeElement), true);
      }
    } finally { await review.close(); }
  });
  await check('cutoff navigation keeps the graph visible on desktop and mobile', async () => {
    for (const language of ['de', 'en']) for (const width of [320, 1280]) {
      const review = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
      const reviewPayload = {...payload, points: [payload.points[0], payload.points[1],
        {ch:3, title:'Third chapter', x:0, y:0, z:-3, flagged:true}]};
      const reviewEncoded = JSON.stringify(reviewPayload).replaceAll('&','&amp;').replaceAll('"','&quot;')
        .replaceAll('<','&lt;').replaceAll('>','&gt;');
      const reviewHtml = locales[language].replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${reviewEncoded}"`);
      try {
        await review.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:reviewHtml}));
        await review.goto('http://lixity.test/');
        await review.locator('#analysis-review [data-jump="#dim-canvas"]').click();
        const next = review.locator('#dim-next-threshold');
        await review.waitForTimeout(250);
        // The review jump targets the plot body; the threshold control sits
        // just above it. Align that control immediately below any covering
        // sticky bar (or 8px from the top) so the click needs no scroll of its
        // own and the whole plot stays visible.
        await next.evaluate((button) => {
          const rect = button.getBoundingClientRect();
          let top = 8;
          document.querySelectorAll('#workbench-thread, #manuscript-reader-controls, .toolbar').forEach(bar => {
            if (!bar.getClientRects().length) return;
            const style = getComputedStyle(bar);
            if (style.position !== 'sticky' && style.position !== 'fixed') return;
            const box = bar.getBoundingClientRect();
            if (box.bottom > 0 && box.top < innerHeight && box.left < rect.right && box.right > rect.left) {
              top = Math.max(top, box.bottom + 8);
            }
          });
          window.scrollBy(0, rect.top - top);
        });
        let uncovered = false;
        for (let attempt = 0; attempt < 20 && !uncovered; attempt++) {
          await review.waitForTimeout(50);
          uncovered = await next.evaluate((button) => {
            const rect = button.getBoundingClientRect();
            const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
            return !!hit && (hit === button || button.contains(hit));
          });
        }
        assert.ok(uncovered, 'threshold control must be clickable without sticky overlap');
        const beforeScroll = await review.evaluate(() => scrollY);
        await next.click();
        assert.equal(await review.evaluate(() => scrollY), beforeScroll, 'Selecting a point does not force scrolling');
        assert.equal(await review.locator('#dim-selection').getAttribute('data-chapter'), '2');
        assert.equal(await next.evaluate(node => node === document.activeElement), true);
        const visible = await review.locator('#dim-3d-canvas').evaluate(canvas => {
          const box = canvas.getBoundingClientRect();
          return Math.max(0, Math.min(box.bottom, innerHeight) - Math.max(box.top, 0)) / box.height;
        });
        assert.ok(visible > 0.9, `${language} ${width}: plot remains visible during cutoff navigation (${visible})`);
      } finally { await review.close(); }
    }
  });
  await check('static reports provide chapter values instead of inert plot controls', async () => {
    const report = await browser.newPage({javaScriptEnabled:false, viewport:{width:320, height:900}});
    try {
      await report.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:locales.de}));
      await report.goto('http://lixity.test/');
      assert.equal(await report.locator('#dim-3d-canvas').isVisible(), false);
      assert.equal(await report.locator('#dim-ctl-traj').isDisabled(), true);
      assert.equal(await report.locator('#dim-ctl-traj').isVisible(), false);
      assert.ok((await report.locator('#dim-3d-view').innerText()).includes('JavaScript'));
      assert.ok(await report.locator('#dim-scores tbody tr').count() > 0);
      assert.equal(await report.locator('#dim-scores').isVisible(), true);
    } finally { await report.close(); }
  });
  await check('unavailable canvas keeps its fallback and controls inactive', async () => {
    const report = await browser.newPage({viewport:{width:320, height:900}});
    try {
      await report.addInitScript(() => {
        const original = HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext = function(...args) {
          return this.id === 'dim-3d-canvas' ? null : original.apply(this, args);
        };
      });
      await report.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:locales.en}));
      await report.goto('http://lixity.test/');
      await report.locator('#style-tab-dimensions').click();
      assert.equal(await report.locator('#dim-fallback').isVisible(), true);
      assert.equal(await report.locator('#dim-3d-canvas').isVisible(), false);
      assert.equal(await report.locator('#dim-ctl-traj').isDisabled(), true);
      assert.equal(await report.locator('#dim-scores').isVisible(), true);
    } finally { await report.close(); }
  });
  await check('planar projection retains scores and exposes its state', async () => {
    const projection = page.locator('#dim-projection');
    assert.equal(await projection.evaluate(node => getComputedStyle(node).opacity), '1');
    await projection.focus();
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'dim-chapter-select');
    await projection.selectOption('d1-d2');
    assert.equal(await page.locator('#dim-3d-canvas').getAttribute('data-projection'), 'd1-d2');
    assert.equal(await page.locator('#dim-ctl-spin').isDisabled(), true);
    assert.equal(await page.locator('#dim-3d-view #dim-legend-note').isVisible(), true);
    await projection.selectOption('3d');
    assert.equal(await page.locator('#dim-ctl-spin').isDisabled(), false);
    assert.equal(await page.locator('#dim-expert #dim-legend-note').count(), 1);
  });
  await check('idle canvas does not animate', async () => {
    await page.waitForTimeout(150);
    const before = await page.evaluate(() => window.frameCount);
    await page.waitForTimeout(200);
    assert.ok(await page.evaluate(() => window.frameCount) - before <= 1);
  });
  await check('toggle exposes pressed state', async () => {
    await page.locator('#dim-ctl-traj').click();
    assert.equal(await page.locator('#dim-ctl-traj').getAttribute('aria-pressed'), 'false');
    await page.locator('#dim-ctl-traj').click();
    assert.equal(await page.locator('#dim-ctl-traj').getAttribute('aria-pressed'), 'true');
  });
  await check('a hidden style tab pauses a spinning canvas', async () => {
    await page.locator('#dim-ctl-spin').click();
    await page.locator('#style-tab-bands').click();
    await page.waitForTimeout(100);
    const before = await page.evaluate(() => window.frameCount);
    await page.waitForTimeout(200);
    assert.ok(await page.evaluate(() => window.frameCount) - before <= 1);
    await page.locator('#style-tab-dimensions').click();
    await page.waitForTimeout(100);
    assert.ok(await page.evaluate(() => window.frameCount) - before > 1, 'The visible canvas resumes');
    await page.locator('#dim-ctl-reset').click();
  });
  await check('the workspace fits and resumes the plot after hiding it through a workflow', async () => {
    const live = await browser.newPage({viewport:{width:1440, height:900}, deviceScaleFactor:2, reducedMotion:'reduce'});
    const nextPaint = () => live.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const drawCount = () => live.evaluate(() => window.styleSpaceDrawCount);
    const plotFits = (canvas) => canvas.clientWidth > 0 && canvas.clientHeight > 0 &&
      canvas.width === Math.floor(canvas.clientWidth * devicePixelRatio) &&
      canvas.height === Math.floor(canvas.clientHeight * devicePixelRatio);
    try {
      await live.addInitScript(() => {
        window.styleSpaceDrawCount = 0;
        const clear = CanvasRenderingContext2D.prototype.clearRect;
        CanvasRenderingContext2D.prototype.clearRect = function(...args) {
          if (this.canvas.id === 'dim-3d-canvas') window.styleSpaceDrawCount++;
          return clear.apply(this, args);
        };
      });
      await live.route('http://lixity.test/**', route => route.request().url() === 'http://lixity.test/'
        ? route.fulfill({contentType:'text/html', body:workspace}) : route.fulfill({json:{ok:false}}));
      await live.goto('http://lixity.test/');
      const canvas = live.locator('#dim-3d-canvas');
      const compare = live.locator('[data-analysis-workflow="compare"]');
      await nextPaint();
      assert.equal(await drawCount(), 0, 'The initial reader does not paint a concealed plot');
      await live.locator('#workbench-overview-open').click();
      await compare.click();
      await live.locator('[data-analysis-section-target="style"]').click();
      await live.locator('#style-tab-dimensions').click();
      await nextPaint();
      assert.equal(await canvas.evaluate(plotFits), true);
      const backingSize = await canvas.evaluate(node => [node.width, node.height]);
      const idle = await drawCount();
      await live.evaluate(() => {
        window.dispatchEvent(new Event('resize'));
        window.dispatchEvent(new Event('resize'));
      });
      await nextPaint();
      assert.equal(await drawCount(), idle, 'Repeated size notifications without a size change do not paint');
      const spinControl = live.locator('#dim-ctl-spin');
      await spinControl.click();
      await canvas.scrollIntoViewIfNeeded();
      await live.waitForFunction(count => window.styleSpaceDrawCount > count + 1, idle);
      await live.setViewportSize({width:1440, height:480});
      await canvas.evaluate(node => {
        window.scrollBy({top:node.getBoundingClientRect().bottom + 1, behavior:'instant'});
      });
      await live.waitForFunction(() => document.getElementById('dim-3d-canvas').getBoundingClientRect().bottom <= 0);
      await nextPaint(); await nextPaint();
      const offscreen = await drawCount();
      await nextPaint(); await nextPaint();
      assert.equal(await drawCount(), offscreen, 'A plot that scrolls out of the viewport does not animate');
      assert.equal(await spinControl.getAttribute('aria-pressed'), 'true');
      await live.setViewportSize({width:1440, height:900});
      await canvas.scrollIntoViewIfNeeded();
      await live.waitForFunction(count => window.styleSpaceDrawCount > count + 1, offscreen);
      await live.locator('[data-analysis-workflow="review"]').click();
      assert.equal(await canvas.isVisible(), false);
      await nextPaint();
      const paused = await drawCount();
      await live.setViewportSize({width:390, height:850});
      await nextPaint();
      assert.equal(await drawCount(), paused, 'A hidden plot does not draw even when the window resizes');
      assert.deepEqual(await canvas.evaluate(node => [node.width, node.height]), backingSize,
        'The hidden canvas retains its bitmap size until the plot is visible again');
      await compare.click();
      await canvas.scrollIntoViewIfNeeded();
      await live.waitForFunction(count => window.styleSpaceDrawCount > count + 1, paused);
      assert.equal(await canvas.evaluate(plotFits), true, 'The canvas uses the new mobile dimensions when revealed');
      assert.equal(await spinControl.getAttribute('aria-pressed'), 'true', 'The spinning state is preserved and running');
    } finally { await live.close(); }
  });
  await check('chapter scores provide semantic text and safe chapter links', async () => {
    assert.equal(await page.locator('#dim-scores tbody tr').count(), 3);
    assert.equal(await page.locator('#dim-scores caption').textContent(), 'Chapter scores');
    assert.equal(await page.locator('#dim-scores a[href="#ch-1"]').textContent(), '1. ' + payload.points[0].title);
    assert.equal(await page.locator('#dim-scores img, #dim-scores script').count(), 0);
    const unselected = page.locator('#dim-scores').getByRole('cell', {name: payload.labels.not_flagged, exact: true});
    assert.ok(await unselected.count() > 0);
    const scores = await page.locator('#dim-scores td.num').allTextContents();
    assert.equal(scores.length, 9);
    assert.ok(scores.every(score => /^[+-]?\d+\.\d{2}$/.test(score)), JSON.stringify(scores));
    const chapter = page.locator('#dim-scores a[href="#ch-1"]');
    await chapter.focus();
    await page.keyboard.press('Enter');
    // The flash lands after the smooth scroll settles (see flashOnArrival).
    await page.waitForFunction(selector => document.querySelector(selector).classList.contains('flash'),
      '#ch-1', {timeout: 2500});
    await page.locator('#dim-scores a[href="#ch-2"]').tap();
    await page.waitForFunction(selector => document.querySelector(selector).classList.contains('flash'),
      '#ch-2', {timeout: 2500});
    assert.equal(await page.evaluate(() => Boolean(window.tooltipInjected)), false);
  });
  await check('chapter score links work without JavaScript', async () => {
    const fallback = await browser.newPage({javaScriptEnabled: false, viewport: {width: 320, height: 844}});
    try {
      await fallback.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: original}));
      await fallback.goto('http://lixity.test/');
      assert.equal(await fallback.locator('#dim-scores tbody tr').count(), 3);
      await fallback.locator('#dim-scores a[href="#ch-2"]').click();
      assert.ok(fallback.url().endsWith('#ch-2'));
    } finally { await fallback.close(); }
  });
  await check('keyboard controls rotate and zoom the existing canvas', async () => {
    assert.equal(await page.locator('.dim-navigation button').count(), 6);
    await page.locator('#dim-ctl-reset').click();
    await page.locator('#dim-3d-canvas').scrollIntoViewIfNeeded();
    const initial = await canvasDigest();
    for (const id of ['dim-ctl-left', 'dim-ctl-right', 'dim-ctl-up', 'dim-ctl-down', 'dim-ctl-zoom-in', 'dim-ctl-zoom-out']) {
      const control = page.locator('#' + id);
      assert.ok((await control.textContent()).trim().length > 0);
      await control.focus();
      await page.keyboard.press('Enter');
      assert.notEqual(await canvasDigest(), initial, id);
      await page.locator('#dim-ctl-reset').click();
      assert.equal(await canvasDigest(), initial, id + ' reset');
    }
    await page.locator('#dim-ctl-zoom-in').tap();
    assert.notEqual(await canvasDigest(), initial, 'touch zoom');
    await page.locator('#dim-ctl-reset').click();
  });
  await check('a second pointer cannot end an active rotation', async () => {
    const canvas = page.locator('#dim-3d-canvas');
    await canvas.scrollIntoViewIfNeeded();
    const box = await canvas.boundingBox();
    const x = box.x + box.width / 3, y = box.y + box.height / 3;
    await page.mouse.move(x, y);
    await page.mouse.down();
    try {
      await page.mouse.move(x + 10, y);
      const before = await canvasDigest();
      await canvas.dispatchEvent('pointerup', {pointerId:999, pointerType:'touch'});
      await page.mouse.move(x + 60, y);
      assert.notEqual(await canvasDigest(), before);
    } finally { await page.mouse.up(); }
    await page.locator('#dim-ctl-reset').click();
  });
  await check('chapter title is text, not executable markup', async () => {
    await page.locator('#dim-3d-canvas').scrollIntoViewIfNeeded();
    const box = await page.locator('#dim-3d-canvas').boundingBox();
    assert.equal(await page.evaluate(({x,y}) => document.elementFromPoint(x,y)?.id,{x:box.x+box.width/2,y:box.y+box.height/2}), 'dim-3d-canvas');
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    assert.equal(await page.locator('.dim-tt-title').textContent(), payload.points[0].title);
    assert.equal(await page.evaluate(() => Boolean(window.tooltipInjected)), false);
  });
  await check('zoomed point hit testing matches drawing', async () => {
    await page.locator('#dim-3d-canvas').scrollIntoViewIfNeeded();
    const box = await page.locator('#dim-3d-canvas').boundingBox();
    const canvas = page.locator('#dim-3d-canvas');
    const wheel = shiftKey => canvas.evaluate((node, held) => {
      const event = new WheelEvent('wheel', {deltaY:-100, shiftKey:held, bubbles:true, cancelable:true});
      node.dispatchEvent(event);
      return event.defaultPrevented;
    }, shiftKey);
    const beforeZoom = await canvasDigest();
    assert.equal(await wheel(false), false, 'Normal wheel scrolling stays with the page');
    assert.equal(await canvasDigest(), beforeZoom);
    for (let iteration = 0; iteration < 8; iteration++) assert.equal(await wheel(true), true);
    const zoom = Math.pow(1.08,8);
    const radius = Math.min(box.width,box.height)*0.4;
    const normalized = 3/(2.5*1.35)*radius*zoom;
    const depth = -normalized*Math.sin(0.55)*Math.cos(0.35);
    const cameraDistance = Math.max(700, radius * zoom * 2);
    const scale = 520/(cameraDistance+depth);
    const screenX = box.x+box.width/2+normalized*Math.cos(0.55)*scale;
    const screenY = box.y+box.height/2-normalized*Math.sin(0.55)*Math.sin(0.35)*scale;
    await page.mouse.move(screenX,screenY);
    assert.equal(await page.locator('.dim-tt-title').textContent(),'Second chapter');
    assert.equal(await page.locator('#dim-3d-tooltip').isVisible(),true);
    await page.locator('#dim-ctl-reset').click();
  });
  await check('mobile dimensions fit viewport', async () => {
    await page.setViewportSize({width: 390, height: 844});
    const dimensions = await page.locator('#dimensions').evaluate(element => ({scroll:element.scrollWidth,width:element.clientWidth}));
    assert.ok(dimensions.scroll <= dimensions.width + 1, JSON.stringify(dimensions));
    assert.equal(await page.locator('.dim-canvas-wrap').evaluate(element => element.clientHeight), 260);
    assert.equal(await page.locator('#dim-chapter-select').evaluate(node =>
      node.getBoundingClientRect().bottom < document.getElementById('dim-canvas').getBoundingClientRect().top), true);
  });
  await check('a long tooltip stays inside the plot and a vertical touch gesture scrolls the page', async () => {
    const mobile = await browser.newPage({viewport:{width:320,height:850},hasTouch:true});
    const longTitle = 'UnbrokenSyntheticChapterTitle'.repeat(12);
    const longPayload = {...payload, points:[{...payload.points[0], title:longTitle}, payload.points[1]]};
    const longEncoded = JSON.stringify(longPayload).replaceAll('&','&amp;').replaceAll('"','&quot;')
      .replaceAll('<','&lt;').replaceAll('>','&gt;');
    try {
      await mobile.route('http://lixity.test/**', route => route.fulfill({
        contentType:'text/html', body:original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${longEncoded}"`),
      }));
      await mobile.goto('http://lixity.test/');
      await mobile.locator('#style-tab-dimensions').click();
      const canvas = mobile.locator('#dim-3d-canvas');
      await canvas.evaluate(node => node.scrollIntoView({block:'center', behavior:'instant'}));
      const box = await canvas.boundingBox();
      const x = box.x + box.width / 2, y = box.y + box.height / 2;
      await mobile.mouse.move(x, y);
      assert.equal(await mobile.locator('.dim-tt-title').textContent(), longTitle);
      assert.equal(await mobile.locator('#dim-3d-tooltip').evaluate(node => {
        const tip = node.getBoundingClientRect(), plot = node.parentElement.getBoundingClientRect();
        return tip.left >= plot.left && tip.right <= plot.right && tip.top >= plot.top && tip.bottom <= plot.bottom;
      }), true);
      const scroll = await mobile.evaluate(() => scrollY);
      const session = await mobile.context().newCDPSession(mobile);
      try {
        const start = y + 70;
        await session.send('Input.dispatchTouchEvent', {type:'touchStart',touchPoints:[{x,y:start}]});
        for (let distance = 30; distance <= 150; distance += 30) {
          await session.send('Input.dispatchTouchEvent', {type:'touchMove',touchPoints:[{x,y:start-distance}]});
        }
        await session.send('Input.dispatchTouchEvent', {type:'touchEnd',touchPoints:[]});
      } finally {await session.detach();}
      await mobile.waitForFunction(before => scrollY > before + 50, scroll, {timeout:2000});
    } finally {await mobile.close();}
  });
  await check('loading bars leave room for their labels', async () => {
    const widths = await page.locator('#dimensions .load b').evaluateAll(elements => elements.map(element => element.getBoundingClientRect().width));
    assert.ok(widths.length > 0 && widths.every(width => width >= 40), JSON.stringify(widths));
  });
  await check('touch targets remain readable in a scrolling paragraph strip', async () => {
    await page.setViewportSize({width: 320, height: 844});
    const targets = await page.locator('.chip, .dim-ctl').evaluateAll(elements => elements.map(element => {
      const box = element.getBoundingClientRect();
      return {width: box.width, height: box.height};
    }));
    assert.ok(targets.every(box => box.width >= 44 && box.height >= 44), JSON.stringify(targets));
    const strip = page.locator('#ch-3 .strip');
    assert.ok(await strip.evaluate(element => element.scrollWidth > element.clientWidth));
    const last = strip.locator('.chip').last();
    await last.tap();
    assert.equal(await last.getAttribute('aria-expanded'), 'true');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.locator('#ch-3').screenshot({path: path.join(artifacts, 'paragraph-touch.png')});
  });
  await check('only supplied axes are described as measured scores', async () => {
    const limited = {...payload, axes: payload.axes.slice(0, 1)};
    const encoded = JSON.stringify(limited).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    const limitedHtml = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${encoded}"`);
    const single = await browser.newPage({viewport: {width: 1440, height: 1000}});
    try {
      await single.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:limitedHtml}));
      await single.goto('http://lixity.test/');
      await single.locator('#style-tab-dimensions').click();
      await single.locator('#dim-3d-canvas').scrollIntoViewIfNeeded();
      const box = await single.locator('#dim-3d-canvas').boundingBox();
      await single.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      assert.equal(await single.locator('.dim-tt-row').count(), 1);
      assert.equal(await single.locator('#dim-selection dd').count(), 1);
    } finally { await single.close(); }
  });
  await check('cutoff tooltips preserve precise localized configuration', async () => {
    for (const [language, threshold, expected] of [
      ['en',2.00014,'2.00014'], ['de',2.00014,'2,00014'], ['en',0.004,'0.004'],
      ['en',1e-100,'1e-100']
    ]) {
      const precise = {...payload, language, threshold, points:[{...payload.points[0],flagged:true}]};
      if (threshold === 1e-100) precise.threshold_label = expected;
      const encoded = JSON.stringify(precise).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
      const content = original.replace(/data-dim3d="[^"]*"/, () => `data-dim3d="${encoded}"`);
      const precisePage = await browser.newPage({viewport:{width:1440,height:1000}});
      try {
        await precisePage.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:content}));
        await precisePage.goto('http://lixity.test/');
        await precisePage.locator('#style-tab-dimensions').click();
        await precisePage.locator('#dim-3d-canvas').scrollIntoViewIfNeeded();
        const box = await precisePage.locator('#dim-3d-canvas').boundingBox();
        await precisePage.mouse.move(box.x+box.width/2,box.y+box.height/2);
        assert.ok((await precisePage.locator('.dim-tt-flag').textContent()).includes(expected));
      } finally { await precisePage.close(); }
    }
  });
  await check('canvas resolves readable palette through manual and system theme changes', async () => {
    const themePage = await browser.newPage({viewport:{width:1440,height:1000},colorScheme:'light'});
    try {
      await themePage.addInitScript(() => {
        window.axisPaints = [];
        const paint = CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText = function(text,...args) {
          if (String(text).includes('+D1')) window.axisPaints.push(this.fillStyle);
          return paint.call(this,text,...args);
        };
      });
      await themePage.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:original}));
      await themePage.goto('http://lixity.test/');
      await themePage.locator('#style-tab-dimensions').click();
      for (const [system,manual] of [['light','light'],['light','dark'],['dark','light'],['dark','dark']]) {
        await themePage.emulateMedia({colorScheme:system});
        const before = await themePage.evaluate(() => window.axisPaints.length);
        await themePage.evaluate(theme => document.documentElement.setAttribute('data-theme',theme),manual);
        await themePage.waitForFunction(count => window.axisPaints.length>count,before);
        const expected = await themePage.evaluate(() => {
          const probe=document.createElement('span');probe.style.color='var(--muted)';document.body.appendChild(probe);
          const color=getComputedStyle(probe).color;probe.remove();
          const context=document.createElement('canvas').getContext('2d');context.fillStyle=color;return context.fillStyle;
        });
        const painted = await themePage.evaluate(() => window.axisPaints.at(-1));
        assert.ok(await themePage.evaluate(count => window.axisPaints.length>count,before));
        assert.equal(painted,expected,system+' OS / '+manual+' manual');
        await themePage.locator('#dimensions').evaluate(element => window.scrollTo({top:scrollY+element.getBoundingClientRect().top-(document.querySelector('.toolbar')?.offsetHeight||0)-12,behavior:'instant'}));
        await settledScreenshot(themePage,`theme-${system}-${manual}.png`);
      }
    } finally { await themePage.close(); }
  });
  for (const [language, localized] of Object.entries(locales)) {
    for (const width of [1440, 320]) {
      await check(`${language} style help and chapter selection at ${width}px`, async () => {
        const localizedPage = await browser.newPage({viewport:{width,height:1000}, hasTouch:width===320, reducedMotion:'reduce'});
        try {
          localizedPage.on('pageerror', error => errors.push(error.message));
          await observeCanvasLabels(localizedPage);
          await localizedPage.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:localized}));
          await localizedPage.goto('http://lixity.test/');
          await localizedPage.locator('#style-tab-dimensions').click();
          const dimensions = localizedPage.locator('#dimensions');
          assert.equal(await dimensions.locator('#dim-regularization').isVisible(), true);
          assert.ok((await dimensions.locator('#dim-regularization').textContent()).includes('λ'));
          assert.ok((await dimensions.locator('.dim-guide').textContent()).length > 50);
          const legend = dimensions.locator('#dim-legend');
          assert.equal(await legend.locator('li').count(), 3);
          assert.equal(await legend.textContent().then(text => text.includes('dim_legend_')), false,
            'Every language has readable chapter, cutoff and selection labels');
          assert.ok((await dimensions.locator('#dim-legend-note').textContent()).includes('FDR'));
          assert.ok((await dimensions.locator('.dim-coverage').textContent()).includes('3 / 3'));
          await localizedPage.locator('#dim-chapter-select').selectOption('2');
          assert.equal(await localizedPage.locator('#dim-selection').getAttribute('data-chapter'), '2');
          const row = localizedPage.locator('#dim-scores tbody tr').nth(1);
          assert.deepEqual(await localizedPage.locator('#dim-selection dd').allTextContents(), await row.locator('td.num').allTextContents());
          const measuredAxes = await localizedPage.locator('#dim-3d-canvas').evaluate(element => JSON.parse(element.getAttribute('data-dim3d')).axes);
          const meanings = await localizedPage.locator('#dim-selection .dim-axis-meaning').allTextContents();
          measuredAxes.forEach((axis, index) => {
            if (axis.pos) assert.ok(meanings[index].includes('+ ' + axis.pos));
            if (axis.neg) assert.ok(meanings[index].includes('− ' + axis.neg));
          });
          assert.ok((await localizedPage.locator('#dim-selection').textContent()).includes(await row.locator('td').last().textContent()));
          const spatial = await localizedPage.locator('#dim-3d-canvas').evaluate(element => element.toDataURL());
          const layout = await dimensions.evaluate(element => {
            const box = selector => {
              const {x,y,width,height} = element.querySelector(selector).getBoundingClientRect();
              return {x,y,width,height};
            };
            return {panel: element.getBoundingClientRect().width, plot: box('.dim-3d-box'),
              inspector: box('.dim-selection-panel'), cards: box('.dim-cards-col'), scores: box('.dim-score-wrap')};
          });
          if (width === 1440) {
            assert.ok(layout.inspector.x >= layout.plot.x + layout.plot.width,
              'Chapter inspector must sit beside the desktop plot: ' + JSON.stringify(layout));
            assert.ok(Math.abs(layout.inspector.y - layout.plot.y) <= 1, JSON.stringify(layout));
          } else {
            assert.ok(layout.inspector.y >= layout.plot.y + layout.plot.height, JSON.stringify(layout));
          }
          assert.ok(layout.cards.y >= Math.max(layout.plot.y + layout.plot.height,
            layout.inspector.y + layout.inspector.height), JSON.stringify(layout));
          assert.ok(Math.abs(layout.scores.width - layout.panel) <= 2,
            'Chapter scores must use the panel width: ' + JSON.stringify(layout));
          assert.ok(layout.scores.y >= layout.cards.y + layout.cards.height, JSON.stringify(layout));
          await checkCanvasLabels(localizedPage);
          await localizedPage.locator('#dim-projection').selectOption('d1-d2');
          await checkCanvasLabels(localizedPage);
          await localizedPage.locator('#dim-3d-canvas').screenshot({path:path.join(artifacts, `${language}-${width}-canvas.png`)});
          assert.notEqual(await localizedPage.locator('#dim-3d-canvas').evaluate(element => element.toDataURL()), spatial);
          assert.equal(await localizedPage.locator('#dim-ctl-left').isDisabled(), true);
          await localizedPage.locator('#dim-expert summary').click();
          const coefficients = await localizedPage.locator('#dim-expert td.num').allTextContents();
          assert.ok(coefficients.length > 0 && coefficients.every(value => /^[+-]?\d+[.,]\d{3}$/.test(value)));
          assert.equal(await localizedPage.locator('#dim-expert').evaluate(element => element.textContent.includes('dim_')), false);
          await localizedPage.locator('#dim-expert summary').click();
          assert.ok(await localizedPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
          await dimensions.evaluate(element => {
            const toolbar = document.querySelector('.toolbar');
            window.scrollTo({top:scrollY+element.getBoundingClientRect().top-(toolbar?.offsetHeight||0)-12, behavior:'instant'});
          });
          await settledScreenshot(localizedPage, `${language}-${width}-overview.png`);
          // The same decision legend is usable with the two-chapter limit,
          // independent of any optional PCA view.
          const pairPage = await browser.newPage({viewport:{width,height:1000}, reducedMotion:'reduce'});
          try {
            await pairPage.route('http://lixity.test/**', route => route.fulfill({contentType:'text/html', body:pairs[language]}));
            await pairPage.goto('http://lixity.test/');
            await pairPage.locator('#style-tab-bands').click();
            assert.equal(await pairPage.locator('#style-small-sample').isVisible(), true);
            const disclosure = pairPage.locator('#style-decision-legend');
            assert.equal(await disclosure.getAttribute('open'), null);
            await disclosure.locator('summary').click();
            assert.equal(await disclosure.locator('li').count(), 4);
            assert.ok((await disclosure.textContent()).includes('FDR') || (await disclosure.textContent()).includes('BH'));
            assert.equal(await disclosure.evaluate(element => element.scrollWidth <= element.clientWidth), true);
            assert.equal(await pairPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
            await pairPage.locator('#bands').screenshot({path:path.join(artifacts, `${language}-${width}-decision-legend.png`)});
          } finally { await pairPage.close(); }
          if (width === 320) {
            await localizedPage.locator('.dim-selection-panel').evaluate(element => {
              const toolbar = document.querySelector('.toolbar');
              window.scrollTo({top:scrollY+element.getBoundingClientRect().top-(toolbar?.offsetHeight||0)-12, behavior:'instant'});
            });
            await settledScreenshot(localizedPage, `${language}-${width}-selection.png`);
          }
        } finally { await localizedPage.close(); }
      });
    }
  }
  // Final visual evidence uses the unmodified chart and matching score table.
  await page.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: original}));
  await page.goto('http://lixity.test/');
  await page.locator('#style-tab-dimensions').click();
  await page.locator('#dimensions').evaluate(element => window.scrollTo({top:scrollY+element.getBoundingClientRect().top-(document.querySelector('.toolbar')?.offsetHeight||0)-12,behavior:'instant'}));
  await settledScreenshot(page, 'mobile.png');
  await page.setViewportSize({width:1280,height:900});
  await page.locator('#dimensions').evaluate(element => window.scrollTo({top:scrollY+element.getBoundingClientRect().top-(document.querySelector('.toolbar')?.offsetHeight||0)-12,behavior:'instant'}));
  await settledScreenshot(page, 'desktop.png');
  await check('console has no runtime errors', () => assert.deepEqual(errors, []));
  console.log(JSON.stringify({results,artifacts}, null, 2));
  process.exitCode = results.some(result => !result.passed) ? 1 : 0;
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
