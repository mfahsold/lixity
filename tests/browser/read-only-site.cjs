// Shared native render: explicit ZIP scope and portable read-only capabilities.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {launchChromium, playwrightModule} = require('../../scripts/browser_tools.cjs');
const {expect} = require(path.join(playwrightModule, 'test'));
const {pythonFixture} = require('./support/python-fixture.cjs');
const {assertSelectGeometry} = require('./support/select-geometry.cjs');
const artifacts = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-read-only-site-'));
const fixtures = pythonFixture(String.raw`
import json
from lixity.language import get_language_profile
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.style_fingerprint import FingerprintThresholds
from lixity.ui.dashboard import render_dashboard, _script_json
text = '# Synthetic website\n\n## Arrival\n\nThe eastern gate was open. I could hear the rain.\n\n## Return\n\nThe keeper returned before dawn.\n'
config, _ = resolve_document_config(text, 'en')
analysis = analyze_document(text, config, FingerprintThresholds())
documents = {}
for locale in ('en', 'de', 'fr', 'es', 'it', 'pt', 'nl'):
    labels = get_language_profile(locale).labels
    options = dict(labels=labels, language_key=locale, controls=True, title='Synthetic website',
        enabled_actions=('site-export', 'research-reader', 'research-manuscript-review'),
        author_setting_enabled=True, project_token='a'*64,
        manuscript_pdf_token='selected-manuscript-context', manuscript_source_sha256='b'*64,
        research_context_token='selected-research-context')
    options['site_publications']={'public':{'title':'Selected public context','introduction':'','entries':[]}}
    readonly = render_dashboard(analysis.chapters, analysis.paragraphs, paragraph_evidence=analysis.evidence, read_only=True, **options)
    data = {'schema_version':'lixity-read-only-site-data/1','responses':{},'resources':{}}
    readonly = readonly.replace('<script>', '<script type="application/json" id="lixity-site-data">' + _script_json(data) + '</script><script>', 1)
    documents[locale] = {'live': render_dashboard(analysis.chapters, analysis.paragraphs, **options), 'readonly': readonly,
        'empty': render_dashboard(analysis.chapters, analysis.paragraphs, **{**options, 'site_publications': {}}),
        'manuscript_only': labels['publication_export_manuscript_only_hint'],
        'unsaved_profiles': labels['publication_export_unsaved_profiles'],
        'notice': labels['site_read_only']}
print(json.dumps(documents))
`);

