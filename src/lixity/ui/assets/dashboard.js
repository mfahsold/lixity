function tenseScopeEnabled() {
  var classes = document.body.classList;
  return classes.contains("only-flags") &&
    (!classes.contains("manuscript-reading") || classes.contains("workbench-analysis"));
}
function tenseScopeActive() {
  return tenseScopeEnabled() && !document.body.classList.contains("text-search-active");
}

// Results and direct drills follow the same visibility rules as the manuscript.
// A folded chapter remains reachable because a drill can expand it.
function passageBlocker(target) {
  if (target.closest(".text-miss")) return "search";
  var chapter = target.closest(".chapter");
  if (chapter && tenseScopeActive() && !chapter.classList.contains("has-flags")) return "tense";
  return null;
}

function setFilter(input, bodyClass, on) {
  if (!input) return;
  input.checked = on;
  document.body.classList.toggle(bodyClass, on);
  if (bodyClass === "only-flags") syncPassageScope();
}

var clearManuscriptSearch, manuscriptSearchHits = null;
function revealPassageScope(target) {
  if (clearManuscriptSearch && passageBlocker(target) === "search") clearManuscriptSearch(false);
  if (passageBlocker(target) === "tense") setFilter(filter, "only-flags", false);
}

function selectAnalysisMetric(key) {
  if (key === null) return undefined;
  // A chapter-only result opens plain reading. Keep the chosen paragraph
  // metric for the next time the author explicitly enables analysis.
  if (!key) return false;
  window.LixityComponents.changeSelectOption(layer, key);
  return true;
}

function activate(el) {
  if (el.hasAttribute("data-rhythm-min-words") && typeof window.LixityJumpToRhythmGroup === "function") {
    window.LixityJumpToRhythmGroup(el);
    return;
  }
  if (el.hasAttribute("data-metric-feature") && window.LixityMetricContext &&
      window.LixityMetricContext.open(el)) return;
  // drill-down: carry the context filters on the way to the deeper level
  if (el.getAttribute("data-only") && layerOnly) setFilter(layerOnly, "layer-only", true);
  // Opening a cue or its queue must not silently narrow the manuscript to flagged chapters.
  if (el.getAttribute("data-flags") && !el.closest("#flags") && el.dataset.jump !== "#flags") {
    setFilter(document.getElementById("filter-flags"), "only-flags", true);
  }
  if (el.matches("td.z[data-chapter]")) { jumpToChapter(el); return; }
  if (el.hasAttribute("data-line")) { jumpToLine(el); return; }
  var key = el.getAttribute("data-layer");
  var analysisVisible = selectAnalysisMetric(key);
  var jump = el.getAttribute("data-jump");
  var target = jump ? document.querySelector(jump) : null;
  if (target && el.closest("#analysis-measurements")) {
    if (el.dataset.band) {
      target = target.querySelector('[data-feature="' + CSS.escape(el.dataset.band) + '"]') || target;
    }
    if (window.LixityAnalysisNavigation && window.LixityAnalysisNavigation.openMeasurement(el, target)) return;
  }
  var review = el.closest(".character-review, .dialogue-run, .sensory-transition");
  if (target && (key || review) && target.closest("#chapters")) rememberPassageLocation(target);
  if (target) scrollAndFlash(target, {
    analysisVisible: analysisVisible,
    reviewLink: review ? el : null
  });
}

function jumpToLine(row) {
  var line = parseInt(row.getAttribute("data-line"), 10);
  var targetId = row.getAttribute("data-target");
  var panel = targetId ? document.getElementById(targetId) : null;
  if (!panel) {
    var panels = document.querySelectorAll(".ptext[data-start]");
    for (var i = 0; i < panels.length; i++) {
      var start = parseInt(panels[i].getAttribute("data-start"), 10);
      var end = parseInt(panels[i].getAttribute("data-end"), 10);
      if (line >= start && line <= end) { panel = panels[i]; break; }
    }
  }
  var explicitTenseReview = row.hasAttribute("data-review-tense");
  var fromFlag = Boolean(
    explicitTenseReview || row.hasAttribute("data-flags") ||
    row.closest("#flags, [data-flags]")
  );
  var dock = fromFlag && document.getElementById("workspace-context-panel");
  // A requested review opens the explanation even when it is stacked above the text.
  // A table drill in that layout leaves the explanation available at the passage.
  var inspectFlag = fromFlag && (explicitTenseReview || !dock || getComputedStyle(dock).position === "sticky");
  var options = {
    analysisVisible: fromFlag ? true : undefined,
    contextTool: fromFlag ? (inspectFlag && !explicitTenseReview ? "analysis" : "none") : undefined,
    behavior: explicitTenseReview ? "instant" : undefined
  };
  if (panel) {
    // A standalone report restores open blocks when clearing a search.
    // Resolve that scope before opening the requested passage.
    if (!window.LixityReader) revealPassageScope(panel);
    var chip = document.querySelector('.chip[data-target="' + panel.id + '"]');
    if (chip) toggleParagraph(chip, true, true);
    if (row.hasAttribute("data-review-passage")) rememberPassageLocation(panel);
    scrollAndFlash(panel, options);
    if (inspectFlag && window.LixityReader && window.LixityReader.inspectPassage) {
      window.LixityReader.inspectPassage(panel, null, explicitTenseReview ?
        panel.querySelector("[data-reader-flag]") || panel : null);
    }
    if (row.hasAttribute("data-review-passage") && (!explicitTenseReview || !window.LixityReader)) {
      panel.tabIndex = -1;
      panel.focus({preventScroll: true});
    }
    return;
  }
  var chapters = document.querySelectorAll(".chapter[data-start]");
  for (var j = 0; j < chapters.length; j++) {
    var cstart = parseInt(chapters[j].getAttribute("data-start"), 10);
    var cend = parseInt(chapters[j].getAttribute("data-end"), 10);
    if (line >= cstart && line <= cend) {
      scrollAndFlash(chapters[j], options);
      return;
    }
  }
}

// Marker controls (add/resolve/note) live inside jumpable rows; activating
// them must open the note field only – never also scroll the page.
function isMarkerControl(el) {
  return !!el.closest("[data-marker-kind], [data-marker-resolve], [data-marker-reopen], [data-marker-remove], [data-marker-remove-done], [data-marker-filter], .marker-note, .marker-note-slot");
}

// Unified interaction contract: every content drill-down is a [role="button"]
// (KPI tile, band row, loading bar, table row, heatmap cell) or carries
// data-jump / data-line. Native controls use <button>/<select>.
var INTERACTIVE = "[data-jump], [data-line], [role='button'], td.z[data-chapter]";

document.addEventListener("click", function (event) {
  var fold = event.target.closest("[data-chapter-toggle]");
  if (fold) { toggleChapter(fold); return; }
  var chip = event.target.closest(".chip");
  if (chip) { toggleParagraph(chip); return; }
  var target = event.target.closest(INTERACTIVE);
  if (target && !target.closest(".controls") && !isMarkerControl(event.target)) {
    if (target.matches("a") && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0)) return;
    // The scripted drill owns scrolling. A second native fragment navigation
    // also fires hashchange and can discard keyboard focus in Firefox.
    if (target.matches('a[href^="#"]')) {
      event.preventDefault();
      if (location.hash !== target.getAttribute("href")) history.pushState(null, "", target.getAttribute("href"));
    }
    activate(target);
  }
});
document.addEventListener("keydown", function (event) {
  if (event.defaultPrevented) return;
  if (event.key === "Escape") {
    // Dialogs and other workspace views own Escape while analysis is hidden.
    if (document.querySelector("dialog[open]")) return;
    var analysisPane = document.getElementById("view-pane-analysis");
    if (analysisPane && !analysisPane.classList.contains("active")) return;
    closeNoteField();
    document.querySelectorAll(".ptext.open").forEach(function (panel) {
      var chip = document.querySelector('.chip[data-target="' + panel.id + '"]');
      if (chip) toggleParagraph(chip, false);
      else panel.classList.remove("open");
    });
    return;
  }
  if (event.key !== "Enter" && event.key !== " ") return;
  var el = event.target.closest ? event.target.closest(INTERACTIVE) : null;
  if (el && el.tagName !== "BUTTON" && !el.closest(".controls") && !isMarkerControl(event.target)) {
    event.preventDefault();
    activate(el);
  }
});
var filter = document.getElementById("filter-flags");
if (filter) {
  filter.addEventListener("change", function() {
    var update = function() { setFilter(filter, "only-flags", filter.checked); };
    if (window.LixityReader) window.LixityReader.retain(update);
    else update();
  });
}
// --- Manuscript search -------------------------------------------------
// The author could not search the manuscript itself, only the research
// archive. This filters the paragraph blocks in place: chapters without a
// match collapse away, matches are marked, and the arrows step through them.
(function () {
  var input = document.getElementById("text-search");
  if (!input) return;
  var status = document.getElementById("text-search-status");
  var prev = document.getElementById("text-search-prev");
  var next = document.getElementById("text-search-next");
  var clear = document.getElementById("text-search-clear");
  var group = input.closest(".text-search-group");
  var cursor = -1;
  var restored = null;
  var query = "";

  var structuralSearch = new WeakMap();
  function literalPattern(text) {
    return window.LixityComponents.literalWhitespaceRegex(text, "i");
  }
  function paintMatch(paragraph, query, structural, pattern) {
    if (!structural) {
      if ((paragraph.dataset.searchQuery || "") !== query) renderParagraphText(paragraph, query);
      return;
    }
    if (structural.query === query) return;
    structural.query = query;
    var text = structural.text;
    var regex = query && (pattern || literalPattern(query)), match = regex ? regex.exec(text) : null;
    if (!match) { paragraph.textContent = text; return; }
    var index = match.index;
    var hit = document.createElement("mark"); hit.className = "text-hit"; hit.textContent = match[0];
    paragraph.replaceChildren(document.createTextNode(text.slice(0, index)), hit, document.createTextNode(text.slice(index + match[0].length)));
  }

  function apply(direction) {
    var t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    query = input.value.trim();
    var hits = [];
    cursor = -1;
    var pattern = literalPattern(query);
    var blocks = Array.prototype.slice.call(
      document.querySelectorAll("#chapters .ptext, #chapters .reader-structural")
    );
    if (query && restored === null) {
      restored = new Set(blocks.filter(function(block) { return block.classList.contains("open"); }));
    }
    blocks.forEach(function (block) {
      var structural = structuralSearch.get(block);
      if (!structural && block.matches(".reader-structural")) {
        structural = {text: block.textContent, query: ""};
        structuralSearch.set(block, structural);
      }
      var text = structural ? structural.text : paragraphContent[block.id]?.[0];
      var match = Boolean(pattern) && text !== undefined && pattern.test(text);
      block.classList.toggle("text-miss", Boolean(query) && !match);
      var chip = paragraphChips[block.id];
      if (restored !== null && chip) {
        var open = !query && restored.has(block);
        if (block.classList.contains("open") !== open) toggleParagraph(chip, open);
      }
      var paragraph = structural ? block : block.querySelector("p");
      if (paragraph) paintMatch(paragraph, match ? query : "", structural, pattern);
      if (match) hits.push(block);
    });
    if (!query) restored = null;
    document.querySelectorAll("#chapters .chapter").forEach(function (chapter) {
      var miss = Boolean(query) && !chapter.querySelector(".ptext:not(.text-miss), .reader-structural:not(.text-miss)");
      chapter.classList.toggle("text-miss", miss);
    });
    // Keep an empty result distinct from an inactive search for reader navigation.
    manuscriptSearchHits = query ? hits : null;
    document.body.classList.toggle("text-search-active", Boolean(query));
    syncPassageScope();
    [prev, next].forEach(function(button) {
      if (!button) return;
      button.hidden = !hits.length;
      button.disabled = !hits.length;
    });
    if (clear) clear.hidden = !query;
    if (status) {
      if (!query) status.textContent = "";
      else if (!hits.length) status.textContent = uiLabel("text_search_none");
      else status.textContent = uiFormat("text_search_count", {
        matches: hits.length,
        paragraphs: blocks.length
      });
    }
    if (query && !hits.length && group && group.contains(document.activeElement)) {
      // Removing all chapter results can move the search feedback behind the
      // sticky reader. Keep the active field, its status and Clear available.
      var bounds = group.getBoundingClientRect(), toolbar = group.closest(".toolbar");
      var boundary = toolbar && getComputedStyle(toolbar).position === "sticky" ? 0 : readingViewportTop();
      if (bounds.top < boundary || bounds.bottom > innerHeight) {
        setPassageScrollMargin(group);
        window.LixityComponents.scrollIntoViewSafe(group, {block: "nearest", behavior: "instant"});
      }
    }
    var dur = ((window.performance && performance.now) ? performance.now() : Date.now()) - t0;
    if (window.LixityLog && query) {
      window.LixityLog.perf("search", dur, {queryLength: query.length, matches: hits.length, total: blocks.length});
    }
    if (hits.length && direction) {
      if (direction === -1) cursor = 0;
      step(direction === -1 ? -1 : 1);
    }
  }

  function step(direction) {
    var hits = manuscriptSearchHits;
    if (!hits || !hits.length) return;
    if (window.LixityWorkbench && window.LixityWorkbench.state().surface === "overview") {
      window.LixityWorkbench.dispatch({type: "surface", value: "document"});
    }
    if (cursor < 0 && direction < 0) cursor = 0;
    cursor = (cursor + direction + hits.length) % hits.length;
    var block = hits[cursor];
    rememberPassageLocation(block);
    var chip = paragraphChips[block.id];
    if (chip) {
      if (block.classList.contains("open")) revealChapter(block);
      else toggleParagraph(chip, true, true);
    }
    var structural = structuralSearch.get(block);
    var paragraph = structural ? block : block.querySelector("p");
    if (paragraph) paintMatch(paragraph, query, structural);
    scrollAndFlash(paragraph && paragraph.querySelector("mark.text-hit") || block, {block: "center", behavior: "instant"});
  }

  var pending = null;
  input.addEventListener("input", function () {
    if (pending) clearTimeout(pending);
    pending = setTimeout(function() { pending = null; apply(); }, 120);
  });
  input.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.isComposing) return;
    if (event.key === "Enter") {
      event.preventDefault();
      if (pending) { clearTimeout(pending); pending = null; apply(event.shiftKey ? -1 : 1); }
      else step(event.shiftKey ? -1 : 1);
    }
    if (event.key === "Escape") { event.preventDefault(); clearTimeout(pending); pending = null; input.value = ""; apply(); }
  });
  function navigate(direction) {
    if (pending) { clearTimeout(pending); pending = null; apply(direction); }
    else step(direction);
  }
  if (next) next.addEventListener("click", function () { navigate(1); });
  if (prev) prev.addEventListener("click", function () { navigate(-1); });
  clearManuscriptSearch = function(focus) {
    clearTimeout(pending); pending = null; input.value = ""; apply();
    if (focus) input.focus();
  };
  if (clear) clear.addEventListener("click", function() { clearManuscriptSearch(true); });
  var searchBadge = input.parentElement.querySelector(".search-kbd-badge");
  if (searchBadge && /Mac/.test(navigator.platform)) searchBadge.textContent = "⌘F";
  window.addEventListener("keydown", function (e) {
    if (e.defaultPrevented || e.isComposing || e.repeat || e.altKey) return;
    var find = e.ctrlKey !== e.metaKey && !e.shiftKey && (e.key === "f" || e.key === "F");
    var quickFind = e.key === "/" && !e.ctrlKey && !e.metaKey;
    if (!find && !quickFind) return;
    var target = e.target instanceof Element ? e.target : document.body;
    if (target.closest('dialog[open], [role="dialog"], [role="menu"]') || document.querySelector("dialog:modal")) return;
    if (quickFind && target.closest("input, textarea, select, [contenteditable]")) return;
    if (!input.getClientRects().length) return;
    e.preventDefault();
    input.focus();
    input.select();
  });
})();

