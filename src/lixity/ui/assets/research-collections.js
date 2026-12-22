// Native collection editing; read-only catalogues keep only their shared filter.
var researchCollectionEditor = {context: null, id: "", entries: [], payload: null, pending: false};
var researchCollectionFields = ["r-dos-col-id", "r-dos-col-name", "r-dos-col-dossiers"];

function researchCollectionMembers() {
  var field = document.getElementById("r-dos-col-dossiers");
  return field && field.value ? field.value.split(",").map(function(id) { return id.trim(); }).filter(Boolean) : [];
}

function researchCollectionDirty() {
  return researchCollectionFields.some(function(id) {
    var field = document.getElementById(id);
    return field && field.value !== field.defaultValue;
  });
}

function researchCollectionContextCurrent() {
  return researchCollectionEditor.context && acceptResearchContext(researchCollectionEditor.context, {});
}

function resetResearchCollectionEditor(collection) {
  researchCollectionEditor.context = researchReadContext();
  researchCollectionEditor.id = collection ? collection.id : "";
  researchCollectionEditor.entries = collection ? collection.entries || [] : [];
  researchCollectionEditor.payload = researchDossiersPayload;
  var values = [collection ? collection.id : "", collection ? collection.name : "",
    collection ? (collection.dossier_ids || []).join(", ") : ""];
  researchCollectionFields.forEach(function(id, index) {
    var field = document.getElementById(id);
    if (field) field.value = field.defaultValue = values[index];
  });
  ["r-dos-col-save-btn", "r-dos-col-delete-btn"].forEach(function(id) {
    var button = document.getElementById(id);
    if (button) researchFormStatus(button, "", "");
  });
  updateResearchCollectionEditor();
}

function updateResearchCollectionEditor() {
  var host = document.getElementById("r-dos-col-members");
  if (!host) return;
  var state = researchCollectionEditor, ids = researchCollectionMembers();
  var current = Boolean(researchCollectionContextCurrent()), blocked = state.pending || !current;
  var name = document.getElementById("r-dos-col-name");
  document.getElementById("r-dos-col-heading").textContent = state.id
    ? uiFormat("research_dossier_collection_editing", {name: name.value}) : uiLabel("research_dossier_collection_new");
  var notice = document.getElementById("r-dos-col-context");
  notice.hidden = current || !state.context;
  notice.textContent = notice.hidden ? "" : uiLabel("research_dossier_collection_context_changed");
  var data = state.payload || {}, dossiers = data.dossiers || [];
  var picker = document.getElementById("r-dos-col-picker"), chosen = picker.value;
  var available = dossiers.filter(function(dossier) { return !ids.includes(dossier.id); });
  picker.replaceChildren(new Option(uiLabel(available.length ? "research_dossier_collection_choose" : "research_dossier_collection_no_available"), "", true, true));
  available.forEach(function(dossier) { picker.add(new Option(researchRecordLabel(dossier, "dossier"), dossier.id)); });
  if (available.some(function(dossier) { return dossier.id === chosen; })) picker.value = chosen;
  document.getElementById("r-dos-col-count").textContent = ids.length
    ? uiCountFormat("research_dossier_collection_selected_count", ids.length) : uiLabel("research_dossier_collection_selection_empty");
  host.replaceChildren();
  ids.forEach(function(id, index) {
    var entry = state.entries.find(function(item) { return item.dossier_id === id; });
    var dossier = dossiers.find(function(item) { return item.id === id; });
    var title = researchRecordLabel(dossier || entry, "dossier");
    var row = document.createElement("li"); row.dataset.colMemberId = id;
    var position = document.createElement("span"); position.className = "research-collection-position"; position.textContent = String(index + 1);
    var text = document.createElement("span"); text.className = "research-collection-member-title"; text.textContent = title;
    if (!dossier) {
      var unavailable = document.createElement("small"); unavailable.className = "ctl-note";
      unavailable.textContent = uiLabel("research_dossier_collection_missing"); text.appendChild(unavailable);
    }
    var actions = document.createElement("span"); actions.className = "research-collection-member-actions";
    [["up", "↑", index === 0], ["down", "↓", index === ids.length - 1], ["remove", "×", false]].forEach(function(spec) {
      var button = document.createElement("button"); button.type = "button"; button.className = "ctl";
      button.dataset.colAction = spec[0]; button.textContent = spec[1];
      button.title = uiFormat("research_dossier_collection_" + (spec[0] === "remove" ? "remove" : "move_" + spec[0]), {title: title});
      button.setAttribute("aria-label", button.title); button.disabled = blocked || spec[2]; actions.appendChild(button);
    });
    row.append(position, text, actions); host.appendChild(row);
  });
  // A stale draft remains readable to the shared unsaved-work guard and copyable.
  name.disabled = state.pending;
  name.readOnly = !current;
  picker.disabled = blocked || !available.length;
  document.getElementById("r-dos-col-add-btn").disabled = blocked || !picker.value;
  document.getElementById("r-dos-col-save-btn").disabled = blocked || !name.value.trim();
  document.getElementById("r-dos-col-delete-btn").disabled = blocked || !state.id;
  document.getElementById("r-dos-col-new-btn").disabled = state.pending;
  var filter = document.getElementById("r-dos-collection-select");
  if (filter) filter.disabled = state.pending;
}

