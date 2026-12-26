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
  body { margin: 0; background: #f7f3e7; color: #182832; }
  main { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); height: 675px; }
  .copy { padding: 38px 44px; min-width: 0; }
  h1 { font: 700 53px/.98 Georgia, serif; margin: 0 0 16px; }
  .sub { margin: 0 0 22px; color: #405452; font: 23px system-ui; }
  section { border-top: 1px solid #afa78e; padding: 16px 0 18px; }
  h2 { color: #185852; font: 700 18px system-ui; margin: 0 0 9px; }
  .example { font: 33px/1.2 Georgia, serif; margin: 0; }
  mark { background: #f9df97; color: inherit; padding: 0 3px; border-radius: 3px; }
  footer { font: 600 19px system-ui; color: #405452; margin-top: 14px; }
  .art { width: 100%; height: 100%; min-width: 0; object-fit: cover; object-position: center; }
  </style><main><div class="copy"><h1>A joke or a<br>ghost story?</h1>
  <p class="sub"></p>
  <section><h2>ONE SENTENCE · COMMA</h2><p class="example" data-version="A"></p></section>
  <section><h2>TWO SENTENCES · FULL STOP</h2><p class="example" data-version="B"></p></section>
  <footer>Read both aloud. Where does the surprise land?</footer></div>
  <img class="art" alt="An empty chair at a tea table set with almond cake"></main></html>`;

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
    // Keep the actual exercise, counts and active editor text. The standalone
    // crop leaves out the link back and the unused space for continued writing.
    const screenshot = await card.screenshot({animations: 'disabled', style: `
      #input { height: 5.5rem; min-height: 0; resize: none; }
      #revision-next { display: none; }
    `});
    await page.setViewportSize({width: 1200, height: 675});
    await page.setContent(diagram);
    const art = await fs.readFile(path.join(output, 'sentence-rhythm-tea-illustration.jpg'));
    await page.evaluate(async ({variants, art}) => {
      const image = document.querySelector('.art');
      image.src = 'data:image/jpeg;base64,' + art;
      await image.decode();
      document.querySelector('.sub').textContent = `Same ${variants.A.words} words. Where would you pause?`;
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
    }, {variants: versions, art: art.toString('base64')});
    const diagramFits = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector('footer').getBoundingClientRect().bottom <= innerHeight - 24 &&
      [...document.querySelectorAll('.example')].every(line => line.scrollWidth <= line.clientWidth));
    assert.ok(diagramFits, 'Diagram content exceeds its canvas');
    const figure = await page.screenshot({animations: 'disabled'});
    await fs.writeFile(path.join(output, 'sentence-rhythm-workshop-en.png'), screenshot);
    await fs.writeFile(path.join(output, 'sentence-rhythm-reveal-en.png'), figure);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
