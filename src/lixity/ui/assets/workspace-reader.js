(function () {
  "use strict";
  var container = document.getElementById("workspace-reader");
  var bridge = window.LixityWorkspaceReader;
  if (!container || !bridge || !container.dataset.projectToken) return;
  var toggle = document.getElementById("workspace-reader-toggle");
  var panel = document.getElementById("workspace-reader-panel");
  var layout = document.getElementById("workspace-reader-layout");
  var colField = document.getElementById("workspace-reader-collection-field");
  var colSelect = document.getElementById("workspace-reader-collection");
  var select = document.getElementById("workspace-reader-dossier");
  var picker = document.getElementById("workspace-reader-picker");
  var pickerHeading = picker.querySelector("summary");
  var refresh = document.getElementById("workspace-reader-refresh");
  var close = document.getElementById("workspace-reader-close");
  var associations = document.getElementById("workspace-reader-associations");
  var associationsField = document.getElementById("workspace-reader-associations-field");
  var status = document.getElementById("workspace-reader-status");
  var body = document.getElementById("workspace-reader-body");
  if (!toggle) return;
  var enabled = false, requestSerial = 0, projectId = null, lastCatalogue = null, requestedDossier = null;
  function syncTextAssociations(available) {
    if (!associations || !associationsField) return;
    associationsField.hidden = !available;
    body.toggleAttribute("data-hide-dossier-text-associations", available && !associations.checked);
  }
  if (associations && associationsField) {
    var associationPreference = "lixity.manuscript.dossier-text-associations";
    try { associations.checked = localStorage.getItem(associationPreference) !== "0"; }
    catch (_) { /* The display control works without persistence. */ }
    associations.addEventListener("change", function() {
      syncTextAssociations(!associationsField.hidden);
      try { localStorage.setItem(associationPreference, associations.checked ? "1" : "0"); }
      catch (_) { /* Local display preference only. */ }
    });
  }
  function current(serial, projectToken, researchToken) {
    return enabled && serial === requestSerial && projectToken === container.dataset.projectToken &&
      researchToken === bridge.contextToken();
  }
  function message(text, state) {
    window.LixityComponents.setStatus(status, text, state);
  }
  function pending(value) {
    select.disabled = refresh.disabled = value;
    if (colSelect) colSelect.disabled = value;
    panel.setAttribute("aria-busy", String(value));
  }
  function populateDossiers(result, selectedId) {
    var dossiers = result.dossiers || [];
    var collections = result.collections || result.dossier_collections || [];
    var unassignedIds = result.unassigned_dossier_ids || [];
    var selectedCol = colSelect ? (colSelect.value || "all") : "all";
    if (colField && colSelect) {
      colField.hidden = !collections.length;
      colSelect.replaceChildren();
      var allOpt = document.createElement("option");
      allOpt.value = "all";
      allOpt.textContent = bridge.label("research_dossier_collection_all");
      colSelect.appendChild(allOpt);
      collections.forEach(function(col) {
        var opt = document.createElement("option");
        opt.value = col.id;
        opt.textContent = col.name + " (" + (col.available_count || 0) + ")";
        colSelect.appendChild(opt);
      });
      var unassignedOpt = document.createElement("option");
      unassignedOpt.value = "unassigned";
      unassignedOpt.textContent = bridge.label("research_dossier_collection_unassigned") + " (" + unassignedIds.length + ")";
      colSelect.appendChild(unassignedOpt);
      if (selectedCol !== "all" && selectedCol !== "unassigned" && !collections.some(function(c) { return c.id === selectedCol; })) {
        selectedCol = "all";
      }
      if (selectedId && selectedCol !== "all") {
        var activeCheck = collections.find(function(c) { return c.id === selectedCol; });
        var inSelection = activeCheck
          ? (activeCheck.entries || []).some(function(e) { return e.status === "available" && e.dossier_id === selectedId; })
          : unassignedIds.includes(selectedId);
        if (!inSelection && dossiers.some(function(d) { return d.id === selectedId; })) {
          selectedCol = "all";
        }
      }
      colSelect.value = selectedCol;
    }
    var byId = Object.fromEntries(dossiers.map(function(d) { return [d.id, d]; }));
    var activeCollection = collections.find(function(c) { return c.id === selectedCol; }) || null;
    var visible = dossiers;
    if (activeCollection) {
      visible = (activeCollection.entries || []).filter(function(entry) { return entry.status === "available"; }).map(function(entry) { return byId[entry.dossier_id]; }).filter(Boolean);
    } else if (selectedCol === "unassigned") {
      var unassignedSet = new Set(unassignedIds);
      visible = dossiers.filter(function(d) { return unassignedSet.has(d.id); });
    }
    var placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = bridge.label("reader_choose");
    select.replaceChildren(placeholder);
    visible.forEach(function(dossier) {
      var option = document.createElement("option");
      option.value = dossier.id;
      option.textContent = dossier.title;
      select.appendChild(option);
    });
    select.value = visible.some(function(d) { return d.id === selectedId; }) ? (selectedId || "") : "";
  }
  function query(id) {
    var params = new URLSearchParams();
    params.set("project_token", container.dataset.projectToken);
    if (id) params.set("id", id);
    return "research/dossiers?" + params.toString();
  }
  function characterRefresh(detail, isCurrent) {
    if (window.LixitySite.readOnly || detail.character_analysis_available !== true || detail.availability) return;
    var area = document.createElement("div");
    area.className = "ctl-group";
    var open = document.createElement("button");
    open.type = "button"; open.className = "ctl";
    open.textContent = bridge.label("research_dossier_draft_stage_existing");
    var status = document.createElement("p");
    status.className = "ctl-note"; status.setAttribute("role", "status");
    var preview = document.createElement("div");
    area.append(open, status, preview);
    body.appendChild(area);
    open.addEventListener("click", async function() {
      preview.replaceChildren();
      var context = {project_token: container.dataset.projectToken, research_token: bridge.contextToken(),
        source_sha256: document.body.dataset.manuscriptSourceSha256, dossier_id: detail.id};
      var endpoint = API + "/research-character-refresh";
      open.disabled = true;
      status.textContent = bridge.label("research_loading");
      var data = await LixityComponents.postJson(endpoint, context);
      if (!isCurrent()) return;
      open.disabled = false;
      if (!data.ok || data.schema_version !== "research-character-dossier-refresh-preview-local/1" ||
          data.existing_dossier?.id !== detail.id || data.existing_dossier.revision !== detail.revision ||
          data.existing_dossier.project_id !== detail.project_id || data.source_sha256 !== context.source_sha256 ||
          !/^[0-9a-f]{64}$/.test(data.preview_sha256) || typeof data.staged_body !== "string") {
        status.textContent = bridge.errorText(data); return;
      }
      if (!data.changed) {
        status.textContent = bridge.label("research_dossier_draft_staged_same"); return;
      }
      status.textContent = "";
      var text = document.createElement("textarea");
      text.className = "ctl"; text.style.inlineSize = "100%"; text.rows = 12;
      text.readOnly = true; text.value = data.staged_body;
      text.setAttribute("aria-label", bridge.label("research_dossier_draft_stage_existing"));
      var apply = document.createElement("button");
      apply.type = "button"; apply.className = "ctl primary";
      apply.textContent = bridge.label("research_character_refresh_apply");
      preview.append(text, apply);
      text.focus();
      apply.addEventListener("click", async function() {
        if (!isCurrent()) return;
        apply.disabled = true; open.disabled = true;
        status.textContent = bridge.label("form_saving");
        var saved = await LixityComponents.postJson(endpoint,
          Object.assign({}, context, {expected_preview_sha256:data.preview_sha256}));
        if (!isCurrent()) return;
        if (!saved.ok) {
          preview.replaceChildren(); open.disabled = false;
          status.textContent = bridge.errorText(saved); open.focus(); return;
        }
        await loadDossier(detail.id, true);
      });
    });
  }
  function addLiteraryReferences(text, archive, isCurrent) {
    if (!window.LixityReadRanges || typeof text !== "string" || typeof paragraphContent !== "object") return;
    const reference = /^Lixity\/2 · (urn:uuid:[a-f0-9-]{36}) · ([a-f0-9]{64}) · ([a-f0-9]{64}) · ([a-f0-9]{64}) · L(\d+) · ¶ (\d+) · (\d+)–(\d+)$/gm;
    const legacy = /^Lixity · [a-f0-9]{64} · ¶ (\d+) · \d+–\d+$/gm;
    function link(ordinal, locate) {
      const jump = document.createElement("button");
      jump.type = "button";
      jump.className = "ctl ctl-sm";
      jump.textContent = bridge.label("triage_read") + " · ¶ " + ordinal;
      jump.disabled = !locate();
      if (jump.disabled) jump.textContent += " · " + bridge.label("trace_recheck");
      jump.onclick = () => {
        if (!isCurrent()) return;
        const range = locate();
        if (!range || !window.LixityReadRanges(range[3],[range],0,jump))
          message(bridge.label("evidence_unavailable"), "err");
      };
      body.appendChild(jump);
    }
    for (const [,project,edition,source,paragraph,line,ordinal,start,end] of text.matchAll(reference)) {
      link(ordinal, () => {
        const i = Number(ordinal) - 1, a = Number(start), b = Number(end);
        const panel = document.getElementById("p-"+i);
        if (archive !== project || edition !== document.body.dataset.literarySource ||
            source !== document.body.dataset.manuscriptSourceSha256 ||
            panel?.dataset.paragraphSha256 !== paragraph || panel.dataset.start !== line ||
            !Number.isSafeInteger(b) || a < 0 || a >= b) return null;
        const chars = Array.from(paragraphContent["p-"+i]?.[0] || "");
        return b <= chars.length ? [i,a,b,chars.slice(a,b).join("")] : null;
      });
    }
    // Older links lack the edition and paragraph identity needed to verify a jump.
    for (const [,ordinal] of text.matchAll(legacy)) link(ordinal, () => null);
  }
  async function loadDossier(id, restoreFocus, compactSelection) {
    var serial = ++requestSerial;
    var projectToken = container.dataset.projectToken, researchToken = bridge.contextToken();
    pickerHeading.textContent = bridge.label("reader_choose");
    picker.open = true;
    body.replaceChildren();
    syncTextAssociations(false);
    if (!id) { message(bridge.label("reader_choose")); pending(false); return; }
    pending(true);
    message(bridge.label("research_loading"), "loading");
    var result = await bridge.read(query(id));
    if (!current(serial, projectToken, researchToken)) return;
    pending(false);
    if (!result.ok || result.id !== id || (projectId && result.project_id !== projectId)) {
      message(bridge.errorText(result, bridge.label("reader_error")), "err");
      return;
    }
    var heading = document.createElement("h3");
    heading.textContent = result.title || bridge.label("reader_title");
    body.appendChild(heading);
    addLiteraryReferences(result.body, result.project_id, () => current(serial, projectToken, researchToken));
    characterRefresh(result, function() { return current(serial, projectToken, researchToken); });
    var content = document.createElement("div");
    content.innerHTML = bridge.renderDossier(result);
    body.appendChild(content);
    bridge.enhanceDossier(content, result, function() { return current(serial, projectToken, researchToken); }, syncTextAssociations);
    message(bridge.label("reader_saved") + " " + bridge.label("research_revision_number").replace("{revision}", result.revision || 1));
    pickerHeading.textContent = bridge.label("reader_choose") + " · " + heading.textContent;
    if (compactSelection && panel.clientWidth < 480) {
      picker.open = false;
      if (document.activeElement === document.body || picker.contains(document.activeElement)) pickerHeading.focus();
    }
    if (restoreFocus) select.focus({preventScroll:true});
  }
  async function openDossiers(selectedId) {
    picker.open = true;
    pickerHeading.textContent = bridge.label("reader_choose");
    var serial = ++requestSerial;
    var projectToken = container.dataset.projectToken, researchToken = bridge.contextToken();
    pending(true);
    body.replaceChildren();
    syncTextAssociations(false);
    message(bridge.label("research_loading"), "loading");
    var result = await bridge.read(query());
    if (!current(serial, projectToken, researchToken)) return;
    pending(false);
    if (!result.ok) { message(bridge.errorText(result, bridge.label("reader_error")), "err"); return; }
    projectId = result.project_id || null;
    lastCatalogue = result;
    populateDossiers(result, selectedId);
    if (!(result.dossiers || []).length) { message(bridge.label("research_no_dossiers")); return; }
    await loadDossier(select.value);
  }
  function setEnabled(value, selectedId) {
    var alreadyOpen = enabled;
    // The display subscriber opens a newly requested tool. Retain the explicit
    // ID separately: its option may not exist until that catalogue arrives.
    requestedDossier = value && selectedId ? selectedId : null;
    window.LixityWorkbench.dispatch({type: "tool", value: value ? "dossier" : "none"});
    if (value && selectedId && alreadyOpen) openDossiers(selectedId);
    requestedDossier = null;
  }
  window.LixityWorkbench.subscribe(function(state, previous) {
    var active = state.contextTool === "dossier" && state.surface === "document";
    panel.hidden = !active;
    toggle.setAttribute("aria-expanded", String(active));
    if (active === enabled) return;
    enabled = active; ++requestSerial;
    if (active) openDossiers(requestedDossier || select.value);
    else pending(false);
    document.dispatchEvent(new CustomEvent("lixity:companion-change", {detail: active}));
  });
  toggle.disabled = false;
  toggle.addEventListener("click", function() { setEnabled(!enabled); });
  function focusToggleUnlessReturning() {
    if (!window.LixityReader || !window.LixityReader.contextFocusReturnPending()) toggle.focus();
  }
  if (close) close.addEventListener("click", function() { setEnabled(false); focusToggleUnlessReturning(); });
  if (colSelect) colSelect.addEventListener("change", function() {
    if (!lastCatalogue) return;
    var previousDossier = select.value;
    populateDossiers(lastCatalogue, previousDossier);
    if (select.value !== previousDossier || !select.value) loadDossier(select.value);
  });
  select.addEventListener("change", function() { loadDossier(select.value, false, true); });
  refresh.addEventListener("click", function() { openDossiers(select.value); });
  document.addEventListener("lixity:dossier-withdrawn", function(event) {
    var withdrawn = event.detail;
    if (withdrawn.token !== bridge.contextToken() || (projectId && withdrawn.projectId !== projectId)) return;
    var selected = select.value;
    lastCatalogue = null;
    if (selected === withdrawn.id) {
      body.replaceChildren();
      syncTextAssociations(false);
      select.value = "";
    }
    Array.from(select.options).find(function(option) { return option.value === withdrawn.id; })?.remove();
    if (enabled) openDossiers(select.value);
  });
  panel.addEventListener("keydown", function(event) {
    if (window.LixityWorkbench.state().view !== "analysis" || event.key !== "Escape" || event.defaultPrevented) return;
    if (event.target.closest("details[open]")) return;
    event.preventDefault();
    setEnabled(false);
    focusToggleUnlessReturning();
  });
  document.addEventListener("click", function(event) {
    var pin = event.target.closest("[data-workspace-dossier]");
    if (!pin) return;
    bridge.switchView("analysis");
    setEnabled(true, pin.dataset.workspaceDossier);
    scrollAndFlash(panel);
    select.focus({preventScroll: true});
  });
})();

