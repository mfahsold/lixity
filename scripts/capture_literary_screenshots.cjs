// Capture the editable reading workflow in a disposable project.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {launchChromium} = require('./browser_tools.cjs');
const {startPythonServer} = require('../tests/browser/support/native-server.cjs');
const {openAnalysisSection} = require('../tests/browser/support/analysis-workflow.cjs');

const examples = {
  en: {
    title: 'The lantern at Warehouse 4',
    chapters: ['The east gate', 'The inspection', 'The far quay'],
    opening: 'The lantern caught the rust on the broken lock. Mara listened for the watchman’s boots.',
    scene: 'Fog rolled under the gate. Ivo folded the dispatch sheet and held it away from the rain.',
    middle: 'The clerk set a lantern beside the ledger. Fog swallowed the gate as Mara read out number seventeen.',
    ending: 'Mara left the lantern burning for the ferry. From the far quay the glow was barely visible.',
    edit: 'The watchman came around the corner with rain running from his cap.',
    motif: 'lantern', alias: 'glow', pattern: 'fog … gate',
    dossier: 'East gate and lantern',
    body: 'Mara sees the lantern by the broken lock in the first chapter. Its position matters for what she can see.',
    observation: 'At the far quay the lantern becomes a signal for the ferry.',
    transfer: 'Add to dossier',
    current: 'Exact match in current manuscript',
  },
  de: {
    title: 'Die Laterne am Speicher 4',
    chapters: ['Das Osttor', 'Die Inspektion', 'Der ferne Kai'],
    opening: 'Die Laterne beleuchtete den Rost am kaputten Schloss. Mara lauschte auf die Stiefel des Wachmanns.',
    scene: 'Nebel kroch durch das Tor. Ivo faltete den Versandschein zusammen und hielt ihn aus dem Regen.',
    middle: 'Der Schreiber stellte eine Laterne neben das Hauptbuch. Nebel verschluckte das Tor, als Mara die Nummer siebzehn vorlas.',
    ending: 'Mara ließ die Laterne für die Fähre brennen. Vom fernen Kai aus war das Licht kaum zu sehen.',
    edit: 'Der Wachmann bog um die Ecke. Regen lief von seiner Mütze.',
    motif: 'Laterne', alias: 'Licht', pattern: 'nebel … tor',
    dossier: 'Osttor und Laterne',
    body: 'Im ersten Kapitel sieht Mara die Laterne am kaputten Schloss. Ihr Standort bestimmt, was sie erkennen kann.',
    observation: 'Am fernen Kai wird die Laterne zum Signal für die Fähre.',
    transfer: 'Ins Dossier übernehmen',
    current: 'Exakte Fundstelle im aktuellen Manuskript',
  },
};

const boot = String.raw`
import json, sys, threading
from pathlib import Path
from lixity.manuscript_editing import ManuscriptStore
from lixity.research import api
from tests.support import make_handler, LoopbackServer

root, language, copy = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
api.init(root, title=copy["title"], language=language)
dossier = api.create_dossier(root, title=copy["dossier"], body=copy["body"])["dossier_id"]
source = root / "warehouse-4.md"
(root / "lixity.toml").write_text(
    f'language = "{language}"\nmanuscript = "{source.name}"\n'
    f'[terms.{copy["motif"]}]\ndossier_id = "{dossier}"\naliases = [{json.dumps(copy["alias"])}]\n',
    encoding="utf-8",
)
heading, middle, ending = (f"## {title}" for title in copy["chapters"])
tail = f'\n\n{middle}\n\n{copy["middle"]}\n\n{ending}\n\n{copy["ending"]}\n'
front = f'# {copy["title"]}\n\n{heading}\n\n'
source.write_text(front + copy["opening"] + "\n\n---\n\n" + copy["scene"] + tail, encoding="utf-8")
store = ManuscriptStore(root, source, language=language)
first = store.open()
revised = front + copy["scene"] + "\n\n---\n\n" + copy["opening"] + "\n\n" + copy["edit"] + tail
store.save(store.document, first["revision"], "a" * 32, revised)
handler = make_handler(root, research_dir=root, source_input=source, language=language)
handler.refresh()
with LoopbackServer(handler) as server:
    print(json.dumps({"url": server.base, "source": str(source)}), flush=True)
    threading.Event().wait()
`;

async function openTrace(page, name) {
  const trace = page.locator('#trace-' + name);
  if (!await trace.isVisible()) {
    const section = await trace.evaluate(el => el.closest('section').id);
    await openAnalysisSection(page, section);
  }
  if (!await trace.evaluate(el => el.open)) await trace.locator(':scope > summary').click();
  return trace;
}

async function saveDecision(card, status) {
  const box = card.locator('.lt-choice');
  await box.locator('summary').click();
  await box.locator('select').last().selectOption(status);
  const saved = card.page().waitForResponse(response =>
    response.request().method() === 'POST' && response.url().endsWith('/api/analysis-review') &&
    response.request().postDataJSON().literary_traces === 'save');
  await box.getByRole('button').first().click();
  assert.equal((await saved).ok(), true);
  await box.locator('span[role=status]').filter({hasText: /Saved|Gespeichert/}).waitFor();
  await box.locator('summary').click();
}

async function still(element, target, last) {
  if (!target) return;
  const page = element.page();
  await page.mouse.move(0, 0);
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  assert.equal(await element.evaluate(el => el.scrollWidth <= el.clientWidth + 1), true,
    'Keep the complete comparison inside the capture');
  if (!last) return element.screenshot({path: target, animations: 'disabled'});
  const bounds = await element.boundingBox();
  const end = await last.boundingBox();
  const height = Math.ceil(end.y + end.height - bounds.y + 12);
  assert.ok(bounds.y >= 0 && height <= bounds.height, 'The full excerpt fits in the capture');
  return page.screenshot({path: target, animations: 'disabled',
    clip: {x: bounds.x, y: bounds.y, width: bounds.width, height}});
}