var paragraphReset = document.getElementById("paragraph-filter-reset");
var paragraphFilterEmpty = document.getElementById("paragraph-filter-empty");
var paragraphFilterSuspended = document.getElementById("paragraph-filter-suspended");
var currentPassageControl = document.getElementById("reader-inspect-current");
if (paragraphReset) paragraphReset.addEventListener("click", function() {
  var clear = function() {
    setFilter(filter, "only-flags", false);
    var options = filter && filter.closest("details");
    var trigger = options && !options.open ? options.querySelector("summary") : filter;
    if (trigger) trigger.focus({preventScroll: true});
  };
  if (window.LixityReader) window.LixityReader.retain(clear);
  else clear();
});
// Do not advertise filters or chapter toggles in a static, uninitialized report.
document.body.classList.add("has-js-dashboard-controls");
var microhint = document.getElementById("microhint");
if (microhint) {
  var dismissHint = function () {
    microhint.classList.add("gone");
    document.removeEventListener("click", dismissHint);
    window.clearTimeout(hintTimer);
  };
  var hintTimer = window.setTimeout(dismissHint, 9000);
  document.addEventListener("click", dismissHint);
}

var layer = document.getElementById("style-layer");
var layerLegend = document.getElementById("layer-legend");
var layerReference = document.getElementById("layer-metric-reference");

function selectedLayerOption() {
  return layer && layer.selectedIndex >= 0 ? layer.options[layer.selectedIndex] : null;
}

function chipLayers(chip) {
  if (!chip._layers) {
    var raw = chip.getAttribute("data-layers");
    try { chip._layers = raw ? JSON.parse(raw) : {}; } catch (err) { chip._layers = {}; }
    Object.entries(chip._layers).forEach(function(entry) {
      var row = entry[1];
      if (row.length === 3) chip._layers[entry[0]] = [null, row[1], null, row[0], false, null, row[2]];
    });
  }
  return chip._layers;
}

function layerValueText(info, option) {
  return option.textContent + ": " + info[3] + " " + option.dataset.unit;
}

function layerDirection(score) {
  return uiLabel(score < 0 ? "layer_below" : score > 0 ? "layer_above" : "layer_at");
}

function layerChipDescription(panel, info, option) {
  var lines = panel && panel.dataset.start;
  if (lines && panel.dataset.end !== lines) lines += "–" + panel.dataset.end;
  var text = info ? layerValueText(info, option) : uiLabel("comparison_missing_mark");
  if (Number.isFinite(info?.[2])) text += " · " + layerDirection(info[2]);
  return lines ? uiLabel("line") + " " + lines + " · " + text : text;
}

var layerOnly = document.getElementById("layer-only");
var layerPrevious = document.getElementById("layer-prev");
var layerNext = document.getElementById("layer-next");
var layerPosition = document.getElementById("layer-position");
var layerPositionText = layerPosition && layerPosition.appendChild(document.createElement("span"));
var layerCount = document.getElementById("layer-legend-count");
var comparisonToggle = document.getElementById("analysis-comparison-enabled");
var comparisonCandidates = [], reachableOutliers = [];

function syncPassageScope() {
  reachableOutliers = comparisonCandidates.filter(function(chip) {
    return chip._panel && !passageBlocker(chip._panel);
  });
  var tenseEnabled = tenseScopeEnabled();
  var searching = document.body.classList.contains("text-search-active");
  if (paragraphReset) paragraphReset.hidden = !tenseEnabled;
  if (paragraphFilterEmpty) paragraphFilterEmpty.hidden = !tenseScopeActive() ||
    Boolean(document.querySelector("#chapters .chapter.has-flags"));
  if (paragraphFilterSuspended) paragraphFilterSuspended.hidden = !tenseEnabled || !searching;
  if (currentPassageControl) {
    var passage = searching ? "#chapters .ptext:not(.text-miss)" :
      tenseEnabled ? "#chapters .chapter.has-flags .ptext" : "#chapters .ptext";
    currentPassageControl.disabled = !document.querySelector(passage);
  }
  var option = selectedLayerOption();
  if (layerCount) {
    var comparable = Number(option?.dataset.comparable);
    var label = !layer?.value || option?.dataset.inlineEvidence === "1" ? "" :
      comparable ? uiFormat("layer_coverage", {
        notable: reachableOutliers.length, comparable: comparable, total: layerLegend.dataset.profiled
      }) : uiLabel("layer_unavailable");
    if (layerCount.textContent !== label) layerCount.textContent = label;
  }
  syncOutlierNavigation();
  document.dispatchEvent(new CustomEvent("lixity:passage-scope-change"));
}

function currentOutlierPassage() {
  var selection = window.getSelection();
  var node = selection && !selection.isCollapsed && selection.focusNode;
  var element = node && (node.nodeType === 1 ? node : node.parentElement);
  var selected = element && element.closest("#chapters .ptext");
  if (selected && !passageBlocker(selected)) return selected;
  var focused = document.activeElement && document.activeElement.closest("#chapters .ptext");
  if (focused) {
    var bounds = focused.getBoundingClientRect();
    var boundary = readingViewportTop();
    if (bounds.height > 0 && bounds.bottom > boundary && bounds.top < innerHeight) return focused;
  }
  var pending = window.LixityReader && window.LixityReader.pendingComparisonPassage();
  if (pending) return pending;
  var anchor = window.LixityReader && window.LixityReader.capture();
  if (anchor) return anchor.panel;
  // Standalone reports use the same navigation without the continuous reader.
  return Array.prototype.find.call(document.querySelectorAll("#chapters .ptext.open"), function(panel) {
    var bounds = panel.getBoundingClientRect();
    return bounds.height > 0 && bounds.bottom > 0 && bounds.top < innerHeight;
  }) || null;
}

function syncOutlierNavigation() {
  var option = selectedLayerOption();
  var comparing = Boolean(layer?.value) && option?.dataset.inlineEvidence !== "1" &&
    Number(option?.dataset.comparable) > 0 && (!comparisonToggle || comparisonToggle.checked) &&
    (!document.body.classList.contains("manuscript-reading") ||
      (document.body.classList.contains("workbench-analysis") && !document.body.classList.contains("reader-focus") &&
        !document.body.classList.contains("workbench-overview")));
  var chips = reachableOutliers, panel = comparing && chips.length && layerPosition ? currentOutlierPassage() : null;
  var position = panel ? chips.findIndex(function(chip) { return chip.dataset.target === panel.id; }) + 1 : 0;
  if (layerPosition) {
    // Both labels must occupy the same space. Wrapping the toolbar changes
    // the first visible passage, which would otherwise change this label again.
    if (layerPosition.dataset.total !== String(chips.length)) {
      layerPosition.dataset.total = chips.length;
      layerPosition.dataset.pending = uiFormat("layer_position_pending", {total: chips.length});
      layerPosition.dataset.numbered = uiFormat("layer_position", {current: chips.length, total: chips.length});
    }
    var text = position ? uiFormat("layer_position", {current: position, total: chips.length}) : layerPosition.dataset.pending;
    if (layerPositionText.textContent !== text) layerPositionText.textContent = text;
    if (layerPosition.getAttribute("aria-label") !== text) layerPosition.setAttribute("aria-label", text);
  }
  var layerNav = layerPosition && layerPosition.closest(".layer-nav, .reader-outlier-navigation");
  if (layerNav) layerNav.hidden = !comparing;
  var disabled = !chips.length || !comparing;
  if (layerPrevious) layerPrevious.disabled = disabled;
  if (layerNext) layerNext.disabled = disabled;
}

function stepOutlier(direction) {
  var chips = reachableOutliers;
  if (!chips.length) return;
  var panel = currentOutlierPassage();
  var candidates = direction < 0 ? chips.slice().reverse() : chips;
  var chip = panel && candidates.find(function(candidate) {
    return Boolean(panel.compareDocumentPosition(candidate._panel) & (direction < 0 ? 2 : 4));
  });
  chip = chip || candidates[0];
  var target = chip._panel;
  // A selection supplies the first origin, then the new passage owns later steps.
  var selection = window.getSelection();
  if (selection && !selection.isCollapsed) selection.removeAllRanges();
  toggleParagraph(chip, true, true);
  rememberPassageLocation(target);
  scrollAndFlash(target, {analysisVisible: true});
  syncOutlierNavigation();
}

