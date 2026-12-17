/** Prepare local PDFs only on request. The private receipt never travels with a PDF. */
(function initSubmission() {
  "use strict";
  const byId = name => document.getElementById("submission-" + name);
  const panel = document.getElementById("submission");
  if (!panel) return;
  const form = byId("form"), status = byId("status"), history = byId("history");
  const recipient = byId("recipient"), count = byId("pages"), instructions = byId("instructions");
  const required = byId("required"), synopsis = byId("synopsis");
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
    const controls = panel.querySelectorAll("button, input, textarea");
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

  function download(entry, part) {
    return button(part, () => run(async () => {
      const blob = await request({action: "download", id: entry.id, part});
      if (!current()) return;
      const result = await ui.downloadBlob(blob, part + "-" + entry.id.slice(0, 12) + ".pdf");
      if (typeof result === "string") return ui.uiLabel("manuscript_pdf_success");
    }));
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
      plan.synopsis_required && label("required"), entry.source_sha256 !== revision && label("changed"),
      entry.project_token !== project && label("settings"), plan.instructions].filter(Boolean).join(" · ");
    const actions = document.createElement("div");
    actions.className = "manuscript-pdf-actions";
    actions.append(download(entry, "sample"));
    if (entry.synopsis_sha256) actions.append(download(entry, "synopsis"));
    actions.append(button("reuse", () => {
      recipient.value = plan.recipient;
      instructions.value = plan.instructions;
      count.value = plan.pages;
      required.checked = plan.synopsis_required;
      recipient.focus();
    }));
    details.append(summary, info, actions);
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
  panel.hidden = false;
  panel.querySelector("summary").addEventListener("click", () => {
    if (!panel.open) copySampleCount();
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
      instructions: instructions.value, synopsis_required: required.checked};
    run(async () => {
      const result = await request({action: "prepare", source_sha256: revision, requirements,
        synopsis: synopsis.value.trim() ? synopsis.value : null});
      await refresh(result.id);
      return label("prepared");
    });
  });
})();
