const {selectMetric, setAnalysisOption} = require('./support/analysis-controls.cjs');
const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
const {openProjectActions} = require('./support/project-actions.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pythonFixture} = require('./support/python-fixture.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-minimal-workflows-'));
const data = pythonFixture(`
import json, tempfile
from pathlib import Path
from lixity.research import api
from lixity.workspace_labels import WORKSPACE_LABELS
from lixity.language import get_language_profile
from dashboard_fixtures import full_dashboard as render
original = render.__globals__['render_dashboard']
fixtures = {}
for language in ('en','de','fr','es','it','pt','nl'):
    labels = {**get_language_profile(language).labels, **WORKSPACE_LABELS[language]}
    def localized(*args, **kwargs):
        return original(*args, **kwargs, labels=labels, language_key=language,
                        enabled_actions=('analyze',), current_language=language)
    render.__globals__['render_dashboard'] = localized
    fixtures[language] = {'html': render(), 'labels': labels}
with tempfile.TemporaryDirectory() as directory:
    project = Path(directory) / 'synthetic'
    api.init(project, title='Synthetic minimal workflows')
    api.create_dossier(project, title='Synthetic dossier', body='Synthetic notes.')
    overview = api.project_overview(project)
    print(json.dumps({'fixtures':fixtures,'overview':overview,'claims':api.list_claims(project)}))
`, {root});
(async () => {
  const browser = await launchChromium();
  const errors = [];
  const posts = [];
  const gets = [];
  let markerResponse = {status:400,body:{ok:false,message:'Synthetic marker rejected'}};
  let markerWait;
  try {
    for (const language of ['en','de','fr','es','it','pt','nl']) {
      const page = await browser.newPage({viewport:{width:1440,height:1000}});
      page.setDefaultTimeout(15000);
      page.on('pageerror',error=>errors.push(error.message));
      await page.route('http://lixity.test/**',async route => {
        const request=route.request();
        const pathname = new URL(request.url()).pathname;
        if(pathname==='/api/marker-add') {
          posts.push(request.postDataJSON());
          if(markerWait) await markerWait;
          return route.fulfill({status:markerResponse.status,json:markerResponse.body});
        }
        if(pathname==='/api/research/status') {gets.push(pathname);return route.fulfill({json:{ok:true,initialized:true,project_root:'/synthetic',...data.overview}});}
        if(pathname==='/api/research/claims') {gets.push(pathname);return route.fulfill({json:{ok:true,...data.claims}});}
        if(pathname.startsWith('/api/')) {gets.push(pathname);return route.fulfill({json:{ok:true,...data.overview}});}
        return route.fulfill({contentType:'text/html',body:data.fixtures[language].html});
      });
      const beforeGets=gets.length;
      await page.goto('http://lixity.test/');
      for (const key of ['marker_remove', 'marker_remove_confirm', 'marker_remove_done', 'marker_remove_done_confirm']) {
        assert.equal(await page.evaluate(key => window.uiLabel(key), key), data.fixtures[language].labels[key]);
      }
      await page.locator('#research-dossiers-list .research-card').waitFor({state:'attached'});
      await page.waitForFunction(() => typeof researchClaimsSnapshot === 'string' && /^[0-9a-f]{64}$/.test(researchClaimsSnapshot));
      assert.deepEqual(gets.slice(beforeGets),['/api/research/status','/api/research/claims'],
        'Startup reuses three overview lists and reads the versioned claims catalogue once');
      assert.equal(await page.locator('[data-action=analyze]').count(),1,'Native refresh exposes a single analyze action');
      assert.equal(await page.locator('[data-action=rebuild]').count(),0,'The supported alias is not another native button');
      await openProjectActions(page);
      await page.locator('#btn-modal-new-project').click();
      await page.locator('#tab-btn-scratch').click();
      await page.locator('.template-card:has(input[value=research])').click();
      assert.equal(await page.locator('#new-proj-research').isChecked(),true);
      assert.equal(await page.locator('#new-proj-research').isDisabled(),true,'Required research archive cannot appear optional');
      await page.locator('.template-card:has(input[value=minimal])').click();
      assert.equal(await page.locator('#new-proj-research').isDisabled(),false);
      assert.equal(await page.locator('#new-proj-research').isChecked(),false,'Leaving the forced template restores the prior explicit choice');
      await page.locator('#form-project-create [data-close-modal]').click();
      await page.locator('#tab-view-analysis').click();
      for(const width of [1440,320]) {
        await page.setViewportSize({width,height:1000});
        const paragraph=page.locator('#chapters .ptext').first();
        const openMarker = async () => {
          await paragraph.locator('.reader-paragraph-actions').click();
          await page.locator('#manuscript-context-menu [data-reader-action=todo]').click();
        };
        await openMarker();
        const add=paragraph.locator('[data-marker-kind=todo]');
        const slot=add.locator('..').locator('.marker-note-slot');
        const input=slot.locator('.marker-note');
        await input.fill('Synthetic nonempty note <b>');
        const save=slot.locator('[data-marker-save]');
        const cancel=slot.locator('[data-marker-cancel]');
        assert.equal(await save.textContent(),data.fixtures[language].labels.marker_save);
        assert.equal(await cancel.textContent(),data.fixtures[language].labels.modal_cancel);
        const beforePosts=posts.length;
        let release;
        markerWait=new Promise(resolve=>{release=resolve;});
        await save.click();
        await page.waitForFunction(() => document.querySelector('[data-marker-save]').disabled);
        assert.equal(await input.isDisabled(),true,'Pending requests preserve an immutable draft');
        await openMarker();
        assert.equal(await slot.locator('.marker-note').count(),1,'Repeated activation cannot replace a pending draft');
        assert.equal(posts.length,beforePosts+1);
        release();markerWait=null;
        await page.waitForFunction(() => document.querySelector('[data-marker-feedback]').textContent.includes('Synthetic marker rejected'));
        assert.ok((await slot.locator('[data-marker-feedback]').textContent()).includes('Synthetic marker rejected'));
        assert.equal(await input.inputValue(),'Synthetic nonempty note <b>');
        assert.equal(await input.isDisabled(),false);
        assert.equal(await save.isDisabled(),false);
        markerResponse={status:400,body:{ok:true,message:'Synthetic malformed success'}};
        await input.press('Enter');
        await page.waitForFunction(() => document.querySelector('[data-marker-feedback]').textContent.includes('Synthetic malformed success'));
        assert.equal(await input.inputValue(),'Synthetic nonempty note <b>','HTTP error cannot clear a draft despite ok:true');
        markerResponse={status:400,body:{ok:false,message:'Synthetic marker rejected'}};
        await slot.screenshot({path:path.join(artifacts,`marker-${language}-${width}.png`)});
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        await cancel.click();
        assert.equal(await page.locator('.marker-note').count(),0);
        if (await page.locator('#manuscript-analysis-toggle').getAttribute('aria-pressed') !== 'true') {
          await page.locator('#manuscript-analysis-toggle').click();
        }
        await setAnalysisOption(page, 'filter-flags', true);
        await selectMetric(page, 'asl');
        await setAnalysisOption(page, 'layer-only', true);
        await page.locator('#paragraph-filter-reset').click();
        assert.equal(await page.locator('#filter-flags').isChecked(),false);
        assert.equal(await page.locator('#layer-only').isChecked(),true);
        assert.equal(await page.locator('#style-layer').inputValue(),'asl');
      }
      await page.close();
    }
    await markerRemoval(browser);
    assert.deepEqual(errors,[]);
    console.log(`Minimal workflows: native marker Save/Cancel, actual HTTP400, pending/draft preservation, overview reuse, single refresh, reset, seven locales at1440/320 passed. Screenshots: ${artifacts}`);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});

async function markerRemoval(browser) {
  const server = await startNativeServer(String.raw`
import json, sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from lixity.markers import add_marker, resolve_marker
from lixity.server import LixityServerHandler

project = Path(sys.argv[1])
source = project / 'marker-manuscript.md'
text = '# Synthetic marker review\n\nA red lamp is lit.\n\nThe boat is still.\n'
marked, done = add_marker(text, 'todo', 'Check the lamp', 3)
marked, open_marker = add_marker(resolve_marker(marked, done.id), 'pruefen', 'Check the boat', 6)
source.write_bytes(marked.encode())
LixityServerHandler.workspace_root = str(project)
LixityServerHandler.source_input = str(source)
LixityServerHandler.refresh()
with ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler) as server:
    print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'source': str(source),
                      'open_id': open_marker.id, 'done_id': done.id}), flush=True)
    server.serve_forever()
`, artifacts);
  const {url, source, open_id: openId, done_id: doneId} = server.fixture;
  const page = await browser.newPage({viewport:{width:1280,height:900}});
  try {
    // The Tauri plugin exposes a Promise even when its answer is false.
    await page.addInitScript(() => { window.confirm = () => Promise.resolve(false); });
    const removals = [];
    const isRemoval = request => request.method() === 'POST' && /\/marker-remove(?:-done)?$/.test(request.url());
    page.on('request', request => { if (isRemoval(request)) removals.push(request); });
    const modal = page.locator('#action-confirmation');
    const cancel = modal.getByRole('button', {name:'Cancel', exact:true});
    const bulk = page.locator('[data-marker-remove-done]');
    const single = page.locator(`[data-marker-remove="${openId}"]`);
    const snapshot = () => fs.readFileSync(source, 'utf8');
    const original = snapshot();
    async function openMarkers() {
      await page.goto(url);
      await openAnalysisSection(page, 'markers');
    }
    async function hold(trigger, requestCount, unchanged) {
      await trigger.click();
      await modal.waitFor();
      await cancel.and(page.locator(':focus')).waitFor();
      assert.equal(removals.length, requestCount);
      assert.equal(snapshot(), unchanged);
    }
    async function confirm(trigger, status) {
      const confirmButton = modal.locator('[value="confirm"]');
      assert.equal(await confirmButton.textContent(), await trigger.textContent());
      const [response] = await Promise.all([
        page.waitForResponse(response => isRemoval(response.request())),
        confirmButton.click(),
      ]);
      assert.equal(response.status(), status);
    }
    await openMarkers();
    const selection = await page.locator('body').evaluate(({dataset}) => ({
      project_token:dataset.manuscriptProjectToken, expected_source_sha256:dataset.manuscriptSourceSha256
    }));
    const wrongProject = await page.request.post(url + '/api/marker-remove-done', {
      data:{...selection,project_token:'f'.repeat(64)}
    });
    assert.equal(wrongProject.status(), 409);
    assert.equal((await wrongProject.json()).code, 'stale-context');
    await hold(single, 0, original);
    await page.keyboard.press('Escape');
    await modal.waitFor({state:'detached'});
    await hold(bulk, 0, original);
    await cancel.click();
    await modal.waitFor({state:'detached'});
    assert.equal(removals.length, 0);
    assert.equal(snapshot(), original);

    await hold(bulk, 0, original);
    const completed = await page.request.post(url + '/api/marker-resolve', {data:{id:openId}});
    assert.equal(completed.status(), 200);
    const newer = snapshot();
    assert.notEqual(newer, original);
    await confirm(bulk, 409);
    assert.equal(snapshot(), newer, 'Bulk confirmation must not delete newly completed work');
    await page.locator('[data-marker-resolve-feedback].err').waitFor();
    const reopened = await page.request.post(url + '/api/marker-reopen', {data:{id:openId}});
    assert.equal(reopened.status(), 200);

    await openMarkers();
    await hold(bulk, 1, snapshot());
    await confirm(bulk, 200);
    assert.equal(snapshot(), original.split('\n').filter(line => !line.includes(`id="${doneId}"`)).join('\n'));

    await openMarkers();
    await hold(single, 2, snapshot());
    await confirm(single, 200);
    assert.equal(snapshot(), '# Synthetic marker review\n\nA red lamp is lit.\n\nThe boat is still.\n');
    await openMarkers();
    assert.equal(await page.locator('#markers [data-marker-state]').count(), 0);
    console.log('Work markers: explicit single and bulk confirmation, Cancel and Escape, stale project/source, retained prose and reopen passed.');
  } finally { await page.close(); await server.close(); }
}
