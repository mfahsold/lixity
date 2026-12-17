/** Session-only file inspection. No upload, conversion or certification. */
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
    async function check() {
      const token = ++revision;
      const current = () => token === revision && section.isConnected;
      const files = fields.map(field => field.files[0]);
      confirm.checked = false;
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
        proof.hidden = same;
      } catch (error) {
        if (current()) status.textContent = label("unreadable");
      }
    }
    confirm.addEventListener("change", () => {
      status.textContent = confirm.checked ? label("next_" + kind) : "";
    });
    reset.addEventListener("click", () => {
      fields.forEach(field => { field.value = ""; });
      check();
      fields[0].focus();
    });
    section.append(heading, grid, proof, status, reset);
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
