// The author can read a dossier beside the existing manuscript without editing either.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {pythonFixture} = require('./support/python-fixture.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const {assertSelectGeometry} = require('./support/select-geometry.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const root = path.resolve(__dirname, '../..');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-workspace-reader-'));
const fixtures = pythonFixture(`
import json
from lixity.language import get_language_profile
from lixity.workspace_labels import WORKSPACE_LABELS
from dashboard_fixtures import full_dashboard as render
original = render.__globals__['render_dashboard']
fixtures = {}
for locale in ('en', 'de', 'fr', 'es', 'it', 'pt', 'nl'):
    labels = {**get_language_profile(locale).labels, **WORKSPACE_LABELS[locale]}
    def localized(*args, **kwargs):
        return original(*args, **{**kwargs, 'labels': labels, 'language_key': locale,
            'enabled_actions': ['analyze', 'manuscript-pdf', 'research-reader'], 'manuscript_pdf_token': 'synthetic-token'})
    render.__globals__['render_dashboard'] = localized
    fixtures[locale] = render()
print(json.dumps(fixtures))
`, {root});
const dossier = {id: 'synthetic-dossier', project_id: 'synthetic-project', title: 'Synthetic dossier', revision: 2,
  body: '## Context\n\n> [!NOTE]\n> **Working term:** Conservazione.\n\nFormula: $\\sigma^2 = \\frac{1}{N} \\sum (x_i - \\mu)^2$.\n\nA synthetic dossier with <img src=x onerror=window.readerInjected=true> as text.\n\n' + 'Historical source notes. '.repeat(100),
  editable_sections: ['Context'], citations: [], sections: ['Context'], tags: [], evidence_count: 0};

