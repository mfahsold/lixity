/* Project spellings stay separate from word frequency and motif exclusions. */
(function () {
  "use strict";
  const field = document.getElementById("set-word-bank");
  if (!field) return;
  const settings = field.form;
  const language = settings.dataset.wordLanguage;
  const picker = document.getElementById("word-bank-report");
  const results = document.getElementById("word-bank-results");
  const status = document.getElementById("word-bank-status");
  const open = document.getElementById("word-bank-open");
  const download = document.getElementById("word-bank-download");
  let generation = 0;

  function values() {
    return [...new Set(field.value.normalize("NFC").split("\n").map(line => line.trim()).filter(Boolean))];
  }
  function changed() {
    return field.value !== (field.dataset.initial ?? field.defaultValue);
  }
  function refresh() {
    generation++;
    results.replaceChildren();
    open.disabled = changed();
    download.disabled = changed() || !field.value;
    status.textContent = changed() ? uiLabel("word_bank_pending") : "";
  }
  field.addEventListener("input", refresh);
  refresh();

  function candidate(text) {
    const form = text.trim().normalize("NFC");
    return Array.from(form).length <= 100 && /\p{L}/u.test(form) &&
      /^[\p{L}\p{N}][\p{L}\p{M}\p{N}]*(?:[-\u2010\u2011'’][\p{L}\p{N}][\p{L}\p{M}\p{N}]*)*$/u.test(form) ? form : "";
  }
  function stage(text) {
    const word = candidate(text);
    if (!word) return;
    const words = values();
    if (!words.includes(word)) {
      field.value = [...words, word].join("\n");
      field.dispatchEvent(new Event("input", {bubbles:true}));
    } else {
      status.textContent = uiLabel("word_bank_exists");
    }
    scrollAndFlash(field);
    field.focus({preventScroll:true});
    let offset = 0;
    for (const line of field.value.split("\n")) {
      if (line.trim().normalize("NFC") === word) {
        const start = offset + line.length - line.trimStart().length;
        field.setSelectionRange(start, start + line.trim().length);
        break;
      }
      offset += line.length + 1;
    }
  }
  window.LixityWordBank = {
    candidate, stage,
    accepted(payload) { if (payload.word_bank) refresh(); },
    collect(payload, submitted) {
      if (changed()) {
        payload.word_bank = {[language]:values()};
        submitted.set(field, field.value);
      }
    }
  };

  download.onclick = async () => {
    if (changed()) return;
    try {
      await window.LixityComponents.downloadBlob(new Blob([values().join("\n") + "\n"], {type:"text/plain;charset=utf-8"}),
        "lixity-" + language + ".txt");
    } catch {
      status.textContent = uiLabel("desktop_save_failed");
    }
  };
  function group(label, matches, expanded) {
    if (!matches.length) return;
    const details = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = label + " · " + matches.length;
    const list = document.createElement("ol");
    const more = document.createElement("button");
    more.type = "button"; more.className = "ctl"; more.textContent = uiLabel("research_show_more");
    let offset = 0;
    function page() {
      for (const match of matches.slice(offset, offset + 20)) {
        const row = document.createElement("li");
        const message = document.createElement("p");
        message.textContent = typeof match.message === "string" ? match.message : uiLabel("word_bank_invalid");
        row.append(message);
        const context = match.context;
        if (typeof context?.text === "string") {
          const {text, offset:start, length} = context;
          const quote = document.createElement("p");
          quote.dir = "auto";
          if (Number.isInteger(start) && start >= 0 && Number.isInteger(length) && length > 0 && start + length <= text.length) {
            const mark = document.createElement("mark");
            mark.textContent = text.slice(start, start + length);
            quote.append(text.slice(0, start), mark, text.slice(start + length));
          } else quote.textContent = text;
          row.append(quote);
        }
        list.append(row);
      }
      offset += 20;
      more.hidden = offset >= matches.length;
    }
    more.onclick = page;
    details.open = expanded;
    details.append(title, list, more);
    results.append(details);
    page();
  }
  open.onclick = () => picker.click();
  picker.onchange = async () => {
    const file = picker.files[0];
    picker.value = "";
    if (!file || changed()) return;
    const token = settings.dataset.projectToken;
    const request = ++generation;
    function current() {
      if (request !== generation || !settings.isConnected) return false;
      if (token === settings.dataset.projectToken) return true;
      status.textContent = uiLabel("settings_stale_context");
      return false;
    }
    results.replaceChildren();
    status.textContent = uiLabel("editor_loading");
    try {
      if (file.size > 4 * 1024 * 1024) throw new Error();
      const report = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer()));
      if (!current()) return;
      const response = await window.LixityComponents.request(API + "/word-bank-review", {
        method:"POST", mode:"same-origin", redirect:"error", cache:"no-store", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({project_token:token, language, report})
      });
      const result = await response.json();
      if (!current()) return;
      if (response.status === 409) { status.textContent = uiLabel("settings_stale_context"); return; }
      if (!response.ok || !result.ok || result.total !== report.matches.length) throw new Error();
      const approved = new Set(result.approved_indices);
      status.textContent = uiCountFormat("word_bank_totals", result.total, {approved:approved.size});
      group(uiLabel("word_bank_review"), report.matches.filter((_, i) => !approved.has(i)), true);
      group(uiLabel("word_bank_accepted"), report.matches.filter((_, i) => approved.has(i)), false);
    } catch {
      if (current()) status.textContent = uiLabel("word_bank_invalid");
    }
  };
})();
