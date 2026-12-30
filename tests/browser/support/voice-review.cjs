const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {execFileSync} = require("node:child_process");

async function verifyVoiceReview(p, rhythm, dir) {
  const root = path.resolve(__dirname, "../../..");
  const python = process.env.PYTHON_BIN || path.join(root,".venv/bin/python");
  const evaluate = (...args) => JSON.parse(execFileSync(python, ["scripts/evaluate_voice_cues.py", "--set", "pilot", ...args],
    {cwd:root,env:{...process.env,PYTHONPATH:path.join(root,"src")}}));
  const blank = evaluate("--blind");
  assert.equal(blank.length,200);
  const rows = blank.sort((a,b) => a.id.localeCompare(b.id));
  const original = p.viewportSize();
  const opener = rhythm.getByRole("button",{name:"Blind bewerten"});
  const modal = p.locator("#voice-review");
  const load = modal.getByRole("button",{name:/Bewertungsbogen öffnen/});
  const save = modal.getByRole("button",{name:"Bogen exportieren"});
  const code = modal.getByLabel(/Dein Kürzel/);
  const text = modal.locator("blockquote");
  const submit = async json => {
    const chosen = p.waitForEvent("filechooser");
    await load.click();
    await (await chosen).setFiles({name:"sheet.json",mimeType:"application/json",buffer:Buffer.from(json)});
  };
  const writes = [];
  const record = req => { if (req.method() !== "GET") writes.push(req.method()); };
  p.on("request", record);
  await opener.click();
  await code.fill("bad/name");
  assert(await load.isDisabled());
  await code.fill("Ada_7");
  const bad = modal.getByText(/Prüfe dein Kürzel/);
  await submit(JSON.stringify([{...rows[0],text:"different text"}]));
  await bad.waitFor();
  assert.equal(await text.count(),0);
  await submit(JSON.stringify([{...rows[0],reviewer:"Other",rating:true,note:"Secret"}]));
  await load.and(p.locator(":focus")).waitFor();
  assert.doesNotMatch(await modal.innerText(),/Secret/);
  assert.equal(await text.count(),0);
  await submit(JSON.stringify(rows).replace('"rating":','"rating":true,"rating":'));
  await load.and(p.locator(":focus")).waitFor();
  assert.equal(await text.count(),0);
  await submit(JSON.stringify(rows));
  await text.waitFor();
  assert.equal(await text.textContent(),rows[0].text);
  assert.equal(await modal.locator("[aria-pressed=true]").count(),0);
  await modal.getByRole("button",{name:"Ja",exact:true}).click();
  await text.evaluate(el => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  });
  await modal.getByRole("button",{name:"Auswahl markieren"}).click();
  assert.equal(await text.locator("mark").textContent(),rows[0].text);
  await modal.locator("textarea").fill("Meine Notiz <script>");
  await modal.getByRole("button",{name:"Nächste Textstelle"}).click();
  await modal.getByRole("button",{name:"Mehrdeutig"}).click();
  await modal.getByRole("button",{name:"Erste offene Stelle"}).click();
  await modal.getByRole("button",{name:"Zu wenig Kontext"}).click();
  assert.match(await modal.innerText(),/3 von 200 bewertet/);
  for (const width of [2560,1350,768,320]) {
    await p.setViewportSize({width,height:820});
    assert.deepEqual(await modal.locator(".modal-body, .modal-footer, label, button, .ctl-note").evaluateAll(nodes =>
      nodes.filter(node=>node.scrollWidth > node.clientWidth+1).map(node=>node.outerHTML.slice(0,120))), []);
    if (width === 1350 || width === 320) await modal.screenshot({path:path.join(dir,width+"-voice-review.png")});
  }
  await p.setViewportSize(original);
  await p.keyboard.press("Escape");
  await p.locator('#action-confirmation [value="cancel"]').click();
  assert.equal(await text.textContent(),rows[2].text);
  const waiting = p.waitForEvent("download");
  await save.click();
  const partial = JSON.parse(fs.readFileSync(await (await waiting).path(),"utf8"));
  assert.deepEqual(partial.slice(0,4).map(r=>r.rating),[true,"ambiguous","insufficient",""]);
  assert(partial.every(row=>row.reviewer==="Ada_7"));
  assert.equal(partial[0].note,"Meine Notiz <script>");
  assert.equal(partial[0].start,0);
  assert.equal(partial[0].end,Array.from(rows[0].text).length);
  await modal.getByRole("button",{name:"Schließen",exact:true}).click();
  await p.locator('#action-confirmation [value="confirm"]').click();
  await opener.and(p.locator(":focus")).waitFor();
  await opener.click();
  await code.fill("Ada_7");
  // Resume with an unknown legacy vote, without assigning a specific kind of uncertainty.
  await submit(JSON.stringify(partial.map((row,i)=>i < 3 ? row : {...row,rating:i === 3 ? null : "insufficient"})));
  await text.waitFor();
  assert.equal(await text.textContent(),rows[3].text);
  assert.equal(await modal.locator("[aria-pressed=true]").count(),0);
  assert.match(await modal.innerText(), /199 von 200 bewertet/);
  await p.evaluate(() => {
    window.testWrites = [];
    window.lixityDesktop = {saveBlob: blob => new Promise(resolve => {
      window.testExport = blob;
      window.completeSave = resolve;
    })};
    window.LixityDesktopBridge = {setDirtySource:(...args)=>window.testWrites.push(args)};
  });
  await modal.getByRole("button",{name:"Nein",exact:true}).click();
  await save.click();
  await p.keyboard.press("Escape");
  assert(await save.isDisabled());
  await p.evaluate(() => window.completeSave({saved:false}));
  await modal.getByText(/Speichern nicht bestätigt/).waitFor();
  assert.match(await modal.innerText(), /200 von 200 bewertet/);
  assert.deepEqual(await p.evaluate(()=>window.testWrites),[["voice_review",true]]);
  await save.click();
  await p.evaluate(() => window.completeSave({saved:true}));
  await modal.getByText("Gespeichert",{exact:true}).waitFor();
  const exportPath = path.join(dir,"simulated-pilot.json");
  fs.writeFileSync(exportPath,await p.evaluate(() => window.testExport.text()));
  const scored = evaluate("--ratings",exportPath);
  assert.equal(scored.pilot.total.cases,200);
  assert.equal(scored.pilot.total.uncertain,198);
  await p.keyboard.press("Escape");
  await opener.and(p.locator(":focus")).waitFor();
  assert.deepEqual(await p.evaluate(()=>window.testWrites),[["voice_review",true],["voice_review",false]]);
  await p.evaluate(() => {
    delete window.testWrites;
    delete window.completeSave;
    delete window.testExport;
    delete window.lixityDesktop;
    delete window.LixityDesktopBridge;
  });
  p.off("request",record);
  assert.deepEqual(writes,[]);
  await verifyComparison(p,modal,opener,rows,dir);
}

