// Record saved readings and linked dossier evidence in an isolated synthetic workspace.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {performance} = require('node:perf_hooks');
const {launchHeadlessShell} = require('./browser_tools.cjs');
const {anchoredFrames, digest, shotAnchor} = require('./product_tour_capture.cjs');
const {startNativeServer} = require('../tests/browser/support/native-server.cjs');

const root = path.resolve(__dirname, '..');
const viewport = {width: 1440, height: 900};
const samples = {
  en: {
    title: 'The Lantern at North Quay', dossier: 'The lantern', term: 'lantern', cue: 'smells',
    body: 'Mara leaves the lantern by the bell.',
    note: 'When Mara returns, the lantern is in her own hands.',
    text: `# The Lantern at North Quay

## Arrival

The quay smells of rain. Mara sets the lantern beside the bell. The keeper has not come down the steps.

“Wait for the tide,” she calls towards the shed. Her voice travels across the channel.

## Crossing

The quay smells of coal. Across the water the white walls catch an early gleam. A gull drops a shell against the stones.

The ferry pulls away before the keeper can finish tying his coat.

## Return

The quay smells of smoke. Mara takes the lantern in her hands. The keeper stands on the steps now, but neither of them turns to ring the bell.
`,
  },
  de: {
    title: 'Die Laterne am Nordkai', dossier: 'Die Laterne', term: 'Laterne', cue: 'riecht',
    body: 'Mara stellt die Laterne neben die Glocke.',
    note: 'Bei der Rückkehr hält Mara die Laterne selbst in der Hand.',
    text: `# Die Laterne am Nordkai

## Ankunft

Der Kai riecht nach Regen. Mara stellt die Laterne neben die Glocke. Der Hafenmeister ist noch nicht die Stufen heruntergekommen.

„Warte auf die Flut“, ruft sie zum Schuppen hinüber. Ihre Stimme trägt bis ans andere Ufer.

## Überfahrt

Der Kai riecht nach Kohle. Auf der anderen Seite fällt schon Licht auf die weißen Wände. Eine Möwe lässt eine Muschel auf die Steine fallen.

Die Fähre legt ab, bevor der Hafenmeister seinen Mantel zugebunden hat.

## Rückkehr

Der Kai riecht nach Rauch. Mara nimmt die Laterne in die Hand. Der Hafenmeister steht nun auf den Stufen, aber keiner von beiden läutet die Glocke.
`,
  },
};

async function startProject(directory) {
  return startNativeServer(String.raw`
import json
import sys
from pathlib import Path
from lixity.research import api
from lixity.server.handler import LixityServerHandler
from lixity.server.workspaces import WorkspaceRegistry
from lixity.server.runtime import _LoopbackHTTPServer

project = Path(sys.argv[1]).resolve()
sample = json.loads((project / "sample.json").read_text(encoding="utf-8"))
api.init(project, title=sample["title"])
record = api.create_dossier(project, title=sample["dossier"], body=sample["body"])
settings = {"language":sample["language"], "manuscript":"book.md"}
term = json.dumps(sample["term"], ensure_ascii=False)
(project / "lixity.toml").write_text(
    "".join(f"{key}={json.dumps(value)}\n" for key, value in settings.items())
    + f"[terms.{term}]\ndossier_id={json.dumps(record['dossier_id'])}\n",
    encoding="utf-8",
)
source = project / "book.md"
source.write_text(sample["text"], encoding="utf-8")
LixityServerHandler.workspace_root = str(project)
LixityServerHandler.source_input = str(source)
LixityServerHandler.language = sample["language"]
with _LoopbackHTTPServer(("127.0.0.1", 0), LixityServerHandler) as server:
    server.workspaces = WorkspaceRegistry(LixityServerHandler)
    print(json.dumps({"url": f"http://127.0.0.1:{server.server_port}"}), flush=True)
    server.serve_forever()
`, directory);
}

