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
source.write_text("## Ankunft\n\nDer Hafen riecht nach Salz. Ich sehe das Boot.\n\n---\n\n„Ich sehe das Licht.“\n\n## Abschied\n\nDer Hafen riecht nach Schnee. Ich sehe das Boot.\n")
store = ManuscriptStore(root, source, language="de")
state = store.open()
store.save(store.document, state["revision"], "a"*32, source.read_text() + "\nNoch ein Satz.\n")
handler = make_handler(root, research_dir=root, source_input=source, language="de")
handler.refresh()
with LoopbackServer(handler) as server:
    print(json.dumps({"url": server.base}), flush=True)
    threading.Event().wait()
`, dir);
  const browser = await launchChromium();
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(12000);
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    await p.goto(server.fixture.url);
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const modal = p.locator("#literary-traces");
    if (!await p.locator("#reader-trend summary").isVisible()) await p.click("#manuscript-analysis-toggle");
    async function openTraces() {
      await p.locator("#reader-trend summary").click();
      await p.locator("#reader-trend .lt-open").click();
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
    await p.keyboard.press("Escape");
    assert(!await modal.isVisible());
    const late = p.waitForResponse(r => r.url().endsWith("/api/analysis-review") && r.request().postDataJSON()?.literary_traces);
    release();
    await late;
    await p.unroute(route);
    await p.route(route, req => req.fulfill({status:409,json:{ok:false}}));
    await openTraces();
    await modal.getByText(/Analyse nicht verfügbar/).waitFor();
    assert.equal(await modal.locator(".lt-chart").count(),0);
    await p.keyboard.press("Escape");
    await p.unroute(route);
    await openTraces();
    await modal.locator(".lt-chart").waitFor();
    assert.equal(await modal.locator(".lt-chart button").count(),2);
    await modal.locator("select").first().selectOption("scenes");
    assert.equal(await modal.locator(".lt-chart button").count(),3);
    await modal.locator(".lt-chart button").last().click();
    assert.match(await modal.locator(".lt-detail").innerText(),/Schnee/);
    for (const width of [1440,320]) {
      await p.setViewportSize({width,height:820});
      for (const name of ["Fassungen","Rhythmus","Satzmuster","Sprachmarker","Motive","Schlussbezüge"]) {
        await modal.getByRole("button",{name,exact:true}).click();
        if (name === "Fassungen") {
          await modal.locator(".lt-metric").first().waitFor();
          assert.match(await modal.innerText(),/\+3/);
        } else if (name !== "Rhythmus") {
          await modal.locator("mark").first().waitFor();
          if (name === "Sprachmarker") await modal.locator("article select").first().selectOption("voice");
          if (name === "Schlussbezüge") {
            await modal.locator("input").fill("Hafen");
            assert.match(await modal.locator("mark").first().innerText(),/Hafen/);
            await modal.locator("input").fill("Salz | Schnee");
            await modal.locator("mark").first().waitFor();
            assert.deepEqual(await modal.locator("mark").allTextContents(), ["Salz","Schnee"]);
            assert.equal(await modal.locator(".lt-rail path").count(),1);
          }
        }
        assert(await modal.evaluate(e=>e.scrollWidth<=e.clientWidth),name);
        await modal.screenshot({path:path.join(dir,width+"-"+name+".png")});
      }
    }
    await modal.locator("article button").last().click();
    assert(!await modal.isVisible());
    await p.setViewportSize({width:1440,height:900});
    await p.locator("#reader-trend summary").click();
    await p.locator("#reader-trend .lt-open").click();
    await modal.getByRole("button",{name:"Motive",exact:true}).click();
    await modal.locator("[data-workspace-dossier]").click();
    await p.locator("#workspace-reader-body").getByText("Die rote Kajüte.",{exact:false}).first().waitFor();
    assert(!await modal.isVisible());
    assert.deepEqual(errors,[]);
    console.log("Literary traces passed",dir);
  } finally {await browser.close(); await server.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