async function checkTextAssociationVisibility(browser) {
  const server = await startNativeServer(`
import json, sys
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from lixity.research import api
from lixity.server import LixityServerHandler

project = Path(sys.argv[1]) / 'linked-writing'
api.init(project, title='Synthetic linked writing')
linked = api.create_dossier(project, title='Linked dossier', body='A synthetic dossier note.')['dossier_id']
unlinked = api.create_dossier(project, title='Unlinked dossier', body='A note without links.')['dossier_id']
claim = api.create_claim(project, title='Preserved synthetic claim', statement='An editorial association.',
                         dossier_id=linked)['claim_id']
manuscript = project / 'manuscript.md'
quote = 'The synthetic lantern illuminated a quiet quay.'
manuscript.write_text('# Editing specimen\\n\\n## First chapter\\n\\n😀 ' + quote + '\\n', encoding='utf-8')
original = manuscript.read_text(encoding='utf-8')
(project / 'lixity.toml').write_text('[characters.Mira]\\naliases = []\\n', encoding='utf-8')
manuscript.write_text(original + '\\nMira checked the gate.\\n', encoding='utf-8')
draft, = api.manuscript_dossier_drafts(project, manuscript, kind='character')['drafts']
character = api.create_dossier_from_manuscript(project, manuscript, draft_id=draft['id'])['dossier_id']
manuscript.write_text(original + '\\nMira opened the gate.\\n', encoding='utf-8')
anchor = api.resolve_manuscript_anchor(project, manuscript, query=quote)
api.link_manuscript_claim(project, manuscript, claim, claim_revision=1,
    selection={key: anchor[key] for key in ('start_line', 'end_line', 'paragraph_sha256', 'start', 'end', 'quote')},
    expected_project_id=anchor['project_id'], expected_snapshot=anchor['snapshot'],
    expected_source_sha256=sha256(manuscript.read_bytes()).hexdigest(), allow_retention=True)
api.revise_record(project, 'claim', claim, expected_revision=1, changes={'statement': 'A revised editorial association.'},
                  change_kind='correction', reason='Exercise the current claim and retained link.')
LixityServerHandler.workspace_root = str(project)
LixityServerHandler.research_dir = str(project)
LixityServerHandler.source_input = str(manuscript)
LixityServerHandler.exports_dir = str(Path(sys.argv[1]) / 'linked-writing-exports')
LixityServerHandler.language = 'en'
LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'linked': linked, 'unlinked': unlinked, 'character': character}), flush=True)
server.serve_forever()
`, artifacts);
  try {
    for (const width of [1440, 320]) {
      const page = await browser.newPage({viewport:{width,height:900}, hasTouch:width === 320});
      const writes = [];
      await page.route(server.fixture.url + '/**', route => {
        if (route.request().method() === 'GET') return route.continue();
        writes.push(new URL(route.request().url()).pathname);
        return route.abort();
      });
      try {
        await page.goto(server.fixture.url);
        const toggle = page.locator('#workspace-reader-toggle');
        const dossiers = page.locator('#workspace-reader-dossier');
        const body = page.locator('#workspace-reader-body');
        const associations = page.getByRole('checkbox', {name:'Text associations', exact:true});
        const usage = body.locator('[data-manuscript-links-claim][data-manuscript-link-count]');
        const claim = body.getByText('Preserved synthetic claim', {exact:true});
        await toggle.press('Enter');
        await dossiers.selectOption(server.fixture.linked);
        await body.getByRole('heading', {level:3}).first().waitFor();
        const picker = page.locator('#workspace-reader-picker');
        if (await page.locator('#workspace-reader-panel').evaluate(panel => panel.clientWidth < 480)) {
          await expect(picker).not.toHaveAttribute('open', '');
          await picker.locator('summary').press('Enter');
        }
        await assertSelectGeometry(dossiers, `Dossier companion (${width}px)`);
        await expect(associations).toBeChecked();
        await expect(usage).toBeVisible();
        const originalClaim = await claim.elementHandle();
        await associations.press('Space');
        await expect(associations).not.toBeChecked();
        await expect(associations).toBeFocused();
        await expect(usage).toBeHidden();
        assert.equal(await body.locator('[data-dossier-text-association]:visible').count(), 0);
        await expect(body.getByRole('paragraph').filter({hasText:'A synthetic dossier note.'})).toBeVisible();
        assert.equal(await claim.evaluate((node, before) => node === before, originalClaim), true);
        await originalClaim.dispose();
        assert.equal(await body.locator('[data-research-history=claim]').isVisible(), true);

        await page.locator('#workspace-reader-refresh').press('Enter');
        await expect(associations).toBeVisible();
        await expect(associations).not.toBeChecked();
        await expect(usage).toBeHidden();
        await dossiers.selectOption(server.fixture.unlinked);
        await expect(body.getByRole('paragraph').filter({hasText:'A note without links.'})).toBeVisible();
        await expect(associations).toBeHidden();

        await page.locator('#workspace-reader-close').press('Enter');
        await page.reload();
        await page.locator('#manuscript-write').press('Enter');
        await expect(page.locator('.cm-content')).toBeVisible();
        await page.locator('#manuscript-editor #workspace-reader-toggle').press('Enter');
        await dossiers.selectOption(server.fixture.linked);
        await expect(associations).toBeVisible();
        await expect(associations).not.toBeChecked();
        await expect(usage).toBeHidden();
        await associations.press('Space');
        await expect(associations).toBeChecked();
        await expect(usage).toBeVisible();
        await expect(claim).toBeVisible();
        assert.deepEqual(writes, [], 'The display preference leaves the manuscript and archived links untouched');
      } finally {await page.close();}
    }
    const page = await browser.newPage({viewport:{width:1440,height:900}});
    try {
      await page.goto(server.fixture.url);
      const passage = page.locator('#chapters .ptext').first();
      await passage.evaluate(panel => scrollAndFlash(panel, {behavior:'instant'}));
      const passageActions = passage.locator('.reader-paragraph-actions');
      await passageActions.click();
      await page.locator('#manuscript-context-menu [data-reader-action="companion"]').click();
      const select = page.locator('#workspace-reader-dossier');
      await select.selectOption(server.fixture.character);
      const body = page.locator('#workspace-reader-body');
      await body.getByRole('button', {name:'Preview manuscript analysis', exact:true}).click();
      await expect(body.locator('textarea[readonly]')).toHaveValue(/opened the gate/);
      const applied = page.waitForResponse(response => response.url().endsWith('/research-character-refresh') &&
        Boolean(response.request().postDataJSON().expected_preview_sha256));
      await body.getByRole('button', {name:'Apply reviewed update'}).click();
      assert.equal((await applied).ok(), true);
      await expect(select).toBeFocused();
      await page.locator('#workspace-reader-close').click();
      await expect(passageActions).toBeFocused();
    } finally { await page.close(); }
  } finally {await server.close();}
}
(async () => {
  const browser = await launchChromium();
  try {
    for (const [locale, html] of Object.entries(fixtures)) for (const width of [1440, 320]) {
      const page = await browser.newPage({viewport: {width, height: 900}});
      const errors = [], readerRequests = [], writes = [];
      let conflict = false;
      page.on('pageerror', error => errors.push(error.message));
      await page.route('http://lixity.test/**', route => {
        const request = route.request(), url = new URL(request.url());
        if (request.method() === 'POST') writes.push(url.pathname);
        if (url.pathname === '/api/research/dossiers' && url.searchParams.has('project_token')) {
          readerRequests.push(url);
          assert.equal(url.searchParams.get('project_token'), 'synthetic-token');
          if (conflict) return route.fulfill({status: 409, json: {ok: false, message: '<img onerror=window.readerInjected=true> Reload the selected project'}});
          return route.fulfill({json: url.searchParams.has('id') ? {ok: true, ...dossier} : {ok: true, dossiers: [dossier]}});
        }
        if (url.pathname === '/api/research/status') return route.fulfill({json: {ok: true, initialized: true,
          project_id: 'synthetic-project', project_root: '/tmp/synthetic-project', dossiers: [dossier], sources: [], claims: [], decisions: []}});
        if (url.pathname === '/api/research/dossiers') return route.fulfill({json: {ok: true, dossiers: [dossier]}});
        if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true, records: [], sources: [], claims: [], decisions: []}});
        return route.fulfill({contentType: 'text/html', body: html});
      });
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-analysis').click();
      const toggle = page.locator('#workspace-reader-toggle');
      const panel = page.locator('#workspace-reader-panel');
      const select = page.locator('#workspace-reader-dossier');
      const body = page.locator('#workspace-reader-body');
      assert.equal(await toggle.isVisible(), true);
      assert.equal(await panel.isVisible(), false);
      assert.equal(readerRequests.length, 0, 'The optional reader makes no requests before opening');
      const paragraph = page.locator('#chapters .ptext').first();
      const originalText = await paragraph.locator('p').textContent();
      const navigationToggle = page.locator('#workspace-navigation-toggle');
      const navigation = page.locator('#workspace-navigation-content');
      const originalWidth = await page.locator('.workspace-shell').evaluate(node => node.getBoundingClientRect().width);
      await page.locator('#chapters .ptext').last().scrollIntoViewIfNeeded();
      if (locale === 'en' && width === 1440) {
        // Reproduce a split layout with a shorter scroll range, as when content
        // below the manuscript collapses while the adjacent panel is open.
        await page.evaluate(() => {
          const style = document.createElement('style');
          style.textContent = `
            #test-end-spacer { height: 120px; }
            body:has(#workspace-reader-layout.is-open) #test-end-spacer { height: 0; }
          `;
          document.head.appendChild(style);
          const spacer = document.createElement('div'); spacer.id = 'test-end-spacer';
          document.body.appendChild(spacer);
          window.scrollTo(0, document.documentElement.scrollHeight);
        });
      }
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      const departure = await page.evaluate(() => {
        const anchor = LixityReader.capture();
        window.__testCompanionAnchor = anchor.panel;
        return {top:anchor.top, proseOffset:anchor.proseOffset, scrollY, maxScroll:document.documentElement.scrollHeight - innerHeight,
          height:document.documentElement.scrollHeight, tag:anchor.panel.tagName, id:anchor.panel.id};
      });
      assert.equal(await toggle.evaluate(node => {
        const bounds = node.getBoundingClientRect();
        return bounds.top >= 0 && bounds.bottom <= innerHeight &&
          document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2)?.closest('#workspace-reader-toggle') === node;
      }), true, 'companion navigation remains reachable at the current deep reading position');
      if (locale === 'en' && width === 1440) {
        await toggle.focus(); await toggle.press('Space');
      } else await toggle.click();
      await page.waitForFunction(() => !document.querySelector('#workspace-reader-dossier').disabled);
      const opened = await page.evaluate(() => {
        const current = LixityReader.capture();
        return {top:window.__testCompanionAnchor.getBoundingClientRect().top, scrollY,
          maxScroll:document.documentElement.scrollHeight-innerHeight,
          anchorId:current && current.panel.id, anchorTop:current && current.top, proseOffset:current && current.proseOffset};
      });
      if (locale === 'en' && width === 1440) {
        assert.ok(Math.abs(opened.top - departure.top) > 2 && Math.abs(opened.scrollY - opened.maxScroll) <= 1,
          `The synthetic layout restricts the requested scroll: ${JSON.stringify({departure, opened})}`);
        await select.selectOption(dossier.id);
        await page.waitForFunction(() => !document.querySelector('#workspace-reader-dossier').disabled &&
          document.querySelector('#workspace-reader-body').textContent.includes('Historical source notes'));
        const context = page.locator('#workspace-context-panel');
        const bounds = await context.boundingBox();
        await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
        await page.mouse.wheel(0, 120);
        await page.waitForFunction(() => document.querySelector('#workspace-context-panel').scrollTop > 0, null, {timeout: 5000});
        assert.equal(await page.evaluate(() => LixityReader.captureForRestore().top), departure.top,
          'scrolling the independent dossier does not discard the manuscript anchor');
        await page.locator('#workspace-reader-picker:not([open]) > summary').press('Enter');
        await select.selectOption('');
      }
      if (locale === 'en' && width === 1440) await toggle.press('Space');
      else await toggle.click();
      try {
        await page.waitForFunction(top => window.__testCompanionAnchor.isConnected &&
          Math.abs(window.__testCompanionAnchor.getBoundingClientRect().top - top) <= 2, departure.top,
          {timeout: 5000});
      } catch (error) {
        const actual = await page.evaluate(() => ({top:window.__testCompanionAnchor.getBoundingClientRect().top,
          connected:window.__testCompanionAnchor.isConnected, scrollY, innerHeight,
          maxScroll:document.documentElement.scrollHeight - innerHeight, height:document.documentElement.scrollHeight,
          focus:document.activeElement?.id, state:LixityWorkbench.state()}));
        throw new Error(`Companion position ${locale}/${width}: departure=${JSON.stringify(departure)} opened=${JSON.stringify(opened)} actual=${JSON.stringify(actual)}`, {cause:error});
      }
      if (locale === 'en' && width === 1440) {
        // A deliberate scroll while the constrained layout is open takes
        // precedence over the previously unreachable position.
        await toggle.click();
        await page.waitForFunction(() => !document.querySelector('#workspace-reader-dossier').disabled);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const beforeUserScroll = await page.evaluate(() => scrollY);
        await page.mouse.move(width / 3, 450);
        await page.mouse.wheel(0, -200);
        await page.waitForFunction(before => scrollY < before - 50, beforeUserScroll);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const moved = await page.evaluate(() => {
          const anchor = LixityReader.capture(); window.__testMovedAnchor = anchor.panel;
          return {top:anchor.top, scrollY};
        });
        await toggle.click();
        await page.waitForFunction(top => window.__testMovedAnchor.isConnected &&
          Math.abs(window.__testMovedAnchor.getBoundingClientRect().top - top) <= 2, moved.top, {timeout: 5000});

        // The same central mechanism also preserves a position across an
        // unrelated size change, while normal capture reports real geometry.
        // Establish a real reader scroll at the document boundary; an earlier
        // pending layout restoration must not race this new scenario.
        await page.mouse.move(width / 3, 450);
        await page.mouse.wheel(0, 10000);
        await page.waitForFunction(() => Math.abs(scrollY -
          (document.scrollingElement.scrollHeight - innerHeight)) <= 1);
        const original = await page.evaluate(async () => {
          const spacer = document.getElementById('test-end-spacer');
          const anchor = LixityReader.capture(); window.__testResizeAnchor = anchor.panel;
          LixityReader.retain(() => { spacer.style.height = '0px'; });
          return anchor.top;
        });
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const geometry = await page.evaluate(() => ({actual:LixityReader.capture().top,
          retained:LixityReader.captureForRestore().top}));
        assert.ok(Math.abs(geometry.actual - original) > 2, 'the shorter document constrains the actual position');
        assert.equal(geometry.retained, original, 'only a preserving transition keeps the unreachable target');
        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.removeProperty('height'); }));
        await page.waitForFunction(top => Math.abs(window.__testResizeAnchor.getBoundingClientRect().top - top) <= 2,
          original, {timeout: 5000});

        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.height = '0px'; }));
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const constrainedScroll = await page.evaluate(() => scrollY);
        await page.evaluate(() => window.scrollBy(0, -100));
        await page.waitForFunction(before => scrollY < before - 50, constrainedScroll, {timeout: 5000});
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        await page.evaluate(() => window.scrollBy(0, 100));
        await page.waitForFunction(before => Math.abs(scrollY - before) <= 1, constrainedScroll, {timeout: 5000});
        const reselected = await page.evaluate(() => {
          const actual = LixityReader.capture(); window.__testResizeAnchor = actual.panel;
          return {actual:actual.top, retained:LixityReader.captureForRestore().top};
        });
        assert.equal(reselected.retained, reselected.actual, 'moving away and back invalidates the old target');
        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.removeProperty('height'); }));
        await page.waitForFunction(top => Math.abs(window.__testResizeAnchor.getBoundingClientRect().top - top) <= 2,
          reselected.actual, {timeout: 5000});

        // The position can already match before the preceding restore frame runs.
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const movement = await page.evaluate(() => {
          // Observe the queued reader restore separately from compositor scrolling.
          const scrollBy = window.scrollBy;
          const calls = [];
          window.__testRestoreRace = {scrollBy, calls};
          window.scrollBy = function(...args) {
            calls.push(args);
            return scrollBy.apply(this, args);
          };
          LixityReader.retain(() => { document.getElementById('test-end-spacer').style.height = '0px'; });
          window.dispatchEvent(new WheelEvent('wheel', {deltaY:-100}));
          const before = scrollY;
          scrollBy.call(window, 0, -100);
          return before - scrollY;
        });
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const restores = await page.evaluate(() => {
          const {scrollBy, calls} = window.__testRestoreRace;
          window.scrollBy = scrollBy;
          delete window.__testRestoreRace;
          return calls;
        });
        assert.ok(movement > 50, 'the new reader scroll moved the document');
        assert.deepEqual(restores, [], 'a newer scroll must supersede a pending layout restore');
        await page.evaluate(() => { document.getElementById('test-end-spacer').style.removeProperty('height'); });

        const reflow = await page.evaluate(async () => {
          window.scrollTo(0, document.documentElement.scrollHeight);
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          const desired = LixityReader.capture().top;
          LixityReader.retain(() => {});
          document.getElementById('test-end-spacer').style.height = '0px';
          return desired;
        });
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        assert.equal(await page.evaluate(() => LixityReader.captureForRestore().top), reflow,
          'automatic post-scheduling scroll clamping keeps the unreachable layout target');
        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.removeProperty('height'); }));
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));

        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.height = '0px'; }));
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const changedSource = await page.evaluate(() => {
          const prior = LixityReader.captureForRestore();
          const actual = LixityReader.capture();
          const saved = prior.panel.dataset.paragraphSha256;
          prior.panel.dataset.paragraphSha256 = 'synthetic-new-revision';
          const retained = LixityReader.captureForRestore();
          if (saved === undefined) delete prior.panel.dataset.paragraphSha256;
          else prior.panel.dataset.paragraphSha256 = saved;
          return {actual:actual.top, retained:retained.top};
        });
        assert.equal(changedSource.retained, changedSource.actual, 'a changed passage revision discards the old target');
        await page.evaluate(() => LixityReader.retain(() => { document.getElementById('test-end-spacer').style.removeProperty('height'); }));
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));

        const staleFrame = await page.evaluate(() => {
          const anchor = LixityReader.capture(); window.__testStaleFrame = anchor.panel;
          window.__testPriorHash = anchor.panel.dataset.paragraphSha256;
          LixityReader.retain(() => { document.getElementById('test-end-spacer').style.height = '0px'; });
          const afterLayout = scrollY;
          anchor.panel.dataset.paragraphSha256 = 'synthetic-new-revision';
          return afterLayout;
        });
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        assert.equal(await page.evaluate(() => scrollY), staleFrame, 'a new passage revision cancels an older queued restore');
        await page.evaluate(() => {
          if (window.__testPriorHash === undefined) delete window.__testStaleFrame.dataset.paragraphSha256;
          else window.__testStaleFrame.dataset.paragraphSha256 = window.__testPriorHash;
          document.getElementById('test-end-spacer').style.removeProperty('height');
        });
      }
      await toggle.click();
      if (width >= 1100) {
        assert.equal(await navigation.isVisible(), true, 'Companion preserves desktop navigation');
        assert.equal(await navigationToggle.getAttribute('aria-expanded'), 'true');
        assert.equal(await page.locator('.workspace-shell').evaluate(node => node.getBoundingClientRect().width), originalWidth);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        // Locator clicks can scroll the sticky control into view before sending input.
        await navigationToggle.evaluate(node => node.focus({preventScroll: true}));
        const beforeNavigationToggle = await page.evaluate(() => {
          const anchor = LixityReader.capture();
          return {id: anchor.panel.id, top: anchor.panel.getBoundingClientRect().top};
        });
        await page.keyboard.press('Space');
        assert.equal(await navigation.isVisible(), false, 'Only the navigation toggle collapses navigation');
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        await page.keyboard.press('Space');
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const restoredNavigationTop = await page.evaluate(id => document.getElementById(id).getBoundingClientRect().top,
          beforeNavigationToggle.id);
        assert.ok(Math.abs(restoredNavigationTop - beforeNavigationToggle.top) <= 2,
          `${locale}: manual navigation collapse/expand retains the current passage`);
      } else {
        assert.equal(await navigation.isVisible(), true, 'Mobile navigation stays available');
        assert.equal(await navigationToggle.isVisible(), false);
      }
      await page.waitForFunction(() => !document.querySelector('#workspace-reader-dossier').disabled);
      assert.equal(await panel.isVisible(), true);
      assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
      const controlBottoms = await page.evaluate(() => ['workspace-reader-dossier', 'workspace-reader-refresh']
        .map(id => Math.round(document.getElementById(id).getBoundingClientRect().bottom)));
      assert.ok(Math.abs(controlBottoms[0] - controlBottoms[1]) <= 1,
        `The dossier select and wrapping refresh button share a baseline: ${JSON.stringify(controlBottoms)}`);
      assert.equal(await select.inputValue(), '', 'Opening does not silently pick a dossier');
      await select.selectOption(dossier.id);
      await body.locator('.research-dossier-body-rendered p').filter({hasText: 'Historical source notes.'}).waitFor();
      assert.equal(await paragraph.locator('p').textContent(), originalText, 'Manuscript state stays intact');
      assert.equal(await page.locator('#analysis-review').isVisible(), false, 'The companion view focuses on manuscript reading');
      assert.equal(await page.locator('#text-search').isVisible(), true, 'Manuscript search remains usable while reading');
      assert.equal(await body.locator('[data-research-revise], [data-dossier-add-image], [data-use-passage]').count(), 0,
        'The companion view is read-only');
      assert.equal(await page.evaluate(() => Boolean(window.readerInjected)), false);
      assert.equal(await body.locator('img').count(), 0, 'Source-like markup remains data');
      assert.ok(await body.locator('.markdown-alert-note').count() >= 1, 'Alert callouts render in companion panel');
      assert.ok(await body.locator('.math-inline').count() >= 1, 'LaTeX math renders in companion panel');
      assert.ok(await body.locator('.math-frac').count() >= 1, 'LaTeX fractions render in companion panel');
      const boxes = await page.evaluate(() => {
        const a = document.querySelector('#workspace-analysis-body').getBoundingClientRect();
        const b = document.querySelector('#workspace-reader-panel').getBoundingClientRect();
        return {analysis: {x: a.x, width: a.width, y: a.y}, reader: {x: b.x, width: b.width, y: b.y},
          width: innerWidth, document: document.documentElement.scrollWidth};
      });
      assert.ok(boxes.document <= width + 1, 'No horizontal overflow');
      if (width > 900) assert.ok(boxes.reader.x > boxes.analysis.x && boxes.analysis.width >= 400, 'Desktop shows adjacent reading panes');
      else assert.ok(boxes.reader.y <= boxes.analysis.y, 'Narrow screens stack the dossier before manuscript');
      if (locale === 'de') {
        await page.locator('#workspace-reader').scrollIntoViewIfNeeded();
        await page.screenshot({path: path.join(artifacts, `reader-${width}.png`)});
      }
      if (['de', 'pt'].includes(locale) && width === 320) {
        await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
        for (const enlargedWidth of [390, 320]) {
          await page.setViewportSize({width:enlargedWidth, height:900});
          const readable = await select.evaluate(element => {
            const control = element.getBoundingClientRect();
            const row = element.closest('.workspace-reader-controls').getBoundingClientRect();
            return control.width >= Math.min(8 * parseFloat(getComputedStyle(element).fontSize), row.width) - 1;
          });
          assert.ok(readable, `${locale}/${enlargedWidth}: enlarged dossier selection retains a readable width`);
          await select.scrollIntoViewIfNeeded();
          await page.screenshot({path:path.join(artifacts, `reader-${locale}-${enlargedWidth}-enlarged.png`)});
        }
        await page.evaluate(() => { document.documentElement.style.fontSize = ''; });
        await page.setViewportSize({width, height:900});
      }
      await toggle.click();
      assert.equal(await panel.isVisible(), false);
      assert.equal(await navigation.isVisible(), true, 'Closing restores the previous navigation state');
      assert.equal(await page.locator('#analysis-review').isVisible(), false, 'Closing a dossier retains the document reading surface');
      await page.locator('#workbench-overview-open').click();
      assert.equal(await page.locator('#analysis-review').isVisible(), true, 'The explicit overview reveals broad analysis');
      await page.locator('#workbench-overview-back').click();
      assert.equal(await paragraph.locator('p').textContent(), originalText);
      await page.locator('#tab-view-research').click();
      await page.locator('[data-rtab=dossiers]').click();
      const catalogueDeparture = readerRequests.length;
      await page.locator('[data-workspace-dossier="synthetic-dossier"]').click();
      await body.locator('.research-dossier-body-rendered p').filter({hasText: 'Historical source notes.'}).waitFor();
      const openedRequests = readerRequests.slice(catalogueDeparture);
      assert.equal(openedRequests.filter(url => !url.searchParams.has('id')).length, 1,
        'Opening a catalogue dossier starts one catalogue read, including when the companion was closed');
      assert.equal(openedRequests.filter(url => url.searchParams.get('id') === dossier.id).length, 1,
        'The requested dossier is loaded once after its catalogue is accepted');
      assert.equal(await page.locator('#tab-view-analysis').getAttribute('aria-selected'), 'true');
      assert.equal(await select.inputValue(), dossier.id);
      assert.equal(await paragraph.locator('p').textContent(), originalText);
      if (locale === 'en') {
        // Retarget an existing companion through the same catalogue action.
        await page.locator('#tab-view-research').click();
        await page.locator('[data-rtab=dossiers]').click();
        const retargetDeparture = readerRequests.length;
        await page.locator('[data-workspace-dossier="synthetic-dossier"]').click();
        await body.locator('.research-dossier-body-rendered p').filter({hasText: 'Historical source notes.'}).waitFor();
        assert.equal(readerRequests.slice(retargetDeparture).filter(url => !url.searchParams.has('id')).length, 1,
          'An already-open companion accepts one explicit catalogue retarget request');
        assert.equal(await select.inputValue(), dossier.id);
      }
      conflict = true;
      await page.locator('#workspace-reader-refresh').click();
      await page.waitForFunction(() => document.querySelector('#workspace-reader-status').classList.contains('err'));
      assert.match(await page.locator('#workspace-reader-status').textContent(), /Reload the selected project/);
      assert.equal(await body.textContent(), '', 'A failed refresh removes potentially stale research content');
      assert.equal(await page.locator('#workspace-reader-status img').count(), 0);
      conflict = false;
      await page.locator('#workspace-reader-refresh').click();
      await body.locator('.research-dossier-body-rendered p').filter({hasText: 'Historical source notes.'}).waitFor();
      // Escape dismisses a focused hint before it closes the companion.
      await panel.locator('#workspace-reader-close').press('Escape');
      if (await panel.isVisible()) {
        assert.equal(await page.locator('#lixity-tooltip').getAttribute('aria-hidden'), 'true');
        await page.keyboard.press('Escape');
      }
      assert.equal(await panel.isVisible(), false);
      assert.equal(await page.evaluate(() => document.activeElement.id), 'workspace-reader-toggle');
      if (width >= 1100) {
        await navigationToggle.click();
        assert.equal(await navigation.isVisible(), false);
        await toggle.click(); await page.locator('#workspace-reader-close').click();
        assert.equal(await navigation.isVisible(), false, 'A prior manual collapse survives companion use');
        await navigationToggle.click();
        await toggle.click();
        await page.setViewportSize({width:320,height:900});
        await page.waitForFunction(() => !document.getElementById('workspace-navigation-content').hidden);
        assert.equal(await navigation.isVisible(), true, 'Resizing restores the mobile switcher');
        await page.setViewportSize({width,height:900});
        await page.locator('#workspace-reader-close').click();
        assert.equal(await navigation.isVisible(), true);
      }
      if (locale === 'en') {
        await page.reload();
        await page.locator('#tab-view-research').click();
        await page.locator('[data-rtab=dossiers]').click();
        assert.equal(await select.locator('option[value="synthetic-dossier"]').count(), 0,
          'The first catalogue opening starts without a preloaded companion option');
        const firstDeparture = readerRequests.length;
        await page.locator('[data-workspace-dossier="synthetic-dossier"]').click();
        await body.locator('.research-dossier-body-rendered p').filter({hasText: 'Historical source notes.'}).waitFor();
        assert.equal(readerRequests.slice(firstDeparture).filter(url => !url.searchParams.has('id')).length, 1,
          'The first catalogue opening also needs only one catalogue read');
        assert.equal(await select.inputValue(), dossier.id, 'The explicit first dossier survives population of its options');
      }
      assert.deepEqual(writes, [], 'Reading beside the manuscript never writes or edits anything');
      assert.deepEqual(errors, []);
      await page.close();
    }
    const gated = await browser.newPage();
    let guardedReads = 0;
    await gated.route('http://lixity.test/**', route => {
      if (route.request().url().includes('project_token')) guardedReads++;
      return route.fulfill(route.request().url().includes('/api/') ? {json: {ok: true, locked: true, records: []}} :
        {contentType: 'text/html', body: fixtures.en.replace('id="workspace-reader" data-project-token="synthetic-token"',
          'id="workspace-reader" data-project-token=""')});
    });
    await gated.goto('http://lixity.test/');
    await gated.locator('#tab-view-analysis').click();
    assert.equal(await gated.locator('#workspace-reader-toggle').isDisabled(), true, 'A capability alone cannot bypass context binding');
    assert.equal(guardedReads, 0);
    await gated.close();

    const delayed = await browser.newPage();
    let reads = 0;
    await delayed.route('http://lixity.test/**', route => {
      const url = new URL(route.request().url());
      if (url.pathname === '/api/research/dossiers' && url.searchParams.has('id')) {
        reads++;
        return route.fulfill({json: {ok: true, ...dossier,
          body: reads === 1 ? 'Older delayed dossier text.' : 'Latest saved dossier text.'}});
      }
      if (url.pathname === '/api/research/dossiers') return route.fulfill({json: {ok: true, dossiers: [dossier]}});
      if (url.pathname.startsWith('/api/')) return route.fulfill({json: {ok: true, locked: true, records: []}});
      return route.fulfill({contentType: 'text/html', body: fixtures.en});
    });
    await delayed.goto('http://lixity.test/');
    await delayed.locator('#tab-view-analysis').click();
    await delayed.evaluate(() => {
      const read = window.LixityWorkspaceReader.read;
      let held = false;
      window.LixityWorkspaceReader.read = async query => {
        const response = await read(query);
        if (held || !query.includes('id=')) return response;
        held = true;
        return new Promise(resolve => {window.releaseReaderResponse = () => {
          resolve(response);
          setTimeout(() => {window.readerResponseProcessed = true;}, 0);
        };});
      };
    });
    await delayed.locator('#workspace-reader-toggle').click();
    await delayed.waitForFunction(() => !document.querySelector('#workspace-reader-dossier').disabled);
    await delayed.locator('#workspace-reader-dossier').selectOption(dossier.id);
    await delayed.waitForFunction(() => Boolean(window.releaseReaderResponse));
    await delayed.locator('#workspace-reader-toggle').click();
    await delayed.locator('#workspace-reader-toggle').click();
    await delayed.locator('#workspace-reader-body .research-dossier-body-rendered').getByText('Latest saved dossier text.', {exact: true}).waitFor();
    await delayed.evaluate(() => window.releaseReaderResponse());
    await delayed.waitForFunction(() => window.readerResponseProcessed);
    assert.match(await delayed.locator('#workspace-reader-body').textContent(), /Latest saved dossier text/);
    assert.doesNotMatch(await delayed.locator('#workspace-reader-body').textContent(), /Older delayed dossier text/,
      'A closed reader request cannot overwrite the reopened view');
    assert.equal(await delayed.locator('#workspace-reader-dossier').isDisabled(), false);
    await delayed.close();
    await checkTextAssociationVisibility(browser);
    console.log('Workspace reader: seven desktop/mobile locales, optional context-bound dossier reads, retained manuscript state, safe errors, retry and read-only controls passed. Screenshots: ' + artifacts);
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
