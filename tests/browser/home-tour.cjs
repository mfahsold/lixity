// Exercise actual media decoding, localized captions and deliberate playback.
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {expect} = require(require('node:path').join(playwrightModule, 'test'));
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {stagePages} = require('./support/staged-pages.cjs');
const timeline = require('../../docs/videos/product-tour-timing.json');
const localizedTimeline = require('../../docs/videos/product-tour-localized-timing.json');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-home-tour-'));
const captureScreenshots = process.env.LIXITY_BROWSER_CAPTURE === '1';
const assetCache = new Map();
const UNCACHED_EXTENSIONS = new Set(['.mp4', '.webm']);
function readCachedAsset(file) {
  const ext = path.extname(file);
  if (UNCACHED_EXTENSIONS.has(ext)) return fs.readFileSync(file);
  let bytes = assetCache.get(file);
  if (!bytes) {
    bytes = fs.readFileSync(file);
    assetCache.set(file, bytes);
  }
  return bytes;
}
const root = stagePages();
const sceneStarts = timeline.scenes.map(scene => scene.start);
const localizedStarts = localizedTimeline.scenes.map(scene => scene.start);
const reviewTimes = localizedTimeline.scenes.flatMap(({start, end}) => [start + .12, (start + end) / 2, end - .12]);
const routePages = context => context.route('https://tour.test/**', route => {
  const name = new URL(route.request().url()).pathname.slice(1) || 'index.html';
  const file = path.resolve(root, name);
  assert.ok(file.startsWith(root + path.sep));
  const bytes = readCachedAsset(file);
  const range = /^bytes=(\d+)-(\d*)$/.exec(route.request().headers().range || '');
  const start = range ? Number(range[1]) : 0;
  const end = range && range[2] ? Math.min(Number(range[2]), bytes.length - 1) : bytes.length - 1;
  return route.fulfill({status: range ? 206 : 200,
    headers: {'Accept-Ranges': 'bytes', ...(range ? {'Content-Range': `bytes ${start}-${end}/${bytes.length}`} : {})},
    body: bytes.subarray(start, end + 1), contentType: {
    '.html':'text/html', '.js':'text/javascript', '.css':'text/css', '.png':'image/png',
    '.mp4':'video/mp4', '.webm':'video/webm', '.webp':'image/webp', '.json':'application/json',
    '.vtt':'text/vtt; charset=utf-8',
  }[path.extname(file)] || 'application/octet-stream'});
});

