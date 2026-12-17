/** Back up the current saved manuscript only after an explicit selection. */
(function initProjectBackup() {
  "use strict";
  const overview = document.getElementById("project-overview");
  if (!overview || window.LixitySite.readOnly || !document.body.dataset.manuscriptSourceSha256) return;
  const ui = window.LixityComponents;
  const label = key => ui.uiLabel("backup_" + key);
  function node(tag, text, style) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (style) item.className = style;
    return item;
  }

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
    controls, button, status, output);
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
    button.disabled = true;
    fields.forEach(box => { box.disabled = true; });
    ui.setStatus(status, ui.uiLabel("editor_loading"), "");
    try {
      const response = await ui.request(api + "/project-backup", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({...selection, project_token: token, source_sha256: revision}),
      });
      const result = await response.json();
      if (!current() || response.status === 409) {
        ui.setStatus(status, label("stale"), "err");
        return;
      }
      if (!response.ok || !result.ok || !result.output) throw new Error("Backup failed");
      output.textContent = result.output;
      output.hidden = false;
      const counts = [
        ["edition_proofs", result.edition_proof_count], ["submissions", result.submission_count],
        ["recovery", result.recovery_count],
      ].flatMap(([key, count]) => Number.isInteger(count) ? [label(key) + " (" + count + ")"] : []);
      ui.setStatus(status, [...counts, label("location")].join(" · "), "ok");
    } catch (error) {
      ui.setStatus(status, label("failed"), "err");
    } finally {
      button.disabled = false;
      fields.forEach(box => { box.disabled = false; });
    }
  });
})();