function paintLayerAction(panel, info) {
  var actions = panel._paragraphActions || (panel._paragraphActions = panel.querySelector(".reader-paragraph-actions"));
  if (!actions) return;
  var shown = document.body.classList.contains("workbench-analysis") && !document.body.classList.contains("workbench-overview") &&
    !document.body.classList.contains("reader-focus") && (!comparisonToggle || comparisonToggle.checked);
  var notable = Boolean(shown && info && info[4] === true);
  var option = selectedLayerOption();
  var description = notable ? layerChipDescription(panel, info, option) : "";
  if (!actions._metricBase) actions._metricBase = {label: actions.getAttribute("aria-label"), help: actions.dataset.help};
  if (notable) {
    var fullLabel = description + " · " + actions._metricBase.label;
    if (actions.getAttribute("aria-label") !== fullLabel) actions.setAttribute("aria-label", fullLabel);
    actions.dataset.help = description + " · " + actions._metricBase.help;
    actions.dataset.layerSymbol = info[2] < 0 ? "↓" : "↑";
  } else if (actions.dataset.layerSymbol) {
    actions.setAttribute("aria-label", actions._metricBase.label);
    actions.dataset.help = actions._metricBase.help;
    delete actions.dataset.layerSymbol;
  }
  var marker = panel._comparisonMarker;
  if (!marker && (notable || panel.querySelector(":scope > .reader-comparison-value"))) {
    marker = panel._comparisonMarker = panel.querySelector(":scope > .reader-comparison-value");
  }
  if (!marker && notable && info[3] !== undefined) {
    marker = document.createElement("button"); marker.type = "button";
    marker.className = "reader-comparison-value";
    marker.addEventListener("click", function() {
      if (window.LixityAnalysisEvidence && LixityAnalysisEvidence.available()) LixityAnalysisEvidence.inspect(panel, marker);
      else actions.click();
    });
    panel.prepend(marker);
    panel._comparisonMarker = marker;
  }
  if (marker) {
    marker.hidden = !notable;
    if (notable) {
      var unit = option?.dataset.unit;
      var text = actions.dataset.layerSymbol + " " + info[3] + (unit ? " " + unit : "");
      if (marker.textContent !== text) marker.textContent = text;
      var aria = description + ". " + uiLabel("evidence_inspect");
      if (marker.getAttribute("aria-label") !== aria) marker.setAttribute("aria-label", aria);
      if (marker.title !== description) marker.title = description;
    }
  }
}

function syncEvidenceLegend() {
  var legend = document.getElementById("layer-evidence-legend");
  var toggle = document.getElementById("analysis-evidence-enabled");
  var selectedOption = selectedLayerOption();
  var selected = Boolean(layer?.value);
  var unavailable = Boolean(selectedOption && selectedOption.dataset.available === "0");
  var note = document.getElementById("layer-language-unavailable");
  if (note) note.hidden = !unavailable;
  if (toggle) toggle.disabled = !selected || unavailable;
  if (legend) legend.hidden = unavailable || !toggle || !toggle.checked;
  var inlineOnly = Boolean(selectedOption && selectedOption.dataset.inlineEvidence === "1");
  var comparisonUnavailable = document.getElementById("layer-comparison-unavailable");
  if (comparisonUnavailable) comparisonUnavailable.hidden = !inlineOnly || unavailable;
  var comparison = document.getElementById("layer-comparison-legend");
  if (comparison) comparison.hidden = unavailable || inlineOnly || Boolean(comparisonToggle && !comparisonToggle.checked);
  var comparisonControls = comparisonToggle && comparisonToggle.closest(".reader-comparison-controls");
  if (comparisonControls) comparisonControls.hidden = !selected || unavailable || inlineOnly;
  var question = document.getElementById("reader-analysis-question");
  if (question) {
    var prompt = selected && !unavailable ? uiLabel("evidence_review_" + layer.value) : "";
    question.textContent = prompt;
    question.hidden = !prompt;
  }
  var instruction = document.getElementById("analysis-evidence-instruction");
  if (instruction && layer) instruction.textContent = uiLabel(
    layer.value === "sticky" ? "evidence_sticky_instruction" : "evidence_open_instruction"
  );
  if (layerLegend) layerLegend.hidden = !selected ||
    (!unavailable && !inlineOnly && Boolean(legend && legend.hidden && comparison && comparison.hidden));
}

var allChips = null, comparisonStrips = null;
function applyLayer() {
  var key = layer ? layer.value : "";
  var option = selectedLayerOption();
  var comparing = !!key && option?.dataset.available !== "0" && option?.dataset.inlineEvidence !== "1" &&
    (!comparisonToggle || comparisonToggle.checked);
  document.body.classList.toggle("layer-on", !!key);
  document.body.classList.toggle("comparison-on", comparing);
  if (!allChips) {
    allChips = Array.from(document.querySelectorAll("#chapters .chip"), function(chip) {
      chip._baseDescription = chip.getAttribute("aria-label");
      return chip;
    });
    comparisonStrips = Array.from(document.querySelectorAll("#chapters [data-comparison-gaps]"), function(strip) {
      var status = strip.previousElementSibling;
      return {strip: strip, status: status, note: status.querySelector("p"), gaps: JSON.parse(strip.dataset.comparisonGaps)};
    });
  }
  comparisonStrips.forEach(function(chapter) {
    var gap = comparing && chapter.gaps[key];
    var caution = comparing && chapter.strip.dataset.nearZeroMajority === key;
    chapter.strip.classList.toggle("comparison-gap", Boolean(gap));
    chapter.status.hidden = !gap && !caution;
    if (gap) chapter.note.textContent = uiLabel("paragraph_comparison_chapter_unavailable") + " " +
      uiLabel("paragraph_comparison_" + gap);
    else if (caution) chapter.note.textContent = uiLabel("paragraph_comparison_near_zero_majority");
  });
  var nextOutliers = [];
  allChips.forEach(function (chip) {
    var info = key ? chipLayers(chip)[key] : null;
    var panel = chip._panel || (chip._panel = document.getElementById(chip.dataset.target));
    var notable = Boolean(info && info[4] === true);
    var scored = comparing && Number.isFinite(info?.[2]);
    chip.classList.toggle("layer-unavailable", comparing && !scored);
    if (scored) {
      chip.style.setProperty("--layer-color", info[0]);
      chip.classList.add("has-layer");
      chip.classList.toggle("outlier", notable);
      if (notable) nextOutliers.push(chip);
    } else if (chip.classList.contains("has-layer")) {
      chip.style.removeProperty("--layer-color");
      chip.classList.remove("has-layer", "outlier");
    }
    if (comparing) {
      var description = layerChipDescription(panel, info, option);
      chip.setAttribute("data-tip", description);
      chip.removeAttribute("title");
      chip.setAttribute("aria-label", description);
    } else if (chip.hasAttribute("data-tip") || !chip.hasAttribute("title")) {
      chip.removeAttribute("data-tip");
      var base = chip._baseDescription;
      if (base) { chip.setAttribute("title", base); chip.setAttribute("aria-label", base); }
    }
    if (panel) {
      if (notable) {
        panel.classList.add("metric-notable");
        panel.style.setProperty("--paragraph-layer-color", info[0]);
      } else if (panel.classList.contains("metric-notable")) {
        panel.classList.remove("metric-notable");
        panel.style.removeProperty("--paragraph-layer-color");
      }
      if (info || panel._comparisonMarker || panel.querySelector(":scope > .reader-comparison-value")) {
        paintLayerAction(panel, info);
      }
    }
  });
  comparisonCandidates = nextOutliers;
  if (layerLegend) {
    layerLegend.hidden = !key;
    if (key && layer) {
      if (option) {
        var title = document.getElementById("layer-legend-title");
        var hint = option.getAttribute("data-hint") || "";
        if (title) {
          title.textContent = option.dataset.unit ? option.textContent + " · " + option.dataset.unit : option.textContent;
          if (hint) title.setAttribute("data-tip", hint);
          else title.removeAttribute("data-tip");
        }
        var comparisonHint = document.getElementById("layer-comparison-hint");
        if (comparisonHint) comparisonHint.textContent = hint;
        if (layerReference) layerReference.hash = option.dataset.reference;
        var evidenceHint = document.getElementById("layer-evidence-hint");
        if (evidenceHint) evidenceHint.textContent = uiFormat(key === "asl" ? "legend_counted_sentences_hint" : "legend_counted_text_hint", {metric: option.textContent});
        var comparable = Number(option.dataset.comparable);
        if (layerOnly) layerOnly.disabled = comparable === 0 || !comparing;
        if (comparable === 0 || !comparing) setFilter(layerOnly, "layer-only", false);
      }
    }
  }
  syncPassageScope();
  syncEvidenceLegend();
  document.dispatchEvent(new CustomEvent("lixity:analysis-layer-change"));
}

var evidenceLegendToggle = document.getElementById("analysis-evidence-enabled");
if (evidenceLegendToggle) evidenceLegendToggle.addEventListener("change", syncEvidenceLegend);
if (comparisonToggle) comparisonToggle.addEventListener("change", applyLayer);

if (layerOnly) {
  layerOnly.addEventListener("change", function () {
    document.body.classList.toggle("layer-only", layerOnly.checked);
  });
}
if (layerPrevious) layerPrevious.addEventListener("click", function() { stepOutlier(-1); });
if (layerNext) layerNext.addEventListener("click", function() { stepOutlier(1); });
var outlierFrame = null;
function scheduleOutlierNavigation() {
  if (outlierFrame !== null) return;
  outlierFrame = requestAnimationFrame(function() { outlierFrame = null; syncOutlierNavigation(); });
}
var outlierScrollTimer = null;
document.addEventListener("scroll", function() {
  clearTimeout(outlierScrollTimer);
  outlierScrollTimer = setTimeout(scheduleOutlierNavigation, 120);
}, {capture: true, passive: true});
document.addEventListener("scrollend", function() {
  clearTimeout(outlierScrollTimer); scheduleOutlierNavigation();
}, {capture: true, passive: true});
document.addEventListener("selectionchange", scheduleOutlierNavigation);
document.addEventListener("focusin", scheduleOutlierNavigation);

function jumpToChapter(cell) {
  var key = cell.getAttribute("data-layer");
  var analysisVisible = selectAnalysisMetric(key);
  var section = document.getElementById("ch-" + cell.getAttribute("data-chapter"));
  if (!section) return;
  rememberPassageLocation(section);
  scrollAndFlash(section, {analysisVisible: analysisVisible});
}

if (layer) {
  layer.addEventListener("change", applyLayer);
  applyLayer();
}

document.addEventListener("lixity:reader-ready", applyLayer);
document.addEventListener("lixity:workbench-change", function() {
  document.querySelectorAll("#chapters .ptext.metric-notable").forEach(function(panel) {
    var chip = paragraphChips[panel.id];
    paintLayerAction(panel, chip && layer ? chipLayers(chip)[layer.value] : null);
  });
  syncPassageScope();
});
function jsonApi(url, options, responseType) {
  return window.LixityComponents.jsonApi(url, options, responseType);
}

function markerApi(payload) {
  return window.LixityComponents.postJson(window.LixitySite.endpoint("marker-" + payload._action), payload);
}
function closeNoteField() {
  var editor = document.querySelector("[data-marker-editor]");
  if (!editor || editor.dataset.pending === "1") return;
  var trigger = editor._markerTrigger;
  editor.remove();
  if (trigger && trigger.isConnected) trigger.focus();
}

