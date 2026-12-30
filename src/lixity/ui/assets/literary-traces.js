// Open only on demand. No draft or historical prose is sent by the reader.
(function () {
  "use strict";
  const flags = document.getElementById("flags");
  const token = document.body.dataset.manuscriptProjectToken;
  if (!token || flags?.dataset.reviewCapable !== "true" || window.LixitySite.readOnly) return;
  const locale = document.documentElement.lang || "en";
  const label = key => uiLabel("trace_" + key);
  const number = (value, digits = 1) => Number.isFinite(value) ?
    value.toLocaleString(locale, {maximumFractionDigits: digits}) : "—";
  function difference(value, digits) {
    if (!Number.isFinite(value)) return "—";
    const step = 10 ** -digits;
    if (value && Math.abs(value) < step) return (value > 0 ? "< +" : "> −") + number(step, digits);
    return (value > 0 ? "+" : "") + number(value, digits);
  }
  const reviewScopes = new Map();
  const approvals = new Map();
  const reviewCards = new WeakMap();
  const reviewUpdates = new EventTarget();
  let saving = false;

  function indexReviews(rows) {
    reviewScopes.clear();
    approvals.clear();
    for (const row of rows) {
      if (row.item.approval && row.hit && row.state !== "context") {
        const index = row.hit[0];
        if (!approvals.has(index)) approvals.set(index, []);
        approvals.get(index).push(row);
      }
      if (!reviewScopes.has(row.item.scope)) reviewScopes.set(row.item.scope, []);
      reviewScopes.get(row.item.scope).push(row);
    }
  }

  function decision(scope, hit) {
    const [index,start,end] = hit;
    const [anchor] = data.reviews.anchors[index];
    const candidates = reviewScopes.get(scope) || [];
    const exact = candidates.find(row => row.hit?.[0] === index && row.hit[1] === start && row.hit[2] === end);
    if (exact) return exact.item;
    const stale = candidates.some(({state,candidate,item}) => candidate === index ||
      (state === "ambiguous" && item.anchor === anchor && item.start === start && item.end === end));
    return {role:"review",status:stale ? "recheck" : "open"};
  }

  function requestTraces(payload) {
    return window.LixityComponents.postJson((document.body.dataset.api || "") + "/analysis-review",
      {project_token:token,...payload});
  }

  function updateReviewState(reviews) {
    Object.assign(data.reviews,reviews);
    indexReviews(data.reviews.queue);
    const refreshGroups = new Set();
    for (const box of document.querySelectorAll(".lt-choice")) {
      const card = reviewCards.get(box);
      if (!card) continue;
      card.sync();
      if (card.refresh) refreshGroups.add(card.refresh);
    }
    for (const refresh of refreshGroups) refresh();
    reviewUpdates.dispatchEvent(new Event("change"));
  }

  async function reloadReviewState() {
    const fresh = await requestTraces({literary_traces:"read"});
    if (!fresh.ok || !current() || fresh.source_sha256 !== digest ||
        typeof fresh.reviews?.available !== "boolean" ||
        fresh.reviews.analysis !== data.reviews.analysis || !Array.isArray(fresh.reviews.queue)) return false;
    updateReviewState(fresh.reviews);
    return fresh.reviews.available;
  }

  async function writeReview(payload, feedback, notice, beforeRefresh) {
    saving = true;
    feedback.textContent = uiLabel("form_saving");
    try {
      const result = await requestTraces(payload);
      if (result.http_status === 409) {
        feedback.textContent = await reloadReviewState() ? label("conflict_refreshed") : uiLabel("triage_unavailable");
        return;
      }
      if (!result.ok || !current() || !result.revision || !Array.isArray(result.queue)) throw new Error();
      beforeRefresh?.();
      updateReviewState({items:result.items,revision:result.revision,queue:result.queue});
      feedback.textContent = label(notice);
    } catch {
      feedback.textContent = label("error");
    } finally { saving = false; }
  }

  function decisionLabel(value) {
    if (value === "open") return label("review");
    if (value === "reviewed") return uiLabel("edition_review_reviewed");
    return label(value);
  }

  function decisionText(item) {
    if (item.approval) return label("approval_" + item.approval.kind);
    return decisionLabel(item.status) + (item.role === "review" ? "" : " · " + label(item.role));
  }

  function paragraphEvidence(index) {
    const [paragraph, line] = data.reviews.evidence?.[index] || [];
    const panel = document.getElementById("p-" + index);
    if (!paragraph || panel?.dataset.paragraphSha256 !== paragraph || panel.dataset.start !== String(line)) return null;
    return {panel, paragraph, line};
  }

  function verifiedPassage([index, start, end]) {
    const evidence = paragraphEvidence(index);
    if (!evidence || !Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 0 || start >= end) return null;
    const chars = Array.from(paragraphContent["p-" + index]?.[0] || "");
    if (end > chars.length) return null;
    return {...evidence, chars, quote:chars.slice(start,end).join("")};
  }

  function reviewCard(card, group, hit, scope, {refresh, feedback} = {}) {
    const [index,start,end] = hit;
    if (!data.reviews.available) return;
    const box = add(card,"details",null,"panel-disclosure lt-choice");
    const summary = add(box,"summary");
    let draftRole, draftStatus, inFlight = false;
    const role = group.kind && select(box,label("role"),
      ["review","voice","perception","distance"].map(k => [k,label(k)]), value => {
        draftRole = value;
        changed();
      });
    const state = select(box,label("decision"),["open","reviewed","keep"].map(k => [k,decisionLabel(k)]), value => {
      draftStatus = value;
      changed();
    });
    feedback ||= add(box,"span",null,"ctl-note");
    feedback.setAttribute("role","status");
    function changed() {
      feedback.textContent = "";
      sync();
    }
    function sync() {
      const saved = decision(scope,hit);
      summary.textContent = decisionText(saved);
      state.value = draftStatus ?? (saved.status === "recheck" ? "open" : saved.status);
      state.dataset.help = label("decision") + " · " + state.selectedOptions[0].text;
      if (role) {
        role.value = draftRole ?? saved.role;
        role.dataset.help = label("role") + " · " + role.selectedOptions[0].text;
      }
      save.disabled = !data.reviews.available || inFlight ||
        (draftRole === undefined && draftStatus === undefined && saved.status !== "recheck");
    }
    const save = button(box,label("save"),async () => {
      const evidence = verifiedPassage(hit);
      if (saving || !current() || !data.reviews.available || !evidence) {
        feedback.textContent = label("error");
        return;
      }
      const focused = document.activeElement === save;
      inFlight = true;
      save.disabled = state.disabled = true;
      if (role) role.disabled = true;
      const choice = {schema_version:"lixity-trace-choice/2",scope,index,start,end,source:digest,
        analysis:data.reviews.analysis,paragraph:evidence.paragraph,
        literal:Boolean(group.literal),revision:data.reviews.revision,
        role:role?.value || decision(scope,hit).role,status:state.value};
      try {
        await writeReview({literary_traces:"save",choice},feedback,"saved",() => { draftRole = draftStatus = undefined; });
      } finally {
        inFlight = false;
        state.disabled = false;
        if (role) role.disabled = false;
        sync();
        if (focused && document.activeElement === document.body) {
          const target = box.isConnected ? (save.disabled ? summary : save) : feedback;
          if (target.isConnected) target.focus({preventScroll:true});
        }
      }
    });
    reviewCards.set(box,{sync,refresh});
    sync();
    return box;
  }

  function dossierAction(box, hit, reading, preferredDossier) {
    const [index,a,b] = hit;
    const bridge = window.LixityWorkspaceReader;
    const source = document.body.dataset.literarySource;
    const evidence = paragraphEvidence(index);
    if (!bridge || !window.LixityResearchDrafts || !source || !evidence) return;
    const {panel,paragraph,line} = evidence;
    const context = bridge.contextToken();
    let selectedDossier = preferredDossier;
    const note = add(box,"p",null,"ctl-note");
    note.setAttribute("role","status");
    const open = button(box,label("transfer"),async () => {
      open.disabled = true;
      note.textContent = "";
      const valid = () => {
        const fresh = paragraphEvidence(index);
        return box.isConnected && current() && context === bridge.contextToken() &&
          source === document.body.dataset.literarySource && fresh?.panel === panel &&
          fresh.paragraph === paragraph && fresh.line === line;
      };
      try {
        const project = await bridge.read("research/status",undefined,false);
        if (!valid() || !project.ok || !project.project_id) throw new Error();
        const list = await bridge.read("research/dossiers?project_token=" + encodeURIComponent(token));
        if (!valid() || !list.ok) throw new Error();
        if (!list.dossiers.length) {
          note.textContent = uiLabel("research_no_dossiers");
          open.disabled = false;
          return;
        }
        const picker = add(box,"div");
        const target = select(picker,uiLabel("research_dossier"),list.dossiers.map(d=>[d.id,d.title]),()=>{},selectedDossier);
        open.hidden = true;
        const stage = button(picker,label("transfer"),async () => {
          stage.disabled = target.disabled = true;
          const id = target.value;
          selectedDossier = id;
          try {
            const passage = verifiedPassage(hit);
            if (!valid() || !passage) throw new Error();
            const location = "¶ " + (index+1) + " · " + a + "–" + b;
            const reference = ["Lixity/2",project.project_id,source,digest,paragraph,"L"+line,location].join(" · ");
            const legacy = ["Lixity",digest,location].join(" · ");
            const result = await window.LixityResearchDrafts.stageDossierBody(id,envelope => {
              const record = envelope.record;
              if (!valid() || envelope.project_id !== project.project_id ||
                  record.revision !== list.dossiers.find(d=>d.id===id)?.revision || !envelope.is_latest ||
                  record.id !== id || envelope.availability || typeof record.body !== "string") return null;
              const lines = record.body.split("\n");
              if (lines.includes(reference)) return {body:record.body};
              const snippet = label("chapters") + " " + data.positions[index] + " · " +
                reading() + " · " + passage.quote.replace(/\s+/gu," ");
              const preview = snippet + "\n\n" + reference;
              // Upgrade a legacy line only when its saved observation also matches.
              const old = lines.findIndex((line, i) => line === legacy && lines[i-1] === "" && lines[i-2] === snippet);
              if (old >= 0) {
                lines[old] = reference;
                return {body:lines.join("\n"),preview};
              }
              return {body:record.body + "\n\n" + preview,preview};
            });
            if (result === "stale" && valid()) {
              note.textContent = uiLabel("research_dossier_draft_revision_retry");
              picker.remove();
              open.disabled = open.hidden = false;
              open.focus();
            } else {
              note.textContent = result === "staged" ? "" : result === "same" ? label("saved") : label("error");
            }
          } catch { note.textContent = label("error"); }
          finally { stage.disabled = target.disabled = false; }
        });
        target.focus();
      } catch {
        note.textContent = label("error");
        open.disabled = false;
      }
    });
  }

  function add(host, tag, text, cls) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    host.append(node);
    return node;
  }
  function button(host, text, action, cls) {
    const node = add(host, "button", text, cls || "ctl ctl-sm");
    node.type = "button";
    node.onclick = action;
    return node;
  }
  function select(host, title, entries, change, selected) {
    const field = add(host, "label", title, "ctl-note");
    const node = add(field, "select", null, "ctl");
    node.dataset.help = title;
    function describeChoice() {
      node.dataset.help = title + " · " + node.selectedOptions[0].text;
    }
    node.setAttribute("aria-label", title);
    for (const [value, name] of entries) node.add(new Option(name, value, false, value === selected));
    describeChoice();
    node.onchange = () => { describeChoice(); change(node.value); };
    return node;
  }
  const destinations = {
    revisions: "matrix", rhythm: "pacing", patterns: "motifs",
    markers: "showing", motifs: "motifs", ending: "scenes", queue: "flags"
  };
  const digest = document.body.dataset.manuscriptSourceSha256;
  let pending, data;
  function current() {
    return token === document.body.dataset.manuscriptProjectToken &&
      digest === document.body.dataset.manuscriptSourceSha256;
  }
  async function report() {
    if (!pending) pending = requestTraces({literary_traces:"read"}).finally(() => { pending = null; });
    const result = await pending;
    if (!result.ok || !current() || result.source_sha256 !== digest || !Array.isArray(result.reviews?.queue)) {
      throw new Error("Unavailable literary review");
    }
    return result;
  }
  if (window.LixityManuscriptSelection) window.LixityAuthorApproval = {
    open(panel, opener) {
      const selected = window.LixityManuscriptSelection.anchor(node => paragraphContent[node.id]?.[0]);
      if (!current() || selected?.panel !== panel) return;
      const {start, end, quote} = selected.anchor;
      const index = Number(panel.id.slice(2));
      void approvalDialog([index, start, end], quote, opener);
    }
  };

  async function approvalDialog(hit, quote, opener, kind) {
    if (document.getElementById("author-approval") || saving) return;
    const dialog = add(document.body, "dialog", null, "lixity-modal");
    dialog.id = "author-approval";
    dialog.setAttribute("aria-labelledby","approval-heading");
    const card = add(dialog,"div",null,"modal-card");
    const header = add(card,"div",null,"modal-header");
    add(header,"h2",label("approval")).id = "approval-heading";
    const body = add(card,"div",null,"modal-body");
    add(body,"blockquote",quote);
    const feedback = add(body,"p",uiLabel("triage_loading"),"ctl-note");
    feedback.setAttribute("role","status");
    const footer = add(card,"div",null,"modal-footer");
    const cancel = button(footer,uiLabel("modal_cancel"),() => dialog.close(),"ctl");
    dialog.onclose = () => {
      dialog.remove();
      if (opener?.isConnected) opener.focus({preventScroll:true});
    };
    dialog.oncancel = event => { if (cancel.disabled) event.preventDefault(); };
    dialog.showModal();
    const [index,start,end] = hit;
    try {
      if (!data) {
        const fresh = await report();
        if (!dialog.open) return;
        data ||= fresh;
        indexReviews(data.reviews.queue);
      }
      else if (!await reloadReviewState()) throw new Error();
      if (!dialog.open) return;
      const evidence = verifiedPassage(hit);
      if (!data.reviews.available || evidence?.quote !== quote || !current()) throw new Error();
      const kinds = ["wording","meaning","repetition","chronology","translation","dismissed"];
      const type = select(body,label("approval_type"),kinds.map(k => [k,label("approval_" + k)]), sync, kind);
      const note = add(body,"label",label("approval_reason"),"form-group");
      const reason = add(note,"textarea",null,"ctl full-width");
      reason.rows = 3;
      reason.maxLength = 1000;
      const agreement = add(body,"label",null,"form-checkbox");
      const retain = add(agreement,"input");
      retain.type = "checkbox";
      add(agreement,"span",label("approval_retain"));
      body.append(feedback);
      const drafts = new Map();
      const revision = data.reviews.revision;
      function sync() {
        const existing = data.reviews.queue.find(row => row.item.approval?.kind === type.value &&
          row.hit?.[0] === index && row.hit[1] === start && row.hit[2] === end);
        reason.value = drafts.get(type.value) ?? existing?.item.approval.reason ?? "";
        retain.checked = false;
        save.disabled = true;
        feedback.textContent = existing ? label("approval_replace") : "";
      }
      reason.oninput = () => drafts.set(type.value, reason.value);
      retain.onchange = () => { save.disabled = !retain.checked; };
      const save = button(footer,label("save"),async () => {
        if (saving || !current() || !retain.checked) return;
        const choice = {schema_version:"lixity-author-approval/1",source:digest,revision,
          analysis:data.reviews.analysis,paragraph:evidence.paragraph,index,start,end,
          kind:type.value,reason:reason.value,retain:true};
        const controls = [cancel, save, type, reason, retain];
        controls.forEach(node => { node.disabled = true; });
        let accepted = false;
        try {
          await writeReview({literary_traces:"save",choice},feedback,"saved",() => { accepted = true; });
          if (accepted) {
            cancel.textContent = uiLabel("modal_close");
            cancel.disabled = false;
            cancel.focus();
            save.hidden = true;
          } else if (revision !== data.reviews.revision) {
            reason.readOnly = true;
            reason.disabled = false;
            save.hidden = true;
            cancel.textContent = uiLabel("modal_close");
            feedback.textContent = label("approval_conflict");
          } else {
            controls.forEach(node => { node.disabled = false; });
          }
          feedback.scrollIntoView({block:"nearest"});
        } finally { cancel.disabled = false; }
      },"ctl primary");
      sync();
      type.focus();
    } catch {
      feedback.textContent = uiLabel("triage_unavailable");
    }
  }
  for (const [tab, id] of Object.entries(destinations)) {
    const section = document.getElementById(id) || document.getElementById("analysis-measurements");
    if (section) mount(section, tab);
  }

  function mount(section, tab) {
    let serial = 0, rendered = false;
    const disclosure = add(section, "details", null, "panel-disclosure lt-inline");
    disclosure.id = "trace-" + tab;
    const anchor = section.querySelector(":scope > h2, :scope > .analysis-measurements-header");
    if (anchor) anchor.after(disclosure);
    const summary = add(disclosure, "summary", label(tab));
    summary.dataset.help = label(tab + "_hint");
    const choice = document.querySelector('[data-analysis-section-target="' + section.id + '"]');
    if (choice) choice.dataset.help = (choice.dataset.help || choice.textContent.trim()) + " · " + label(tab);
    const status = add(disclosure, "p", null, "ctl-note");
    status.setAttribute("role", "status");
    const body = add(disclosure, "div", null, "lt-body");
    disclosure.ontoggle = () => {
      if (!disclosure.open) serial++;
      else if (!rendered) load();
      else if (tab === "revisions" && !body.querySelector(".lt-table")?.childElementCount)
        load(body.querySelector("select")?.value);
    };
    async function load(base) {
      const request = ++serial;
      status.textContent = uiLabel("editor_compare_metrics_loading");
      try {
        const result = await (base ? requestTraces({literary_traces:"read",base}) : data || report());
        if (request !== serial || !disclosure.open) return;
        if (!result.ok || !current() || result.source_sha256 !== digest ||
            (base && (result.source_sha256 !== data.source_sha256 || result.base !== base))) throw new Error();
        if (base) {
          status.textContent = label("revisions_hint");
          comparison(result.previous, result.passages);
        } else {
          data ||= result;
          indexReviews(data.reviews.queue);
          render();
          rendered = true;
        }
      } catch {
        if (request === serial) status.textContent = label("error");
      }
    }
    function render() {
      status.textContent = label(tab + "_hint");
      body.replaceChildren();
      const renderSection = {
        revisions,
        rhythm: () => rhythm(body, status),
        queue: () => reviewQueue(body, status)
      };
      (renderSection[tab] || (() => catalogue(body, tab, status)))();
      if (tab !== "queue") add(body, "small", label("help"), "lt-note ctl-note");
    }
    function revisions() {
      const revisions = data.revisions.map(r => [r.revision,
        new Date(r.created_at * 1000).toLocaleString(locale) + " · " + r.revision.slice(0, 8)]);
      if (!revisions.length) add(body, "p", label("nosave"));
      else select(body, label("revisions"), revisions, value => {
        body.querySelector(".lt-table").replaceChildren();
        load(value);
      });
      add(body, "div", null, "lt-table");
      if (revisions.length) load(revisions[0][0]);
      else comparison(null);
    }
    function comparison(previous, passages) {
      const host = body.querySelector(".lt-table");
      if (!previous && data.revisions.length) add(host, "p", label("missing"));
      revisionDetails(host, passages, status);
      const heading = add(host, "div", null, "lt-row");
      add(heading, "strong", uiLabel("editor_compare_current") + " · " + data.source_sha256.slice(0, 8));
      for (const [key, value] of Object.entries(data.metrics)) {
        const old = previous?.[key], digits = key === "mattr" ? 4 : 2;
        const row = add(host, "div", null, "lt-metric");
        add(row, "span", label(key));
        add(row, "strong", number(old, digits) + " → " + number(value, digits));
        const delta = Number.isFinite(old) && Number.isFinite(value) ? value - old : null;
        add(row, "span", difference(delta, digits));
        const track = add(row, "div", null, "lt-track");
        const limit = Math.max(old || 0, value || 0) || 1;
        for (const v of [old, value]) {
          const bar = add(track, "i");
          if (Number.isFinite(v)) bar.style.width = 100 * v / limit + "%";
        }
      }
    }
  }

  function revisionDetails(host, rows, status) {
    if (!rows?.length) return;
    const section = add(host, "div", null, "lt-revision");
    add(section, "p", label("revision_guide"), "ctl-note");
    const chapters = new Map(data.chapters.map(ch => [ch.n, ch.title]));
    const items = rows.filter(r => r.metrics || r.status !== "matched");
    if (!items.length) return add(section, "p", label("unchanged"));
    const options = items.map((r,i) => [i, r.n + " · " + (chapters.get(r.n) || label("chapters")) +
      (r.edits ? " · " + uiLabel("editor_compare_text_changes") + " × " + r.edits.length : " · —")]);
    const chapter = select(section, uiLabel("editor_compare_chapters_heading"), options, draw);
    const detail = add(section, "div");
    function draw() {
      detail.replaceChildren();
      const row = items[chapter.selectedIndex];
      if (!row.metrics) return add(detail, "p", uiLabel("editor_compare_chapters_" +
        (row.status === "ambiguous" ? "unclear" : "unmatched")));
      const indices = [];
      data.positions.forEach((n,i) => { if (n === row.n) indices.push(i); });
      const [old, now] = row.metrics;
      const levels = [[label("chapters") + " " + row.previous + " → " + row.n, old, now],
        ...(row.alignments || []).map(([from,to,x,y],i) =>
          [label("structure") + " · " + from.join(" + ") + " → " + to.join(" + "), x, y,
            row.alignment_witnesses?.[i]]),
        ...row.scenes.map(([n,x,y]) => [label("scene_position") + " · " + n, x, y])];
      const scope = select(detail, label("scope"), levels.map(([name],i) => [i,name]), measure);
      scope.disabled = levels.length === 1;
      const grid = add(detail, "div");
      function measure() {
        const [title,a,b,witnesses] = levels[scope.selectedIndex];
        grid.replaceChildren();
        [label("tokens"), uiLabel("evidence_sentence_unit"), label("asl"), label("staccato_pct")].forEach((name,i) => {
          const line = add(grid, "div", null, "lt-metric");
          add(line, "span", name);
          add(line, "strong", number(a[i],2) + " → " + number(b[i],2));
          const delta = a[i] == null || b[i] == null ? null : b[i] - a[i];
          add(line, "span", difference(delta, 2));
        });
        if (witnesses?.length && indices.length === row.counts[1])
          revisionWitnesses(grid, status, indices, witnesses, title);
      }
      measure();
      if (row.slots[0] !== row.slots[1]) add(detail, "p", label("scenes") + " " +
        row.slots.join(" → ") + " · " + label("slots_changed"), "ctl-note");
      revisionEdits(detail, row, status, indices);
    }
    draw();
  }

  function revisionHit(index) {
    return [index,0,Array.from(paragraphContent["p-"+index]?.[0] || "").length];
  }

  function revisionWitnesses(host, status, indices, witnesses, title) {
    const passages = [];
    for (const [ordinal, hash] of witnesses) {
      const index = indices[ordinal];
      if (data.reviews.evidence?.[index]?.[0] !== hash) continue;
      const hit = revisionHit(index);
      const passage = verifiedPassage(hit);
      if (passage) passages.push({hit, chars:passage.chars});
    }
    if (!passages.length) return add(host, "p", uiLabel("evidence_unavailable"), "ctl-note");
    const cards = add(host, "div", null, "lt-pair");
    const hits = passages.map(({hit}) => hit);
    for (const {hit, chars} of passages) {
      const card = add(cards, "div");
      add(card, "blockquote", chars.slice(0,180).join("") + (chars.length > 180 ? "…" : ""));
      read(status, card, hits, hit, title);
    }
  }

  function revisionEdits(host, row, status, indices) {
    if (!row.edits.length) return;
    const range = (start,end) => start === end ? "—" : "¶ " + (start+1) +
      (end > start+1 ? "–" + end : "");
    const entries = row.edits.map(([i,j,k,end,x,y],index) =>
      [index, range(i,j) + " → " + range(k,end) + " · " + label("tokens") + " " + x + " → " + y]);
    const picker = select(host, label("chapter_edits"), entries, show);
    const preview = add(host, "div");
    function show() {
      preview.replaceChildren();
      const [,,start,end] = row.edits[picker.selectedIndex];
      if (start === end) return add(preview, "p", uiLabel("editor_compare_empty_change"));
      if (indices.length !== row.counts[1]) return add(preview, "p", uiLabel("evidence_unavailable"));
      const hits = indices.slice(start,end).map(revisionHit);
      if (!hits.length || hits.some(hit => !hit[2])) return add(preview, "p", uiLabel("evidence_unavailable"));
      const text = Array.from(paragraphContent["p-"+hits[0][0]][0]);
      add(preview, "blockquote", text.slice(0,180).join("") + (text.length > 180 ? "…" : ""));
      read(status, preview, hits, hits[0], uiLabel("editor_compare_text_changes"));
    }
    show();
  }

  function rhythmFilters(host, update) {
    const filters = add(host, "div", null, "lt-row lt-filters");
    const context = select(filters, label("range_context"), [
      ["all", label("all_sentences")], ["in_quotation", label("inside")],
      ["outside_quotation", label("outside")], ["overlaps_quotation", label("crossing")],
      ["unresolved", label("unclear")]
    ], update);
    context.dataset.filter = "context";
    function declaration(key, values, missing) {
      if (data.unavailable_range_filters.includes(key)) {
        add(host, "p", uiFormat("trace_range_unavailable", {filter:uiLabel("analysis_scope_" + key)}), "ctl-note");
        return () => true;
      }
      // Keep user-defined names distinct from the mixed and undeclared options.
      const categories = data.chapters.map(values);
      if (!categories.some(names => names.length)) return () => true;
      const entries = [["all", uiLabel("analysis_scope_all")]];
      const solo = new Set(categories.filter(group => group.length === 1).map(group => group[0]));
      const shared = new Set(categories.filter(group => group.length > 1).flat());
      for (const name of solo) {
        entries.push(["named:" + name, shared.has(name) ? uiFormat("trace_solo_pov", {name}) : name]);
      }
      for (const name of shared) entries.push(["includes:" + name, uiFormat("trace_includes_pov", {name})]);
      if (shared.size) entries.push(["mixed", label("mixed_pov")]);
      if (categories.some(group => !group.length)) entries.push(["undeclared", missing]);
      const control = select(filters, uiLabel("analysis_scope_" + key), entries, update);
      control.dataset.filter = key;
      return chapter => {
        const group = values(chapter);
        if (control.value.startsWith("includes:")) return group.includes(control.value.slice("includes:".length));
        const value = !group.length ? "undeclared" : group.length > 1 ? "mixed" : "named:" + group[0];
        return control.value === "all" || control.value === value;
      };
    }
    const pov = declaration("pov", chapter => chapter.pov_characters, label("no_pov"));
    const register = declaration("register", chapter => chapter.register ? [chapter.register] : [],
      uiLabel("analysis_scope_unassigned"));
    return {context, matches:chapter => pov(chapter) && register(chapter)};
  }

  function chapterSpan(chapters) {
    const spans = [];
    for (let i = 0; i < chapters.length; i++) {
      const first = chapters[i].n;
      while (chapters[i+1]?.n === chapters[i].n + 1) i++;
      spans.push(first === chapters[i].n ? first : first + "–" + chapters[i].n);
    }
    return spans.join(", ");
  }

  function rhythmTotals(range, filters, cue) {
    // Measure coverage before the context filter. Unmapped sentences have no group.
    const chapters = range.filter(filters.matches);
    const total = chapters.reduce((n, chapter) => n + chapter.sentences, 0);
    const mapped = chapters.reduce((n, chapter) => n + chapter.mapped_sentences, 0);
    const context = filters.context.value;
    const row = chapter => context === "all" ? chapter : chapter.contexts[context];
    const included = chapters.filter(chapter => cue && context === "all" ? chapter.mapped_sentences : row(chapter)?.sentences);
    const rows = included.map(row);
    const sum = key => rows.reduce((n, item) => n + item[key], 0);
    const sentences = cue && context === "all" ? mapped : sum("sentences");
    const count = cue ? rows.reduce((n, item) => n + item.cue_counts[cue], 0) : sum("short_sentences");
    const words = sum("sentence_words");
    return {rows, span:chapterSpan(included), mapped, total, sentences, count, words,
      asl:sentences ? words / sentences : null, percentage:sentences ? 100 * count / sentences : null};
  }

  function rhythmExamples(host, status, chapters, key, title) {
    const sample = chapters.flatMap(chapter => chapter.examples[key].map((hit, i) => ({
      hit, previous:key === "correction" && chapter.correction_context?.[i]
    })));
    if (!sample.length) return add(host, "p", label("empty"));
    const examples = sample.length <= 3 ? sample : [sample[0], sample[Math.floor(sample.length / 2)], sample.at(-1)];
    const hits = examples.map(item => item.hit.slice(0, 3));
    for (const [index, hit] of hits.entries()) {
      const evidence = verifiedPassage(hit);
      const {hit:example, previous} = examples[index];
      const context = previous && verifiedPassage(previous);
      if (!evidence || previous && !context) {
        add(host, "p", uiLabel("evidence_unavailable"));
        continue;
      }
      const card = add(host, "article");
      const chapter = data.positions[hit[0]];
      add(card, "strong", uiFormat("publication_chapter", {number:chapter}) + " · " +
        number(example[3]) + " " + label("tokens"));
      if (context) add(card, "p", context.quote, "ctl-note lt-previous-sentence");
      const [,start,end,,a,b] = example;
      const quote = add(card, "blockquote");
      if (start <= a && a < b && b <= end) {
        const left = Math.max(start, a - 90), right = Math.min(end, b + 100);
        quote.append((left > start ? "…" : "") + evidence.chars.slice(left,a).join(""));
        add(quote,"mark",evidence.chars.slice(a,b).join(""));
        quote.append(evidence.chars.slice(b,right).join("") + (right < end ? "…" : ""));
      } else {
        quote.textContent = evidence.chars.slice(start, Math.min(end,start + 210)).join("") +
          (end - start > 210 ? "…" : "");
      }
      read(status, card, hits, hit, title);
    }
  }

  function rhythmRanges(host, status, metric) {
    const choices = data.chapters.map(chapter => [chapter.n, chapter.n + " · " + chapter.title]);
    const split = Math.min(5, Math.floor(choices.length / 2));
    const selectors = add(host, "div", null, "lt-pair");
    function range(title, first, last) {
      const group = add(selectors, "div");
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", title);
      add(group, "strong", title);
      const controls = add(group, "div", null, "lt-row");
      const start = select(controls, label("range_start"), choices, update, choices[first][0]);
      const end = select(controls, label("range_end"), choices, update, choices[last][0]);
      return () => data.chapters.slice(start.selectedIndex, end.selectedIndex + 1);
    }
    const reference = range(label("reference_range"), 0, split - 1);
    const comparison = range(label("comparison_range"), split, choices.length - 1);
    const filters = rhythmFilters(host, update);
    const notes = add(host, "div");
    const summary = add(host, "div");
    summary.setAttribute("role", "status");
    const pair = add(host, "div", null, "lt-pair");
    function update() {
      notes.replaceChildren();
      summary.replaceChildren();
      pair.replaceChildren();
      const left = reference(), right = comparison();
      if (!left.length || !right.length || left[0].n <= right.at(-1).n && right[0].n <= left.at(-1).n) {
        return add(summary, "p", label("range_invalid"));
      }
      const forms = data.range_cues?.[metric.value];
      const cue = forms && metric.value;
      if (filters.context.value === "outside_quotation") add(notes, "p", label("outside_hint"), "ctl-note");
      if (cue && ["context/6", "context/7"].includes(data.range_cue_method)) {
        add(notes, "p", label("context_" + cue), "ctl-note");
        if (cue === "fragment" && data.range_cue_method === "context/7") {
          add(notes, "p", label("nominal_fragment"), "ctl-note");
        }
        const disclosure = add(notes, "details", null, "panel-disclosure");
        add(disclosure, "summary", label("cue_forms") + " (" + number(forms.length) + ")");
        add(disclosure, "p", forms.join(" · "), "ctl-note");
      } else if (cue) {
        const rule = cue === "fragment" ? "trace_fragment_rule" : "trace_cue_rule";
        add(notes, "p", uiFormat(rule,{forms:forms.join(" · ")}), "ctl-note");
      }
      const a = rhythmTotals(left, filters, cue), b = rhythmTotals(right, filters, cue);
      if (a.sentences && b.sentences) {
        if (!cue) {
          const average = add(summary, "div", null, "lt-metric");
          add(average, "span", label("asl"));
          add(average, "strong", number(a.asl, 2) + " → " + number(b.asl, 2));
          add(average, "span", difference(b.asl - a.asl, 1));
        }
        const share = add(summary, "div", null, "lt-metric");
        add(share, "span", cue ? label(cue) + " (%)" :
          label("staccato_pct") + " · ≤ " + data.short_sentence_max + " " + label("tokens"));
        if (cue) add(share.firstElementChild, "small", " · " + label("heuristic_note"), "ctl-note");
        add(share, "strong", number(a.percentage, 2) + " → " + number(b.percentage, 2));
        add(share, "span", uiFormat("measurement_percentage_point_change", {value:difference(b.percentage - a.percentage, 1)}));
      } else {
        add(summary, "p", label("range_empty"));
      }
      function side(totals, title) {
        const group = add(pair, "div");
        add(group, "strong", title + " · " + (totals.span || "—"));
        if (totals.mapped !== totals.total) add(group, "p", uiFormat("trace_range_partial",
          {mapped:number(totals.mapped),total:number(totals.total)}), "ctl-note");
        if (!totals.sentences) return add(group, "p", uiLabel("evidence_unavailable"), "ctl-note");
        if (cue) {
          add(group, "p", number(totals.count) + " / " + number(totals.sentences) + " " +
            uiLabel(totals.sentences === 1 ? "evidence_sentence_unit_one" : "evidence_sentence_unit"), "ctl-note");
        } else {
          add(group, "p", label("tokens") + " " + number(totals.words) + " · " + uiLabel("evidence_sentence_unit") +
            " " + number(totals.sentences) + " · " + label("short_count") + " " + number(totals.count), "ctl-note");
        }
        rhythmExamples(group, status, totals.rows, metric.value, title);
      }
      side(a, label("reference_range"));
      side(b, label("comparison_range"));
    }
    return update;
  }

  function rhythm(body, status) {
    const options = add(body, "div", null, "lt-row");
    const scopes = ["chapters", "scenes"];
    if (data.chapters.length > 1) scopes.push("ranges");
    const scope = select(options, label("scope"), scopes.map(k => [k,label(k)]), draw);
    const metric = select(options, label("metric"), [["asl",label("asl")],["short",label("staccato_pct")]], draw);
    const blind = button(options, label("blind"), () => window.LixityVoiceReview(blind, add, button));
    blind.setAttribute("aria-haspopup", "dialog");
    const cues = Object.keys(data.range_cues || {}).map(key => new Option(label(key),key));
    const host = add(body, "div");
    const ranges = add(body, "div", null, "lt-ranges");
    let updateRanges;
    function draw() {
      host.replaceChildren();
      ranges.hidden = scope.value !== "ranges";
      if (!ranges.hidden) {
        if (metric.options.length === 2) metric.append(...cues);
        updateRanges ??= rhythmRanges(ranges, status, metric);
        status.textContent = label(data.range_cues?.[metric.value] ? "cue_examples" : "range_examples");
        return updateRanges();
      }
      if (metric.selectedIndex >= 2) {
        metric.value = "asl";
        metric.dataset.help = label("metric") + " · " + label("asl");
      }
      for (const cue of cues) cue.remove();
      status.textContent = label("rhythm_hint");
      const scenes = scope.value === "scenes";
      const items = data[scope.value];
      if (!items.length) return add(host, "p", label("empty"));
      const key = metric.value;
      const chart = add(host, "div", null, "lt-chart");
      const detail = add(host, "div", null, "lt-detail");
      const limit = key === "short" ? 100 : items.reduce((m,x) => Math.max(m,x.asl || 0), 1);
      const bars = items.map((item, index) => {
        const id = scenes ? item.id : item.n;
        const name = id + " · " + (scenes ? item.name : item.title);
        const desc = name + " · " + number(item[key]) + " " + metric.selectedOptions[0].text;
        const bar = button(chart, null, () => {
          for (const el of bars) el.setAttribute("aria-pressed", String(el === bar));
          detail.replaceChildren();
          add(detail,"strong",name);
          add(detail,"p",number(item.words) + " " + label("tokens") + " · " + number(item.asl) +
            " " + label("asl") + " · " + label("staccato_pct") + " · " + number(item.short));
          const units = scenes ? [item] : data.scenes.filter(s => s.id.split(":")[0] === String(item.n));
          if (units.length) {
            const pair = add(detail, "div", null, "lt-pair");
            const first = units[0], last = units.at(-1);
            const edges = [first.anchors[0], last.anchors[1]];
            for (const [i, text] of [first.opening, last.closing].entries()) {
              const card = add(pair, "div");
              const title = label(i ? "closing" : "opening");
              add(card, "strong", title);
              add(card, "blockquote", text);
              if (edges[i]) read(status, card, edges.filter(Boolean), edges[i], title);
              else add(card, "small", uiLabel("evidence_unavailable"));
            }
          }
        });
        bar.dataset.help = desc + " · " + label("rhythm_hint");
        bar.setAttribute("aria-label",desc);
        add(bar,"small",number(item[key]));
        const fill = add(bar, "i");
        fill.style.height = (item[key] || 0) / limit * 70 + "%";
        add(bar,"small",id);
        return bar;
      });
      bars[0].click();
    }
    draw();
  }
  function read(status, host, hits, hit, title) {
    const unique = [...new Map(hits.map(item => [item.join("/"), item])).values()];
    const selected = unique.findIndex(item => item.join("/") === hit.join("/"));
    const control = button(host, uiLabel("triage_read"), () => {
      const ranges = current() ? unique.map(range => {
        const passage = verifiedPassage(range);
        return passage ? [...range,passage.quote] : null;
      }) : [];
      const active = ranges[selected];
      const verified = ranges.filter(Boolean);
      if (!active || !window.LixityReadRanges(title, verified, verified.indexOf(active), control))
        status.textContent = uiLabel("evidence_unavailable");
    });
    const destination = title + " · " + label("chapters") + " " + data.positions[hit[0]] + " · ¶ " + (hit[0]+1);
    control.dataset.help = label("jump") + " · " + destination;
    control.setAttribute("aria-label", control.textContent + " · " + destination);
  }
  // Encode the chapter path of each sampled occurrence in reading order.
  function arcs(host, group, cards) {
    if (data.chapters.length < 2) return;
    const rail = add(host,"div",null,"lt-rail");
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 1000 100");
    svg.setAttribute("preserveAspectRatio","none");
    svg.setAttribute("aria-hidden","true");
    rail.append(svg);
    const total = data.chapters.length;
    const indexes = new Map(data.chapters.map((ch,i) => [ch.n,i]));
    const points = [...new Set(group.hits.map(hit => data.positions[hit[0]]))];
    function x(n) {return 1000 * (indexes.get(n) + .5) / total;}
    for (let i=1; i<points.length; i++) {
      const a = x(points[i-1]), b = x(points[i]);
      const path = document.createElementNS(svg.namespaceURI, "path");
      path.setAttribute("d","M "+a+" 99 Q "+(a+b)/2+" "+(55-Math.sqrt(b-a)*4.7)+" "+b+" 99");
      svg.append(path);
    }
    const peak = Object.values(group.chapters).reduce((a,b)=>Math.max(a,b),1);
    for (const ch of data.chapters) {
      const n = group.chapters[ch.n];
      const mark = add(rail,"i");
      mark.title = ch.n + " · " + ch.title + " × " + (n || 0);
      if (n) mark.style.height = 8 + 34*n/peak + "%";
    }
    const links = add(host,"div",null,"lt-links");
    for (const n of points) {
      const link = button(links,n + " × " + group.chapters[n],() => {
        const card = cards.querySelector('[data-chapter="'+n+'"]');
        const more = card?.closest(".lt-more");
        if (more) more.open = true;
        card?.focus({preventScroll:true});
        if (card) scrollAndFlash(card,{block:"center", behavior:"instant"});
      });
      link.title = label("examples") + " · " + data.chapters[indexes.get(n)].title;
      link.setAttribute("aria-label",label("chapters")+" "+n+" · "+link.title+" × "+group.chapters[n]);
    }
  }

  function literal(query, tab) {
    const forms = query.split("|").map(s => s.trim()).filter(Boolean);
    if (!forms.length) return null;
    const pattern = new RegExp(forms.sort((a,b)=>b.length-a.length)
      .map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|"),"giu");
    const chapters = {}, samples = [];
    let count = 0;
    data.positions.forEach((chapter,i) => {
      const text = paragraphContent["p-"+i]?.[0] || "";
      // Retain one example per paragraph before sampling across the book.
      let first = true;
      for (const m of text.matchAll(pattern)) {
        if (first) {
          const a = Array.from(text.slice(0,m.index)).length;
          samples.push([i,a,a+Array.from(m[0]).length]);
          first = false;
        }
        chapters[chapter] = (chapters[chapter] || 0) + 1;
        count++;
      }
    });
    if (!count || (tab === "ending" &&
        (Object.keys(chapters).length < 2 || !chapters[data.chapters.at(-1)?.n]))) return null;
    const hits = samples.length <= 12 ? samples :
      Array.from({length:12},(_,i)=>samples[Math.round(i*(samples.length-1)/11)]);
    return {name:query,count,chapters,hits,literal:true};
  }
  // Move the existing cards so a comparison retains any unsaved form choices.
  function compareEndpoints(header, pair, middle, tab) {
    const all = [pair.firstElementChild, ...middle.children, pair.lastElementChild];
    const ending = String(data.chapters.at(-1).n);
    function options(title, side, candidates) {
      if (candidates.length < 2) return;
      const picker = select(header,title,candidates.map(card => [
        all.indexOf(card),card.querySelector("small").textContent + " · " + card.querySelector("mark").textContent
      ]),value => {
        const selected = all[Number(value)];
        const displaced = pair.children[side];
        if (selected === displaced) return;
        const slot = document.createComment("comparison");
        selected.replaceWith(slot);
        displaced.replaceWith(selected);
        slot.replaceWith(displaced);
      });
      picker.value = String(all.indexOf(pair.children[side]));
      picker.dataset.help = title + " · " + picker.selectedOptions[0].text;
    }
    if (tab === "ending") {
      options(label("earlier"),0,all.filter(card=>card.dataset.chapter !== ending));
      options(label("ending"),1,all.filter(card=>card.dataset.chapter === ending));
    } else {
      options(label("earlier"),0,all.slice(0,-1));
    }
  }

  function reviewQueue(body, status) {
    const message = add(body, "p", null, "ctl-note");
    message.setAttribute("role", "status");
    const feedback = add(body, "p", null, "ctl-note");
    feedback.setAttribute("role", "status");
    feedback.tabIndex = -1;
    const tools = add(body, "div", null, "lt-row");
    const filters = [
      ["all", uiLabel("triage_all")], ["recheck", label("recheck")], ["open", label("review")],
      ["reviewed", decisionLabel("reviewed")], ["keep", label("keep")], ["approval",label("approval")]
    ];
    let page = 0, rendered = new Map();
    const pageSize = 12;
    const filter = select(tools, label("decision"), filters, () => { page = 0; feedback.textContent = ""; draw(); });
    const rows = add(body, "div", null, "lt-queue");
    const paging = add(body, "div", null, "lt-steps");
    function pageButton(direction, glyph, key) {
      const step = button(paging, glyph, () => {
        page += direction;
        draw();
        if (step.disabled) filter.focus({preventScroll:true});
      });
      step.setAttribute("aria-label", label(key));
      step.dataset.help = label(key);
      return step;
    }
    const previous = pageButton(-1, "←", "queue_previous");
    const next = pageButton(1, "→", "queue_next");

    function draw() {
      const entries = data.reviews.queue || [];
      const available = data.reviews.available !== false;
      const matches = !available ? [] : entries.filter(entry =>
        filter.value === "all" || (filter.value === "approval" && entry.item.approval) ||
        filter.value === (entry.hit && entry.state !== "context" ? entry.item.status : "recheck"));
      page = Math.max(0, Math.min(page, Math.ceil(matches.length / pageSize) - 1));
      const first = page * pageSize;
      const visible = matches.slice(first, first + pageSize);
      tools.hidden = !available || !entries.length;
      paging.hidden = matches.length <= pageSize;
      previous.disabled = page === 0;
      next.disabled = first + pageSize >= matches.length;
      message.textContent = !available ? uiLabel("triage_unavailable") :
        !entries.length ? label("queue_empty") : !visible.length ? label("empty") :
          number(first + 1, 0) + "–" + number(first + visible.length, 0) + " / " + number(matches.length, 0);
      const nextRows = new Map();
      const view = visible.map(entry => {
        const key = entry.hit && !entry.item.approval ? JSON.stringify([entry.item.scope, entry.hit]) : JSON.stringify(entry);
        const row = rendered.get(key) || reviewQueueRow(status, feedback, entry);
        nextRows.set(key, row);
        row.refresh?.(entry);
        return row.element;
      });
      rendered = nextRows;
      if (view.length === rows.children.length && view.every((row,i) => row === rows.children[i])) return;
      const focus = rows.contains(document.activeElement) ? document.activeElement : null;
      rows.replaceChildren(...view);
      if (rows.contains(focus)) focus.focus({preventScroll:true});
      else if (focus) (tools.hidden ? body.parentElement.querySelector("summary") : filter)?.focus({preventScroll:true});
    }
    reviewUpdates.addEventListener("change", draw);
    draw();
  }

  function reviewQueueRow(status, feedback, entry) {
    const {item, state, hit} = entry;
    const row = document.createElement("article");
    row.dataset.reviewState = state;
    let scope;
    try { scope = JSON.parse(item.scope); } catch { scope = null; }
    const tab = Array.isArray(scope) && ["patterns", "markers", "motifs", "ending"].includes(scope[0]) ? scope[0] : null;
    const name = item.approval ? decisionText(item) :
      tab && typeof scope[3] === "string" && scope[3] ? scope[3] : label("queue_evidence");
    const heading = add(row, "div", null, "lt-row");
    add(heading, "strong", name);
    if (tab) {
      const context = ["inside", "outside", "unknown"].includes(scope[2]) ? " · " + label(scope[2]) : "";
      add(heading, "small", label(tab) + context, "ctl-note");
    }
    const reading = decisionText(item);
    if (item.approval) {
      if (!hit) add(row,"blockquote",item.approval.quote);
      if (item.approval.reason) add(row,"p",item.approval.reason);
      if (state === "context") {
        const now = data.chapters.find(ch => ch.n === data.positions[hit[0]]);
        add(row,"p",label("recheck") + " · " + item.approval.chapter + " → " +
          (now?.title || data.positions[hit[0]]),"ctl-note");
      }
    }
    if (!hit) {
      add(row, "p", label("recheck") + " · " + label("queue_" + state), "ctl-note");
      const previous = uiFormat("triage_previous_decision", {decision:reading, revision:item.source.slice(0, 8)});
      add(row, "p", previous + " · ¶ " + (item.index + 1), "ctl-note");
    }
    if (!hit || item.approval) {
      const action = item.approval ? label("approval_withdraw") : label("queue_discard");
      const remove = button(row,action,async () => {
        const index = data.reviews.queue.indexOf(entry);
        if (saving || !current() || !data.reviews.available || index < 0) return;
        const discard = {source:digest,analysis:data.reviews.analysis,revision:data.reviews.revision,entry:index};
        if (item.approval) discard.withdraw_approval = true;
        const focused = document.activeElement === remove;
        const confirmed = await window.LixityComponents.confirmAction(label("queue_discard_confirm"), action);
        if (!confirmed || saving || !current() || !remove.isConnected) return;
        remove.disabled = true;
        try {
          await writeReview({literary_traces:"discard",discard},feedback,"queue_discarded");
        } finally {
          remove.disabled = false;
          if (focused && document.activeElement === document.body) {
            (remove.isConnected ? remove : feedback).focus({preventScroll:true});
          }
        }
      });
      if (!hit) return {element:row, refresh:currentEntry => { entry = currentEntry; }};
    }
    const [index, start, end] = hit;
    const detail = add(row, "p", null, "ctl-note");
    function refresh(entry) {
      row.dataset.reviewState = entry.state;
      detail.textContent = [entry.state === "moved" ? label("queue_moved") : null,
        label("chapters") + " " + data.positions[index] + " · ¶ " + (index + 1)].filter(Boolean).join(" · ");
    }
    const passage = verifiedPassage(hit);
    if (!passage) {
      add(row, "p", reading, "ctl-note");
      add(row, "p", uiLabel("evidence_unavailable"), "ctl-note");
      return {element:row, refresh};
    }
    const {chars} = passage;
    const radius = 72;
    const clipped = Math.min(end,start + 2 * radius);
    const excerpt = add(row, "blockquote", (start > radius ? "…" : "") + chars.slice(Math.max(0,start-radius),start).join(""));
    add(excerpt, "mark", chars.slice(start,clipped).join("") + (clipped < end ? "…" : ""));
    excerpt.append(chars.slice(end,end+radius).join("") + (end + radius < chars.length ? "…" : ""));
    if (item.approval) {
      const edit = button(row,label("approval"),() => approvalDialog(hit,passage.quote,edit,item.approval.kind));
    } else reviewCard(row, {kind:tab === "markers"}, hit, item.scope, {feedback});
    read(status, row, [hit], hit, name);
    dossierAction(row, hit, () => [decisionText(decision(item.scope, hit)), item.approval?.reason].filter(Boolean).join(" · "));
    return {element:row, refresh:currentEntry => { entry = currentEntry; refresh(entry); }};
  }

  function queueShortcut(host) {
    const queue = document.getElementById("trace-queue");
    if (!queue) return;
    const shortcut = button(host, label("queue"), () => {
      queue.open = true;
      scrollAndFlash(queue, {block:"start", behavior:"instant"});
      queue.querySelector("summary").focus({preventScroll:true});
    });
    function refresh() {
      shortcut.hidden = data.reviews.available !== false && !data.reviews.queue?.length;
    }
    reviewUpdates.addEventListener("change", refresh);
    refresh();
  }

  function updateSampleProgress(progress, hits, scope) {
    progress.hidden = !data.reviews.available;
    if (progress.hidden) return;
    const totals = new Map();
    for (const hit of hits) {
      const state = decision(scope,hit).status;
      totals.set(state,(totals.get(state)||0)+1);
    }
    progress.textContent = Array.from(totals,([state,n])=>decisionLabel(state)+" "+n).join(" · ");
  }

  function catalogueResults(tab, query, variants) {
    const folded = text => text.normalize("NFC").toLocaleLowerCase(locale);
    const search = folded(query);
    const lookupForm = variants && search.length > 0 && !query.includes("|");
    const declared = group => lookupForm ? Object.entries(group.search_forms || {})
      .find(([form]) => folded(form) === search) : undefined;
    function describe(group) {
      const category = group.kind ? " · " + label(group.context) + " · " + label(group.kind) : "";
      return group.name + " × " + group.count + category;
    }
    const groups = data[tab].filter(group => folded(describe(group)).includes(search) || declared(group));
    if (!variants) return groups.map(group => ({group, title:describe(group)}));
    if (query) {
      let projectMatch = groups.findIndex(group => group.configured && folded(group.name) === search);
      const sharedForm = projectMatch < 0 && groups.some(group => declared(group)?.[1] === false);
      if (projectMatch < 0 && !sharedForm) {
        const aliases = groups.filter(group => declared(group)?.[1]);
        if (aliases.length === 1) projectMatch = groups.indexOf(aliases[0]);
      }
      if (projectMatch > 0) groups.unshift(groups.splice(projectMatch,1)[0]);
      const extra = literal(query,tab) || (sharedForm ? {name:query,count:0,chapters:{},hits:[],literal:true} : null);
      if (extra) groups.splice(projectMatch < 0 ? 0 : 1,0,extra);
    }
    const nameCounts = new Map();
    for (const group of groups) {
      const key = folded(group.name);
      nameCounts.set(key,(nameCounts.get(key) || 0) + 1);
    }
    return groups.map(group => {
      let title = describe(group);
      if (nameCounts.get(folded(group.name)) > 1) {
        const category = group.configured ? "project_motif" : group.literal ? "literal_search" : "automatic_match";
        title += " · " + label(category);
      }
      return {group,title};
    });
  }

  function catalogue(body, tab, status) {
    const variants = tab === "motifs" || tab === "ending";
    if (variants) add(body,"small",label("forms"));
    const tools = add(body, "div", null, "lt-row");
    const input = add(tools, "input");
    input.type = "search";
    input.className = "ctl";
    input.dataset.help = label(variants ? "forms" : tab + "_hint");
    input.maxLength = 180;
    input.placeholder = label("search");
    input.setAttribute("aria-label",input.placeholder);
    queueShortcut(tools);
    const host = add(body, "div");
    function filter() {
      host.replaceChildren();
      const rows = catalogueResults(tab,input.value.trim(),variants);
      if (!rows.length) return add(host,"p",label("empty"));
      const navigation = add(host, "div", null, "lt-row");
      const picker = select(navigation, label("select"), rows.map(({title},i) => [i,title]), show);
      const steps = add(navigation, "div", null, "lt-steps");
      steps.hidden = rows.length === 1;
      function step(direction, glyph, key) {
        const control = button(steps, glyph, () => {
          picker.selectedIndex += direction;
          picker.dispatchEvent(new Event("change"));
          if (control.disabled) picker.focus({preventScroll:true});
        });
        control.setAttribute("aria-label", uiLabel(key));
        control.dataset.help = uiLabel(key);
        return control;
      }
      const previous = step(-1, "←", "evidence_previous");
      const position = add(steps, "span", null, "ctl-note");
      position.setAttribute("role", "status");
      const next = step(1, "→", "evidence_next");
      const detail = add(host, "div");
      function show() {
        const {group} = rows[picker.selectedIndex];
        detail.replaceChildren();
        previous.disabled = picker.selectedIndex === 0;
        next.disabled = picker.selectedIndex === rows.length - 1;
        position.textContent = (picker.selectedIndex + 1) + " / " + rows.length;
        if (group.unmapped) {
          add(detail,"p",uiFormat("trace_motif_partial", {mapped:number(group.count - group.unmapped, 0),
            total:number(group.count, 0)}),"ctl-note");
        }
        if (!group.hits.length) {
          if (!group.unmapped) add(detail,"p",label("empty"));
          return;
        }
        const header = add(detail,"div",null,"lt-row");
        if (group.kind) add(header, "span", label(group.kind) + " · " + label(group.context), "lt-context");
        add(header, "span", label("examples") + " · " + group.hits.length + " / " + group.count, "ctl-note");
        if (group.dossier && document.getElementById("workspace-reader-toggle")) {
          const pin = button(header,uiLabel("research_dossier"),null);
          pin.dataset.help = uiLabel("research_dossier") + " · " + group.name;
          pin.dataset.workspaceDossier = group.dossier;
        }
        const scope = JSON.stringify([tab,group.kind,group.context,group.name,Boolean(group.configured)]);
        const progress = add(header,"span",null,"ctl-note");
        progress.setAttribute("role","status");
        const refresh = () => updateSampleProgress(progress,group.hits,scope);
        refresh();
        const cards = document.createElement("div");
        arcs(detail,group,cards);
        detail.append(cards);
        const pair = add(cards,"div",null,"lt-pair");
        const hits = group.hits;
        if (hits.length) example(pair,group,hits[0],status,scope,refresh,tab);
        if (hits.length > 1) example(pair,group,hits.at(-1),status,scope,refresh,tab);
        if (hits.length > 2) {
          const more = add(cards,"details",null,"lt-more panel-disclosure");
          add(more,"summary",label("examples") + " (+" + (hits.length - 2) + ")");
          const middle = add(more,"div",null,"lt-pair");
          for (const hit of hits.slice(1,-1)) example(middle,group,hit,status,scope,refresh,tab);
          if (variants && cards.querySelectorAll("article").length === hits.length)
            compareEndpoints(header,pair,middle,tab);
        }
      }
      show();
    }
    let timer;
    input.oninput = () => {
      clearTimeout(timer);
      if (!variants) return filter();
      host.replaceChildren();
      timer = setTimeout(() => {if (host.isConnected && data) filter();}, 180);
    };
    filter();
  }
  function example(host, group, hit, status, scope, refresh, tab) {
    const [index,a,b] = hit;
    const text = paragraphContent["p-" + index]?.[0];
    if (!text) return add(host,"p",label("missing"));
    const chars = Array.from(text);
    const card = add(host,"article");
    card.tabIndex = -1;
    card.dataset.chapter = data.positions[index];
    add(card,"small",label("chapters") + " · " + data.positions[index] + "  /  ¶ " + (index + 1));
    const excerpt = add(card,"blockquote",(a > 105 ? "…" : "") + chars.slice(Math.max(0,a-105),a).join(""));
    add(excerpt,"mark",chars.slice(a,b).join(""));
    excerpt.append(chars.slice(b,b+105).join("") + (chars.length > b+105 ? "…" : ""));
    if (tab === "ending") {
      const last = data.positions[index] === data.chapters.at(-1).n;
      add(card,"small",label(last ? "ending" : "earlier"),"ctl-note");
    }
    const nearby = group.nearby?.[data.positions[index]];
    if (nearby?.length) add(card,"p",label("context")+" · "+nearby.map(([w,n])=>n>1?w+" × "+n:w).join(", "),"ctl-note");
    const note = add(card,"p",null,"ctl-note");
    const recurrence = ["patterns","motifs","ending"].includes(tab);
    function showDecisions() {
      const local = approvals.get(index) || [];
      const labels = local.filter(({hit,item}) => item.approval.kind !== "dismissed" &&
        hit[1] <= a && hit[2] >= b).map(({item}) => decisionText(item));
      note.textContent = labels.join(" · ");
      note.hidden = !labels.length;
      const dismissed = recurrence && local.some(({hit,item}) =>
        item.approval.kind === "dismissed" && hit[1] === a && hit[2] === b);
      const fold = card.querySelector(":scope > details[data-dismissed]");
      if (dismissed && !fold) {
        const content = Array.from(card.childNodes);
        const collapsed = add(card,"details",null,"panel-disclosure");
        collapsed.dataset.dismissed = "";
        add(collapsed,"summary",label("approval_dismissed"));
        collapsed.append(...content);
      } else if (!dismissed && fold) {
        fold.firstElementChild.remove();
        fold.replaceWith(...fold.childNodes);
      }
    }
    const review = reviewCard(card,group,hit,scope,{refresh:() => {refresh(); showDecisions();}});
    if (review) dossierAction(review,hit,() => decisionText(decision(scope,hit)),group.dossier);
    read(status, card,group.hits,hit,group.name);
    showDecisions();
  }
})();