function refreshResearchCollectionEditor(data) {
  var state = researchCollectionEditor;
  if (!state.context || (!researchCollectionContextCurrent() && !researchCollectionDirty())) {
    resetResearchCollectionEditor(null);
  } else if (researchCollectionContextCurrent()) {
    state.payload = data;
    if (!researchCollectionDirty() && !state.pending) {
      var collections = data.collections || data.dossier_collections || [];
      resetResearchCollectionEditor(collections.find(function(collection) { return collection.id === state.id; }) || null);
    } else updateResearchCollectionEditor();
  } else updateResearchCollectionEditor();
}

function newResearchCollectionId() {
  var collections = (researchDossiersPayload && (researchDossiersPayload.collections || researchDossiersPayload.dossier_collections)) || [];
  var id;
  do {
    var random = window.crypto.randomUUID ? window.crypto.randomUUID().replace(/-/g, "") :
      Array.from(window.crypto.getRandomValues(new Uint32Array(4))).map(function(value) { return value.toString(16).padStart(8, "0"); }).join("");
    id = "collection-" + random;
  } while (collections.some(function(collection) { return collection.id === id; }));
  return id;
}

async function confirmDiscardCollection() {
  var context = researchReadContext();
  var draft = JSON.stringify(fieldSnapshot(researchCollectionFields));
  var confirmed = await window.LixityComponents.confirmAction(uiLabel("research_dossier_collection_discard_confirm"),
    uiLabel("research_dossier_changes_discard"));
  return confirmed && !researchCollectionEditor.pending && acceptResearchContext(context, {}) &&
    JSON.stringify(fieldSnapshot(researchCollectionFields)) === draft;
}

async function selectResearchCollectionEditor(select, chosen) {
  if (researchCollectionEditor.pending) return;
  if (researchCollectionDirty()) {
    var context = researchReadContext();
    var previous = Array.from(select.options).find(function (option) { return option.defaultSelected; })?.value || "all";
    var confirmed = await confirmDiscardCollection();
    if (!select.isConnected || select.value !== chosen.id || !acceptResearchContext(context, {})) return;
    if (!confirmed) {
      select.value = previous;
      return;
    }
    var collections = researchDossiersPayload?.collections || researchDossiersPayload?.dossier_collections || [];
    chosen = collections.find(function (collection) { return collection.id === select.value; });
    if (!chosen) {
      select.value = previous;
      return;
    }
  }
  resetResearchCollectionEditor(chosen);
}

document.addEventListener("change", function(event) {
  if (event.target.id === "r-dos-col-picker") updateResearchCollectionEditor();
});

