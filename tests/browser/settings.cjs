const {openAnalysisSection} = require('./support/analysis-workflow.cjs');
const {assertSelectGeometry} = require('./support/select-geometry.cjs');
const {launchChromium, resolveAxe} = require('../../scripts/browser_tools.cjs');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {startNativeServer} = require('./support/native-server.cjs');

const {awaitHeld} = require('./support/await-held.cjs');

const {pythonFixture} = require('./support/python-fixture.cjs');
const root = path.resolve(__dirname, '../..');
const data = pythonFixture(`
import json
from tests.locales import LOCALES
from lixity.workspace_labels import WORKSPACE_LABELS
from lixity.language import get_language_profile
from lixity.models import CorpusConfig
from lixity.pipeline import analyze_document, resolve_document_config
from lixity.speech_profiles import audio_capabilities
from lixity.style_fingerprint import FingerprintThresholds, prepare_paragraph_layers
from lixity.ui import render_dashboard
from lixity.ui.dashboard import render_prepared_dashboard
from lixity.ui.render_contracts import DashboardOptions, DashboardRenderInput
text = ("## Eins\\n\\n" + "Ich gehe. Ich sehe den Regen. Ich höre die Stadt. Ich trinke Kaffee. " * 8
    + "\\n\\n## Zwei\\n\\n"
    + "Das Haus wurde verkauft und die Tür war verschlossen. Die Zeitung lag auf dem Tisch. " * 7)
config, language = resolve_document_config(text, "de")
result = analyze_document(text, config, FingerprintThresholds())
result.fingerprint.fdr_flagged = {1: ["asl"]}
baseline = render_dashboard(result.chapters, result.paragraphs, metrics=result.metrics,
    fingerprint=result.fingerprint, labels=language.labels, language_key="de", controls=True,
    enabled_actions=("analyze", "rebuild", "nda-draft"), nda_project_name="Synthetic project")
fixtures = {}
settings_input = DashboardRenderInput([], [], prepare_paragraph_layers([]))
for locale in LOCALES:
    labels = {**get_language_profile(locale).labels, **WORKSPACE_LABELS[locale]}
    checks = {"title": {"status":"missing", "value":None, "source":None},
              "author_name": {"status":"mismatch", "value":'Other <img src=x onerror=alert(1)> Writer', "source":"front_matter"}}
    fixtures[locale] = {"labels": labels, "loaded": render_prepared_dashboard(settings_input, DashboardOptions(controls=True,
         language_key=locale, current_language=locale, labels=labels, title="Synthetic project",
         project_author="Synthetic Writer", author_setting_enabled=True, identity_check=checks, project_token="a" * 64,
         enabled_actions=("analyze","nda-draft"), nda_project_name="Synthetic project",
         corpus_config=CorpusConfig(dialogue_paragraph_share=0.29))),
         "empty": render_dashboard([], [], controls=True, language_key=locale, labels=labels,
         enabled_actions=("analyze","nda-draft"))}
print(json.dumps({"baseline":baseline,"fixtures":fixtures,"audioCapabilities":audio_capabilities()}))
`, {root});
const identityArtifacts=require('node:fs').mkdtempSync('/tmp/lixity-project-identity-settings-');

// Hold an actual ready status response until the test changes its context.
// The browser marker is written on the next task after poll() consumed JSON,
// so a negative assertion cannot pass before the stale result was processed.
async function holdReadySpeechStatus(page) {
  let release, markHeld, heldId;
  const released = new Promise(resolve => { release = resolve; });
  const held = new Promise(resolve => { markHeld = resolve; });
  const pattern = '**/api/speech-job?*';
  const handler = async route => {
    const response = await route.fetch();
    const data = await response.json();
    if (!heldId && data.job?.state === 'ready') {
      heldId = data.job.id;
      markHeld(heldId);
      await released;
    }
    await route.fulfill({response});
  };
  await page.route(pattern, handler);
  return {
    async ready() {
      let timer;
      try {
        return await Promise.race([held, new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error('No ready speech response was captured')), 10000);
        })]);
      } finally { clearTimeout(timer); }
    },
    async deliver(id) {
      release();
      await page.waitForFunction(jobId => window.__speechStatusProcessed?.includes(jobId), id, {timeout:10000});
      await page.unroute(pattern, handler);
    },
  };
}

async function verifySyncProjectTokensHelper(browser) {
  const page = await browser.newPage();
  try {
    const oldSettings = '1'.repeat(64);
    const oldManuscript = '2'.repeat(64);
    const otherManuscript = '3'.repeat(64);
    const nextSettings = 'a'.repeat(64);
    const nextManuscript = 'b'.repeat(64);
    await page.setContent(`<!doctype html><body data-manuscript-project-token="${oldManuscript}">
      <form id="settings-form" data-project-token="${oldSettings}"></form>
      <form id="manuscript-pdf-form" data-project-token="${oldManuscript}"></form>
      <section id="workspace-reader" data-project-token="${otherManuscript}"></section>
    </body>`);
    for (const file of ['vendor/preact-11.3.0.min.js', 'vendor/htm-3.1.1.umd.js', 'component-layer.js']) {
      await page.addScriptTag({path: path.join(root, 'src/lixity/ui/assets', file)});
    }
    const outcome = await page.evaluate(({nextSettings, nextManuscript}) => {
      const invalid = window.LixityComponents.syncProjectTokens({
        project_token: 'not-a-token',
        manuscript_project_token: 'still-invalid',
      });
      const afterInvalid = {
        settings: document.getElementById('settings-form').dataset.projectToken,
        body: document.body.dataset.manuscriptProjectToken,
        pdfForm: document.getElementById('manuscript-pdf-form').dataset.projectToken,
        workspaceReader: document.getElementById('workspace-reader').dataset.projectToken,
      };
      const valid = window.LixityComponents.syncProjectTokens({
        project_token: nextSettings,
        manuscript_project_token: nextManuscript,
      });
      const afterValid = {
        settings: document.getElementById('settings-form').dataset.projectToken,
        body: document.body.dataset.manuscriptProjectToken,
        pdfForm: document.getElementById('manuscript-pdf-form').dataset.projectToken,
        workspaceReader: document.getElementById('workspace-reader').dataset.projectToken,
      };
      return {invalid, afterInvalid, valid, afterValid};
    }, {nextSettings, nextManuscript});
    assert.deepEqual(outcome.invalid, {projectToken: null, manuscriptProjectToken: null});
    assert.deepEqual(outcome.afterInvalid, {
      settings: oldSettings, body: oldManuscript, pdfForm: oldManuscript, workspaceReader: otherManuscript,
    });
    assert.deepEqual(outcome.valid, {projectToken: nextSettings, manuscriptProjectToken: nextManuscript});
    assert.deepEqual(outcome.afterValid, {
      settings: nextSettings, body: nextManuscript, pdfForm: nextManuscript, workspaceReader: otherManuscript,
    }, 'syncProjectTokens updates matching hosts without clobbering a host bound to another context');
  } finally {
    await page.close();
  }
}

