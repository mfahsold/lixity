// Curated reading progress never becomes an automatic reveal or an archive browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const {pythonFixture} = require('./support/python-fixture.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-reader-publication-'));
const fixtures = pythonFixture(String.raw`
import json
from lixity.language import get_language_profile
from lixity.ui.reader_publication import render_publication
from lixity.ui.dashboard import _script_json
from lixity.ui.manuscript_document import ReaderBlock
documents = {}
for locale in ('en','de','fr','es','it','pt','nl'):
    labels=get_language_profile(locale).labels
    pub={'schema_version':'lixity-reader-publication/1','mode':'reader','title':'Synthetic reader context',
         'introduction':'A public introduction.','max_chapter':3,'chapters':[{'number':i} for i in range(1,4)],
         'identity':'a'*64,'source_sha256':'b'*64,'profile':'public','project_id':'synthetic-project',
         'entries':[{'id':'entry-'+str(i),'title':title,'body':body,'reveal_after_chapter':i,
                     'dossier_id':'synthetic-dossier','revision':1,'section':None,
                     'citations':[{'availability':'available', 'source_title':'Synthetic citation source',
                       'verbatim':'A retained public quotation.', 'passage_id':'opaque-passage-identifier',
                       'evidence_link_id':'opaque-evidence-identifier', 'evidence_link_revision':2,
                       'claim_revision':1}] if i == 0 else [],'images':[],'geography':None}
                    for i,title,body in [(0,'Before reading','A safe introduction.'),
                        (1,'After arrival','The garden gate is open.'),(3,'Later revelation','The keeper hid the key.')]]}
    blocks=[ReaderBlock('heading','Arrival',3,3,is_chapter=True),ReaderBlock('paragraph','The gate opened.',5,5),
            ReaderBlock('heading','Return',7,7,is_chapter=True),ReaderBlock('paragraph','The keeper returned.',9,9),
            ReaderBlock('heading','The key',11,11,is_chapter=True),ReaderBlock('paragraph','The key fell.',13,13)]
    modes={}
    for mode in ('reader','companion'):
        value={**pub,'mode':mode}
        html=render_publication(value,reader_document=blocks if mode=='reader' else None,labels=labels,language_key=locale)
        envelope={'schema_version':'lixity-read-only-site-data/1','responses':{},'resources':{},'publication':value}
        html=html.replace('<script>','<script type="application/json" id="lixity-site-data">'+_script_json(envelope)+'</script><script>',1)
        modes[mode]=html
        if locale=='en':
            value={**value,'introduction':''}
            html=render_publication(value,reader_document=blocks if mode=='reader' else None,labels=labels,language_key=locale)
            envelope={**envelope,'publication':value}
            html=html.replace('<script>','<script type="application/json" id="lixity-site-data">'+_script_json(envelope)+'</script><script>',1)
            modes[mode+'_empty']=html
            value={**value,'entries':[dict(entry) for entry in value['entries']]}
            value['entries'][-1]['body']='~~~MeRmAiD\nflowchart LR\nA[Arrival] --> B[Return]\n~~~'
            html=render_publication(value,reader_document=blocks if mode=='reader' else None,labels=labels,language_key=locale)
            envelope={**envelope,'publication':value}
            html=html.replace('<script>','<script type="application/json" id="lixity-site-data">'+_script_json(envelope)+'</script><script>',1)
            modes[mode+'_diagram']=html
    documents[locale]=modes
print(json.dumps(documents))
`);