document.addEventListener("input", function(event) {
  if (event.target.id === "r-dos-col-name") updateResearchCollectionEditor();
});

document.addEventListener("click", async function(event) {
  var state = researchCollectionEditor;
  var newButton = event.target.closest("#r-dos-col-new-btn");
  if (newButton) {
    if (state.pending || (researchCollectionDirty() && !await confirmDiscardCollection()) || !newButton.isConnected) return;
    resetResearchCollectionEditor(null);
    var filter = document.getElementById("r-dos-collection-select");
    if (filter) filter.value = "all";
    renderResearchDossiersView(researchDossiersPayload);
    document.getElementById("r-dos-col-name").focus();
    window.LixityResearchDrafts?.syncDesktopDirty();
    return;
  }
  var memberAction = event.target.closest("[data-col-action]");
  var addButton = event.target.closest("#r-dos-col-add-btn");
  if (memberAction || addButton) {
    if (state.pending || !researchCollectionContextCurrent()) { updateResearchCollectionEditor(); return; }
    var ids = researchCollectionMembers(), focusId, action = memberAction && memberAction.dataset.colAction;
    if (addButton) {
      var picker = document.getElementById("r-dos-col-picker");
      if (!picker.value || ids.includes(picker.value)) return;
      ids.push(picker.value); picker.value = "";
    } else {
      focusId = memberAction.closest("[data-col-member-id]").dataset.colMemberId;
      var index = ids.indexOf(focusId), offset = action === "up" ? -1 : 1;
      if (action === "remove") ids.splice(index, 1);
      else if (index + offset >= 0 && index + offset < ids.length) {
        ids.splice(index, 1); ids.splice(index + offset, 0, focusId);
      }
    }
    document.getElementById("r-dos-col-dossiers").value = ids.join(", ");
    updateResearchCollectionEditor();
    var focusRow = Array.from(document.querySelectorAll("#r-dos-col-members [data-col-member-id]")).find(function(row) { return row.dataset.colMemberId === focusId; });
    if (focusRow) {
      var focusAction = focusRow.querySelector('[data-col-action="' + action + '"]');
      if (focusAction.disabled) focusAction = focusRow.querySelector("button:not(:disabled)");
      if (focusAction) focusAction.focus();
    } else document.getElementById("r-dos-col-name").focus();
    return;
  }
  var button = event.target.closest("#r-dos-col-save-btn, #r-dos-col-delete-btn");
  if (!button || state.pending) return;
  if (!researchCollectionContextCurrent()) { updateResearchCollectionEditor(); return; }
  var deleting = button.id === "r-dos-col-delete-btn", name = document.getElementById("r-dos-col-name");
  if (!deleting && (!name.value.trim() || !name.reportValidity())) return;
  var idField = document.getElementById("r-dos-col-id");
  if (!deleting && !idField.value) idField.value = newResearchCollectionId();
  var payload = {action: deleting ? "delete_collection" : "save_collection", collection_id: idField.value};
  if (!deleting) { payload.name = name.value.trim(); payload.dossier_ids = researchCollectionMembers(); }
  var submitted = fieldSnapshot(researchCollectionFields), context = researchReadContext();
  if (deleting) {
    if (!state.id || state.id !== payload.collection_id) return;
    var confirmed = await window.LixityComponents.confirmAction(
      uiFormat("research_dossier_collection_delete_confirm", {name: name.defaultValue || name.value}),
      uiLabel("research_dossier_collection_delete"));
    if (!confirmed || !button.isConnected || state.pending || !acceptResearchContext(context, {}) ||
        JSON.stringify(fieldSnapshot(researchCollectionFields)) !== JSON.stringify(submitted)) return;
  }
  state.pending = true;
  try {
    // The shared submitter rejects disabled triggers. Let it claim the
    // button before disabling the rest of the editor.
    var pending = submitResearchForm(button, "research-dossier", payload, researchCollectionFields, [], "research_dossier_complete", function() {});
    updateResearchCollectionEditor();
    var result = await pending;
    if (!result || !result.ok || !acceptResearchContext(context, result)) return;
    if (JSON.stringify(fieldSnapshot(researchCollectionFields)) === JSON.stringify(submitted)) {
      if (deleting) resetResearchCollectionEditor(null);
      else {
        state.id = payload.collection_id;
        researchCollectionFields.forEach(function(id) { var field = document.getElementById(id); field.defaultValue = field.value; });
      }
    }
    // Collection writes return their filtered view; the chooser needs the full catalogue.
    var refreshed = await refreshResearchDossiers(null, null, true);
    if (!refreshed && acceptResearchContext(context, result)) {
      researchFormStatus(button, uiLabel("research_load_dossiers_failed"), "err");
    } else if (refreshed && acceptResearchContext(context, result)) {
      var select = document.getElementById("r-dos-collection-select");
      if (select) select.value = deleting ? "all" : state.id;
      renderResearchDossiersView(researchDossiersPayload);
    }
  } catch (error) {
    if (acceptResearchContext(context, {})) researchFormStatus(button, error.message || uiLabel("research_status_unavailable"), "err");
  } finally { state.pending = false; updateResearchCollectionEditor(); }
});

