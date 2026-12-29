const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {launchChromium} = require('./browser_tools.cjs');

const viewport = {width: 1200, height: 630};
const designTokens = fs.readFileSync(
  path.join(__dirname, '../src/lixity/ui/assets/design-tokens.css'), 'utf8',
);
const template = `<!doctype html>
<meta charset="utf-8">
<style>
  ${designTokens}
  * { box-sizing: border-box; }
  body {
    margin: 0;
    height: 100vh;
    display: grid;
    grid-template-columns: minmax(0, 434px) minmax(0, 1fr);
    align-items: center;
    gap: 42px;
    padding: 68px 58px;
    background: radial-gradient(ellipse at 86% 49%, #293960, #111b32 62%, #101726);
    color: #f5f7ff;
    font: 28px/1.2 system-ui, sans-serif;
  }
  .brand { display: flex; align-items: center; gap: 14px; font-size: 32px; font-weight: 650; }
  .brand img { width: 46px; height: 46px; }
  h1 {
    margin: 32px 0 0;
    font: 500 61px/1.06 Georgia, "Noto Serif", serif;
    letter-spacing: -.035em;
    overflow-wrap: anywhere;
    text-wrap: pretty;
  }
  .workspace {
    display: block;
    width: 100%;
    border: 1px solid #8797c3;
    border-radius: 12px;
    box-shadow: 0 20px 50px #0a1025b3;
  }
  .subtitle { display: none; }
  body:not(.illustrated) .subtitle:not(:empty) {
    display: block;
    margin: 22px 0 0;
    color: #e6ca90;
    font: 650 29px/1.26 system-ui, sans-serif;
    text-wrap: balance;
  }
  body:not(.illustrated) .text:has(.subtitle:not(:empty)) h1 { text-wrap: balance; }
  .illustrated {
    color-scheme: light;
    color: var(--fg);
    background: var(--bg-light);
    grid-template-columns: 44% minmax(0, 1fr);
    padding: 0;
    gap: 0;
  }
  .illustrated .text {
    display: flex;
    flex-direction: column;
    justify-content: center;
    min-height: 100%;
    padding: 70px 38px 70px 60px;
  }
  .illustrated .brand { font-size: 41px; font-weight: 720; letter-spacing: -.035em; }
  .illustrated .brand img { width: 58px; height: 58px; }
  .illustrated h1 { margin-top: 40px; font-size: 68px; line-height: 1.04; }
  .illustrated .subtitle {
    display: block;
    margin: 22px 0 0;
    color: var(--accent);
    font: 650 25px/1.26 system-ui, sans-serif;
  }
  .illustrated .workspace {
    height: 100vh;
    object-fit: cover;
    border: 0;
    border-radius: 0;
    box-shadow: none;
  }
</style>
<div class="text"><div class="brand"><img alt="">Lixity</div><h1></h1><p class="subtitle"></p></div>
<img class="workspace" alt="">
`;

function dataUrl(file, type) {
  return `data:${type};base64,${fs.readFileSync(file).toString('base64')}`;
}

async function main() {
  const {mark, jobs} = JSON.parse(fs.readFileSync(0, 'utf8'));
  const browser = await launchChromium();
  try {
    const page = await browser.newPage({viewport, deviceScaleFactor: 1});
    await page.setContent(template);
    const logo = dataUrl(mark, 'image/svg+xml');
    for (const {language, headline, screenshot, illustration, subtitle, output} of jobs) {
      const illustrated = Boolean(illustration);
      assert.ok(!illustrated || subtitle, 'Illustrated covers need a localized subtitle');
      const issue = await page.evaluate(async ({language, headline, logo, artwork, illustrated, subtitle}) => {
        document.documentElement.lang = language;
        document.body.classList.toggle('illustrated', illustrated);
        document.querySelector('h1').textContent = headline;
        document.querySelector('.subtitle').textContent = subtitle || '';
        const images = [...document.images];
        [images[0].src, images[1].src] = [logo, artwork];
        await Promise.all([document.fonts.ready, ...images.map(img => img.decode())]);
        const media = images[1];
        const frame = media.getBoundingClientRect();
        // Object-fit: cover can scale a wide illustration to match height.
        // Check the drawn scale, rather than only the cropped box.
        const scale = Math.max(frame.width / media.naturalWidth, frame.height / media.naturalHeight);
        if (!Number.isFinite(scale) || scale > 1) return 'Artwork would be upscaled';
        const content = illustrated
          ? document.querySelectorAll('.text > *')
          : document.body.children;
        const contentFits = [...content].every(element => {
          const box = element.getBoundingClientRect();
          return box.top >= 60 && box.bottom <= innerHeight - 60 &&
            box.left >= 54 && box.right <= innerWidth - 54 && element.scrollWidth <= box.width + 1;
        });
        return contentFits ? '' : 'Text or artwork exceeds its safe area';
      }, {language, headline, logo, illustrated, subtitle, artwork: dataUrl(illustration || screenshot, 'image/png')});
      assert.equal(issue, '', `${language} card: ${issue}`);
      await page.screenshot({path: output, animations: 'disabled'});
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
