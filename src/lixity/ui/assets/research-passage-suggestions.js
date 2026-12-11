// Local passage suggestions for the live research workspace.
(function initPassageSuggestions() {
  var form = document.getElementById("r-passage-suggestions-form");
  if (!form) return;
  var start = document.getElementById("r-passage-start");
  var end = document.getElementById("r-passage-end");
  var kind = document.getElementById("r-passage-kind");
  var model = document.getElementById("r-passage-model");
  var run = document.getElementById("r-passage-run");
  var status = document.getElementById("r-passage-status");
  var results = document.getElementById("r-passage-results");
  var serial = 0;

  function message(key, state, detail) {
    status.hidden = !key;
    LixityComponents.setStatus(status, key ? uiLabel(key) + (detail ? " " + detail : "") : "", state);
  }

  function context() {
    return {
      project_token: document.body.dataset.manuscriptProjectToken || "",
      source_sha256: document.body.dataset.manuscriptSourceSha256 || "",
      research_token: researchContextToken()
    };
  }

  function clear() {
    serial += 1;
    results.replaceChildren();
    message();
  }

  var selectedParagraph = null;
  function rememberParagraph(event) {
    var paragraph = event.target.closest("#chapters .ptext[data-start][data-end]");
    if (paragraph) selectedParagraph = {paragraph: paragraph, context: JSON.stringify(context())};
  }
  document.addEventListener("focusin", rememberParagraph);
  document.addEventListener("pointerdown", rememberParagraph);

  function useParagraph(paragraph) {
    clear();
    start.value = paragraph.dataset.start;
    end.value = paragraph.dataset.end;
  }

  form.addEventListener("input", clear);
  document.getElementById("r-passage-from-reader").addEventListener("click", function() {
    var paragraph = selectedParagraph?.paragraph;
    if (paragraph?.isConnected && selectedParagraph.context === JSON.stringify(context())) {
      useParagraph(paragraph);
    } else {
      clear();
      message("research_passage_select_first", "err");
    }
  });

  function canOpen(paragraph) {
    return !window.LixitySite.readOnly &&
      paragraph?.isConnected && paragraph.matches("#chapters .ptext[data-start][data-end]") &&
      paragraph.dataset.paragraphSha256 && !form.closest("[hidden]") &&
      Object.values(context()).every(Boolean);
  }

  window.LixityPassageSuggestions = {
    canOpen: canOpen,
    open: function(paragraph) {
      if (!canOpen(paragraph)) return;
      useParagraph(paragraph);
      switchActiveView("research");
      showResearchTab(document.getElementById("research-tab-dossiers"));
      var disclosure = form.closest("details");
      document.getElementById("r-dos-drafts-box").open = true;
      disclosure.open = true;
      LixityComponents.scrollIntoViewSafe(disclosure);
      kind.focus({preventScroll: true});
    }
  };

  function element(tag, value) {
    var node = document.createElement(tag);
    node.textContent = value;
    return node;
  }

  function button(key, action) {
    var control = element("button", uiLabel(key));
    control.type = "button";
    control.className = "ctl";
    control.addEventListener("click", action);
    return control;
  }

  function showSuggestion(item, current) {
    var selection = item.selection;
    var quote = selection?.quote;
    if (typeof quote !== "string" || !quote.trim() || item.verification !== "unreviewed") return;
    var move = item.kind === "relocation" ? item.attributes : null;
    var title = move ? [move.person, move.origin, move.destination].join(" · ") : quote;
    var annotation = move ? uiLabel("research_passage_state_" + move.status) : "";
    var card = document.createElement("section");
    card.className = "ctl-group";
    card.append(element("p", uiFormat("research_passage_review_line", {
      start: selection.start_line, end: selection.end_line
    }) + (annotation ? " · " + annotation : "")), element("blockquote", quote));
    if (move) card.append(element("p", title));
    var actions = document.createElement("div");
    actions.className = "row wrap gap-2";
    actions.append(
      button("research_passage_open", function() {
        var paragraph = current() && window.LixityManuscriptLinks?.findParagraph(selection);
        if (paragraph) window.LixityManuscriptLinks.navigate(paragraph);
        else message("research_passage_source_changed", "err");
      }),
      button("research_passage_use", function() {
        if (!current()) {
          message("research_passage_source_changed", "err");
          return;
        }
        var composer = document.getElementById("r-dos-composer");
        var save = document.getElementById("r-dos-create-btn");
        if (!composer || !save || save.disabled) {
          message("research_passage_draft_unavailable", "err");
          return;
        }
        var titleField = document.getElementById("r-dos-title");
        var bodyField = document.getElementById("r-dos-body");
        var excerpt = uiFormat("research_passage_review_line", {
          start: selection.start_line, end: selection.end_line
        }) + (move ? " · " + annotation + "\n\n" + title : "") + "\n\n" +
          quote.split("\n").map(function(line) { return "> " + line; }).join("\n");
        if (!titleField.value.trim()) titleField.value = Array.from(title).slice(0, 500).join("");
        if (!("\n\n" + bodyField.value + "\n\n").includes("\n\n" + excerpt + "\n\n")) {
          bodyField.value = bodyField.value.trim() ? bodyField.value.trimEnd() + "\n\n" + excerpt : excerpt;
        }
        [titleField, bodyField].forEach(function(field) {
          field.dispatchEvent(new Event("input", {bubbles: true}));
        });
        message("research_passage_staged", "ok");
        openResearchDossierComposer();
      })
    );
    card.append(actions);
    results.append(card);
  }

  form.addEventListener("submit", async function(event) {
    event.preventDefault();
    if (window.LixitySite.readOnly || run.disabled) return;
    clear();
    var snapshot = context();
    if (!snapshot.project_token || !snapshot.research_token || !snapshot.source_sha256) {
      message("research_passage_source_changed", "err");
      return;
    }
    var sequence = serial;
    function current() {
      return sequence === serial && form.isConnected && JSON.stringify(context()) === JSON.stringify(snapshot);
    }
    LixityComponents.setButtonPending(run, true);
    message("research_loading", "loading");
    try {
      var data = await LixityComponents.postJson(API + "/research-passage-suggestions", Object.assign({}, snapshot, {
        start_line: start.valueAsNumber, end_line: end.value ? end.valueAsNumber : null,
        model: model.value.trim(), kind: kind.value
      }));
      if (!current()) return;
      if (!data?.ok) {
        message(data?.http_status === 409 ? "research_passage_source_changed" : "research_passage_failed",
          "err", data?.http_status === 409 ? "" : data?.message);
        return;
      }
      if (data.source_sha256 !== snapshot.source_sha256 || !Array.isArray(data.suggestions)) {
        message("research_passage_source_changed", "err");
        return;
      }
      data.suggestions.forEach(function(item) { showSuggestion(item, current); });
      message(results.childElementCount ? "research_passage_ready" : "research_passage_empty", "ok");
      if (Number.isSafeInteger(data.rejected) && data.rejected > 0) {
        results.append(element("p", uiCountFormat("research_passage_rejected", data.rejected)));
      }
    } catch (_) {
      if (current()) message("research_passage_failed", "err");
    } finally {
      LixityComponents.setButtonPending(run, false);
    }
  });
})();