(async () => {
  const browser = await launchChromium();
  try {
    const runWidth = async width => {
      const context = await browser.newContext({viewport: {width, height: 950}, reducedMotion: 'reduce'});
      await context.addInitScript(() => {
        Object.defineProperty(navigator, 'clipboard', {value: {writeText: async url => {
          if (window.denyTourClipboard) throw new DOMException('Denied', 'NotAllowedError');
          window.copiedTour = url;
        }}});
        Object.defineProperty(navigator, 'share', {value: async data => {
          if (window.cancelTourShare) throw new DOMException('Cancelled', 'AbortError');
          window.sharedTour = data;
        }});
        Object.defineProperty(navigator, 'canShare', {value: () => true});
      });
      await routePages(context);
      const page = await context.newPage();
      const errors = []; page.on('pageerror', e => errors.push(e.message));
      try {
      if (width === 1440) {
        for (const [viewportWidth, height] of [[320, 480], [390, 844], [768, 1024], [844, 390], [1024, 768], [1440, 900], [2560, 1440]]) {
          await page.setViewportSize({width: viewportWidth, height});
          for (const locale of ['en', 'de', 'es', 'fr', 'it', 'nl', 'pt']) {
            await page.goto('https://tour.test/' + (locale === 'en' ? '' : 'index-' + locale + '.html'));
            for (const size of ['', '200%']) {
              const clipped = await page.evaluate(fontSize => {
                const root = document.documentElement;
                root.style.fontSize = fontSize;
                return [...document.querySelectorAll('.site-nav a, .hero-cta a, .language-picker summary')]
                  .filter(control => control.scrollWidth > control.clientWidth + 1 ||
                    control.getBoundingClientRect().right > root.clientWidth + 1)
                  .map(control => control.textContent)
                  .concat(root.scrollWidth > root.clientWidth + 1 ? ['page overflow'] : []);
              }, size);
              assert.deepEqual(clipped, [], `${locale} at ${viewportWidth}×${height}, ${size || '100%'} text`);
            }
          }
        }
        await page.setViewportSize({width, height: 950});
      }
      await page.goto('https://tour.test/index-de.html');
      await expect(page.locator('.hero-film #examples')).toHaveAttribute('href', '#product-tour-preview');
      await expect(page.locator('.tour-explore')).toHaveAttribute('href', 'guides/first-look-de.html#quittung');
      await expect(page.locator('#example-cta')).toHaveAttribute('href', 'demo/de/report.html');
      const sharePanel = page.locator('#tour-share');
      await sharePanel.locator('summary').click();
      const permalink = 'https://lixity.de/index-de.html#product-tour-preview';
      await expect(sharePanel.locator('[data-share-link]')).toHaveAttribute('href', permalink);
      await expect(sharePanel.locator('a[download][hreflang="de"]')).toHaveCount(4);
      await expect(sharePanel.locator('a[href^="videos/social-hook-9x16-de.mp4?"]')).toBeVisible();
      await expect(sharePanel.locator('a[href^="assets/brand/share-card-de.png?"]')).toBeVisible();
      const shareStatus = sharePanel.getByRole('status');
      await sharePanel.getByRole('button', {name: 'Link kopieren'}).press('Enter');
      await expect(shareStatus).toHaveText('Link zum Rundgang kopiert.');
      assert.equal(await page.evaluate(() => window.copiedTour), permalink);
      await sharePanel.getByRole('button', {name: 'Link teilen'}).click();
      assert.deepEqual(await page.evaluate(() => window.sharedTour), {title: await page.title(), url: permalink});
      await page.evaluate(() => { window.cancelTourShare = true; window.denyTourClipboard = true; });
      await sharePanel.getByRole('button', {name: 'Link teilen'}).click();
      await expect(shareStatus).toBeEmpty();
      await sharePanel.getByRole('button', {name: 'Link kopieren'}).click();
      await expect(shareStatus).toHaveText('Den Link zum Rundgang öffnen und die Adresse aus dem Browser kopieren.');
      await expect(sharePanel.locator('[data-share-link]')).toBeVisible();
      await sharePanel.locator('summary').click();
      await expect(page.locator('#intro-title br')).toHaveCount(0);
      assert.equal(await page.locator('#intro-title').evaluate(node => getComputedStyle(node).hyphens), 'manual',
        'The headline keeps whole words when it wraps');
      const video = page.locator('#product-tour');
      await expect(page.locator('main video')).toHaveCount(1);
      assert.deepEqual(await page.locator('#tour-transcript li').evaluateAll(nodes =>
        nodes.map(node => Number(node.dataset.start))), localizedStarts,
      'Caption boundaries match the edited timeline');
      await video.scrollIntoViewIfNeeded();
      await page.waitForTimeout(700);
      assert.ok(await video.evaluate(v => v.paused && v.currentTime === 0), 'Reduced motion never autoplays');
      const button = page.locator('.tour-toggle');
      await button.press('Space');
      await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(.2);
      await expect(button).toHaveText('Rundgang pausieren');
      await expect(button).toBeFocused();
      await button.press('Space');
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      await video.evaluate((v, start) => { v.currentTime = start + 1; }, localizedStarts[3]);
      await expect(page.locator('.tour-caption')).toHaveText(await page.locator('#tour-transcript li').nth(3).textContent());
      await expect.poll(() => video.evaluate(v => ({seeking:v.seeking, ready:v.readyState}))).toEqual({seeking:false, ready:4});
      await expect(page.locator('.tour-caption')).toBeVisible();
      await page.locator('#tour-transcript summary').click();
      await expect(page.locator('#tour-transcript li')).toHaveCount(localizedStarts.length);
      await page.locator('#tour-transcript summary').click();
      if (captureScreenshots) {
        await page.locator('.product-tour').screenshot({path: path.join(artifacts, `tour-${width}.png`)});
      }
      const caption = await page.locator('.tour-caption').boundingBox();
      const frame = await video.boundingBox();
      assert.ok(caption.x >= frame.x && caption.x + caption.width <= frame.x + frame.width + 1 &&
        caption.y >= frame.y + frame.height - 1, 'The caption leaves the entire picture visible');
      const enlarged = await page.locator('.tour-screen').evaluate(screen => {
        const root = document.documentElement;
        const previous = root.style.fontSize;
        root.style.fontSize = '200%';
        try {
          const frame = screen.querySelector('video').getBoundingClientRect();
          const caption = screen.querySelector('.tour-caption').getBoundingClientRect();
          return caption.top >= frame.bottom - 1 && caption.bottom <= screen.getBoundingClientRect().bottom + 1;
        } finally {
          root.style.fontSize = previous;
        }
      });
      assert.ok(enlarged, 'At 200% text size the complete caption fits below the video');
      if (process.argv.includes('--review-frames')) {
        for (const time of reviewTimes) {
          await video.evaluate((node, seconds) => { node.currentTime = seconds; }, time);
          await expect.poll(() => video.evaluate(node => !node.seeking && node.readyState >= 2)).toBe(true);
          const cue = localizedStarts.findLastIndex(start => start <= time);
          await expect(page.locator('.tour-caption')).toHaveText(await page.locator('#tour-transcript li').nth(cue).textContent());
          await page.locator('.tour-screen').screenshot({path: path.join(artifacts, `review-${width}-${time}s.png`)});
        }
      }
      await button.click();
      await page.locator('#impressum').scrollIntoViewIfNeeded();
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      await video.scrollIntoViewIfNeeded();
      await page.waitForTimeout(500);
      assert.ok(await video.evaluate(v => v.paused), 'A pause is not undone on re-entry');
      // A fresh, unrestricted visit can autoplay once, but respects later pause.
      await page.emulateMedia({reducedMotion: 'no-preference'});
      await page.goto('https://tour.test/');
      await video.scrollIntoViewIfNeeded();
      await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(.2);
      await video.evaluate((v, start) => { v.currentTime = start + 1; }, sceneStarts[1]);
      await expect.poll(() => video.evaluate(v => ({seeking:v.seeking, ready:v.readyState}))).toEqual({seeking:false, ready:4});
      await expect(page.locator('.tour-caption')).toHaveText(await page.locator('#tour-transcript li').nth(1).textContent());
      assert.ok(await page.locator('.tour-caption span').evaluateAll(nodes =>
        nodes.every(node => getComputedStyle(node).visibility === 'visible')),
      'The complete caption remains readable while the video moves');
      await page.emulateMedia({reducedMotion: 'reduce'});
      // Media-query changes are asynchronous; a fully visible caption alone can
      // precede the pause handler, letting Chromium coalesce the next preference.
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      await expect(button).toHaveText('Play tour');
      await expect.poll(() => page.locator('.tour-caption span').evaluateAll(nodes =>
        nodes.every(node => getComputedStyle(node).visibility === 'visible'))).toBe(true);
      // Reduced motion stops automatic playback, but an explicit choice can play.
      const reducedStart = await video.evaluate(v => v.currentTime);
      await button.click();
      await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(reducedStart + .1);
      await expect(button).toHaveText('Pause tour');
      await expect.poll(() => page.locator('.tour-caption span').evaluateAll(nodes =>
        nodes.every(node => getComputedStyle(node).visibility === 'visible'))).toBe(true);
      await button.click();
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      // Rapid media changes can be coalesced; none may undo an intentional pause.
      await page.emulateMedia({reducedMotion: 'no-preference'});
      await page.emulateMedia({reducedMotion: 'reduce'});
      await page.emulateMedia({reducedMotion: 'no-preference'});
      await page.evaluate(() => new Promise(resolve =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))));
      assert.ok(await video.evaluate(v => v.paused), 'Preference changes never resume an intentional pause');
      await button.click();
      await expect.poll(() => video.evaluate(v => v.paused)).toBe(false);
      await button.click();
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      // Exercise real source exhaustion, not an invented media-element event.
      const tourSources = url => /\/videos\/product-tour(?:-portrait)?\.(mp4|webm)$/.test(url.pathname);
      await page.route(tourSources, route => route.abort());
      await page.goto('https://tour.test/');
      await page.locator('#product-tour-preview').scrollIntoViewIfNeeded();
      await expect(page.locator('.tour-error')).toBeVisible();
      await expect(video).toBeHidden();
      await expect(page.locator('.tour-caption')).toBeHidden();
      const walkthrough = page.locator('#tour-transcript summary');
      await walkthrough.press('Enter');
      await expect(walkthrough).toBeFocused();
      const cueList = page.locator('#tour-transcript li');
      await expect(cueList).toHaveCount(sceneStarts.length);
      await expect(cueList.nth(1)).toBeVisible();
      await expect(cueList.nth(1)).toContainText(/22 function words.*31-word sentence/);
      await expect(cueList.nth(2)).toContainText('Written manually');
      await page.unroute(tourSources);
      const unavailable = width === 390 ? 'product-tour-portrait.mp4' : 'product-tour.mp4';
      await page.route(url => url.pathname.endsWith(`/videos/${unavailable}`), route => route.abort());
      await page.goto('https://tour.test/');
      await video.scrollIntoViewIfNeeded();
      await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(.2);
      const fallback = await video.evaluate(v => new URL(v.currentSrc).pathname);
      assert.match(fallback, width === 390 ? /\/product-tour\.(mp4|webm)$/ : /\/product-tour\.webm$/,
        `Playback continues when ${unavailable} fails`);
      await expect(page.locator('.tour-error')).toBeHidden();
      await page.unroute(url => url.pathname.endsWith(`/videos/${unavailable}`));
      // Save-Data suppresses autoplay even without reduced motion.
      await page.addInitScript(() => {
        Object.defineProperty(navigator, 'connection', {configurable: true, get: () => ({saveData: true})});
      });
      await page.goto('https://tour.test/');
      await video.scrollIntoViewIfNeeded();
      await page.waitForTimeout(500);
      assert.ok(await video.evaluate(v => v.paused && v.currentTime === 0), 'Save-Data never autoplays');
      // Visibility change pauses active playback; reaching ended resets the toggle and allows replay.
      await button.click();
      await expect.poll(() => video.evaluate(v => !v.paused && v.currentTime > .1)).toBe(true);
      await page.evaluate(() => {
        Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
        document.dispatchEvent(new Event('visibilitychange'));
      });
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      await page.evaluate(() => {
        Object.defineProperty(document, 'hidden', {configurable: true, get: () => false});
      });
      await video.evaluate((v, duration) => { v.currentTime = duration - .15; }, timeline.duration);
      await button.click();
      await expect.poll(() => video.evaluate(v => v.ended), {timeout: 15000}).toBe(true);
      await expect(button).toHaveText('Play tour');
      await expect(page.locator('.tour-caption')).toHaveText(await page.locator('#tour-transcript li').last().textContent());
      await button.click();
      await expect.poll(() => video.evaluate(v => !v.paused && v.currentTime < 2)).toBe(true);
      await button.click();
      await expect.poll(() => video.evaluate(v => v.paused), {timeout: 15000}).toBe(true);
      // Rotating from portrait to landscape after playback keeps video height bounded.
      if (width === 390) {
        await page.setViewportSize({width: 1440, height: 950});
        const rotated = await video.evaluate(v => ({
          height: v.getBoundingClientRect().height,
          overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
        }));
        assert.ok(!rotated.overflow && rotated.height <= 950 * .8 + 2,
          `Rotated portrait video stays bounded in landscape (${rotated.height}px)`);
        await page.setViewportSize({width, height: 950});
      }
      // Check the decoded recording and caption timeline for every language.
      await page.emulateMedia({reducedMotion: 'reduce'});
      for (const language of ['en', 'de', 'fr', 'es', 'it', 'pt', 'nl']) {
        await page.goto('https://tour.test/' + (language === 'en' ? 'index.html' : `index-${language}.html`));
        await video.scrollIntoViewIfNeeded();
        await button.click();
        await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(.1);
        await button.click();
        await expect.poll(() => video.evaluate(v => v.paused)).toBe(true);
        const expected = language === 'en' ? timeline : localizedTimeline;
        const videoName = language === 'en' ? 'product-tour' : `product-tour-${language}`;
        const filename = await video.evaluate(v => new URL(v.currentSrc).pathname.split('/').pop());
        if (language === 'en') assert.match(filename, /^product-tour(?:-portrait)?\.(?:mp4|webm)$/);
        else assert.equal(filename, `${videoName}.mp4`);
        assert.ok(Math.abs(await video.evaluate(v => v.duration) - expected.duration) <= .04,
          'The complete tour must decode to its declared duration');
        const cues = await page.locator('#tour-transcript li').evaluateAll(nodes =>
          nodes.map(node => ({start: Number(node.dataset.start), text: node.textContent})));
        assert.deepEqual(cues.map(cue => cue.start), expected.scenes.map(scene => scene.start));
        for (const cue of cues) {
          await video.evaluate((v, start) => { v.currentTime = start + .12; }, cue.start);
          await expect.poll(() => video.evaluate(v => v.seeking)).toBe(false);
          await expect(page.locator('.tour-caption')).toHaveText(cue.text);
          const captionBox = await page.locator('.tour-caption').boundingBox();
          const videoBox = await video.boundingBox();
          assert.ok(captionBox && captionBox.x >= videoBox.x - 1 &&
            captionBox.x + captionBox.width <= videoBox.x + videoBox.width + 1,
          `The ${language} caption must stay within the ${width}px frame`);
        }
        const fitsAt200 = await page.locator('.tour-screen').evaluate(screen => {
          const root = document.documentElement;
          const previous = root.style.fontSize;
          root.style.fontSize = '200%';
          try {
            const frame = screen.querySelector('video').getBoundingClientRect();
            const caption = screen.querySelector('.tour-caption').getBoundingClientRect();
            return caption.top >= frame.bottom - 1 && caption.bottom <= screen.getBoundingClientRect().bottom + 1;
          } finally {
            root.style.fontSize = previous;
          }
        });
        assert.ok(fitsAt200, `At 200% text size the ${language} caption fits below the video at ${width}px`);
      }
      assert.deepEqual(errors, []);
      if (width === 1440) {
        for (const [viewportWidth, viewportHeight] of [[320, 568], [390, 640], [820, 1180], [1056, 900], [1440, 950], [2560, 1440]]) {
          await page.setViewportSize({width: viewportWidth, height: viewportHeight});
          const {available, player, verticalGap, overflowing} = await page.locator('.home-film').evaluate(section => {
            const style = getComputedStyle(section);
            const intro = section.querySelector('.film-intro').getBoundingClientRect();
            const figure = section.querySelector('.product-tour');
            const box = figure.querySelector('.tour-screen').getBoundingClientRect();
            return {
              available: section.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight),
              player: box.width,
              verticalGap: box.top - intro.bottom,
              overflowing: document.documentElement.scrollWidth > document.documentElement.clientWidth ||
                figure.scrollWidth > figure.clientWidth,
            };
          });
          const size = `${viewportWidth}×${viewportHeight}`;
          assert.ok(!overflowing && player <= available + 1, `Tour fits at ${size}`);
          assert.ok(verticalGap > 0, `Player follows its heading at ${size}`);
          if (viewportWidth >= viewportHeight) {
            assert.ok(player >= Math.min(available, viewportHeight * .8 * 1.6) - 12,
              `Landscape video uses the available width within its height budget at ${size}`);
          } else {
            assert.ok(player >= Math.min(available, 34 * 16) - 12,
              `Portrait video uses the available width up to its reading size at ${size}`);
          }
        }
      }
      } catch (error) {
        await page.screenshot({path: path.join(artifacts, `failure-tour-${width}.png`)}).catch(() => {});
        throw error;
      } finally {
        await context.close();
      }
    };
    const runNoScripts = async () => {
      const noScripts = await browser.newContext({javaScriptEnabled: false, viewport: {width: 390, height: 844}});
      await routePages(noScripts);
      const plainPage = await noScripts.newPage();
      try {
        await plainPage.goto('https://tour.test/index-de.html?utm_source=ignored#tour-share');
        const plainShare = plainPage.locator('#tour-share');
        await plainShare.locator('summary').press('Enter');
        await expect(plainShare.locator('[data-share-link]')).toBeVisible();
        await expect(plainShare.locator('[data-share-link]')).toHaveAttribute('href',
          'https://lixity.de/index-de.html#product-tour-preview');
        await expect(plainShare.locator('[data-share-copy]')).toBeHidden();
        await expect(plainShare.locator('[data-share-native]')).toBeHidden();
        await expect(plainShare.locator('a[download]').first()).toBeVisible();
      } catch (error) {
        await plainPage.screenshot({path: path.join(artifacts, 'failure-noscripts.png')}).catch(() => {});
        throw error;
      } finally {
        await noScripts.close();
      }
    };
    await Promise.all([runWidth(1440), runWidth(390), runNoScripts()]);
    console.log(`Homepage tours: ${timeline.duration}s English and ${localizedTimeline.duration}s localized playback, aligned captions in seven languages, responsive sharing and fallback passed. Screenshots: ${artifacts}`);
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode=1; });