(async()=>{
  const browser=await launchChromium();
  const errors=[];
  try {
    const moved = pythonFixture(String.raw`
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from lixity.config import prepare_project_settings
from lixity.research import api
from lixity.site_export import export_site
from media_fixtures import png
output = Path(${JSON.stringify(artifacts)}) / "portable"
with TemporaryDirectory() as source:
    root = Path(source)
    (root / "manuscript.md").write_text("## One\n\nPortable image fixture.\n")
    (root / "lixity.toml").write_text('manuscript = "manuscript.md"\n')
    api.init(root, title="Portable")
    for folder, width in (("one", 1), ("two", 2)):
        (root / folder).mkdir()
        (root / folder / "map.png").write_bytes(png(width))
    body = "\n\n".join("![Map](" + target + ")" for target in ("one/map.png", "one/map.png", "two/map.png", "missing.png"))
    did = api.create_dossier(root, "Maps", body)["dossier_id"]
    prepare_project_settings(root, {"site_publications": {"maps": {"title": "Maps", "entries": [{"dossier_id": did}]}}}).commit()
    export_site(root, output, mode="companion", publication_profile="maps", local_image_base=".")
moved = output.rename(output.with_name("relocated"))
print(json.dumps((moved / "index.html").as_uri()))
`);
    const portable = await browser.newPage();
    await portable.goto(moved);
    const images = portable.locator('.dossier-image img');
    await expect(images).toHaveCount(3);
    await expect.poll(() => images.evaluateAll(nodes => nodes.map(node => node.naturalWidth))).toEqual([1, 1, 2]);
    await expect(portable.locator('.dossier-image-unavailable')).toContainText('missing.png');
    await portable.close();
    for (const [locale,modes] of Object.entries(fixtures)) for (const width of [1440,320]) {
      const page=await browser.newPage({viewport:{width,height:900},reducedMotion:'reduce'});
      const requests=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>requests.push(r.url()));
      await page.route('http://publication.test/**',r=>r.fulfill({contentType:'text/html',body:modes.reader}));
      await page.goto('http://publication.test/');
      const entries=page.locator('#publication-entries');
      await expect(entries.locator('article')).toHaveCount(1);
      await expect(page.locator('#research-diagram-library')).toHaveCount(0);
      assert.equal(await page.evaluate(()=>typeof window.mermaid),'undefined');
      await expect(entries).toContainText('Before reading');
      await expect(entries).toContainText('Synthetic citation source');
      await expect(entries).toContainText('A retained public quotation.');
      await expect(entries).not.toContainText('opaque-passage-identifier');
      await expect(entries).not.toContainText('opaque-evidence-identifier');
      assert((await page.locator('#lixity-site-data').textContent()).includes('opaque-passage-identifier'),
        'Publication identity remains in prepared data while the reading view uses source names');
      await expect(page.locator('#publication-context #publication-progress-form')).toHaveCount(1);
      if(locale==='en') await page.screenshot({path:path.join(artifacts,`reader-initial-${width}.png`)});
      if (width === 1440) {
        const firstChapter = await page.locator('#publication-chapter-1').boundingBox();
        const manuscript = await page.locator('#chapters').boundingBox();
        const context = await page.locator('#publication-context').boundingBox();
        assert.ok(Math.abs(manuscript.y - context.y) <= 1,
          'The reading surface aligns with its adjacent context panel');
        assert.ok(firstChapter.y < 350, `The manuscript should begin beside its context controls, near the top (${firstChapter.y}px; ${artifacts})`);
      } else {
        const manuscript = await page.locator('#chapters').boundingBox();
        const context = await page.locator('#publication-context').boundingBox();
        assert.ok(manuscript.y < context.y, 'Narrow reading editions show the manuscript before context');
        await expect(page.locator('.skip-link')).toHaveAttribute('href', '#chapters');
      }
      await expect(page.locator('#publication-contents')).not.toContainText('Later revelation');
      await page.locator('#publication-progress').selectOption('1');
      await expect(entries.locator('article')).toHaveCount(1);
      await page.locator('#publication-progress-apply').click();
      await expect(entries.locator('article')).toHaveCount(2);
      await page.locator('#publication-preview-open').click();
      await page.locator('#publication-preview-progress').selectOption('3');
      await page.locator('#publication-preview-form button[type=submit]').click();
      await expect(entries).toContainText('Later revelation');
      await expect(page.locator('#publication-progress')).toHaveValue('1');
      await page.locator('#publication-preview-close').click();
      await expect(entries.locator('article')).toHaveCount(2);
      await page.reload();
      await expect(page.locator('#publication-progress')).toHaveValue('1');
      await expect(entries.locator('article')).toHaveCount(2);
      await page.locator('#publication-progress-reset').click();
      await expect(entries.locator('article')).toHaveCount(1);
      await page.locator('#publication-context-search').fill('gate');
      await expect(entries.locator('article')).toHaveCount(0);
      await page.locator('#publication-context-search').fill('');
      if (locale === 'en' && width === 1440) {
        for (const bad of ['999','-1','1.5','true','null','"3spoiler"','broken']) {
          await page.evaluate(value=>{
            const key=Object.keys(localStorage).find(key=>key.startsWith('lixity_publication_progress:'));
            localStorage.setItem(key,value);
          },bad);
          await page.reload();
          await expect(page.locator('#publication-progress')).toHaveValue('0');
          await expect(entries.locator('article')).toHaveCount(1);
        }
        await page.locator('#publication-progress').selectOption('3');
        await page.locator('#publication-progress-apply').click();
        await entries.locator('article h3').last().focus();
        await page.evaluate(()=>{
          document.getElementById('publication-progress').value='1';
          document.getElementById('publication-progress-form').requestSubmit();
        });
        await expect(page.locator('#publication-progress')).toBeFocused();
        await expect(entries).not.toContainText('Later revelation');
        await page.locator('#publication-progress-reset').click();
        await page.locator('#publication-reader-chapter').selectOption('publication-chapter-3');
        await expect(page.locator('#publication-progress')).toHaveValue('0');
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      if(locale==='en') await page.screenshot({path:path.join(artifacts,`reader-${width}.png`)});
      await page.route('http://publication.test/**',r=>r.fulfill({contentType:'text/html',body:modes.companion}));
      await page.reload();
      await expect(page.locator('#chapters')).toHaveCount(0);
      await expect(page.locator('body')).not.toContainText('The gate opened.');
      await expect(entries.locator('article')).toHaveCount(1);
      await page.locator('#publication-progress').selectOption('3');
      await page.locator('#publication-progress-apply').click();
      await expect(entries.locator('article')).toHaveCount(3);
      const companionFlow = await page.locator('#publication-context').evaluate(node=>({
        content:node.scrollHeight,visible:node.clientHeight,
      }));
      assert.ok(companionFlow.content <= companionFlow.visible + 1,
        `The standalone companion uses the page scroll rather than a nested reader panel: ${JSON.stringify(companionFlow)}`);
      assert.deepEqual(requests.filter(url=>url!=='http://publication.test/'),[]);
      if(locale==='en') await page.screenshot({path:path.join(artifacts,`companion-${width}.png`)});
      await page.close();
    }
    for (const mode of ['reader','companion']) {
      const page=await browser.newPage();
      page.on('pageerror',e=>errors.push(e.message));
      await page.route('http://publication.test/**',r=>r.fulfill({contentType:'text/html',body:fixtures.en[mode+'_empty']}));
      await page.goto('http://publication.test/');
      await expect(page.locator('.publication-introduction')).toHaveCount(0);
      await expect(page.locator('#publication-entries article')).toHaveCount(1);
      await page.close();
    }
    for (const mode of ['reader','companion']) for (const width of [1440,320]) {
      const page=await browser.newPage({viewport:{width,height:900},reducedMotion:'reduce'});
      const requests=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',request=>requests.push({url:request.url(),method:request.method()}));
      await page.route('http://publication.test/**',route=>route.fulfill({contentType:'text/html',body:fixtures.en[mode+'_diagram']}));
      await page.goto('http://publication.test/');
      const original=await page.evaluate(()=>JSON.stringify(window.LixitySite.publication));
      await expect(page.locator('#research-diagram-library')).toHaveCount(1);
      await expect(page.locator('[data-research-diagram]')).toHaveCount(0);
      assert.equal(await page.evaluate(()=>typeof window.mermaid),'undefined','Hidden diagrams must not initialize the renderer');
      await page.locator('#publication-progress').selectOption('3');
      await page.locator('#publication-progress-apply').click();
      const diagram=page.locator('[data-research-diagram]');
      await diagram.scrollIntoViewIfNeeded();
      await expect(diagram).toHaveAttribute('data-diagram-state','ready');
      await expect(diagram.locator('svg.research-diagram')).toHaveCount(1);
      assert.equal(await page.evaluate(()=>JSON.stringify(window.LixitySite.publication)),original,'Rendering never mutates the prepared publication');
      assert.equal(await page.evaluate(async()=>{
        try {await fetch('/api/settings',{method:'POST',body:'{}'});return false;} catch (_) {return true;}
      }),true,'Static publications reject write requests before network access');
      assert.deepEqual(requests,[{url:'http://publication.test/',method:'GET'}],'Diagrams render from retained inline assets with no external requests');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      await diagram.screenshot({path:path.join(artifacts,`${mode}-later-diagram-${width}.png`)});
      await page.close();
    }
    const blocked=await browser.newPage();
    blocked.on('pageerror',e=>errors.push(e.message));
    await blocked.addInitScript(()=>Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Synthetic unavailable storage','SecurityError');}}));
    await blocked.route('http://publication.test/**',r=>r.fulfill({contentType:'text/html',body:fixtures.en.companion}));
    await blocked.goto('http://publication.test/');
    await expect(blocked.locator('#publication-progress')).toHaveValue('0');
    await blocked.locator('#publication-progress').selectOption('1');
    await blocked.locator('#publication-progress-apply').click();
    await expect(blocked.locator('#publication-entries article')).toHaveCount(2);
    await expect(blocked.locator('#publication-progress-status')).toContainText('could not be saved');
    await blocked.close();
    assert.deepEqual(errors,[]);
    console.log('Curated reader/companion progress, preview, reset, saved state and seven locales passed:',artifacts);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