async function record(language, plan, work, checkOnly) {
  const sample = samples[language];
  assert.ok(sample, 'Choose en or de for this walkthrough');
  fs.mkdirSync(work, {recursive:true});
  const project = fs.mkdtempSync(path.join(work, 'sample-'));
  fs.writeFileSync(path.join(project, 'sample.json'), JSON.stringify({...sample, language}));
  let browser, server;
  try {
    server = await startProject(project);
    browser = await launchHeadlessShell();
    const context = await browser.newContext({viewport, locale:language,
      colorScheme:'light', reducedMotion:'reduce',
      ...(checkOnly ? {} : {recordVideo:{dir:work, size:viewport}})});
    const origin = new URL(server.fixture.url).origin;
    await context.route('**/*', route =>
      new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
    const page = await context.newPage();
    page.setDefaultTimeout(7500);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.addInitScript(() => document.addEventListener('DOMContentLoaded', () => {
      const pointer = document.createElement('span');
      pointer.style.cssText = 'position:fixed;pointer-events:none;left:0;top:0;width:18px;height:18px;' +
        'margin:-9px;border-radius:50%;border:2px solid #1d5aad;background:#7aaeff66;' +
        'z-index:2147483647;visibility:hidden';
      document.body.append(pointer);
      window.addEventListener('mousemove', event => {
        pointer.style.visibility = 'visible';
        pointer.style.left = `${event.clientX}px`;
        pointer.style.top = `${event.clientY}px`;
      }, {passive:true});
      window.addEventListener('mousedown', () => {pointer.style.scale = '.72';}, {passive:true});
      window.addEventListener('mouseup', () => {pointer.style.scale = '1';}, {passive:true});
    }));

    await page.goto(server.fixture.url);
    await page.evaluate(() => document.fonts.ready);
    assert.equal(await page.locator('html').getAttribute('lang'), language);
    async function label(key) {
      return page.evaluate(key => uiLabel(key), key);
    }

    const workbench = page.locator('#workbench-overview-open');
    const analysis = page.locator('#tab-view-analysis');
    async function openTrace(key) {
      const trace = page.locator('#trace-' + key);
      if (!await trace.isVisible()) {
        if (await analysis.isVisible()) await analysis.click();
        if (await workbench.isVisible()) await workbench.click();
        const section = await trace.evaluate(el => el.closest('section').id);
        const workflow = section === 'flags' ? 'review' : 'explore';
        await page.locator(`[data-analysis-workflow="${workflow}"]`).click();
        await page.locator(`[data-analysis-section-target="${section}"]`).click();
      }
      if (!await trace.evaluate(el => el.open)) await trace.locator(':scope > summary').click();
      return trace;
    }

    async function point(target) {
      const box = await target.boundingBox();
      if (!box || box.y < 0 || box.y + box.height > viewport.height) await target.scrollIntoViewIfNeeded();
      const shown = await target.boundingBox();
      assert.ok(shown?.width && shown.height, 'The walkthrough control must be visible');
      await page.mouse.move(shown.x + shown.width / 2, shown.y + shown.height / 2, {steps:14});
      if (!checkOnly) await page.waitForTimeout(460);
    }

    async function clicks(target) {
      await point(target);
      await target.click();
    }
    const mark = page.locator('mark.motif-hit-current').first();
    const closeMark = page.locator('#motif-selection-bar button').last();
    const transfer = await label('trace_transfer');
    const observations = {};

    async function film(id, action) {
      const scene = plan.scenes.find(scene => scene.id === id);
      const length = (scene.end - scene.start) * 1000;
      if (checkOnly) await page.screenshot({path:path.join(work, id + '-start.png')});
      if (!checkOnly) await shotAnchor(page);
      const start = performance.now();
      if (!checkOnly) await page.waitForTimeout(750);
      await action();
      observations[id] = Math.round(performance.now() - start);
      if (!checkOnly) {
        assert.ok(observations[id] < length - 1800, `The ${id} shot needs more reading time`);
        await page.waitForTimeout(length + 300 - observations[id]);
      }
      if (checkOnly) await page.screenshot({path:path.join(work, id + '-end.png')});
    }

    const markers = await openTrace('markers');
    await markers.locator('input[type="search"], input:not([type])').first().fill(sample.cue);
    const choice = markers.locator('.lt-choice').first();
    await choice.waitFor();
    await choice.locator('summary').click();
    const save = choice.getByRole('button', {name:await label('trace_save'), exact:true});
    await save.scrollIntoViewIfNeeded();
    await film('decision', async () => {
      const reading = choice.locator('select').first();
      await point(reading);
      await reading.selectOption('voice');
      if (!checkOnly) await page.waitForTimeout(950);
      const status = choice.locator('select').nth(1);
      await point(status);
      await status.selectOption('keep');
      if (!checkOnly) await page.waitForTimeout(700);
      await clicks(save);
      await choice.getByText(await label('trace_saved'), {exact:true}).waitFor();
      assert.match(await choice.locator('summary').innerText(), new RegExp(await label('trace_keep')));
    });

    await page.reload();
    const queue = await openTrace('queue');
    const entry = queue.locator('article').first();
    await entry.locator('mark').waitFor();
    assert.equal(await entry.locator('mark').innerText(), sample.cue);
    assert.match(await entry.innerText(), new RegExp(await label('trace_voice')));
    const jump = entry.getByRole('button').first();
    await jump.scrollIntoViewIfNeeded();
    await film('return', async () => {
      if (!checkOnly) await page.waitForTimeout(1900);
      await clicks(jump);
      await mark.waitFor();
      assert.equal(await mark.innerText(), sample.cue);
    });

    await closeMark.click();
    const motifs = await openTrace('motifs');
    await motifs.locator('[data-workspace-dossier]').waitFor();
    const motifChoice = motifs.locator('.lt-choice').last();
    await motifChoice.locator('summary').click();
    const add = motifChoice.getByRole('button', {name:transfer, exact:true});
    await add.scrollIntoViewIfNeeded();
    await film('transfer', async () => {
      await clicks(add);
      await motifChoice.locator('select').last().locator('option', {hasText:sample.dossier}).waitFor({state:'attached'});
      if (!checkOnly) await page.waitForTimeout(1400);
      await clicks(add);
      await page.locator('#research-revision-stage-edit').waitFor();
    });
    const draft = page.locator('#research-revision-field-body');
    const reader = page.locator('#workspace-reader-body');
    await film('dossier', async () => {
      await clicks(page.locator('#research-revision-stage-edit'));
      await draft.waitFor();
      const body = await draft.inputValue();
      const index = body.indexOf('\n\nLixity/2 · ');
      assert.ok(index > 0, 'The dossier draft must contain a generated passage reference');
      await draft.fill(body.slice(0, index) + '\n\n' + sample.note + body.slice(index));
      if (!checkOnly) await page.waitForTimeout(1700);
      await clicks(page.locator('#research-revision-save'));
      await draft.waitFor({state:'hidden'});
      await clicks(motifs.locator('[data-workspace-dossier]'));
      await reader.getByText(sample.note, {exact:true}).waitFor();
    });
    const evidence = reader.getByRole('button', {name:/¶ 5$/});
    await evidence.scrollIntoViewIfNeeded();
    await film('evidence', async () => {
      if (!checkOnly) await page.waitForTimeout(2000);
      await clicks(evidence);
      await mark.waitFor();
      assert.equal((await mark.innerText()).toLowerCase(), sample.term.toLowerCase());
      const paragraph = await mark.evaluate(node => node.closest('.ptext').textContent.trim());
      assert.ok(paragraph.startsWith(sample.text.trim().split('\n\n').at(-1)),
        'The verified link must reopen the passage in the final chapter');
    });
    assert.deepEqual(errors, [], 'The filmed journey produces no browser errors');
    if (checkOnly) return {language, viewport, observations};
    const video = page.video();
    await context.close();
    const source = await video.path();
    const blocks = plan.scenes.map(({id,start,end}) => ({id, frames:(end-start)*plan.fps}));
    const frames = anchoredFrames(source, blocks);
    const movie = path.join(work, 'take.webm');
    fs.renameSync(source, movie);
    const commit = execFileSync('git', ['rev-parse', 'HEAD'], {cwd:root, encoding:'utf8'}).trim();
    return {language, viewport, theme:'light', commit, frames, observations,
      sha256:digest(fs.readFileSync(movie))};
  } finally {
    await browser?.close();
    await server?.close();
    fs.rmSync(project, {recursive:true, force:true});
  }
}

const [language, timing, work, check] = process.argv.slice(2);
const plan = JSON.parse(fs.readFileSync(timing, 'utf8'));
record(language, plan, work, check === '--check').then(
  result => console.log(JSON.stringify(result)),
  error => {console.error(error); process.exitCode = 1;},
);
