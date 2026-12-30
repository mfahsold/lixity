const {launchChromium, launchFirefox} = require('../../scripts/browser_tools.cjs');
const {assertSelectGeometry} = require('./support/select-geometry.cjs');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const captures = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-toolbar-'));
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../..');
function dashboard(language) {
const fixture = spawnSync(process.env.PYTHON_BIN || path.join(root,'.venv/bin/python'), ['-c',
 'from dashboard_fixtures import full_dashboard; from lixity.server.constants import NATIVE_UI_ACTIONS; print(full_dashboard(NATIVE_UI_ACTIONS, language_key="' + language + '"))'],
 {cwd:root,env:{...process.env,PYTHONPATH:'src:tests'},encoding:'utf8',maxBuffer:8*1024*1024});
assert.equal(fixture.status,0,fixture.stderr);
return fixture.stdout;
}
function settleReader(page) {
  // The reader restores the passage in a frame after the toolbar changes height.
  return page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}
async function checkScrolledControls(page, width) {
  await page.locator('#manuscript-analysis-toggle').click();
  await page.locator('#chapters .ptext').nth(7).evaluate(node => node.scrollIntoView({block:'center', behavior:'instant'}));
  await settleReader(page);
  assert.ok(await page.evaluate(() => scrollY > 0), 'The reader is scrolled into the book');
  if (width > 600) {
    const gap = await page.evaluate(() => document.querySelector('.toolbar').getBoundingClientRect().top -
      document.getElementById('manuscript-reader-controls').getBoundingClientRect().bottom);
    assert.ok(Math.abs(gap) <= 1, 'No manuscript text shows between the pinned controls and search');
  }
  await page.locator('#reader-analysis-guide > summary').click();
  await settleReader(page);
  const guide = page.locator('#reader-analysis-guide .reader-settings-body');
  assert.ok(await guide.locator('.ctl.primary:visible').evaluate(button => {
    const box = button.getBoundingClientRect();
    return button.contains(document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2));
  }), `The guide opens with its primary action reachable at ${width}px`);
  await page.keyboard.press('Escape');
  await page.locator('#reader-analysis-options > summary').click();
  await settleReader(page);
  assert.ok(await page.locator('#filter-flags').evaluate(input => {
    const box = input.getBoundingClientRect();
    return document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2) === input;
  }), `The last reading option clears the toolbar edge at ${width}px`);
  if (width === 1440) {
    assert.ok(await page.locator('#reader-analysis-options .reader-settings-body').evaluate(body =>
      body.getBoundingClientRect().bottom <= document.querySelector('.toolbar').getBoundingClientRect().top),
    'The expanded legend ends above search');
    await page.keyboard.press('Escape');
    await page.setViewportSize({width:1100, height:720});
    await page.evaluate(() => {document.documentElement.style.fontSize = '200%';});
    await settleReader(page);
    await page.locator('#reader-settings > summary').click();
    await settleReader(page);
    assert.ok(await page.locator('#reader-settings .reader-settings-body').evaluate(body => {
      const box = body.getBoundingClientRect(), sidebar = document.querySelector('.workspace-shell').getBoundingClientRect();
      return box.left >= sidebar.right && box.right <= innerWidth &&
        body.contains(document.elementFromPoint(box.left + 8, box.top + 10));
    }), 'Enlarged reading settings clear the fixed sidebar and accept pointer input');
  }
}
(async()=>{
 const browser=await (process.argv.includes('--firefox') ? launchFirefox : launchChromium)();
 try {
  let html;
  const desktop = await browser.newPage();
  const phone = await browser.newPage({hasTouch:true, isMobile:browser.browserType().name() !== 'firefox'});
  for (const page of [desktop, phone]) {
    await page.route('http://lixity.test/**',r=>r.fulfill(r.request().url().endsWith('/manuscript-editor.js') ? {contentType:'application/javascript',body:fs.readFileSync(path.join(root,'src/lixity/ui/assets/manuscript-editor.js'),'utf8')} : r.request().url().includes('/api/') ? {json:{ok:true,records:[]}} : {contentType:'text/html',body:html}));
  }
  for(const language of ['de','en','fr','es','it','pt','nl']) {
  html=dashboard(language);
  for(const theme of ['light','dark']) {
  for (const view of [desktop, phone]) await view.emulateMedia({colorScheme:theme});
  // Geometry is theme-independent; retain both themes at every sampled width.
  // DE/EN cover all breakpoints; other locales cover wide, compact and mobile.
  const widths = process.argv.includes('--exhaustive') || ['de','en'].includes(language)
    ? [2560,1837,1536,1468,1440,1280,1024,768,390,375,320] : [1468,1024,390,375,320];
  const cases = widths.flatMap(width => width <= 390 ? [[width, desktop], [width, phone]] : [[width, desktop]]);
  for (const [width, page] of cases) {
   await page.setViewportSize({width,height:width===320 ? 568 : 900});await page.goto('http://lixity.test');
   await page.addScriptTag({url:'http://lixity.test/api/manuscript-editor.js'});
   assert(await page.locator('#manuscript-write').isVisible());
   const toolbar=page.locator('#manuscript-reader-controls');
   if(width>=1024) assert((await toolbar.boundingBox()).height<=64,`All native tools including Write fit one desktop row at ${width}px (${language}, ${theme})`);
   if(width===1468 && theme==='light') {
     // Match the native toolbar's available space beside a dossier on a laptop.
     await toolbar.evaluate(node => {node.style.width='710px';});
     assert.ok((await toolbar.boundingBox()).height<=64, `The dossier toggle fits one row at 710px (${language})`);
     await toolbar.evaluate(node => {node.style.width='';});
   }
   const context = [language, theme, width, page === phone ? "touch" : "mouse"].join(", ");
   if ([320, 375, 390].includes(width)) {
     // A translated label may wrap within one button. Count control rows directly.
     const checkRows = async () => {
       const controls = await toolbar.evaluate(bar => [...bar.querySelectorAll('button, select, summary')]
         .filter(control => control.offsetWidth)
         .map(control => {
           const box = control.getBoundingClientRect();
           return [control.id || control.parentElement.id, box.width, box.top + box.height / 2];
         }));
       const centers = controls.map(([, , center]) => center);
       assert(centers.every(y => Math.min(y - Math.min(...centers), Math.max(...centers) - y) < 4),
         `The complete mobile toolbar fits two rows (${context}): ${JSON.stringify(controls)}`);
     };
     await checkRows();
     if ((language === 'de' && width === 320) || (language === 'en' && width === 375)) {
       const wider = await page.addStyleTag({content:
         '.manuscript-reader-controls * {font-family: Verdana, sans-serif !important; letter-spacing: 1.5px !important;}'});
       await checkRows();
       await wider.evaluate(node => node.remove());
     }
     assert(await toolbar.evaluate(bar => {
       const bounds = bar.getBoundingClientRect();
       return ['#reader-chapter', '#reader-speech', '#manuscript-analysis-toggle',
         '#workbench-overview-open', '#workspace-reader-toggle'].every(selector => {
         const action = bar.querySelector(selector);
         const box = action.getBoundingClientRect();
         return box.bottom <= bounds.bottom && action.contains(
           document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
       });
     }), `Primary actions accept input without scrolling the toolbar (${context})`);
     const overview = page.locator('#workbench-overview-open');
     const short = await overview.innerText();
     assert(short.trim() && (await overview.getAttribute('aria-label')).toLowerCase().includes(short.trim().toLowerCase()),
       `The visible label belongs to the accessible name (${context})`);
   }
   await assertSelectGeometry(page.locator('#reader-chapter'), `Chapter picker (${context})`);
   assert(await page.locator('#reader-speech').isVisible());
   assert(await page.locator('#workspace-reader-toggle').isVisible());
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   const analysis = page.locator('#manuscript-analysis-toggle');
   if (page === phone) await analysis.tap();
   else await analysis.click();
   if (width <= 390) {
     await settleReader(page);
     assert(await page.locator('#style-layer').evaluate(field => {
       const box = field.getBoundingClientRect();
       const bar = field.closest('#manuscript-reader-controls').getBoundingClientRect();
       return box.top >= bar.top && box.bottom <= bar.bottom && bar.height <= innerHeight / 2 &&
         document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2) === field;
     }), `Analysis opens with a usable metric picker and room to read (${context})`);
   }
   if (page === phone) {
     const readable = await page.locator('#chapters .ptext').first().evaluate(paragraph => {
       const range = document.createRange();
       range.selectNodeContents(paragraph);
       const lines = new Set();
       for (const rect of range.getClientRects()) {
         const x = rect.left + rect.width / 2;
         if (rect.width && rect.top >= 0 && rect.bottom <= innerHeight &&
             [rect.top + 1, rect.bottom - 1].every(y => paragraph.contains(document.elementFromPoint(x, y)))) {
           lines.add(Math.round(rect.top));
         }
       }
       return lines.size;
     });
     assert(readable >= 2, `Two lines remain readable after tapping Analysis (${context}, ${readable})`);
   }
   await assertSelectGeometry(page.locator('#style-layer'), `Metric picker (${context})`);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await analysis.click();
   if(language==='de' && theme==='dark' && [1468,1024,390].includes(width)) await page.screenshot({path:path.join(captures, `${width}${page === phone ? '-touch' : ''}.png`)});
   await page.locator('#reader-settings > summary').click();
   assert(await page.locator('#reader-width').isVisible());
   assert(await page.locator('#reader-settings .reader-size-controls .reader-setting-label').isVisible());
   const tracks = await page.locator('#reader-settings .reader-segmented').evaluateAll(groups =>
     groups.map(group => Array.from(group.querySelectorAll('button'), button => ({
       top: button.offsetTop, fits: button.scrollWidth <= button.clientWidth,
       pressed: button.getAttribute('aria-pressed') === 'true',
     }))));
   assert.equal(tracks.length, 2);
   for (const track of tracks) {
     assert.equal(track.length, 3);
     assert.equal(track.filter(choice => choice.pressed).length, 1);
     assert(track.every(choice => choice.top === track[0].top && choice.fits),
       `All choices share a row without clipping (${context})`);
   }
   await page.keyboard.press('Escape');
   assert.equal(await page.locator('#reader-settings').evaluate(el=>el.open),false,'Escape closes appearance settings');
   await page.locator('#reader-focus').click();
   if(width>=1440) assert((await page.locator('#reader-chapter').boundingBox()).width<=240);
   await page.keyboard.press('Escape');
   assert.equal(await page.locator('body').evaluate(el=>el.classList.contains('reader-focus')),false);
   await page.evaluate(()=>{
    const host=document.createElement('div');host.id='card-layout-fixture';document.body.append(host);
    window.LixityResearchCards.render(host,{items:[{id:'synthetic',title:'Synthetic dossier',reader:true,revision:'dossier'}]});
   });
   const actions=page.locator('#card-layout-fixture .research-card-actions');
   await actions.waitFor();
   const centers=await actions.locator('button').evaluateAll(nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();return r.y+r.height/2;}));
   if(width>=1440) assert(Math.max(...centers)-Math.min(...centers)<1,'Dossier actions share a vertical center');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(language==='de' && theme==='dark' && [1440,390,320].includes(width)) await checkScrolledControls(page, width);
  }
  }
  }
  console.log('Seven-language native toolbar, light/dark: one desktop row, bounded focus selector, mobile actions and Escape passed.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
