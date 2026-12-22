// Native disclosures retain their DOM (including unsaved form values).
function revealDisclosures(target) {
  for (var parent = target && target.parentElement; parent; parent = parent.parentElement) {
    if (parent.tagName === "DETAILS") parent.open = true;
  }
}

function collapseDisclosure(disclosure) {
  if (!disclosure || disclosure.tagName !== "DETAILS") return;
  disclosure.open = false;
  var summary = disclosure.querySelector(":scope > summary");
  if (summary) summary.focus({preventScroll: true});
  if (summary && summary.getBoundingClientRect().top < 0) summary.scrollIntoView({block: "nearest"});
}

document.addEventListener("click", function(event) {
  var close = event.target.closest("[data-close-disclosure]");
  if (close) collapseDisclosure(document.getElementById(close.dataset.closeDisclosure));
});

document.addEventListener("keydown", function(event) {
  if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
  // Let selects and temporary overlays manage their own Escape behavior.
  if (event.target.closest("select, #set-hidden-words, #set-starter-words, [role=dialog], dialog, [role=listbox]")) return;
  var disclosure = event.target.closest("details[open]");
  if (!disclosure) return;
  event.preventDefault();
  collapseDisclosure(disclosure);
});

// Analysis interactions: paragraph open/close, jump-and-flash,
// style tabs and keyboard handling (extracted from dashboard.js).
function highlightCell(cell, on) {
  var table = cell.closest("table");
  if (!table) return;
  var row = cell.parentElement;
  var index = Array.prototype.indexOf.call(row.children, cell);
  row.querySelectorAll("td.z").forEach(function (td) {
    if (td === cell || index < 1) td.classList.toggle("hl", on);
  });
  if (index < 1) return;
  table.querySelectorAll("tbody tr").forEach(function (tr) {
    var td = tr.children[index];
    if (td) td.classList.toggle("hl", on);
  });
}

document.addEventListener("mouseover", function (event) {
  var cell = event.target.closest ? event.target.closest("td.z[data-chapter]") : null;
  if (cell) highlightCell(cell, true);
}, { passive: true });

document.addEventListener("mouseout", function (event) {
  var cell = event.target.closest ? event.target.closest("td.z[data-chapter]") : null;
  if (cell) highlightCell(cell, false);
}, { passive: true });

var passageMotionPreference = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
function revealChapter(node) {
  var chapter = node && node.closest ? node.closest(".chapter.collapsed") : null;
  if (!chapter) return;
  var toggle = chapter.querySelector("[data-chapter-toggle]");
  if (toggle) toggleChapter(toggle, true);
}

function toggleChapter(toggle, expand) {
  var chapter = toggle.closest(".chapter");
  if (!chapter) return;
  var collapsed = expand === undefined ? !chapter.classList.contains("collapsed") : !expand;
  chapter.classList.toggle("collapsed", collapsed);
  toggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
}

function passageScrollContainers(target) {
  var containers = [];
  for (var parent = target.parentElement; parent; parent = parent.parentElement) {
    var style = getComputedStyle(parent);
    if (/(auto|scroll|hidden)/.test(style.overflowY + style.overflowX) &&
        (parent.scrollHeight > parent.clientHeight || parent.scrollWidth > parent.clientWidth)) containers.push(parent);
  }
  return containers;
}

var passageArrival = null;

function cancelPassageArrival(stopScroll) {
  var arrival = passageArrival;
  if (!arrival) return;
  passageArrival = null;
  if (arrival.timed) clearTimeout(arrival.frame);
  else cancelAnimationFrame(arrival.frame);
  clearTimeout(arrival.timer);
  arrival.target.classList.remove("flash");
  if (arrival.prose && window.LixityMotion) window.LixityMotion.passage(null);
  if (!stopScroll || !arrival.smooth || !arrival.frame) return;
  // Stop browser-owned smooth scrolling at the current position. Incoming
  // wheel/touch/key defaults can then move the same viewport naturally.
  arrival.containers.forEach(function(container) {
    if (container.isConnected && container !== document.scrollingElement) {
      container.scrollTo({top: container.scrollTop, left: container.scrollLeft, behavior: "instant"});
    }
  });
  window.scrollTo({top: window.scrollY, left: window.scrollX, behavior: "instant"});
}

