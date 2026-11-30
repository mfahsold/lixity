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
  function token() { return document.body.dataset.manuscriptProjectToken; }
  function label(key) { return uiLabel("triage_" + key); }
  function visible() { return rows.filter(function(row) {return !row.hidden;}); }
  function apply() {
    rows.forEach(function(row) {
      row.hidden = Boolean(chapter && chapter.value && row.dataset.triageChapter !== chapter.value ||
        severity && severity.value && row.dataset.triageSeverity !== severity.value ||
        filter && filter.value && row.dataset.reviewState !== filter.value);
    });
    var count = visible().length;
    progress.textContent = uiFormat("triage_progress", {shown:count, total:rows.length}) +
      (accepted ? " · " + uiFormat("triage_completed", {completed:accepted.completed, total:accepted.total}) : "") +
      (accepted && accepted.unmatched_decisions ? " · " + uiCountFormat("triage_unmatched", accepted.unmatched_decisions) : "");
    if (next) next.disabled = !count;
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
  progress.after(unmatched);
  function historyButton(detail, id) {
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
      if (result.ok && result.schema_version === "lixity-analysis-review-history/1") {
        if (result.state === "revision-unavailable" || result.state === "anchor-unavailable") {
          feedback.textContent = label("history_" + result.state.replace("-", "_"));
          return;
        }
        if (result.state === "ready" && result.current_revision === before.source_sha256 &&
            /^[0-9a-f]{64}$/.test(result.reviewed_revision) &&
            typeof result.reviewed_text === "string" && typeof result.current_text === "string" &&
            Number.isSafeInteger(result.anchor?.start_line) && result.anchor.start_line > 0 &&
            Number.isSafeInteger(result.anchor.end_line) && result.anchor.end_line >= result.anchor.start_line &&
            window.LixityManuscriptEditor?.openReviewComparison(result, button)) {
          feedback.textContent = "";
          return;
        }
      }
      feedback.textContent = label("unavailable");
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
      historyButton(row, record.id);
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
      historyButton(row, item.id);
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
    historyButton(detail, item.id);
    detail.hidden = false;
  }
  function failed() {
    accepted = null;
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
  function accept(data) {
    if (!data.ok || data.schema_version !== "lixity-analysis-review/1" || !Array.isArray(data.observations) ||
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
    accepted = data;
    showUnmatched(data);
    showDeferred(data);
    rows.forEach(function(row) {
      var item = observations.get(row.dataset.reviewLine + ":" + row.dataset.reviewSha);
      row.dataset.observationId = item.id;
      row.dataset.reviewState = item.status;
      showPrevious(row, item);
      row.querySelector(".triage-saved-state").textContent = label(item.status);
      row.querySelector(".triage-choice").value = ["kept", "changed", "later"].includes(item.status) ? item.status : "";
    });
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
    if (chapter.value && chapter.value !== row.dataset.triageChapter) chapter.value = "";
    if (severity.value && severity.value !== row.dataset.triageSeverity) severity.value = "";
    if (filter && filter.value && filter.value !== row.dataset.reviewState) filter.value = "";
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
  [chapter, severity, filter].forEach(function(control) {if (control) control.addEventListener("change", apply);});
  if (next) next.addEventListener("click", function() {
    var candidates = visible();
    if (!candidates.length) return;
    var index = candidates.indexOf(cursor);
    cursor = candidates[(index + 1) % candidates.length];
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
      if (selected !== token() || !accept(data)) {failed(); return;}
      apply();
      setStatus(status, label("saved"), "ok");
      if (row.hidden) next.focus();
    });
  });
  panel.addEventListener("keydown", function(event) {
    if (event.key !== "Escape" && event.target.closest("select, .triage-reason, [data-triage-save]")) event.stopPropagation();
  });
  document.addEventListener("lixity:passage-decision-saved", function() {
    accepted = null;
    controls(true);
    if (native && !pending && LixityWorkbench.state().surface === "overview") load();
  });
  document.addEventListener("lixity:workbench-change", function() {
    if (native && !accepted && !pending && LixityWorkbench.state().surface === "overview") load();
  });
  apply();
})();
