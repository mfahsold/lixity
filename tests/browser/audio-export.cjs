// Real native routes: scoped exports, provider settings/rendering and local audit.
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');

(async () => {
  const browser = await launchChromium();
  const artifacts = fs.mkdtempSync('/tmp/lixity-audio-export-browser-');
  try {
    for (const width of [1440, 320]) {
      const folder = path.join(artifacts, String(width)); fs.mkdirSync(folder);
      const server = await startNativeServer(`
import json, os, sys, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from lixity.server import LixityServerHandler
from lixity.speech import generate_silence_wav
import lixity.speech_status as status
base = Path(sys.argv[1]); root = base / 'project'; root.mkdir()
os.environ['XDG_DATA_HOME'] = str(base / 'app-data')
os.environ['XDG_CACHE_HOME'] = str(base / 'cache')
source = root / 'draft.md'
source.write_text('## First\\n\\nThe red bird sings.\\n\\nThe blue bird answers.\\n\\n## Second\\n\\nThe river flows.\\n')
(root / 'lixity.toml').write_text('language="en"\\nmanuscript="draft.md"\\n')
audio = base / 'chapter.wav'; audio.write_bytes(generate_silence_wav(1))
requests = base / 'requests.json'; requests.write_text('[]')
class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        rows = json.loads(requests.read_text()); rows.append(payload); requests.write_text(json.dumps(rows))
        data = generate_silence_wav(8 if payload.get("input") == "The red bird sings." else 0.1)
        self.send_response(200); self.send_header('Content-Type','audio/wav')
        self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *args): pass
provider = ThreadingHTTPServer(('127.0.0.1',0), Provider)
threading.Thread(target=provider.serve_forever, daemon=True).start()
status.worker_health = lambda target, **kwargs: {'target':target,'state':'unavailable','model':None}
LixityServerHandler.workspace_root = str(root)
LixityServerHandler.source_input = str(source)
LixityServerHandler.exports_dir = str(base / 'exports')
LixityServerHandler.language = 'en'
LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1',0),LixityServerHandler)
print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}', 'provider':f'http://127.0.0.1:{provider.server_port}/v1',
                  'source':str(source),'requests':str(requests),'audio':str(audio)}),flush=True)
server.serve_forever()
`, folder);
      const page = await browser.newPage({viewport: {width, height: 960}});
      const errors = [], clientEvents = [];
      page.on('pageerror', error => errors.push(error.message));
      const clientRoute = server.fixture.url + '/api/audio-client-diagnostic';
      page.on('request', request => { if (request.url() === clientRoute) clientEvents.push(request.postDataJSON()); });
      const clientEvent = event => page.waitForResponse(response => response.url() === clientRoute &&
        response.request().postDataJSON().event === event);
      const before = fs.readFileSync(server.fixture.source);
      try {
        await page.goto(server.fixture.url);
        assert.equal(await page.locator('#reader-speech').getAttribute('data-help'),
          await page.evaluate(() => uiLabel('speech_reader_help')),
          'Audio-capable workspaces describe rendering and plan export');
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech-output').click();
        await page.waitForFunction(() => document.querySelector('#speech-name')?.value === 'Narrator');
        const runtimeHint = page.locator('#speech-runtime-hint');
        assert.match(await runtimeHint.textContent(), /worker on This computer was unavailable/i);
        await page.locator('.speech-render-section').getByRole('link', {name:'Speech service setup'}).waitFor();
        assert.equal(await page.locator('#modal-speech').evaluate(dialog => dialog.matches('.speech-docked[open]:not(:modal)')), true,
          'The project shortcut opens chapter output beside the manuscript');
        assert.equal(await page.locator('#settings-form #settings-speech-output').count(), 0,
          'Audio actions are separate from applying project settings');
        assert.equal(await page.locator('.speech-export-section').evaluate(section => section.open), false);
        await page.locator('.speech-export-section > summary').click();
        assert.equal(await page.locator('.speech-export-section [data-speech-action=direction_plan]').isVisible(), true);
        assert.equal(await page.evaluate(() => Boolean(document.querySelector('.speech-render-section')
          .compareDocumentPosition(document.querySelector('.speech-export-section')) & Node.DOCUMENT_POSITION_FOLLOWING)), true,
          'Chapter output places synthesis before portable export');
        assert.equal(await page.locator('[data-speech-action=chapter_render]').evaluate(button => button.classList.contains('primary')), true);
        assert.equal(await page.locator('#speech-export_scope').inputValue(), 'chapter');
        await page.locator('[data-speech-action=direction_plan]').click();
        await page.waitForSelector('[data-speech-action=export_json]');
        assert.match(await page.locator('.speech-plan').textContent(), /The blue bird answers/);
        assert.doesNotMatch(await page.locator('.speech-plan').textContent(), /The river flows/);
        assert.doesNotMatch(await page.locator('#speech-status').textContent(), /Queued/);
        const chapterDownload = page.waitForEvent('download');
        await page.locator('[data-speech-action=export_json]').click();
        const chapter = JSON.parse(fs.readFileSync(await (await chapterDownload).path(), 'utf8'));
        assert.equal(chapter.schema_version, 'lixity-audio-timeline/1');
        assert.ok(chapter.segments.some(row => row.text === 'The blue bird answers.'));
        await page.locator('#speech-export_scope').selectOption('manuscript');
        await page.locator('[data-speech-action=direction_plan]').click();
        await page.waitForFunction(() => document.querySelector('.speech-plan')?.textContent.includes('The river flows'));
        const ssmlDownload = page.waitForEvent('download');
        await page.locator('[data-speech-action=export_ssml]').click();
        const ssml = fs.readFileSync(await (await ssmlDownload).path(), 'utf8');
        assert.match(ssml, /xml:lang="en"/); assert.match(ssml, /The river flows/);
        assert.deepEqual(JSON.parse(fs.readFileSync(server.fixture.requests)), []);
        await page.locator('.speech-plan').screenshot({path: path.join(folder, 'export.png')});
        await page.locator('.settings-section').filter({has: page.locator('#speech-audit_audio')}).locator('summary').click();
        const auditScope = page.locator('#speech-audit_scope');
        assert.equal(await auditScope.inputValue(), 'chapter');
        await page.locator('#speech-audit_audio').setInputFiles(server.fixture.audio);
        const auditRequest = page.waitForRequest(request => request.url().endsWith('/api/audio-audit'));
        await page.locator('[data-speech-action=audit_run]').click();
        const auditPayload = (await auditRequest).postDataJSON();
        assert.equal(auditPayload.mode, 'chapter', 'Manuscript plan scope does not change the comparison scope');
        assert.equal(auditPayload.chapter, 1);
        assert.equal(Object.hasOwn(auditPayload, 'profile'), false);
        assert.equal(Object.hasOwn(auditPayload, 'profile_id'), false, 'The audit resolves the saved voice on the server');
        await page.waitForSelector('[data-speech-action=audit_download]');
        const auditDownload = page.waitForEvent('download');
        await page.locator('[data-speech-action=audit_download]').click();
        const audit = JSON.parse(fs.readFileSync(await (await auditDownload).path(), 'utf8'));
        assert.equal(audit.alignment.status, 'unknown');
        const transcript = {schema_version: 'lixity-audio-transcript/1', model: 'synthetic',
          audio_sha256: crypto.createHash('sha256').update(fs.readFileSync(server.fixture.audio)).digest('hex'),
          words: 'First The red bird sings The bird answers Second The river flows'.split(' ').map((text, i) => ({text, start: i * 0.05, end: i * 0.05 + 0.04}))};
        await auditScope.selectOption('manuscript');
        await page.locator('#speech-audit_transcript').setInputFiles({name: 'transcript.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(transcript))});
        assert.equal(await page.locator('[data-speech-action=audit_download]').count(), 0, 'Changing evidence clears stale audit results');
        await page.locator('[data-speech-action=audit_run]').click();
        await page.waitForSelector('[data-speech-action=audit_download]');
        const comparedDownload = page.waitForEvent('download');
        await page.locator('[data-speech-action=audit_download]').click();
        const compared = JSON.parse(fs.readFileSync(await (await comparedDownload).path(), 'utf8'));
        assert.equal(compared.alignment.status, 'compared');
        assert.deepEqual(compared.alignment.missing_words.map(row => row.text), ['blue']);
        const missing = page.locator('li').filter({hasText:/^blue/}).getByRole('button', {name:'Listen in context'});
        await page.locator('details').filter({has:page.locator('li').filter({hasText:/^blue/})}).last().locator(':scope > summary').click();
        await missing.click();
        await page.waitForFunction(()=>document.querySelector('#speech-audio-player')?.currentSrc.startsWith('blob:'));
        const otherAudio = Buffer.from(fs.readFileSync(server.fixture.audio));
        otherAudio[otherAudio.length - 2] ^= 1;
        const secondTranscript = {...transcript, audio_sha256:crypto.createHash('sha256').update(otherAudio).digest('hex'),
          words:transcript.words.map(word=>({...word,start:word.start+0.2,end:word.end+0.2}))};
        await page.locator('#speech-audit_audio').setInputFiles({name:'second.wav',mimeType:'audio/wav',buffer:otherAudio});
        await page.locator('#speech-audit_transcript').setInputFiles({name:'second.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(secondTranscript))});
        await page.locator('[data-speech-action=audit_run]').click();
        await page.waitForSelector('[data-speech-action=audit_download]');
        await page.locator('#speech-tab-direction').click();
        const passage = page.locator('#speech-direction_passage');
        const target = await passage.locator('option').filter({hasText:'The blue bird answers.'}).getAttribute('value');
        await passage.selectOption(target);
        const clips = page.locator('.speech-direction-selection [data-speech-action=audit_listen]');
        assert.match(await clips.allTextContents().then(values=>values.join(' ')), /chapter.wav.*blue/);
        assert.match(await clips.allTextContents().then(values=>values.join(' ')), /second.wav.*blue/);
        await clips.filter({hasText:'second.wav'}).first().click();
        await page.locator('#speech-tab-output').click();
        await page.locator('.speech-run-options > summary').click();
        await page.locator('#speech-ignore-direction').check();
        await page.locator('#speech-reuse').uncheck();
        await page.locator('#speech-tab-direction').click();
        assert.equal(await page.locator('#speech-export_scope').inputValue(), 'manuscript');
        assert.equal(await page.locator('#speech-ignore-direction').isChecked(), true,
          'Switching between the passage and output controls keeps the overrides for this run');
        await page.locator('#speech-tab-output').click();
        assert.equal(await page.locator('#speech-reuse').isChecked(), false);
        await page.locator('#modal-speech [data-speech-action=close]').click();
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech-output').click();
        await page.waitForFunction(() => !document.querySelector('[data-speech-action=direction_plan]').disabled);
        assert.equal(await page.locator('#speech-export_scope').inputValue(), 'chapter');
        assert.equal(await auditScope.inputValue(), 'chapter');
        for (const field of ['audit_audio', 'audit_transcript']) {
          assert.equal(await page.locator('#speech-' + field).evaluate(input => input.files.length), 0,
            'A fresh run must not attach the previous recording or transcript');
        }
        assert.equal(await page.locator('#speech-ignore-direction').isChecked(), false);
        assert.equal(await page.locator('#speech-reuse').isChecked(), true);
        await page.locator('#modal-speech [data-speech-action=close]').click();
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech').click();
        await page.waitForFunction(() => !document.querySelector('[data-speech-action=schema_preview]')?.hidden);
        await page.locator('[data-speech-action=schema_preview]').click();
        await page.waitForFunction(() => document.querySelector('#speech-schema-review')?.textContent.includes('lixity-audio-settings/6'));
        assert.match(await page.locator('#speech-schema-review').textContent(), /implicit narrator/);
        await page.locator('[data-speech-action=schema_apply]').click();
        await page.waitForFunction(() => !document.querySelector('#modal-speech')?.open);
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech').click();
        await page.waitForFunction(() => document.querySelector('#speech-name')?.value === 'Narrator');
        await page.locator('#speech-engine').selectOption('openai-compatible');
        assert.equal(await page.locator('#speech-worker-guide').isVisible(), false,
          'The native worker setup guide is hidden for external providers');
        await page.locator('#speech-base_url').fill(server.fixture.provider);
        await page.locator('#speech-provider_model').fill('synthetic-model');
        await page.locator('#speech-provider_voice').fill('synthetic-voice');
        await page.locator('#speech-provider_language').fill('en');
        // Render the provider's canonical WAV at its native speed.
        await page.locator('#speech-speed').fill('1.0');
        await page.locator('#modal-speech').screenshot({path: path.join(folder, 'provider.png')});
        await page.locator('[data-speech-action=save]').click();
        await page.waitForFunction(() => !document.querySelector('#modal-speech')?.open);
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech-output').click();
        await page.waitForFunction(() => document.querySelector('#speech-engine')?.value === 'openai-compatible');
        assert.equal(await page.locator('#speech-target').isVisible(), false,
          'One available execution target does not require a choice');
        const previewResponse = page.waitForResponse(response => response.url() === server.fixture.url + '/api/speech-render');
        await page.locator('[data-speech-action=preview]').click();
        const diagnosticId = (await previewResponse).headers()['x-lixity-diagnostic-id'];
        assert.match(diagnosticId, /^[a-f0-9]{16}$/);
        await page.waitForFunction(() => !document.querySelector('#speech-audio-player')?.hidden);
        const played = clientEvent('generated_audio_playing');
        await page.locator('.speech-playback').getByRole('button', {name: 'Play', exact: true}).click();
        assert.equal((await played).status(), 204);
        await page.locator('.speech-render-excerpt > summary').click();
        assert.equal(await page.locator('.speech-render-excerpt .ctl-note').innerText(), 'The red bird sings.');
        await page.locator('[data-speech-action=preview_ending]').click();
        assert.ok(await page.locator('#speech-audio-player').evaluate(audio => audio.currentTime >= audio.duration - 5.1 && audio.currentTime < audio.duration - 4));
        await page.locator('[data-speech-action=preview_start]').click();
        assert.ok(await page.locator('#speech-audio-player').evaluate(audio => audio.currentTime < 1));
        const failed = clientEvent('generated_audio_failed');
        await page.locator('#speech-audio-player').evaluate(audio => {
          Object.defineProperty(audio, 'error', {value: {message: 'PRIVATE_MEDIA_ERROR'}});
          audio.dispatchEvent(new Event('error'));
          audio.dispatchEvent(new Event('error'));
          audio.dispatchEvent(new Event('playing'));
        });
        assert.equal((await failed).status(), 204);
        const requests = JSON.parse(fs.readFileSync(server.fixture.requests));
        assert.ok(requests.length > 0); assert.equal(requests[0].model, 'synthetic-model');
        assert.equal(requests[0].voice, 'synthetic-voice');
        await page.locator('[data-speech-action=chapter_render]').click();
        await page.waitForFunction(() => !document.querySelector('#speech-audio-player')?.hidden);
        const chapterRequests = JSON.parse(fs.readFileSync(server.fixture.requests));
        assert.ok(chapterRequests.some(row => row.input === 'The blue bird answers.'), 'Chapter rendering includes later paragraphs');
        await page.locator('[data-speech-action=chapter_render]').click();
        await page.waitForFunction(() => !document.querySelector('#speech-audio-player')?.hidden);
        assert.equal(JSON.parse(fs.readFileSync(server.fixture.requests)).length, chapterRequests.length, 'An unchanged external chapter reuses its cached audio');
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
        const editions = page.locator('.speech-editions');
        await editions.locator(':scope > summary').click();
        await editions.locator('details > summary').first().click();
        const editionName = 'Generated reading ' + width;
        await page.locator('#speech-edition_name').fill(editionName);
        await page.locator('#speech-edition_language').fill('en');
        await page.locator('#speech-edition_include').uncheck();
        await editions.locator('[data-speech-action=edition_create]').click();
        await page.waitForFunction(name=>document.querySelector('#speech-edition_select').selectedOptions[0]?.textContent.includes(name),editionName);
        await editions.locator('[data-speech-action=edition_fill]').click();
        await page.waitForFunction(()=> {
          const chapters = [...document.querySelectorAll('.speech-editions details[data-slot] > summary')];
          return chapters.length > 0 && chapters.every(summary=>/\d+\.\d s/.test(summary.textContent));
        });
        const typography = await (await page.waitForFunction(() => {
          const element = document.querySelector('.edition-chapter-summary');
          if (!element?.querySelector('.decision-status') || !element.getClientRects().length) return false;
          return ['.section-heading', '.decision-status', '.ctl-note'].map(selector => {
            const item = element.querySelector(selector);
            return [getComputedStyle(item).fontSize, item.getBoundingClientRect().top];
          });
        })).jsonValue();
        assert.deepEqual(typography.map(role => role[0]), ['16px', '14px', '13px']);
        assert.ok(typography[0][1] < typography[1][1] && typography[1][1] < typography[2][1],
          'The closed chapter identifies the current take before recording metadata');
        await editions.locator('.edition-chapter-summary').first().evaluate(summary => summary.scrollIntoView({block: 'center'}));
        await page.screenshot({path: path.join(folder, 'selected-take.png')});
        const completedRequests = JSON.parse(fs.readFileSync(server.fixture.requests)).length;
        await page.route(server.fixture.url + '/', async route => {
          const response = await route.fetch();
          const html = (await response.text()).replace('data-speech-render-capable="true"', 'data-speech-render-capable="false"');
          await route.fulfill({response, body: html});
        });
        await page.goto(server.fixture.url);
        await page.locator('#tab-view-project').click();
        await page.locator('#settings-speech-output').click();
        await page.waitForFunction(() => document.querySelector('#speech-engine')?.value === 'openai-compatible');
        assert.equal(await page.locator('[data-speech-action=preview]').isVisible(), false);
        assert.equal(await page.locator('[data-speech-action=chapter_render]').isVisible(), false);
        await page.locator('.speech-export-section > summary').click();
        await page.locator('[data-speech-action=direction_plan]').click();
        await page.waitForSelector('[data-speech-action=export_json]');
        assert.equal(JSON.parse(fs.readFileSync(server.fixture.requests)).length, completedRequests);
        assert.deepEqual(fs.readFileSync(server.fixture.source), before);
        assert.deepEqual(clientEvents, [
          {event: 'generated_audio_playing', diagnostic_id: diagnosticId},
          {event: 'generated_audio_failed', diagnostic_id: diagnosticId},
        ], 'Generated playback reports each outcome once, with only the submit diagnostic ID');
        assert.deepEqual(errors, []);
      } finally { await page.close(); await server.close(); }
    }
    const bootstrapFolder = path.join(artifacts, 'dutch-bootstrap'); fs.mkdirSync(bootstrapFolder);
    const bootstrap = await startNativeServer(`
import json, os, sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.server import LixityServerHandler
import lixity.speech_status as status
base = Path(sys.argv[1]); root = base / 'project'; root.mkdir()
os.environ['XDG_DATA_HOME'] = str(base / 'app-data')
source = root / 'draft.md'; source.write_text('De rivier stroomt.')
(root / 'lixity.toml').write_text('language="nl"\\nmanuscript="draft.md"\\n')
status.worker_health = lambda target, **kwargs: {'target':target,'state':'unavailable','model':None}
LixityServerHandler.workspace_root = str(root)
LixityServerHandler.source_input = str(source)
LixityServerHandler.exports_dir = str(base / 'exports')
LixityServerHandler.language = 'nl'
LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1',0),LixityServerHandler)
print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}'}),flush=True)
server.serve_forever()
`, bootstrapFolder);
    const page = await browser.newPage({viewport: {width: 320, height: 960}});
    try {
      await page.goto(bootstrap.fixture.url);
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-speech').click();
      await page.locator('[data-speech-action=schema_preview]').click();
      await page.waitForFunction(() => document.querySelector('#speech-schema-review')?.textContent.includes('lixity-audio-settings/6'));
      assert.match(await page.locator('#speech-schema-review').textContent(), /nog geen stem/);
      await page.locator('[data-speech-action=schema_apply]').click();
      await page.waitForFunction(() => !document.querySelector('#modal-speech')?.open);
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-speech-output').click();
      await page.waitForFunction(() => document.querySelector('#speech-chapter')?.options.length === 1);
      assert.equal(await page.locator('[data-speech-action=direction_plan]').isDisabled(), true, 'Unconfigured profiles cannot export a plan');
      await page.locator('#speech-edit-project-voice').click();
      assert.equal(await page.locator('#speech-tab-profiles').getAttribute('aria-selected'), 'true');
      const picker = page.locator('.speech-profile-picker');
      await picker.waitFor();
      assert.equal(await picker.locator('#speech-profile').isVisible(), false,
        'An empty project provides a create action without an empty selector');
      assert.ok((await picker.locator('.speech-choice-readout strong').textContent()).trim());
      await page.locator('[data-speech-action=create]').click();
      await page.locator('#speech-engine').selectOption('openai-compatible');
      assert.equal(await page.locator('#speech-provider_language').inputValue(), 'nl');
      await page.locator('#speech-base_url').fill('http://127.0.0.1:8000/v1');
      await page.locator('#speech-provider_model').fill('synthetic');
      await page.locator('#speech-provider_voice').fill('synthetic');
      const saveRequest = page.waitForRequest(request => request.url().endsWith('/api/settings'));
      await page.locator('[data-speech-action=save]').click();
      assert.equal((await saveRequest).postDataJSON().audio.profiles.narrator.language, 'nl');
      await page.waitForFunction(() => !document.querySelector('#modal-speech')?.open);
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-speech-output').click();
      await page.locator('.speech-export-section > summary').click();
      await page.locator('[data-speech-action=direction_plan]').click();
      await page.waitForSelector('[data-speech-action=export_json]');
      assert.match(await page.locator('.speech-plan').textContent(), /De rivier stroomt/);
    } finally { await page.close(); await bootstrap.close(); }
    console.log(`Audio export/provider/audit desktop+mobile passed: ${artifacts}`);
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
