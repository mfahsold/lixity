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

  async function reviewRequest(project, payload) {
    const response = await ui.request(document.getElementById("submission-form").action, {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...payload, project_token: project}),
    });
    const data = await response.json();
    if (!response.ok || !data.ok) throw new Error("Proof request failed");
    return data;
  }

  async function loadTasks(section, kind, proof) {
    const group = section.querySelector(".edition-tasks");
    const project = document.body.dataset.manuscriptProjectToken;
    const review = {kind, source_sha256: document.body.dataset.manuscriptSourceSha256, proof};
    const notice = element("p", ui.uiLabel("editor_loading"), "ctl-note");
    notice.setAttribute("role", "status");
    group.replaceChildren(notice);
    group.hidden = false;
    try {
      const result = await reviewRequest(project, {action:"proof_tasks", review});
      if (!notice.isConnected) return;
      const boxes = new Map();
      const heading = element("legend");
      group.prepend(heading);
      function display(tasks) {
        let done = 0;
        boxes.forEach((box, task) => {
          box.checked = tasks[task];
          if (box.checked) done++;
        });
        heading.textContent = label("tasks") + " · " + done + "/" + boxes.size;
        notice.textContent = done === boxes.size ? label("complete") : label("local");
      }
      for (const task of Object.keys(result.tasks)) {
        const row = element("label", "", "form-checkbox");
        const box = element("input");
        box.type = "checkbox";
        box.dataset.editionTask = task;
        boxes.set(task, box);
        row.append(box, " " + label("task_" + task));
        notice.before(row);
        box.addEventListener("change", async () => {
          const change = {receipt_id:result.receipt_id, task, done:box.checked};
          group.disabled = true;
          notice.textContent = ui.uiLabel("editor_loading");
          try {
            const updated = await reviewRequest(project, {action:"proof_tasks", review:{...review, change}});
            if (notice.isConnected) display(updated.tasks);
          } catch (error) {
            box.checked = !change.done;
            notice.textContent = label("task_failed");
          } finally {
            group.disabled = false;
            if (notice.isConnected && document.activeElement === document.body) box.focus({preventScroll:true});
          }
        });
      }
      display(result.tasks);
    } catch (error) {
      notice.textContent = label("failed");
    }
  }

  let summaryRequest = 0;
  async function refreshReviews() {
    const request = ++summaryRequest;
    const project = document.body.dataset.manuscriptProjectToken;
    const source = document.body.dataset.manuscriptSourceSha256;
    const notes = sections.querySelectorAll("[data-reviewed-edition]");
    notes.forEach(note => {
      note.hidden = true;
      const section = note.closest("section");
      if (!Array.from(section.querySelectorAll("input[type=file]")).some(input => input.files.length)) {
        const tasks = section.querySelector(".edition-tasks");
        tasks.replaceChildren();
        tasks.hidden = true;
      }
    });
    if (!panel.open || !source || !project) return;
    const current = () => request === summaryRequest && panel.open &&
      project === document.body.dataset.manuscriptProjectToken && source === document.body.dataset.manuscriptSourceSha256;
    try {
      const result = await reviewRequest(project, {action:"proof_summary", source_sha256:source});
      if (!current()) return;
      notes.forEach(note => {
        const summary = result[note.dataset.reviewedEdition];
        const text = [];
        if (summary.pairs) text.push(label("pairs") + " " + summary.pairs + ".");
        const section = note.closest("section");
        if (summary.pairs === 1 &&
            !Array.from(section.querySelectorAll("input[type=file]")).some(input => input.files.length)) {
          void loadTasks(section, note.dataset.reviewedEdition);
        }
        if (summary.pairs > 1) text.push(label("select_pair"));
        if (summary.other_context) text.push(label("earlier"));
        note.textContent = text.join(" ");
        note.hidden = !text.length;
      });
    } catch (error) {
      if (current()) {
        notes[0].textContent = label("failed");
        notes[0].hidden = false;
      }
    }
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
        const proof = {kind, source_sha256: source, book_sha256, cover_sha256};
        const result = await reviewRequest(project, {
          action: save ? "proof_save" : "proof_compare",
          proof,
        });
        if (save && result.found) void refreshReviews();
        if (!current()) return;
        const match = result.found ? "exact" : result.match;
        if (match === "exact") void loadTasks(button.closest("section"), kind, proof);
        status.textContent = match === "exact" ? label("found") + " " + label("next_" + kind) :
          label(match === "none" ? "absent" : match);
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
    const tasks = element("fieldset", "", "edition-tasks");
    tasks.hidden = true;
    const action = proofAction(kind, fields, confirm, status);
    async function check() {
      const token = ++revision;
      const current = () => token === revision && section.isConnected;
      const files = fields.map(field => field.files[0]);
      tasks.hidden = true;
      tasks.replaceChildren();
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
      void refreshReviews();
      fields[0].focus();
    });
    const reviewed = element("p", "", "ctl-note");
    reviewed.dataset.reviewedEdition = kind;
    reviewed.hidden = true;
    section.append(heading, reviewed, grid, proof, status, action, reset, tasks);
    return section;
  }

  const panel = element("details", "", "settings-advanced edition-check");
  const sections = element("div");
  function resetEditions() {
    const publication = JSON.parse(settings?.dataset.publicationInitial || "{}");
    sections.replaceChildren(edition("print", ["interior", "jacket"], publication),
      edition("digital", ["ebook", "cover"], publication));
    void refreshReviews();
  }
  panel.append(element("summary", label("title")), element("p", label("scope"), "ctl-note"), sections);
  panel.addEventListener("toggle", refreshReviews);
  overview.after(panel);
  resetEditions();
  const context = new MutationObserver(changes => {
    if (changes.some(change => change.oldValue !== change.target.getAttribute(change.attributeName))) {
      resetEditions();
    }
  });
  context.observe(document.body, {attributeOldValue: true, attributeFilter: [
    "data-manuscript-source-sha256", "data-manuscript-project-token",
  ]});
  if (settings) context.observe(settings, {attributeOldValue: true, attributeFilter: [
    "data-publication-initial", "data-title-initial", "data-author-initial",
  ]});
})();