async function verifyComparison(p, modal, opener, rows, dir) {
  const original = p.viewportSize();
  await opener.click();
  await modal.getByText("Bewertungsbögen vergleichen").click();
  const choose = modal.getByRole("button",{name:"Bögen auswählen"});
  const select = async (...files) => {
    const picker = p.waitForEvent("filechooser");
    await choose.click();
    await (await picker).setFiles(files.map((file,i)=>({
      name:"private-"+i+".json", mimeType:"application/json", buffer:Buffer.from(JSON.stringify(file))
    })));
  };
  const sheet = (reviewer,votes) => votes.map((rating,i)=>({...rows[i],reviewer,rating,note:"Secret",start:0,end:1}));
  const left = sheet("Ada_7",[true,true,false,"insufficient"]);
  const right = sheet("Max_9",[true,false,false,"ambiguous"]).reverse();
  await select(left,rows);
  await modal.getByText(/Wähle vollständige Bögen/).waitFor();
  const route = "**/api/voice-review";
  await p.route(route,req=>req.fulfill({status:413,json:{ok:false}}),{times:1});
  await select(left,right);
  await modal.getByText(/5 MiB/).waitFor();
  await select(left,left);
  await modal.getByText(/Wähle vollständige Bögen/).waitFor();
  const receipt = p.waitForResponse(route);
  await select(left,right);
  const result = await receipt;
  assert.equal(result.status(),200);
  const payload = result.request().postDataJSON();
  assert.deepEqual(Object.keys(payload),["sheets"]);
  for (const sheet of payload.sheets) {
    for (const item of JSON.parse(sheet)) {
      assert.deepEqual(Object.keys(item).sort(), ["cue","id","language","rating","reviewer","text"]);
    }
  }
  const summary = modal.locator(".voice-counts");
  await summary.waitFor();
  assert.deepEqual(await summary.locator("strong").allTextContents(),["1","1","1","1"]);
  assert.match(await modal.innerText(),/3 von 4 vergleichbar · 66,7.*% Übereinstimmung · κ 0,4/);
  assert.doesNotMatch(await modal.innerText(),/Secret|private-|Ada_7|Max_9|NaN|undefined/);
  await modal.locator("summary").click();
  for (const width of [1350,320]) {
    await p.setViewportSize({width,height:820});
    assert.deepEqual(await modal.locator(".modal-body, .modal-footer, summary, .ctl-note").evaluateAll(nodes =>
      nodes.filter(node=>node.scrollWidth > node.clientWidth+1).map(node=>node.outerHTML.slice(0,120))), []);
    await modal.screenshot({path:path.join(dir,width+"-voice-comparison.png")});
  }
  await p.keyboard.press("Escape");
  await opener.and(p.locator(":focus")).waitFor();
  await p.setViewportSize(original);
}
module.exports = {verifyVoiceReview};
