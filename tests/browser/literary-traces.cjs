// Compare real snapshots and navigate paired literary evidence.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {launchChromium} = require("../../scripts/browser_tools.cjs");
const {startNativeServer} = require("./support/native-server.cjs");

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "lixity-traces-"));
  const server = await startNativeServer(String.raw`
import json, sys, threading
from pathlib import Path
from tests.support import make_handler, LoopbackServer
from lixity.research import api
root = Path(sys.argv[1])
api.init(root, title="Am Hafen")
api.create_dossier(root, title="Andere Notizen", body="Ohne Bezug.")
linked = api.create_dossier(root, title="Der Kutter", body="Die rote Kajüte.")["dossier_id"]
(root / "lixity.toml").write_text('language="de"\nmanuscript="book.md"\n')
with (root / "lixity.toml").open("a") as out:
    out.write('[terms.Boot]\ndossier_id="' + linked + '"\n')
from lixity.manuscript_editing import ManuscriptStore
source = root / "book.md"
source.write_text("## Ankunft\n\nDer Hafen riecht nach Salz. Ich sehe das Boot.\n\n---\n\n„Ich sehe das Licht.“\n\n" + "".join(f"## Etappe {i}\n\nStation {i}.\n\n" for i in range(24)) + "## Abschied\n\n😀 " + "Der Wind weht. " * 120 + "Der Hafen riecht nach Schnee. Ich sehe das Boot.\n")
if ${process.env.LIXITY_TRACE_LONG === "1" ? "True" : "False"}:
    extra = "\n\n".join(f"Wind am Kai {i}. " + "Möwen kreisen über den stillen Steinen am Ufer. " * 12 for i in range(24))
    source.write_text(source.read_text().replace("Station ", extra + "\n\nStation "))
store = ManuscriptStore(root, source, language="de")
state = store.open()
store.save(store.document, state["revision"], "a"*32, source.read_text().replace("Ich sehe das Licht.", "Ich sehe. Das Licht.") + "\nNoch ein Satz.\n")
handler = make_handler(root, research_dir=root, source_input=source, language="de")
handler.refresh()
with LoopbackServer(handler) as server:
    print(json.dumps({"url": server.base}), flush=True)
    threading.Event().wait()
`, dir);
  const browser = await launchChromium();
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(process.env.LIXITY_TRACE_LONG === "1" ? 90000 : 12000);
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    await p.goto(server.fixture.url);
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    assert.equal(await p.locator("#literary-traces").count(),0);
    const rhythm = p.locator("#trace-rhythm");
    async function openTraces(key = "rhythm") {
      const area = p.locator("#trace-"+key);
      if (!await area.isVisible()) {
        if (await p.locator("#workbench-overview-open").isVisible()) await p.click("#workbench-overview-open");
        const id = await area.evaluate(e=>e.closest("section").id);
        await p.click('[data-analysis-workflow="'+(id === "matrix" ? "compare" : "explore")+'"]');
        await p.click('[data-analysis-section-target="'+id+'"]');
      }
      if (!await area.evaluate(e=>e.open)) await area.locator(":scope > summary").click();
      return area;
    }
    const route = "**/api/analysis-review";
    let release, started;
    const pending = new Promise(resolve => {release = resolve;});
    const waiting = new Promise(resolve => {started = resolve;});
    await p.route(route, async req => {
      if (!req.request().postDataJSON().literary_traces) return req.continue();
      started();
      await pending;
      await req.continue();
    });
    await openTraces();
    await waiting;
    await rhythm.locator("summary").click();
    assert(!await rhythm.evaluate(e=>e.open));
    const late = p.waitForResponse(r => r.url().endsWith("/api/analysis-review") && r.request().postDataJSON()?.literary_traces);
    release();
    await late;
    await p.unroute(route);
    await p.route(route, req => req.fulfill({status:409,json:{ok:false}}));
    await openTraces();
    await rhythm.getByText(/Analyse nicht verfügbar/).waitFor();
    assert.equal(await rhythm.locator(".lt-chart").count(),0);
    await rhythm.locator("summary").click();
    await p.unroute(route);
    await openTraces();
    await rhythm.locator(".lt-chart").waitFor();
    assert.equal(await rhythm.locator(".lt-chart button").count(),26);
    await rhythm.locator("select").first().selectOption("scenes");
    assert.equal(await rhythm.locator(".lt-chart button").count(),27);
    await rhythm.locator(".lt-chart button").last().click();
    assert.match(await rhythm.locator(".lt-detail").innerText(),/Wind/);
    assert.equal(await rhythm.locator(".lt-detail button").count(),2);
    await rhythm.locator(".lt-detail button").last().click();
    await p.locator("mark.motif-hit-current").first().waitFor();
    assert.match(await p.locator("mark.motif-hit-current").allTextContents().then(x=>x.join("")),/Noch ein Satz/);
    await p.locator("#motif-selection-bar button").last().click();
    await rhythm.waitFor();
    for (const width of [1440,320]) {
      await p.setViewportSize({width,height:820});
      await p.evaluate(w=>document.documentElement.dataset.theme = w === 1440 ? "dark" : "light",width);
      for (const name of ["revisions","rhythm","patterns","markers","motifs","ending"]) {
        const area = await openTraces(name);
        assert(await area.locator(":scope > summary").getAttribute("data-help"));
        if (name === "revisions") {
          await area.locator(".lt-metric").first().waitFor();
          assert.match(await area.innerText(),/\+3/);
          const changes = area.locator(".lt-revision");
          const chapter = changes.locator("select").first();
          await chapter.selectOption("0");
          await changes.locator("select").nth(1).selectOption("1");
          assert.match(await changes.innerText(), /1 → 2/);
          await chapter.selectOption("1");
          assert.match(await changes.innerText(), /Noch ein Satz/);
          assert.match(await changes.innerText(), /> −0,01/);
          assert.match(await changes.locator("select").last().inputValue(), /^0$/);
          await changes.locator("button").click();
          await p.locator("mark.motif-hit-current").first().waitFor();
          assert.match((await p.locator("mark.motif-hit-current").allTextContents()).join(""), /Noch ein Satz/);
          await p.locator("#motif-selection-bar button").last().click();
          await changes.waitFor();
        } else if (name === "rhythm") {
          const rows = await area.locator(".lt-chart button").evaluateAll(items =>
            new Set(items.map(item=>item.offsetTop)).size);
          if (width === 1440) assert.equal(rows,1);
          else assert(rows > 1);
        } else {
          await area.locator("mark").first().waitFor();
          if (name === "markers") {
            const box = area.locator(".lt-choice").first();
            await box.locator("summary").click();
            const role = box.locator("select").first();
            assert.equal(await area.locator(".lt-context").isVisible(),width === 320);
            await role.selectOption("voice");
            await box.locator("select").nth(1).selectOption("keep");
            const save = box.getByText("Entscheidung speichern");
            if (width === 1440) {
              await p.route(route,req=>req.fulfill({status:409,json:{ok:false}}),{times:1});
              await save.click();
              await box.getByText(/Analyse nicht verfügbar/).waitFor();
              assert.equal(await box.locator("summary").innerText(),"Offen");
              assert.equal(await save.isEnabled(),true);
            }
            await save.click();
            await box.getByText("Gespeichert",{exact:true}).waitFor();
            const steps = area.locator(".lt-steps button");
            await steps.last().click();
            await steps.first().click();
            assert.equal(await role.inputValue(),"voice");
          }
          if (name === "ending") {
            await area.locator("input").fill("Salz | Station | Schnee");
            await area.locator(".lt-more").waitFor();
            assert.equal(await area.locator("article:visible").count(),2);
            const intermediate = area.locator(".lt-more article").first();
            await area.locator(".lt-links button").nth(1).click();
            assert(await intermediate.evaluate(e=>e===document.activeElement));
            await intermediate.locator(":scope > button").click();
            await p.locator("mark.motif-hit-current").first().waitFor();
            await p.locator("#motif-selection-bar button").last().click();
            await intermediate.waitFor();
            assert.equal(await area.locator("input").inputValue(),"Salz | Station | Schnee");
            const earlier = area.getByRole("combobox",{name:"Früher",exact:true});
            await earlier.selectOption("1");
            assert.equal(await area.locator("article mark").first().innerText(),"Station");
            assert.equal(await area.locator("article mark").nth(1).innerText(),"Schnee");
            await area.locator("input").fill("Hafen");
            assert.match(await area.locator("mark").first().innerText(),/Hafen/);
            await area.locator("input").fill("Salz | Schnee");
            await area.locator("mark").first().waitFor();
            assert.deepEqual(await area.locator("mark").allTextContents(), ["Salz","Schnee"]);
            assert.equal(await area.locator(".lt-rail path").count(),1);
            await area.locator(".lt-links button").last().click();
            assert(await area.locator("article").last().evaluate(e=>e===document.activeElement));
            assert.match(await area.locator("article button").last().getAttribute("data-help"),/Kapitel 26/);
          }
        }
        assert(await area.evaluate(e=>e.scrollWidth<=e.clientWidth),name);
        await area.screenshot({path:path.join(dir,width+"-"+name+".png")});
      }
    }
    await p.locator("#trace-ending article button").last().click();
    const mark = p.locator("mark.motif-hit-current").first();
    await mark.waitFor();
    assert.equal(await mark.innerText(),"Schnee");
    await p.locator("mark.motif-hit-current.flash").first().waitFor();
    assert(await mark.evaluate(e=>e.getBoundingClientRect().top >= readingViewportTop() &&
      e.getBoundingClientRect().bottom <= innerHeight));
    await p.setViewportSize({width:1440,height:900});
    await p.locator("#motif-selection-bar button").last().click();
    await p.locator("#trace-ending article button").last().waitFor();
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const reviewed = (await openTraces("markers")).locator(".lt-choice").first();
    await reviewed.locator("summary").filter({hasText:"Bewusst beibehalten · Erzählstimme"}).waitFor();
    const motifs = await openTraces("motifs");
    const choice = motifs.locator(".lt-choice").first();
    await choice.locator("summary").click();
    await choice.getByRole("button",{name:"Ins Dossier übernehmen"}).click();
    await choice.locator("select").last().locator("option").filter({hasText:"Der Kutter"}).waitFor({state:"attached"});
    await choice.getByRole("button",{name:"Ins Dossier übernehmen"}).click();
    const draft = p.locator("#research-revision-field-body");
    await p.locator("#research-revision-stage-edit").click();
    await draft.waitFor();
    assert.match(await draft.inputValue(), /Die rote Kajüte\.[\s\S]*Lixity\/2 · urn:uuid:[a-f0-9-]{36} · (?:[a-f0-9]{64} · ){3}L\d+ · ¶ 1/);
    await draft.fill(await draft.inputValue()+"\n\nMein Eindruck.\n\nLixity · "+"0".repeat(64)+" · ¶ 2 · 2–3");
    await p.locator("#research-revision-save").click();
    await draft.waitFor({state:"hidden"});
    await motifs.locator("[data-workspace-dossier]").click();
    await p.locator("#workspace-reader-body").getByText("Die rote Kajüte.",{exact:false}).first().waitFor();
    const reader = p.locator("#workspace-reader-body");
    await reader.getByText("Mein Eindruck.",{exact:false}).first().waitFor();
    assert(await reader.getByRole("button",{name:/¶ 2 · Erneut prüfen/}).isDisabled());
    await reader.getByRole("button",{name:/¶ 1$/}).click();
    await mark.waitFor();
    assert.equal(await mark.innerText(),"Boot");
    await p.locator("#motif-selection-bar button").last().click();
    // Keep source bytes and offsets unchanged while selecting a different edition.
    await p.evaluate(() => {document.body.dataset.literarySource = "f".repeat(64);});
    await (await openTraces("motifs")).locator("[data-workspace-dossier]").click();
    const wrongEdition = reader.getByRole("button",{name:/¶ 1 · Erneut prüfen/});
    await wrongEdition.waitFor();
    assert(await wrongEdition.isDisabled());
    const file = path.join(dir,"book.md");
    const manuscript = fs.readFileSync(file,"utf8");
    async function checkRevision(text, expected) {
      fs.writeFileSync(file,text);
      await p.reload();
      if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
      const area = await openTraces("markers");
      await area.locator(".lt-choice > summary").filter({hasText:expected}).first().waitFor();
    }
    await checkRevision(manuscript.replace("## Ankunft","## Ankunft\n\nRegen."),"Bewusst beibehalten");
    await checkRevision(manuscript.replace("nach Salz","nach Holz"),"Erneut prüfen");
    assert.deepEqual(errors,[]);
    console.log("Literary traces passed",dir);
  } finally {await browser.close(); await server.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
