const assert = require('node:assert/strict');
const fs = require('node:fs');
const {launchChromium} = require('./browser_tools.cjs');

const viewport = {width: 1200, height: 630};
const template = `<!doctype html>
<meta charset="utf-8">
<style>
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
</style>
<div class="text"><div class="brand"><img alt="">Lixity</div><h1></h1></div>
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
    for (const {language, headline, screenshot, output} of jobs) {
      const fits = await page.evaluate(async ({language, headline, logo, workspace}) => {
        document.documentElement.lang = language;
        document.querySelector('h1').textContent = headline;
        const images = [...document.images];
        [images[0].src, images[1].src] = [logo, workspace];
        await Promise.all([document.fonts.ready, ...images.map(img => img.decode())]);
        return [...document.body.children].every(element => {
          const box = element.getBoundingClientRect();
          return box.top >= 60 && box.bottom <= innerHeight - 60 &&
            box.left >= 54 && box.right <= innerWidth - 54 && element.scrollWidth <= box.width + 1;
        });
      }, {language, headline, logo, workspace: dataUrl(screenshot, 'image/png')});
      assert.ok(fits, `Text and screenshot must fit inside the ${language} card`);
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
