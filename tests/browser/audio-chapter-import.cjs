// Completed chapter imports are explicit, bound, and usable without a speech worker.
const {assertControlSpacing} = require('./support/control-spacing.cjs');
const {launchChromium} = require('../../scripts/browser_tools.cjs');
const {startNativeServer} = require('./support/native-server.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

(async()=>{
  const artifacts=fs.mkdtempSync('/tmp/lixity-audio-chapter-import-');
  const server=await startNativeServer(`
import base64,json,sys
from pathlib import Path
from http.server import ThreadingHTTPServer
from lixity.server.handler import LixityServerHandler
from lixity.speech import generate_silence_wav
import lixity.speech_status as status
status.worker_health=lambda target,**kwargs:{'target':target,'state':'unavailable','model':None}
base=Path(sys.argv[1]); root=base/'project'; root.mkdir()
source=root/'manuscript.md'; source.write_text('## Garden\\n\\nA synthetic bird sings.\\n\\n## Street\\n\\nA second synthetic scene.\\n')
(root/'lixity.toml').write_text('language="en"\\nmanuscript="manuscript.md"\\n')
LixityServerHandler.workspace_root=str(root); LixityServerHandler.source_input=str(source)
LixityServerHandler.exports_dir=str(base/'exports'); LixityServerHandler.language='en'
LixityServerHandler.refresh()
server=ThreadingHTTPServer(('127.0.0.1',0),LixityServerHandler)
print(json.dumps({'url':f'http://127.0.0.1:{server.server_port}','wav':base64.b64encode(generate_silence_wav(.1)).decode()}),flush=True)
server.serve_forever()
`,artifacts);
  const browser=await launchChromium();
  try {
    for(const width of [1440,320]) {
      const page=await browser.newPage({viewport:{width,height:900}}),errors=[];
      page.on('pageerror',error=>errors.push(error.message));
      try {
        await page.goto(server.fixture.url);
        await page.evaluate(()=>document.dispatchEvent(new CustomEvent('lixity:open-speech-studio',{detail:{mode:'output'}})));
        await page.locator('.speech-chapter-recording > summary').click();
        await page.locator('#speech-chapter_audio_file').waitFor({state:'visible'});
        await page.waitForFunction(()=>!document.querySelector('[data-speech-action=chapter_audio_import]').disabled);
        await page.locator('#speech-chapter').selectOption('2');
        const bound=await page.evaluate(()=>({project_token:document.querySelector('#settings-form').dataset.projectToken,source_sha256:document.body.dataset.manuscriptSourceSha256}));
        const wav = {name:'chapter.wav',mimeType:'audio/wav',buffer:Buffer.from(server.fixture.wav,'base64')};
        const file = page.locator('#speech-chapter_audio_file');
        await file.setInputFiles(wav);
        await page.locator('[data-speech-action=chapter_audio_discard]').click();
        assert.equal(await file.evaluate(input => input.files.length), 0);
        await file.setInputFiles(wav);
        const pending=page.waitForRequest(request=>request.url().endsWith('/api/speech-audio-import'));
        await page.locator('[data-speech-action=chapter_audio_import]').click();
        const submitted=(await pending).postDataJSON();
        assert.equal(submitted.chapter,2);
        assert.equal(submitted.project_token,bound.project_token);
        assert.equal(submitted.source_sha256,bound.source_sha256);
        await page.waitForFunction(()=>document.querySelector('#speech-chapter-audio-status').textContent.includes(uiLabel('speech_chapter_audio_ready')));
        const inventory=await page.evaluate(async bound=>(await fetch('/api/speech-audio-artifacts?'+new URLSearchParams(bound))).json(),bound);
        assert.equal(inventory.artifacts.length,1);
        assert.equal(inventory.artifacts[0].origin,'imported');
        assert.equal(await page.locator('#speech-chapter-audio-status').innerText().then(text=>text.includes(inventory.artifacts[0].audio_sha256)),false);
        await page.locator('#speech-chapter_audio_file').setInputFiles({name:'broken.wav',mimeType:'audio/wav',buffer:Buffer.from('not a WAV')});
        await page.locator('[data-speech-action=chapter_audio_import]').click();
        await page.waitForFunction(()=>document.querySelector('#speech-chapter-audio-status').textContent.includes('WAV'));
        const after=await page.evaluate(async bound=>(await fetch('/api/speech-audio-artifacts?'+new URLSearchParams(bound))).json(),bound);
        assert.deepEqual(after.artifacts,inventory.artifacts,'A bad import cannot replace retained audio');
        await page.locator('#speech-chapter-audio-status').scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(artifacts,`chapter-import-${width}.png`)});
        const inventoryFailure='Synthetic retained-audio inventory is unreadable.';
        await page.route('**/api/speech-audio-artifacts?*',route=>route.fulfill({status:503,json:{ok:false,message:inventoryFailure}}));
        await page.locator('#speech-tab-direction').click();
        await page.locator('#speech-tab-output').click();
        await page.waitForFunction(message=>document.querySelector('#speech-chapter-audio-status').textContent===message,inventoryFailure);
        await page.locator('#speech-chapter').selectOption('1');
        assert.equal(await page.locator('#speech-chapter-audio-status').innerText(),inventoryFailure,
          'Changing chapter after an unreadable inventory must not claim an old missing/ready state');
        await page.locator('#speech-chapter').selectOption('2');
        assert.equal(await page.locator('#speech-chapter-audio-status').innerText(),inventoryFailure);
        await page.unroute('**/api/speech-audio-artifacts?*');
        await file.setInputFiles(wav);
        const reloaded = page.waitForResponse(response => response.url().includes('/api/speech-audio-artifacts?'));
        await page.locator('[data-speech-action=chapter_audio_import]').click();
        assert.equal((await reloaded).status(), 200, 'Import after an inventory failure reloads all chapters');
        await page.waitForFunction(()=>document.querySelector('#speech-chapter-audio-status').textContent.includes(uiLabel('speech_chapter_audio_ready')));
        const editions = page.locator('.speech-editions');
        await editions.locator(':scope > summary').click();
        await editions.locator('details > summary').first().click();
        await page.locator('#speech-edition_name').fill('Studio reading ' + width);
        await page.locator('#speech-edition_language').fill('en');
        await assertControlSpacing(editions.locator('[data-speech-action=edition_create], [data-speech-action=edition_copy]'), 'listening editions');
        await editions.locator('[data-speech-action=edition_create]').click();
        await page.waitForFunction(width=>document.querySelector('#speech-edition_select').selectedOptions[0]?.textContent.includes('Studio reading '+width),width);
        const chapterTwo = editions.locator('details').filter({has:page.locator('summary').filter({hasText:'2 · Street'})}).last();
        await chapterTwo.locator('summary').first().click();
        await chapterTwo.locator('[data-speech-action=audit_listen]').first().click();
        await page.waitForFunction(()=>document.querySelector('.speech-editions audio').currentSrc.includes('audio-edition-take'));
        assert.equal(await chapterTwo.evaluate(row=>getComputedStyle(row).borderInlineStartWidth),'0px');
        assert.equal(await chapterTwo.evaluate(row=>getComputedStyle(row).borderBlockStartWidth),'1px');
        assert.ok(await editions.evaluate(panel=>panel.scrollWidth <= panel.clientWidth + 1));
        const chapterActions = chapterTwo.locator(':scope > .row').first();
        await assertControlSpacing(chapterActions.locator('button'), 'chapter actions at ' + width);
        await chapterActions.scrollIntoViewIfNeeded();
        if (width === 320) {
          for (const action of await chapterActions.locator('button').all()) {
            assert.ok(await action.evaluate(el => {
              const box = el.getBoundingClientRect();
              return el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
            }), 'The reader toolbar must leave chapter actions reachable');
          }
        }
        await page.screenshot({path:path.join(artifacts,'edition-rows-'+width+'.png')});
        const mixer = chapterTwo.locator('details').filter({has:page.locator('summary').filter({hasText:'Mix with SoundCraft'})}).first();
        await mixer.locator('summary').click();
        if (process.env.LIXITY_SOUNDCRAFT_CLI) {
          await mixer.getByLabel('Gain (dB)',{exact:true}).first().fill('-6');
          await mixer.getByLabel('End (s, blank for full length)').fill('0.075');
          const bounced = page.waitForResponse(r=>r.url().includes('/audio-editions') && r.request().method()==='POST' && r.request().postDataJSON().action==='mix');
          await mixer.getByRole('button',{name:'Save mix as a new take'}).click();
          assert.equal((await bounced).status(),200);
          await chapterTwo.locator('.row span').filter({hasText:'Mixed'}).first().waitFor();
        } else {
          assert.match(await mixer.innerText(), /LIXITY_SOUNDCRAFT_CLI/);
        }
        const archive = await page.request.get(await editions.locator('a[download]').evaluate(a=>a.href));
        assert.equal(archive.status(),200);
        assert.equal((await archive.body()).subarray(0,2).toString(),'PK');
        await page.evaluate(()=>{
          window.requestedInputs = [];
          navigator.mediaDevices.enumerateDevices = async ()=>['A','B'].map(deviceId=>({deviceId,kind:'audioinput',label:'Microphone '+deviceId}));
          navigator.mediaDevices.getUserMedia = async constraints => {
            const id = constraints.audio.deviceId?.exact || 'A';
            window.requestedInputs.push(id);
            const context = new AudioContext(), oscillator = context.createOscillator(), output = context.createMediaStreamDestination();
            oscillator.connect(output); oscillator.start(); await context.resume();
            const track=output.stream.getAudioTracks()[0];
            Object.defineProperty(track,'getSettings',{value:()=>({deviceId:window.wrongDevice ? 'A' : id})});
            Object.defineProperty(track,'label',{value:'Microphone '+id});
            window.syntheticChapterContext = context;
            return output.stream;
          };
        });
        await chapterTwo.locator('[data-speech-action=edition_recorded]').click();
        const microphone = chapterTwo.locator('details').filter({has:page.locator('[data-speech-action=edition_save_take]')}).last();
        await microphone.locator('select').selectOption('B');
        await page.evaluate(()=>{window.wrongDevice=true;});
        await microphone.locator('[data-speech-action=record_start]').click();
        await microphone.locator('[role=status]').filter({hasText:'Input unavailable or ambiguous'}).waitFor();
        await page.evaluate(()=>{window.wrongDevice=false;window.requestedInputs=[];});
        await microphone.locator('[data-speech-action=edition_probe]').click();
        await microphone.locator('[role=status]').filter({hasText:'Last speech sample · Microphone B'}).waitFor();
        await microphone.locator('audio[controls]').waitFor();
        const recorded = page.waitForResponse(r=>r.url().endsWith('/chapter-recording') && r.request().postDataJSON().action==='append');
        await microphone.locator('[data-speech-action=record_start]').click();
        assert.equal((await recorded).status(),200);
        await microphone.locator('[data-speech-action=record_stop]').click();
        await page.waitForFunction(()=>!document.querySelector('#speech-chapter').disabled);
        assert.deepEqual(await page.evaluate(()=>window.requestedInputs),['B','B']);
        await microphone.locator('[data-speech-action=edition_listen_draft]').click();
        await page.waitForFunction(()=>[...document.querySelectorAll('.speech-editions audio')].some(a=>a.src.startsWith('blob:') && !a.paused));
        const saved = page.waitForResponse(r=>r.url().endsWith('/chapter-recording') && r.request().postDataJSON().action==='save');
        await microphone.locator('[data-speech-action=edition_save_take]').click();
        assert.equal((await saved).status(),200);
        await page.evaluate(()=>window.syntheticChapterContext.close());
        const compare = chapterTwo.locator('details').filter({has:page.locator('summary').filter({hasText:'Compare two takes'})}).first();
        await compare.locator('summary').click();
        for (const side of ['A','B']) {
          const id=await compare.getByLabel(side,{exact:true}).inputValue();
          await compare.getByRole('button',{name:new RegExp('^'+side+' ·')}).click();
          await page.waitForFunction(id=>new URL(document.querySelector('.speech-editions audio').currentSrc).searchParams.get('id')===id,id);
        }
        const remove = page.locator('[data-speech-action=chapter_audio_delete]');
        page.once('dialog', dialog => dialog.dismiss());
        await remove.click();
        assert.equal(await remove.isVisible(), true, 'Cancelling removal leaves the recording available');
        const stale = await page.request.post(server.fixture.url + '/api/speech-audio-delete', {
          data: {...bound, chapter:2, audio_sha256:'0'.repeat(64)}
        });
        assert.equal(stale.status(), 409, 'The API rejects a delete for a different recording');
        page.once('dialog', dialog => dialog.accept());
        const deleted = page.waitForResponse(response => response.url().endsWith('/api/speech-audio-delete'));
        await remove.click();
        assert.deepEqual(await (await deleted).json(), {ok:true, cleanup_pending:false});
        await remove.waitFor({state:'hidden'});
        assert.equal(await file.evaluate(input => input === document.activeElement), true);
        const remaining = await page.evaluate(async bound => (await fetch('/api/speech-audio-artifacts?' + new URLSearchParams(bound))).json(), bound);
        assert.deepEqual(remaining.artifacts, []);
        assert.deepEqual(errors,[]);
      } finally {await page.close();}
    }
    console.log('Chapter audio import, discard, safe deletion and failed replacement passed: '+artifacts);
  } finally {await browser.close();await server.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