function openNoteField(button) {
  var previous = document.querySelector("[data-marker-editor]");
  if (previous) {
    var draft = previous.querySelector(".marker-note");
    if (previous.dataset.pending === "1" || draft.value || previous._markerTrigger === button) {
      if (!draft.disabled) draft.focus();
      return;
    }
    closeNoteField();
  }
  var row = button.closest(".marker-row");
  var slot = row && row.querySelector(".marker-note-slot");
  if (!slot) return;
  var editor = document.createElement("span");
  editor.dataset.markerEditor = "1";
  editor._markerTrigger = button;
  var input = document.createElement("input");
  input.className = "ctl marker-note visible";
  input.type = "text";
  input.placeholder = slot.dataset.placeholder || "";
  input.setAttribute("aria-label", input.placeholder);
  var save = document.createElement("button");
  save.type = "button";
  save.className = "ctl";
  save.dataset.markerSave = "1";
  save.textContent = uiLabel("marker_save");
  var cancel = document.createElement("button");
  cancel.type = "button";
  cancel.className = "ctl";
  cancel.dataset.markerCancel = "1";
  cancel.textContent = uiLabel("modal_cancel");
  var feedback = document.createElement("span");
  feedback.className = "ctl-status";
  feedback.dataset.markerFeedback = "1";
  feedback.setAttribute("role", "status");
  feedback.setAttribute("aria-live", "polite");
  feedback.hidden = true;
  editor.append(input, save, cancel, feedback);
  slot.appendChild(editor);
  input.focus();
  async function submit() {
    if (editor.dataset.pending === "1") return;
    editor.dataset.pending = "1";
    save.disabled = input.disabled = cancel.disabled = true;
    save.setAttribute("aria-busy", "true");
    feedback.hidden = false;
    feedback.className = "ctl-status";
    feedback.textContent = uiLabel("marker_saving");
    var data = await markerApi({_action: "add", kind: button.dataset.markerKind,
      line: parseInt(button.dataset.line, 10), note: input.value.trim()});
    if (!editor.isConnected) return;
    delete editor.dataset.pending;
    save.disabled = input.disabled = cancel.disabled = false;
    save.removeAttribute("aria-busy");
    feedback.className = "ctl-status " + (data.ok ? "ok" : "err");
    feedback.textContent = data.ok ? uiLabel("marker_saved") :
      uiFormat("marker_save_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
    if (data.ok) { save.disabled = true; input.disabled = true; }
    else input.focus();
  }
  save.addEventListener("click", submit);
  cancel.addEventListener("click", closeNoteField);
  input.addEventListener("keydown", function(event) {
    if (event.key === "Escape") { event.preventDefault(); closeNoteField(); }
    if (event.key === "Enter") { event.preventDefault(); submit(); }
  });
}

function setMarkerFilter(state) {
  document.querySelectorAll("#markers [data-marker-state]").forEach(function(row) {
    row.hidden = state !== "all" && row.dataset.markerState !== state;
  });
  document.querySelectorAll("[data-marker-filter]").forEach(function(button) {
    button.setAttribute("aria-pressed", String(button.dataset.markerFilter === state));
  });
}
if (document.getElementById("markers")) setMarkerFilter("open");

document.addEventListener("click", async function(event) {
  var filter = event.target.closest("[data-marker-filter]");
  if (filter) { setMarkerFilter(filter.dataset.markerFilter); return; }
  var add = event.target.closest("[data-marker-kind]");
  if (add) { openNoteField(add); return; }
  var action = event.target.closest("[data-marker-resolve], [data-marker-reopen], [data-marker-remove], [data-marker-remove-done]");
  if (!action || action.disabled) return;
  var kind = action.hasAttribute("data-marker-resolve") ? "resolve" :
    action.hasAttribute("data-marker-reopen") ? "reopen" :
    action.hasAttribute("data-marker-remove") ? "remove" : "remove-done";
  var payload = {_action: kind};
  var id = action.dataset.markerResolve || action.dataset.markerReopen || action.dataset.markerRemove;
  if (id) payload.id = id;
  if (kind === "remove" || kind === "remove-done") {
    var label = kind === "remove" ? "marker_remove" : "marker_remove_done";
    var selected = document.body.dataset;
    payload.project_token = selected.manuscriptProjectToken;
    payload.expected_source_sha256 = selected.manuscriptSourceSha256;
    var confirmed = await window.LixityComponents.confirmAction(uiLabel(label + "_confirm"), uiLabel(label));
    if (!confirmed || !action.isConnected || action.disabled ||
        selected.manuscriptProjectToken !== payload.project_token ||
        selected.manuscriptSourceSha256 !== payload.expected_source_sha256) return;
  }
  action.disabled = true;
  action.setAttribute("aria-busy", "true");
  var feedback = action.parentElement.querySelector("[data-marker-resolve-feedback]");
  if (!feedback) {
    feedback = document.createElement("span");
    feedback.dataset.markerResolveFeedback = "1";
    feedback.setAttribute("role", "status");
    feedback.setAttribute("aria-live", "polite");
    action.after(feedback);
  }
  feedback.textContent = uiLabel("marker_saving");
  var data = await markerApi(payload);
  action.removeAttribute("aria-busy");
  action.disabled = Boolean(data.ok);
  feedback.className = "ctl-status " + (data.ok ? "ok" : "err");
  feedback.textContent = data.ok ? uiLabel("marker_saved") :
    data.code === "stale-context" ? uiLabel("settings_stale_context") :
    uiFormat("marker_save_failed", {reason: data.message || uiLabel("wizard_unknown_error")});
});
var API = document.body.dataset.api || "";
function reportSiteExport(stage, details) {
  details = details || {};
  var receipt = {export_id:details.export_id || null, stage:stage, error_name:details.error_name || null};
  if (details.profile_count != null) receipt.profile_count = details.profile_count;
  if (details.http_status != null) receipt.http_status = details.http_status;
  if (receipt.error_name && window.LixityLog) window.LixityLog.error("Website export", receipt);
  window.LixityComponents.request(API + "/site-export-report", {
    method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(receipt), keepalive:true,
  }).then(function(response) {
    if (!response.ok && window.LixityLog) window.LixityLog.warn("Export receipt rejected", response.status);
  }).catch(function() {
    if (window.LixityLog) window.LixityLog.warn("Export receipt could not reach the application");
  });
}
var UI_LABELS = window.LixityLabels ? window.LixityLabels.all() : {};
var welcomeHero = document.getElementById("welcome-hero");
var welcomeDismiss = document.getElementById("welcome-dismiss");
var welcomeShow = document.getElementById("welcome-show");
if (welcomeHero && welcomeDismiss && welcomeShow) {
  var welcomeStorageKey = "lixity:welcome-dismissed";
  var welcomeWasDismissed = false;
  var welcomeInitiallyVisible = !welcomeHero.hidden;
  try { welcomeWasDismissed = localStorage.getItem(welcomeStorageKey) === "1"; } catch (_) { /* Storage may be unavailable. */ }
  function setWelcomeVisible(visible, focusTarget) {
    welcomeHero.hidden = !visible;
    welcomeShow.hidden = visible;
    welcomeShow.setAttribute("aria-expanded", String(visible));
    if (focusTarget) (visible ? welcomeDismiss : welcomeShow).focus();
  }
  setWelcomeVisible(welcomeInitiallyVisible && !welcomeWasDismissed, false);
  welcomeDismiss.addEventListener("click", function() {
    setWelcomeVisible(false, true);
    try { localStorage.setItem(welcomeStorageKey, "1"); } catch (_) { /* Keep this page usable without storage. */ }
  });
  welcomeShow.addEventListener("click", function() {
    setWelcomeVisible(true, true);
    try { localStorage.removeItem(welcomeStorageKey); } catch (_) { /* Keep this page usable without storage. */ }
  });
}
var reviewToggleBtn = document.getElementById("analysis-review-toggle");
var reviewBody = document.getElementById("analysis-review-body");
if (reviewToggleBtn && reviewBody) {
  var reviewHideKey = "lixity:hide-review-guide";
  var reviewHidden = false;
  try { reviewHidden = localStorage.getItem(reviewHideKey) === "1"; } catch (_) { /* ignore */ }
  function applyReviewVisibility(hidden) {
    reviewBody.hidden = hidden;
    reviewToggleBtn.setAttribute("aria-expanded", String(!hidden));
    reviewToggleBtn.textContent = hidden
      ? (reviewToggleBtn.getAttribute("data-show-label") || "Show")
      : (reviewToggleBtn.getAttribute("data-hide-label") || "Hide");
  }
  applyReviewVisibility(reviewHidden);
  reviewToggleBtn.addEventListener("click", function() {
    reviewHidden = !reviewBody.hidden;
    applyReviewVisibility(reviewHidden);
    try {
      if (reviewHidden) localStorage.setItem(reviewHideKey, "1");
      else localStorage.removeItem(reviewHideKey);
    } catch (_) { /* ignore */ }
  });
}
if (window.LixityIcons && typeof window.LixityIcons.svg === "function") {
  [
    ["btn-modal-new-project", "file-text"],
    ["btn-modal-open-project", "folder-open"],
    ["btn-site-export", "share-2"],
    ["welcome-show", "help-circle"]
  ].forEach(function (entry) {
    var el = document.getElementById(entry[0]);
    if (!el || el.querySelector(".lixity-icon-slot")) return;
    var slot = document.createElement("span");
    slot.className = "lixity-icon-slot";
    slot.setAttribute("aria-hidden", "true");
    slot.innerHTML = window.LixityIcons.svg(entry[1], { size: 15 });
    el.prepend(slot);
  });
}
(function initManuscriptPdf() {
  var form = document.getElementById("manuscript-pdf-form");
  if (!form) return;
  var layout = document.getElementById("manuscript-pdf-layout");
  var layoutDesc = document.getElementById("manuscript-pdf-layout-desc");
  var button = document.getElementById("manuscript-pdf-download");
  var status = document.getElementById("manuscript-pdf-status");
  var components = window.LixityComponents;
  var available = form.dataset.available === "true" && !!form.dataset.projectToken;
  var busy = false;
  var sample = document.getElementById("pdf-sample-only");
  var pages = document.getElementById("pdf-sample-pages");
  function syncSample() {
    var sheet = layout.value === "sheet";
    document.getElementById("manuscript-pdf-sample").hidden = !sheet;
    document.getElementById("pdf-sample-options").hidden = !sample.checked;
    sample.disabled = busy || !available || !sheet;
    pages.disabled = sample.disabled || !sample.checked;
  }
  function syncLayoutDescription() {
    syncSample();
    if (!layoutDesc || !layout) return;
    var text = uiLabel("manuscript_pdf_desc_" + layout.value);
    layoutDesc.textContent = text === "manuscript_pdf_desc_" + layout.value ? "" : text;
  }
  layout.addEventListener("change", syncLayoutDescription);
  sample.addEventListener("change", syncSample);
  form.addEventListener("input", () => components.setStatus(status, "", ""));
  syncLayoutDescription();
  function message(key, failed) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key);
  }
  function pending(value) {
    busy = value;
    form.setAttribute("aria-busy", String(value));
    button.setAttribute("aria-busy", String(value));
    layout.disabled = button.disabled = value || !available;
    syncSample();
  }
  form.addEventListener("submit", async function(event) {
    event.preventDefault();
    if (busy || !available) return;
    var selected = layout.value;
    if (!Array.from(layout.options).some(function(option) { return option.value === selected && !option.disabled; })) return;
    var token = form.dataset.projectToken;
    var payload = {layout: selected, project_token: token};
    var path = form.getAttribute("action");
    var filename = "manuscript-" + selected + ".pdf";
    if (selected === "sheet" && sample.checked) {
      if (!pages.reportValidity()) return;
      payload.sample_pages = pages.valueAsNumber;
      payload.source_sha256 = document.body.dataset.manuscriptSourceSha256;
      filename = "manuscript-sample-" + payload.sample_pages + ".pdf";
    }
    function isCurrent() {
      return form.isConnected && token === form.dataset.projectToken && token === document.body.dataset.manuscriptProjectToken &&
        (!payload.sample_pages || payload.source_sha256 === document.body.dataset.manuscriptSourceSha256);
    }
    pending(true);
    message("manuscript_pdf_busy", false);
    try {
      var nativeSave = components.saveExport({path: path, method: "POST", payload: payload}, filename, isCurrent);
      if (nativeSave) {
        await nativeSave;
        if (isCurrent()) components.setStatus(status, "", "");
        return;
      }
      var response = await window.LixityComponents.request(path, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      var blob = await components.readPdfBlob(response);
      if (!isCurrent()) return;
      components.downloadBlob(blob, filename, 1000);
      message("manuscript_pdf_success", false);
    } catch (error) {
      if (!isCurrent()) return;
      if (error?.serverCode === "sample_too_long") {
        message("manuscript_pdf_sample_too_long", true);
        return;
      }
      message("manuscript_pdf_error", true);
      if (error?.serverMessage) status.textContent += " " + error.serverMessage;
    } finally {
      pending(false);
      if (!isCurrent()) components.setStatus(status, "", "");
    }
  });
  pending(false);
})();
(function initSiteExport() {
  var open = document.getElementById("btn-site-export");
  var dialog = document.getElementById("modal-site-export");
  if (!open || !dialog || window.LixitySite.readOnly) return;
  var form = document.getElementById("site-export-form");
  var research = document.getElementById("site-export-research");
  var sources = document.getElementById("site-export-sources");
  var mode = document.getElementById("site-export-mode");
  var profile = document.getElementById("site-export-profile");
  var profileState = document.getElementById("site-export-profile-state");
  var profileDraft = document.getElementById("site-export-profile-draft");
  var editProfiles = document.getElementById("site-export-edit-profiles");
  var cap = document.getElementById("site-export-max-chapter");
  var chapterSelection = document.getElementById("site-export-chapter-selection");
  var chapterChoices = document.getElementById("site-export-chapter-choices");
  var destination = document.getElementById("site-export-destination");
  var format = document.getElementById("site-export-format");
  var reviewLink = document.getElementById("site-export-review-link");
  var reviewAddress = document.getElementById("site-export-review-address");
  var sourceRevision = "";
  var analysisOptions = document.getElementById("site-export-analysis-options");
  var audioOption = document.getElementById("site-export-audio-option");
  var audio = document.getElementById("site-export-audio");
  var analysisChoices = ["chapters", "language", "full"].map(function(key) {
    return document.getElementById("site-export-analysis-" + key);
  });
  var downloadButton = document.getElementById("site-export-download");
  var checkButton = document.getElementById("site-export-check");
  var preflightResult = document.getElementById("site-export-preflight");
  var selectionSerial = 0;
  function invalidatePreflight() {
    selectionSerial++; preflightResult.hidden = true; preflightResult.replaceChildren();
  }
  form.addEventListener("change", invalidatePreflight);
  var status = document.getElementById("site-export-status");
  var token = document.body.dataset.manuscriptProjectToken;
  var busy = false;
  function savedProfiles() {
    return window.LixityPublicationSettings ? window.LixityPublicationSettings.savedProfiles() : {};
  }
  function updateProfiles() {
    var current = profile.value;
    var placeholder = mode.value === "reader" ? "publication_export_manuscript_only" : "publication_export_choose_profile";
    profile.replaceChildren(new Option(uiLabel(placeholder), ""));
    Object.entries(savedProfiles()).forEach(function(entry) { profile.add(new Option(entry[1].title, entry[0])); });
    if (Object.prototype.hasOwnProperty.call(savedProfiles(), current)) profile.value = current;
    else if (current) { cap.value = ""; sources.checked = false; analysisChoices.forEach(function(input) { input.checked = false; }); }
    sync();
  }
  cap.add(new Option(uiLabel("analysis_scope_all"), ""));
  cap.add(new Option(uiLabel("publication_before"), "0"));
  var chapters = document.getElementById("reader-chapter");
  if (chapters) Array.from(chapters.options).forEach(function(option) {
    var match = /^ch-(\d+)$/.exec(option.value);
    if (match) cap.add(new Option(uiFormat("publication_chapter", {number:Number(match[1])}), match[1]));
  });
  function loadChapterChoices() {
    sourceRevision = document.body.dataset.manuscriptSourceSha256 || "";
    chapterChoices.replaceChildren();
    var picker = document.getElementById("reader-chapter");
    if (!picker) return;
    var seen = new Set();
    Array.from(picker.options).forEach(function(option) {
      var match = /^ch-([1-9]\d*)$/.exec(option.value);
      if (!match || seen.has(match[1])) return;
      seen.add(match[1]);
      var label = document.createElement("label");
      var checkbox = document.createElement("input");
      checkbox.type = "checkbox"; checkbox.value = match[1];
      label.append(checkbox, document.createTextNode(option.textContent));
      chapterChoices.append(label);
    });
  }
  function selectedChapterNumbers() {
    return Array.from(chapterChoices.querySelectorAll("input:checked"), function(input) { return Number(input.value); });
  }
  function reviewFormat() {
    return mode.value === "chapters" && format.value === "review-share" && !destination.hidden;
  }
  function syncDestination() {
    var enabled = document.getElementById("set-collaboration-enabled")?.defaultChecked;
    var address = document.getElementById("set-collaboration-url")?.defaultValue;
    destination.hidden = !enabled || mode.value !== "chapters";
    if (destination.hidden) format.value = "zip";
    format.disabled = busy || destination.hidden;
    var isReviewShare = reviewFormat();
    document.getElementById("site-export-title").textContent = uiLabel(isReviewShare ? "collaboration_settings" : "site_export");
    document.getElementById("site-export-intro").hidden = isReviewShare;
    document.getElementById("site-export-scope").hidden = isReviewShare;
    document.getElementById("site-export-share-hint").hidden = !isReviewShare;
    var localDesktopAddress = Boolean(window.lixityDesktop && address?.startsWith("http://"));
    reviewAddress.hidden = !reviewFormat() || !localDesktopAddress;
    reviewAddress.textContent = reviewAddress.hidden ? "" : address;
    reviewLink.hidden = !reviewFormat() || !address || localDesktopAddress;
    if (reviewLink.hidden) reviewLink.removeAttribute("href");
    else reviewLink.href = address;
    downloadButton.textContent = uiLabel(reviewFormat() ? "collaboration_save" : "site_export_download");
  }
  function sync() {
    var selectedChapters = mode.value === "chapters";
    var curated = mode.value === "reader" || mode.value === "companion";
    var saved = savedProfiles(), count = Object.keys(saved).length;
    var editor = document.getElementById("site-publication-editor");
    var state = window.LixityPublicationSettings ? window.LixityPublicationSettings.state() : {invalid:true};
    var selected = !state.invalid && Object.prototype.hasOwnProperty.call(saved, profile.value);
    var manuscriptOnly = mode.value === "reader" && !profile.value;
    var ready = selectedChapters ? sourceRevision && selectedChapterNumbers().length > 0
      : !curated || manuscriptOnly || selected;
    var key = manuscriptOnly ? "publication_export_manuscript_only_hint" :
      state.invalid ? "publication_export_invalid_profiles" :
      !count ? "publication_export_no_profiles" : selected ? "publication_export_profile_hint" : "publication_export_choose_profile";
    profileState.textContent = uiLabel(key);
    profileDraft.textContent = uiLabel("publication_export_unsaved_profiles");
    profileDraft.hidden = !state.unsaved;
    mode.disabled = busy || !token;
    profile.disabled = busy || !token || !curated || !count || state.invalid;
    cap.disabled = busy || !token || !curated || !ready;
    editProfiles.disabled = busy || !editor || editor.disabled;
    editProfiles.textContent = uiLabel(!count ? "publication_export_create_profile" : "publication_export_edit_profiles");
    research.disabled = busy || !token || curated;
    downloadButton.disabled = busy || !token || !ready;
    checkButton.disabled = downloadButton.disabled;
    chapterSelection.hidden = !selectedChapters;
    chapterSelection.disabled = busy || !token || !selectedChapters;
    sources.disabled = busy || (curated ? !selected : !research.checked);
    analysisOptions.hidden = mode.value !== "reader";
    audioOption.hidden = mode.value !== "reader";
    audio.disabled = busy || !token || mode.value !== "reader";
    analysisChoices.forEach(function(input) { input.disabled = busy || !token || mode.value !== "reader"; });
    if (curated ? !selected : !research.checked) sources.checked = false;
    document.getElementById("site-export-publication-options").hidden = !curated;
    document.getElementById("site-export-research-option").hidden = mode.value !== "review";
    document.querySelector(".site-export-includes").hidden = selectedChapters;
    document.getElementById("site-export-note-warning").hidden = mode.value !== "review";
    if (mode.value !== "review") downloadButton.removeAttribute("aria-describedby");
    else downloadButton.setAttribute("aria-describedby", "site-export-note-warning");
    document.getElementById("site-export-scope").textContent = uiLabel("publication_export_scope_" + mode.value);
    syncDestination();
    form.setAttribute("aria-busy", String(busy));
  }
  function message(key, failed, reason) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key) + (reason ? " " + reason : "");
  }
  function localizedLimitFailure(body) {
    var report = body && body.preflight;
    var categories = {
      research_record_bytes:"research", research_authored_revision_count:"research",
      research_response_count:"research", research_response_bytes:"research",
      prepared_data_bytes:"research", publication_bytes:"publication", bundle_bytes:"bundle"
    };
    if (!report || report.schema_version !== "lixity-site-preflight-error/1" ||
        report.ok !== false || report.complete !== false || report.files_written !== false ||
        !Object.prototype.hasOwnProperty.call(categories, report.limit)) return "";
    var category = categories[report.limit];
    var recovery = report.limit === "research_record_bytes" ? "site_export_limit_record_scope" :
      category === "research" ? "site_export_limit_scope" : "site_export_limit_" + category + "_scope";
    var details = document.createElement("details"), summary = document.createElement("summary");
    summary.textContent = uiLabel("site_export_limit_details");
    details.append(summary);
    var unit = Object.prototype.hasOwnProperty.call(report, "limit_bytes") ? "bytes" : "count";
    ["observed", "limit", "overflow"].forEach(function (key) {
      var value = report[key + "_" + unit];
      if (!Number.isSafeInteger(value) || value < 0) return;
      var line = document.createElement("p"); line.className = "ctl-note";
      var amount = new Intl.NumberFormat(document.documentElement.lang || "en").format(value);
      line.textContent = uiLabel("site_export_limit_" + key) + ": " + amount +
        (unit === "bytes" ? " B" : "");
      details.append(line);
    });
    preflightResult.replaceChildren(details); preflightResult.hidden = false;
    return uiLabel("site_export_limit_" + category) + " " + uiLabel(recovery) + " " + uiLabel("site_export_limit_incomplete");
  }
  function reportExport(exportId, stage, error) {
    var errorName = error ? (["AbortError", "NetworkError", "TypeError", "Error"].includes(error.name)
      ? error.name : "Other") : null;
    reportSiteExport(stage, {export_id:/^[0-9a-f]{32}$/.test(exportId) ? exportId : null, error_name:errorName});
  }
  function reportProfiles() {
    if (mode.value === "review" || mode.value === "chapters") return;
    var state = window.LixityPublicationSettings ? window.LixityPublicationSettings.state() : {invalid:true};
    var count = Object.keys(savedProfiles()).length;
    reportSiteExport(state.invalid ? "profiles_invalid" : !count ? "profiles_empty" :
      state.unsaved ? "profiles_unsaved" : "profiles_available", {profile_count:count});
  }
  function resetSelection() {
    mode.value = "chapters"; research.checked = sources.checked = audio.checked = false;
    loadChapterChoices();
    profile.value = cap.value = "";
    format.value = "zip";
    analysisChoices.forEach(function(input) { input.checked = false; });
  }
  function refreshContext() {
    var currentToken = document.body.dataset.manuscriptProjectToken || "";
    if (token === currentToken) return;
    token = currentToken; resetSelection(); invalidatePreflight();
    status.textContent = ""; status.className = "ctl-status"; updateProfiles();
  }
  new MutationObserver(refreshContext).observe(document.body, {
    attributes:true, attributeFilter:["data-manuscript-project-token"]
  });
  open.addEventListener("click", function() {
    if (open.disabled) return;
    invalidatePreflight();
    refreshContext();
    loadChapterChoices();
    status.textContent = ""; status.className = "ctl-status";
    updateProfiles(); dialog.showModal();
  });
  dialog.addEventListener("close", invalidatePreflight);
  mode.addEventListener("change", function() {
    research.checked = sources.checked = audio.checked = false;
    analysisChoices.forEach(function(input) { input.checked = false; });
    updateProfiles(); reportProfiles();
  });
  analysisChoices.forEach(function(input) {
    input.addEventListener("change", function() {
      if (!input.checked) return;
      if (input.value === "full") {
        analysisChoices.forEach(function(other) { if (other !== input) other.checked = false; });
      } else analysisChoices[2].checked = false;
    });
  });
  profile.addEventListener("change", function() { sources.checked = false; sync(); });
  document.addEventListener("lixity:site-publications-saved", function() {
    sources.checked = false; invalidatePreflight(); updateProfiles();
  });
  editProfiles.addEventListener("click", function() {
    dialog.close(); switchActiveView("project");
    var editor = document.getElementById("settings-site-publications");
    if (editor) {
      editor.open = true;
      var target = Object.keys(savedProfiles()).length ? editor.querySelector("summary") :
        editor.querySelector("[data-site-publication-add-profile]");
      if (target) {
        if (typeof scrollAndFlash === "function") scrollAndFlash(target, { block: "nearest" });
        target.focus({ preventScroll: true });
      }
    }
  });
  research.addEventListener("change", sync);
  chapterSelection.addEventListener("change", sync);
  format.addEventListener("change", sync);
  document.addEventListener("lixity:collaboration-settings-saved", function() {
    invalidatePreflight();
    sync();
  });
  reviewLink.addEventListener("click", function(event) {
    if (!window.lixityDesktop?.openExternalUrl) return;
    event.preventDefault();
    if (!reviewLink.hidden) window.lixityDesktop.openExternalUrl(reviewLink.href).catch(function() {
      message("collaboration_open_failed", true);
    });
  });
  async function saveReviewShare(payload, checking, current) {
    var filename = "lixity-review-share.json";
    var saved = !checking && window.LixityComponents.saveExport(
      {path: API + "/collaboration-share", method: "POST", payload:payload}, filename, current);
    if (saved) {
      var outcome = await saved;
      return current() && outcome?.saved ? "saved" : "cancelled";
    }
    var response = await window.LixityComponents.request(window.LixitySite.endpoint("collaboration-share"), {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify(checking ? {...payload, preflight:true} : payload)
    });
    if (!current()) return "cancelled";
    if (response.status === 409) return "stale";
    if (!response.ok || response.headers.get("Content-Type")?.split(";")[0] !== "application/json") {
      throw new Error("Review share unavailable");
    }
    if (checking) {
      var checked = await response.json();
      var report = checked.review_share;
      if (!current()) return "cancelled";
      if (!checked.ok || !Array.isArray(report?.chapter_numbers) || !Number.isSafeInteger(report.byte_length)) {
        throw new Error("Invalid review share receipt");
      }
      var line = document.createElement("p");
      line.className = "ctl-note";
      line.textContent = uiLabel("publication_export_chapters") + " · " + report.chapter_numbers.join(", ")
        + " · " + new Intl.NumberFormat(document.documentElement.lang || "en").format(report.byte_length) + " B";
      preflightResult.replaceChildren(line);
      preflightResult.hidden = false;
      return "checked";
    }
    var blob = await response.blob();
    var share = JSON.parse(await blob.text());
    if (!current()) return "cancelled";
    if (share.schema_version !== "lixity-collaboration-share/1" ||
        JSON.stringify(share.chapters?.map(chapter => chapter.number)) !== JSON.stringify(payload.chapter_numbers)) {
      throw new Error("Invalid review share response");
    }
    window.LixityComponents.downloadBlob(blob, filename, 1000);
    return "saved";
  }
  form.addEventListener("submit", async function(event) {
    event.preventDefault();
    refreshContext();
    if (downloadButton.disabled) return;
    var selectedChapters = mode.value === "chapters";
    var curated = mode.value === "reader" || mode.value === "companion";
    var payload = {project_token:token, include_research:!curated && research.checked,
      include_source_files:(curated || research.checked) && sources.checked};
    if (selectedChapters) {
      payload.mode = "reader";
      payload.chapter_numbers = selectedChapterNumbers();
      payload.expected_source_sha256 = sourceRevision;
    } else if (curated) {
      payload.mode = mode.value;
      if (profile.value) payload.publication_profile = profile.value;
      payload.max_chapter = cap.value === "" ? null : Number(cap.value);
      var analysisSections = analysisChoices.filter(function(input) { return input.checked; }).map(function(input) { return input.value; });
      if (mode.value === "reader" && analysisSections.length) payload.analysis_sections = analysisSections;
      if (mode.value === "reader" && audio.checked) payload.include_audio = true;
    }
    var checking = event.submitter === checkButton, requestToken = token;
    var review = reviewFormat();
    function sameExportContext() { return token === requestToken && document.body.dataset.manuscriptProjectToken === requestToken; }
    invalidatePreflight();
    var selectedSerial = selectionSerial;
    busy = true; sync(); message("site_export_busy");
    var reason = "";
    var failureKey = "site_export_network_error";
    var exportId = "", stage = "response_read";
    try {
      if (review) {
        failureKey = "collaboration_save_failed";
        var reviewResult = await saveReviewShare({
          project_token:token, expected_source_sha256:sourceRevision, chapter_numbers:selectedChapterNumbers()
        }, checking, function() { return sameExportContext() && selectedSerial === selectionSerial && dialog.open; });
        if (!sameExportContext() || selectedSerial !== selectionSerial || !dialog.open) return;
        if (reviewResult === "stale") message("collaboration_stale", true);
        else if (reviewResult === "saved") message("collaboration_saved");
        else status.textContent = "";
        return;
      }
      var nativeSave = !checking && window.LixityComponents.saveExport(
        {path: API + "/site-export", method: "POST", payload: payload},
        "lixity-reading-website.zip", sameExportContext
      );
      if (nativeSave) {
        stage = "download_start";
        failureKey = "site_export_download_error";
        var outcome = await nativeSave;
        if (!sameExportContext()) return;
        if (outcome && outcome.saved) {
          message("site_export_success");
        } else {
          status.textContent = "";
        }
        return;
      }
      var response = await window.LixityComponents.request(window.LixitySite.endpoint(checking ? "site-preflight" : "site-export"), {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      if (!sameExportContext()) return;
      exportId = response.headers.get("X-Lixity-Export-ID") || "";
      if (!response.ok) {
        reason = "HTTP " + response.status;
        try {
          var body = await response.json();
          if (body && typeof body.message === "string" && body.message.trim()) reason = body.message;
          reason = localizedLimitFailure(body) || reason;
        }
        catch (_) { /* Preserve the HTTP status for non-JSON errors. */ }
        throw new Error("Website export unavailable");
      }
      if (checking) {
        var checked = await response.json(), report = checked && checked.preflight;
        if (!checked.ok || !report || report.schema_version !== "lixity-site-preflight/1" ||
            !report.sizes || !report.media || !Array.isArray(report.warnings)) throw new Error("Invalid export check");
        if (selectedSerial !== selectionSerial) return;
        function line(text) {
          var p = document.createElement("p"); p.className = "ctl-note"; p.textContent = text; preflightResult.appendChild(p);
        }
        function size(bytes) { return (bytes / (1024 * 1024)).toFixed(2) + " MiB"; }
        var htmlBytes = typeof report.sizes.total_html_bytes === "number" ? report.sizes.total_html_bytes : report.sizes.html_bytes;
        if (report.language) line(uiLabel("project_edition_language") + " · " + report.language);
        if (report.chapter_numbers) line(uiLabel("publication_export_chapters") + " · " + report.chapter_numbers.join(", "));
        else if (report.max_chapter != null) line(uiLabel("publication_export_cap") + " · " + report.max_chapter);
        line(uiFormat("site_preflight_sizes", {html:size(htmlBytes), zip:size(report.sizes.zip_bytes), total:size(report.sizes.total_bytes)}));
        line(uiFormat("site_preflight_media", {references:report.media.references, unavailable:report.media.unavailable,
          omitted:report.media.not_packaged, credits:report.media.missing_attribution, ordinary:report.media.ordinary_image_references}));
        if (report.full_dossiers?.length) {
          line(uiCountFormat("site_preflight_spoilers", report.full_dossiers.length, {chapter:report.max_chapter}));
          report.full_dossiers.forEach(entry => line(entry.title + " · " + uiFormat("publication_chapter", {number:entry.reveal_after_chapter})));
        }
        if (report.media.ordinary_image_locations?.length) {
          var references = document.createElement("details"), caption = document.createElement("summary");
          caption.textContent = uiLabel("image_reference_details");
          references.appendChild(caption);
          report.media.ordinary_image_locations.forEach(function(location) {
            var item = document.createElement("p");
            item.textContent = location.dossier_id + " · " + uiFormat("research_revision_number", {revision:location.revision}) +
              " · " + location.destination + " (×" + location.occurrences + ")";
            references.appendChild(item);
          });
          preflightResult.appendChild(references);
        }
        if (report.warnings.includes("large_html") || report.warnings.includes("large_zip")) line(uiLabel("site_preflight_large"));
        line(uiLabel("site_preflight_note")); preflightResult.hidden = false; status.textContent = "";
        return;
      }
      failureKey = "site_export_response_error";
      if ((response.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase() !== "application/zip") {
        reason = uiLabel(failureKey) + " (HTTP " + response.status + "; Content-Type: " +
          (response.headers.get("Content-Type") || "\u2014") + ")";
        throw new Error("Expected a ZIP response");
      }
      failureKey = "site_export_transfer_error";
      var blob = await response.blob();
      if (!sameExportContext()) return;
      stage = "zip_check";
      failureKey = "site_export_response_error";
      var magic = new Uint8Array(await blob.slice(0, 4).arrayBuffer());
      if (!sameExportContext()) return;
      if (blob.size < 22 || magic[0] !== 0x50 || magic[1] !== 0x4b ||
          !((magic[2] === 3 && magic[3] === 4) || (magic[2] === 5 && magic[3] === 6))) {
        reason = uiLabel(failureKey);
        throw new Error("Invalid ZIP response");
      }
      stage = "download_start";
      failureKey = "site_export_download_error";
      window.LixityComponents.downloadBlob(blob, "lixity-reading-website.zip", 1000);
      reportExport(exportId, "download_started");
      message("site_export_success");
    } catch (error) {
      if (!sameExportContext()) return;
      if (review) {
        if (dialog.open && selectedSerial === selectionSerial) {
          message(error?.status === 409 ? "collaboration_stale" : failureKey, true);
        }
        return;
      }
      reportExport(exportId, stage, error);
      if (!reason) {
        reason = localizedLimitFailure(error) || uiLabel(failureKey);
        if (!error?.preflight && Number.isInteger(error?.status)) reason += " (HTTP " + error.status + ")";
      }
      message("site_export_error", true, reason);
    }
    finally {
      busy = false; sync();
      // Some browsers move focus out of a modal when a programmatic download
      // starts. Restore a usable in-dialog focus only when it was actually lost.
      if (selectedSerial === selectionSerial && dialog.open &&
          (document.activeElement === document.body || document.activeElement === dialog)) {
        (checking ? checkButton : downloadButton).focus();
      }
    }
  });
  updateProfiles();
})();
(function initNdaDraft() {
  var form = document.getElementById("nda-draft-form");
  if (!form) return;
  var preview = document.getElementById("nda-draft-preview");
  var previewWrap = document.getElementById("nda-preview-wrap");
  var status = document.getElementById("nda-draft-status");
  var pdfButton = document.getElementById("nda-pdf-btn");
  var textButton = document.getElementById("nda-text-btn");
  var busy = false;
  var fields = ["name", "address", "project_name", "date", "place"];
  var dateInput = form.elements.namedItem("date");
  if (dateInput && !dateInput.value) {
    var today = new Date();
    dateInput.value = today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0")
      + "-" + String(today.getDate()).padStart(2, "0");
  }

  function message(key, failed) {
    status.className = "ctl-status " + (failed ? "err" : "ok");
    status.textContent = uiLabel(key);
  }
  function pending(value) {
    busy = value;
    form.setAttribute("aria-busy", String(value));
    form.querySelectorAll("input, textarea, button").forEach(function(control) { control.disabled = value; });
  }
  async function generate(format, showPreview) {
    if (busy || !form.reportValidity()) return;
    var payload = {format: format};
    fields.forEach(function(key) { payload[key] = form.elements.namedItem(key).value.trim(); });
    var missing = fields.find(function(key) { return key !== "address" && !payload[key]; });
    if (missing) {
      message("nda_draft_required", true);
      form.elements.namedItem(missing).focus();
      return;
    }
    pending(true);
    message("nda_draft_working", false);
    var reason = "";
    try {
      var response = await window.LixityComponents.request(API + "/nda-draft", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      if (!response.ok) {
        try {
          var errorBody = await response.json();
          if (typeof errorBody.message === "string") reason = errorBody.message;
        } catch (_) { /* Keep the localized failure message. */ }
        throw new Error("NDA draft unavailable");
      }
      var contentType = response.headers.get("Content-Type") || "";
      if (!contentType.startsWith(format === "pdf" ? "application/pdf" : "text/plain")) {
        throw new Error("NDA draft unavailable");
      }
      if (showPreview) {
        preview.textContent = await response.text();
        previewWrap.hidden = false;
        message("nda_draft_ready", false);
      } else {
        var downloaded = await window.LixityComponents.downloadBlob(await response.blob(), format === "pdf" ? "nda.pdf" : "nda.txt", 1000);
        if (downloaded) message("nda_draft_downloaded", false);
        else status.textContent = "";
      }
    } catch (_) {
      // Neither submitted personal details nor returned agreement text are logged.
      message("nda_draft_failed", true);
      if (reason) status.textContent += " " + reason;
    } finally { pending(false); }
  }
  form.addEventListener("submit", function(event) {
    event.preventDefault();
    generate("text", true);
  });
  form.addEventListener("input", function() {
    preview.textContent = "";
    previewWrap.hidden = true;
    status.textContent = "";
  });
  pdfButton.addEventListener("click", function() { generate("pdf", false); });
  textButton.addEventListener("click", function() { generate("text", false); });
  pending(false);
})();
var settingsForm = document.getElementById("settings-form");
var locationMode = document.getElementById("set-location-mode");
var locationNames = document.getElementById("set-location-names");
if (locationMode && locationNames) {
  locationMode.addEventListener("change", function() {
    locationNames.disabled = locationMode.value !== "names";
    document.getElementById("location-names-field").hidden = locationNames.disabled;
    locationNames.setCustomValidity("");
  });
  locationNames.addEventListener("input", function() { locationNames.setCustomValidity(""); });
}
function thresholdValue(field) {
  if (field.type === "number") return field.valueAsNumber;
  return field.dataset.thresholdKey === "flag_min_severity" ? Number(field.value) : field.value;
}
if (settingsForm) {
  var presetSelect = document.getElementById("set-threshold-preset");
  var presets = JSON.parse(presetSelect.dataset.presets);
  var thresholdFields = Array.from(settingsForm.querySelectorAll("[data-threshold-key]"));
  function syncThresholdPreset() {
    var matched = Object.keys(presets).find(function(name) {
      return thresholdFields.every(function(field) {
        return thresholdValue(field) === presets[name][field.dataset.thresholdKey];
      });
    });
    presetSelect.value = matched || "custom";
  }
  presetSelect.addEventListener("change", function() {
    var chosen = presets[presetSelect.value];
    if (!chosen) return;
    thresholdFields.forEach(function(field) {
      field.value = String(chosen[field.dataset.thresholdKey]);
      field.setCustomValidity("");
    });
  });
  thresholdFields.forEach(function(field) {
    field.addEventListener("input", syncThresholdPreset);
    field.addEventListener("change", syncThresholdPreset);
  });
  var nameButton = settingsForm.querySelector("[data-word-names]");
  if (nameButton) nameButton.addEventListener("click", function() {
    addFrequentNames(settingsForm.querySelector("#set-hidden-words"), JSON.parse(nameButton.dataset.wordNames));
  });
  var starterChoice = settingsForm.querySelector("#set-starters");
  if (starterChoice) starterChoice.addEventListener("change", function() {
    settingsForm.querySelector("#starter-editor").hidden = starterChoice.value !== "custom";
  });
  settingsForm.addEventListener("input", function() {
    settingsForm.querySelectorAll("input, #set-language").forEach(function(input) { input.setCustomValidity(""); });
  });
  settingsForm.addEventListener("submit", function(event) {
    event.preventDefault();
    submitSettings();
  });
  document.getElementById("settings-reset").addEventListener("click", function() {
    settingsForm.querySelectorAll("[data-default]").forEach(function(input) {
      input.value = input.dataset.default;
      input.setCustomValidity("");
    });
    document.getElementById("settings-thresholds").open = true;
    syncThresholdPreset();
  });
}
var fdrFilter = document.getElementById("heatmap-fdr-only");
if (fdrFilter) {
  fdrFilter.addEventListener("change", function() {
    if (window.LixityAnalysisScope) { window.LixityAnalysisScope.apply(); return; }
    var visible = 0;
    document.querySelectorAll("#heatmap tbody tr[data-fdr-count]").forEach(function(row) {
      row.hidden = fdrFilter.checked && Number(row.dataset.fdrCount) === 0;
      if (!row.hidden) visible++;
    });
    document.getElementById("heatmap-empty").hidden = visible > 0;
  });
  fdrFilter.disabled = false;
}
var projectSelectionRevision = 0;
async function runAction(action, payload, button, canReload, acceptResponse, workspaceFragment = "") {
  var selectionRevision = ["project-open", "project-create", "load"].includes(action) ? ++projectSelectionRevision : null;
  var savingSettings = action === "settings";
  var status = document.getElementById(savingSettings ? "settings-save-status" : "ctl-status");
  var {setStatus, setButtonPending} = window.LixityComponents;
  setStatus(status, uiLabel(savingSettings ? "settings_applying" : "editor_loading"), "loading");
  setButtonPending(button, true);
  var url = API + "/" + action;
  try {
    var res = await window.LixityComponents.request(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {})
    });
    var data = await res.json();
    if (!res.ok) data.ok = false;
    if (acceptResponse && !acceptResponse()) return data;
    var message = data.message;
    if (savingSettings) {
      if (data.ok) message = uiLabel("settings_applied");
      else if (data.code === "stale-context") message = uiLabel("settings_stale_context");
      else if (data.code === "invalid-language") message = uiLabel("settings_invalid_language");
    }
    setStatus(status, message, data.ok === true, {prefix: !savingSettings});
    if (data.ok && data.reload) {
      setTimeout(function () { if (!canReload || canReload()) {
        if (typeof data.workspace_url === "string" && /^\/w\/[a-f0-9]{32}\/$/.test(data.workspace_url)) {
          if (selectionRevision === projectSelectionRevision) location.assign(data.workspace_url + workspaceFragment);
        }
        else location.reload();
      } }, 1200);
    }
    return data;
  } catch (err) {
    if (acceptResponse && !acceptResponse()) return {ok: false, message: String(err)};
    LixityLog.error("runAction (" + action + ") error:", err);
    setStatus(status, savingSettings ? uiLabel("settings_connection_failed") : String(err), false, {prefix: !savingSettings});
    return { ok: false, message: String(err) };
  } finally {
    setButtonPending(button, false);
  }
}
function corpusNumber(text, decimalShift) {
  if (!text) return NaN;
  if (!decimalShift) return Number(text);
  // Move the decimal point before converting. Dividing an already rounded
  // percentage can move an inclusive cutoff by one representable value.
  var [digits, exponent = "0"] = text.toLowerCase().split("e");
  return Number(digits + "e" + (Number(exponent) - decimalShift));
}
function settingsSnapshot(settings) {
  // Keep unnamed checkboxes distinct even when several share an empty ID.
  return JSON.stringify(Array.from(settings.querySelectorAll("input, textarea, select"), function(field) {
    return [field.id, snapshotFieldValue(field)];
  }));
}

