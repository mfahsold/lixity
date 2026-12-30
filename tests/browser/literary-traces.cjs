// Compare real snapshots and navigate paired literary evidence.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {launchChromium} = require("../../scripts/browser_tools.cjs");
const {startNativeServer} = require("./support/native-server.cjs");
const {verifyVoiceReview} = require("./support/voice-review.cjs");

async function verifyRangeLayout(p, view, dir, name) {
  const original = p.viewportSize();
  for (const width of [2560,1350,768,320]) {
    await p.setViewportSize({width,height:820});
    assert(await view.evaluate(node=>node.scrollWidth <= node.clientWidth+1));
    assert.deepEqual(await view.locator("label, select, button, .lt-metric, .ctl-note").evaluateAll(nodes =>
      nodes.filter(node=>node.scrollWidth > node.clientWidth+1).map(node=>node.outerHTML.slice(0,120))), []);
    if (width === 1350 || width === 320) {
      const height = await view.evaluate(node=>node.scrollHeight + 420);
      await p.setViewportSize({width,height});
      await view.evaluate(node=>node.scrollIntoView({block:"center",behavior:"instant"}));
      await view.screenshot({path:path.join(dir,width+"-rhythm-"+name+".png")});
    }
  }
  await p.setViewportSize(original);
}

async function verifyRangeFilters(p, rhythm, view, pickers, dir) {
  const metric = rhythm.locator("select").nth(1);
  const context = view.getByRole("combobox",{name:"Erkannte Zitate",exact:true});
  const pov = view.getByRole("combobox",{name:"Deklarierte Perspektive",exact:true});
  const register = view.getByRole("combobox",{name:"Kapitelregister",exact:true});
  const excerpts = view.locator("article blockquote");
  const values = view.locator(".lt-metric strong");
  const requests = [];
  const observe = request => {
    if (new URL(request.url()).pathname.endsWith("/analysis-review")) requests.push(request.method());
  };
  p.on("request",observe);
  assert.equal(await context.count(), 1);
  await pickers.nth(3).selectOption("23");
  await pov.selectOption("named:Lea");
  await register.selectOption("named:Erinnerung");
  await context.selectOption("in_quotation");
  assert.deepEqual(await excerpts.allTextContents(), ["„Ich sehe.", "Das Licht.“", "„Der Lotse winkt, weil die Sonne sinkt.“"]);
  assert.equal(await values.first().innerText(),"2 → 7");
  await verifyRangeLayout(p, view, dir, "filters");
  await metric.selectOption("explanation");
  assert.match(await view.innerText(),/0 \/ 2 Sätze/);
  assert.match(await view.innerText(),/1 \/ 1 Satz/);
  assert.equal(await excerpts.locator("mark").innerText(),"weil");
  const witness = view.locator("article button");
  await witness.click();
  const hit = p.locator("mark.motif-hit-current");
  await hit.first().waitFor();
  assert.equal((await hit.allTextContents()).join(""),"„Der Lotse winkt, weil die Sonne sinkt.“");
  await p.locator("#motif-selection-bar button").last().click();
  await witness.and(p.locator(":focus")).waitFor();
  assert.equal(await context.inputValue(),"in_quotation");
  assert.equal(await pov.inputValue(),"named:Lea");
  assert.equal(await register.inputValue(),"named:Erinnerung");
  await metric.selectOption("asl");
  // The only mixed sentence and the unresolved opening occur on the right.
  for (const [filter, expected] of [["overlaps_quotation","Lea sagt „komm“."], ["unresolved","„Morgen."]]) {
    await context.selectOption(filter);
    assert.equal(await values.count(),0);
    assert.deepEqual(await excerpts.allTextContents(),[expected]);
    assert.doesNotMatch(await view.innerText(),/NaN|Infinity|undefined/);
  }
  await context.selectOption("outside_quotation");
  if (process.env.LIXITY_TRACE_LONG !== "1") {
    assert.equal(await values.first().innerText(),"4,5 → 2");
    assert.deepEqual(await excerpts.allTextContents(), [
      "Der Hafen riecht nach Salz.", "Ich sehe das Boot.", "Station 21.", "Noch einmal."
    ]);
  }
  await register.selectOption("all");
  assert.match(await view.innerText(),/Referenz · 1, 3/);
  assert.match(await view.innerText(),/Vergleich · 7, 23/);
  if (process.env.LIXITY_TRACE_LONG !== "1") {
    assert.match(await view.innerText(), /Wörter 11 · Sätze 3/);
    assert.match(await view.innerText(), /Wörter 6 · Sätze 3/);
  }
  await pov.selectOption("includes:Lea");
  assert.match(await view.innerText(),/Referenz · 1–3/);
  assert.match(await view.innerText(),/Vergleich · 7–8, 23/);
  await pov.selectOption("includes:Tom");
  assert.match(await view.innerText(),/Referenz · 2/);
  assert.match(await view.innerText(),/Vergleich · 8/);
  await pov.selectOption("mixed");
  if (process.env.LIXITY_TRACE_LONG !== "1") {
    assert.deepEqual(await excerpts.allTextContents(), ["Station 0.", "Station 6."]);
  }
  await register.selectOption("named:Erinnerung");
  assert.equal(await values.count(),0);
  assert.equal(await excerpts.count(),0);
  assert.match(await view.innerText(),/Keine passenden Sätze/);
  await pov.selectOption("all");
  await register.selectOption("all");
  await context.selectOption("all");
  await pickers.nth(3).selectOption("20");
  p.off("request",observe);
  assert.deepEqual(requests, [], "Range and context changes must use the loaded report");
}

