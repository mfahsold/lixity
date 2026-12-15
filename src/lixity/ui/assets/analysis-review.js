// Tense observations and author decisions remain separate from manuscript work markers.
(function() {
  "use strict";
  var panel = document.getElementById("flags");
  if (!panel) return;
  var rows = Array.from(panel.querySelectorAll(".flag-row"));
  var chapter = document.getElementById("triage-chapter");
  var severity = document.getElementById("triage-severity");
  var filter = document.getElementById("triage-status-filter");
  var progress = document.getElementById("triage-progress");
  var next = document.getElementById("triage-next");
  var status = document.getElementById("triage-save-status");
  var setStatus = window.LixityComponents.setStatus;
  var reload = document.getElementById("triage-reload");
  var native = panel.dataset.reviewCapable === "true" && !window.LixitySite.readOnly;
  if (!rows.length && !native) return;
  var accepted = null, pending = false, cursor = null;
  var draftScope = null, requestedRow = null;
  function token() { return document.body.dataset.manuscriptProjectToken; }
  function label(key) { return uiLabel("triage_" + key); }
  var signal = document.getElementById("triage-signal");
  var reset = document.getElementById("triage-reset");
  var refine = document.getElementById("triage-refine");
  var selection = document.getElementById("triage-selection");
  var empty = document.getElementById("triage-empty");
  var table = panel.querySelector(".flags-wrap");
  var filters = [chapter, signal, severity, filter].filter(Boolean);
  var signals = new Map(rows.map(function(row) { return [row, row.dataset.triageSignals.split(" ")]; }));
  var sourceOrder = rows.slice().sort(function(a, b) {return Number(a.dataset.reviewLine) - Number(b.dataset.reviewLine);});
  var landing = document.querySelector("#analysis-next-passage [data-review-tense]");
  var reason = document.getElementById("review-passage-reason");
  var first = landing && reason && {description:reason.textContent, title:landing.textContent,
    target:landing.dataset.target, line:landing.dataset.line};
  function unfinished(row) {
    return ["unreviewed", "stale", "later"].includes(row.dataset.reviewState);
  }
  function updateLanding() {
    if (!native || !first) return;
    var row = accepted && (sourceOrder.find(function(item) {
      return unfinished(item) && item.dataset.reviewState !== "later";
    }) || sourceOrder.find(unfinished));
    var complete = accepted && !row;
    var resume = row && (row.dataset.target !== first.target || row.dataset.reviewState !== "unreviewed");
    landing.hidden = Boolean(complete);
    landing.dataset.target = resume ? row.dataset.target : first.target;
    landing.dataset.line = resume ? row.dataset.reviewLine : first.line;
    landing.setAttribute("href", "#" + landing.dataset.target);
    landing.textContent = resume ? label("continue") : first.title;
    reason.textContent = complete ? label("finished") : resume ? uiFormat("review_passage_candidate", {
      chapter:row.dataset.triageChapter, line:row.dataset.reviewLine,
      reason:row.querySelector(".triage-reason summary").textContent
    }) + " " + label(row.dataset.reviewState) : first.description;
  }
  function matches(row, control) {
    if (!control.value) return true;
    if (control === chapter) return row.dataset.triageChapter === control.value;
    if (control === severity) return row.dataset.triageSeverity === control.value;
    if (control === signal) return signals.get(row).includes(control.value);
    return !accepted || (filter.value === "pending" ? unfinished(row) : row.dataset.reviewState === filter.value);
  }
  function visible() { return rows.filter(function(row) {return !row.hidden;}); }
  function apply() {
    rows.forEach(function(row) {
      row.hidden = !filters.every(function(control) { return matches(row, control); });
    });
    var count = visible().length;
    progress.textContent = uiFormat("triage_progress", {shown:count, total:rows.length}) +
      (accepted ? " · " + uiFormat("triage_completed", {completed:accepted.completed, total:accepted.total}) : "") +
      (accepted && accepted.unmatched_decisions ? " · " + uiCountFormat("triage_unmatched", accepted.unmatched_decisions) : "");
    if (filter) filter.disabled = !accepted;
    if (selection) {
      // Keep long translated values and chapter names readable when native selects elide them.
      var selected = filters.filter(function(control) { return control.value && !control.disabled; });
      selection.textContent = selected.map(function(control) { return control.selectedOptions[0].textContent; }).join(" · ");
      selection.hidden = reset.hidden = selected.length === 0;
    }
    if (empty) empty.hidden = count > 0;
    if (table) table.hidden = count === 0;
    if (next) next.disabled = !count;
    updateLanding();
  }
  function controls(disabled) {
    panel.querySelectorAll(".triage-choice, [data-triage-save]").forEach(function(control) {
      control.disabled = disabled || !control.closest(".flag-row").dataset.observationId;
    });
  }
  var unmatched = document.createElement("details");
  unmatched.className = "panel-disclosure";
  unmatched.hidden = true;
  var unmatchedSummary = document.createElement("summary");
  var unmatchedList = document.createElement("ul");
  unmatched.append(unmatchedSummary, unmatchedList);
  (progress.closest(".triage-actions") || progress).after(unmatched);
  function historyButton(detail, id, reviewedRevision) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "ctl";
    button.textContent = label("history_open");
    var feedback = document.createElement("p");
    feedback.className = "ctl-note";
    feedback.setAttribute("role", "status");
    detail.append(button, feedback);
    button.addEventListener("click", async function(event) {
      event.stopPropagation();
      var before = accepted, selected = token();
      if (!before || button.getAttribute("aria-busy") === "true") return;
      button.setAttribute("aria-busy", "true");
      feedback.textContent = label("loading");
      var query = new URLSearchParams({project_token:selected, observation_id:id,
        source_sha256:before.source_sha256, review_sha256:before.review_sha256});
      var result = await jsonApi(API + "/analysis-review-history?" + query);
      button.removeAttribute("aria-busy");
      if (!button.isConnected || selected !== token() || before !== accepted) return;
      var notice = window.LixityManuscriptEditor?.openReviewComparison(
        result, button, before.source_sha256, reviewedRevision) ?? "triage_unavailable";
      feedback.textContent = notice ? uiLabel(notice) : "";
    });
  }
  function showUnmatched(data) {
    var records = data?.unmatched || [];
    unmatchedList.replaceChildren();
    unmatched.hidden = !records.length;
    unmatchedSummary.textContent = data ? uiCountFormat("triage_unmatched", records.length) : "";
    records.forEach(function(record) {
      var row = document.createElement("li");
      var heading = document.createElement("p");
      heading.textContent = uiFormat("triage_previous_decision", {
        decision: label(record.status), revision: record.source_sha256.slice(0, 12)
      });
      var when = new Date(record.updated_at);
      if (Number.isFinite(when.getTime())) heading.append(" · ",
        new Intl.DateTimeFormat(document.documentElement.lang, {dateStyle:"medium", timeStyle:"short"}).format(when));
      row.append(heading);
      historyButton(row, record.id, record.source_sha256);
      unmatchedList.append(row);
    });
  }
  var deferred = document.createElement("details");
  deferred.id = "triage-deferred-passages";
  deferred.className = "panel-disclosure";
  deferred.hidden = true;
  var deferredSummary = document.createElement("summary");
  var deferredList = document.createElement("ul");
  deferred.append(deferredSummary, deferredList);
  unmatched.after(deferred);
  function showDeferred(data) {
    var items = data?.deferred_passages || [];
    deferredList.replaceChildren();
    deferred.hidden = !items.length;
    deferredSummary.textContent = label("deferred_passages") + " (" + items.length + ")";
    if (!items.length) return;
    var panels = new Map(), offsets = new Map();
    document.querySelectorAll("#chapters .ptext").forEach(function(panel) {
      var key = panel.dataset.start + ":" + panel.dataset.paragraphSha256;
      panels.set(key, panels.has(key) ? null : panel);
    });
    items.forEach(function(item) {
      var row = document.createElement("li"), heading = document.createElement("p");
      var title = Array.from(document.getElementById("style-layer").options).find(function(option) {
        return option.value === item.layer;
      });
      heading.textContent = [
        title?.textContent, uiLabel("line") + " " + item.start_line,
        label(item.source_changed || item.analysis_changed ? "stale" : "later")
      ].filter(Boolean).join(" · ");
      row.append(heading);
      var passage = panels.get(item.start_line + ":" + item.paragraph_sha256);
      if (passage) {
        var text = paragraphContent[passage.id]?.[0];
        if (typeof text === "string") {
          if (!offsets.has(passage)) offsets.set(passage, LixityComponents.cpOffsets(text));
          var positions = offsets.get(passage);
          if (item.end < positions.length) {
            var quote = document.createElement("q");
            quote.textContent = text.slice(positions[item.start], positions[Math.min(item.end, item.start + 80)]);
            if (item.end - item.start > 80) quote.append("…");
            heading.append(" · ", quote);
          }
        }
        var open = document.createElement("button"), feedback = document.createElement("p");
        open.type = "button";
        open.className = "ctl";
        open.textContent = label("read");
        feedback.className = "ctl-note";
        feedback.setAttribute("role", "status");
        open.addEventListener("click", async function() {
          var selected = token(), before = accepted;
          open.disabled = true;
          var evidence = await loadParagraphEvidence(passage.id);
          if (!open.isConnected || selected !== token() || before !== accepted) return;
          var spans = evidence?.layers?.[item.layer]?.spans;
          var index = Array.isArray(spans) ? spans.findIndex(function(span) {
            return span.start === item.start && span.end === item.end;
          }) : -1;
          if (!(evidence?.paragraph_sha256 === item.paragraph_sha256 && index >= 0 &&
              await window.LixityAnalysisEvidence?.inspectSpan(passage, item.layer, index))) {
            feedback.textContent = label("history_anchor_unavailable");
          }
          open.disabled = false;
        });
        row.append(open, feedback);
      }
      historyButton(row, item.id, item.source_sha256);
      deferredList.append(row);
    });
  }
  function showPrevious(row, item) {
    var detail = row.querySelector(".triage-previous");
    detail.hidden = true;
    detail.replaceChildren();
    var saved = item?.previous_decision;
    if (item?.status !== "stale" || !saved ||
        !["kept", "changed", "later"].includes(item.previous_status) ||
        !/^[0-9a-f]{64}$/.test(saved.source_sha256)) return;
    var reason = saved.source_changed && saved.analysis_changed ? "both" :
      saved.source_changed ? "source" : "analysis";
    var when = new Date(saved.updated_at);
    var description = document.createElement("p");
    description.textContent = uiFormat("triage_previous_decision", {
      decision: label(item.previous_status),
      revision: saved.source_sha256.slice(0, 12)
    });
    if (Number.isFinite(when.getTime())) {
      var time = document.createElement("time");
      time.dateTime = saved.updated_at;
      time.textContent = new Intl.DateTimeFormat(document.documentElement.lang,
        {dateStyle:"medium", timeStyle:"short"}).format(when);
      description.append(" · ", time);
    }
    var changed = document.createElement("p");
    changed.textContent = label("previous_" + reason);
    detail.append(description, changed);
    historyButton(detail, item.id, saved.source_sha256);
    detail.hidden = false;
  }
  function failed() {
    accepted = null;
    draftScope = requestedRow = null;
    if (filter) filter.value = "";
    showUnmatched(null);
    showDeferred(null);
    controls(true);
    rows.forEach(function(row) {
      row.dataset.reviewState = "unknown";
      showPrevious(row, null);
      row.querySelector(".triage-saved-state").textContent = label("unknown");
    });
    setStatus(status, label("unavailable"), "err");
    if (reload) reload.hidden = false;
    if (window.LixityLog) LixityLog.warn("Analysis review state unavailable");
    apply();
  }
  function accept(data, savedRow) {
    if (!data?.ok || data.schema_version !== "lixity-analysis-review/1" || !Array.isArray(data.observations) ||
        data.source_sha256 !== document.body.dataset.manuscriptSourceSha256 ||
        !["analysis_sha256", "review_sha256"].every(function(key) {return /^[0-9a-f]{64}$/.test(data[key] || "");}) ||
        !Number.isSafeInteger(data.total) || data.total !== rows.length || data.observations.length !== rows.length ||
        !Number.isSafeInteger(data.completed) || data.completed < 0 || data.completed > data.total ||
        !Number.isSafeInteger(data.unmatched_decisions) || data.unmatched_decisions < 0 ||
        !data.observations.every(function(item) {
          return item && Number.isSafeInteger(item.start_line) &&
            /^[0-9a-f]{64}$/.test(item.id || "") && /^[0-9a-f]{64}$/.test(item.paragraph_sha256 || "") &&
            ["unreviewed", "stale", "kept", "changed", "later"].includes(item.status);
        })) return false;
    var observations = new Map(data.observations.map(function(item) {
      return [item.start_line + ":" + item.paragraph_sha256, item];
    }));
    if (!rows.every(function(row) {return observations.has(row.dataset.reviewLine + ":" + row.dataset.reviewSha);})) return false;
    if (data.unmatched !== undefined && (!Array.isArray(data.unmatched) ||
        data.unmatched.length !== data.unmatched_decisions || !data.unmatched.every(function(item) {
          return item && /^[0-9a-f]{64}$/.test(item.id) && /^[0-9a-f]{64}$/.test(item.source_sha256) &&
            ["kept", "changed", "later"].includes(item.status);
        }))) return false;
    if (data.deferred_passages !== undefined && (!Array.isArray(data.deferred_passages) ||
        !data.deferred_passages.every(function(item) {
          return item && ["echo", "passive"].includes(item.layer) &&
            [item.id, item.paragraph_sha256, item.source_sha256].every(function(digest) {
              return /^[0-9a-f]{64}$/.test(digest || "");
            }) &&
            Number.isSafeInteger(item.start_line) && item.start_line > 0 &&
            Number.isSafeInteger(item.start) && item.start >= 0 &&
            Number.isSafeInteger(item.end) && item.end > item.start;
        }))) return false;
    // Saving a different layer invalidates the response, but can leave these observations unchanged.
    var scope = data.source_sha256 + ":" + data.analysis_sha256;
    var sameReview = draftScope === scope;
    draftScope = scope;
    accepted = data;
    showUnmatched(data);
    showDeferred(data);
    rows.forEach(function(row) {
      var item = observations.get(row.dataset.reviewLine + ":" + row.dataset.reviewSha);
      // Preserve drafts only when both the observation and its saved decision still agree.
      var keepChoice = sameReview && row !== savedRow && row.dataset.observationId === item.id &&
        row.dataset.reviewState === item.status;
      row.dataset.observationId = item.id;
      row.dataset.reviewState = item.status;
      showPrevious(row, item);
      row.querySelector(".triage-saved-state").textContent = label(item.status);
      if (!keepChoice) {
        row.querySelector(".triage-choice").value = ["kept", "changed", "later"].includes(item.status) ? item.status : "";
      }
    });
    // A passage can be opened while the status filter is waiting for refreshed decisions.
    if (requestedRow && filter && !matches(requestedRow, filter)) filter.value = "";
    requestedRow = null;
    controls(false);
    reload.hidden = true;
    return true;
  }
  async function load() {
    if (!native || pending) return;
    pending = true; controls(true);
    setStatus(status, label("loading"), "loading");
    var selected = token();
    var query = "?project_token=" + encodeURIComponent(selected);
    var data = await jsonApi(API + "/analysis-review" + query);
    pending = false;
    if (selected !== token() || !accept(data)) {failed(); return;}
    apply();
    setStatus(status, "");
  }
  function passageRow(passage) {
    if (!native || !passage || !passage.isConnected) return null;
    return rows.find(function(row) {
      return row.dataset.target === passage.id && row.dataset.reviewLine === passage.dataset.start &&
        row.dataset.reviewSha === passage.dataset.paragraphSha256;
    }) || null;
  }
  function openPassage(passage) {
    var row = passageRow(passage);
    if (!row) return false;
    // The regular overview action retains the reader's return position.
    document.getElementById("workbench-overview-open").click();
    if (window.LixityAnalysisNavigation) window.LixityAnalysisNavigation.reveal(row);
    requestedRow = accepted ? null : row;
    filters.forEach(function(control) { if (!matches(row, control)) control.value = ""; });
    apply();
    cursor = row;
    var choice = row.querySelector(".triage-choice");
    var target = choice && !choice.disabled ? choice : row.querySelector(".triage-read-cell button");
    target.scrollIntoView({block:"center"});
    target.focus({preventScroll:true});
    return true;
  }
  window.LixityAnalysisReview = {available:function(passage) {return Boolean(passageRow(passage));}, open:openPassage};
  if (reload) reload.addEventListener("click", load);
  panel.querySelectorAll(".triage-controls, .triage-actions").forEach(function(group) {group.hidden = false;});
  filters.forEach(function(control) {
    control.addEventListener("change", function() { cursor = requestedRow = null; apply(); });
  });
  if (refine && filters.length) {
    refine.hidden = false;
    refine.addEventListener("click", function() {
      refine.setAttribute("aria-expanded", String(refine.getAttribute("aria-expanded") !== "true"));
    });
  }
  if (reset) reset.addEventListener("click", function() {
    filters.forEach(function(control) {control.value = "";});
    cursor = requestedRow = null;
    apply();
    (filters.find(function(control) {return !control.disabled && control.getClientRects().length;}) ||
      (refine.getClientRects().length ? refine : next)).focus();
  });
  if (next) next.addEventListener("click", function() {
    var candidates = visible();
    if (!candidates.length) return;
    var index = rows.indexOf(cursor);
    cursor = rows.slice(index + 1).find(function(row) {return !row.hidden;}) || candidates[0];
    cursor.querySelector("[data-target]").click();
  });
  panel.addEventListener("click", function(event) {
    var save = event.target.closest("[data-triage-save]");
    if (event.target.closest("select, .triage-reason, [data-triage-save]")) event.stopPropagation();
    else if (event.target.closest(".flag-row")) cursor = event.target.closest(".flag-row");
    if (!save || pending || !accepted) return;
    var row = save.closest(".flag-row"), choice = row.querySelector(".triage-choice").value;
    if (!choice) {row.querySelector(".triage-choice").focus(); return;}
    var selected = token(), before = accepted;
    cursor = row;
    var focused = save === document.activeElement;
    pending = true; controls(true);
    setStatus(status, uiLabel("form_saving"), "loading");
    window.LixityComponents.postJson(API + "/analysis-review", {
      project_token: selected,
      observation_id: row.dataset.observationId,
      status: choice,
      expected_source_sha256: before.source_sha256,
      expected_analysis_sha256: before.analysis_sha256,
      expected_review_sha256: before.review_sha256
    }).then(function(data) {
      pending = false;
      var restore = focused && panel.getClientRects().length &&
        (document.activeElement === document.body || document.activeElement === save);
      if (selected !== token() || !accept(data, row)) {
        failed();
        if (restore) reload.focus();
        return;
      }
      apply();
      setStatus(status, label("saved"), "ok");
      if (restore) (row.hidden ? (next.disabled ? reset : next) : save).focus();
    });
  });
  panel.addEventListener("keydown", function(event) {
    if (event.key !== "Escape" && event.target.closest("select, .triage-reason, [data-triage-save]")) event.stopPropagation();
  });
  document.addEventListener("lixity:passage-decision-saved", function() {
    accepted = null;
    controls(true);
    apply();
    if (native && !pending && LixityWorkbench.state().surface === "overview") load();
  });
  document.addEventListener("lixity:workbench-change", function() {
    if (native && !accepted && !pending && LixityWorkbench.state().surface === "overview") load();
  });
  apply();
})();
