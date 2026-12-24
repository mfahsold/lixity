// Two identical quotations in one paragraph can mean different things.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {launchChromium} = require("../../scripts/browser_tools.cjs");
const {startNativeServer} = require("./support/native-server.cjs");

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "lixity-quotes-"));
  const server = await startNativeServer(String.raw`
import json, sys, threading
from pathlib import Path
from tests.support import make_handler, LoopbackServer
root = Path(sys.argv[1])
(root / "lixity.toml").write_text('language="de"\nmanuscript="book.md"\n')
source = root / "book.md"
source.write_text("Zwei Wörter\n\n## Eins\n\nIch las „I quit“. „I quit“, sagte sie.\n\nDas Lied „Imagine“ erklang.\n\n## Zwei\n\nDer Roman „I quit“ lag dort.\n")
handler = make_handler(root, source_input=source, language="de")
handler.refresh()
with LoopbackServer(handler) as server:
    print(json.dumps({"url": server.base}), flush=True)
    threading.Event().wait()
`, dir);
  const browser = await launchChromium();
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(22500);
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    await p.goto(server.fixture.url);
    if (await p.locator("#tab-view-analysis").isVisible()) await p.click("#tab-view-analysis");
    const prose = p.locator("#p-0 .ptext-inner > p");
    await prose.waitFor();
    const point = await prose.evaluate(el => {
      el.scrollIntoView({block: "center"});
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let offset = el.textContent.lastIndexOf("quit");
      while (walker.nextNode()) {
        const node = walker.currentNode;
        if (offset < node.length) {
          const range = new Range();
          range.setStart(node, offset);
          range.setEnd(node, offset + 1);
          const rect = range.getBoundingClientRect();
          return [rect.x + 1, rect.y + 2];
        }
        offset -= node.length;
      }
    });
    await p.mouse.click(...point, {button: "right"});
    await p.click("[data-reader-action=quotes]");
    const modal = p.locator("#quote-review");
    const choice = modal.locator("select").last(), queue = modal.locator("select").first();
    await choice.waitFor();
    assert.match(await p.locator("body").textContent(), /Gesamttext 7 \/ 20 · Kapiteltext .*?7 \/ 18/);
    assert.match(await modal.innerText(), /Kapiteltext/);
    assert.equal(await choice.locator('option[value="lyrics"]').innerText(), "Liedtext");
    assert.equal(await choice.inputValue(), "speech");
    await queue.selectOption({index: 0});
    assert.equal(await choice.inputValue(), "book");
    await modal.locator("summary").click();
    await modal.locator("input").last().check();
    async function hit(name) {
      await modal.getByRole("button", {name}).click();
      await modal.locator("[role=status]").filter({hasText: "Entscheidung gespeichert"}).waitFor();
    }
    await hit("Entscheidung speichern (2)");
    assert.match(await modal.innerText(), /Buchtitel 4/);
    await queue.selectOption({index: 1});
    await hit("Entscheidung speichern (1)");
    assert.match(await modal.innerText(), /Direkte Rede 2/);
    await hit("Rückgängig");
    assert.match(await modal.innerText(), /Direkte Rede 0/);
    for (const width of [1440, 320]) {
      await p.setViewportSize({width, height: 800});
      assert(await modal.evaluate(e => e.scrollWidth <= e.clientWidth));
      await modal.screenshot({path: path.join(dir, width + ".png")});
    }
    await queue.selectOption({index: 1});
    await modal.getByText("Im Manuskript ansehen").click();
    const selected = p.locator("mark.motif-hit-current").first();
    await selected.waitFor();
    assert(await selected.evaluate(el => {
      const prefix = new Range();
      prefix.selectNodeContents(el.closest("p"));
      prefix.setEndBefore(el);
      return prefix.toString().includes("I quit");
    }));
    assert.equal(await p.locator("#reader-trend option[value=q_book]").count(), 1);
    await p.selectOption("#style-layer", "dialogue", {force: true});
    await p.waitForSelector(".quote-hint", {state: "attached"});
    assert.equal(await p.locator(".quote-hint").allTextContents().then(a => a.join()), "Musiktitel?");
    await p.selectOption("#reader-trend select", "q_book", {force: true});
    assert.match(await p.locator(".trend-total").textContent(), /4 \/ 18/);
    assert.deepEqual(errors, []);
    console.log("Quotation review passed", dir);
  } finally {
    await browser.close();
    await server.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
