/** Back up the current saved manuscript only after an explicit selection. */
(function initProjectBackup() {
  "use strict";
  const overview = document.getElementById("project-overview");
  if (window.LixitySite.readOnly) return;
  const ui = window.LixityComponents;
  const label = key => ui.uiLabel("backup_" + key);
  function node(tag, text, style) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (style) item.className = style;
    return item;
  }

  function receiptDetails(result) {
    const details = [
      ["proof_count", result.edition_proof_count], ["task_count", result.edition_task_count],
      ["submissions", result.submission_count], ["recovery", result.recovery_count],
    ].flatMap(([key, count]) => Number.isInteger(count) ? [label(key) + " (" + count + ")"] : []);
    if (!Object.hasOwn(result, "submission_count")) details.push(label("submissions_excluded"));
    return details;
  }

  function destination() {
    const group = node("div", "", "form-group");
    const field = node("label", label("parent"), "form-label");
    const input = node("input", "", "ctl");
    input.type = "text";
    input.autocomplete = "off";
    input.placeholder = label("automatic");
    input.addEventListener("keydown", event => {
      if (event.key === "Enter") event.preventDefault();
    });
    field.append(input);
    group.append(field);
    if (typeof window.lixityDesktop?.pickProjectDirectory === "function") {
      const choose = node("button", ui.uiLabel("wizard_choose_action"), "ctl");
      choose.type = "button";
      choose.addEventListener("click", async () => {
        choose.disabled = true;
        try {
          const picked = await window.lixityDesktop.pickProjectDirectory();
          if (picked?.path && !input.disabled) input.value = picked.path;
        } catch (error) {
          input.focus();
        } finally {
          choose.disabled = false;
        }
      });
      group.append(choose);
    }
    return {group, input};
  }

  function restorePanel() {
    const source = document.getElementById("open-proj-path");
    const form = document.getElementById("form-project-open");
    if (!source || !form) return;
    const panel = node("details", "", "project-restore settings-advanced");
    const target = destination();
    const restore = node("button", label("restore"), "ctl");
    restore.type = "button";
    const status = node("p", "", "ctl-note");
    status.setAttribute("role", "status");
    panel.append(node("summary", label("restore_title")), node("p", label("restore_hint"), "ctl-note"),
      target.group, restore, status);
    document.getElementById("open-project-chooser").after(panel);
    const open = document.getElementById("btn-submit-open-project");
    const choose = document.getElementById("open-proj-choose");
    const feedback = document.getElementById("open-project-status");
    const dialog = form.closest("dialog");
    let generation = 0;
    dialog.addEventListener("close", () => {
      generation++;
      status.textContent = "";
      target.input.value = "";
      panel.open = false;
    });
    restore.addEventListener("click", async () => {
      const path = source.value.trim();
      if (restore.disabled || open.disabled) return;
      if (!path) {
        source.focus();
        source.reportValidity();
        return;
      }
      const request = generation;
      const api = (document.body.dataset.api || "/api").replace(/\/$/, "");
      const controls = [restore, source, target.input, open, choose];
      controls.forEach(control => { control.disabled = true; });
      feedback.hidden = true;
      ui.setStatus(status, ui.uiLabel("editor_loading"), "");
      try {
        const response = await ui.request(api + "/project-restore", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({path, parent: target.input.value.trim()}),
        });
        const result = await response.json();
        if (generation !== request) return;
        if (!response.ok || !result.ok || !result.output) throw new Error("Restore failed");
        ui.setStatus(status, [...receiptDetails(result), label("restored") + " " + result.output].join(" · "), "ok");
        if (source.value.trim() === path) {
          source.value = result.output;
          source.dataset.restoredRoot = result.output;
          source.dataset.restoredEdition = result.edition || "";
          open.disabled = false;
          open.focus({preventScroll: true});
          status.scrollIntoView({block: "center"});
        }
      } catch (error) {
        if (generation === request) ui.setStatus(status, label("restore_failed"), "err");
      } finally {
        controls.forEach(control => { control.disabled = false; });
      }
    });
  }

  restorePanel();
  if (!overview || !document.body.dataset.manuscriptSourceSha256) return;
  const target = destination();
  const panel = node("details", "", "settings-advanced project-backup");
  const controls = node("div", "", "settings-grid");
  const fields = ["settings", "edition_proofs", "submissions", "recovery"].map(key => {
    const row = node("label", "", "form-checkbox");
    const box = node("input");
    box.type = "checkbox";
    box.name = key;
    row.append(box, " " + label(key));
    controls.append(row);
    return box;
  });
  const button = node("button", label("create"), "ctl primary");
  button.type = "button";
  const status = node("p", "", "ctl-note");
  status.setAttribute("role", "status");
  const output = node("p", "", "ctl-note");
  output.hidden = true;
  output.tabIndex = 0;
  panel.append(node("summary", label("title")), node("p", label("scope"), "ctl-note"),
    controls, target.group, button, status, output);
  overview.after(panel);

  button.addEventListener("click", async () => {
    if (button.disabled) return;
    const context = document.body.dataset;
    const selection = Object.fromEntries(fields.map(box => [box.name, box.checked]));
    const api = (context.api || "/api").replace(/\/$/, "");
    const token = context.manuscriptProjectToken;
    const revision = context.manuscriptSourceSha256;
    const current = () => panel.isConnected && context.manuscriptProjectToken === token &&
      context.manuscriptSourceSha256 === revision;
    output.hidden = true;
    output.textContent = "";
    target.input.disabled = button.disabled = true;
    fields.forEach(box => { box.disabled = true; });
    ui.setStatus(status, ui.uiLabel("editor_loading"), "");
    try {
      const response = await ui.request(api + "/project-backup", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({...selection, parent: target.input.value.trim(), project_token: token, source_sha256: revision}),
      });
      const result = await response.json();
      if (!current() || response.status === 409) {
        ui.setStatus(status, label("stale"), "err");
        return;
      }
      if (!response.ok || !result.ok || !result.output) throw new Error("Backup failed");
      output.textContent = result.output;
      output.hidden = false;
      ui.setStatus(status, [...receiptDetails(result), label("location")].join(" · "), "ok");
    } catch (error) {
      ui.setStatus(status, label("failed"), "err");
    } finally {
      target.input.disabled = button.disabled = false;
      fields.forEach(box => { box.disabled = false; });
    }
  });
})();