function collectProjectDefaults(settings, payload) {
  var submitted = new Map();
  function record(group, key, value) {
    payload[key] = value;
    submitted.set(group, JSON.stringify(value));
  }
  var dossierDrafts = settings.querySelector("[data-dossier-drafts-key]");
  if (dossierDrafts) {
    var draftSettings = Object.fromEntries(Array.from(dossierDrafts.querySelectorAll("[data-dossier-drafts-field]"), function(field) {
      return [field.dataset.dossierDraftsField, field.type === "checkbox" ? field.checked : field.valueAsNumber];
    }));
    var initialDraftSettings = JSON.parse(dossierDrafts.dataset.initial);
    if (Object.keys(draftSettings).some(function(key) { return draftSettings[key] !== initialDraftSettings[key]; })) {
      record(dossierDrafts, dossierDrafts.dataset.dossierDraftsKey, draftSettings);
    }
  }
  var excerptSettings = settings.querySelector("[data-excerpt-key]");
  if (excerptSettings) {
    var excerptValue = {
      context: Number(excerptSettings.querySelector('[data-excerpt-field="context"]').valueAsNumber),
      marks: Array.from(excerptSettings.querySelectorAll("[data-excerpt-mark]:checked"), function(field) {
        return field.dataset.excerptMark;
      }),
      marker_states: ["open"].concat(Array.from(excerptSettings.querySelectorAll("[data-excerpt-state]:checked"), function(field) {
        return field.dataset.excerptState;
      })),
      format: excerptSettings.querySelector('[data-excerpt-field="format"]').value,
      evidence: excerptSettings.querySelector('[data-excerpt-field="evidence"]').checked
    };
    var initialExcerpt = JSON.parse(excerptSettings.dataset.initial || "{}");
    var excerptChanged = excerptValue.context !== initialExcerpt.context ||
      excerptValue.format !== initialExcerpt.format || excerptValue.evidence !== initialExcerpt.evidence ||
      JSON.stringify(excerptValue.marks) !== JSON.stringify(initialExcerpt.marks) ||
      JSON.stringify(excerptValue.marker_states) !== JSON.stringify(initialExcerpt.marker_states);
    if (excerptChanged) record(excerptSettings, excerptSettings.dataset.excerptKey, excerptValue);
  }
  var genreCorridor = settings.querySelector("#set-genre-corridor");
  if (genreCorridor && genreCorridor.value !== genreCorridor.dataset.initial) {
    payload.genre_corridor = genreCorridor.value || null;
    submitted.set(genreCorridor, genreCorridor.value);
  }
  return submitted;
}

