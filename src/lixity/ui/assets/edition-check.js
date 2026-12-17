/** Local file inspection and optional project proof receipts. No upload, conversion or certification. */
(function initEditionCheck() {
  "use strict";
  const overview = document.getElementById("project-overview");
  if (!overview || window.LixitySite.readOnly) return;
  const settings = document.getElementById("settings-form");
  const ui = window.LixityComponents;
  const label = key => ui.uiLabel("edition_check_" + key);
  const formats = {
    interior: ".pdf", jacket: ".pdf", ebook: ".epub", cover: ".jpeg,.jpg,.png",
  };

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  async function matches(file, role) {
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!formats[role].split(",").includes(extension)) return false;
    const bytes = new Uint8Array(await file.slice(0, 58).arrayBuffer());
    const starts = (...prefix) => prefix.every((byte, index) => bytes[index] === byte);
    if (role === "cover") {
      return extension === ".png" ? starts(137, 80, 78, 71, 13, 10, 26, 10) : starts(255, 216, 255);
    }
    const header = String.fromCharCode(...bytes);
    if (role !== "ebook") return header.startsWith("%PDF-");
    // EPUB 3.3 §4.3. The first ZIP member is the uncompressed mimetype file.
    if (bytes.length < 58 || !starts(80, 75, 3, 4)) return false;
    const zip = new DataView(bytes.buffer);
    return !(bytes[6] & 1) && zip.getUint16(8, true) === 0 &&
      zip.getUint16(26, true) === 8 && zip.getUint16(28, true) === 0 &&
      header.slice(30) === "mimetypeapplication/epub+zip";
  }

  async function identical(a, b, current) {
    if (a.size !== b.size) return false;
    const chunk = 1024 * 1024;
    for (let offset = 0; offset < a.size; offset += chunk) {
      if (!current()) return false;
      const [left, right] = await Promise.all([a, b].map(file => file.slice(offset, offset + chunk).arrayBuffer()));
      const other = new Uint8Array(right);
      if (!new Uint8Array(left).every((byte, index) => byte === other[index])) return false;
    }
    return true;
  }

  async function fingerprint(file) {
    const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
  }

  function proofAction(kind, fields, confirm, status) {
    const button = element("button", label("lookup"), "ctl");
    button.type = "button";
    button.hidden = true;
    confirm.addEventListener("change", () => {
      button.textContent = label(confirm.checked ? "save" : "lookup");
      status.textContent = confirm.checked ? label("next_" + kind) : "";
    });
    button.addEventListener("click", async () => {
      const [book, cover] = fields.map(field => field.files[0]);
      const save = confirm.checked;
      const project = document.body.dataset.manuscriptProjectToken;
      const source = document.body.dataset.manuscriptSourceSha256;
      const current = () => button.isConnected && fields[0].files[0] === book && fields[1].files[0] === cover &&
        project === document.body.dataset.manuscriptProjectToken && source === document.body.dataset.manuscriptSourceSha256;
      if (Math.max(book.size, cover.size) > 64 * 1024 * 1024) {
        status.textContent = label("limit");
        return;
      }
      button.disabled = confirm.disabled = true;
      status.textContent = ui.uiLabel("editor_loading");
      try {
        const book_sha256 = await fingerprint(book);
        if (!current()) return;
        const cover_sha256 = await fingerprint(cover);
        if (!current()) return;
        const response = await ui.request(document.getElementById("submission-form").action, {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({action: save ? "proof_save" : "proof_lookup", project_token: project,
            proof: {kind, source_sha256: source, book_sha256, cover_sha256}}),
        });
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error("Proof request failed");
        if (current()) status.textContent = label(result.found ? "found" : "absent");
      } catch (error) {
        if (current()) status.textContent = label("failed");
      } finally {
        if (button.isConnected) button.disabled = confirm.disabled = false;
      }
    });
    return button;
  }

  function edition(kind, roles, publication) {
    const section = element("section"), heading = element("h3", label(kind));
    const grid = element("div", "", "settings-grid");
    const isbn = publication["isbn_" + kind];
    if (isbn) heading.append(" · ISBN " + isbn);
    const status = element("p", label("missing"), "ctl-note");
    status.setAttribute("role", "status");
    const proof = element("label"), confirm = element("input");
    confirm.type = "checkbox";
    proof.append(confirm, " " + label("proof_" + kind));
    proof.hidden = true;
    const reset = element("button", label("reset"), "ctl");
    reset.type = "button";
    reset.hidden = true;
    let revision = 0;
    const fields = roles.map(role => {
      const field = element("label", label(role), "setting-field");
      const input = element("input", "", "ctl");
      input.type = "file";
      input.accept = formats[role];
      input.dataset.editionFile = role;
      input.addEventListener("change", check);
      field.append(input);
      grid.append(field);
      return input;
    });
    const action = proofAction(kind, fields, confirm, status);
    async function check() {
      const token = ++revision;
      const current = () => token === revision && section.isConnected;
      const files = fields.map(field => field.files[0]);
      confirm.checked = false;
      action.hidden = true;
      action.textContent = label("lookup");
      proof.hidden = true;
      reset.hidden = !files.some(Boolean);
      status.textContent = reset.hidden ? label("missing") : ui.uiLabel("editor_loading");
      try {
        for (const [index, file] of files.entries()) {
          if (!file) continue;
          const valid = await matches(file, roles[index]);
          if (!current()) return;
          if (!valid) {
            status.textContent = label(roles[index]) + " · " + label("mismatch");
            return;
          }
        }
        if (!files.every(Boolean)) {
          status.textContent = label("missing");
          return;
        }
        const same = kind === "print" && await identical(files[0], files[1], current);
        if (!current()) return;
        status.textContent = same ? label("duplicate") : "";
        action.hidden = proof.hidden = same;
      } catch (error) {
        if (current()) status.textContent = label("unreadable");
      }
    }
    reset.addEventListener("click", () => {
      fields.forEach(field => { field.value = ""; });
      check();
      fields[0].focus();
    });
    section.append(heading, grid, proof, status, action, reset);
    return section;
  }

  const panel = element("details", "", "settings-advanced edition-check");
  const sections = element("div");
  function resetEditions() {
    const publication = JSON.parse(settings?.dataset.publicationInitial || "{}");
    sections.replaceChildren(edition("print", ["interior", "jacket"], publication),
      edition("digital", ["ebook", "cover"], publication));
  }
  panel.append(element("summary", label("title")), element("p", label("scope"), "ctl-note"), sections);
  overview.after(panel);
  resetEditions();
  const context = new MutationObserver(resetEditions);
  context.observe(document.body, {attributeFilter: ["data-manuscript-source-sha256"]});
  if (settings) context.observe(settings, {attributeFilter: [
    "data-publication-initial", "data-title-initial", "data-author-initial",
  ]});
})();
