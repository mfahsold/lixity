// Route verified analysis and motif locations to the manuscript reader.
(function initCraftNavigationAndMotifs() {
  var chapters = document.getElementById("chapters");
  if (!chapters || typeof paragraphContent !== "object") return;
  var C = window.LixityComponents;
  var el = C.el.bind(C);
  var chapterForPanel = new Map();
  var panels = Array.from(chapters.querySelectorAll(".ptext[id]"));
  var panelIds = panels.map(function (node) {
    var chapter = node.closest(".chapter");
    if (chapter) chapterForPanel.set(node.id, chapter.id.slice(3));
    return node.id;
  });
  var L = function (key) { return typeof uiLabel === "function" ? uiLabel(key) : key; };

  var pacingPanel = document.getElementById("pacing");
  var sentenceGroupMatches = null;
  if (pacingPanel && pacingPanel.dataset.sentenceGroupMatches) {
    try { sentenceGroupMatches = JSON.parse(pacingPanel.dataset.sentenceGroupMatches); } catch (_) { sentenceGroupMatches = null; }
  }

  // --- Step 2: Rhythm sentences, sticky sentences & word-pattern jumps ----
  var craftBar = C.ensureJumpBar("craft-jump-bar", "craft-jump-bar", chapters);
  var readerResults = document.getElementById("reader-counted-results");
  var readerEmpty = document.getElementById("reader-counted-empty");
  var readerChapters = Array.from(chapters.querySelectorAll("[data-chapter-counted-results]"), function(button) {
    return {button:button, chapter:button.closest(".chapter").id.slice(3), status:button.parentElement};
  });
  var activeJump = null;
  var craftRequest = 0;

  function restoreJumpOrigin(origin) {
    if (!origin || !origin.isConnected) origin = document.getElementById("workbench-overview-open");
    if (!origin) return;
    scrollAndFlash(origin, {behavior:"auto", block:"center"});
    origin.focus({preventScroll:true});
  }

  function addEditionShortcut(bar, paragraphId) {
    if (!document.body.dataset.editionPosition || !window.LixityEditionReview) return;
    var button = bar.querySelector("[data-compare-edition]");
    if (!button) {
      button = el("button", {type:"button", className:"ctl ctl-sm", dataset:{compareEdition:""}},
        L("edition_review_compare_passage"));
      bar.appendChild(button);
    }
    button.onclick = function () {
      var paragraph = document.getElementById(paragraphId);
      if (paragraph && chapters.contains(paragraph)) {
        window.LixityReader?.inspectPassage(paragraph, null, button, {keepVisible:true, editionReview:true});
      }
    };
  }

  function clearCraftJump(restore) {
    var previous = activeJump;
    craftRequest++;
    activeJump = null;
    renderCraftBar();
    if (previous?.reader) {
      window.LixityAnalysisEvidence?.closeGuided();
      if (restore) {
        window.LixityReader?.restore(previous.anchor);
        var control = previous.origin.getClientRects().length ? previous.origin : readerResults;
        control?.focus({preventScroll:true});
      }
    } else if (restore) restoreJumpOrigin(previous?.origin);
  }

  function renderCraftBar() {
    C.renderJumpBar(craftBar, activeJump && activeJump.items.length ? {
      visible: true,
      labelClass: "craft-jump-label",
      label: activeJump.label + " · " + (activeJump.index + 1) + " / " + activeJump.items.length +
        (activeJump.unavailable ? " · " + L("evidence_unavailable") : ""),
      previousDisabled: activeJump.items.length === 1,
      nextDisabled: activeJump.items.length === 1,
      onPrev: function () { stepCraftJump(-1); },
      onNext: function () { stepCraftJump(1); },
      onClose: function () { clearCraftJump(true); }
    } : null);
    if (activeJump?.items.length) addEditionShortcut(craftBar, activeJump.items[activeJump.index].paragraphId);
  }

  async function openCraftItem(item, preserveFocus) {
    var panel = document.getElementById(item.paragraphId);
    if (!panel) return;
    var serial = ++craftRequest;
    var jump = activeJump;
    if (window.LixityAnalysisEvidence && typeof window.LixityAnalysisEvidence.inspectSpan === "function") {
      var opened = await window.LixityAnalysisEvidence.inspectSpan(
        panel, item.layerKey, item.spanIndex, {
          preserveFocus:preserveFocus,
          guided:jump?.reader ? {
            count:jump.items.length,
            index:jump.index,
            step:stepCraftJump,
            origin:jump.origin
          } : null
        }
      );
      if (opened) return;
    }
    if (serial !== craftRequest) return;
    if (activeJump) {
      activeJump.unavailable = true;
      renderCraftBar();
    }
    var chip = paragraphChips[panel.id];
    if (chip) toggleParagraph(chip, true, true);
    scrollAndFlash(panel, { analysisVisible: true });
  }

  function stepCraftJump(dir) {
    if (!activeJump || activeJump.items.length < 2) return;
    activeJump.index = (activeJump.index + dir + activeJump.items.length) % activeJump.items.length;
    activeJump.unavailable = false;
    renderCraftBar();
    openCraftItem(activeJump.items[activeJump.index], true);
  }

  function evidenceChapter(control) {
    var section = control.closest("#pacing, #showing");
    var select = section && section.querySelector("[data-evidence-chapter]");
    return select ? select.value : "";
  }
  function inChapter(panelId, chapter) {
    return !chapter || chapterForPanel.get(panelId) === chapter;
  }

  function collectSentenceMatches(minWords, maxWords, chapter) {
    var items = [];
    panelIds.forEach(function (pid) {
      if (!inChapter(pid, chapter)) return;
      var content = paragraphContent[pid], ev = content && content[3];
      var asl = ev && ev.layers && ev.layers.asl;
      if (!asl || !Array.isArray(asl.spans)) return;
      asl.spans.forEach(function (span, idx) {
        if (!Number.isSafeInteger(span.words)) return;
        if (span.words < minWords) return;
        if (maxWords !== null && span.words > maxWords) return;
        items.push({ paragraphId: pid, layerKey: "asl", spanIndex: idx });
      });
    });
    return items;
  }

  // Both panels use the book's precomputed locations even before reader evidence loads.
  function rhythmLocations(target) {
    if (!sentenceGroupMatches) return null;
    var bucket = target.closest("#pacing-rhythm-buckets") ? sentenceGroupMatches.rhythm : sentenceGroupMatches.distribution;
    var list = bucket && bucket[target.dataset.rhythmGroup];
    return Array.isArray(list) ? list : null;
  }

  function resolveRhythmMatches(target) {
    var chapter = evidenceChapter(target);
    var list = rhythmLocations(target);
    if (list) {
      return list.filter(function (m) { return inChapter(m.paragraph_id, chapter); }).map(function (m) {
        return { paragraphId: m.paragraph_id, layerKey: "asl", spanIndex: m.span_index };
      });
    }
    var minW = Number(target.dataset.rhythmMinWords);
    var maxW = target.dataset.rhythmMaxWords ? Number(target.dataset.rhythmMaxWords) : null;
    if (!Number.isFinite(minW)) return [];
    return collectSentenceMatches(minW, maxW, chapter);
  }

  var layerPassageIndex = new Map();
  function layerPassages(key) {
    if (!layerPassageIndex.has(key)) {
      var measured = [];
      panels.forEach(function(panel) {
        var count = paragraphEvidenceCount(panel.id, key);
        if (count) {
          measured.push({panel:panel, chapter:chapterForPanel.get(panel.id), count:count});
        }
      });
      layerPassageIndex.set(key, measured);
    }
    return layerPassageIndex.get(key);
  }

  function layerMatches(groups, key) {
    var items = [];
    groups.forEach(function(group) {
      for (var idx = 0; idx < group.count; idx++) {
        items.push({paragraphId:group.panel.id, layerKey:key, spanIndex:idx});
      }
    });
    return items;
  }

  function collectLayerMatches(key, chapter) {
    return layerMatches(layerPassages(key).filter(function(group) {return !chapter || group.chapter === chapter;}), key);
  }

  var readerGroups = [], readerLayer = "";
  function updateReaderResults() {
    if (!readerResults) return;
    var select = document.getElementById("style-layer");
    var key = select?.value && select.selectedOptions[0]?.dataset.available !== "0" ? select.value : "";
    var state = window.LixityWorkbench?.state();
    var active = Boolean(key && state?.view === "analysis" && state.surface === "document" && state.analysisVisible && !state.focus);
    var matches = active ? layerPassages(key) : [];
    var groups = matches.filter(function(group) {return !passageBlocker(group.panel);});
    if (activeJump?.reader && (!active || key !== readerLayer || groups.length !== readerGroups.length ||
        groups.some(function(group, index) {return group !== readerGroups[index];}))) clearCraftJump(false);
    readerGroups = groups;
    readerLayer = key;
    var total = 0, byChapter = new Map();
    groups.forEach(function(group) {
      total += group.count;
      byChapter.set(group.chapter, (byChapter.get(group.chapter) || 0) + group.count);
    });
    readerResults.hidden = !active || !total;
    readerResults.disabled = !total;
    readerResults.textContent = uiFormat("reader_evidence_results", {total:total});
    if (readerEmpty) {
      readerEmpty.hidden = !active || Boolean(total);
      var emptyMessage = readerEmpty.hidden ? "" :
        L(matches.length ? "reader_evidence_results_filtered" : "reader_evidence_results_empty");
      if (readerEmpty.textContent !== emptyMessage) readerEmpty.textContent = emptyMessage;
    }
    readerChapters.forEach(function(item) {
      var count = byChapter.get(item.chapter) || 0;
      item.button.hidden = item.status.hidden || !count;
      if (count) item.button.textContent = uiFormat("reader_chapter_evidence_results", {total:count});
    });
    document.dispatchEvent(new CustomEvent("lixity:counted-results-change"));
  }

  function openReaderResults(origin, anchor, chapter) {
    var groups = readerGroups.filter(function(group) {return !chapter || group.chapter === chapter;});
    if (!groups.length) return;
    if (activeMotif) clearMotifSelection();
    window.LixityReader?.cancelRestore();
    var items = layerMatches(groups, readerLayer), panel = anchor?.panel;
    var first = panel ? groups.find(function(group) {
      return panel === group.panel || Boolean(panel.compareDocumentPosition(group.panel) & Node.DOCUMENT_POSITION_FOLLOWING);
    }) : null;
    var index = first ? items.findIndex(function(item) {return item.paragraphId === first.panel.id;}) : 0;
    var select = document.getElementById("style-layer");
    activeJump = {label:select.selectedOptions[0].textContent, items:items, index:index,
      origin:origin, anchor:anchor, reader:true};
    renderCraftBar();
    openCraftItem(items[index]);
  }

  if (readerResults) {
    readerResults.addEventListener("click", function() {openReaderResults(readerResults, window.LixityReader?.capture());});
    readerChapters.forEach(function(item) {
      item.button.addEventListener("click", function() {openReaderResults(item.button, window.LixityReader?.capture(), item.chapter);});
    });
    document.addEventListener("lixity:passage-scope-change", updateReaderResults);
    window.LixityCountedResults = {
      available:function() {return Boolean(readerGroups.length);},
      open:openReaderResults
    };
    updateReaderResults();
  }

  function jumpToRhythmGroup(elTarget) {
    var items = resolveRhythmMatches(elTarget);
    if (!items.length) return;
    if (activeMotif) clearMotifSelection();
    activeJump = { label: elTarget.dataset.rhythmLabel || L("sentence_dist"), items: items, index: 0, origin: elTarget };
    renderCraftBar();
    openCraftItem(items[0]);
  }
  window.LixityJumpToRhythmGroup = jumpToRhythmGroup;

  function refreshEvidenceActions(root) {
    root.querySelectorAll(".rhythm-jump-btn, #pacing-rhythm-buckets [data-rhythm-group]").forEach(function (control) {
      var chapter = evidenceChapter(control);
      var list = rhythmLocations(control);
      var available = list ? list.some(function (item) {return inChapter(item.paragraph_id, chapter);}) :
        resolveRhythmMatches(control).length > 0;
      if (control.matches("button")) { control.hidden = !available; return; }
      // The book-wide share remains visible when this chapter has no example.
      control.classList.toggle("kpi-link", available);
      if (available) {
        control.setAttribute("role", "button");
        control.tabIndex = 0;
      } else {
        control.removeAttribute("role");
        control.removeAttribute("tabindex");
      }
    });
    root.querySelectorAll("[data-pattern-jump]").forEach(function (btn) {
      var chapter = evidenceChapter(btn);
      btn.disabled = !layerPassages(btn.dataset.layer).some(function(group) {return !chapter || group.chapter === chapter;});
    });
  }
  refreshEvidenceActions(document);
  document.querySelectorAll(".chapter-evidence-actions").forEach(function (strip) {
    var picker = strip.querySelector("[data-evidence-chapter]");
    if (!picker) return;
    var examples = "[data-pattern-jump]:enabled, .rhythm-jump-btn:not([hidden])";
    var empty = el("p", {className:"ctl-note", attrs:{role:"status"}}, L("reader_evidence_results_filtered"));
    strip.appendChild(empty);
    function updateStrip() {
      var available = Boolean(strip.querySelector(examples));
      strip.hidden = !available && !picker.value;
      empty.hidden = available || strip.hidden;
    }
    updateStrip();
    picker.addEventListener("change", function () {
      refreshEvidenceActions(strip.closest(".panel"));
      updateStrip();
    });
  });

  document.addEventListener("click", function (event) {
    var rhythmBtn = event.target.closest(".rhythm-jump-btn[data-rhythm-min-words]");
    if (rhythmBtn) { jumpToRhythmGroup(rhythmBtn); return; }
    var stickyBtn = event.target.closest("[data-sticky-jump]");
    if (stickyBtn) {
      var targetId = stickyBtn.dataset.target;
      var sIdx = Number(stickyBtn.dataset.spanIndex || 0);
      var allSticky = collectLayerMatches("sticky");
      var found = allSticky.findIndex(function (item) {
        return item.paragraphId === targetId && item.spanIndex === sIdx;
      });
      if (found >= 0) {
        if (activeMotif) clearMotifSelection();
        activeJump = { label: L("pac_sticky_items"), items: allSticky, index: found, origin: stickyBtn };
        renderCraftBar();
      }
      openCraftItem({ paragraphId: targetId, layerKey: "sticky", spanIndex: sIdx });
      return;
    }
    var patternBtn = event.target.closest("[data-pattern-jump]");
    if (patternBtn) {
      var key = patternBtn.dataset.layer;
      var items = collectLayerMatches(key, evidenceChapter(patternBtn));
      if (!items.length) return;
      if (activeMotif) clearMotifSelection();
      activeJump = { label: patternBtn.textContent.trim(), items: items, index: 0, origin: patternBtn };
      renderCraftBar();
      openCraftItem(items[0]);
    }
  });

  // --- Step 3: Recurring word sequences & custom search patterns ----------
  function setupWordList(list, settings) {
    if (!settings || !settings.dataset.wordExclusions) return;
    var editor = el("div", "motif-word-settings");
    var summary = list.querySelector("summary");
    summary.after(editor);
    var token = settings.dataset.projectToken;
    var language = settings.dataset.wordLanguage;
    var tables = JSON.parse(settings.dataset.wordExclusions);
    var hidden = tables[language] || [];
    var status = el("p", {className:"ctl-status", attrs:{role:"status"}});
    var busy = false;

    async function save(button, words) {
      if (busy) return;
      button.after(status);
      if (token !== settings.dataset.projectToken) {
        C.setStatus(status, L("settings_stale_context"), false);
        return;
      }
      busy = true;
      C.setStatus(status, L("settings_applying"), "loading");
      var result = await runAction("settings", {
        project_token:token, frequent_word_exclusions:{...tables, [language]:words}
      }, button, function () { return false; });
      if (!result.ok || token !== settings.dataset.projectToken) {
        busy = false;
        C.setStatus(status, result.ok ? L("settings_stale_context") :
          document.getElementById("settings-save-status").textContent, false);
        return;
      }
      history.replaceState(history.state, "", "#" + list.id);
      location.reload();
    }

    var option = settings.querySelector('#set-language option[value="' + language + '"]');
    editor.append(el("p", "ctl-note", (option ? option.textContent : language) + " · " + L("mot_word_scope")));
    hidden.forEach(function (word) {
      var restore = el("button", {type:"button", className:"ctl ctl-sm", text:L("mot_word_restore") + " · " + word});
      restore.onclick = function () { save(restore, hidden.filter(item => item !== word)); };
      editor.append(restore);
    });
    list.querySelectorAll("[data-motif-group]").forEach(function (group) {
      var hide = el("button", {type:"button", className:"ctl ctl-sm", text:L("mot_word_hide")});
      hide.onclick = function () { save(hide, hidden.concat(group.dataset.motifLabel)); };
      (group.querySelector(".motif-occurrence-actions") || group).append(hide);
    });
    if (location.hash === "#" + list.id) {
      list.open = true;
      window.addEventListener("pageshow", function () {
        requestAnimationFrame(function () {
          scrollAndFlash(summary, {behavior:"instant"});
          summary.focus({preventScroll:true});
        });
      }, {once:true});
    }
  }
  var wordList = document.getElementById("frequent-words");
  if (wordList) setupWordList(wordList, document.getElementById("settings-form"));

  var motifBar = C.ensureJumpBar("motif-selection-bar", "motif-selection-bar", chapters);
  var activeMotif = null;

  function renderMotifBar() {
    if (!activeMotif || !activeMotif.occurrences.length) {
      C.renderJumpBar(motifBar, null);
      return;
    }
    var pos = (activeMotif.index + 1) + " / " + activeMotif.occurrences.length;
    C.renderJumpBar(motifBar, {
      visible: true,
      labelClass: "motif-selection-label",
      label: (activeMotif.group === null ? "" : L("mot_selected_prefix") + " ") + activeMotif.label + " · " + pos,
      previousDisabled: activeMotif.occurrences.length === 1,
      nextDisabled: activeMotif.occurrences.length === 1,
      closeLabel: activeMotif.group === null ? L("quote_close") : L("mot_clear_selection"),
      onPrev: function () { stepMotifOccurrence(-1); },
      onNext: function () { stepMotifOccurrence(1); },
      onClose: function () { clearMotifSelection(true); }
    });
    addEditionShortcut(motifBar, activeMotif.occurrences[activeMotif.index].paragraph_id);
    var status = motifBar.querySelector("[role='status']");
    status.id = "motif-selection-status";
    motifBar.querySelectorAll("button").forEach(function (control) {
      control.setAttribute("aria-describedby", status.id);
    });
  }

  function refreshParagraphMotifMarks() {
    var changed = new Set(Object.keys(manuscriptMotifMarks));
    changed.forEach(function (pid) {
      var chip = paragraphChips[pid];
      if (chip) chip.classList.remove("motif-hit");
    });
    Object.keys(manuscriptMotifMarks).forEach(function (k) { delete manuscriptMotifMarks[k]; });
    if (activeMotif && activeMotif.occurrences.length) {
      activeMotif.occurrences.forEach(function (occ, idx) {
        var pid = occ.paragraph_id;
        changed.add(pid);
        if (!manuscriptMotifMarks[pid]) manuscriptMotifMarks[pid] = [];
        manuscriptMotifMarks[pid].push({
          start: occ.startU16,
          end: occ.endU16,
          motif: true,
          current: idx === activeMotif.index,
        });
        var chip = paragraphChips[pid];
        if (chip) chip.classList.add("motif-hit");
      });
    }
    changed.forEach(function (pid) {
      var panel = document.getElementById(pid);
      var p = panel && panel.querySelector(".ptext-inner > p");
      if (p) renderParagraphText(p, p.dataset.searchQuery || "");
    });
  }

  function clearMotifSelection(restore) {
    var origin = activeMotif && activeMotif.origin;
    activeMotif = null;
    refreshParagraphMotifMarks();
    renderMotifBar();
    document.querySelectorAll("[data-motif-select]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", "false");
    });
    if (restore) restoreJumpOrigin(origin);
  }

  function jumpToMotifOccurrence(index) {
    if (!activeMotif || !activeMotif.occurrences.length) return;
    activeMotif.index = ((index % activeMotif.occurrences.length) + activeMotif.occurrences.length) % activeMotif.occurrences.length;
    var occ = activeMotif.occurrences[activeMotif.index];
    var panel = document.getElementById(occ.paragraph_id);
    if (!panel) return;
    if (wordList && location.hash === "#" + wordList.id) {
      history.replaceState(history.state, "", location.pathname + location.search);
    }
    revealChapter(panel);
    var chip = paragraphChips[panel.id];
    if (chip) toggleParagraph(chip, true, true);
    refreshParagraphMotifMarks();
    renderMotifBar();
    var targetMark = panel.querySelector("mark.motif-hit-current") || panel.querySelector("mark.motif-hit") || panel;
    scrollAndFlash(targetMark, { block: "center", behavior: "instant" });
    window.LixityReader?.selectTrendPassage(panel);
  }

  function stepMotifOccurrence(dir) {
    if (!activeMotif || !activeMotif.occurrences.length) return;
    jumpToMotifOccurrence(activeMotif.index + dir);
  }

  function verifiedMotifOccurrences(occurrences) {
    var offsetCache = Object.create(null), verified = [];
    occurrences.forEach(function (occ, sourceIndex) {
      if (!occ || !Number.isSafeInteger(occ.start) || !Number.isSafeInteger(occ.end) ||
          !Number.isSafeInteger(occ.start_line) || typeof occ.quote !== "string") return;
      var pid = occ.paragraph_id, content = paragraphContent[pid], panel = document.getElementById(pid);
      if (!content || typeof content[0] !== "string" || !panel || !chapters.contains(panel) ||
          Number(panel.dataset.start) !== occ.start_line) return;
      var start = occ.start, end = occ.end;
      if (occ.offset_unit === "unicode_codepoint") {
        var offsets = offsetCache[pid] || (offsetCache[pid] = C.cpOffsets(content[0]));
        start = offsets[start]; end = offsets[end];
      } else if (occ.offset_unit !== "utf16") return;
      if (!Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 0 || start >= end ||
          end > content[0].length || content[0].slice(start, end) !== occ.quote) return;
      verified.push(Object.assign({}, occ, {startU16:start, endU16:end, sourceIndex:sourceIndex}));
    });
    return verified;
  }

  // Use the reader's verified Unicode ranges, return action and keyboard navigation.
  window.LixityReadRanges = function (label, ranges, selected, origin) {
    var occurrences = ranges.map(function ([index, start, end, quote]) {
      var paragraph_id = "p-" + index;
      var start_line = Number(document.getElementById(paragraph_id)?.dataset.start);
      return { paragraph_id, start_line, start, end, quote, offset_unit: "unicode_codepoint" };
    });
    var verified = verifiedMotifOccurrences(occurrences);
    var index = verified.findIndex(item => item.sourceIndex === selected);
    if (index < 0) return false;
    selectMotifSequence(null, label, verified, index, origin);
    return true;
  };
  window.LixityReadRanges.current = function (line) {
    if (activeMotif?.group !== null) return null;
    var occurrence = activeMotif.occurrences[activeMotif.index];
    if (occurrence.start_line !== line) return null;
    var panel = document.getElementById(occurrence.paragraph_id);
    if (!panel?.querySelector("mark.motif-hit-current")) return null;
    return {panel, selection: {quote: occurrence.quote, offset: occurrence.startU16}};
  };

  function selectMotifSequence(group, labelText, occurrences, jumpIndex, origin) {
    if (!occurrences.length) return;
    clearCraftJump();
    activeMotif = {
      group: group,
      label: labelText,
      occurrences: occurrences,
      index: jumpIndex,
      origin: origin,
    };
    document.querySelectorAll("[data-motif-select]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", String(btn.closest("[data-motif-group]").dataset.motifGroup === group));
    });
    jumpToMotifOccurrence(jumpIndex);
    // The match remains visible while Tab advances from Previous to Next.
    motifBar.querySelector("button").focus({preventScroll:true});
  }

  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-motif-select], [data-motif-jump]");
    var group = button && button.closest("[data-motif-group]");
    if (!group || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    var key = group.dataset.motifGroup, selecting = button.hasAttribute("data-motif-select");
    if (selecting && activeMotif && activeMotif.group === key) {
      clearMotifSelection();
      return;
    }
    var occurrences;
    try { occurrences = JSON.parse(group.dataset.motifOccurrences || "[]"); }
    catch (_) { occurrences = []; }
    if (!Array.isArray(occurrences)) occurrences = [];
    var verified = verifiedMotifOccurrences(occurrences);
    var index = selecting ? 0 : verified.findIndex(function (occurrence) {
      return occurrence.sourceIndex === Number(button.dataset.occurrenceIndex);
    });
    var status = group.querySelector("[data-motif-status]");
    if (status) C.setStatus(status, verified.length < occurrences.length ? L("mot_locations_stale") : "", "");
    if (index >= 0) selectMotifSequence(key, group.dataset.motifLabel || "", verified, index, button);
  });

  var customForm = document.getElementById("motif-custom-search");
  if (customForm && API) {
    var customInput = document.getElementById("motif-pattern-input");
    var customRegex = document.getElementById("motif-pattern-regex");
    var customSubmit = document.getElementById("motif-pattern-submit");
    var customClear = document.getElementById("motif-pattern-clear");
    var customStatus = document.getElementById("motif-pattern-status");
    var customResults = document.getElementById("motif-custom-results");
    var locationLimit = Number(customForm.dataset.locationLimit);
    var previewLimit = Number(customForm.dataset.previewLimit);
    var savedCustomPatterns = [];
    var searchSerial = 0;

    function renderCustomResults() {
      customResults.replaceChildren();
      if (customClear) customClear.hidden = savedCustomPatterns.length === 0 && !activeMotif;
      savedCustomPatterns.forEach(function (entry) {
        var markBtn = el("button", {
          type: "button",
          className: "ctl ctl-sm motif-select-btn",
          text: L("mot_highlight_all"),
          dataset: {motifSelect: "1"},
          attrs: { "aria-pressed": String(Boolean(activeMotif && activeMotif.group === entry.key)) }
        });
        var groupChildren = [
          el("summary", null, entry.label + " (" + entry.total + ")"),
          el("p", {className: "ctl-status", dataset: {motifStatus: ""}, attrs: {role: "status"}})
        ];
        if (entry.partial) groupChildren.push(el("p", "ctl-note", L("mot_locations_stale")));
        if (entry.total > entry.occurrences.length && !entry.partial) {
          groupChildren.push(el("p", "ctl-note", uiFormat("mot_locations_limit", {
            shown: entry.occurrences.length, mapped: entry.total
          })));
        }
        if (entry.occurrences.length) {
          if (entry.occurrences.length > previewLimit) {
            groupChildren.push(el("p", "ctl-note", uiFormat("mot_locations_preview", {preview: previewLimit})));
          }
          groupChildren.push(el("div", "motif-occurrence-actions", markBtn));
          var listItems = entry.occurrences.slice(0, previewLimit).map(function (occ, idx) {
            var locText = (occ.chapter ? L("chapter") + " " + occ.chapter + " · " : "") + L("line") + " " + occ.start_line;
            var qBadge = occ.quotation_context
              ? el("span", "badge badge-neutral", L("evidence_quote_" + occ.quotation_context))
              : null;
            var jBtn = el("button", {
              type: "button",
              className: "ctl ctl-sm motif-jump-btn",
              text: L("mot_open_occurrence"),
              dataset: {
                motifJump: "1",
                occurrenceIndex: String(idx)
              }
            });
            return el("li", null,
              el("span", "ctl-note", locText),
              qBadge ? " " : null,
              qBadge,
              " ",
              el("span", "motif-occ-excerpt", occ.excerpt),
              " ",
              jBtn
            );
          });
          groupChildren.push(el("ul", "motif-occurrence-list", listItems));
        }
        var group = el("details", {
          className: "panel-disclosure motif-occurrence-group motif-custom-group",
          attrs: { open: "" },
          dataset: { motifGroup: entry.key, motifLabel: entry.label, motifOccurrences: JSON.stringify(entry.occurrences) }
        }, groupChildren);
        customResults.append(group);
      });
    }

    customForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      var raw = customInput ? customInput.value.trim() : "";
      if (!raw) {
        C.setStatus(customStatus, "", "");
        return;
      }
      var asRegex = Boolean(customRegex && customRegex.checked);
      var reqId = ++searchSerial;
      if (customSubmit) customSubmit.disabled = true;
      C.setStatus(customStatus, L("research_loading"), "loading");
      var token = document.body.dataset.manuscriptProjectToken || "";
      var payload = { query: raw, regex: asRegex, limit: locationLimit };
      if (/^[a-f0-9]{64}$/.test(token)) payload.project_token = token;
      var result = await C.postJson(API + "/motif-search", payload);
      if (reqId !== searchSerial) return;
      if (customSubmit) customSubmit.disabled = false;
      if (!result.ok) {
        var message = result.code === "invalid-regex" ? L("mot_custom_invalid")
          : result.code === "stale-context" ? L("mot_locations_stale")
          : result.message || L("research_search_failed");
        C.setStatus(customStatus, message, "err");
        return;
      }
      var source = document.body.dataset.manuscriptSourceSha256;
      if (source && result.source_sha256 !== source) {
        C.setStatus(customStatus, L("mot_locations_stale"), "err");
        return;
      }
      var hits = Array.isArray(result.occurrences) ? result.occurrences : [];
      var verified = verifiedMotifOccurrences(hits);
      var key = "custom:" + Number(asRegex) + ":" + raw;
      var total = Number.isSafeInteger(result.total_matches) ? result.total_matches : hits.length;
      savedCustomPatterns = savedCustomPatterns.filter(function (p) { return p.key !== key; });
      savedCustomPatterns.unshift({ key: key, label: raw, occurrences: verified, total: total, partial: verified.length < hits.length });
      C.setStatus(
        customStatus,
        verified.length ? uiCountFormat("mot_custom_matches", verified.length) : total ? L("mot_locations_stale") : L("mot_custom_none"),
        ""
      );
      if (customForm.getClientRects().length) {
        if (verified.length) selectMotifSequence(key, raw, verified, 0, customInput);
        else clearMotifSelection();
      }
      renderCustomResults();
    });

    if (customClear) {
      customClear.addEventListener("click", function () {
        ++searchSerial;
        if (customInput) customInput.value = "";
        if (customSubmit) customSubmit.disabled = false;
        C.setStatus(customStatus, "", "");
        savedCustomPatterns = [];
        clearMotifSelection();
        if (customInput) customInput.focus();
        renderCustomResults();
      });
    }
  }
})();