function addFrequentNames(field, names) {
  function key(word) { return word.normalize("NFC").toLowerCase(); }
  var existing = new Set(wordListValues(field).map(key));
  var additions = names.filter(function(name) { return !existing.has(key(name)); });
  if (additions.length) {
    field.value = [field.value.trimEnd(), ...additions].filter(Boolean).join("\n");
    field.dispatchEvent(new Event("input", {bubbles:true}));
  }
  field.focus({preventScroll:true});
  field.scrollIntoView({block:"center", behavior:"instant"});
}

function wordListValues(field) {
  return field.value.normalize("NFC").split(/[,\s]+/u).filter(Boolean);
}

function collectStarterChanges(settings, choice, payload, submitted) {
  var field = settings.querySelector("#set-starter-words");
  var custom = choice.value === "custom";
  if (choice.value === choice.dataset.initial && (!custom || field.value === (field.dataset.initial ?? field.defaultValue))) return;
  var value = choice.value === "1";
  if (custom) {
    value = wordListValues(field);
    submitted.set(field, field.value);
  } else if (choice.dataset.initial === "custom") {
    value = JSON.parse(choice.dataset.presets)[choice.value];
  }
  submitted.set(choice, choice.value);
  payload.starter_preset = {[choice.dataset.language]: value};
}

