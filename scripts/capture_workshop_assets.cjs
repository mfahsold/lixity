// Reviewed English sentence-rhythm workshop still and its explanatory diagram.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {launchChromium} = require('./browser_tools.cjs');
const {stagePages} = require('../tests/browser/support/staged-pages.cjs');

const output = path.join(__dirname, '../docs/assets/writing');
const origin = 'http://lixity.test';
const diagram = `<!doctype html><html lang="en"><meta charset="utf-8"><style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #f7f3e7; color: #182832; font: 24px Georgia, serif; }
  main { padding: 38px 56px; min-height: 675px; border-top: 12px solid #185852; }
  h1 { font-size: 54px; margin: 0 0 10px; }
  .sub { margin: 0 0 24px; color: #405452; font: 22px system-ui; }
  section { background: #fffdf6; padding: 18px 24px; margin-bottom: 14px; border: 1px solid #d6d3bf; border-radius: 12px; }
  h2 { color: #185852; font: 700 19px system-ui; margin: 0 0 10px; }
  .example { font-size: 31px; margin: 0; line-height: 1.35; }
  .detail { font: 19px system-ui; margin: 8px 0 0; color: #405452; }
  mark { background: #f9df97; color: inherit; padding: 0 3px; border-radius: 3px; }
  footer { font: 19px system-ui; color: #405452; margin-top: 16px; }
  </style><main><h1>Where does the surprise land?</h1>
  <p class="sub"></p>
  <section><h2>A · COMMA · ONE SENTENCE</h2><p class="example" data-version="A"></p>
  <p class="detail">The unexpected time phrase stays inside the sentence.</p></section>
  <section><h2>B · FULL STOP · TWO SENTENCES</h2><p class="example" data-version="B"></p>
  <p class="detail">The first sentence can settle before the fragment adds the surprise.</p></section>
  <footer>Read both aloud. Which version gives the reveal its own beat?</footer></main></html>`;

async function main() {
  const site = stagePages();
  const browser = await launchChromium();
  try {
    const page = await browser.newPage({viewport: {width: 1200, height: 1000}, deviceScaleFactor: 2,
      colorScheme: 'light', reducedMotion: 'reduce', locale: 'en-GB'});
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin || route.request().method() !== 'GET') return route.abort();
      const file = path.resolve(site, '.' + decodeURIComponent(url.pathname));
      assert.ok(file.startsWith(site + path.sep));
      return route.fulfill({path: file});
    });
    await page.goto(origin + '/sandbox/index.html?lang=en&practice=en-rhythm&preset=en-rhythm-a&from=article');
    const versions = {};
    for (const version of ['A', 'B']) {
      await page.getByRole('button', {name: 'Load version ' + version}).click();
      versions[version] = {
        text: await page.locator('#input').inputValue(),
        words: Number(await page.locator('#k-words').innerText()),
        sentences: Number(await page.locator('#k-sents').innerText()),
      };
    }
    assert.ok(versions.A.text.includes('Sunday,') && versions.B.text.includes('Sunday. Even'));
    assert.equal(versions.A.words, versions.B.words);
    assert.deepEqual([versions.A.sentences, versions.B.sentences], [1, 2]);
    await page.evaluate(async () => {
      await document.fonts.ready;
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    await page.mouse.move(0, 0);
    const card = page.locator('.panel[aria-labelledby="editor-title"]');
    const box = await card.boundingBox();
    assert.ok(box && box.x >= 8 && box.y >= 8 && box.x + box.width + 8 <= 1200);
    // Keep the outside of all rounded corners, and enclose fractional edges.
    const x = Math.floor(box.x) - 8, y = Math.floor(box.y) - 8;
    const screenshot = await page.screenshot({fullPage: true, animations: 'disabled', clip: {
      x, y, width: Math.ceil(box.x + box.width) + 8 - x,
      height: Math.ceil(box.y + box.height) + 8 - y,
    }});
    await page.setViewportSize({width: 1200, height: 675});
    await page.setContent(diagram);
    await page.evaluate(async variants => {
      document.querySelector('.sub').textContent =
        `Same ${variants.A.words} words. One change to the sentence boundary.`;
      for (const [version, separator] of [['A', ','], ['B', '.']]) {
        const node = document.querySelector(`[data-version="${version}"]`);
        const text = variants[version].text;
        const split = text.indexOf(separator);
        node.append(text.slice(0, split));
        const mark = document.createElement('mark');
        mark.textContent = separator;
        node.append(mark);
        if (version === 'B') node.append(document.createElement('br'));
        node.append(version === 'B' ? text.slice(split + 1).trimStart() : text.slice(split + 1));
      }
      await document.fonts.ready;
    }, versions);
    const diagramFits = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector('main').getBoundingClientRect().bottom <= innerHeight);
    assert.ok(diagramFits, 'Diagram content exceeds its canvas');
    const figure = await page.screenshot({animations: 'disabled'});
    await fs.writeFile(path.join(output, 'sentence-rhythm-workshop-en.png'), screenshot);
    await fs.writeFile(path.join(output, 'sentence-rhythm-reveal-en.png'), figure);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