(async () => {
  const browser = await launchChromium();
  const errors = [];
  try {
    for (const [locale, fixture] of Object.entries(fixtures)) for (const width of [1440, 320]) {
      const page = await browser.newPage({viewport: {width, height: 900}, reducedMotion: 'reduce'});
      page.on('pageerror', error => errors.push(error.message));
      const consoleErrors = [];
      page.on('console', message => {if (message.type() === 'error') consoleErrors.push(message.text());});
      const posts = [];
      const receipts = [];
      let rejectNext = false;
      let failure = '';
      await page.route('http://lixity.test/**', async route => {
        const request = route.request();
        if (request.url().endsWith('/api/site-export-report')) {
          receipts.push(request.postDataJSON());
          await route.fulfill({contentType:'application/json', body:'{"ok":true}'});
          return;
        }
        if (request.url().endsWith('/api/site-export')) {
          posts.push(request.postDataJSON());
          if (failure === 'network') return route.abort('failed');
          if (failure === 'http') return route.fulfill({status:502, contentType:'text/html', body:'Synthetic proxy error'});
          if (failure === 'html') return route.fulfill({contentType:'text/html', body:'Synthetic non-ZIP response'});
          if (failure === 'zip') return route.fulfill({contentType:'application/zip', body:'Not a ZIP'});
          if (rejectNext) {
            rejectNext = false;
            await route.fulfill({status:409, contentType:'application/json', body:JSON.stringify({message:'Synthetic context changed.'})});
            return;
          }
          await route.fulfill({contentType: 'application/zip', headers:{'X-Lixity-Export-ID':'a'.repeat(32)},
            body: Buffer.from('504b0506000000000000000000000000000000000000', 'hex')});
        } else await route.fulfill({contentType: 'text/html',
          body:request.url().endsWith('/empty') ? fixture.empty : fixture.live});
      });
      await page.goto('http://lixity.test/');
      await page.locator('#project-actions').evaluate(element => {element.open = true;});
      await page.locator('#btn-site-export').click();
      await expect(page.locator('#modal-site-export')).toBeVisible();
      await expect(page.locator('#site-export-mode')).toHaveValue('chapters');
      await expect(page.locator('#site-export-download')).toBeDisabled();
      const chapterChoice = page.locator('#site-export-chapter-choices input[value="1"]');
      await chapterChoice.check();
      if (['de', 'en'].includes(locale)) await page.locator('#modal-site-export').screenshot({
        path:path.join(artifacts, `website-selected-chapters-${locale}-${width}.png`),
      });
      const selectedDownload = page.waitForEvent('download');
      await page.locator('#site-export-download').click();
      await selectedDownload;
      assert.deepEqual(posts.pop(), {project_token:'selected-manuscript-context', include_research:false,
        include_source_files:false, mode:'reader', chapter_numbers:[1], expected_source_sha256:'b'.repeat(64)});
      await page.locator('#site-export-mode').selectOption('review');
      await expect(page.locator('#site-export-research')).not.toBeChecked();
      await expect(page.locator('#site-export-sources')).not.toBeChecked();
      await expect(page.locator('#site-export-sources')).toBeDisabled();
      if (locale === 'en') await page.locator('#modal-site-export').screenshot({path:path.join(artifacts, `website-dialog-${width}.png`)});
      await page.locator('#site-export-research').check();
      await page.locator('#site-export-sources').check();
      await page.locator('#site-export-research').uncheck();
      await expect(page.locator('#site-export-sources')).not.toBeChecked();
      await expect(page.locator('#site-export-sources')).toBeDisabled();
      if (locale === 'en') await page.evaluate(() => {
        window.testOriginalAnchorClick = HTMLAnchorElement.prototype.click;
        HTMLAnchorElement.prototype.click = function() {
          if (this.download && document.activeElement instanceof HTMLElement) document.activeElement.blur();
          return window.testOriginalAnchorClick.call(this);
        };
      });
      const downloaded = page.waitForEvent('download');
      await page.locator('#site-export-download').click();
      const download = await downloaded;
      if (locale === 'en') {
        await expect(page.locator('#site-export-download')).toBeFocused();
        await page.evaluate(() => { HTMLAnchorElement.prototype.click = window.testOriginalAnchorClick; });
      }
      assert.equal(download.suggestedFilename(), 'lixity-reading-website.zip');
      assert.deepEqual(posts, [{project_token: 'selected-manuscript-context', include_research: false, include_source_files: false}]);
      if (locale === 'en') {
        await page.evaluate(() => {
          HTMLAnchorElement.prototype.click = function() {
            if (this.download) document.querySelector('#modal-site-export [data-close-modal]').focus();
            return window.testOriginalAnchorClick.call(this);
          };
        });
        const secondDownload = page.waitForEvent('download');
        await page.locator('#site-export-download').click();
        await secondDownload;
        await expect(page.locator('#modal-site-export [data-close-modal]').first()).toBeFocused();
        await page.evaluate(() => { HTMLAnchorElement.prototype.click = window.testOriginalAnchorClick; });
        for (const mode of ['reader','companion']) {
          await page.locator('#site-export-mode').selectOption(mode);
          if (mode === 'reader') await expect(page.locator('#site-export-download')).toBeEnabled();
          await expect(page.locator('#site-export-research')).toBeHidden();
          await page.locator('#site-export-profile').selectOption('public');
          await page.locator('#site-export-max-chapter').selectOption('1');
          if (mode === 'reader') {
            await assertSelectGeometry(page.locator('#site-export-mode'), `Export mode (${locale}, ${width}px)`);
            await assertSelectGeometry(page.locator('#site-export-profile'), `Export profile (${locale}, ${width}px)`);
            await assertSelectGeometry(page.locator('#site-export-max-chapter'), `Chapter cap (${locale}, ${width}px)`);
            const [profile, chapter] = await Promise.all([
              page.locator('#site-export-profile').boundingBox(), page.locator('#site-export-max-chapter').boundingBox(),
            ]);
            assert.ok(Math.abs(profile.height - chapter.height) < 1, 'The profile field has natural height when the row wraps');
            const chapters = page.locator('#site-export-analysis-chapters');
            const language = page.locator('#site-export-analysis-language');
            const full = page.locator('#site-export-analysis-full');
            for (const option of [chapters, language, full]) { await expect(option).toBeVisible(); await expect(option).not.toBeChecked(); }
            await chapters.check(); await language.check(); await full.check();
            await expect(chapters).not.toBeChecked(); await expect(language).not.toBeChecked();
            await chapters.check(); await expect(full).not.toBeChecked();
            await language.check();
            await page.keyboard.press('Escape'); await page.locator('#btn-site-export').click();
            await expect(page.locator('#site-export-mode')).toHaveValue('reader');
            await expect(page.locator('#site-export-profile')).toHaveValue('public');
            await expect(chapters).toBeChecked(); await expect(language).toBeChecked();
          } else await expect(page.locator('#site-export-analysis-options')).toBeHidden();
          await expect(page.locator('#site-export-sources')).toBeEnabled();
          await page.locator('#modal-site-export').screenshot({path:path.join(artifacts, `website-dialog-${mode}-${width}.png`)});
          const modeDownload=page.waitForEvent('download');
          await page.locator('#site-export-download').click();
          await modeDownload;
          assert.deepEqual(posts.at(-1),{project_token:'selected-manuscript-context', include_research:false,
            include_source_files:false,mode,publication_profile:'public',max_chapter:1,
            ...(mode === 'reader' ? {analysis_sections:['chapters','language']} : {})});
        }
        await page.locator('#site-export-sources').check();
        await page.keyboard.press('Escape');
        await page.locator('#btn-site-export').click();
        await expect(page.locator('#site-export-mode')).toHaveValue('companion');
        await expect(page.locator('#site-export-profile')).toHaveValue('public');
        await expect(page.locator('#site-export-max-chapter')).toHaveValue('1');
        await expect(page.locator('#site-export-sources')).toBeChecked();
        await expect(page.locator('#site-export-preflight')).toBeHidden();
        await page.evaluate(() => window.LixityPublicationSettings.accepted({
          public:{title:'Selected public context', introduction:'', entries:[]},
          other:{title:'Other context', introduction:'', entries:[]},
        }));
        await expect(page.locator('#site-export-sources')).not.toBeChecked();
        await page.locator('#site-export-sources').check();
        await page.locator('#site-export-profile').selectOption('other');
        await expect(page.locator('#site-export-sources')).not.toBeChecked();
        await page.locator('#site-export-profile').selectOption('public');
        await page.locator('#site-export-sources').check();
        await page.evaluate(() => window.LixityPublicationSettings.accepted({}));
        await expect(page.locator('#site-export-profile')).toHaveValue('');
        await expect(page.locator('#site-export-max-chapter')).toHaveValue('');
        await expect(page.locator('#site-export-sources')).not.toBeChecked();
        await expect(page.locator('#site-export-download')).toBeDisabled();
        await page.evaluate(() => window.LixityPublicationSettings.accepted({public: {title:'Selected public context', introduction:'', entries:[]}}));
        await page.locator('#site-export-profile').selectOption('public');
        await page.locator('#site-export-max-chapter').selectOption('1');
        await page.evaluate(() => { document.body.dataset.manuscriptProjectToken = 'other-project-context'; });
        await expect(page.locator('#site-export-mode')).toHaveValue('chapters');
        await expect(page.locator('#site-export-profile')).toHaveValue('');
        await expect(page.locator('#site-export-max-chapter')).toHaveValue('');
        await expect(page.locator('#site-export-sources')).not.toBeChecked();
        await page.locator('#site-export-mode').selectOption('review');
        let releaseOldExport, reportStarted;
        const oldExportWaiting = new Promise(resolve => { releaseOldExport = resolve; });
        const oldExportStarted = new Promise(resolve => { reportStarted = resolve; });
        let lateDownloads = 0;
        page.on('download', () => { lateDownloads++; });
        await page.route('**/api/site-export', async route => {
          reportStarted(); await oldExportWaiting;
          await route.fulfill({contentType:'application/zip', body:Buffer.from('504b0506000000000000000000000000000000000000', 'hex')});
        }, {times:1});
        await page.locator('#site-export-download').click(); await oldExportStarted;
        await page.evaluate(() => { document.body.dataset.manuscriptProjectToken = 'third-project-context'; });
        releaseOldExport();
        await expect(page.locator('#site-export-download')).toBeDisabled();
        assert.equal(lateDownloads, 0, 'A late ZIP must not download in a different project context');
        await page.keyboard.press('Escape');
        await page.evaluate(() => { document.body.dataset.manuscriptProjectToken = 'selected-manuscript-context'; });
        await page.locator('#btn-site-export').click();
        await page.locator('#site-export-mode').selectOption('review');
      }
      if (locale !== 'en') {
        await page.locator('#site-export-mode').selectOption('reader');
        await page.locator('#site-export-profile').selectOption('public');
        await expect(page.locator('#site-export-analysis-options')).toBeVisible();
        await expect(page.locator('#site-export-analysis-full')).not.toBeChecked();
        await page.locator('#site-export-analysis-language').check();
        if (locale === 'de') await page.locator('#modal-site-export').screenshot({path:path.join(artifacts, `website-analysis-de-${width}.png`)});
        // Native selection focuses this control before hiding the checked option.
        await page.locator('#site-export-mode').focus();
        await page.locator('#site-export-mode').selectOption('companion');
        await expect(page.locator('#site-export-analysis-options')).toBeHidden();
        await page.locator('#site-export-profile').selectOption('public');
        await page.locator('#site-export-max-chapter').selectOption('1');
        await expect(page.locator('#site-export-download')).toBeEnabled();
        assert.ok(await page.locator('#modal-site-export').evaluate(element => element.scrollWidth <= element.clientWidth + 1));
        await page.locator('#site-export-mode').selectOption('review');
      }
      if (locale === 'en') {
        await page.locator('#site-export-research').check();
        await page.locator('#site-export-sources').check();
        rejectNext = true;
        await page.locator('#site-export-download').click();
        await expect(page.locator('#site-export-status.err')).toContainText('Synthetic context changed.');
        await expect(page.locator('#site-export-research')).toBeChecked();
        await expect(page.locator('#site-export-sources')).toBeChecked();
        const retryDownload = page.waitForEvent('download');
        await page.locator('#site-export-download').click();
        await retryDownload;
        assert.deepEqual(posts.slice(-2), Array(2).fill({project_token:'selected-manuscript-context', include_research:true, include_source_files:true}));
        for (const [kind, detail] of [
          ['network', 'could not reach the application'],
          ['http', 'HTTP 502'],
          ['html', 'Content-Type: text/html'],
          ['zip', 'could not be read as a valid ZIP'],
        ]) {
          failure = kind;
          if (kind === 'html') {
            // Error text resizes the dialog while a pointer can remain at the
            // control edge. Hover feedback must not move its own hit target.
            for (const id of ['site-export-check', 'site-export-download']) {
              await page.mouse.move(0, 0);
              const button = page.locator('#' + id);
              const box = await button.boundingBox();
              await page.mouse.move(box.x + box.width / 2, box.y + box.height - .5);
              const positions = await button.evaluate(async node => {
                const result = [];
                for (let frame = 0; frame < 8; frame++) {
                  await new Promise(resolve => requestAnimationFrame(resolve));
                  result.push(node.getBoundingClientRect().y);
                }
                return result;
              });
              assert.ok(Math.max(...positions) - Math.min(...positions) < .25,
                `A stationary pointer at ${id}'s edge keeps a stable target: ${positions}`);
            }
          }
          await page.locator('#site-export-download').click();
          await expect(page.locator('#site-export-status.err')).toContainText(detail);
          await expect(page.locator('#site-export-download')).toBeEnabled();
          await expect(page.locator('#site-export-research')).toBeChecked();
          await expect(page.locator('#site-export-sources')).toBeChecked();
          if (kind === 'html') {
            await page.locator('#modal-site-export').screenshot({path:path.join(artifacts, `website-error-${width}.png`)});
          }
        }
        failure = '';
        await page.evaluate(() => {
          window.lixityOriginalResponseBlob = Response.prototype.blob;
          Response.prototype.blob = async () => {throw new DOMException('Synthetic private-looking detail', 'AbortError');};
        });
        await page.locator('#site-export-download').click();
        await expect(page.locator('#site-export-status.err')).toContainText('could not finish reading');
        await expect(page.locator('#site-export-status.err')).not.toContainText('Synthetic private-looking detail');
        await expect.poll(() => receipts.at(-1)).toEqual({
          export_id:'a'.repeat(32), stage:'response_read', error_name:'AbortError',
        });
        await page.evaluate(() => {Response.prototype.blob = window.lixityOriginalResponseBlob;});
        await page.evaluate(() => {
          window.lixityOriginalCreateObjectURL = URL.createObjectURL;
          URL.createObjectURL = () => {throw new TypeError('Synthetic download failure');};
        });
        await page.locator('#site-export-download').click();
        await expect(page.locator('#site-export-status.err')).toContainText('browser could not start the download');
        await expect(page.locator('#site-export-status.err')).not.toContainText('Synthetic download failure');
        await expect.poll(() => receipts.at(-1)).toEqual({
          export_id:'a'.repeat(32), stage:'download_start', error_name:'TypeError',
        });
        await page.evaluate(() => {URL.createObjectURL = window.lixityOriginalCreateObjectURL;});
        const recoveredDownload = page.waitForEvent('download');
        await page.locator('#site-export-download').click();
        await recoveredDownload;
        await expect(page.locator('#site-export-status.ok')).toBeVisible();
        await expect.poll(() => receipts.at(-1)).toEqual({
          export_id:'a'.repeat(32), stage:'download_started', error_name:null,
        });
        assert.ok(!JSON.stringify(receipts).includes('private-looking'));
        assert.ok(!consoleErrors.some(message => message.includes('Synthetic private-looking detail')));
      }
      const dialog = page.locator('#modal-site-export');
      assert.ok(await dialog.evaluate(element => element.scrollWidth <= element.clientWidth + 1));
      await page.keyboard.press('Escape');
      try { await expect(page.locator('#btn-site-export')).toBeFocused(); }
      catch (error) {
        const state = await page.evaluate(() => ({
          focused: document.activeElement?.outerHTML.slice(0, 500),
          dialogOpen: document.querySelector('#modal-site-export').open,
          actionsOpen: document.querySelector('#project-actions').open,
          hasFocus: document.hasFocus(),
        }));
        throw new Error(`focus ${locale}/${width}: ${JSON.stringify(state)}`, {cause:error});
      }
      await page.goto('http://lixity.test/empty');
      await page.locator('#project-actions').evaluate(element => {element.open = true;});
      await page.locator('#btn-site-export').click();
      await page.locator('#site-export-mode').selectOption('reader');
      await expect(page.locator('#site-export-profile')).toBeDisabled();
      await expect(page.locator('#site-export-profile-state')).toHaveText(fixture.manuscript_only);
      await expect(page.locator('#site-export-max-chapter')).toBeEnabled();
      await expect(page.locator('#site-export-download')).toBeEnabled();
      await expect(page.locator('#site-export-sources')).toBeDisabled();
      if (['de', 'en'].includes(locale)) await page.locator('#modal-site-export').screenshot({
        path:path.join(artifacts, `empty-profiles-${locale}-${width}.png`),
      });
      await page.locator('#site-export-edit-profiles').click();
      await expect(page.locator('#modal-site-export')).not.toBeVisible();
      await expect(page.locator('[data-site-publication-add-profile]')).toBeFocused();
      await page.locator('[data-site-publication-add-profile]').click();
      await page.locator('[data-site-publication-field=id]').fill('draft');
      await page.locator('[data-site-publication-field=title]').fill('PRIVATE_SYNTHETIC_DRAFT');
      await page.locator('#btn-site-export').click();
      await page.locator('#site-export-mode').selectOption('reader');
      await expect(page.locator('#site-export-profile-draft')).toHaveText(fixture.unsaved_profiles);
      await expect(page.locator('#site-export-profile option')).toHaveCount(1);
      await expect(page.locator('#site-export-download')).toBeEnabled();
      await expect.poll(() => receipts.at(-1)?.stage).toBe('profiles_empty');
      assert.ok(!JSON.stringify(receipts).includes('PRIVATE_SYNTHETIC_DRAFT'));
      await page.keyboard.press('Escape');
      await page.route('http://lixity.test/**', route => route.fulfill({contentType: 'text/html', body: fixture.readonly}));
      const requests = [];
      page.on('request', request => requests.push(request.url()));
      await page.goto('http://lixity.test/');
      await expect(page.locator('.site-read-only-notice')).toHaveText(fixture.notice);
      for (const selector of ['#tab-view-project', '#project-actions', '#research-setup-guide', '#research-tab-search', '#research-tab-grounding', '#research-revision-edit-tab']) {
        await expect(page.locator(selector)).toBeHidden();
      }
      await page.locator('#tab-view-analysis').focus();
      await page.keyboard.press(width >= 1100 ? 'End' : 'End');
      await expect(page.locator('#tab-view-research')).toBeFocused();
      await page.locator('#tab-view-analysis').click();
      const blocked = await page.evaluate(async () => {
        try { await fetch('/api/site-export', {method:'POST'}); return false; } catch (_) { return true; }
      });
      assert.equal(blocked, true);
      assert.deepEqual(requests, ['http://lixity.test/']);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (locale === 'en') await page.screenshot({path: path.join(artifacts, `read-only-${width}.png`), fullPage: false});
      await page.close();
    }
    assert.deepEqual(errors, []);
    console.log('Read-only/native export desktop/mobile seven-locale checks passed:', artifacts);
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