function collectCorpusChanges(settings, payload) {
  var submittedCorpusFields = new Map();
  settings.querySelectorAll("[data-corpus-field]").forEach(function(field) {
    var shift = Number(field.dataset.decimalShift);
    var value = corpusNumber(field.value, shift);
    if (shift && value === 0 && field.validity.valid) field.setCustomValidity(uiLabel("settings_bound_error"));
    if (value !== corpusNumber(field.dataset.initial, shift)) {
      payload[field.dataset.corpusField] = value;
      submittedCorpusFields.set(field, field.value);
    }
  });
  var starters = settings.querySelector("#set-starters");
  if (starters) collectStarterChanges(settings, starters, payload, submittedCorpusFields);
  window.LixityWordBank?.collect(payload, submittedCorpusFields);
  var hidden = settings.querySelector("#set-hidden-words");
  if (hidden && hidden.value !== (hidden.dataset.initial ?? hidden.defaultValue)) {
    payload.frequent_word_exclusions = {
      ...JSON.parse(settings.dataset.wordExclusions), [settings.dataset.wordLanguage]: wordListValues(hidden)
    };
    submittedCorpusFields.set(hidden, hidden.value);
  }
  return submittedCorpusFields;
}

function validateSettingsNumbers(settings) {
  var mild = document.getElementById("set-z-mild");
  var strong = document.getElementById("set-z-strong");
  settings.querySelectorAll("input[type=number]").forEach(function(input) {
    var value = input.valueAsNumber;
    var excluded = (input.dataset.minExclusive === "true" && value <= Number(input.min)) ||
      (input.dataset.maxExclusive === "true" && value >= Number(input.max));
    input.setCustomValidity(excluded ? input.dataset.boundError || input.title || uiLabel("settings_bound_error") : "");
  });
  strong.setCustomValidity(strong.valueAsNumber < mild.valueAsNumber
    ? document.getElementById("settings-order-error").textContent : "");
  settings.querySelectorAll("[data-order-error]").forEach(function(group) {
    var ordered = Array.from(group.querySelectorAll("[data-ascending]"));
    ordered.slice(1).forEach(function(field, index) {
      if (field.validity.valid && ordered[index].valueAsNumber >= field.valueAsNumber) {
        field.setCustomValidity(group.dataset.orderError);
      }
    });
  });
}

