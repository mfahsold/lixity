// The chapter overview is a snapshot of the saved text. Never preload project records.
(function () {
  "use strict";
  if (window.LixitySite.readOnly) return;
  const label = key => uiLabel("brief_" + key);
  function add(parent, tag, value, style) {
    const node = document.createElement(tag);
    if (value) node.textContent = value;
    if (style) node.className = style;
    parent.append(node);
    return node;
  }
  function button(parent, title, action) {
    const el = add(parent, "button", title, "ctl ctl-sm");
    el.type = "button";
    el.onclick = action;
    return el;
  }
  function note(parent, text) { add(parent, "p", text, "ctl-note"); }
  function warning(parent, text) { add(parent, "p", text, "brief-warning"); }

  function group(sections, name, rows, render, empty, unplaced) {
    const section = add(sections, "section");
    add(section, "h3", label(name) + (rows ? " · " + rows.length : ""));
    if (!rows) { warning(section, label("unavailable")); return; }
    if (!rows.length) note(section, empty || label("empty"));
    if (unplaced) warning(section, uiFormat("brief_unplaced", {total: unplaced}));
    let shown = 0;
    function more() {
      for (const item of rows.slice(shown, shown + 8)) {
        render(add(section, "div", "", "brief-entry"), item);
        shown++;
      }
      if (shown < rows.length) {
        const next = button(section, uiLabel("research_show_more"), () => { next.remove(); more(); });
      }
    }
    more();
  }

  function locationName(link, side) {
    const first = link[side + "_paragraph"];
    const end = link[side + "_end"];
    const title = link[side + "_title"] || uiLabel("reading_chapter") + " " + (link[side] ?? "–");
    if (!first) return title;
    return title + " § " + first + (end > first ? "–" + end : "");
  }

  function translation(entry, pair, openAssignment) {
    add(entry, "strong", pair.edition);
    if (!pair.available) { warning(entry, label("unavailable")); return; }
    if (pair.unplaced) warning(entry, uiFormat("brief_unplaced", {total: pair.unplaced}));
    if (pair.unassigned) note(entry, label("unassigned") + " · " + pair.unassigned);
    for (const link of pair.links) {
      const name = locationName(link, "source") + " → " + locationName(link, "target");
      const text = uiLabel("edition_review_" + link.state);
      if (link.state === "reviewed") note(entry, text);
      else warning(entry, text);
      if (link.decision === "independent") note(entry, uiLabel("edition_review_previous_independent"));
      if (window.LixityEditionReview) button(entry, name, () =>
        openAssignment({source: pair.source, target: pair.target, id: link.id}));
      else note(entry, name);
    }
  }
  function render(sections, data, {chapterName, passage, connected, openAssignment}) {
    function decision(entry, row) {
      const title = uiLabel("trace_approval_" + row.kind);
      add(entry, "strong", title);
      if (row.state === "context") warning(entry, uiFormat("manuscript_link_chapter_changed", {
        previous: row.chapter, current: chapterName(data.chapter)
      }));
      else if (row.state === "moved") note(entry, uiLabel("trace_queue_moved"));
      else if (row.state !== "current") warning(entry, uiLabel("trace_queue_" + row.state));
      if (row.reason) add(entry, "p", row.reason);
      passage(entry, row, title);
    }
    function claim(entry, row) {
      add(entry, "strong", row.title);
      if (row.withdrawn) warning(entry, uiLabel("manuscript_link_claim_withdrawn"));
      else add(entry, "p", row.statement);
      if (!row.withdrawn && row.pinned_revision !== row.revision) {
        warning(entry, uiLabel("manuscript_link_claim_changed") + " · " + row.pinned_revision + " → " + row.revision);
        const previous = add(entry, "details");
        add(previous, "summary", label("previous") + " · " + row.pinned_title);
        add(previous, "p", row.pinned_statement);
      }
      if (row.flags.includes("chapter_changed")) warning(entry, uiFormat("manuscript_link_chapter_changed", {
        previous: row.previous_chapter, current: chapterName(data.chapter)
      }));
      if (!row.hit || row.flags.includes("anchor_adjusted")) warning(entry, uiLabel("trace_recheck"));
      passage(entry, row, row.title);
      connected(entry, row.other_chapters);
    }
    function relation(entry, row) {
      add(entry, "strong", row.from_claim.title + " · " + uiLabel("research_relation_" + row.relation) + " · " + row.to_claim.title);
      if (row.review_needed) warning(entry, uiLabel("trace_recheck"));
      if (row.rationale) add(entry, "p", row.rationale);
      connected(entry, [...new Set([...row.from_claim.chapters, ...row.to_claim.chapters])]);
    }
    group(sections, "decisions", data.decisions.items, decision, "", data.decisions.unplaced);
    group(sections, "claims", data.research.claims, claim, "", data.research.unplaced);
    if (data.research.relations?.length) group(sections, "relations", data.research.relations, relation);
    group(sections, "translations", data.translations.pairs, (entry, pair) =>
      translation(entry, pair, openAssignment), label("not_linked"));
    if (data.neighbours.length) {
      add(sections, "h3", label("neighbours"));
      connected(sections, data.neighbours.map(item => item.chapter));
    }
  }

  function createDialog() {
    const dialog = add(document.body, "dialog", "", "lixity-modal chapter-brief");
    dialog.setAttribute("aria-labelledby", "brief-heading");
    const card = add(dialog, "div", "", "modal-card");
    const header = add(card, "div", "", "modal-header");
    add(header, "h2", label("title")).id = "brief-heading";
    button(header, uiLabel("modal_close"), () => dialog.close());
    const body = add(card, "div", "", "modal-body");
    const nav = add(body, "div", "", "brief-nav");
    const picker = add(nav, "select", "", "ctl");
    picker.setAttribute("aria-label", uiLabel("reading_chapter"));
    const chapterPicker = document.getElementById("reader-chapter");
    for (const option of chapterPicker.options) {
      const n = option.dataset.chapterNumber;
      if (n) picker.add(new Option(option.textContent.trim() === n + "." ?
        uiLabel("reading_chapter") + " " + n : option.textContent, n));
    }
    const status = add(body, "p", "", "ctl-note");
    status.setAttribute("role", "status");
    const sections = add(body, "div");
    return {dialog, body, nav, picker, status, sections};
  }

  function openBrief(opener) {
    const context = document.body.dataset;
    const token = context.manuscriptProjectToken;
    const researchToken = researchContextToken();
    const digest = context.manuscriptSourceSha256;
    const {dialog, body, nav, picker, status, sections} = createDialog();
    let request = 0;
    const current = () => dialog.open && opener.isConnected &&
      researchToken === researchContextToken() && token === context.manuscriptProjectToken && digest === context.manuscriptSourceSha256;
    const chapterName = n => Array.from(picker.options).find(o => o.value === String(n))?.textContent ||
      uiLabel("reading_chapter") + " " + n;

    function passage(container, row, title) {
      add(container, "blockquote", row.quote);
      if (!row.hit) return;
      button(container, uiLabel("triage_read") + " · " + row.line, () => {
        if (!current()) { dialog.close(); return; }
        dialog.close();
        if (!window.LixityReadRanges(title, [[...row.hit, row.quote]], 0, opener)) {
          dialog.showModal();
          status.textContent = uiLabel("evidence_unavailable");
        }
      });
    }
    function connected(container, numbers) {
      if (!numbers.length) return;
      const links = add(container, "div", "", "brief-nav");
      for (const n of numbers) button(links, chapterName(n), () => load(n));
    }
    function openAssignment(pair) {
      if (!current()) { status.textContent = uiLabel("evidence_unavailable"); return; }
      dialog.close();
      window.LixityEditionReview.openAssignment(pair);
    }
    async function load(chapter) {
      const id = ++request;
      if (!Array.from(picker.options).some(option => option.value === String(chapter)))
        picker.add(new Option(chapterName(chapter), String(chapter)));
      picker.value = String(chapter);
      sections.replaceChildren();
      body.scrollTop = 0;
      status.textContent = uiLabel("triage_loading");
      try {
        const params = new URLSearchParams({project_token: token, research_token: researchToken, chapter: String(chapter)});
        const response = await window.LixityComponents.request(context.api + "/chapter-brief?" + params, {cache:"no-store"});
        const data = await response.json();
        if (!current() || id !== request) return;
        if (response.status === 409) { status.textContent = uiLabel("settings_stale_context"); return; }
        if (!response.ok || !data.ok || data.schema_version !== "lixity-chapter-brief/1" ||
            data.source_sha256 !== digest || data.chapter !== chapter) throw new Error();
        status.textContent = label("saved");
        render(sections, data, {chapterName, passage, connected, openAssignment});
      } catch {
        if (current() && id === request) {
          sections.replaceChildren();
          status.textContent = label("unavailable");
        }
      }
    }
    button(nav, uiLabel("project_structure_refresh"), () => load(Number(picker.value)));
    picker.onchange = () => load(Number(picker.value));
    const observer = new MutationObserver(() => { if (!current()) dialog.close(); });
    observer.observe(document.body, {attributes:true, attributeFilter:["data-manuscript-project-token","data-manuscript-source-sha256"]});
    const researchPanel = document.getElementById("research-manager");
    if (researchPanel) observer.observe(researchPanel, {attributes:true, attributeFilter:["data-research-token"]});
    dialog.onclose = () => { if (!dialog.open) { observer.disconnect(); dialog.remove(); } };
    dialog.showModal();
    load(Number(opener.dataset.chapterBrief));
  }
  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-chapter-brief]");
    if (trigger && !document.querySelector(".chapter-brief")) openBrief(trigger);
  });
})();