async function verifyRhythmRanges(p, rhythm, dir) {
  const original = p.viewportSize();
  await rhythm.locator("select").first().selectOption("ranges");
  const view = rhythm.locator(".lt-ranges");
  const pickers = view.locator("[role=group] select");
  await pickers.nth(3).selectOption("20");
  assert.deepEqual(await pickers.evaluateAll(items=>items.map(e=>e.value)), ["1","5","6","20"]);
  if (process.env.LIXITY_TRACE_LONG !== "1") {
    // Pooled counts are 21 / 8 and 47 / 19. A mean of chapter means would give different results.
    assert.equal(await view.locator(".lt-metric strong").first().textContent(), "2,63 → 2,47");
    assert.match(await view.innerText(), /Wörter 21 · Sätze 8/);
  }
  await pickers.nth(1).selectOption("6");
  assert.match(await view.innerText(), /ohne Überschneidung/);
  assert.equal(await view.locator("article").count(), 0);
  await pickers.nth(1).selectOption("5");
  assert.equal(await view.locator("article").count(), 6);
  await verifyRangeFilters(p, rhythm, view, pickers, dir);
  await rhythm.locator("select").nth(1).selectOption("short");
  assert.equal(await pickers.nth(3).inputValue(), "20");
  assert.equal(await view.locator("article").count(), 6);
  await verifyRangeLayout(p, view, dir, "ranges");
  const witness = view.locator("article").first();
  const sentence = await witness.locator("blockquote").textContent();
  await witness.locator("button").click();
  await p.locator("mark.motif-hit-current").first().waitFor();
  assert.equal((await p.locator("mark.motif-hit-current").allTextContents()).join(""), sentence);
  await p.locator("#motif-selection-bar button").last().click();
  assert(await witness.locator("button").evaluate(button=>button === document.activeElement));
  await pickers.nth(3).selectOption("22");
  const metric = rhythm.locator("select").nth(1);
  for (const [key, cue, context] of [
    ["unmarked","sagte",/Redebegleitsatz/],
    ["fragment","Ohne",/gebeugte Verbform/],
    ["correction","Besser gesagt",/Selbstkorrektur/],
    ["explanation","weil",/mehrdeutigen Ausdrücken/]
  ]) {
    await metric.selectOption(key);
    assert.match(await view.innerText(),context);
    assert.match(await view.locator(".lt-metric").innerText(),/Fehlzuordnungen/);
    const disclosure = view.locator("details");
    const summary = disclosure.locator("summary");
    const forms = disclosure.locator("p");
    assert.equal(await forms.isVisible(),false);
    await summary.press("Enter");
    await forms.waitFor();
    const expressions = (await forms.innerText()).split(" · ");
    assert(expressions.includes(cue.toLowerCase()));
    assert.equal(await summary.innerText(),"Geprüfte Ausdrücke (" + expressions.length + ")");
    const example = view.locator("article").filter({hasText:cue}).last();
    for (const width of [2560,1350,768,320]) {
      await p.setViewportSize({width,height:820});
      assert(await view.evaluate(node=>node.scrollWidth <= node.clientWidth+1));
      assert.deepEqual(await view.locator("summary, .ctl-note").evaluateAll(nodes =>
        nodes.filter(node=>node.scrollWidth > node.clientWidth).map(node=>node.textContent)),[]);
      if (key === "fragment" && (width === 1350 || width === 320)) {
        await disclosure.screenshot({path:path.join(dir,width+"-rhythm-forms.png")});
      }
      if (key === "correction" && (width === 1350 || width === 320)) {
        await example.screenshot({path:path.join(dir,width+"-rhythm-correction.png")});
      }
    }
    await summary.click();
    assert.equal(await forms.isVisible(),false);
    assert.equal(await example.locator("mark").textContent(),key === "unmarked" ? "sagte sie" : cue);
    if (key === "correction") {
      assert.equal(await example.locator(".lt-previous-sentence").textContent(), "Ohne Licht.");
    }
    if (process.env.LIXITY_TRACE_LONG !== "1") assert.match(await view.innerText(),/1 \/ 24 Sätze/);
    const sentence = await example.locator("blockquote").textContent();
    await example.locator("button").click();
    await p.locator("mark.motif-hit-current").first().waitFor();
    assert.equal((await p.locator("mark.motif-hit-current").allTextContents()).join(""), sentence);
    await p.locator("#motif-selection-bar button").last().click();
    await p.setViewportSize(original);
  }
  await rhythm.locator("select").first().selectOption("chapters");
  assert.equal(await metric.inputValue(),"asl");
  assert.equal(await metric.locator("option").count(),2);
}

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
    out.write('[characters.Lea]\npov_in_chapters=[1,2,3,7,8,23]\n'
              '[characters.Tom]\npov_in_chapters=[2,8]\n'
              '[register_profiles.Erinnerung]\n[chapter_registers]\n"1"="Erinnerung"\n"23"="Erinnerung"\n')
    out.write('[terms.Boot]\ndossier_id="' + linked + '"\naliases=["Kutter"]\n')
    out.write('[terms.Truhe]\ndossier_id="' + linked + '"\naliases=["Kiste","Nussschale"]\n'
              '[terms.Kasten]\naliases=["Kiste","Nussschale"]\n'
              "[motif_regexes]\nBoot = '\\bBoot\\b'\n")
from lixity.manuscript_editing import ManuscriptStore
source = root / "book.md"
stages = "".join(f"## Etappe {i}\n\nStation {i}.\n\n" for i in range(24))
stages = stages.replace("Station 20.", "Station 20. Ohne Licht. Besser gesagt, im Dunkeln. Ich blieb, sagte sie, weil es regnete.")
stages = stages.replace("Station 21.", "Station 21. „Der Lotse winkt, weil die Sonne sinkt.“ Lea sagt „komm“. Noch einmal. „Morgen.")
stages = stages.replace("Station 23.\n\n", "Station 23.\n\nDamals.\n\nDie Boje glänzt.\n\n")
stages = stages.replace("Station 11.\n\n", "Station 11.\n\nDer Kutter legt an.\n\nEin Ruderboot treibt vorbei.\n\n"
                        "Die Truhe steht neben dem Kasten. Die Kiste kippt.\n\n")
source.write_text("## Ankunft\n\nDer Hafen riecht nach Salz. Ich sehe das Boot.\n\n---\n\n„Ich sehe das Licht.“\n\n" + stages + "## Abschied\n\n😀 " + "Der Wind weht. " * 120 + "Der Hafen riecht nach Schnee. Ich sehe das Boot.\n")
if ${process.env.LIXITY_TRACE_LONG === "1" ? "True" : "False"}:
    extra = "\n\n".join(f"Wind am Kai {i}. " + "Möwen kreisen über den stillen Steinen am Ufer. " * 12 for i in range(24))
    source.write_text(source.read_text().replace("Station ", extra + "\n\nStation "))