function collectLocationChanges(payload) {
  if (locationMode && locationMode.value) {
    var configured = locationNames.value.split("\n").map(function(name) { return name.trim(); }).filter(Boolean);
    var searchNames = locationMode.value === "names";
    var limit = Number(locationNames.dataset.nameLimit);
    var lengthInvalid = configured.some(function(name) { return Array.from(name).length > limit; });
    locationNames.setCustomValidity(!searchNames ? "" : !configured.length ? uiLabel("settings_location_names_empty") :
      lengthInvalid ? uiFormat("settings_location_names_limit", {limit: limit}) : "");
    var places = searchNames ? configured : locationMode.value === "off" ? [] : locationMode.value;
    if (JSON.stringify(places) !== locationMode.dataset.initial) payload.locations = places;
  }
}

function validateSettingsForm(settings, payload) {
  if (!settings.checkValidity()) {
    if (Object.prototype.hasOwnProperty.call(payload, "site_publications")) {
      reportSiteExport("profiles_invalid", {error_name:"Error"});
    }
    var invalid = settings.querySelector("input:invalid, select:invalid, textarea:invalid");
    for (var ancestor = invalid && invalid.parentElement; ancestor && ancestor !== settings; ancestor = ancestor.parentElement) {
      if (ancestor.tagName === "DETAILS") ancestor.open = true;
    }
    settings.reportValidity();
    return false;
  }
  return true;
}

async function submitSettings() {
  var settings = document.getElementById("settings-form");
  if (!settings) return;
  var button = settings.querySelector('[data-action="settings"]');
  if (button.disabled) return;
  var payload = {};
  validateSettingsNumbers(settings);
  if (window.LixityRegisterSettings) Object.assign(payload, window.LixityRegisterSettings.readChanges());
  if (window.LixityPublicationSettings) Object.assign(payload, window.LixityPublicationSettings.readChanges());
  var submittedCorpusFields = collectCorpusChanges(settings, payload);
  var language = settings.querySelector("#set-language");
  var changingLists = payload.starter_preset || payload.frequent_word_exclusions || payload.word_bank;
  language.setCustomValidity(changingLists && language.value !== "auto" && language.value !== settings.dataset.wordLanguage
    ? uiLabel("settings_language_lists_separate") : "");
  var submittedGroups = collectProjectDefaults(settings, payload);
  collectLocationChanges(payload);
  if (!validateSettingsForm(settings, payload)) return;
  payload.language = document.getElementById("set-language").value;
  var title = document.getElementById("set-title");
  if (title.value !== settings.dataset.titleInitial) payload.title = title.value;
  settings.querySelectorAll("[data-threshold-key]").forEach(function(field) {
    payload[field.dataset.thresholdKey] = thresholdValue(field);
  });
  var breaks = document.getElementById("set-preserve-breaks");
  if (breaks && breaks.checked !== breaks.defaultChecked) payload.preserve_line_breaks = breaks.checked;
  var collaborationEnabled = document.getElementById("set-collaboration-enabled");
  var collaborationUrl = document.getElementById("set-collaboration-url");
  if (collaborationEnabled && (collaborationEnabled.checked !== collaborationEnabled.defaultChecked
      || collaborationUrl.value.trim() !== collaborationUrl.defaultValue)) {
    payload.collaboration = {enabled:collaborationEnabled.checked, review_url:collaborationUrl.value.trim()};
  }
  var author = document.getElementById("set-author-name");
  var authorEnabled = author && author.dataset.authorSettingEnabled === "true";
  if (authorEnabled && author.value.trim() !== settings.dataset.authorInitial) {
    payload.author_name = author.value.trim();
    author.disabled = true;
  }
  var publication = {};
  settings.querySelectorAll("[data-publication-key]").forEach(function(field) {
    publication[field.dataset.publicationKey] = field.type === "checkbox" ? field.checked : field.value;
  });
  var initialPublication = JSON.parse(settings.dataset.publicationInitial || "{}");
  var samePublication = Object.keys(publication).every(function(key) { return publication[key] === initialPublication[key]; });
  if (settings.dataset.publicationEditable === "true" && !samePublication) payload.publication = publication;
  var submittedToken = settings.dataset.projectToken || "";
  var acceptedToken = submittedToken;
  if (submittedToken) payload.project_token = submittedToken;
  var saveDefaults = document.getElementById("set-save-analysis-defaults");
  if (saveDefaults && !saveDefaults.disabled && saveDefaults.checked) payload.save_analysis_defaults = true;
  var submitted = settingsSnapshot(settings);
  function sameContext() { return settings.isConnected && settings.dataset.projectToken === acceptedToken; }
  function unchanged() { return sameContext() && settingsSnapshot(settings) === submitted; }
  try {
    var result = await runAction("settings", payload, button, unchanged, sameContext);
    if (result.ok && sameContext()) {
      var syncedTokens = window.LixityComponents.syncProjectTokens(result, {settingsForm: settings});
      if (syncedTokens.projectToken) acceptedToken = syncedTokens.projectToken;
      if (Object.prototype.hasOwnProperty.call(payload, "title")) settings.dataset.titleInitial = payload.title;
      if (Object.prototype.hasOwnProperty.call(payload, "author_name")) settings.dataset.authorInitial = payload.author_name;
      if (Object.prototype.hasOwnProperty.call(payload, "locations")) locationMode.dataset.initial = JSON.stringify(payload.locations);
      if (breaks && Object.hasOwn(payload, "preserve_line_breaks")) breaks.defaultChecked = payload.preserve_line_breaks;
      if (payload.collaboration) {
        collaborationEnabled.defaultChecked = payload.collaboration.enabled;
        collaborationUrl.defaultValue = payload.collaboration.review_url;
        document.dispatchEvent(new Event("lixity:collaboration-settings-saved"));
      }
      submittedCorpusFields.forEach(function(value, field) { field.dataset.initial = value; });
      window.LixityWordBank?.accepted(payload);
      submittedGroups.forEach(function(value, field) { field.dataset.initial = value; });
      if (payload.publication) settings.dataset.publicationInitial = JSON.stringify(payload.publication);
      if (payload.register_profiles && window.LixityRegisterSettings) window.LixityRegisterSettings.accepted({
        register_profiles: payload.register_profiles, chapter_registers: payload.chapter_registers
      });
      if (Object.prototype.hasOwnProperty.call(payload, "site_publications") && window.LixityPublicationSettings) {
        window.LixityPublicationSettings.accepted(payload.site_publications);
      }
    }
    return result;
  }
  finally { if (authorEnabled) author.disabled = false; }
}
document.querySelectorAll("[data-action]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    if (btn.disabled || btn.dataset.payload === "settings") return;
    var payload = {};
    if (btn.dataset.payload === "format") {
      payload.format = document.getElementById("fmt").value;
    }
    if (btn.dataset.payload === "load") {
      var input = document.getElementById("ms-file");
      if (!input.files || !input.files.length) {
        manuscriptFileError();
        return;
      }
      var file = input.files[0];
      if (!supportedManuscriptFile(file)) { manuscriptFileError(); return; }
      var {setStatus, setButtonPending} = window.LixityComponents;
      setButtonPending(btn, true);
      setStatus("ctl-status", uiLabel("research_ingesting_reading"), "loading");
      var reader = new FileReader();
      reader.onload = function () {
        runAction("load", { name: file.name, content: reader.result }, btn);
      };
      reader.onerror = reader.onabort = function () {
        manuscriptFileError("manuscript_read_failed");
        setButtonPending(btn, false);
      };
      try { reader.readAsText(file); }
      catch (_) { reader.onerror(); }
      return;
    }
    runAction(btn.dataset.action, payload, btn);
  });
});

function syncSelectPills(selectId) {
  var select = document.getElementById(selectId);
  if (!select) return;
  document.querySelectorAll('[data-sync-select="' + selectId + '"] button[data-value]').forEach(function (btn) {
    btn.setAttribute("aria-pressed", String(btn.dataset.value === select.value));
    btn.disabled = Boolean(select.disabled);
  });
}

(function initSelectPillGroups() {
  var groups = document.querySelectorAll("[data-sync-select]");
  if (!groups.length) return;
  var boundSelects = new Set();
  groups.forEach(function (group) {
    var selectId = group.dataset.syncSelect;
    var select = document.getElementById(selectId);
    if (!select) return;
    group.addEventListener("click", function (event) {
      var btn = event.target.closest("button[data-value]");
      if (!btn || btn.disabled || select.disabled) return;
      if (select.value !== btn.dataset.value) {
        select.value = btn.dataset.value;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      syncSelectPills(selectId);
    });
    if (!boundSelects.has(selectId)) {
      boundSelects.add(selectId);
      select.addEventListener("change", function () { syncSelectPills(selectId); });
      new MutationObserver(function () { syncSelectPills(selectId); })
        .observe(select, { attributes: true, attributeFilter: ["disabled"] });
    }
    syncSelectPills(selectId);
  });

  var scopeStatus = document.getElementById("analysis-scope-status");
  if (scopeStatus) {
    new MutationObserver(function () {
      syncSelectPills("analysis-scope-register");
      syncSelectPills("analysis-scope-pov");
    }).observe(scopeStatus, { childList: true, characterData: true, subtree: true });
  }

})();

// Use the reader's own text, stopping at a structural break or a missing paragraph.
(function setupDialoguePreview() {
  var preview = document.querySelector(".dialogue-preview");
  if (!preview) return;
  var panel = document.querySelector(preview.parentElement.querySelector("a[data-jump]").dataset.jump);
  var lines = [];
  while (panel?.matches(".ptext") && lines.length < Number(preview.dataset.count)) {
    var text = paragraphContent[panel.id]?.[0];
    if (!text) break;
    var line = document.createElement("p");
    line.textContent = text;
    lines.push(line);
    panel = panel.nextElementSibling;
  }
  if (lines.length < 2) return;
  var later = preview.querySelector("input");
  preview.querySelector("#dialogue-opening").append(...lines);
  lines[0].hidden = later.checked;
  later.addEventListener("change", function() { lines[0].hidden = later.checked; });
  preview.hidden = false;
})();