async function verifyNativeDefaults(browser) {
  const artifacts=fs.mkdtempSync('/tmp/lixity-settings-defaults-native-');
  const server=await startNativeServer(`
import json, sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.server import LixityServerHandler
base = Path(sys.argv[1])
projects = []
for width in (1440, 320):
    root = base / str(width)
    root.mkdir()
    source = root / 'manuscript.md'
    source.write_text('# Synthetic settings project\\n\\n## One\\n\\nA bird crosses the quiet garden. I wait. We leave. We’re home.\\n', encoding='utf-8')
    config = root / 'lixity.toml'
    config.write_text('language = "en"\\nfdr_q = 0.05\\nmin_chapters = 7\\ndialogue_paragraph_share = 0.29\\n', encoding='utf-8')
    projects.append({'root': str(root), 'source': str(source), 'config': str(config), 'width':width})
LixityServerHandler.workspace_root = projects[0]['root']
LixityServerHandler.source_input = projects[0]['source']
LixityServerHandler.exports_dir = str(base / 'exports')
LixityServerHandler.refresh()
server = ThreadingHTTPServer(('127.0.0.1', 0), LixityServerHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'projects': projects}), flush=True)
server.serve_forever()
`,artifacts);
  try {
    for(const project of server.fixture.projects) {
      const {width}=project;
      const originals={config:fs.readFileSync(project.config),source:fs.readFileSync(project.source)};
      const page=await browser.newPage({viewport:{width,height:1000}});
      const errors=[];
      page.on('pageerror',error=>errors.push(error.message));
      page.on('console',message=>{if(['error','warning'].includes(message.type())) errors.push(message.text() + ' ' + (message.location().url ? new URL(message.location().url).pathname : ''));});
      const opened=await page.request.post(server.fixture.url+'/api/project-open',{data:{path:project.root}});
      assert.equal(opened.status(),200);
      await page.goto(server.fixture.url);
      await page.locator('#tab-view-project').click();
      assert.equal(await page.locator('#set-language').inputValue(),'en');
      const identitySummary=page.locator('#settings-identity > summary');
      await identitySummary.focus();
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('#project-identity-check').isVisible(),true);
      assert.equal(await page.locator('[data-identity-status=matched]').textContent(),data.fixtures.en.labels.project_identity_matched);
      assert.ok((await page.locator('#project-identity-check').textContent()).includes(data.fixtures.en.labels.project_identity_enter_author_name));
      await page.locator('#settings-thresholds > summary').click();
      await page.locator('#set-fdr-q').fill('0.02');
      await page.locator('#set-save-analysis-defaults').check();
      await page.locator('#settings-reset').click();
      assert.equal(await page.locator('#set-fdr-q').inputValue(),'0.05');
      assert.equal(await page.locator('#set-save-analysis-defaults').isChecked(),true,'Reset does not change the explicit save preference');
      assert.deepEqual(fs.readFileSync(project.config),originals.config,'Reset cannot save configuration');
      await page.locator('#set-save-analysis-defaults').uncheck();
      await page.locator('#set-fdr-q').fill('0.02');
      async function apply() {
        // Observe the transient success message before the click. On a slow
        // connection the next document can load before the response is read.
        const [{result,body}]=await Promise.all([
          page.waitForResponse(response=>response.url().endsWith('/api/settings'))
            .then(async result=>({result,body:await result.text()})),
          page.waitForEvent('load'),
          page.waitForFunction(label=>document.querySelector('#settings-save-status')?.textContent===label,
            data.fixtures.en.labels.settings_applied),
          page.locator('[data-action=settings]').click(),
        ]);
        const submitted=result.request().postDataJSON();
        assert.equal(result.status(),200,body);
        assert.equal(JSON.parse(body).ok,true);
        await page.locator('#tab-view-project').click();
        return submitted;
      }
      await apply();
      assert.deepEqual(fs.readFileSync(project.config),originals.config,'Unchecked native Apply must not write defaults');
      await page.locator('#settings-thresholds > summary').click();
      assert.equal(await page.locator('#set-fdr-q').inputValue(),'0.02');
      await page.locator('#set-save-analysis-defaults').check();
      await page.locator('#set-fdr-q').fill('0.013000000000003');
      const limits=page.locator('#settings-corpus-details');
      await limits.locator('summary').focus();
      await page.keyboard.press('Enter');
      const starters=limits.locator('#set-starters');
      assert.deepEqual(await starters.locator('option').allTextContents(),['I · 1 / 4','I, We · 3 / 4','Custom list']);
      await starters.evaluate(field=>field.scrollIntoView({block:"center"}));
      await starters.click({trial:true});
      await starters.selectOption('custom');
      const words=limits.locator('#set-starter-words');
      assert.equal(await words.inputValue(),'i');
      await words.fill('We');
      await starters.selectOption('1');
      assert.equal(await words.isVisible(),false);
      assert.deepEqual(fs.readFileSync(project.config),originals.config);
      const dialogueShare=limits.locator('#set-corpus-dialogue-paragraph-share');
      assert.equal(await dialogueShare.inputValue(),'29');
      const labels=await limits.locator('input').evaluateAll(inputs=>inputs.map(input=>({
        name:input.labels[0]?.textContent, help:document.getElementById(input.getAttribute('aria-describedby'))?.textContent,
      })));
      assert.equal(labels.length,10);
      assert.ok(labels.every(field=>field.name&&field.help));
      await dialogueShare.fill('7.2');
      await limits.locator('#set-corpus-short-sentence-max').fill('7');
      const languageField=page.locator('#set-language');
      await languageField.selectOption('de');
      await page.locator('[data-action=settings]').click();
      assert.ok(await languageField.evaluate(field=>field.validity.customError));
      assert.deepEqual(fs.readFileSync(project.config),originals.config);
      await languageField.selectOption('auto');
      assert.ok(await languageField.evaluate(field=>field.validity.valid));
      assert.equal(await page.locator('#set-language').inputValue(),'auto');
      const submitted=await apply();
      assert.deepEqual(submitted.starter_preset,{en:true});
      assert.equal(submitted.language,'auto');
      assert.equal(submitted.dialogue_paragraph_share,0.072);
      const saved=fs.readFileSync(project.config,'utf8');
      assert.ok(saved.includes('language = "auto"'));
      assert.ok(saved.includes('fdr_q = 0.013000000000003'));
      assert.ok(saved.includes('["i", "we"]'));
      assert.ok(saved.includes('min_chapters = 7'));
      assert.ok(saved.split('\n').includes('dialogue_paragraph_share = 0.072'));
      assert.ok(saved.includes('short_sentence_max = 7'));
      assert.ok(!saved.includes('long_sentence_max'));
      assert.deepEqual(fs.readFileSync(project.source),originals.source,'Saving defaults cannot modify manuscript bytes');
      assert.equal(await page.locator('#set-save-analysis-defaults').isChecked(),false);
      const reopened=await page.request.post(server.fixture.url+'/api/project-open',{data:{path:project.root}});
      assert.equal(reopened.status(),200);
      await page.reload();
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-thresholds > summary').click();
      assert.equal(await page.locator('#set-language').inputValue(),'auto');
      assert.equal(await page.locator('#set-fdr-q').inputValue(),'0.013000000000003');
      assert.equal(await page.locator('#set-save-analysis-defaults').isChecked(),false);
      await limits.locator('summary').click();
      assert.equal(await dialogueShare.inputValue(),'7.2');
      assert.equal(await limits.locator('#set-corpus-short-sentence-max').inputValue(),'7');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.locator('#settings-form').screenshot({path:path.join(artifacts,`${width}.png`)});
      const dossierLimits=page.locator('#settings-dossier-drafts');
      await dossierLimits.locator('summary').click();
      const contextSentences=dossierLimits.locator('#set-dossier-character-context-sentences');
      await page.locator('#settings-excerpt > summary').click();
      const evidence = page.locator('[data-excerpt-field="evidence"]');
      const originalEvidence = await evidence.isChecked();
      await evidence.setChecked(!originalEvidence);
      await page.locator('#settings-genre > summary').click();
      const genre = page.locator('#set-genre-corridor');
      await genre.selectOption({index:1});
      await dialogueShare.fill('66');
      await contextSentences.fill('3');
      let releaseSave, receivedSave;
      const heldSave=new Promise(resolve=>{releaseSave=resolve;});
      const pendingSave=new Promise(resolve=>{receivedSave=resolve;});
      await page.route('**/api/settings',async route=>{
        const result=await route.fetch();
        receivedSave();
        await heldSave;
        await route.fulfill({response:result});
      },{times:1});
      await page.locator('[data-action=settings]').click();
      await awaitHeld(pendingSave, 'the held settings save request to arrive');
      await evidence.setChecked(originalEvidence);
      releaseSave();
      await page.waitForFunction(()=>!document.querySelector('[data-action=settings]').disabled);
      // Let the scheduled reload run with only the anonymous checkbox changed.
      await page.waitForTimeout(1500);
      assert.equal(await evidence.isVisible(), true);
      assert.equal(await evidence.isChecked(), originalEvidence);
      await genre.selectOption('');
      await dialogueShare.fill('72e-1');
      await contextSentences.fill('2');
      const reverted=await apply();
      assert.equal(reverted.excerpt.evidence, originalEvidence);
      assert.equal(reverted.genre_corridor, null);
      assert.equal(await evidence.isChecked(), originalEvidence);
      assert.equal(await genre.inputValue(), '');
      assert.equal(reverted.dialogue_paragraph_share,0.072);
      assert.equal(reverted.dossier_drafts.character_context_sentences,2);
      await limits.locator('summary').click();
      await dialogueShare.fill('0.07');
      assert.equal((await apply()).dialogue_paragraph_share,0.0007);
      await limits.locator('summary').click();
      await dialogueShare.fill('0.07000000000000001');
      assert.equal(Number(await dialogueShare.inputValue()),0.07);
      assert.equal((await apply()).dialogue_paragraph_share,0.0007000000000000001);
      await limits.locator('summary').click();
      await starters.selectOption('custom');
      const hiddenWords=limits.locator('#set-hidden-words');
      await hiddenWords.fill('Garden, bird\ngarden');
      await hiddenWords.press('Escape');
      assert.ok(await hiddenWords.isVisible());
      await words.fill('We,A');
      await words.press('Escape');
      assert.ok(await words.isVisible());
      assert.deepEqual((await apply()).starter_preset,{en:['We','A']});
      await limits.locator('summary').click();
      assert.equal(await starters.inputValue(),'custom');
      assert.equal(await words.inputValue(),'We\nA');
      assert.equal(await hiddenWords.inputValue(),'Garden\nbird');
      await hiddenWords.fill('');
      assert.ok((await limits.locator('#starter-help').textContent()).includes('3 / 4'));
      await words.fill('');
      assert.deepEqual((await apply()).starter_preset,{en:[]});
      await limits.locator('summary').click();
      assert.equal(await words.inputValue(),'');
      assert.equal(await hiddenWords.inputValue(),'');
      await starters.selectOption('0');
      assert.deepEqual((await apply()).starter_preset,{en:['i']});
      await page.locator('#tab-view-analysis').click();
      const prose=page.locator('#chapters .ptext .ptext-inner > p').first();
      await prose.scrollIntoViewIfNeeded();
      await prose.evaluate(p=>{
        const walker=document.createTreeWalker(p,NodeFilter.SHOW_TEXT);
        while(walker.nextNode()){
          const node=walker.currentNode, i=node.data.indexOf('bird');
          if(i>=0){getSelection().setBaseAndExtent(node,i,node,i+4);return;}
        }
        throw Error('Expected the synthetic word');
      });
      await page.locator('#manuscript-selection-tools [data-reader-action=word-bank]').click({timeout:5000});
      const bank=page.locator('#set-word-bank');
      await bank.waitFor({state:'visible', timeout:5000});
      assert.equal(await bank.inputValue(),'bird');
      await bank.fill('bird\nStarfell');
      assert.equal(await page.locator('#word-bank-open').isDisabled(),true);
      assert.deepEqual((await apply()).word_bank,{en:['bird','Starfell']});
      await page.locator('#settings-word-bank > summary').click();
      assert.equal(await bank.inputValue(),'bird\nStarfell');
      const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#word-bank-download').click()]);
      assert.equal(fs.readFileSync(await download.path(),'utf8'),'bird\nStarfell\n');
      const matches=['misspelling','grammar'].map(issueType=>({message:'<b>Alert</b>',length:8,
        context:{text:'In Starfell.',offset:3,length:8},rule:{issueType,category:{id:'TYPOS'}}}));
      await page.locator('#word-bank-report').setInputFiles({name:'review.json',mimeType:'application/json',
        buffer:Buffer.from(JSON.stringify({language:{code:'en'},matches}))});
      await page.waitForFunction(()=>document.querySelectorAll('#word-bank-results mark').length===2,null,{timeout:5000});
      assert.equal(await page.locator('#word-bank-results details[open] li').count(),1);
      assert.equal(await page.locator('#word-bank-results details:not([open]) li').count(),1);
      assert.equal(await page.locator('#word-bank-results b').count(),0);
      assert.equal(await page.locator('#settings-word-bank').evaluate(p=>p.scrollWidth<=p.clientWidth+1),true);
      await page.locator('#settings-word-bank').screenshot({path:path.join(artifacts,'word-bank-'+width+'.png')});
      await bank.fill('');
      assert.deepEqual((await apply()).word_bank,{en:[]});
      assert.deepEqual(fs.readFileSync(project.source), originals.source);
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('Native settings defaults: keyboard disclosure, reset without save, unchecked byte preservation, explicit save/reopen and unchanged manuscripts at1440/320 passed. '+artifacts);
  } finally {await server.close();}
}

