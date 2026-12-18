// Only explicit selections become decisions. The original quotation layer stays inclusive.
(function () {
  "use strict";
  var flags = document.getElementById("flags"), token = document.body.dataset.manuscriptProjectToken;
  if (!token || flags?.dataset.reviewCapable !== "true" || window.LixitySite.readOnly) return;
  var menu = document.getElementById("reader-trend");
  var dialog = document.createElement("dialog"), opener, report, busy = false;
  function label(key) {return uiLabel("quote_" + key);}
  function add(parent, tag, text) {
    var el = document.createElement(tag);
    if (text) el.textContent = text;
    parent.appendChild(el);
    return el;
  }
  function button(parent, text, action) {
    var el = add(parent, "button", text);
    el.type = "button";
    el.addEventListener("click", action);
    return el;
  }
  dialog.id = "quote-review";
  dialog.setAttribute("aria-label", label("review"));
  document.body.appendChild(dialog);
  var top = add(dialog, "div");
  add(top, "strong", label("review"));
  var close = button(top, label("close"), () => dialog.close());
  var status = add(dialog, "div");
  status.setAttribute("role", "status");
  var body = add(dialog, "div");
  dialog.addEventListener("cancel", e => {if (busy) e.preventDefault();});
  dialog.addEventListener("close", () => opener?.focus({preventScroll: true}));
  function context(parent, row) {
    var chapter = menu?.querySelector(".trend-total")?.dataset.chapter;
    var prefix = chapter ? chapter + " " + row.chapter + " · " : "";
    add(parent, "strong", prefix + uiLabel("line") + " " + row.line + " · " + label(row.category || "pending"));
    var text = add(parent, "div", row.before);
    add(text, "mark", row.quote);
    text.append(row.after);
  }
  function render(row) {
    body.replaceChildren();
    dialog.scrollTop = 0;
    var rows = report.passages;
    var counts = [label("chapters"), label("total") + " " + report.marked_words + " / " + report.words,
      label("pending") + " " + report.unclassified_words];
    if (report.italic_words) counts.push(label("italic") + " " + report.italic_words);
    for (var key of report.categories) {
      var n = report.categorized_words[key];
      if (n || key === "speech") counts.push(label(key) + " " + n);
    }
    add(body, "p", counts.join(" · "));
    if (report.unmatched) add(body, "p", label("unmatched") + " " + report.unmatched);
    if (!row) return;
    var queue = add(body, "select");
    queue.setAttribute("aria-label", label("review"));
    rows.forEach((r, i) => queue.add(new Option((i + 1) + "/" + rows.length + " · " +
      label(r.category || "pending") + " · " + r.quote.slice(0, 60), r.id)));
    queue.value = row.id;
    function select(r) {
      status.textContent = "";
      render(r);
      body.querySelector("select").focus();
    }
    queue.onchange = () => select(rows[queue.selectedIndex]);
    var index = rows.indexOf(row);
    var next = rows.slice(index + 1).concat(rows.slice(0, index)).find(r => !r.category);
    if (next) button(body, uiLabel("triage_continue"), () => select(next));
    var passage = add(body, "div");
    context(passage, row);
    if (row.suggestion && !row.category) {
      add(body, "p", label(row.confirmed_elsewhere ? "confirmed" : "suggestion") + " „" + row.cue + "“ · " + label(row.suggestion));
    }
    var choice = add(body, "select");
    choice.setAttribute("aria-label", uiLabel("triage_choose"));
    choice.add(new Option(uiLabel("triage_choose"), ""));
    report.categories.forEach(k => choice.add(new Option(label(k), k)));
    choice.value = row.category || row.suggestion || "";
    var ids = new Set([row.id]);
    var others = rows.filter(r => r !== row && r.quote.normalize() === row.quote.normalize());
    if (others.length) {
      var batch = add(body, "details");
      add(batch, "summary", label("same") + " (" + others.length + ")");
      others.forEach(function (other) {
        var item = add(batch, "label"), box = add(item, "input");
        box.type = "checkbox";
        context(item, other);
        box.onchange = function () {
          if (box.checked) ids.add(other.id);
          else ids.delete(other.id);
          update();
        };
      });
    }
    function save(category) {
      request(row, {ids: [...ids], revision: report.revision, category});
    }
    var saveButton = button(body, "", () => save(choice.value));
    saveButton.className = "quote-save";
    var reset = button(body, label("reset"), () => save("reset"));
    var undo = button(body, uiLabel("editor_undo"), () => save("undo"));
    function update() {
      saveButton.textContent = uiLabel("triage_save") + " (" + ids.size + ")";
      saveButton.disabled = !choice.value;
      var selected = rows.filter(r => ids.has(r.id));
      reset.disabled = !selected.some(r => r.category);
      undo.disabled = !selected.every(r => r.can_undo);
    }
    choice.onchange = update;
    update();
    button(body, uiLabel("triage_read"), function () {
      var origin = opener;
      opener = null;
      dialog.close();
      if (!window.LixityReadRanges(label("review"), [[row.paragraph, row.start, row.end, row.quote]], 0, origin)) {
        open(null, null, origin, row);
        status.textContent = uiLabel("evidence_unavailable");
      }
    });
    add(body, "p", label("help"));
  }
  var layer = document.getElementById("style-layer"), hints = [];
  function showHints() {
    hints.forEach(el => el.remove());
    hints = [];
    if (!report || layer?.value !== "dialogue") return;
    for (let row of report.passages) {
      if (row.category || !row.suggestion || row.suggestion === "speech") continue;
      let panel = document.getElementById("p-" + row.paragraph);
      if (!panel) continue;
      let hint = button(panel, label(row.suggestion) + "?", () => open(null, null, hint, row));
      hint.className = "quote-hint";
      hint.title = label(row.confirmed_elsewhere ? "confirmed" : "suggestion") + " „" + row.cue + "“ · " + row.quote.slice(0, 60);
      hints.push(hint);
    }
  }
  var generation = 0;
  var warning = add(menu?.querySelector(".reader-settings-body") || flags, "div");
  warning.setAttribute("role", "status");
  warning.hidden = true;
  async function load(changes) {
    var version = ++generation;
    var result = await window.LixityComponents.postJson((document.body.dataset.api || "") + "/analysis-review",
      {project_token: token, quote_review: changes ? "save" : "list", ...changes});
    if (version !== generation || !result.ok || document.body.dataset.manuscriptProjectToken !== token) throw new Error();
    warning.hidden = true;
    report = result;
    document.dispatchEvent(new CustomEvent("lixity:quotation-review", {detail: report}));
    showHints();
  }
  function preview() {
    if (report) showHints();
    else if (!busy && (menu?.open || layer?.value === "dialogue")) {
      var previewVersion = generation + 1;
      load().catch(() => {
        if (generation !== previewVersion) return;
        warning.textContent = label("error");
        warning.hidden = false;
      });
    }
  }
  document.addEventListener("lixity:analysis-layer-change", preview);
  menu?.addEventListener("toggle", preview);
  preview();
  async function request(target, changes) {
    if (busy) return;
    busy = close.disabled = true;
    body.inert = true;
    status.textContent = uiLabel(changes ? "form_saving" : "triage_loading");
    try {
      await load(changes);
      var rows = report.passages;
      var row = target && rows.find(r => r.id === target.id || (r.paragraph === target.paragraph &&
        target.offset >= r.start - 1 && target.offset <= r.end));
      if (!row && target) row = rows.find(r => r.paragraph === target.paragraph);
      render(row || rows.find(r => !r.category && r.suggestion) || rows.find(r => !r.category) || rows[0]);
      status.textContent = changes ? uiLabel("triage_saved") : "";
    } catch {
      body.replaceChildren();
      status.textContent = label("error");
    } finally {
      busy = close.disabled = body.inert = false;
      (body.querySelector("select") || close).focus();
    }
  }
  function open(panel, point, trigger, row) {
    opener = trigger;
    if (menu) menu.open = false;
    body.replaceChildren();
    dialog.showModal();
    var text = panel && paragraphContent[panel.id]?.[0];
    request(row || panel && {paragraph: Number(panel.id.slice(2)), offset: point && text ?
      Array.from(text.slice(0, point.offset)).length : -1});
  }
  function entry(parent) {
    var el = button(parent, label("review"), () => open(null, null, el));
    el.className = "quote-review-open";
    return el;
  }
  var link = entry(flags);
  flags.querySelector("h2")?.after(link);
  if (menu) menu.querySelector(".reader-settings-body").prepend(entry(menu));
  window.LixityQuoteReview = {open, has: panel => paragraphEvidenceCount(panel.id, "dialogue") > 0};
})();
