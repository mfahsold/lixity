/** Prepare local PDFs only on request. The private receipt never travels with a PDF. */
(function initSubmission() {
  "use strict";
  const byId = name => document.getElementById("submission-" + name);
  const panel = document.getElementById("submission");
  if (!panel) return;
  const form = byId("form"), status = byId("status"), history = byId("history");
  const recipient = byId("recipient"), count = byId("pages"), instructions = byId("instructions");
  const required = byId("required"), synopsis = byId("synopsis");
  const requested = byId("requested"), exact = byId("exact"), guidelines = byId("guidelines");
  const includeBio = byId("include-bio"), bio = byId("bio");
  const ui = window.LixityComponents;
  const label = key => ui.uiLabel("submission_" + key);
  const project = document.body.dataset.manuscriptProjectToken;
  const revision = document.body.dataset.manuscriptSourceSha256;
  const current = () => panel.isConnected && document.body.dataset.manuscriptProjectToken === project &&
    document.body.dataset.manuscriptSourceSha256 === revision;
  let busy = false;

  async function request(payload) {
    const response = await ui.request(form.action, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...payload, project_token: project}),
    });
    if (payload.action === "download") return ui.readPdfBlob(response);
    const data = await response.json();
    if (!response.ok || !data.ok) throw Object.assign(new Error(), {status: response.status, serverCode: data.code});
    return data;
  }

  async function run(task) {
    if (busy) return;
    if (!current()) return ui.setStatus(status, label("stale"), "err");
    busy = true;
    const controls = panel.querySelectorAll("button, input, textarea, select");
    const focused = document.activeElement || document.body;
    const activity = focused.closest(".submission-activity");
    controls.forEach(control => { control.disabled = true; });
    ui.setStatus(status, ui.uiLabel("editor_loading"), "");
    try {
      const result = await task();
      if (current()) ui.setStatus(status, result || "", result ? "ok" : "");
    } catch (error) {
      const message = error.status === 409 ? label("stale") : error.serverCode === "sample_too_long" ?
        ui.uiLabel("manuscript_pdf_sample_too_long") : label("error");
      ui.setStatus(status, message, "err");
    } finally {
      controls.forEach(control => { control.disabled = false; });
      busy = false;
      if (current() && document.activeElement === document.body && activity?.isConnected) {
        if (focused.isConnected) focused.focus({preventScroll: true});
        else activity.querySelector("summary").focus();
      }
    }
  }

  function button(key, action) {
    const control = document.createElement("button");
    control.type = "button";
    control.className = "ctl";
    control.textContent = label(key);
    control.addEventListener("click", action);
    return control;
  }

  function documents(entry) {
    return ["sample", "synopsis", "bio"].filter(part => entry[part + "_sha256"]);
  }

  function download(entry, part) {
    const save = button(part, () => run(async () => {
      const blob = await request({action: "download", id: entry.id, part});
      if (!current()) return;
      const result = await ui.downloadBlob(blob, part + "-" + entry.id.slice(0, 12) + ".pdf");
      if (typeof result === "string") return ui.uiLabel("manuscript_pdf_success");
    }));
    save.textContent = "↓ " + label(part);
    save.title = label(part) + " · " + ui.uiLabel("manuscript_pdf_download");
    save.setAttribute("aria-label", save.title);
    return save;
  }

  function preview(entry, opener) {
    if (!current()) return ui.setStatus(status, label("stale"), "err");
    const dialog = document.createElement("dialog"), header = document.createElement("div");
    const heading = document.createElement("h2"), close = document.createElement("button");
    const parts = document.createElement("div");
    dialog.className = "lixity-modal submission-preview";
    header.className = "modal-header";
    parts.className = "manuscript-pdf-actions";
    heading.textContent = ui.uiLabel("publication_preview") + " · " + entry.requirements.recipient;
    dialog.setAttribute("aria-label", heading.textContent);
    close.className = "modal-close";
    close.textContent = "×";
    close.setAttribute("aria-label", ui.uiLabel("modal_close"));
    close.addEventListener("click", () => dialog.close());
    header.append(heading, close);
    function show(part) {
      if (!current()) return dialog.close();
      const url = new URL(form.action + "-preview");
      url.search = new URLSearchParams({id: entry.id, part, project_token: project});
      const frame = document.createElement("object");
      frame.type = "application/pdf";
      frame.title = label(part);
      frame.data = url.href;
      frame.textContent = label("error");
      dialog.querySelector("object")?.remove();
      dialog.append(frame);
      for (const control of parts.children) control.setAttribute("aria-pressed", String(control.value === part));
    }
    for (const part of documents(entry)) {
      const control = button(part, () => show(part));
      control.value = part;
      parts.append(control);
    }
    dialog.append(header, parts);
    dialog.addEventListener("close", () => {
      dialog.remove();
      if (current()) opener.focus();
    }, {once: true});
    document.body.append(dialog);
    dialog.showModal();
    show("sample");
  }

  function displayDay(day) {
    return new Date(day + "T12:00:00").toLocaleDateString(document.documentElement.lang);
  }

  function limitDay(input, future) {
    const now = new Date();
    input.max = future ? "" : new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    input.setCustomValidity(input.validity.rangeOverflow ? label("invalid_date") : "");
  }

  function activityForm(save) {
    const editor = document.createElement("form");
    function field(tag, name) {
      const wrapper = document.createElement("label"), input = document.createElement(tag);
      input.name = name;
      input.className = "ctl";
      if (tag === "select") input.setAttribute("aria-label", label(name));
      else wrapper.append(label(name));
      wrapper.append(input);
      editor.append(wrapper);
      return input;
    }
    const kind = field("select", "activity");
    for (const key of ["sent", "reply", "follow_up"]) kind.add(new Option(label(key), key));
    const day = field("input", "day"), note = field("textarea", "note");
    note.maxLength = 1000;
    day.type = "date";
    day.required = true;
    const updateLimit = () => limitDay(day, kind.value === "follow_up");
    kind.addEventListener("change", updateLimit);
    day.addEventListener("input", updateLimit);
    updateLimit();
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.className = "ctl";
    submit.textContent = label("record");
    editor.append(submit);
    editor.addEventListener("submit", event => {
      event.preventDefault();
      save({event: {kind: kind.value, day: day.value, note: note.value}});
    });
    return editor;
  }

  function activityPanel(id) {
    const section = document.createElement("details"), title = document.createElement("summary");
    section.className = "submission-activity";
    title.textContent = label("activity");
    section.append(title);
    const list = document.createElement("div"), hint = document.createElement("p");
    hint.textContent = label("manual");
    hint.className = "ctl-note";
    function row(event) {
      const item = document.createElement("details"), heading = document.createElement("summary");
      heading.textContent = displayDay(event.day) + " · " + label(event.kind);
      const note = document.createElement("p");
      note.textContent = event.note;
      item.append(heading, note, button("remove", () => update({remove: event.id})));
      return item;
    }
    let editor;
    function update(change) {
      return run(async () => {
        const data = await request({action: "activity", id, ...change});
        if (!current()) return;
        list.replaceChildren(...data.events.map(row));
        if (!editor) {
          editor = activityForm(update);
          section.append(hint, list, editor);
        }
        if (change.event) {
          editor.elements.day.value = "";
          editor.elements.note.value = "";
        }
      });
    }
    section.addEventListener("toggle", () => {
      if (section.open && !editor) update({});
    });
    return section;
  }

  function receipt(entry, selected) {
    if (entry.unavailable) {
      const problem = document.createElement("p");
      problem.textContent = label("error");
      return problem;
    }
    const details = document.createElement("details"), summary = document.createElement("summary");
    const plan = entry.requirements;
    const date = new Date(entry.prepared).toLocaleString(document.documentElement.lang, {
      dateStyle: "medium", timeStyle: "short",
    });
    summary.textContent = plan.recipient + " · " + date;
    details.open = selected;
    const info = document.createElement("p");
    info.className = "ctl-note";
    info.textContent = [ui.uiLabel("manuscript_pdf_sample_pages") + " · " + plan.pages,
      plan.requested_pages && label("requested") + " · " + plan.requested_pages,
      plan.exact_pages && label("exact"),
      plan.synopsis_required && label("required"), entry.source_sha256 !== revision && label("changed"),
      entry.project_token !== project && label("settings"), plan.instructions,
      plan.source, plan.checked_on && label("checked_on") + " " + displayDay(plan.checked_on)].filter(Boolean).join(" · ");
    const actions = document.createElement("div");
    actions.className = "manuscript-pdf-actions";
    if (navigator.pdfViewerEnabled) {
      const view = document.createElement("button");
      view.type = "button";
      view.className = "ctl";
      view.textContent = ui.uiLabel("publication_preview");
      view.addEventListener("click", () => preview(entry, view));
      actions.append(view);
    }
    for (const part of documents(entry)) actions.append(download(entry, part));
    actions.append(button("reuse", () => {
      recipient.value = plan.recipient;
      instructions.value = plan.instructions;
      source.value = plan.source || "";
      checked.value = plan.checked_on || "";
      limitDay(checked, false);
      provenance.open = Boolean(source.value || checked.value);
      count.value = plan.pages;
      requested.value = plan.requested_pages || "";
      exact.checked = Boolean(plan.exact_pages);
      guidelines.open = Boolean(plan.requested_pages);
      checkLength();
      resetBio();
      required.checked = plan.synopsis_required;
      recipient.focus();
    }));
    details.append(summary, info, actions, activityPanel(entry.id));
    return details;
  }

  async function refresh(selected) {
    const data = await request({action: "history"});
    if (!current()) return;
    history.replaceChildren(...data.entries.map(entry => receipt(entry, selected === entry.id)));
    if (data.more) history.append(label("more"));
  }

  function copySampleCount() {
    const sample = document.getElementById("pdf-sample-pages");
    if (!count.value && sample && !sample.disabled) count.value = sample.value;
  }
  const source = byId("source"), checked = byId("checked"), provenance = byId("provenance");
  limitDay(checked, false);
  checked.addEventListener("input", () => limitDay(checked, false));
  checked.addEventListener("invalid", () => { provenance.open = true; });
  function checkLength() {
    requested.required = exact.checked;
    const different = requested.value && count.value && requested.valueAsNumber !== count.valueAsNumber;
    const mismatch = different && exact.checked;
    count.setCustomValidity(mismatch ? label("mismatch") : "");
    byId("length").textContent = different ? label(mismatch ? "mismatch" : "advisory") : "";
  }
  function toggleBio() {
    byId("bio-field").hidden = !includeBio.checked;
    bio.required = includeBio.checked;
  }
  function resetBio() {
    includeBio.checked = false;
    toggleBio();
  }
  recipient.addEventListener("input", resetBio);
  includeBio.addEventListener("change", toggleBio);
  requested.addEventListener("invalid", () => { guidelines.open = true; });
  requested.addEventListener("change", () => {
    if (!count.value) count.value = requested.value;
    checkLength();
  });
  for (const field of [count, requested, exact]) field.addEventListener("input", checkLength);
  panel.hidden = false;
  panel.querySelector("summary").addEventListener("click", () => {
    if (!panel.open) copySampleCount();
    checkLength();
  });
  panel.addEventListener("toggle", () => {
    if (panel.open) run(() => refresh());
  });
  form.addEventListener("submit", event => {
    event.preventDefault();
    if (required.checked && !synopsis.value.trim()) {
      ui.setStatus(status, label("missing"), "err");
      synopsis.focus();
      return;
    }
    const requirements = {recipient: recipient.value, pages: count.valueAsNumber,
      requested_pages: requested.value ? requested.valueAsNumber : null, exact_pages: exact.checked,
      source: source.value, checked_on: checked.value || null,
      instructions: instructions.value, synopsis_required: required.checked};
    run(async () => {
      const result = await request({action: "prepare", source_sha256: revision, requirements,
        bio: includeBio.checked ? bio.value : null,
        synopsis: synopsis.value.trim() ? synopsis.value : null});
      await refresh(result.id);
      return label("prepared");
    });
  });
})();