// The manuscript/dossier split offers the same operation by pointer or keyboard.
(function() {
  "use strict";
  var divider = document.getElementById("workspace-reader-divider");
  var layout = document.getElementById("workspace-reader-layout");
  if (!divider || !layout) return;
  var share = 62, dragging = false, anchor = null;
  try {
    var stored = Number(localStorage.getItem("lixity.manuscript.split"));
    if (stored >= 35 && stored <= 75) share = stored;
  } catch (_) { /* The split works without persistence. */ }
  function update(value) {
    share = Math.min(75, Math.max(35, value));
    layout.style.setProperty("--manuscript-share", share + "%");
    divider.setAttribute("aria-valuenow", String(Math.round(share)));
    try { localStorage.setItem("lixity.manuscript.split", String(share)); } catch (_) { /* Local display preference only. */ }
    window.dispatchEvent(new Event("resize"));
  }
  update(share);
  divider.addEventListener("keydown", function(event) {
    var next = event.key === "ArrowLeft" ? share - 5 : event.key === "ArrowRight" ? share + 5 :
      event.key === "Home" ? 35 : event.key === "End" ? 75 : null;
    if (next === null) return;
    event.preventDefault();
    anchor = window.LixityReader && window.LixityReader.captureForRestore();
    update(next);
    if (window.LixityReader) window.LixityReader.restore(anchor);
  });
  divider.addEventListener("pointerdown", function(event) {
    if (event.button !== 0) return;
    dragging = true; anchor = window.LixityReader && window.LixityReader.captureForRestore();
    divider.setPointerCapture(event.pointerId); event.preventDefault();
  });
  divider.addEventListener("pointermove", function(event) {
    if (!dragging) return;
    var rect = layout.getBoundingClientRect();
    update((event.clientX - rect.left) / rect.width * 100);
  });
  function finish() {
    if (!dragging) return;
    dragging = false;
    if (window.LixityReader) window.LixityReader.restore(anchor);
  }
  divider.addEventListener("pointerup", finish);
  divider.addEventListener("pointercancel", finish);
  divider.addEventListener("lostpointercapture", finish);
})();