async function capture(browser, directory, language, targets) {
  const copy = examples[language];
  assert.ok(copy, `Unsupported literary capture locale: ${language}`);
  const project = fs.mkdtempSync(path.join(directory, 'literary-'));
  const server = await startPythonServer(['-u', '-c', boot, project, language, JSON.stringify(copy)]);
  const page = await browser.newPage({viewport: {width: 1200, height: 980}, locale: language,
    deviceScaleFactor: 2, reducedMotion: 'reduce', colorScheme: 'light'});
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  async function enterAnalysis() {
    if (await page.locator('#tab-view-analysis').isVisible()) await page.locator('#tab-view-analysis').click();
  }
  try {
    await page.goto(server.fixture.url);
    await enterAnalysis();

    const revisions = await openTrace(page, 'revisions');
    const scope = revisions.locator('.lt-revision select').nth(1);
    await scope.locator('option').filter({hasText: '1 → 2'}).waitFor({state: 'attached'});
    await scope.selectOption({label: await scope.locator('option').filter({hasText: '1 → 2'}).first().textContent()});
    await still(revisions.locator('.lt-revision'), targets.revisions);

    const patterns = await openTrace(page, 'patterns');
    await patterns.locator('input').fill(copy.pattern);
    await patterns.locator('.lt-pair article mark').last().waitFor();
    assert.equal(await patterns.locator('.lt-pair article mark').count(), 2);
    await still(patterns, targets.patterns);

    const ending = await openTrace(page, 'ending');
    await ending.locator('input').fill(copy.motif);
    await ending.locator('.lt-pair mark:visible').last().waitFor();
    assert.equal(await ending.locator('.lt-pair article:visible').last().getAttribute('data-chapter'), '3');
    await still(ending, targets.ending);

    const motifs = await openTrace(page, 'motifs');
    const dossier = motifs.locator('[data-workspace-dossier]');
    await dossier.waitFor();
    const cards = motifs.locator('.lt-pair article:visible');
    assert.equal(await cards.count(), 2);
    await saveDecision(cards.first(), 'keep');
    await saveDecision(cards.last(), 'reviewed');
    if (targets.motifs) {
      await motifs.locator('input').fill(copy.alias);
      await dossier.waitFor();
      assert.equal(await motifs.locator('select option:checked').first().textContent(), `${copy.motif} × 4`);
      await still(motifs, targets.motifs);
    }
    if (targets.dossier) {
      const box = cards.last().locator('.lt-choice');
      await box.locator('summary').click();
      const transfer = box.getByRole('button', {name: copy.transfer});
      await transfer.click();
      await box.locator('option').filter({hasText: copy.dossier}).waitFor({state: 'attached'});
      await transfer.click();
      const draft = page.locator('#research-revision-field-body');
      await page.locator('#research-revision-stage-edit').click();
      await draft.waitFor();
      const body = await draft.inputValue();
      assert.match(body, /Lixity\/2/);
      await draft.fill(body.replace(copy.body, copy.body + '\n\n' + copy.observation));
      await page.locator('#research-revision-save').click();
      await draft.waitFor({state: 'hidden'});

      const source = server.fixture.source;
      const prior = fs.readFileSync(source, 'utf8');
      const revised = prior.replace(copy.opening + '\n\n' + copy.edit, copy.edit + '\n\n' + copy.opening);
      assert.notEqual(revised, prior);
      fs.writeFileSync(source, revised);
      await page.reload();
      await enterAnalysis();
      await openTrace(page, 'motifs');
      await dossier.click();
      const reader = page.locator('#workspace-reader-body');
      const observation = reader.getByText(copy.observation, {exact: true});
      await observation.waitFor();
      const evidence = reader.getByRole('button', {name: copy.current});
      await evidence.waitFor();
      assert.equal(await evidence.isEnabled(), true);
      await page.locator('#workspace-reader-picker').evaluate(details => { details.open = false; });
      await reader.locator('details[open] > summary').filter({hasText: /^(Sections|Abschnitte)$/})
        .evaluateAll(items => items.forEach(item => { item.parentElement.open = false; }));
      const panel = page.locator('#workspace-context-panel');
      await page.setViewportSize({width: 1200, height: 1280});
      const divider = page.locator('#workspace-reader-divider');
      await divider.press('ArrowLeft');
      await divider.press('ArrowLeft');
      await panel.evaluate(el => { el.scrollTop = 0; });
      await still(panel, targets.dossier, observation);
      await evidence.click();
      await page.locator('mark.motif-hit-current').first().waitFor();
    }

    if (targets.decisions) {
      // Reopen after a wording change so the saved queue shows both outcomes.
      const source = server.fixture.source;
      const prior = fs.readFileSync(source, 'utf8');
      const changed = prior.replace(copy.opening, copy.opening + ' ' + copy.edit);
      assert.notEqual(changed, prior);
      fs.writeFileSync(source, changed);
      await page.reload();
      await enterAnalysis();
      const queue = await openTrace(page, 'queue');
      await queue.locator('article[data-review-state=changed]').waitFor();
      assert.equal(await queue.locator('article').count(), 2);
      await still(queue, targets.decisions);
    }
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
    await server.close();
  }
}

async function main() {
  const manifest = process.argv[2];
  const jobs = JSON.parse(fs.readFileSync(manifest, 'utf8'));
  const browser = await launchChromium();
  try {
    for (const [language, targets] of Object.entries(jobs)) {
      await capture(browser, path.dirname(manifest), language, targets);
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