function interruptPassageArrival() {
  if (passageArrival && passageArrival.frame) cancelPassageArrival(true);
}

window.addEventListener("wheel", interruptPassageArrival, {capture: true, passive: true});
window.addEventListener("touchmove", interruptPassageArrival, {capture: true, passive: true});
document.addEventListener("keydown", function(event) {
  if (event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey) return;
  if (!["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(event.key)) return;
  if (event.target.closest?.("input, textarea, select, [contenteditable], [role=listbox], [role=tablist]")) return;
  if (event.key === " " && event.target.closest?.("button, summary, [role=button]")) return;
  interruptPassageArrival();
});
document.addEventListener("lixity:viewchange", function() {
  var pane = passageArrival && passageArrival.target.closest(".view-pane");
  if (pane && !pane.classList.contains("active")) cancelPassageArrival(true);
});
if (passageMotionPreference) passageMotionPreference.addEventListener("change", function(event) {
  if (event.matches && passageArrival && passageArrival.smooth) interruptPassageArrival();
});

function flashOnArrival(target, smooth, realign) {
  // A window scrollend can precede its nested scrollports. Observe the actual
  // destination and all scrolling ancestors, including layout changes.
  cancelPassageArrival(true);
  // Cancel the incidental view-return cue before a destination starts settling.
  if (window.LixityMotion) window.LixityMotion.passage(null);
  if (!target || !target.isConnected) return;
  target.classList.remove("flash");
  var containers = passageScrollContainers(target);
  // An instant manuscript jump may need several layout passes as skipped
  // chapters become measurable. Keep settling if WebKit defers repainting.
  var timed = !smooth && Boolean(realign && target.closest("#chapters"));
  var arrival = {target: target, frame: 0, timer: 0, prose: false, smooth: smooth, timed: timed, containers: containers};
  passageArrival = arrival;
  var previous = null;
  var started = performance.now(), stableSince = started;
  function schedule() {
    arrival.frame = timed ? setTimeout(function() { watch(performance.now()); }, 50) : requestAnimationFrame(watch);
  }
  function watch(now) {
    if (passageArrival !== arrival) return;
    if (!target.isConnected || !target.getClientRects().length) { passageArrival = null; return; }
    var rect = target.getBoundingClientRect();
    var position = [rect.top, rect.left, rect.width, rect.height, window.scrollX, window.scrollY];
    var top = 0, bottom = innerHeight, left = 0, right = innerWidth;
    containers.forEach(function(container) {
      position.push(container.scrollTop, container.scrollLeft);
      var bounds = container.getBoundingClientRect();
      top = Math.max(top, bounds.top + container.clientTop);
      bottom = Math.min(bottom, bounds.top + container.clientTop + container.clientHeight);
      left = Math.max(left, bounds.left + container.clientLeft);
      right = Math.min(right, bounds.left + container.clientLeft + container.clientWidth);
    });
    if (!previous || position.some(function(value, index) { return Math.abs(value - previous[index]) > .5; })) stableSince = now;
    previous = position;
    var visible = rect.bottom > top && rect.top < bottom && rect.right > left && rect.left < right;
    if (now - stableSince >= 100 && realign && now - started < 5000) {
      // Re-read the destination after each instant correction. Its position
      // can change again when the next set of preceding chapters lays out.
      var retry = realign;
      if (!timed) realign = null;
      if (retry(rect, visible)) {
        previous = null;
        stableSince = now;
        schedule();
        return;
      }
      realign = null;
    }
    if (visible && now - stableSince >= 100) {
      arrival.frame = 0;
      target.classList.add("flash");
      var motionTarget = target.matches("#chapters .ptext") ? target : target.closest("#chapters .ptext");
      arrival.prose = Boolean(motionTarget && document.body.classList.contains("manuscript-reading"));
      if (arrival.prose && window.LixityMotion) window.LixityMotion.passage(motionTarget);
      arrival.timer = setTimeout(function() {
        target.classList.remove("flash");
        if (passageArrival === arrival) passageArrival = null;
      }, 1600);
      return;
    }
    // Hidden or interrupted destinations must not announce a stale arrival.
    if (now - started >= 5000) { passageArrival = null; return; }
    schedule();
  }
  schedule();
}

function rememberPassageLocation(target) {
  // Replace an obsolete overview hash without scheduling another hash journey.
  try {
    history.replaceState(null, "", location.pathname + location.search + (target && target.id ? "#" + encodeURIComponent(target.id) : ""));
  } catch (_) { /* Navigation still works when history changes are restricted. */ }
}

function rememberReviewLink(link) {
  if (!link) return;
  window.LixityReadingThread?.rememberCue({
    label: "reading_back_" + link.closest("section.panel").id,
    valid: function() {
      var state = window.LixityWorkbench.state();
      return link.isConnected && state.view === "analysis" && state.surface === "document";
    },
    restore: function() {
      rememberPassageLocation(link.closest("section.panel"));
      scrollAndFlash(link, {behavior: "instant", block: "center"});
      link.focus({preventScroll: true});
    }
  });
}

function scrollAndFlash(target, options) {
  if (!target) return;
  options = options || {};
  cancelPassageArrival(true);
  if (window.LixityReader) window.LixityReader.leavePassage(target);
  var focused = document.activeElement;
  var leavingOverview = target.closest("#chapters") && window.LixityWorkbench &&
    window.LixityWorkbench.state().surface === "overview";
  var returnFocus = leavingOverview && focused &&
    focused.closest("#manuscript-analysis-panels, #analysis-review, #analysis-sections");
  var sceneDrill = focused && target.closest(".scene-detail") && focused.matches("#scenes a[data-jump]") &&
    focused.getAttribute("data-jump") === "#" + target.id;
  var view = target.closest(".view-pane");
  if (view && !view.classList.contains("active")) switchActiveView(view.dataset.viewPane);
  if (target.closest("#manuscript-analysis-panels, #analysis-review, #analysis-sections")) {
    if (window.LixityReader) window.LixityReader.openOverview();
    else if (window.LixityWorkbench) window.LixityWorkbench.dispatch({type:"surface", value:"overview"});
  }
  if (target.closest("#chapters") && window.LixityWorkbench &&
      (window.LixityWorkbench.state().surface !== "document" || options.analysisVisible !== undefined || options.contextTool !== undefined)) {
    window.LixityWorkbench.dispatch({
      type: "surface",
      value: "document",
      analysisVisible: options.analysisVisible,
      contextTool: options.contextTool
    });
  }
  rememberReviewLink(options.reviewLink);
  if (target.closest("#chapters") && typeof revealPassageScope === "function") revealPassageScope(target);
  if (window.LixityReader && window.LixityReader.cancelRestore) window.LixityReader.cancelRestore();
  if (window.LixityAnalysisNavigation) window.LixityAnalysisNavigation.reveal(target);
  revealStyleTarget(target);
  revealDisclosures(target);
  revealChapter(target);
  // Scene drills continue inside their disclosures; manuscript drills leave
  // their hidden overview source. Other callers retain their focus owner.
  if ((sceneDrill || (returnFocus && !focused.getClientRects().length)) &&
      (document.activeElement === focused || document.activeElement === document.body)) {
    if (target.tabIndex < 0) target.tabIndex = -1;
    target.focus({preventScroll: true});
  }
  setPassageScrollMargin(target);
  var behavior = options.behavior || "smooth", distant = false;
  if (target.closest(".live-workspace #chapters > .chapter")) {
    // Offscreen chapters use estimated heights. A long smooth scroll can keep
    // its original offset after those chapters lay out, overshooting the target.
    var bounds = target.getBoundingClientRect();
    distant = bounds.top > 2 * innerHeight || bounds.bottom < -innerHeight;
  }
  if (passageMotionPreference?.matches || (distant && behavior === "smooth")) behavior = "instant";
  var block = options.block || "start";
  // A tall passage cannot fit below sticky controls. "nearest" may align its
  // bottom and hide its beginning underneath them; preserve the reading start.
  if ((block === "nearest" || block === "center") && target.closest("#chapters") &&
      target.getBoundingClientRect().height > innerHeight - parseFloat(target.style.scrollMarginTop)) block = "start";
  if (window.LixityComponents && typeof window.LixityComponents.scrollIntoViewSafe === "function") {
    window.LixityComponents.scrollIntoViewSafe(target, { behavior: behavior, block: block });
  } else {
    target.scrollIntoView({ behavior: behavior, block: block, inline: "nearest" });
  }
  if (typeof scheduleOutlierNavigation === "function") scheduleOutlierNavigation();
  flashOnArrival(target, behavior === "smooth", target.closest("#chapters, .lt-inline") && function(rect, visible) {
    setPassageScrollMargin(target);
    var margin = parseFloat(target.style.scrollMarginTop);
    if (visible && rect.top >= margin - 1 &&
        (block !== "center" || rect.bottom <= innerHeight || rect.height > innerHeight - margin)) return false;
    var before = window.scrollY;
    target.scrollIntoView({behavior: "instant", block: block, inline: "nearest"});
    return Math.abs(window.scrollY - before) > .5 || Math.abs(target.getBoundingClientRect().top - rect.top) > .5;
  });
}

var PASSAGE_SCROLL_GAP = 12;

function readingViewportTop() {
  var bottom = 0;
  document.querySelectorAll("#workbench-thread, #manuscript-reader-controls, #view-pane-analysis .toolbar").forEach(function(bar) {
    if (!bar.getClientRects().length || getComputedStyle(bar).position !== "sticky") return;
    var bounds = bar.getBoundingClientRect();
    if (bounds.top < innerHeight) bottom = Math.max(bottom, bounds.bottom);
  });
  return bottom;
}

function setPassageScrollMargin(target) {
  var bars = document.querySelectorAll("#workbench-thread, #manuscript-reader-controls, .toolbar, .research-pane-navigation, .research-dossier-location, .publication-header, .publication-reader-header");
  var height = 0, rect = target.getBoundingClientRect();
  var container = passageScrollContainers(target)[0];
  bars.forEach(function(bar) {
    if (!bar.getClientRects().length || target.contains(bar) || passageScrollContainers(bar)[0] !== container) return;
    var style = getComputedStyle(bar), bounds = bar.getBoundingClientRect();
    if (style.position === "sticky" && bounds.right > rect.left && bounds.left < rect.right) {
      var topVal = parseFloat(style.top);
      var barTop = Number.isFinite(topVal) ? topVal : Math.max(0, bounds.top);
      height = Math.max(height, barTop + bounds.height, bounds.top <= barTop + 1 ? bounds.bottom : 0);
    }
  });
  target.style.scrollMarginTop = (height + PASSAGE_SCROLL_GAP) + "px";
}

var paragraphContentNode = document.getElementById("paragraph-content");
var paragraphContent = paragraphContentNode ? JSON.parse(paragraphContentNode.textContent) : {};
if (paragraphContentNode) paragraphContentNode.remove();
var paragraphEvidenceRequests = new Map();
async function loadParagraphEvidence(id) {
  var entry = paragraphContent[id], batch = entry?.[4]?.batch, view = document.body.dataset.paragraphEvidenceView;
  if (!view || typeof batch !== "string" || entry[3]) return entry?.[3];
  if (!paragraphEvidenceRequests.has(batch)) {
    var query = new URLSearchParams({view:view, batch:batch});
    var request = LixityComponents.jsonApi(window.LixitySite.endpoint("paragraph-evidence", query))
      .then(function(data) {
        if (!data.ok || data.schema_version !== "lixity-paragraph-evidence-batch/1" ||
            document.body.dataset.paragraphEvidenceView !== view ||
            !data.paragraphs || typeof data.paragraphs !== "object") return;
        Object.entries(data.paragraphs).forEach(function(pair) {
          var target = paragraphContent[pair[0]];
          if (target?.[4]?.batch === batch) target[3] = pair[1];
        });
      }).finally(function() {paragraphEvidenceRequests.delete(batch);});
    paragraphEvidenceRequests.set(batch, request);
  }
  await paragraphEvidenceRequests.get(batch);
  return entry[3];
}
function paragraphEvidenceCount(id, key) {
  var entry = paragraphContent[id];
  if (entry?.[4]) return entry[4].counts[key] || 0;
  var spans = entry?.[3]?.layers?.[key]?.spans;
  return Array.isArray(spans) ? spans.length : 0;
}
document.querySelectorAll("#chapters .ptext > noscript").forEach(function(fallback) {
  fallback.remove();
});
var paragraphChips = Object.create(null);
document.querySelectorAll(".chip[data-target]").forEach(function(chip) {
  paragraphChips[chip.dataset.target] = chip;
});
document.body.classList.add("has-js-paragraphs");

// Search and explicit claim links share one renderer over the original text.
// Interval boundaries are UTF-16 DOM offsets; persisted anchors use codepoints.
// Search/research DOM marks coexist with separate native metric Highlight ranges.
var manuscriptParagraphMarks = Object.create(null);
var manuscriptMotifMarks = Object.create(null);
function renderParagraphText(paragraph, query) {
  var panel = paragraph.closest(".ptext"), content = panel && paragraphContent[panel.id];
  if (!content) return;
  var marks = manuscriptParagraphMarks[panel.id];
  var motifMarks = manuscriptMotifMarks[panel.id];
  if (!query && (!marks || !marks.length) && (!motifMarks || !motifMarks.length)) {
    paragraph.dataset.searchQuery = "";
    if (!paragraph.querySelector("mark") && paragraph.textContent === content[0]) return;
  }
  var selection = window.getSelection(), selected = null;
  if (selection && selection.rangeCount === 1 &&
      (paragraph.contains(selection.anchorNode) || paragraph.contains(selection.focusNode))) {
    function rememberPoint(node, offset) {
      if (!paragraph.contains(node)) return {node: node, offset: offset};
      var prefix = document.createRange();
      prefix.selectNodeContents(paragraph); prefix.setEnd(node, offset);
      return {offset: prefix.toString().length};
    }
    // DOM offsets are UTF-16 positions, including astral characters and text
    // split across search/claim marks. Keep anchor/focus direction as well.
    selected = {anchor: rememberPoint(selection.anchorNode, selection.anchorOffset),
      focus: rememberPoint(selection.focusNode, selection.focusOffset)};
  }
  var text = content[0], spans = [];
  paragraph.dataset.searchQuery = query || "";
  if (query) {
    // Case folding can expand characters such as İ. Match the original text
    // so every interval keeps its DOM offset; the query remains literal data.
    var pattern = window.LixityComponents.literalWhitespaceRegex(query, "gi"), match;
    while (pattern && (match = pattern.exec(text)) !== null) {
      spans.push({start: match.index, end: match.index + match[0].length, search: true});
    }
  }
  (marks || []).forEach(function(mark) { spans.push(mark); });
  (motifMarks || []).forEach(function(mark) { spans.push(mark); });
  var boundaries = Array.from(new Set([0, text.length].concat(spans.flatMap(function(span) {
    return [span.start, span.end];
  })))).sort(function(a, b) { return a - b; });
  var fragment = document.createDocumentFragment();
  for (var i = 0; i < boundaries.length - 1; i++) {
    var start = boundaries[i], end = boundaries[i + 1];
    var active = spans.filter(function(span) { return span.start <= start && span.end >= end; });
    if (!active.length) { fragment.appendChild(document.createTextNode(text.slice(start, end))); continue; }
    var mark = document.createElement("mark");
    var classes = [];
    if (active.some(function(span) {return span.search;})) classes.push("text-hit");
    if (active.some(function(span) {return !span.search && !span.motif;})) classes.push("manuscript-claim-hit");
    if (active.some(function(span) {return span.motif;})) {
      classes.push("motif-hit");
      if (active.some(function(span) {return span.motif && span.current;})) classes.push("motif-hit-current");
    }
    mark.className = classes.join(" ");
    mark.textContent = text.slice(start, end);
    fragment.appendChild(mark);
  }
  paragraph.replaceChildren(fragment);
  if (selected) {
    function restorePoint(point) {
      if (point.node) return point;
      var walker = document.createTreeWalker(paragraph, NodeFilter.SHOW_TEXT), remaining = point.offset;
      while (walker.nextNode()) {
        if (remaining <= walker.currentNode.length) return {node: walker.currentNode, offset: remaining};
        remaining -= walker.currentNode.length;
      }
      return {node: paragraph, offset: paragraph.childNodes.length};
    }
    var anchor = restorePoint(selected.anchor), focus = restorePoint(selected.focus);
    if (selection.setBaseAndExtent) selection.setBaseAndExtent(anchor.node, anchor.offset, focus.node, focus.offset);
    else { selection.collapse(anchor.node, anchor.offset); selection.extend(focus.node, focus.offset); }
  }
}

function renderParagraph(panel, textOnly) {
  var inner = panel.querySelector(".ptext-inner");
  if (inner && inner.querySelector(textOnly ? "p" : ".paragraph-values")) return;
  var content = paragraphContent[panel.id];
  if (!content) return;
  if (!inner) {
    inner = document.createElement("div");
    inner.className = "ptext-inner";
    panel.appendChild(inner);
  }
  if (!inner.querySelector("p")) {
    var text = document.createElement("p");
    text.textContent = content[0];
    text.dataset.searchQuery = "";
    inner.appendChild(text);
    if ((manuscriptParagraphMarks[panel.id] || []).length || (manuscriptMotifMarks[panel.id] || []).length) {
      renderParagraphText(text, "");
    }
  }
  if (textOnly) return;
  var values = document.createElement("details");
  values.className = "paragraph-values";
  var summary = document.createElement("summary");
  summary.textContent = uiLabel("paragraph_values");
  values.appendChild(summary);
  ["anchor", "stats"].forEach(function(name, index) {
    var field = document.createElement("div");
    field.className = name;
    field.textContent = content[index + 1];
    values.appendChild(field);
  });
  inner.appendChild(values);
  if (panel.dataset.markers === "1") {
    var row = document.createElement("div");
    row.className = "row marker-row";
    ["pruefen", "sachcheck", "todo", "achtung"].forEach(function(kind) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "ctl";
      button.dataset.markerKind = kind;
      button.dataset.line = panel.dataset.start;
      button.textContent = "+ " + uiLabel("marker_" + kind);
      row.appendChild(button);
    });
    var slot = document.createElement("span");
    slot.className = "marker-note-slot";
    slot.dataset.placeholder = uiLabel("marker_note");
    row.appendChild(slot);
    inner.appendChild(row);
  }
  document.dispatchEvent(new CustomEvent("lixity:paragraph-rendered", {detail: panel}));
}

function panelNeedsScroll(panel) {
  var rect = panel.getBoundingClientRect();
  return rect.top >= innerHeight - 24 || rect.bottom <= 0;
}

function toggleParagraph(chip, forceOpen, instant) {
  var panel = document.getElementById(chip.dataset.target);
  if (!panel) return;
  var fromClick = forceOpen === undefined;
  var open = forceOpen === undefined ? !panel.classList.contains("open") : forceOpen;
  if (open) revealChapter(panel);
  // A collapsed panel measures zero height. Scrolling to that stale geometry
  // lands the expanded block past the viewport ("clicks do not get through",
  // imprecise anchors). Expand synchronously whenever a scroll follows.
  var instantExpand = Boolean(open && (instant || (fromClick && panelNeedsScroll(panel))));
  if (instantExpand) panel.classList.add("no-anim");
  panel.classList.toggle("open", open);
  chip.classList.toggle("active", open);
  chip.setAttribute("aria-expanded", open ? "true" : "false");
  if (open) {
    renderParagraph(panel);
    panel.style.borderLeftColor = chip.style.getPropertyValue("--layer-color") || "";
    if (instantExpand) void panel.offsetHeight;
    if (fromClick) {
      scrollAndFlash(panel, {block: "nearest"});
    }
    if (instantExpand) requestAnimationFrame(function () {
      requestAnimationFrame(function () { panel.classList.remove("no-anim"); });
    });
  } else if (!panel.querySelector(".marker-note") && !document.body.classList.contains("manuscript-reading")) {
    var inner = panel.querySelector(".ptext-inner");
    if (inner) inner.remove();
  }
}

function selectLinkedTab(selectedTab) {
  var tablist = selectedTab.closest('[role="tablist"]');
  var tabs = tablist.querySelectorAll('[role="tab"][aria-controls]');
  tabs.forEach(function(tab) {
    var selected = tab === selectedTab;
    tab.setAttribute("aria-selected", String(selected));
    var panel = document.getElementById(tab.getAttribute("aria-controls"));
    if (panel) {
      panel.hidden = !selected;
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
    }
  });
}

function selectStyleTab(tab) {
  selectLinkedTab(tab);
  window.dispatchEvent(new Event("resize"));
}

function availableTabs(tabs) {
  return tabs.filter(function(tab) { return !tab.disabled && !tab.hidden && tab.getAttribute("aria-disabled") !== "true"; });
}

function syncTabStops(container, selector, preferred) {
  var tabs = Array.from(container.querySelectorAll(selector));
  var enabled = availableTabs(tabs);
  var active = enabled.includes(preferred) ? preferred :
    enabled.find(function(tab) { return tab.getAttribute("aria-selected") === "true"; }) || enabled[0];
  tabs.forEach(function(tab) { tab.tabIndex = tab === active ? 0 : -1; });
}

function initKeyboardTabs(container, selector, manual) {
  if (!container || container.dataset.keyboardTabs === "true") return;
  container.dataset.keyboardTabs = "true";
  syncTabStops(container, selector);
  new MutationObserver(function() { syncTabStops(container, selector); }).observe(container,
    {subtree: true, attributes: true, attributeFilter: ["aria-selected", "aria-disabled", "disabled", "hidden"]});
  container.addEventListener("click", function() {
    queueMicrotask(function() { syncTabStops(container, selector); });
  });
  if (manual) container.addEventListener("focusout", function(event) {
    var next = event.relatedTarget;
    if (!(next instanceof Element) || !container.contains(next) || !next.matches(selector)) {
      syncTabStops(container, selector);
    }
  });
  container.addEventListener("keydown", function(event) {
    if (event.defaultPrevented) return;
    var tabs = availableTabs(Array.from(container.querySelectorAll(selector)));
    var index = tabs.indexOf(event.target);
    if (index < 0) return;
    var vertical = container.getAttribute("aria-orientation") === "vertical";
    if (event.key === (vertical ? "ArrowDown" : "ArrowRight")) index = (index + 1) % tabs.length;
    else if (event.key === (vertical ? "ArrowUp" : "ArrowLeft")) index = (index + tabs.length - 1) % tabs.length;
    else if (event.key === "Home") index = 0;
    else if (event.key === "End") index = tabs.length - 1;
    else return;
    event.preventDefault();
    var next = tabs[index];
    if (manual) {
      syncTabStops(container, selector, next);
      next.focus();
      return;
    }
    var focused = document.activeElement;
    next.click();
    // A view may block activation to protect a pending edit or move focus to a newly opened surface.
    if (next.getAttribute("aria-selected") === "true" && document.activeElement === focused) next.focus();
  });
}

function revealStyleTarget(target) {
  if (window.LixityAnalysisScope) window.LixityAnalysisScope.reveal(target);
  var panel = target.closest("#style-panels > .panel");
  var tab = panel && document.getElementById("style-tab-" + panel.id);
  if (tab) selectStyleTab(tab);
}

(function() {
  var list = document.getElementById("style-tabs");
  if (!list) return;
  var firstTab = list.querySelector("[data-style-view]");
  list.hidden = false;
  if (firstTab) selectStyleTab(firstTab);
  list.addEventListener("click", function(event) {
    var tab = event.target.closest("[data-style-view]");
    if (tab) selectStyleTab(tab);
  });
  initKeyboardTabs(list, "[data-style-view]", false);
})();

// --- Universal Accessible Table Sorting -------------------------------
function sortTableByColumn(th) {
  var table = th.closest("table");
  if (!table) return;
  var tbody = table.querySelector("tbody");
  if (!tbody) return;
  var row = th.parentElement;
  if (!row) return;
  var colIndex = Array.prototype.indexOf.call(row.children, th);
  if (colIndex < 0) return;

  var currentSort = th.getAttribute("aria-sort");
  var newDirection = currentSort === "ascending" ? "descending" : "ascending";

  row.querySelectorAll("th").forEach(function(header) {
    if (header === th) header.setAttribute("aria-sort", newDirection);
    else header.removeAttribute("aria-sort");
  });

  var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
  rows.sort(function(a, b) {
    var cellA = a.children[colIndex];
    var cellB = b.children[colIndex];
    var valA = cellA ? (cellA.dataset.sortValue || cellA.textContent).trim() : "";
    var valB = cellB ? (cellB.dataset.sortValue || cellB.textContent).trim() : "";

    var cleanA = valA.replace(/[^0-9.-]+/g, "");
    var cleanB = valB.replace(/[^0-9.-]+/g, "");
    var numA = parseFloat(cleanA);
    var numB = parseFloat(cleanB);
    var isNum = !isNaN(numA) && !isNaN(numB) && valA.match(/[0-9]/) && valB.match(/[0-9]/);

    var cmp = 0;
    if (isNum) {
      cmp = numA - numB;
    } else {
      var lang = document.documentElement.lang || "en";
      cmp = valA.localeCompare(valB, lang, { numeric: true, sensitivity: "base" });
    }
    return newDirection === "ascending" ? cmp : -cmp;
  });

  rows.forEach(function(r) { tbody.appendChild(r); });
  table.dispatchEvent(new CustomEvent("lixity:table-sorted", {
    bubbles: true,
    detail: { column: colIndex, direction: newDirection }
  }));
}

document.addEventListener("click", function(event) {
  var th = event.target.closest("th.sortable, th[data-sort], table[data-sortable] th:not(.no-sort)");
  if (!th) return;
  sortTableByColumn(th);
});

document.addEventListener("keydown", function(event) {
  if (event.key !== "Enter" && event.key !== " ") return;
  var th = event.target.closest("th.sortable, th[data-sort], table[data-sortable] th:not(.no-sort)");
  if (!th || document.activeElement !== th) return;
  event.preventDefault();
  sortTableByColumn(th);
});