store = ManuscriptStore(root, source, language="de")
state = store.open()
updated = source.read_text().replace("Ich sehe das Licht.", "Ich sehe. Das Licht.")
updated = updated.replace("Station 23.\n\nDamals.", "Station 23.\n\n---\n\nHeute.")
store.save(store.document, state["revision"], "a"*32, updated + "\nNoch ein Satz.\n")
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
        const workflow = id === "matrix" ? "compare" : id === "flags" ? "review" : "explore";
        await p.click('[data-analysis-workflow="'+workflow+'"]');
        await p.click('[data-analysis-section-target="'+id+'"]');
      }
      if (!await area.evaluate(e=>e.open)) await area.locator(":scope > summary").click();
      return area;
    }
    await p.setViewportSize({width:1350,height:930});
    assert.equal(await p.locator("#manuscript-analysis-toggle").getAttribute("aria-pressed"),"false");
    const savedVersions = await openTraces("revisions");
    const savedChanges = savedVersions.locator(".lt-revision");
    const savedChapter = savedChanges.locator("select").first();
    await savedChapter.selectOption({label:await savedChapter.locator("option").filter({hasText:"Etappe 23"}).textContent()});
    const savedScope = savedChanges.getByRole("combobox",{name:"Vergleichsebene"});
    const splitLabel = "Mögliche Szenenzuordnung · 1 → 1 + 2";
    await savedScope.selectOption({label:splitLabel});
    const savedWitness = savedChanges.getByRole("button",{name:/Im Manuskript ansehen · Mögliche Szenenzuordnung/}).last();
    await savedWitness.click();
    await p.waitForFunction(() => {
      const mark = document.querySelector("mark.motif-hit-current.flash");
      if (mark?.textContent !== "Die Boje glänzt.") return false;
      const bounds = mark.getBoundingClientRect();
      return bounds.height > 0 && bounds.top >= readingViewportTop() && bounds.bottom <= innerHeight;
    },null,{timeout:5500});
    await p.locator("#motif-selection-bar button").last().click();
    assert.equal(await savedScope.locator("option:checked").textContent(),splitLabel);
    assert(await savedWitness.evaluate(button=>button === document.activeElement));
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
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
    await verifyVoiceReview(p, rhythm, dir);
    await verifyRhythmRanges(p, rhythm, dir);
    await rhythm.locator("select").first().selectOption("scenes");
    assert.equal(await rhythm.locator(".lt-chart button").count(),28);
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
          const alignment = changes.getByRole("combobox",{name:"Vergleichsebene"});
          await alignment.selectOption({label:"Mögliche Szenenzuordnung · 1 → 1 + 2"});
          const witnesses = changes.getByRole("button",{name:/Im Manuskript ansehen · Mögliche Szenenzuordnung/});
          assert.equal(await witnesses.count(),2);
          await witnesses.last().click();
          const supportingParagraph = p.locator("mark.motif-hit-current").first();
          await supportingParagraph.filter({hasText:"Die Boje glänzt."}).waitFor();
          assert.equal(await supportingParagraph.textContent(),"Die Boje glänzt.");
          await p.locator("#motif-selection-bar button").last().click();
          await alignment.waitFor();
          assert.equal(await alignment.inputValue(),"1");
          await chapter.selectOption("2");
          assert.match(await changes.innerText(), /Noch ein Satz/);
          assert.match(await changes.innerText(), /> −0,01/);
          assert.match(await changes.locator("select").last().inputValue(), /^0$/);
          await changes.locator("button").click();
          await p.locator("mark.motif-hit-current").first().waitFor();
          assert.match((await p.locator("mark.motif-hit-current").allTextContents()).join(""), /Noch ein Satz/);
          await p.locator("#motif-selection-bar button").last().click();
          await changes.waitFor();
        } else if (name === "rhythm") {
          await area.locator("select").first().selectOption("chapters");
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
              await p.route(route,async req=>{
                const payload = req.request().postDataJSON();
                const competing = await p.request.post(req.request().url(), {
                  headers:{Origin:new URL(server.fixture.url).origin},
                  data:{...payload,choice:{...payload.choice,role:"distance",status:"reviewed"}}
                });
                assert.equal(competing.status(),200);
                await req.continue();
              },{times:1});
              await save.click();
              await box.getByText(/Prüfstand neu geladen/).waitFor();
              assert.match(await box.locator("summary").innerText(),/Geprüft/);
              assert.equal(await role.inputValue(),"voice");
              assert.equal(await box.locator("select").nth(1).inputValue(),"keep");
              assert.equal(await save.isEnabled(),true);
              const steps = area.locator(".lt-steps button");
              let releaseSave, savingStarted;
              const held = new Promise(resolve=>{releaseSave=resolve;});
              const startedSave = new Promise(resolve=>{savingStarted=resolve;});
              await p.route(route,async req=>{savingStarted();await held;await req.continue();},{times:1});
              try {
                await save.click();
                await startedSave;
                await steps.last().click();
                await steps.first().click();
              } finally {releaseSave();}
              await box.locator("summary").filter({hasText:"Bewusst beibehalten · Erzählstimme"}).waitFor();
            } else {
              await save.click();
              await box.getByText("Gespeichert",{exact:true}).waitFor();
            }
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
    const readEnding = p.locator("#trace-ending article button").last();
    const endingParagraph = p.locator(".ptext").filter({hasText:"nach Schnee"});
    const endingPanelId = await endingParagraph.evaluate(el => el.closest("[data-paragraph-sha256]").id);
    const endingPanel = p.locator("#" + endingPanelId);
    const fingerprint = await endingPanel.getAttribute("data-paragraph-sha256");
    try {
      await endingPanel.evaluate(el => {el.dataset.paragraphSha256 = "f".repeat(64);});
      await readEnding.click();
      const unavailable = await p.evaluate(() => uiLabel("evidence_unavailable"));
      assert.equal(await p.locator("#trace-ending > [role=status]").innerText(), unavailable);
      assert.equal(await p.locator("mark.motif-hit-current").count(), 0);
    } finally {
      await endingPanel.evaluate((el, hash) => {el.dataset.paragraphSha256 = hash;}, fingerprint);
    }
    await readEnding.click();
    const mark = p.locator("mark.motif-hit-current").first();
    // The mark exists before the deferred chapter has settled in the viewport.
    const arrivedMark = p.locator("mark.motif-hit-current.flash").first();
    await arrivedMark.waitFor();
    assert.equal(await mark.innerText(),"Schnee");
    assert(await mark.evaluate(e=>e.getBoundingClientRect().top >= readingViewportTop() &&
      e.getBoundingClientRect().bottom <= innerHeight));
    await p.setViewportSize({width:1440,height:900});
    await p.locator("#motif-selection-bar button").last().click();
    await p.locator("#trace-ending article button").last().waitFor();
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const reviewed = (await openTraces("markers")).locator(".lt-choice").first();
    await reviewed.locator("summary").filter({hasText:"Bewusst beibehalten · Erzählstimme"}).waitFor();
    const parallelQueue = await openTraces("queue");
    const parallelForm = parallelQueue.locator("article").filter({hasText:"Der Hafen riecht nach Salz"}).locator(".lt-choice");
    await parallelForm.locator("summary").click();
    const parallelStatus = parallelForm.getByRole("combobox",{name:"Prüfstand"});
    await parallelStatus.selectOption("reviewed");

    await openTraces("markers");
    await reviewed.locator("summary").click();
    const markerRole = reviewed.getByRole("combobox",{name:"Meine Lesart"});
    const saveMarker = reviewed.getByRole("button",{name:"Entscheidung speichern"});
    await markerRole.selectOption("distance");
    await saveMarker.click();
    await reviewed.locator("summary").filter({hasText:"Bewusst beibehalten · Distanzierung"}).waitFor();

    await openTraces("queue");
    assert.equal(await parallelStatus.inputValue(),"reviewed");
    assert.equal(await parallelForm.getByRole("combobox",{name:"Meine Lesart"}).inputValue(),"distance");
    await parallelForm.getByRole("button",{name:"Entscheidung speichern"}).click();
    await parallelForm.locator("summary").filter({hasText:"Geprüft · Distanzierung"}).waitFor();
    const reviewDir = path.join(dir,"trace-reviews");
    const reviewFile = path.join(reviewDir,fs.readdirSync(reviewDir).find(name=>name.endsWith(".json")));
    assert.deepEqual(JSON.parse(fs.readFileSync(reviewFile,"utf8")).items.map(({role,status})=>[role,status]),
      [["distance","reviewed"]]);

    await openTraces("markers");
    await markerRole.selectOption("voice");
    await reviewed.getByRole("combobox",{name:"Prüfstand"}).selectOption("keep");
    await saveMarker.click();
    await reviewed.locator("summary").filter({hasText:"Bewusst beibehalten · Erzählstimme"}).waitFor();
    const motifs = await openTraces("motifs");
    const motifQuery = motifs.getByRole("searchbox");
    const motifPicker = motifs.getByRole("combobox",{name:"Fundstellen",exact:true});
    const dossierLink = motifs.locator("[data-workspace-dossier]");
    await motifQuery.fill(" boot ");
    await motifPicker.waitFor();
    assert.equal(await dossierLink.count(),1,"Searching a configured motif keeps its linked dossier selected");
    assert.equal(await motifPicker.getByRole("option",{name:/ · Projektmotiv$/}).count(),1);
    assert.equal(await motifPicker.locator("option:checked").textContent(),"Boot × 3 · Projektmotiv");
    assert.deepEqual(await motifs.locator("article mark").allTextContents(), ["Boot","Boot","Kutter"]);
    assert.match(await motifs.locator("article p.ctl-note").first().innerText(),/Wörter im Umfeld/);
    await motifPicker.selectOption({label:"boot × 3 · Wortlautsuche"});
    assert.equal(await dossierLink.count(),0);
    assert.deepEqual(await motifs.locator("article mark").allTextContents(), ["Boot","Boot","boot"]);
    const selected = motifPicker.locator("option:checked");
    await motifQuery.fill("Kutter");
    await motifPicker.waitFor();
    assert.equal(await selected.textContent(),"Boot × 3");
    assert.equal(await dossierLink.count(),1);
    assert.match(await motifs.locator("article p.ctl-note").first().innerText(),/Wörter im Umfeld/);
    for (const [form,count] of [["Kiste",1],["Nussschale",0]]) {
      await motifQuery.fill(form);
      await motifPicker.waitFor();
      const literalResult = form + " × " + count;
      assert.equal(await selected.textContent(),literalResult);
      assert.deepEqual(new Set(await motifPicker.locator("option").allTextContents()),
        new Set([literalResult,"Truhe × 2","Kasten × 2"]));
      assert.equal(await dossierLink.count(),0);
    }
    await motifs.getByText(await p.evaluate(() => uiLabel("trace_empty")),{exact:true}).waitFor();
    await motifPicker.selectOption({label:"Truhe × 2"});
    assert.equal(await dossierLink.count(),1);
    await motifQuery.fill("Boot | Kutter");
    await motifPicker.waitFor();
    assert.equal(await selected.textContent(),"Boot | Kutter × 4");
    assert.equal(await dossierLink.count(),0);
    await motifQuery.fill("");
    await dossierLink.waitFor();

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
    const file = path.join(dir,"book.md");
    const manuscript = fs.readFileSync(file,"utf8");
    const dossierHead = path.join(dir,"research","HEAD.json");
    const pinnedArchive = fs.readFileSync(dossierHead);
    const editorUrl = new URL("/api/manuscript-edit",p.url());
    const editorHeaders = {Origin:editorUrl.origin};
    async function saveFixture(text, operation) {
      const current = await (await p.request.get(editorUrl.href,{headers:editorHeaders})).json();
      const result = await p.request.post(editorUrl.href,{headers:editorHeaders,
        data:{document:current.document,revision:current.revision,operation:operation.repeat(32),text}});
      assert.equal(result.status(),200);
    }
    async function openFixtureDossier() {
      const toggle = p.locator("#workspace-reader-toggle");
      if (await toggle.getAttribute("aria-expanded") !== "true") await toggle.click();
      await p.locator("#workspace-reader-dossier").selectOption({label:"Der Kutter"});
      await reader.getByText("Mein Eindruck.",{exact:false}).first().waitFor();
    }
    async function reopenDossier() {
      await p.reload();
      await openFixtureDossier();
    }
    const verifyJump = response => response.url().includes("/api/paragraph-evidence?") &&
      new URL(response.url()).searchParams.has("source_sha256");
    const exactName = /Exakte Fundstelle im aktuellen Manuskript/;
    const appended = manuscript + "\nNachts geht am anderen Ende der Straße das Licht aus.\n";
    await saveFixture(appended,"b");
    await reopenDossier();
    assert(await reader.getByRole("button",{name:/¶ 1 · Erneut prüfen/}).isDisabled());
    const exact = reader.getByRole("button",{name:exactName});
    await exact.waitFor();
    const chapterPicker = p.locator("#reader-chapter");
    await chapterPicker.selectOption("ch-1");
    const atChapter = id => p.waitForFunction(chapter =>
      window.LixityReader?.capture()?.panel.closest(".chapter")?.id === chapter,id);
    await atChapter("ch-1");
    await openFixtureDossier();
    let releaseJump, startJump;
    const heldJump = new Promise(resolve=>{releaseJump = resolve;});
    const startedJump = new Promise(resolve=>{startJump = resolve;});
    const evidenceRoute = url => url.pathname.endsWith("/api/paragraph-evidence") && url.searchParams.has("source_sha256");
    await p.route(evidenceRoute,async route=>{startJump();await heldJump;await route.continue();},{times:1});
    const lateEvidence = p.waitForResponse(verifyJump);
    try {
      await exact.click();
      await startedJump;
      await chapterPicker.selectOption("ch-2");
      await atChapter("ch-2");
    } finally {releaseJump();}
    const lateResponse = await lateEvidence;
    assert.equal(lateResponse.status(),200);
    await lateResponse.finished();
    await p.evaluate(() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    assert.equal(await mark.count(),0);
    await atChapter("ch-2");

    await openFixtureDossier();
    await exact.click();
    await mark.waitFor();
    assert.equal(await mark.innerText(),"Boot");
    await p.locator("#motif-selection-bar button").last().click();
    await reopenDossier();
    await saveFixture(appended + "\nDer Hafen riecht nach Salz. Ich sehe das Boot.\n","c");
    const [staleRead] = await Promise.all([p.waitForResponse(verifyJump),exact.click()]);
    assert.equal(staleRead.status(),409);
    await p.locator("#workspace-reader-status").filter({hasText:await p.evaluate(() => uiLabel("evidence_unavailable"))}).waitFor();
    assert.equal(await mark.count(),0);
    await reopenDossier();
    assert.equal(await reader.getByRole("button",{name:exactName}).count(),0);
    assert.deepEqual(fs.readFileSync(dossierHead),pinnedArchive);
    fs.writeFileSync(file,manuscript);
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");

    // Keep source bytes and offsets unchanged while selecting a different edition.
    await p.evaluate(() => {document.body.dataset.literarySource = "f".repeat(64);});
    await (await openTraces("motifs")).locator("[data-workspace-dossier]").click();
    const wrongEdition = reader.getByRole("button",{name:/¶ 1 · Erneut prüfen/});
    await wrongEdition.waitFor();
    assert(await wrongEdition.isDisabled());
    async function checkRevision(text, expected) {
      fs.writeFileSync(file,text);
      await p.reload();
      if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
      const area = await openTraces("markers");
      if (expected) await area.locator(".lt-choice > summary").filter({hasText:expected}).first().waitFor();
      return area;
    }
    await checkRevision(manuscript.replace("## Ankunft","## Ankunft\n\nRegen."),"Bewusst beibehalten");
    await checkRevision(manuscript.replace("nach Salz","nach Holz"),"Erneut prüfen");
    // Both quotation marks are outside the saved marker's unchanged paragraph.
    const quoted = manuscript.replace("## Ankunft\n\n", "## Ankunft\n\n„Mara dachte nach.\n\n")
      .replace("\n\n---\n\n", "\n\nDann ging sie.“\n\n---\n\n");
    const quotationMarkers = await checkRevision(quoted);
    const markerPicker = quotationMarkers.getByRole("combobox",{name:"Fundstellen",exact:true});
    const quotedRiecht = markerPicker.locator("option").filter({hasText:/^riecht × \d+ · Im Zitat/});
    await markerPicker.selectOption({label:await quotedRiecht.textContent()});
    await quotationMarkers.locator("article").filter({hasText:"Der Hafen riecht nach Salz"})
      .locator(".lt-choice > summary").filter({hasText:"Offen"}).waitFor();
    const shortcut = quotationMarkers.getByRole("button",{name:"Gespeicherte Leseentscheidungen"});
    await shortcut.click();
    const changedQueue = await openTraces("queue");
    const stale = changedQueue.locator('article[data-review-state="changed"]');
    await stale.waitFor();
    assert.match(await stale.innerText(),/Bewusst beibehalten[\s\S]*Erzählstimme/);
    assert.equal(await stale.getByRole("button",{name:/Im Manuskript ansehen/}).count(),0);
    assert.equal(await stale.getByRole("button",{name:"Ins Dossier übernehmen"}).count(),0);
    for (const width of [320,1440]) {
      await p.setViewportSize({width,height:900});
      assert(await changedQueue.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await changedQueue.screenshot({path:path.join(dir,width+"-saved-reading-decisions.png")});
    }
    const statusFilter = changedQueue.getByRole("combobox",{name:"Prüfstand"});
    await statusFilter.selectOption("keep");
    await stale.waitFor({state:"detached"});
    await statusFilter.selectOption("recheck");
    await stale.waitFor();
    // The old first occurrence drops out of the evenly sampled examples.
    const more = "Die Ware riecht merkwürdig.\n\n".repeat(24);
    fs.writeFileSync(file,manuscript.replace("## Ankunft\n\n","## Ankunft\n\n"+more));
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const navigable = await openTraces("queue");
    const savedReading = navigable.locator("article").filter({hasText:"Der Hafen riecht nach Salz"});
    await savedReading.waitFor();
    assert.equal(await savedReading.getAttribute("data-review-state"), "moved");
    assert.match(await savedReading.innerText(),/Bewusst beibehalten[\s\S]*Erzählstimme/);
    await savedReading.getByRole("button",{name:/Im Manuskript ansehen/}).click();
    await mark.waitFor();
    assert.equal(await mark.innerText(),"riecht");
    assert.match(await mark.evaluate(e=>e.closest(".ptext").textContent),/Der Hafen riecht nach Salz/);
    await p.locator("#motif-selection-bar button").last().click();
    const markers = await openTraces("markers");
    await markers.locator(".lt-choice > summary").first().waitFor();
    assert.equal(await markers.getByText(/Bewusst beibehalten · Erzählstimme/).count(),0);
    await openTraces("queue");
    const savedForm = savedReading.locator(".lt-choice");
    const savedSummary = savedForm.locator("summary");
    await savedSummary.click();
    await savedForm.getByRole("combobox",{name:/Prüfstand/}).selectOption("reviewed");
    const saveReading = savedForm.getByRole("button",{name:"Entscheidung speichern"});
    await saveReading.focus();
    await saveReading.press("Enter");
    await navigable.getByText("Gespeichert",{exact:true}).waitFor();
    assert.equal(await savedReading.getAttribute("data-review-state"), "current");
    assert(await savedSummary.evaluate(el=>el === document.activeElement));
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    await openTraces("queue");
    await savedSummary.filter({hasText:"Geprüft · Erzählstimme"}).waitFor();
    await statusFilter.selectOption("keep");
    await savedReading.waitFor({state:"detached"});
    await statusFilter.selectOption("reviewed");
    await savedReading.waitFor();
    const transfer = savedReading.getByRole("button",{name:"Ins Dossier übernehmen"});
    const dossierTarget = savedReading.getByRole("combobox",{name:"Dossier",exact:true});
    async function chooseQueueDossier() {
      await transfer.click();
      await dossierTarget.locator("option").filter({hasText:"Der Kutter"}).waitFor({state:"attached"});
      await dossierTarget.selectOption({label:"Der Kutter"});
    }
    async function openQueueDraft() {
      await transfer.click();
      await p.locator("#research-revision-stage-edit").click();
      await draft.waitFor();
      return draft.inputValue();
    }
    await chooseQueueDossier();
    for (const width of [320,1440,2560]) {
      await p.setViewportSize({width,height:900});
      assert(await navigable.evaluate(el=>el.scrollWidth<=el.clientWidth+1), "Saved reading with dossier picker");
      await savedReading.screenshot({path:path.join(dir,width+"-saved-reading-dossier.png")});
    }
    await p.setViewportSize({width:1440,height:900});
    const proposed = await openQueueDraft();
    assert.match(proposed,/Geprüft · Erzählstimme · riecht/);
    await p.locator("#research-revision-discard").click();
    await draft.waitFor({state:"hidden"});
    assert.equal(await openQueueDraft(), proposed);
    await draft.fill(proposed + "\n\nErneut gelesen, die Stimme bleibt.");
    await p.locator("#research-revision-save").click();
    await draft.waitFor({state:"hidden"});
    await transfer.click();
    await savedReading.getByText("Das Dossier hat sich geändert. Öffne die Vorschau erneut.").waitFor();
    assert(await transfer.evaluate(el=>el === document.activeElement));
    await transfer.click();
    await dossierTarget.waitFor();
    assert.equal(await dossierTarget.locator("option:checked").innerText(), "Der Kutter");
    await transfer.focus();
    await dossierTarget.focus();
    const dossierHelp = p.locator('#lixity-tooltip[aria-hidden="false"]');
    await dossierHelp.waitFor();
    assert.equal(await dossierHelp.locator(".tooltip-copy").textContent(), "Dossier · Der Kutter");
    const helpBounds = await dossierHelp.boundingBox();
    const transferBounds = await transfer.boundingBox();
    assert(helpBounds && transferBounds && (
      helpBounds.y + helpBounds.height <= transferBounds.y ||
      helpBounds.y >= transferBounds.y + transferBounds.height ||
      helpBounds.x + helpBounds.width <= transferBounds.x ||
      helpBounds.x >= transferBounds.x + transferBounds.width
    ), "Focused dossier help leaves the adjacent transfer button clear");
    await transfer.click();
    await savedReading.getByText("Gespeichert",{exact:true}).waitFor();
    assert.equal(await p.locator("#modal-research-revision").isVisible(), false);
    await p.locator("#workbench-overview-back").click();
    await p.locator("#workspace-reader-toggle").click();
    const dossierList = p.locator("#workspace-reader-dossier");
    await dossierList.locator("option").filter({hasText:"Der Kutter"}).waitFor({state:"attached"});
    await dossierList.selectOption({label:"Der Kutter"});
    await reader.getByText("Erneut gelesen, die Stimme bleibt.",{exact:true}).waitFor();
    await reader.getByRole("button",{name:/Im Manuskript ansehen · ¶ \d+$/}).click();
    await mark.waitFor();
    assert.equal(await mark.innerText(),"riecht");
    await p.locator("#motif-selection-bar button").last().click();
    const persisted = fs.readFileSync(reviewFile);
    const damaged = "{damaged";
    fs.writeFileSync(reviewFile,damaged);
    try {
      await p.reload();
      if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
      const readOnly = await openTraces("markers");
      await readOnly.locator("mark").first().waitFor();
      assert.equal(await readOnly.locator(".lt-choice").count(),0);
      const unavailable = await openTraces("queue");
      await unavailable.getByText(/Prüfstand konnte nicht bestätigt werden/).waitFor();
      assert.equal(fs.readFileSync(reviewFile,"utf8"),damaged);
    } finally {fs.writeFileSync(reviewFile,persisted);}
    async function jumpToClosingSentence() {
      if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
      const currentRhythm = await openTraces("rhythm");
      await currentRhythm.locator("select").first().selectOption("scenes");
      await currentRhythm.locator(".lt-chart button").last().click();
      await currentRhythm.locator(".lt-detail button").last().click();
      await arrivedMark.waitFor();
      assert.equal(await mark.innerText(),"Noch ein Satz.");
    }
    await p.reload();
    await jumpToClosingSentence();
    const originalLine = Number(await mark.evaluate(e => e.closest(".ptext").dataset.start));
    const write = p.locator("#manuscript-write"), close = p.locator("#manuscript-close");
    await write.click();
    await p.locator(".cm-content").waitFor();
    await close.click();
    await p.locator(".cm-content").waitFor({state:"hidden"});
    await mark.waitFor();
    assert.equal(await mark.textContent(),"Noch ein Satz.");
    await write.click();
    await p.locator(".cm-content").waitFor();
    await p.keyboard.press("Home");
    await p.keyboard.insertText("Ein neuer Absatz.\n\n");
    await Promise.all([p.waitForNavigation(),close.click()]);
    const returned = p.locator(".reader-inspector-target");
    await returned.waitFor();
    assert.equal(Number(await returned.getAttribute("data-start")),originalLine + 2);
    assert.match(await returned.textContent(),/Noch ein Satz\./);
    assert.match(fs.readFileSync(file,"utf8"),/Ein neuer Absatz\.\n\nNoch ein Satz\./);
    await p.waitForFunction(() => [...(CSS.highlights.get("lixity-review-return") ?? [])].some(range => {
      const rect = range.getBoundingClientRect();
      return range.toString() === "Noch ein Satz." && rect.height > 0 && rect.top < innerHeight && rect.bottom > 0;
    }));
    await jumpToClosingSentence();
    const externalChange = fs.readFileSync(file,"utf8").replace("Ein neuer Absatz.", "Zwei neue Absätze.\n\nNoch einer.");
    fs.writeFileSync(file,externalChange);
    await write.click();
    await p.locator("#manuscript-opening-error").filter({hasText:"Die bisherige Analyse ist während der Bearbeitung veraltet."}).waitFor();
    assert.equal(await p.locator(".cm-content").isVisible(),false);
    assert.equal(fs.readFileSync(file,"utf8"),externalChange);

    // Keep the passage at the same position, but let its new wording be reviewed.
    const revised = externalChange.replace(more,"Der Regen lässt nach.\n\n".repeat(24)).replace("nach Salz","nach Holz");
    fs.writeFileSync(file,revised);
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const revisedMarkers = await openTraces("markers");
    const revisedChoice = revisedMarkers.locator(".lt-choice").first();
    await revisedChoice.locator("summary").filter({hasText:"Erneut prüfen"}).click();
    await revisedChoice.getByRole("combobox",{name:"Prüfstand"}).selectOption("keep");
    await revisedChoice.getByRole("button",{name:"Entscheidung speichern"}).click();
    await revisedChoice.getByText("Gespeichert",{exact:true}).waitFor();
    const revisedQueue = await openTraces("queue");
    const oldChoice = revisedQueue.locator('article[data-review-state="changed"]');
    const newChoice = revisedQueue.locator('article[data-review-state="current"]').filter({hasText:"nach Holz"});
    await newChoice.locator("summary").filter({hasText:"Bewusst beibehalten"}).waitFor();
    const discardName = "Alte Entscheidung entfernen";
    const discard = oldChoice.getByRole("button",{name:discardName,exact:true});
    assert.equal(await newChoice.getByRole("button",{name:discardName,exact:true}).count(),0);
    const discardDialog = p.getByRole("dialog",{name:"Diese Entscheidung aus der Prüfliste entfernen?",exact:true});
    const cancelDiscard = discardDialog.getByRole("button",{name:"Abbrechen",exact:true});
    const confirmDiscard = discardDialog.getByRole("button",{name:discardName,exact:true});
    const isDiscard = request => request.url().endsWith("/api/analysis-review") &&
      request.method() === "POST" && request.postDataJSON()?.literary_traces === "discard";
    const discardRequests = [];
    p.on("request",request => {
      if (isDiscard(request)) discardRequests.push(request.postDataJSON().discard);
    });
    const beforeDiscard = fs.readFileSync(reviewFile);
    const researchHead = path.join(dir,"research","HEAD.json");
    const beforeResearch = fs.readFileSync(researchHead);

    async function openDiscard() {
      await discard.press("Enter");
      await discardDialog.waitFor();
      assert(await discardDialog.evaluate(el=>el.matches("dialog[open]:modal")));
      await cancelDiscard.and(p.locator(":focus")).waitFor();
    }

    async function assertCancelledDiscard() {
      await discardDialog.waitFor({state:"hidden"});
      await discard.and(p.locator(":focus")).waitFor();
      await oldChoice.waitFor();
      assert.equal(discardRequests.length,0);
      assert.deepEqual(fs.readFileSync(reviewFile),beforeDiscard);
    }

    await openDiscard();
    await cancelDiscard.click();
    await assertCancelledDiscard();
    await openDiscard();
    await p.keyboard.press("Escape");
    await assertCancelledDiscard();

    const context = await p.evaluate(() => ({
      api:document.body.dataset.api || "",
      token:document.body.dataset.manuscriptProjectToken
    }));
    const reviewUrl = new URL(context.api + "/analysis-review",p.url());
    const postReview = payload => p.request.post(reviewUrl.href,{
      headers:{Origin:reviewUrl.origin},data:{project_token:context.token,...payload}
    });
    await openDiscard();
    const loaded = await postReview({literary_traces:"read"});
    assert.equal(loaded.status(),200);
    const fresh = await loaded.json();
    const motif = fresh.motifs.find(group=>group.name === "Boot" && group.configured);
    const [index,start,end] = motif.hits.at(-1);
    const competing = await postReview({
      literary_traces:"save",choice:{
        schema_version:"lixity-trace-choice/2",source:fresh.source_sha256,analysis:fresh.reviews.analysis,
        revision:fresh.reviews.revision,paragraph:fresh.reviews.evidence[index][0],
        scope:JSON.stringify(["motifs",null,null,motif.name,true]),
        index,start,end,role:"review",status:"reviewed"
      }
    });
    assert.equal(competing.status(),200,await competing.text());
    const competingRevision = (await competing.json()).revision;
    const afterCompetingSave = fs.readFileSync(reviewFile);
    assert.notDeepEqual(afterCompetingSave,beforeDiscard);
    const staleDiscard = p.waitForResponse(response=>isDiscard(response.request()));
    await confirmDiscard.click();
    assert.equal((await staleDiscard).status(),409);
    await revisedQueue.getByText(/Prüfstand neu geladen/).waitFor();
    await discardDialog.waitFor({state:"hidden"});
    assert.equal(discardRequests[0].revision,fresh.reviews.revision);
    assert.deepEqual(fs.readFileSync(reviewFile),afterCompetingSave);
    await oldChoice.waitFor();

    await openDiscard();
    const acceptedDiscard = p.waitForResponse(response=>isDiscard(response.request()));
    await confirmDiscard.click();
    assert.equal((await acceptedDiscard).status(),200);
    const discardNotice = revisedQueue.getByText("Alte Entscheidung entfernt.",{exact:true});
    await discardNotice.and(p.locator(":focus")).waitFor();
    await oldChoice.waitFor({state:"detached"});
    assert.equal(discardRequests.length,2);
    assert.equal(discardRequests[1].revision,competingRevision);
    assert.equal(fs.readFileSync(file,"utf8"),revised);
    assert.deepEqual(fs.readFileSync(researchHead),beforeResearch);
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    await openTraces("queue");
    await newChoice.locator("summary").filter({hasText:"Bewusst beibehalten"}).waitFor();
    assert.equal(await oldChoice.count(),0);
    await p.reload();
    await p.setViewportSize({width:320,height:820});
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const firstSentence = p.locator("#chapters .ptext .ptext-inner > p").first();
    await firstSentence.scrollIntoViewIfNeeded();
    const approvalQuote = await firstSentence.evaluate(element => {
      const range = document.createRange();
      range.selectNodeContents(element);
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      return range.toString();
    });
    await p.locator('#manuscript-selection-tools [data-reader-action="approve"]').click();
    const approval = p.locator("#author-approval");
    await approval.locator("select").waitFor();
    assert.equal(await approval.locator("blockquote").textContent(),approvalQuote);
    assert.ok(await approval.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
    const saveApproval = approval.locator("button.primary");
    assert.ok(await saveApproval.isDisabled());
    await approval.locator("select").selectOption("repetition");
    await approval.locator("textarea").fill("Der Rhythmus bleibt absichtlich erhalten.");
    await approval.locator("input").check();
    await saveApproval.click();
    await saveApproval.waitFor({state:"hidden"});
    await approval.locator("button:visible").click();
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const approved = await openTraces("queue");
    await approved.locator(".lt-body select").first().selectOption("approval");
    let approvedRow = approved.locator("article").filter({hasText:"Der Rhythmus bleibt absichtlich erhalten."});
    await approvedRow.waitFor();
    assert.ok((await approvedRow.innerText()).includes("Wiederholung bewusst beibehalten"));
    await approvedRow.getByRole("button",{name:"Autorenfreigabe",exact:true}).click();
    await approval.locator("textarea").fill("Meine neue Notiz");
    await approval.locator("input").check();
    await p.route(reviewUrl.href,async route=>{
      const body = route.request().postDataJSON();
      const other = await postReview({...body,choice:{...body.choice,reason:"Eine andere Entscheidung"}});
      assert.equal(other.status(),200);
      await route.continue();
    },{times:1});
    await saveApproval.click();
    await saveApproval.waitFor({state:"hidden"});
    assert.match(await approval.innerText(),/Kopiere bei Bedarf/);
    assert.equal(await approval.locator("textarea").inputValue(),"Meine neue Notiz");
    await approval.locator("button:visible").click();
    approvedRow = approved.locator("article").filter({hasText:"Eine andere Entscheidung"});
    await approvedRow.getByRole("button",{name:"Entscheidung zurücknehmen"}).click();
    await p.locator('#action-confirmation [value="confirm"]').click();
    await approvedRow.waitFor({state:"detached"});
    // The pinned echo card uses the same approval as the recurrence catalogue, even after reload.
    const wind = p.locator("#chapters .ptext").filter({hasText:"Der Wind weht."}).first();
    const windIndex = Number((await wind.getAttribute("id")).slice(2));
    const windText = await wind.evaluate(panel => paragraphContent[panel.id][0]);
    const windStart = Array.from(windText.slice(0,windText.indexOf("Wind"))).length;
    for (const kind of ["repetition","dismissed"]) {
      const current = await (await postReview({literary_traces:"read"})).json();
      const response = await postReview({literary_traces:"save",choice:{
        schema_version:"lixity-author-approval/1",source:current.source_sha256,analysis:current.reviews.analysis,
        revision:current.reviews.revision,paragraph:current.reviews.evidence[windIndex][0],
        index:windIndex,start:windStart,end:windStart + (kind === "repetition" ? 9 : 4),
        kind,reason:"Persönliche Randnotiz",retain:true
      }});
      assert.equal(response.status(),200);
    }
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const nextMotifs = await openTraces("motifs");
    await nextMotifs.locator('input[type="search"]').fill("Wind");
    const fold = nextMotifs.locator("details[data-dismissed]").first();
    await fold.waitFor();
    assert.equal(await fold.evaluate(node => node.open), false);
    await fold.locator(":scope > summary").click();
    assert.match(await fold.innerText(), /Wiederholung bewusst beibehalten/);
    await p.reload();
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    // The paragraph spans several screens. Finish the layer change and bring
    // its first line into view before pinning the first echo. A later scroll
    // intentionally closes the evidence card.
    const analysis = p.locator("#manuscript-analysis-toggle");
    if (await analysis.getAttribute("aria-pressed") !== "true") await analysis.click();
    await p.locator("#style-layer").selectOption("echo");
    await wind.evaluate(async panel => {
      panel.scrollIntoView({block:"start",behavior:"instant"});
      await document.fonts.ready;
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
    await p.waitForFunction(async panel => {
      const text = panel.querySelector(".ptext-inner > p");
      const offset = () => text.getBoundingClientRect().top - innerHeight / 2;
      window.scrollBy({top:offset(),behavior:"instant"});
      const position = scrollY;
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      return position === scrollY && Math.abs(offset()) < 2;
    }, await wind.elementHandle());
    assert(await wind.evaluate(panel => window.LixityAnalysisEvidence.inspectSpan(panel, "echo", 0)));
    const echo = p.locator("#analysis-evidence-card");
    await echo.getByRole("button",{name:"Prüfentscheidung öffnen"}).click();
    await echo.getByRole("combobox",{name:"Status"}).waitFor();
    assert.match(await echo.innerText(), /Wiederholung bewusst beibehalten.*Diesen Wiederholungsfund zurückstellen/);
    assert.doesNotMatch(await echo.innerText(), /Persönliche Randnotiz/);
    assert(await echo.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
    assert.equal(fs.readFileSync(file,"utf8"),revised);
    assert.deepEqual(fs.readFileSync(researchHead),beforeResearch);
    assert.deepEqual(errors,[]);
    console.log("Literary traces passed",dir);
  } finally {await browser.close(); await server.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