function collectionFileSelect() {
  var field = document.createElement("select");
  field.className = "ctl";
  return field;
}

function renderCollectionFileCheck(bar, collection) {
  var previous = bar.querySelector("[data-collection-check]");
  var context = researchReadContext();
  var identity = collection && JSON.stringify([context.projectId, context.token, collection.id, collection.entries]);
  if (previous && previous.checkIdentity === identity) return;
  if (previous) previous.remove();
  if (!collection) return;
  var panel = document.createElement("details");
  panel.dataset.collectionCheck = collection.id;
  panel.checkIdentity = identity;
  var summary = document.createElement("summary");
  summary.textContent = uiLabel("research_check_files");
  panel.appendChild(summary);
  var picker = document.createElement("input");
  picker.type = "file";
  picker.multiple = true;
  picker.accept = ".md,.markdown,text/markdown,text/plain";
  picker.setAttribute("aria-label", uiLabel("research_check_files"));
  panel.appendChild(picker);
  var entries = collection.entries || [];
  var storageKey = JSON.stringify(["lixity-dossier-files", context.projectId, collection.id]);
  var rows = entries.map(function(entry) {
    var label = document.createElement("label");
    label.textContent = (entry.title || entry.dossier_id) + " · " +
      (entry.status === "available" ? uiFormat("research_revision_number", {revision: entry.revision}) :
        uiLabel("research_dossier_collection_missing"));
    var choice = collectionFileSelect();
    choice.add(new Option(uiLabel("research_check_unassigned"), ""));
    choice.disabled = entry.status !== "available";
    var result = document.createElement("pre");
    label.appendChild(choice);
    var group = document.createElement("div"), detail = document.createElement("details");
    var caption = document.createElement("summary");
    caption.textContent = uiLabel("research_check_different");
    detail.append(caption, result);
    detail.hidden = true;
    var outcome = document.createElement("small");
    outcome.className = "ctl-note";
    group.append(label, outcome, detail);
    panel.appendChild(group);
    return {entry: entry, outcome: outcome, choice: choice, group: group, detail: detail, result: result};

  });
  var run = document.createElement("button"), save = document.createElement("button");
  var status = document.createElement("p");
  status.setAttribute("role", "status");
  [run, save].forEach(function(button) { button.type = "button"; button.className = "ctl"; });
  run.textContent = uiLabel("research_check_now");
  save.textContent = uiLabel("research_check_save");
  panel.append(run, save, status);
  var filter = collectionFileSelect();
  filter.setAttribute("aria-label", uiLabel("research_check_files"));
  [["all", "research_filter_all"], ["different", "research_check_different"],
    ["unassigned", "research_check_unassigned"]].forEach(function(option) {
    filter.add(new Option(uiLabel(option[1]), option[0]));
  });
  filter.hidden = true;
  panel.insertBefore(filter, picker.nextSibling);
  filter.addEventListener("change", function() {
    rows.forEach(function(row) { row.group.hidden = filter.value !== "all" && filter.value !== row.state; });
  });
  bar.appendChild(panel);
  function invalidate() {
    status.textContent = "";
    filter.hidden = true;
    filter.value = "all";
    rows.forEach(function(row) {
      row.group.hidden = row.detail.open = false;
      row.detail.hidden = true;
      row.result.textContent = "";
      row.outcome.textContent = "";
    });
  }
  rows.forEach(function(row) { row.choice.addEventListener("change", invalidate); });
  picker.addEventListener("change", function() {
    invalidate();
    var saved = {};
    try { saved = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch (_) { /* Optional local assignments. */ }
    var files = Array.from(picker.files);
    rows.forEach(function(row) {
      row.choice.length = 1;
      if (row.entry.status !== "available") return;
      var matches = [];
      files.forEach(function(file, index) {
        row.choice.add(new Option(file.name + " (" + (index + 1) + ")", String(index)));
        if (saved[row.entry.dossier_id] === file.name) matches.push(index);
      });
      if (matches.length === 1) row.choice.value = String(matches[0]);
    });
  });
  save.addEventListener("click", function() {
    var assignments = {};
    rows.forEach(function(row) {
      if (row.choice.value === "") return;
      var name = picker.files[row.choice.value].name;
      if (Array.from(picker.files).filter(function(file) { return file.name === name; }).length === 1) {
        assignments[row.entry.dossier_id] = name;
      }
    });
    try {
      localStorage.setItem(storageKey, JSON.stringify(assignments));
      status.textContent = uiLabel("research_check_saved");
    } catch (_) { status.textContent = uiLabel("research_check_failed"); }
  });
  run.addEventListener("click", async function() {
    invalidate();
    run.disabled = picker.disabled = save.disabled = true;
    rows.forEach(function(row) { row.choice.disabled = true; });
    var compared = 0, identical = 0, assigned = new Set();
    try {
      for (var row of rows) {
        if (!panel.isConnected || !acceptResearchContext(context, {})) return;
        var entry = row.entry;
        if (row.choice.value === "") {
          row.state = entry.status === "available" ? "unassigned" : "unavailable";
          continue;
        }
        var file = picker.files[row.choice.value];
        assigned.add(row.choice.value);
        try {
          var detail = await researchApiGet("research/dossiers?id=" + encodeURIComponent(entry.dossier_id) +
            "&revision=" + encodeURIComponent(entry.revision));
          if (!acceptResearchContext(context, detail) || detail.id !== entry.dossier_id ||
              detail.revision !== entry.revision || detail.availability || typeof detail.body !== "string") throw new Error();
          var report = await compareDossierFile(file, detail.body);
          row.result.textContent = report;
          compared++;
          row.state = report === uiLabel("research_compare_identical") ? "identical" : "different";
          if (row.state === "identical") {
            identical++;
            row.outcome.textContent = report;
          } else row.detail.hidden = false;
        } catch (error) {
          row.state = "error";
          row.outcome.textContent = uiLabel("research_check_failed");
        }
      }
      filter.hidden = false;
      var extra = Array.from(picker.files).filter(function(_, index) { return !assigned.has(String(index)); });
      status.textContent = uiFormat("research_check_summary", {compared:compared, total:rows.length, identical:identical,
        different:compared - identical}) + (extra.length ? " · " + uiLabel("research_check_unused") + " " +
        extra.map(function(file) { return file.name; }).join(", ") : "");
    } finally {
      run.disabled = picker.disabled = save.disabled = false;
      rows.forEach(function(row) { row.choice.disabled = row.entry.status !== "available"; });
    }
  });
}