async function verifyNativeSpeech(browser) {
  const artifacts=fs.mkdtempSync('/tmp/lixity-speech-native-');
  const voiceDescription='A natural German narrator with a calm voice.';
  const newEngines=['ims-toucan','mlx-audio','openai-compatible','pokka','zonos3-official'];
  async function assertEngineChoices(page, retainedEngine) {
    const engine=page.locator('#speech-engine');
    const expected=retainedEngine ? [...newEngines,retainedEngine].sort() : newEngines;
    assert.deepEqual(await engine.locator('option').evaluateAll(options=>options.map(option=>option.value).sort()),
      expected, 'Only current engines and the selected saved engine belong in the picker');
    for (const id of expected) {
      const capability=data.audioCapabilities[id];
      assert.equal(await engine.locator(`option[value="${id}"]`).textContent(),capability.short_name||capability.name);
    }
  }
  let fixtureClosing = false;
  const server=await startNativeServer(`
import json, os, sys, threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.server import LixityServerHandler
import lixity.speech_status as speech_status
import lixity.speech_providers as speech_providers
from lixity.speech_profiles import MLX_AUDIO_TTS_MODEL
speech_status.worker_health = lambda target, **kwargs: {'target':target, 'state':'unavailable',
    'transport':'loopback' if target == 'local' else 'ssh', 'model':None}
speech_providers._zonos_runtime_status = lambda profile: {'target':'local', 'state':'unavailable',
    'transport':'isolated-process', 'model':MLX_AUDIO_TTS_MODEL, 'model_matches':True}
from tests.locales import LOCALES
import lixity.speech_jobs as jobs
from lixity.speech import SpeechCancelled, generate_silence_wav
from lixity.speech_references import save_reference
base = Path(sys.argv[1])
os.environ['XDG_DATA_HOME'] = str(base / 'data-home')
from lixity.config import prepare_project_settings
projects = []
reference_ids = {}
for locale in LOCALES:
    project = base / locale
    project.mkdir()
    source = project / 'manuscript.md'
    source.write_text('# Synthetic audio project\\n\\n## One\\n\\nA bird crosses the quiet garden.\\n\\nA second bird follows.\\n\\n## Two\\n\\nThe garden is still.\\n', encoding='utf-8')
    config = project / 'lixity.toml'
    config.write_text('language = "' + locale + '"\\n', encoding='utf-8')
    # Explicit English narrator also makes Dutch UI testing independent of
    # unsupported default Dutch synthesis; no language is guessed or converted.
    reference = save_reference(project, generate_silence_wav(2), 'Synthetic reference recording.').id
    reference_ids[locale] = reference
    prepare_project_settings(project, {'audio': {'schema_version':'lixity-audio-settings/3',
        'selected':'narrator', 'profiles':{
        'narrator': {'name':'Narrator', 'engine':'qwen3', 'language':'en', 'voice':'Ryan'},
        'coqui_preset': {'name':'Coqui preset', 'engine':'coqui', 'language':'de', 'voice':'thorsten'},
        'coqui_reference': {'name':'Coqui reference', 'engine':'coqui-reference', 'language':'de',
                            'voice':'reference', 'reference_id':reference},
        'designed_voice': {'name':'Designed voice', 'engine':'qwen3-design', 'language':'en',
                           'voice':'design', 'voice_description':${JSON.stringify(voiceDescription)}},
        'reference_voice': {'name':'Reference narrator', 'engine':'qwen3-base', 'language':'en',
                            'voice':'reference', 'reference_id':reference},
    }}}).commit()
    projects.append({'locale':locale, 'root':str(project), 'source':str(source), 'config':str(config)})
implicit = base / 'implicit-narrator'
implicit.mkdir()
implicit_source = implicit / 'manuscript.md'
implicit_source.write_text('## Synthetic audio project\\n\\nAm Fluss steht ein Baum.\\n', encoding='utf-8')
implicit_config = implicit / 'lixity.toml'
implicit_config.write_text('language = "de"\\n', encoding='utf-8')
implicit_reference = save_reference(implicit, generate_silence_wav(2), 'Synthetic reference recording.').id
legacy = base / 'legacy-audio'
legacy.mkdir()
legacy_source = legacy / 'manuscript.md'
legacy_source.write_text('## Synthetic legacy project\\n\\nA river flows.\\n', encoding='utf-8')
legacy_config = legacy / 'lixity.toml'
legacy_config.write_text('language = "en"\\n[audio]\\nschema_version = "lixity-audio-settings/1"\\nselected = "retained_narrator"\\n[audio.profiles.retained_narrator]\\nname = "Retained narrator"\\nengine = "piper"\\nlanguage = "en"\\nvoice = "en_US-lessac-medium"\\npronunciations = { "Synthetic" = "Example" }\\n[audio.profiles.retained_second]\\nname = "Retained second"\\nengine = "piper"\\nlanguage = "de"\\nvoice = "de_DE-thorsten-medium"\\n', encoding='utf-8')
render_gate = threading.Event()
render_gate.set()
def fake_render(source, output, *, profile, progress, cancelled, **kwargs):
    progress(0, 1)
    if not render_gate.wait(10):
        raise RuntimeError('Synthetic render gate timed out')
    if cancelled():
        raise SpeechCancelled('Synthetic render cancelled')
    Path(output).write_bytes(generate_silence_wav(.1))
    progress(1, 1)
    return Path(output)
jobs.render_speech_audio = fake_render
LixityServerHandler.workspace_root = projects[0]['root']
LixityServerHandler.source_input = projects[0]['source']
LixityServerHandler.exports_dir = str(base / 'exports')
LixityServerHandler.refresh()
class TestHandler(LixityServerHandler):
    def do_GET(self):
        if self.path in ('/test/render-hold', '/test/render-release'):
            (render_gate.clear if self.path.endswith('hold') else render_gate.set)()
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()
server = ThreadingHTTPServer(('127.0.0.1', 0), TestHandler)
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}', 'projects':projects,
    'reference_id':reference_ids[projects[0]['locale']], 'reference_ids':reference_ids,
    'implicit': {'root':str(implicit), 'source':str(implicit_source), 'config':str(implicit_config),
                 'reference_id':implicit_reference},
    'legacy': {'root':str(legacy), 'source':str(legacy_source), 'config':str(legacy_config)}}), flush=True)
server.serve_forever()
`,artifacts);
  try {
    for(const project of server.fixture.projects) for(const width of [1440,320]) {
      const {locale}=project, labels=data.fixtures[locale].labels;
      const original=fs.readFileSync(project.source), originalConfig=fs.readFileSync(project.config);
      const page=await browser.newPage({viewport:{width,height:1000}}), errors=[];
      await page.addInitScript(() => {
        window.__speechStatusProcessed = [];
        const originalFetch = window.fetch;
        window.fetch = async function(...args) {
          const response = await originalFetch.apply(this, args);
          if (new URL(response.url).pathname.endsWith('/api/speech-job')) {
            const json = response.json.bind(response);
            response.json = async function() {
              const data = await json();
              if (data.job?.id && data.job.state === 'ready') setTimeout(() => window.__speechStatusProcessed.push(data.job.id), 0);
              return data;
            };
          }
          return response;
        };
      });
      page.on('pageerror',error=>errors.push(error.message));
      let workerModel = data.audioCapabilities.qwen3.model;
      let workerState = 'ready';
      let workerResidency = {};
      await page.route('**/api/speech?*', async route => {
        try {
          const response = await route.fetch(), payload = await response.json();
          payload.workers = [
            {target:'local', state:workerState, model:workerModel, transport:'loopback', model_matches:null, ...workerResidency},
            {target:'jetson', state:'unavailable', model:null, transport:'ssh', model_matches:null},
          ];
          await route.fulfill({response, json:payload});
        } catch (error) {
          if (!fixtureClosing && !page.isClosed()) errors.push('Speech fixture request failed: ' + error.message);
          await route.abort().catch(() => {});
        }
      });
      assert.equal((await page.request.post(server.fixture.url+'/api/project-open',{data:{path:project.root}})).status(),200);
      await page.goto(server.fixture.url);
      assert.equal(await page.locator('html').getAttribute('lang'),locale);
      await page.locator('#tab-view-project').click();
      await page.locator('#settings-speech').click();
      const dialog=page.locator('#modal-speech');
      await page.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Narrator');
      assert.equal(await dialog.isVisible(),true);
      assert.equal(await dialog.evaluate(el=>el.matches(':modal')),true,'Project audio settings keep their modal surface');
      assert.equal(await page.locator('#speech-name').isVisible(),true, 'Project audio opens the profile editor');
      assert.equal(await page.locator('#speech-direction_text').isVisible(),false, 'Passage direction is reserved for the reader');
      assert.equal(await page.locator('#speech-chapter').isVisible(),false, 'Chapter output has a separate entry');
      assert.equal(await page.locator('#speech-pronunciations').isVisible(),false, 'Pronunciations start collapsed');
      assert.equal(await page.locator('#speech-speed').inputValue(),'1', 'Saved profiles without speed retain their old rate');
      assert.equal(await page.locator('#speech-advanced_voice').count(),0);
      assert.equal(await page.locator('#speech-engine').inputValue(),'qwen3');
      assert.equal(await page.locator('#speech-worker-guide').textContent(),labels.speech_worker_guide);
      assert.ok((await page.locator('#speech-worker-guide').getAttribute('href')).endsWith('/USAGE.md#lixity-read-aloud'));
      assert.equal(await page.locator('#speech-worker-guide').getAttribute('rel'),'noopener noreferrer');
      await assertEngineChoices(page,'qwen3');
      assert.ok((await page.locator('#speech-engine').getAttribute('data-help')).includes(data.audioCapabilities.qwen3.name),
        'Full model name remains available in help');
      const originalSpeechLanguage = await page.locator('#speech-language').inputValue();
      const profilePicker=page.locator('#speech-profile');
      await profilePicker.selectOption('coqui_preset');
      await assertEngineChoices(page,'coqui');
      assert.ok((await page.locator('#speech-worker-guide').getAttribute('href')).endsWith('/USAGE.md#experimental-coqui-and-openvoice-audio-unreleased'));
      assert.equal(await page.locator('#speech-language').inputValue(),'de');
      assert.equal(await page.locator('#speech-voice').inputValue(),'thorsten');
      assert.equal(await page.locator('#speech-language').isVisible(),false);
      assert.equal(await page.locator('#speech-voice').isVisible(),false);
      assert.deepEqual(await page.locator('.speech-profile-voice-grid .speech-choice-readout:visible strong').allTextContents(),
        [new Intl.DisplayNames([locale], {type:'language'}).of('de'),data.audioCapabilities.coqui.voices.thorsten.name],
        'Fixed language and voice are readable without artificial choices');
      assert.equal(await page.locator('#speech-instructions').isVisible(),false);
      assert.equal(await page.locator('#speech-runtime-hint').textContent(),labels.speech_runtime_hint);
      assert.equal(await page.locator('#speech-direction-hint').textContent(),labels.speech_direction_export_hint);
      await profilePicker.selectOption('coqui_reference');
      await assertEngineChoices(page,'coqui-reference');
      assert.equal(await page.locator('#speech-voice').inputValue(),'reference');
      assert.equal(await page.locator('#speech-reference_id').isVisible(),true);
      assert.equal(await page.locator('#speech-reference_id').inputValue(),server.fixture.reference_ids[locale]);
      await profilePicker.selectOption('narrator');
      assert.ok((await page.locator('#speech-worker-guide').getAttribute('href')).endsWith('/USAGE.md#lixity-read-aloud'));
      assert.equal(await page.locator('#speech-direction-hint').textContent(),labels.speech_direction_hint);
      await page.locator('#speech-language').selectOption(originalSpeechLanguage);
      assert.equal(await page.locator('#speech-language').isVisible(),true);
      await page.locator('#speech-service > summary').click();
      assert.ok(await page.locator('#speech-worker-status').isVisible());
      const workerText = (key, model) => labels['speech_worker_' + key]
        .replace('{target}', labels.speech_target_local).replace('{model}', model);
      assert.equal(await page.locator('#speech-worker-status').textContent(),workerText('match',data.audioCapabilities.qwen3.name));
      for (const [state, active] of [['unloaded',false], ['loading',true], ['loaded',false], ['loaded',true], ['failed',false]]) {
        workerResidency = {model_state:state, active, idle_timeout_seconds:17.5};
        await page.locator('[data-speech-action=worker_refresh]').click();
        const key = state === 'loaded' && active ? 'active' : state;
        const expected = workerText('model_' + key, data.audioCapabilities.qwen3.name) + ' ' +
          labels.speech_worker_idle_policy.replace('{seconds}',new Intl.NumberFormat(locale).format(17.5));
        await page.waitForFunction(text => document.querySelector('#speech-worker-status').textContent === text, expected);
        assert.ok(await page.locator('#speech-worker-status').evaluate(node => node.scrollWidth <= node.clientWidth + 1),
          `${locale}/${width}: residency and actual idle policy remain readable`);
      }
      workerResidency = {};
      await page.locator('[data-speech-action=worker_refresh]').click();
      await page.waitForFunction(text => document.querySelector('#speech-worker-status').textContent === text,
        workerText('match',data.audioCapabilities.qwen3.name));

      const workerTarget=page.locator('#speech-worker_target');
      assert.equal(await workerTarget.isVisible(),true, 'Profile work can inspect either worker without changing saved settings');
      assert.equal(await page.locator('#speech-target').isVisible(),false, 'Render target is selected beside the render action');
      await workerTarget.selectOption('jetson');
      assert.equal(await page.locator('#speech-worker-status').textContent(),labels.speech_worker_unavailable.replace('{target}', labels.speech_target_jetson));
      await workerTarget.selectOption('local');
      if (locale === 'en' && width === 1440) {
        let releaseRefresh, markRefresh;
        const heldRefresh = new Promise(resolve => { markRefresh = resolve; });
        const refreshGate = new Promise(resolve => { releaseRefresh = resolve; });
        await page.route('**/api/speech?*', async route => { markRefresh(); await refreshGate; await route.fallback(); }, {times:1});
        await page.locator('[data-speech-action=worker_refresh]').click();
        await awaitHeld(heldRefresh, 'the held worker refresh request to arrive');
        await workerTarget.selectOption('jetson');
        const response = page.waitForResponse(result=>new URL(result.url()).pathname.endsWith('/api/speech'));
        releaseRefresh(); await response;
        await page.waitForFunction(()=>!document.querySelector('[data-speech-action=worker_refresh]').disabled);
        assert.equal(await page.locator('#speech-worker-status').textContent(),labels.speech_worker_unavailable.replace('{target}', labels.speech_target_jetson), 'Refresh follows the current target');
        await workerTarget.selectOption('local');
      }
      await page.locator('#speech-engine').evaluate(el=>el.scrollIntoView({block:'center'}));
      await dialog.screenshot({path:path.join(artifacts,`voice-preset-${locale}-${width}.png`)});
      assert.equal(await page.locator('#speech-voice_description').isVisible(),false);
      await profilePicker.selectOption('designed_voice');
      await assertEngineChoices(page,'qwen3-design');
      assert.equal(await page.locator('#speech-voice').isVisible(),false);
      assert.equal(await page.locator('#speech-voice_description').isVisible(),true);
      assert.equal(await page.locator('#speech-voice_description').inputValue(),voiceDescription);
      assert.equal(await page.locator('#speech-voice_description').getAttribute('aria-describedby'),'speech-design-hint');
      assert.equal(await page.locator('#speech-design-hint').textContent(), labels.speech_design_hint);
      const beforeEmptyDescription = await page.locator('#speech-profile option').count();
      await page.locator('#speech-voice_description').fill('');
      await page.locator('[data-speech-action=create]').click();
      assert.equal(await page.locator('#speech-profile option').count(),beforeEmptyDescription, 'An incomplete VoiceDesign profile cannot be stashed');
      assert.equal(await dialog.locator('#speech-status').textContent(),labels.speech_model_need_description);
      await page.locator('#speech-voice_description').fill(voiceDescription);
      await dialog.screenshot({path:path.join(artifacts,`voice-design-${locale}-${width}.png`)});
      await page.locator('#speech-instructions').fill('A synthetic retained delivery.');
      await page.locator('#speech-engine').selectOption('mlx-audio');
      assert.equal(await page.locator('#speech-voice_description').isVisible(),true,'Incompatible draft stays visible until explicitly cleared');
      assert.equal(await page.locator('#speech-voice_description').inputValue(),voiceDescription);
      assert.equal(await page.locator('#speech-instructions').inputValue(),'A synthetic retained delivery.');
      assert.equal(await page.locator('#speech-voice_description').evaluate(el=>el.validity.customError),true);
      assert.equal(await page.locator('#speech-instructions').evaluate(el=>el.validity.customError),true);
      await page.locator('[data-speech-action=save]').click();
      assert.equal(await dialog.isVisible(),true,'Incompatible draft must be resolved before saving');
      assert.equal(await page.locator('#speech-instructions').inputValue(),'A synthetic retained delivery.');
      assert.deepEqual(fs.readFileSync(project.config),originalConfig,'Invalid model switch cannot write project settings');
      await page.locator('#speech-engine').selectOption('qwen3-design');
      await profilePicker.selectOption('reference_voice');
      await assertEngineChoices(page,'qwen3-base');
      assert.equal(await page.locator('#speech-worker-status').textContent(),workerText('mismatch',data.audioCapabilities.qwen3.name));
      workerModel = data.audioCapabilities['qwen3-base'].model;
      await page.locator('[data-speech-action=worker_refresh]').click();
      await page.waitForFunction(expected => document.querySelector('#speech-worker-status').textContent === expected,
        workerText('match',data.audioCapabilities['qwen3-base'].name));
      if (locale === 'en' && width === 1440) {
        for (const state of ['starting', 'unavailable', 'unknown']) {
          workerState = state === 'unknown' ? 'ready' : state; workerModel = null;
          await page.locator('[data-speech-action=worker_refresh]').click();
          await page.waitForFunction(expected => document.querySelector('#speech-worker-status').textContent === expected, workerText(state, ''));
        }
        workerState = 'ready'; workerModel = data.audioCapabilities['qwen3-base'].model;
        await page.locator('[data-speech-action=worker_refresh]').click();
        await page.waitForFunction(expected => document.querySelector('#speech-worker-status').textContent === expected,
          workerText('match',data.audioCapabilities['qwen3-base'].name));
      }
      assert.equal(await page.locator('#speech-voice').isVisible(),false, 'Base uses its reference rather than a preset');
      assert.equal(await page.locator('#speech-instructions').isVisible(),false,'Base hides unsupported text direction');
      assert.equal(await page.locator('#speech-reference_id').inputValue(),server.fixture.reference_ids[locale]);
      assert.equal(await page.locator('#speech-reference_id').getAttribute('aria-describedby'),'speech-reference-hint');
      await page.locator('#speech-reference_id').selectOption('');
      const profileCount = await page.locator('#speech-profile option').count();
      await page.locator('[data-speech-action=create]').click();
      assert.equal(await page.locator('#speech-profile option').count(),profileCount, 'An incomplete Base profile cannot be stashed');
      assert.equal(await dialog.locator('#speech-status').textContent(),labels.speech_model_need_reference);
      assert.equal(await page.locator('#speech-reference_id').inputValue(),'', 'The incomplete draft is retained');
      await page.locator('#speech-reference_id').selectOption(server.fixture.reference_ids[locale]);
      await dialog.screenshot({path:path.join(artifacts,`voice-base-${locale}-${width}.png`)});
      await page.locator('#speech-engine').selectOption('openai-compatible');
      assert.equal(await page.locator('#speech-reference_id').isVisible(),true, 'An unused reference stays visible until explicitly removed');
      assert.equal(await page.locator('#speech-reference_id').inputValue(),server.fixture.reference_ids[locale]);
      assert.equal(await page.locator('#speech-reference_id').evaluate(el=>el.validity.customError),true);
      await page.locator('#speech-engine').selectOption('qwen3-base');
      await profilePicker.selectOption('narrator');
      workerModel = data.audioCapabilities.qwen3.model;
      assert.equal(await page.locator('#speech-voice').isVisible(),true);
      assert.equal(await dialog.getByText(/Piper/i).count(),0,
        JSON.stringify(await dialog.getByText(/Piper/i).allTextContents()));
      assert.equal(await page.locator('#speech-instructions').isDisabled(),false);
      assert.equal(await page.locator('#speech-instructions').isVisible(),true);
      assert.equal(await page.locator('#speech-language').inputValue(),'en');
      await page.locator('#speech-lexicon > summary').click();
      await page.locator('#speech-pronunciations').locator('xpath=ancestor::details[1]/summary').click();
      await page.locator('#speech-pronunciations').fill('Lixity=Lik-si-tee');
      await page.locator('#speech-pronunciation_search').fill('Lixity');
      assert.equal(await page.locator('[data-pronunciation-row]:visible').count(), 1);
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(),true,'Profile edits need an explicit save or discard');
      let releaseOldRefresh;
      if (locale === 'en' && width === 1440) {
        let markOldRefresh;
        const heldOldRefresh = new Promise(resolve => { markOldRefresh = resolve; });
        const oldRefreshGate = new Promise(resolve => { releaseOldRefresh = resolve; });
        await page.route('**/api/speech?*', async route => { markOldRefresh(); await oldRefreshGate; await route.fallback(); }, {times:1});
        await page.locator('[data-speech-action=worker_refresh]').click();
        await awaitHeld(heldOldRefresh, 'the held stale refresh request to arrive');
      } else await workerTarget.selectOption('jetson');
      await page.locator('[data-speech-action=profiles_discard]').click();
      await page.keyboard.press('Escape');
      await page.locator('#tab-view-analysis').click();
      let releaseSpeech, heldSpeech;
      if (locale === 'en' && width === 1440) {
        const held = new Promise(resolve => { heldSpeech = resolve; });
        const gate = new Promise(resolve => { releaseSpeech = resolve; });
        await page.route('**/api/speech?*', async route => { heldSpeech(); await gate; await route.fallback(); }, {times:1});
        const opened = page.locator('#reader-speech').click();
        await awaitHeld(held, 'the held reader-speech request to arrive');
        await opened;
        assert.equal(await page.locator('#speech-worker-status').textContent(),labels.speech_loading, 'Opening never presents an old worker status as current');
        assert.equal(await page.locator('[data-speech-action=worker_refresh]').isDisabled(),true, 'Worker refresh waits for the current project snapshot');
        const oldResponse = page.waitForResponse(response=>new URL(response.url()).pathname.endsWith('/api/speech'));
        releaseOldRefresh();
        await oldResponse;
        await page.evaluate(() => new Promise(resolve => setTimeout(resolve, 0)));
        assert.equal(await page.locator('#speech-worker-status').textContent(),labels.speech_loading, 'A late refresh cannot replace the new loading state');
        assert.equal(await page.locator('[data-speech-action=worker_refresh]').isDisabled(),true, 'A late refresh cannot enable the new dialog');
        releaseSpeech();
      } else await page.locator('#reader-speech').click();
      await page.waitForFunction(() => document.querySelector('#speech-project-profile')?.textContent.includes('Narrator') &&
        document.querySelector('#speech-direction_text')?.value.includes('bird') &&
        !document.querySelector('#speech-direction_text')?.matches(':disabled'));
      assert.equal(await dialog.evaluate(el=>el.matches('.speech-docked[open]')&&!el.matches(':modal')),true,
        'Reader direction keeps the manuscript available outside the audio panel');
      assert.equal(await page.locator('#speech-name').isVisible(),false, 'Reader keeps the profile editor out of passage work');
      assert.equal(await page.locator('#speech-profile').isVisible(),false, 'Profile selection belongs to the profiles tab');
      assert.match(await page.locator('#speech-project-profile').textContent(),/Narrator/);
      assert.equal(await page.locator('#speech-worker_target').isVisible(),false, 'Worker inspection belongs to project settings');
      assert.equal(await page.locator('#speech-direction_instructions').getAttribute('aria-describedby'),'speech-direction-hint');
      assert.equal(await page.locator('#speech-direction-hint').textContent(), labels.speech_direction_hint);
      assert.equal(await page.locator('#speech-ignore-direction').isChecked(),false, 'Saved direction applies by default');
      assert.equal(await page.locator('#speech-ignore-direction').locator('..').textContent(), labels.speech_ignore_direction_label);
      assert.equal(await page.locator('#speech-ignore-direction').getAttribute('data-help'), labels.speech_ignore_direction);
      assert.equal(await page.locator('#speech-ignore-direction-note').isVisible(), false);
      assert.equal(await page.locator('[data-speech-action=chapter_render]').isVisible(),false);
      assert.equal(await dialog.locator('[data-speech-action=output_title]').textContent(), labels.speech_chapter_output, 'Opening chapter output is labeled as navigation');
      assert.notEqual(labels.speech_chapter_output, labels.speech_chapter_render, 'Navigation and rendering have distinct labels');
      assert.equal(await dialog.locator('#speech-status').evaluate(el => el.parentElement.classList.contains('modal-card')), true, 'Audio status stays outside the scrolling body');
      assert.equal(await page.locator('#speech-target').isDisabled(),false);
      assert.equal(await page.locator('#speech-runtime-hint').isVisible(),true);
      assert.ok((await page.locator('#speech-runtime-hint').textContent()).includes(labels.speech_runtime_hint));
      assert.equal(await page.locator('#speech-target').isVisible(),false, 'Execution target starts in collapsed audio options');
      await page.locator('.speech-run-options > summary').click();
      assert.equal(await page.locator('#speech-target').isVisible(),true, 'Audio options expose a choice of execution targets');
      assert.equal(await page.locator('#speech-target').inputValue(),'local','Worker inspection does not change the render target');
      await page.waitForFunction(()=>document.querySelector('#speech-direction_text')?.value.includes('bird'));
      assert.equal(await page.locator('#speech-direction_text').getAttribute('readonly'),'');
      await page.locator('#speech-direction_style').selectOption('tense');
      assert.ok((await page.locator('#speech-direction_instructions').inputValue()).includes('same voice'), 'Style suggestions keep a single voice in mind');
      const originalPassage = await page.locator('#speech-direction_passage').inputValue();
      const otherPassage = await page.locator('#speech-direction_passage option').evaluateAll(options =>
        options.find(option => option.textContent.includes('A second bird follows.')).value);
      assert.notEqual(otherPassage, originalPassage, 'The passage-switch fixture selects a different passage');
      const draftInstructions = await page.locator('#speech-direction_instructions').inputValue();
      await dialog.locator('[data-speech-action=close]').click();
      assert.equal(await dialog.isVisible(), true, 'Closing must not discard an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(), true, 'Escape must not discard an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      assert.equal(await dialog.locator('#speech-status').textContent(), labels.speech_direction_switch_first);
      await page.evaluate(()=>document.dispatchEvent(new CustomEvent('lixity:workbench-change')));
      assert.equal(await dialog.isVisible(), true, 'Workbench changes must not discard an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      await page.locator('#speech-direction_passage').selectOption(otherPassage);
      assert.equal(await page.locator('#speech-direction_passage').inputValue(), originalPassage, 'Changing passage must retain an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      assert.equal(await dialog.locator('#speech-status').textContent(), labels.speech_direction_switch_first);
      await page.locator('#speech-chapter').selectOption('2');
      assert.equal(await page.locator('#speech-chapter').inputValue(), '1', 'Changing chapter must retain an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      await page.locator('#speech-direction_text').evaluate(el=>el.setSelectionRange(2,6));
      await page.locator('[data-speech-action=direction_selection]').click();
      await page.locator('.speech-export-section > summary').click();
      await page.locator('#speech-export_scope').selectOption('preview');
      await page.locator('#speech-ignore-direction').check();
      const withoutDirection=page.waitForRequest(request=>request.url().endsWith('/api/speech-plan'));
      await page.locator('[data-speech-action=direction_plan]').click();
      const noDirectionPayload=(await withoutDirection).postDataJSON();
      assert.equal(noDirectionPayload.ignore_direction,true);
      assert.equal(noDirectionPayload.profile_id,'narrator');
      assert.equal(Object.hasOwn(noDirectionPayload,'profile'),false,'A plan uses the saved project voice by ID');
      assert.equal(Object.hasOwn(noDirectionPayload,'draft_direction'),false, 'Excluded directions do not send a draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(),draftInstructions, 'The excluded draft remains editable');
      await page.waitForFunction(()=>!document.querySelector('.speech-plan').hidden);
      await page.locator('#speech-ignore-direction').uncheck();
      const directionPlanRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-plan'));
      await page.locator('[data-speech-action=direction_plan]').click();
      const draft=(await directionPlanRequest).postDataJSON().draft_direction;
      assert.equal(draft.start,2); assert.equal(draft.end,6);

      await page.waitForFunction(()=>!document.querySelector('.speech-plan').hidden);
      assert.ok((await page.locator('.speech-plan').textContent()).includes('restrained tension'));
      if (locale === 'en' && width === 1440) {
        const extra = await browser.newPage({viewport:{width:1440,height:1000}});
        await extra.goto(server.fixture.url);
        await extra.locator('#tab-view-analysis').click();
        await extra.locator('#reader-speech').click();
        await extra.waitForFunction(()=>document.querySelector('#speech-direction_text')?.value.includes('bird'));
        const anchorBeforeOutput=await extra.locator('#speech-direction_passage').inputValue();
        await extra.locator('#speech-direction_instructions').fill('A draft that must remain editable.');
        await extra.locator('#speech-edit-project-voice').click();
        assert.equal(await extra.locator('#speech-direction_instructions').isVisible(),true,
          'Project settings cannot replace an unsaved direction draft');
        await extra.locator('#modal-speech [data-speech-action=output_title]').click();
        assert.equal(await extra.locator('#modal-speech').evaluate(el=>el.matches('.speech-docked[open]')&&!el.matches(':modal')),true,
          'Output opened from the reader keeps the manuscript accessible');
        assert.equal(await extra.locator('#speech-direction_instructions').isVisible(),false, 'Chapter output has its own controls');
        await extra.locator('[data-speech-action=chapter_render]').click();
        assert.equal(await extra.locator('#speech-status').textContent(),labels.speech_direction_save_first,
          'Opening Output keeps the draft without using it for a chapter render');
        await extra.locator('.speech-run-options > summary').click();
        await extra.locator('#speech-ignore-direction').check();
        const chapterRequest=extra.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
        await extra.locator('[data-speech-action=chapter_render]').click();
        const chapterPayload=(await chapterRequest).postDataJSON();
        assert.equal(chapterPayload.ignore_direction,true);
        assert.equal(Object.hasOwn(chapterPayload,'draft_direction'),false);
        await extra.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
        await extra.locator('#speech-ignore-direction').uncheck();
        await extra.locator('#speech-tab-direction').click();
        assert.equal(await extra.locator('#speech-direction_instructions').isVisible(),true);
        assert.equal(await extra.locator('#speech-direction_instructions').inputValue(),'A draft that must remain editable.');
        assert.equal(await extra.locator('#speech-direction_passage').inputValue(),anchorBeforeOutput);
        await extra.locator('[data-speech-action=direction_discard]').click();
        await extra.locator('#modal-speech [data-speech-action=close]').click();
        await extra.close();
      }
      await page.locator('#speech-direction_text').evaluate(el=>el.scrollIntoView({block:'center'}));
      await dialog.screenshot({path:path.join(artifacts,`direction-${locale}-${width}.png`)});
      const axePath = resolveAxe();
      if(axePath) {
        await page.evaluate(fs.readFileSync(axePath,'utf8'));
        const audit=await page.evaluate(async()=>await axe.run(document.getElementById('modal-speech')));
        assert.deepEqual(audit.violations.map(v=>({id:v.id,impact:v.impact})),[], 'Audio direction accessibility');
        fs.writeFileSync(path.join(artifacts,`direction-a11y-${locale}-${width}.json`),JSON.stringify({violations:audit.violations,incomplete:audit.incomplete.map(v=>v.id)}));
      } else console.log('axe-core unavailable; automated audio direction accessibility audit skipped');

      await page.route('**/api/speech-direction', route=>route.fulfill({status:409, json:{ok:false, message:'Synthetic save failure'}}), {times:1});
      await page.locator('[data-speech-action=direction_save]').click();
      await page.waitForFunction(()=>document.querySelector('#speech-status').textContent === 'Synthetic save failure');
      assert.equal(await page.locator('#speech-direction_instructions').isDisabled(), false, 'Failed save re-enables the preserved draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), draftInstructions);
      let releaseDirection;
      const directionPending = new Promise(resolve=>{releaseDirection=resolve;});
      await page.route('**/api/speech-direction', async route=>{await directionPending; await route.continue();}, {times:1});
      await page.locator('[data-speech-action=direction_save]').click();
      assert.equal(await page.locator('#speech-direction_instructions').isDisabled(), true, 'Pending save keeps the submitted direction stable');
      assert.equal(await page.locator('#speech-direction_passage').isDisabled(), true);
      assert.equal(await page.locator('#speech-chapter').isDisabled(), true);
      await dialog.locator('[data-speech-action=close]').click();
      assert.equal(await dialog.isVisible(), true, 'Pending direction save cannot be closed');
      releaseDirection();
      await page.waitForFunction(()=>document.querySelector('#speech-direction_entries').options.length===2);
      assert.equal(await page.locator('#speech-chapter').isDisabled(), false, 'Chapter selection returns after save');
      const ledger=path.join(project.root,'.lixity','audio-directions.json');
      const savedDirection=JSON.parse(fs.readFileSync(ledger)).entries;
      assert.equal(savedDirection.length,1);
      assert.deepEqual(savedDirection[0].direction.anchor,JSON.parse(originalPassage),'The saved direction retains the selected manuscript anchor');
      await page.locator('#speech-direction_entries').selectOption({index:1});
      const originalEntry = await page.locator('#speech-direction_entries').inputValue();
      await page.locator('#speech-direction_instructions').fill('A synthetic draft direction.');
      await page.locator('#speech-direction_entries').selectOption({index:0});
      assert.equal(await page.locator('#speech-direction_entries').inputValue(), originalEntry, 'Changing entry must retain an unsaved direction draft');
      assert.equal(await page.locator('#speech-direction_instructions').inputValue(), 'A synthetic draft direction.');
      await page.locator('[data-speech-action=direction_discard]').click();
      const discardedInstructions = await page.locator('#speech-direction_instructions').inputValue();
      if (discardedInstructions !== draftInstructions) {
        await dialog.screenshot({path:path.join(artifacts,`discard-failed-${locale}-${width}.png`)});
      }
      assert.equal(discardedInstructions, draftInstructions,
        'Pointer discard restores saved direction before passage navigation; browser errors: ' + JSON.stringify(errors));
      await page.locator('#speech-direction_passage').selectOption(otherPassage);
      assert.notEqual(await page.locator('#speech-direction_passage').inputValue(), originalPassage, 'Discard permits a passage switch');
      await page.locator('#speech-direction_passage').selectOption(originalPassage);
      await page.locator('#speech-direction_entries').selectOption({index:1});
      await page.locator('#speech-direction_text').evaluate(el=>el.setSelectionRange(2,18));
      await page.locator('[data-speech-action=direction_selection]').click();
      await page.locator('[data-speech-action=direction_plan]').click();
      await page.waitForFunction(()=>!document.querySelector('.speech-plan').hidden);
      await page.locator('[data-speech-action=direction_save]').click();
      await page.waitForFunction(()=>document.querySelector('#speech-direction_entries').options.length===2 && document.querySelector('#speech-direction_entries').options[1].textContent.startsWith('2–18'));
      assert.equal(JSON.parse(fs.readFileSync(ledger)).entries.length,1,'Range edits replace the selected original');
      await page.locator('#speech-direction_entries').selectOption({index:1});
      await page.locator('[data-speech-action=direction_remove]').click();
      await page.waitForFunction(()=>document.querySelector('#speech-direction_entries').options.length===1);
      assert.equal(JSON.parse(fs.readFileSync(ledger)).entries.length,0);
      await page.locator('[data-speech-action=preview]').click();
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      const audio=page.locator('#speech-audio-player');
      const renderTarget=page.locator('#speech-target');
      const response=await page.request.get(new URL(await audio.getAttribute('src'),server.fixture.url).href);
      assert.equal(response.status(),200);
      assert.equal((await response.body()).subarray(0,4).toString(),'RIFF');
      assert.ok((await page.locator('#modal-speech').textContent()).includes(labels.speech_paragraph_preview));
      await renderTarget.selectOption('jetson');
      assert.equal(await audio.evaluate(element => element.hidden),true,'Changing execution target removes audio from the previous target');
      assert.equal(await page.locator('#speech-runtime-hint').textContent(),
        labels.speech_worker_unavailable.replace('{target}', labels.speech_target_jetson),
        'The hint reports availability for the selected execution target');
      const jetsonRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
      await page.locator('[data-speech-action=preview]').click();
      const jetsonPayload=(await jetsonRequest).postDataJSON();
      assert.equal(jetsonPayload.target,'jetson');
      assert.equal(jetsonPayload.profile_id,'narrator');
      assert.equal(Object.hasOwn(jetsonPayload,'profile'),false,'Execution selection is separate from the saved narrator');
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      await dialog.locator('.modal-body').evaluate(el=>{el.scrollTop=el.scrollHeight;});
      await dialog.screenshot({path:path.join(artifacts,`audio-jetson-${locale}-${width}.png`)});
      await renderTarget.selectOption('local');
      assert.equal(await audio.evaluate(element => element.hidden),true,'Returning to local clears the Jetson result');
      assert.equal((await page.locator('#modal-speech').textContent()).includes(labels.speech_target_jetson + ' ·'),false,'Returning to local clears the previous result context');
      assert.ok((await page.locator('#speech-runtime-hint').textContent()).includes(labels.speech_runtime_hint));
      await renderTarget.selectOption('jetson');
      const targetRace=await holdReadySpeechStatus(page);
      await page.locator('[data-speech-action=preview]').click();
      const targetRaceId=await targetRace.ready();
      await renderTarget.selectOption('local');
      await targetRace.deliver(targetRaceId);
      assert.equal(await audio.evaluate(element => element.hidden),true,'A late result cannot attach after switching targets');
      const localRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
      await page.locator('[data-speech-action=preview]').click();
      assert.equal((await localRequest).postDataJSON().target,'local');
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      const previousChapter=await page.locator('#speech-chapter').inputValue();
      await dialog.locator('[data-speech-action=output_title]').click();
      assert.equal(await page.locator('#speech-chapter').inputValue(),previousChapter, 'Reader shortcut retains the chapter');
      assert.equal(await page.locator('#speech-name').isVisible(),false);
      assert.equal(await page.locator('#speech-direction_text').isVisible(),false);
      assert.equal(await page.locator('#speech-chapter').isVisible(),true);
      assert.equal(await page.locator('#speech-reuse').isChecked(),true);
      await page.locator('#speech-reuse').uncheck();
      const freshRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
      await page.locator('[data-speech-action=chapter_render]').click();
      assert.equal((await freshRequest).postDataJSON().fresh_audio,true,'Explicit fresh chapter bypasses reusable segments');
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      await page.locator('#speech-reuse').check();
      const resumedRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
      await page.locator('[data-speech-action=chapter_render]').click();
      assert.equal((await resumedRequest).postDataJSON().fresh_audio,false,'Chapter retries reuse completed segments by default');
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      await renderTarget.selectOption('jetson');
      assert.equal(await audio.evaluate(element => element.hidden),true,'Changing target removes completed audio');
      assert.equal((await page.request.get(server.fixture.url+'/test/render-hold')).status(),204);
      await page.locator('[data-speech-action=preview]').click();
      await page.waitForFunction(()=>!document.querySelector('[data-speech-action=cancel]').disabled);
      await dialog.locator('.modal-body').evaluate(el=>{el.scrollTop=el.scrollHeight;});
      const statusBounds=await dialog.locator('#speech-status').boundingBox(), dialogBounds=await dialog.boundingBox();
      assert.ok(statusBounds && dialogBounds && statusBounds.y >= dialogBounds.y && statusBounds.y + statusBounds.height <= dialogBounds.y + dialogBounds.height, 'Render status remains visible after scrolling to the actions');
      if (locale === 'de') await dialog.screenshot({path:path.join(artifacts,`status-running-${width}.png`)});
      const cancelledResponse=page.waitForResponse(response=>response.url().endsWith('/api/speech-cancel'));
      await page.locator('[data-speech-action=cancel]').click();
      assert.equal((await cancelledResponse).status(),200);
      assert.equal((await page.request.get(server.fixture.url+'/test/render-release')).status(),204);
      await page.waitForFunction(text=>document.querySelector('#speech-status').textContent.includes(text),labels.speech_state_cancelled);
      assert.equal(await audio.evaluate(element => element.hidden),true,'Cancelled inference cannot publish audio');
      const secondTargetRace=await holdReadySpeechStatus(page);
      await page.locator('[data-speech-action=preview]').click();
      const secondTargetRaceId=await secondTargetRace.ready();
      await renderTarget.selectOption('local');
      await secondTargetRace.deliver(secondTargetRaceId);
      assert.equal(await audio.evaluate(element => element.hidden),true,'Late results cannot attach after another target change');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await dialog.locator('.modal-body').evaluate(el=>{el.scrollTop=0;});
      await dialog.screenshot({path:path.join(artifacts,`audio-${locale}-${width}.png`)});
      await dialog.locator('.modal-body').evaluate(el=>{el.scrollTop=el.scrollHeight;});
      await dialog.screenshot({path:path.join(artifacts,`audio-actions-${locale}-${width}.png`)});
      await renderTarget.selectOption('jetson');
      await page.locator('#speech-tab-output').focus();
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(),false);
      await page.locator('#tab-view-analysis').click();
      await page.locator('#reader-chapter').selectOption('ch-2');
      await page.locator('#reader-speech').click();
      await page.waitForFunction(()=>{const f=document.querySelector('#speech-name'); return !!f && !f.disabled && f.value==='Narrator';});
      assert.equal(await dialog.isVisible(),true,'Reader and settings use one dialog');
      assert.equal(await page.locator('#speech-chapter').inputValue(),'2','Audio retains the reader chapter');
      assert.equal(await page.locator('#speech-direction_text').inputValue(),'The garden is still.');
      assert.equal(await renderTarget.inputValue(),'local','A new run starts with the default render target');
      assert.equal(await page.locator('#speech-export_scope').inputValue(),'preview');
      assert.equal(await page.locator('#modal-speech').count(),1);
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#reader-speech').evaluate(el=>el===document.activeElement),true,'Escape returns focus to the reader entry');
      await page.locator('#reader-chapter').selectOption('ch-1');
      const passage=page.locator('#chapters .ptext').filter({hasText:'A second bird follows.'});
      const passageTrigger=passage.locator('[data-reader-paragraph]');
      await passageTrigger.scrollIntoViewIfNeeded();
      await passageTrigger.focus();
      await page.keyboard.press('Enter');
      const editDirection=page.locator('#manuscript-context-menu [data-reader-action="direction"]');
      await editDirection.waitFor({state:'visible'});
      await editDirection.press('Enter');
      await page.waitForFunction(()=>document.querySelector('#speech-direction_text')?.value==='A second bird follows.');
      assert.equal(await dialog.evaluate(el=>el.contains(document.activeElement)),true,
        'The keyboard passage action places focus inside the direction panel');
      const passageId=await passage.getAttribute('id');
      const exactAnchor=await passage.evaluate(el=>({
        start_line:Number(el.dataset.start),end_line:Number(el.dataset.end),paragraph_sha256:el.dataset.paragraphSha256,
      }));
      assert.deepEqual(JSON.parse(await page.locator('#speech-direction_passage').inputValue()),exactAnchor,
        'The paragraph action edits the exact chosen passage in its chapter');
      assert.deepEqual(await page.locator('#chapters .speech-direction-target').evaluateAll(elements=>elements.map(el=>el.id)),
        [passageId],'Only the target passage is indicated');
      assert.equal(await passage.evaluate(el=>{
        const marker=getComputedStyle(el,'::before');
        return marker.content !== 'none' && parseFloat(marker.left)+parseFloat(marker.width)<=0;
      }),true,'The speech marker stays outside the text column');
      await page.waitForFunction(id=>{
        const source=document.getElementById(id);
        const prose=source?.querySelector('.ptext-inner > p');
        if(!prose)return false;
        const rect=prose.getBoundingClientRect();
        const x=(Math.max(0,rect.left)+Math.min(innerWidth,rect.right))/2;
        const top=Math.max(0,rect.top),bottom=Math.min(innerHeight,rect.bottom);
        return bottom>top&&[0.25,0.5,0.75].some(fraction=>prose.contains(document.elementFromPoint(x,top+(bottom-top)*fraction)));
      },passageId);
      assert.equal(await dialog.evaluate(el=>el.matches('.speech-docked[open]')&&!el.matches(':modal')),true);
      const proseBounds=await passage.locator('.ptext-inner > p').boundingBox(), directionBounds=await dialog.boundingBox();
      assert.ok(width>900 ? proseBounds.x+proseBounds.width<=directionBounds.x+1 : proseBounds.y+proseBounds.height<=directionBounds.y+1,
        'The direction panel sits beside the prose at desktop width and below it at phone width');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Manuscript and direction panel fit the viewport');
      if(locale==='de') await page.screenshot({path:path.join(artifacts,`direction-in-manuscript-${width}.png`)});
      await page.keyboard.press('Escape');
      await dialog.waitFor({state:'hidden'});
      await page.waitForFunction(id=>document.activeElement?.dataset.readerParagraph===id,passageId);
      assert.equal(await page.locator('#chapters .speech-direction-target').count(),0,'Closing clears the active passage indication');
      await page.evaluate(()=>{
        const paragraph=document.querySelector('#chapters .ptext');
        const range=document.createRange(); range.selectNodeContents(paragraph);
        const selection=getSelection(); selection.removeAllRanges(); selection.addRange(range);
      });
      await page.locator('#reader-speech').click();
      await page.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Narrator');
      const selectedRequest=page.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
      await page.locator('[data-speech-action=preview]').click();
      const selectedPayload=(await selectedRequest).postDataJSON();
      assert.ok(selectedPayload.paragraph?.paragraph_sha256,'Reader preview retains exact paragraph identity');
      await page.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
      assert.ok((await dialog.textContent()).includes(labels.speech_paragraph_preview));
      const sourceRace=await holdReadySpeechStatus(page);
      await page.locator('[data-speech-action=preview]').click();
      const sourceRaceId=await sourceRace.ready();
      await page.evaluate(()=>{document.body.dataset.manuscriptSourceSha256='f'.repeat(64);});
      await page.waitForFunction(()=>!document.querySelector('#modal-speech').open);
      await sourceRace.deliver(sourceRaceId);
      assert.equal(await audio.getAttribute('src'),null,'Source changes close the dialog and cannot resurrect audio');
      if (locale === 'de') {
        await page.reload();
        await page.locator('#tab-view-analysis').click();
        await page.locator('#reader-speech').click();
        await page.waitForFunction(()=>document.querySelector('#speech-direction_text')?.value.includes('bird'));
        await page.locator('#speech-direction_instructions').fill('Copyable synthetic draft.');
        await page.evaluate(()=>{document.body.dataset.manuscriptSourceSha256='e'.repeat(64);});
        await page.waitForFunction(text=>document.querySelector('#speech-status').textContent===text,labels.speech_direction_context_changed);
        assert.equal(await dialog.isVisible(), true, 'A changed source preserves an unsaved draft');
        assert.equal(await dialog.locator('#speech-status').textContent(), labels.speech_direction_context_changed);
        assert.equal(await page.locator('#speech-direction_instructions').inputValue(), 'Copyable synthetic draft.');
        assert.equal(await page.locator('[data-speech-action=direction_save]').isDisabled(), true, 'Stale draft cannot be saved into another context');
        assert.equal(await page.locator('[data-speech-action=preview]').isDisabled(), true, 'Stale draft cannot be synthesized');
        await page.locator('[data-speech-action=direction_discard]').click();
        await dialog.locator('[data-speech-action=close]').click();
        assert.equal(await dialog.isVisible(), false, 'Explicit discard permits closing the stale draft');
      }
      assert.deepEqual(errors,[]);
      assert.deepEqual(fs.readFileSync(project.source),original,'Preview never modifies source');
      assert.deepEqual(fs.readFileSync(project.config),originalConfig,'Draft previews never save settings');
      await page.close();
    }
    const implicit=server.fixture.implicit, draftName='Synthetic profile awaiting save';
    const implicitConfig=fs.readFileSync(implicit.config), implicitSource=fs.readFileSync(implicit.source);
    const migrationPage=await browser.newPage({viewport:{width:1440,height:1000}});
    const migrationErrors=[];
    migrationPage.on('pageerror', error=>migrationErrors.push(error.message));
    assert.equal((await migrationPage.request.post(server.fixture.url+'/api/project-open',{data:{path:implicit.root}})).status(),200);
    await migrationPage.goto(server.fixture.url);
    await migrationPage.locator('#tab-view-project').click();
    await migrationPage.locator('#settings-speech').click();
    const migrationDialog=migrationPage.locator('#modal-speech');
    const migrationAction=name=>migrationDialog.locator('[data-speech-action='+name+']');
    const profileName=migrationDialog.locator('#speech-name');
    const engine=migrationDialog.locator('#speech-engine');
    const reference=migrationDialog.locator('#speech-reference_id');
    const duration=migrationDialog.locator('#speech-prosody-duration_scaling_factor');
    const labels=data.fixtures.de.labels;
    await migrationPage.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Narrator');
    await profileName.fill(draftName);
    await engine.selectOption('ims-toucan');
    await reference.selectOption(implicit.reference_id);
    await duration.fill('1.2');
    await migrationAction('save').click();
    assert.equal(await migrationDialog.locator('#speech-status').textContent(),labels.speech_phonemes_schema_required);
    assert.deepEqual(fs.readFileSync(implicit.config),implicitConfig,'A schema mismatch cannot save the draft');
    const schemaResponse=apply=>migrationPage.waitForResponse(response=>response.url().endsWith('/api/audio-schema') &&
      response.request().method()==='POST' && response.request().postDataJSON().apply===apply);
    const previewResponse=schemaResponse(false);
    await migrationAction('schema_preview').click();
    const review=await (await previewResponse).json();
    assert.equal(review.migration.target_schema,'lixity-audio-settings/6');
    assert.equal(review.migration.retained_profile_count,0);
    assert.equal(review.migration.creates_default_profile,true);
    assert.deepEqual(fs.readFileSync(implicit.config),implicitConfig,'Migration preview leaves the implicit profile unsaved');
    const backupDirectory=path.join(artifacts,'data-home','lixity','audio-backups');
    assert.equal(fs.existsSync(backupDirectory),false,'Preview cannot create a backup');
    const applyResponse=schemaResponse(true);
    await migrationAction('schema_apply').click();
    const applied=await applyResponse;
    assert.equal(applied.status(),200,await applied.text());
    const receipt=await applied.json();
    assert.equal(receipt.migration.applied,true);
    assert.match(receipt.manuscript_project_token, /^[0-9a-f]{64}$/);
    assert.notEqual(receipt.manuscript_project_token, receipt.project_token);
    assert.equal(path.dirname(receipt.backup),backupDirectory);
    assert.ok(fs.statSync(receipt.backup).size>0,'The confirmed migration created its backup');
    const migrated=fs.readFileSync(implicit.config,'utf8');
    assert.match(migrated,/lixity-audio-settings\/6/);
    assert.equal(migrated.includes(draftName),false,'Migration writes only the saved baseline');
    await migrationAction('schema_preview').waitFor({state:'hidden'});
    const postMigrationTokens = await migrationPage.evaluate(() => ({
      settings: document.getElementById('settings-form')?.dataset.projectToken || '',
      body: document.body.dataset.manuscriptProjectToken || '',
      pdfForm: document.getElementById('manuscript-pdf-form')?.dataset.projectToken || '',
      workspaceReader: document.getElementById('workspace-reader')?.dataset.projectToken || '',
    }));
    assert.equal(postMigrationTokens.settings, receipt.project_token, 'Settings token stays bound to project_settings_token');
    assert.equal(postMigrationTokens.body, receipt.manuscript_project_token, 'Non-reloading audio-schema updates body manuscript token');
    if (postMigrationTokens.pdfForm) assert.equal(postMigrationTokens.pdfForm, receipt.manuscript_project_token);
    if (postMigrationTokens.workspaceReader) assert.equal(postMigrationTokens.workspaceReader, receipt.manuscript_project_token);
    const postMigrationReview = await migrationPage.request.get(
      server.fixture.url + '/api/analysis-review?project_token=' + postMigrationTokens.body);
    assert.equal(postMigrationReview.status(), 200, 'Manuscript-token endpoint must not 409 after non-reloading audio-schema save');
    assert.equal(await migrationDialog.isVisible(),true,'Migration leaves the editor open with the unsaved draft');
    assert.equal(await profileName.inputValue(),draftName);
    assert.equal(await engine.inputValue(),'ims-toucan');
    assert.equal(await reference.inputValue(),implicit.reference_id);
    assert.equal(await duration.inputValue(),'1.2');
    const profileSave=migrationPage.waitForResponse(response=>response.url().endsWith('/api/settings') && response.request().method()==='POST');
    await Promise.all([migrationPage.waitForNavigation(),migrationAction('save').click()]);
    assert.equal((await profileSave).status(),200);
    await migrationPage.locator('#tab-view-project').click();
    await migrationPage.locator('#settings-speech').click();
    await migrationPage.waitForFunction(name=>document.querySelector('#speech-name')?.value===name,draftName);
    assert.equal(await duration.inputValue(),'1.2');
    // Non-reloading /api/settings save (user edits during the 1200ms reload window)
    // must also refresh manuscriptProjectToken and manuscript token hosts without 409.
    await migrationPage.keyboard.press('Escape');
    const beforeSettingsTokens = await migrationPage.evaluate(() => ({
      settings: document.getElementById('settings-form')?.dataset.projectToken || '',
      body: document.body.dataset.manuscriptProjectToken || '',
    }));
    const titleField = migrationPage.locator('#set-title');
    await titleField.fill('Saved Without Reload');
    const nonReloadSave = migrationPage.waitForResponse(response =>
      response.url().endsWith('/api/settings') && response.request().method() === 'POST');
    await migrationPage.locator('#settings-form [data-action="settings"]').click();
    const savedSettingsResp = await nonReloadSave;
    assert.equal(savedSettingsResp.status(), 200);
    const savedSettingsJson = await savedSettingsResp.json();
    assert.match(savedSettingsJson.manuscript_project_token, /^[0-9a-f]{64}$/);
    assert.notEqual(savedSettingsJson.manuscript_project_token, beforeSettingsTokens.body);
    // Keep editing immediately so unchanged() cancels the scheduled reload.
    await titleField.fill('Saved Without Reload Next Draft');
    await migrationPage.waitForTimeout(1350);
    const afterSettingsTokens = await migrationPage.evaluate(() => ({
      settings: document.getElementById('settings-form')?.dataset.projectToken || '',
      body: document.body.dataset.manuscriptProjectToken || '',
      pdfForm: document.getElementById('manuscript-pdf-form')?.dataset.projectToken || '',
      workspaceReader: document.getElementById('workspace-reader')?.dataset.projectToken || '',
    }));
    assert.equal(afterSettingsTokens.settings, savedSettingsJson.project_token);
    assert.equal(afterSettingsTokens.body, savedSettingsJson.manuscript_project_token);
    if (afterSettingsTokens.pdfForm) assert.equal(afterSettingsTokens.pdfForm, savedSettingsJson.manuscript_project_token);
    if (afterSettingsTokens.workspaceReader) assert.equal(afterSettingsTokens.workspaceReader, savedSettingsJson.manuscript_project_token);
    const postSettingsReview = await migrationPage.request.get(
      server.fixture.url + '/api/analysis-review?project_token=' + afterSettingsTokens.body);
    assert.equal(postSettingsReview.status(), 200, 'Manuscript-token endpoint must not 409 after non-reloading /api/settings save');
    assert.deepEqual(fs.readFileSync(implicit.source),implicitSource);
    assert.deepEqual(migrationErrors,[]);
    await migrationPage.close();

    const savedProject=server.fixture.projects[0], original=fs.readFileSync(savedProject.source);
    const savedPage=await browser.newPage({viewport:{width:1440,height:1000}});
    assert.equal((await savedPage.request.post(server.fixture.url+'/api/project-open',{data:{path:savedProject.root}})).status(),200);
    await savedPage.goto(server.fixture.url);
    await savedPage.locator('#tab-view-project').click();
    await savedPage.locator('#settings-speech').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Narrator');
    await savedPage.locator('[data-speech-action=schema_preview]').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-schema-review').textContent.includes('lixity-audio-settings/6'));
    await Promise.all([savedPage.waitForNavigation(), savedPage.locator('[data-speech-action=schema_apply]').click()]);
    await savedPage.locator('#tab-view-project').click();
    await savedPage.route('**/api/speech?*', async route => {
      const response = await route.fetch();
      const data = await response.json();
      const zonos = data.workers.find(worker => worker.engines.includes('mlx-audio'));
      zonos.state = 'ready';
      await route.fulfill({response, json: data});
    }, {times:1});
    await savedPage.locator('#settings-speech').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Narrator');
    await savedPage.locator('#speech-language').selectOption('de');
    await savedPage.locator('[data-speech-action=create]').click();
    assert.equal(await savedPage.locator('#speech-engine').inputValue(),'mlx-audio');
    await assertEngineChoices(savedPage);
    assert.equal(await savedPage.locator('#speech-voice').inputValue(),'reference', 'An existing recording makes the author voice the first choice');
    assert.equal(await savedPage.locator('#speech-voice option[value=liesel]').count(),1,'The German preset remains available');
    assert.equal(await savedPage.locator('#speech-reference_id').inputValue(),'', 'A new profile does not bind a saved recording');
    await savedPage.locator('#speech-service > summary').click();
    const draftProbe=savedPage.waitForResponse(response=>new URL(response.url()).searchParams.get('engine')==='mlx-audio');
    await savedPage.locator('[data-speech-action=worker_refresh]').click();
    const refreshedWorker=await draftProbe;
    assert.equal(refreshedWorker.status(),200);
    assert.equal((await refreshedWorker.json()).workers.find(worker=>worker.engines.includes('mlx-audio')).state,'unavailable');
    await savedPage.waitForFunction(expected=>document.querySelector('#speech-worker-status').textContent===expected,
      data.fixtures[savedProject.locale].labels.speech_local_worker_setup_required);
    assert.equal(await savedPage.locator('#speech-worker-guide').getAttribute('href'),data.audioCapabilities['mlx-audio'].guide_url);
    await savedPage.locator('[data-speech-action=profiles_discard]').click();
    await savedPage.locator('#speech-language').selectOption('de');
    await savedPage.locator('[data-speech-action=create]').click();
    assert.equal(await savedPage.locator('#speech-language').inputValue(),'de','New author profiles retain the supported chosen language');
    assert.equal(await savedPage.locator('#speech-engine').inputValue(),'ims-toucan');
    await assertEngineChoices(savedPage);
    assert.equal(await savedPage.locator('#speech-speed').inputValue(),String(data.audioCapabilities['ims-toucan'].speed.default));
    await savedPage.locator('#speech-speed').fill('1.3');
    await savedPage.locator('#speech-name').fill('Saved synthetic narrator');
    await savedPage.locator('#speech-reference_id').selectOption(server.fixture.reference_id);
    const saveRequest=savedPage.waitForRequest(request=>request.url().endsWith('/api/settings'));
    await Promise.all([savedPage.waitForNavigation(),savedPage.locator('[data-speech-action=save]').click()]);
    const savedPayload=(await saveRequest).postDataJSON();
    assert.equal(Object.hasOwn(savedPayload.audio,'target'),false);
    assert.ok(Object.values(savedPayload.audio.profiles).every(profile=>!Object.hasOwn(profile,'target')));
    assert.equal(savedPayload.audio.profiles.narrator.speed,1);
    assert.equal(savedPayload.audio.profiles[savedPayload.audio.selected].speed,1.3);
    assert.equal(savedPayload.audio.profiles[savedPayload.audio.selected].engine,'ims-toucan');
    assert.equal(savedPayload.audio.profiles.designed_voice.voice_description,voiceDescription);
    await savedPage.locator('#tab-view-project').click();
    await savedPage.locator('#settings-speech').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Saved synthetic narrator');
    assert.equal(await savedPage.locator('#speech-engine').inputValue(),'ims-toucan');
    assert.equal(await savedPage.locator('#speech-speed').inputValue(),'1.3');
    assert.equal(await savedPage.locator('#speech-reference_id').inputValue(),server.fixture.reference_id);
    await savedPage.locator('#speech-profile').selectOption('reference_voice');
    await assertEngineChoices(savedPage,'qwen3-base');
    assert.ok(await savedPage.locator('#speech-reference_id').isVisible());
    assert.equal(await savedPage.locator('#speech-reference_id').getAttribute('aria-describedby'), 'speech-reference-hint');
    assert.equal(await savedPage.locator('#speech-reference_id').inputValue(),server.fixture.reference_id);
    assert.ok((await savedPage.locator('#speech-engine').getAttribute('data-help')).includes(data.audioCapabilities['qwen3-base'].name));
    await Promise.all([savedPage.waitForNavigation(),savedPage.locator('[data-speech-action=save]').click()]);
    await savedPage.locator('#tab-view-project').click();
    await savedPage.locator('#settings-speech').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-name')?.value==='Reference narrator');
    assert.equal(await savedPage.locator('#speech-engine').inputValue(),'qwen3-base');
    assert.equal(await savedPage.locator('#speech-reference_id').inputValue(),server.fixture.reference_id);
    const referenceProfile=await savedPage.locator('#speech-profile').inputValue();
    await savedPage.keyboard.press('Escape');
    await savedPage.locator('#settings-speech-output').click();
    await savedPage.waitForFunction(()=>document.querySelector('#speech-profile')?.value);
    assert.equal(await savedPage.locator('#speech-target').inputValue(),'local','Execution target is not restored from saved audio settings');
    await savedPage.locator('.speech-run-options > summary').click();
    await savedPage.locator('#speech-ignore-direction').check();
    const baseStart=savedPage.waitForRequest(request=>request.url().endsWith('/api/speech-render'));
    await savedPage.locator('[data-speech-action=chapter_render]').click();
    const basePayload=(await baseStart).postDataJSON();
    assert.equal(basePayload.profile_id,referenceProfile,'Chapter starts using the selected reference profile');
    assert.equal(Object.hasOwn(basePayload,'profile'),false);
    await savedPage.waitForFunction(()=>!document.querySelector('#speech-audio-player').hidden);
    assert.equal(/^target\s*=/m.test(fs.readFileSync(savedProject.config,'utf8')),false,'Project TOML excludes the per-render target');
    assert.ok(fs.readFileSync(savedProject.config,'utf8').includes('Saved synthetic narrator'));
    assert.deepEqual(fs.readFileSync(savedProject.source),original);
    await savedPage.close();
    const legacyProject=server.fixture.legacy;
    const legacyConfig=fs.readFileSync(legacyProject.config), legacySource=fs.readFileSync(legacyProject.source);
    for(const width of [1440,320]) {
      const page=await browser.newPage({viewport:{width,height:1000}}), errors=[], posts=[];
      page.on('pageerror',error=>errors.push(error.message));
      page.on('request',request=>{if(request.method()==='POST') posts.push(request.url());});
      assert.equal((await page.request.post(server.fixture.url+'/api/project-open',{data:{path:legacyProject.root}})).status(),200);
      await page.goto(server.fixture.url);
      await page.locator('#tab-view-project').click();
      const opened=page.waitForResponse(response=>new URL(response.url()).pathname.endsWith('/api/speech') && response.request().method()==='GET');
      await page.locator('#settings-speech').click();
      const data=await (await opened).json();
      assert.equal(data.requires_migration,true);
      assert.equal(data.settings,null);
      assert.ok(data.configuration_error.includes('audio-migrate'));
      const dialog=page.locator('#modal-speech');
      await page.waitForFunction(()=>document.querySelector('#speech-status').textContent.includes('audio-migrate'));
      for(const action of ['create','save','preview','chapter_render'])
        assert.equal(await dialog.locator('[data-speech-action='+action+']').isDisabled(),true,action+' requires explicit migration');
      assert.equal(await page.locator('#speech-name').isDisabled(),true);
      assert.equal(await dialog.locator('#speech-audio-player').evaluate(element => element.hidden),true);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await dialog.screenshot({path:path.join(artifacts,`audio-migration-blocked-${width}.png`)});
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(),false);
      assert.equal(await page.locator('#settings-speech').evaluate(el=>el===document.activeElement),true);
      await page.locator('#tab-view-analysis').click();
      await page.locator('#reader-speech').click();
      await page.waitForFunction(()=>document.querySelector('#speech-status').textContent.includes('audio-migrate'));
      assert.equal(await dialog.locator('[data-speech-action=create]').isDisabled(),true);
      assert.equal(await dialog.locator('[data-speech-action=save]').isDisabled(),true);
      await page.keyboard.press('Escape');
      assert.equal(await dialog.isVisible(),false);
      assert.deepEqual(posts,[],'Opening, reading and closing legacy audio settings cannot send writes');
      assert.deepEqual(errors,[]);
      assert.deepEqual(fs.readFileSync(legacyProject.config),legacyConfig,'Both retained legacy profiles and their lexicon survive dialog access');
      assert.deepEqual(fs.readFileSync(legacyProject.source),legacySource,'Migration guidance never changes source');
      await page.close();
    }
    console.log(`Native audio: three creation engines, retained profiles, and synthetic WAV over real HTTP across ${server.fixture.projects.length} locales at 1440/320. Paragraph previews, cache/target controls, cancellation, stale results, keyboard/Escape and unchanged sources passed. ${artifacts}`);
  } finally { fixtureClosing = true; await server.close(); }
}

(async () => {
  const browser = await launchChromium();
  try {
    if (process.argv.includes('--native-speech')) { await verifyNativeSpeech(browser); return; }
    const page = await browser.newPage({viewport: {width: 1280, height: 900}});
    const submissions = [];
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('http://lixity.test/**', async route => {
      if (route.request().url().includes('/api/')) {
        if (route.request().url().endsWith('/settings')) submissions.push(route.request().postDataJSON());
        await route.fulfill({json: {ok: true, locked: true, records: [], message: 'Test'}});
      } else await route.fulfill({contentType: 'text/html', body: data.baseline});
    });
    await page.goto('http://lixity.test/');
    await page.locator('#tab-view-project').click();
    assert.equal(await page.locator('#tab-view-project').getAttribute('aria-selected'), 'true');
    await page.locator('#controls').screenshot({path: '/tmp/lixity-controls-fixed.png'});
    await page.locator('#settings-thresholds > summary').click();
    assert.equal(await page.locator('#set-z-mild').inputValue(), '2.5');
    assert.equal(await page.locator('#set-fdr-q').inputValue(), '0.05');
    await page.locator('#set-z-strong').fill('1.5');
    await page.locator('[data-action="settings"]').click();
    assert.equal(submissions.length, 0);
    assert.ok(await page.locator('#set-z-strong').evaluate(input => input.validationMessage.length > 0));
    await page.locator('#set-z-strong').fill('3.7');
    await Promise.all([
      page.waitForResponse(response => response.url().endsWith('/api/settings')),
      page.locator('#set-z-strong').press('Enter'),
    ]);
    assert.equal(submissions.length, 1, 'Correcting the order error clears validity for keyboard submission');
    await page.locator('#set-fdr-q').fill('0');
    await page.locator('[data-action="settings"]').click();
    assert.equal(submissions.length, 1, 'The exclusive FDR lower bound is rejected');
    await page.locator('#set-fdr-q').fill('0.013');
    await Promise.all([
      page.waitForResponse(response => response.url().endsWith('/api/settings')),
      page.locator('#set-fdr-q').press('Enter'),
    ]);
    assert.equal(submissions.length, 2, 'Correcting an exclusive-bound error supports keyboard submission');
    assert.equal(submissions[1].fdr_q, 0.013);
    await page.locator('#settings-reset').click();
    assert.equal(await page.locator('#set-z-strong').inputValue(), '3.5');
    assert.equal(submissions.length, 2);
    await page.locator('#set-z-mild').fill('2.1');
    await Promise.all([
      page.waitForResponse(response => response.url().endsWith('/api/settings')),
      page.locator('[data-action="settings"]').click(),
    ]);
    assert.equal(submissions.length, 3);
    assert.equal(submissions[2].z_mild, 2.1);
    assert.equal(submissions[2].fdr_q, 0.05);
    await page.locator('#tab-view-analysis').click();
    await page.locator('#workbench-overview-open').click();
    await openAnalysisSection(page, 'style');
    await page.locator('#style-tab-heatmap').click();
    await page.locator('#heatmap-fdr-only').check();
    assert.equal(await page.locator('#heatmap tbody tr:visible').count(), 1);
    await page.locator('#heatmap-fdr-only').uncheck();
    assert.equal(await page.locator('#heatmap tbody tr:visible').count(), 2);
    await page.setViewportSize({width: 390, height: 844});
    await page.locator('#tab-view-project').click();
    assert.ok(await page.locator('#settings-form').evaluate(form => form.scrollWidth <= form.clientWidth));
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.locator('#controls').screenshot({path: '/tmp/lixity-controls-mobile-fixed.png'});
    await page.close();
    for (const language of Object.keys(data.fixtures)) for (const width of [1440,320]) {
      const page=await browser.newPage({viewport:{width,height:1000}});
      const settingsPosts=[];
      let loaded=true, release;
      let pending=null;
      page.on('pageerror',error=>errors.push(error.message));
      await page.route('http://lixity.test/**',async route=>{
        const request=route.request();
        if(request.url().endsWith('/api/settings')) {
          settingsPosts.push(request.postDataJSON());
          if(pending) await pending;
          return settingsPosts.length === 1
            ? route.fulfill({status:409,json:{ok:false,code:'stale-context',message:'Synthetic stale project'}})
            : route.fulfill({status:400,json:{ok:false,message:'Synthetic settings failure'}});
        }
        if(request.url().includes('/api/')) return route.fulfill({json:{ok:true,initialized:false}});
        return route.fulfill({contentType:'text/html',body:data.fixtures[language][loaded?'loaded':'empty']});
      });
      await page.goto('http://lixity.test/');
      await page.locator('#tab-view-project').click();
      assert.equal(page.url(),'http://lixity.test/#view-project');
      assert.ok((await page.title()).includes('Synthetic project'));
      assert.equal(await page.locator('#settings-form h3').isVisible(),true);
      assert.equal(await page.locator('#settings-scope-help').isVisible(),true);
      assert.equal(await page.locator('#settings-project-details > legend').textContent(),data.fixtures[language].labels.settings_project_details);
      assert.equal(await page.locator('#settings-analysis > legend').textContent(),data.fixtures[language].labels.settings_analysis);
      assert.equal(await page.locator('#settings-project-details #set-title').count(),1);
      assert.equal(await page.locator('#settings-project-details #set-author-name').count(),1);
      assert.equal(await page.locator('#settings-analysis #set-language').count(),1);
      assert.equal(await page.locator('#settings-analysis #set-save-analysis-defaults').count(),1);
      await page.locator('#set-title').focus();
      await page.keyboard.press('Tab');
      assert.equal(await page.locator('#set-author-name').evaluate(field=>document.activeElement===field),true);
      await page.keyboard.press('Tab');
      assert.equal(await page.locator('#set-preserve-breaks').evaluate(field=>document.activeElement===field),true);
      await page.keyboard.press('Tab');
      assert.equal(await page.locator('#settings-identity > summary').evaluate(field=>document.activeElement===field),true);
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('#project-identity-check').isVisible(),true);
      const comparisonSpacing=await page.locator('#settings-identity > summary').evaluate(summary=>({
        previous:summary.getBoundingClientRect().top-summary.parentElement.previousElementSibling.getBoundingClientRect().bottom,
        next:summary.nextElementSibling.getBoundingClientRect().top-summary.getBoundingClientRect().bottom,
      }));
      assert.ok(comparisonSpacing.previous>=6,'Keyboard focus outline must clear the preceding help text');
      assert.ok(comparisonSpacing.next>=6,'Keyboard focus outline must clear the following help text');
      await page.locator('#settings-form').screenshot({path:path.join(identityArtifacts,`${language}-${width}-comparison.png`)});
      assert.equal(await page.locator('#set-language-help').textContent(),data.fixtures[language].labels.settings_language_hint);
      assert.equal(await page.locator('#settings-project-save-help').textContent(),data.fixtures[language].labels.settings_project_save_hint);
      const languageDescription=await page.locator('#set-language').evaluate(field=>
        field.getAttribute('aria-describedby').split(/\s+/).map(id=>document.getElementById(id).textContent).join(' '));
      assert.ok(languageDescription.includes(data.fixtures[language].labels.settings_language_hint));
      assert.ok(languageDescription.includes(data.fixtures[language].labels.settings_intro));
      const saveDefaults=page.locator('#set-save-analysis-defaults');
      assert.equal(await saveDefaults.isChecked(),false,'Project defaults are always an explicit opt-in');
      assert.equal(await saveDefaults.isDisabled(),false);
      assert.ok((await saveDefaults.locator('..').textContent()).includes(data.fixtures[language].labels.settings_save_analysis_defaults));
      await page.locator('#settings-thresholds > summary').click();
      const preset=page.locator('#set-threshold-preset');
      await preset.selectOption('developmental');
      assert.equal(await page.locator('#set-z-mild').inputValue(),'3');
      await page.locator('#set-z-mild').fill('2.8');
      assert.equal(await preset.inputValue(),'custom');
      await page.locator('#settings-reset').click();
      assert.equal(await preset.inputValue(),'balanced');
      assert.equal(await page.locator('#settings-thresholds [data-sync-select]').count(),0);
      for(const id of ['set-z-mild','set-z-strong','set-fdr-q','set-fdr-method','set-dim-threshold','set-flag-min-sev']) {
        const field=page.locator('#'+id);
        assert.equal(await field.isVisible(),true);
        assert.ok((await field.getAttribute('aria-describedby')).split(/\s+/).includes('settings-scope-help'));
      }
      const corpus=page.locator('#settings-corpus-details');
      assert.equal(await corpus.locator('summary').textContent(),data.fixtures[language].labels.settings_corpus_details);
      await corpus.locator('summary').press('Enter');
      assert.equal(await corpus.locator('#set-corpus-dialogue-paragraph-share').inputValue(),'29');
      const fields=await corpus.locator('input').evaluateAll(inputs=>inputs.map(input=>({
        key:input.dataset.corpusField, name:input.labels[0]?.textContent,
        help:document.getElementById(input.getAttribute('aria-describedby'))?.textContent,
      })));
      assert.equal(fields.length,10);
      for(const field of fields) {
        assert.equal(field.name,data.fixtures[language].labels[`settings_corpus_${field.key}`]);
        assert.ok(field.help.includes(data.fixtures[language].labels[`settings_corpus_${field.key}_hint`]));
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await corpus.locator('summary').click();
      const registersToggle = page.locator('#settings-registers > summary');
      await registersToggle.click();
      for (const id of ['set-language', 'set-threshold-preset', 'set-fdr-method', 'set-flag-min-sev', 'register-template-select']) {
        await assertSelectGeometry(page.locator('#' + id), `${id} (${language}, ${width}px)`);
      }
      await registersToggle.click();
      const author=page.locator('#set-author-name');
      assert.equal(await author.inputValue(),'Synthetic Writer');
      assert.equal(await author.isDisabled(),false);
      assert.equal(await author.getAttribute('maxlength'),'500');
      assert.equal(await page.locator('label[for=set-author-name]').textContent(),data.fixtures[language].labels.project_author_name);
      assert.equal(await page.locator('#project-identity-check [data-identity-status=missing]').textContent(),data.fixtures[language].labels.project_identity_missing);
      const titleComparison=page.locator('#project-identity-check dd').first();
      assert.ok((await titleComparison.textContent()).includes(data.fixtures[language].labels.project_identity_saved+': Synthetic project'));
      assert.ok((await titleComparison.textContent()).includes(data.fixtures[language].labels.project_identity_manuscript+': '+data.fixtures[language].labels.project_identity_missing));
      assert.equal(await page.locator('#project-identity-check [data-identity-status=mismatch]').textContent(),data.fixtures[language].labels.project_identity_mismatch);
      assert.equal(await page.locator('#project-identity-check img, #project-identity-check script').count(),0);
      assert.ok((await page.locator('#project-identity-check').textContent()).includes('Other <img src=x onerror=alert(1)> Writer'));
      const identityText=await page.locator('#project-identity-check').textContent();
      assert.ok(identityText.includes(data.fixtures[language].labels.project_identity_source_metadata));
      assert.equal(identityText.includes('front_matter'),false);
      const draft='  Synthetic Élise  Writer <b>  ';
      await author.fill(draft);
      // Locale cases submit the primary action; pending-state transitions only
      // need one representative language at each viewport.
      if(language==='en') pending=new Promise(resolve=>{release=resolve;});
      const request=page.waitForRequest(request=>request.url().endsWith('/api/settings'));
      await page.locator('[data-action=settings]').click();
      await request;
      if(language==='en') {
        assert.equal(await author.isDisabled(),true,'Pending save keeps the submitted author draft stable');
        assert.equal(await page.locator('[data-action=settings]').isDisabled(),true);
        assert.equal(await page.locator('#settings-save-status').textContent(),data.fixtures.en.labels.settings_applying);
        release(); pending=null;
      }
      await page.waitForFunction(()=>!document.querySelector('[data-action=settings]').disabled);
      assert.equal(await author.inputValue(),draft,'Failed settings preserve the author input');
      assert.equal(await author.isDisabled(),false);
      assert.equal(settingsPosts[0].author_name,draft.trim(),'Only outer whitespace is normalized');
      assert.equal(settingsPosts[0].title,undefined,'Changing the author does not persist the unchanged display title');
      assert.equal(settingsPosts[0].fdr_q,0.05);
      assert.equal(Object.hasOwn(settingsPosts[0],'save_analysis_defaults'),false,'Unchecked Apply retains session behavior');
      assert.equal(await page.locator('#settings-save-status').textContent(),data.fixtures[language].labels.settings_stale_context);
      assert.equal(await page.locator('#settings-save-status').isVisible(),true);
      await saveDefaults.check();
      await page.locator('#set-language').selectOption('auto');
      await page.locator('#set-fdr-q').fill('0.013000000000003');
      const optIn=page.waitForRequest(request=>request.url().endsWith('/api/settings'));
      await page.locator('[data-action=settings]').click();
      await optIn;
      await page.waitForFunction(()=>!document.querySelector('[data-action=settings]').disabled);
      assert.equal(settingsPosts.at(-1).save_analysis_defaults,true);
      assert.equal(settingsPosts.at(-1).language,'auto','Persist the explicitly selected auto value, not the displayed locale');
      assert.equal(settingsPosts.at(-1).fdr_q,0.013000000000003);
      assert.equal(settingsPosts.at(-1).project_token,'a'.repeat(64));
      assert.equal(await saveDefaults.isChecked(),true,'Failed saves retain the opt-in draft for retry');
      assert.equal(await page.locator('#settings-save-status').textContent(),'Synthetic settings failure');
      await page.locator('#settings-form').screenshot({path:path.join(identityArtifacts,`${language}-${width}.png`)});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),language+' '+width);
      loaded=false; await page.reload(); await page.locator('#tab-view-project').click();
      assert.equal(await page.locator('#settings-scope-help').isVisible(),true);
      assert.equal(await page.locator('#settings-project-save-help').count(),0,'No project save promise without the capability');
      assert.equal(await saveDefaults.isDisabled(),true);
      assert.equal(await saveDefaults.isChecked(),false);
      assert.equal(await author.isDisabled(),true,'Author setting requires an active project');
      assert.equal(await author.inputValue(),'','No product default author is supplied');
      assert.ok((await page.locator('#set-author-name-help').textContent()).includes(data.fixtures[language].labels.project_author_unavailable));
      if(language==='en') {
        const count=settingsPosts.length;
        await page.locator('[data-action=settings]').click();
        await page.waitForFunction(()=>!document.querySelector('[data-action=settings]').disabled);
        assert.equal(settingsPosts.length,count+1);
        assert.equal(Object.hasOwn(settingsPosts.at(-1),'author_name'),false,'Disabled author capability cannot submit a project author');
        assert.equal(Object.hasOwn(settingsPosts.at(-1),'save_analysis_defaults'),false,'An idle workspace cannot request project defaults');
      }
      await page.close();
    }
    assert.deepEqual(errors, []);
    await verifySyncProjectTokensHelper(browser);
    await verifyNativeDefaults(browser);
    await verifyNativeSpeech(browser);
    console.log(`Settings guidance and project identity: ${Object.keys(data.fixtures).length} desktop/mobile locales, accessible scope/default hints, inert data and failed primary saves; pending/capability cases at both widths passed. ${identityArtifacts}`);
    console.log('Settings: localized values, validation, keyboard submission, reset, payload, FDR filter and mobile layout passed');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
