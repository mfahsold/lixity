// Exact, verified evidence over existing prose. The component owns only its floating card.
(function() {
  "use strict";
  var chapters = document.getElementById("chapters"), select = document.getElementById("style-layer");
  if (!chapters || !select || !window.LixityComponents || !window.LixityWorkbench) return;
  var toggle = document.getElementById("analysis-evidence-enabled");
  var status = document.getElementById("analysis-evidence-status");
  var supported = Boolean(window.CSS && CSS.highlights && window.Highlight);
  var visible = new Set(), records = new Map(), epoch = 0, frame = 0, request = 0;
  var spanRequest = 0;
  var card = null, opening = null, dismissTimer = 0, down = null, hoverFrame = 0, pointer = null, hoverTimer = 0, candidate = null;
  var hoverDelayMs = 100, dismissDelayMs = 180;
  var touchTap = null, touchFallback = 0, lateTouchClick = null;
  var host = document.createElement("div");
  host.id = "analysis-evidence-card"; host.className = "analysis-evidence-card"; host.hidden = true;
  document.body.appendChild(host);
  var html = LixityComponents.html;
  var textEncoder = null, zFormatters = Object.create(null);
  var lang = document.documentElement.lang || "en";
  var percentFormat = new Intl.NumberFormat(lang, {style:"percent", maximumFractionDigits:3});
  var tensePanel = null, tenseSelection = null;
  function clearTense() {
    tensePanel = null;
    if (supported) CSS.highlights.delete("lixity-tense-current");
    tenseSelection = null;
  }
  function clearFilteredTense() {
    // The fallback belongs to this tool only while the same selection is
    // still active. A reader's subsequent selection belongs to the reader.
    var selection = window.getSelection();
    if (tenseSelection && selection?.rangeCount === 1 && selection.getRangeAt(0) === tenseSelection) {
      selection.removeAllRanges();
    }
    clearTense();
  }

  function active() {
    var state = LixityWorkbench.state();
    return !document.hidden && state.view === "analysis" && state.surface === "document" && state.analysisVisible &&
      !state.focus && Boolean(select.value);
  }
  function enabled() { return active() && (!toggle || toggle.checked); }
  function shown(panel) {
    if (!panel.isConnected || !panel.getClientRects().length || panel.closest("[hidden]")) return false;
    var rect = panel.getBoundingClientRect();
    return rect.bottom > 0 && rect.top < innerHeight && rect.right > 0 && rect.left < innerWidth;
  }
  function message(key) { return uiLabel(key); }
  function setStatus(value) {
    if (!status) return;
    if (status.textContent !== value) status.textContent = value;
    status.removeAttribute("aria-busy");
  }
  function evidenceIssue(record, layer, option = select.selectedOptions[0]) {
    if (option?.dataset.available === "0") return "layer_language_unavailable";
    if (record.error) return record.error;
    if (!layer) return "evidence_unavailable";
    var value = layer.value;
    if (value.status === "partial") return "evidence_partial";
    if (value.reason === "quotation_context_unresolved") return "evidence_quotation_unresolved";
    if (value.denominator === 0) return "evidence_quotation_no_words";
    if (value.status !== "unavailable") return null;
    if (value.reason === "language_unavailable") return "layer_language_unavailable";
    if (value.reason === "source_mismatch") return "evidence_mismatch";
    return value.count === null ? "evidence_unavailable" : "evidence_unmapped";
  }
  function clearSelectionHighlights() {
    if (!supported) return;
    CSS.highlights.delete("lixity-analysis-current");
    CSS.highlights.delete("lixity-analysis-related");
    CSS.highlights.delete("lixity-analysis-contribution");
  }
  function clearHighlight(keepCurrent) {
    if (!supported) return;
    CSS.highlights.delete("lixity-analysis-evidence");
    if (!keepCurrent) clearSelectionHighlights();
  }
  function cancelTouchTap() {
    clearTimeout(touchFallback); touchFallback = 0; touchTap = null;
  }
  function cancelHover() {
    cancelAnimationFrame(hoverFrame); hoverFrame = 0; pointer = null;
    clearTimeout(hoverTimer); candidate = null;
  }
  function cancelDismiss() {
    clearTimeout(dismissTimer); dismissTimer = 0;
  }
  function scheduleDismiss() {
    cancelDismiss();
    if (!card || card.pinned) return;
    var leaving = card;
    dismissTimer = setTimeout(function() {
      dismissTimer = 0;
      if (card === leaving && !card.pinned) close(false);
    }, dismissDelayMs);
  }
  function close(restore, scrolling) {
    cancelTouchTap();
    request++; cancelDismiss(); cancelHover();
    var previous = card || opening; card = null; host.hidden = true;
    if (!scrolling) opening = null;
    clearSelectionHighlights();
    if (restore && previous && previous.pinned && previous.trigger && previous.trigger.isConnected) previous.trigger.focus({preventScroll:true});
  }
  function paragraph(panel) { return panel.querySelector(".ptext-inner > p"); }
  function validLayer(value, length) {
    if (value && value.status === "unavailable" && value.count === null) {
      return ["sentence", "word", "pattern", "dialogue"].includes(value.kind) && value.mapped_count === 0 &&
        Array.isArray(value.spans) && value.spans.length === 0;
    }
    if (!value || !["available", "partial", "unavailable"].includes(value.status) ||
        !["sentence", "word", "pattern", "dialogue"].includes(value.kind) ||
        !Number.isSafeInteger(value.count) || value.count < 0 || !Number.isSafeInteger(value.mapped_count) ||
        value.mapped_count < 0 || value.mapped_count > value.count || !Array.isArray(value.spans)) return false;
    var count = 0;
    if (!value.spans.every(function(span) {
      if (!span || !Number.isSafeInteger(span.start) || !Number.isSafeInteger(span.end) || span.start < 0 ||
          span.end <= span.start || span.end > length || !Number.isSafeInteger(span.count) || span.count < 1) return false;
      count += span.count; return true;
    })) return false;
    return count === value.mapped_count && (value.status !== "available" || count === value.count) &&
      (value.status !== "unavailable" || value.spans.length === 0);
  }
  function stickyDetails(span, rule, offsets) {
    if (!Array.isArray(rule) || !Number.isSafeInteger(rule[0]) || rule[0] < 1 ||
        !Number.isFinite(rule[1]) || rule[1] <= 0 || rule[1] > 100 ||
        !Number.isSafeInteger(span.words) || span.words < 1 ||
        !Number.isSafeInteger(span.function_words) || span.function_words < 0 || span.function_words > span.words ||
        !Array.isArray(span.function_spans) || span.function_spans.length > span.function_words) return null;
    var ranges = span.function_spans.filter(function(hit) {
      return Array.isArray(hit) && Number.isSafeInteger(hit[0]) && Number.isSafeInteger(hit[1]) &&
        span.start <= hit[0] && hit[0] < hit[1] && hit[1] <= span.end;
    }).map(function(hit) { return [offsets[hit[0]], offsets[hit[1]]]; });
    return {count:span.function_words, share:span.function_words / span.words, minWords:rule[0], minPct:rule[1], ranges:ranges};
  }
  async function prepare(panel, key) {
    await loadParagraphEvidence(panel.id);
    var prose = paragraph(panel), content = paragraphContent[panel.id], evidence = content && content[3];
    var record = records.get(panel);
    if (!record || record.prose !== prose || record.evidence !== evidence || record.text !== content?.[0]) {
      record = {panel:panel, prose:prose, text:content?.[0], evidence:evidence, layers:{}, tense:{}, error:"evidence_unavailable"};
      records.set(panel, record);
      record.promise = verify(record);
    }
    await record.promise;
    if (!record.error) {
      if (key === null) {
        record.prepareLayer(evidence.tense, record.tense, "present");
        record.prepareLayer(evidence.tense, record.tense, "past");
      } else {
        record.prepareLayer(evidence.layers, record.layers, key);
      }
    }
    return record;
  }
  async function paragraphHash(text) {
    var digest = await crypto.subtle.digest("SHA-256", (textEncoder || (textEncoder = new TextEncoder())).encode(text));
    return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
  }
  async function verify(record) {
    var prose = record.prose, evidence = record.evidence, panel = record.panel;
    if (!prose || typeof record.text !== "string" || !evidence) return;
    if (!window.crypto || !crypto.subtle) {record.error = "evidence_verification_unavailable"; return;}
    record.error = "evidence_mismatch";
    if (evidence.schema_version !== "paragraph-evidence/1" || evidence.offset_unit !== "unicode_codepoint" ||
        !/^[a-f0-9]{64}$/.test(evidence.paragraph_sha256 || "") || prose.textContent !== record.text ||
        !evidence.layers || typeof evidence.layers !== "object") return;
    var hash;
    try { hash = await paragraphHash(record.text); }
    catch (_) { record.error = "evidence_verification_unavailable"; return; }
    if (hash !== evidence.paragraph_sha256 || records.get(panel) !== record || prose.textContent !== record.text) return;
    // Build one codepoint→UTF-16 table and text-node map per actual prose generation.
    var offsets = LixityComponents.cpOffsets(record.text);
    record.rangeAt = LixityComponents.textRangeMap(prose);
    record.prepareLayer = function(values, target, key) {
      if (!values || Object.prototype.hasOwnProperty.call(target, key)) return;
      var value = values[key];
      if (!validLayer(value, offsets.length - 1)) {target[key] = null; return;}
      var echoByIndex = key === "echo" && Array.isArray(value.echo_groups) ? new Map() : null;
      if (echoByIndex) value.echo_groups.forEach(function(group) {
        if (!Array.isArray(group) || !Number.isSafeInteger(group[0]) || group[0] < 2 || group[0] > value.count ||
            !Array.isArray(group[1]) || group[1].length > group[0]) return;
        group[1].forEach(function(index) {
          if (Number.isSafeInteger(index) && index >= 0 && index < value.spans.length) echoByIndex.set(index, group);
        });
      });
      var spans = value.spans.map(function(span, index) {
        var qctx = typeof span.quotation_context === "string" &&
          ["in_quotation", "outside_quotation", "overlaps_quotation"].includes(span.quotation_context)
          ? span.quotation_context
          : null;
        var echoGroup = echoByIndex?.get(index) || null;
        return {range:record.rangeAt(offsets[span.start], offsets[span.end]),
          count:span.count, words:Number.isSafeInteger(span.words) && span.words >= 0 ? span.words : null,
          echoGroup:echoGroup,
          sticky:key === "sticky" ? stickyDetails(span, value.sticky_rule, offsets) : null,
          quotation_context:qctx,
          quotation_marker:typeof span.quotation_marker === "string" ? span.quotation_marker : "",
          start:offsets[span.start], end:offsets[span.end],
          quote:record.text.slice(offsets[span.start], offsets[span.end])};
      });
      target[key] = {value:value, spans:spans};
    };
    record.error = null;
  }
  function schedule() {
    if (frame) return;
    frame = requestAnimationFrame(function() { frame = 0; refresh(); });
  }
  async function refresh() {
    var generation = ++epoch, key = select.value;
    if (!enabled()) { clearHighlight(Boolean(card?.guided)); setStatus(""); return; }
    if (select.selectedOptions[0]?.dataset.available === "0") {
      clearHighlight(); setStatus(message("layer_language_unavailable")); return;
    }
    status?.setAttribute("aria-busy", "true");
    var prepared = await Promise.all(Array.from(visible).filter(function(panel) {
      return panel.isConnected;
    }).map(function(panel) {return prepare(panel, key);}));
    if (generation !== epoch || !enabled() || key !== select.value) return;
    var ranges = [], issues = new Set(), measured = false;
    prepared.forEach(function(record) {
      if (records.get(record.panel) !== record || !visible.has(record.panel)) return;
      var layer = record.layers[key];
      var issue = evidenceIssue(record, layer);
      if (issue) issues.add(issue);
      if (layer && (!issue || issue === "evidence_partial" || issue === "evidence_quotation_unresolved")) {
        measured = true;
        layer.spans.forEach(function(span) { ranges.push(span.range); });
      }
    });
    if (supported) {
      if (ranges.length > 0) {
        var highlight = new Highlight(); ranges.forEach(function(range) {highlight.add(range);}); highlight.priority = -1;
        CSS.highlights.set("lixity-analysis-evidence", highlight);
      } else {
        CSS.highlights.delete("lixity-analysis-evidence");
      }
    }
    if (issues.has("evidence_unmapped") && ranges.length) issues.add("evidence_partial");
    var notice = ["evidence_mismatch", "evidence_verification_unavailable", "layer_language_unavailable",
      "evidence_partial", "evidence_quotation_unresolved", "evidence_unmapped", "evidence_quotation_no_words",
      "evidence_unavailable"].find(function(issue) { return issues.has(issue); });
    if (!notice && measured && !ranges.length) notice = "evidence_no_visible_matches";
    setStatus(!supported ? message("evidence_unsupported") : notice ? message(notice) : "");
  }
  var placementRequest = 0;
  function position(rect) {
    var ticket = ++placementRequest;
    var current = card;
    var dock = document.getElementById("workspace-context-panel");
    var dockRect = dock && !dock.hidden && dock.getBoundingClientRect();
    var visual = window.visualViewport;
    var sidebar = LixityComponents.workspaceLeft();
    var viewportLeft = Math.max(sidebar, visual ? visual.offsetLeft : 0);
    var viewportTop = visual ? visual.offsetTop : 0;
    var right = visual ? visual.offsetLeft + visual.width : document.documentElement.clientWidth;
    var bottom = visual ? visual.offsetTop + visual.height : document.documentElement.clientHeight;
    // Keep desktop search and results usable. On small screens the card
    // needs the full viewport to show the quotation and reading question.
    var toolsBottom = sidebar && readingViewportTop();
    if (toolsBottom && bottom - toolsBottom >= 320) viewportTop = Math.max(viewportTop, toolsBottom);
    var height = bottom - viewportTop;
    host.style.maxWidth = Math.max(0, right - viewportLeft - 16) + "px";
    host.style.maxHeight = sidebar ? "min(30rem, " + Math.max(0, height - 16) + "px)" : "";
    var floatingWidth = host.getBoundingClientRect().width;
    var dockOffset = dockRect && dockRect.left - viewportLeft;
    var reserveDock = dockOffset > floatingWidth + 24;
    var boundaryRight = reserveDock ? Math.min(right, dockRect.left - 4) : right;
    var boundary = new DOMRect(viewportLeft, viewportTop, boundaryRight - viewportLeft, height);
    var anchor = rect;
    var placement = "bottom-start";
    var prose = current.record.panel.getBoundingClientRect();
    var pointerX = current.pointerX;
    if (reserveDock && dock.contains(current.trigger)) {
      anchor = new DOMRect(dockRect.left, prose.top, 0, 0);
      placement = "left-start";
    } else if (!reserveDock && pointerX === undefined &&
               boundary.right - prose.right >= floatingWidth + 22) {
      anchor = new DOMRect(prose.right, rect.top, 0, 0);
      placement = "right-start";
    } else if (!reserveDock && pointerX === undefined &&
               prose.left - boundary.left >= floatingWidth + 22) {
      anchor = new DOMRect(prose.left, rect.top, 0, 0);
      placement = "left-start";
    } else if (pointerX !== undefined) {
      anchor = new DOMRect(pointerX + 12, rect.top, 0, rect.height);
    } else if (boundary.right - rect.right >= floatingWidth + 22) {
      placement = "right-start";
    } else if (rect.left - boundary.left >= floatingWidth + 22) {
      placement = "left-start";
    }
    var {computePosition, offset, flip, shift} = window.FloatingUIDOM;
    var overflow = {rootBoundary: boundary, padding: 8};
    computePosition({getBoundingClientRect: function() {return anchor;}}, host, {
      strategy: "fixed",
      placement: placement,
      middleware: [offset(8), flip({...overflow, flipAlignment: false}), shift({...overflow, crossAxis: true})],
    }).then(function(result) {
      if (ticket !== placementRequest || current !== card) return;
      host.style.left = result.x + "px";
      host.style.top = result.y + "px";
    });
  }
  function scrollPosition(containers, trigger) {
    if (trigger) containers = Array.from(new Set(containers.concat(passageScrollContainers(trigger))));
    return {x:scrollX, y:scrollY, containers:containers.map(function(container) {
      return {node:container, x:container.scrollLeft, y:container.scrollTop};
    })};
  }
  function markedQuote(span) {
    if (!span.sticky || !span.sticky.ranges.length) return span.quote;
    var parts = [], cursor = span.start;
    var ranges = span.sticky.ranges.slice().sort(function(left, right) {return left[0] - right[0];});
    // Merge overlaps within the quote without losing the original token counts.
    var merged = [];
    ranges.forEach(function(hit) {
      var last = merged[merged.length - 1];
      if (last && hit[0] < last[1]) last[1] = Math.max(last[1], hit[1]);
      else merged.push(hit.slice());
    });
    merged.forEach(function(hit) {
      parts.push(span.quote.slice(cursor - span.start, hit[0] - span.start));
      parts.push(html`<mark class="analysis-evidence-contribution">${span.quote.slice(hit[0] - span.start, hit[1] - span.start)}</mark>`);
      cursor = hit[1];
    });
    parts.push(span.quote.slice(cursor - span.start));
    return parts;
  }
  function focusControl(selector) {
    var control = host.querySelector(".analysis-evidence-decision " + selector);
    if (!control) return;
    control.focus({preventScroll:true});
    var bounds = host.getBoundingClientRect(), rect = control.getBoundingClientRect();
    var headingBottom = host.querySelector(".analysis-evidence-heading").getBoundingClientRect().bottom;
    if (rect.bottom > bounds.bottom) host.scrollTop += rect.bottom - bounds.bottom + 8;
    if (rect.top < headingBottom) host.scrollTop -= headingBottom - rect.top + 8;
  }
  function reviewItem(result, source, scope, span, labels) {
    if (!result.ok || result.schema_version !== "lixity-passage-review/1" || result.source_sha256 !== source ||
        !["analysis_sha256", "review_sha256"].every(function(key) {return /^[0-9a-f]{64}$/.test(result[key] || "");}) ||
        !Array.isArray(result.observations)) return null;
    return result.observations.find(function(item) {
      return item?.layer === scope.layer && item.start_line === scope.start_line &&
        item.paragraph_sha256 === scope.paragraph_sha256 && item.start === span.start && item.end === span.end &&
        /^[0-9a-f]{64}$/.test(item.id || "") && [...labels, "stale", "unreviewed"].includes(item.status);
    });
  }
  function passageReview(reviewCard, key, layer) {
    var scope = {
      layer:key, start_line:Number(reviewCard.record.panel.dataset.start),
      paragraph_sha256:reviewCard.record.evidence.paragraph_sha256
    };
    var span = layer.value.spans[reviewCard.index];
    var state = reviewCard.review;
    var labels = ["kept", "changed", "later"];
    var token = document.body.dataset.manuscriptProjectToken;
    var source = document.body.dataset.manuscriptSourceSha256;
    var url = API + "/analysis-review";
    var valid = function() {
      return card === reviewCard && card.review === state && token === document.body.dataset.manuscriptProjectToken &&
        source === document.body.dataset.manuscriptSourceSha256 && currentRecord(reviewCard.record);
    };
    function accept(result) {
      var item = reviewItem(result, source, scope, span, labels);
      if (!item) return false;
      state.result = result;
      state.item = item;
      state.choice = labels.includes(item.status) ? item.status : "";
      return true;
    }
    async function load() {
      reviewCard.review = state = {pending:true};
      paint(true);
      var query = new URLSearchParams({project_token:token, ...scope});
      var result = await jsonApi(url + "?" + query);
      if (!valid()) return;
      state.pending = false;
      if (!accept(result)) state.notice = "triage_unavailable";
      paint(true);
      focusControl(state.item ? "select" : "button");
    }
    async function save() {
      if (!valid() || state.pending) return;
      if (!labels.includes(state.choice)) {
        focusControl("select");
        return;
      }
      state.pending = true;
      state.notice = "";
      paint(true);
      var result = await LixityComponents.postJson(url, {
        project_token:token, scope:scope, observation_id:state.item.id, status:state.choice,
        expected_source_sha256:source, expected_analysis_sha256:state.result.analysis_sha256,
        expected_review_sha256:state.result.review_sha256
      });
      if (result.ok && token === document.body.dataset.manuscriptProjectToken) {
        document.dispatchEvent(new Event("lixity:passage-decision-saved"));
      }
      if (!valid()) return;
      state.pending = false;
      state.notice = accept(result) ? "triage_saved" : "triage_unavailable";
      if (state.notice === "triage_unavailable") state.item = null;
      paint(true);
      focusControl("button");
    }
    async function history(event) {
      if (!valid() || state.pending) return;
      var button = event.currentTarget, before = state.result, item = state.item;
      button.disabled = true;
      var query = new URLSearchParams({project_token:token, observation_id:item.id,
        source_sha256:source, review_sha256:before.review_sha256});
      var result = await jsonApi(url + "-history?" + query);
      if (!valid() || !button.isConnected) return;
      button.disabled = false;
      if (state.result !== before || state.item !== item || state.pending) return;
      var notice = window.LixityManuscriptEditor?.openReviewComparison(
        result, button, source, item.previous_decision.source_sha256) ?? "triage_unavailable";
      if (!notice) return;
      state.notice = notice;
      paint(true);
    }
    return html`<section class="analysis-evidence-decision">
      ${state?.item ? html`
        <p class="ctl-note">${message("triage_" + state.item.status)}</p>
        <div class="row">
          <select class="ctl" aria-label=${message("triage_status")} value=${state.choice}
            disabled=${state.pending} onChange=${function(event) {state.choice = event.currentTarget.value;}}>
            <option value="">${message("triage_status")}</option>
            ${labels.map(function(key) {return html`<option value=${key}>${message("triage_" + key)}</option>`;})}
          </select>
          <button type="button" class="ctl" disabled=${state.pending} onClick=${save}>${message("triage_save")}</button>
        </div>
        ${state.item.status === "stale" && labels.includes(state.item.previous_status) &&
          /^[0-9a-f]{64}$/.test(state.item.previous_decision?.source_sha256 || "") ? html`
          <p class="ctl-note">${uiFormat("triage_previous_decision", {
            decision:message("triage_" + state.item.previous_status),
            revision:state.item.previous_decision.source_sha256.slice(0, 12)
          })}</p>
          <button type="button" class="ctl" disabled=${state.pending}
            onClick=${history}>${message("triage_history_open")}</button>` : null}
      ` : html`<button type="button" class="ctl" disabled=${Boolean(state?.pending)}
        onClick=${load}>${message(state?.notice ? "triage_reload" : "triage_open")}</button>`}
      <p class="ctl-note" role="status">${state?.pending ? message("triage_loading") :
        state?.notice ? message(state.notice) : ""}</p>
    </section>`;
  }
  function evidenceMeasure(record, layer, key, span, valueAllowed) {
    var sentenceWords = span && layer.value.kind === "sentence" && span.words !== null;
    var wideQuote = sentenceWords && span.quote.length > 120;
    var countKnown = valueAllowed && !record.error && layer && layer.value.count !== null && layer.value.denominator !== 0;
    var share = countKnown && key === "dialogue" && Number.isSafeInteger(layer.value.denominator) && layer.value.denominator >= layer.value.count
      ? uiCountFormat("evidence_quotation_share", layer.value.denominator, {quoted:layer.value.count}) : "";
    var counted = span ? (sentenceWords ? span.words : span.count) :
      countKnown ? layer.value.count : null;
    var unitKey = sentenceWords || layer && layer.value.kind === "dialogue" ? "words" :
      layer && layer.value.kind === "sentence" ? "evidence_sentence_unit" : "evidence_match_unit";
    var unit = counted === 1 ? message(unitKey === "words" ? "words_one" : unitKey + "_one") : message(unitKey);
    return {sentenceWords, wideQuote, countKnown, share, counted, unit};
  }
  function paragraphComparison(record, key, option, valueAllowed, stale, share) {
    var chip = paragraphChips[record.panel.id], info = chip && chipLayers(chip)[key];
    var content = paragraphContent[record.panel.id];
    var summary = valueAllowed && info ? layerValueText(info, option) : "";
    var allParagraphValues = !stale && content[2] && content[2] !== summary ? content[2] : "";
    var comparison = valueAllowed && info && Number.isFinite(info[2]) ? info : null;
    var comparisonGap = valueAllowed && info && info[1];
    var nearZeroMajority = comparison && chip.closest(".strip")?.dataset.nearZeroMajority === key;
    var comparisonValues = valueAllowed && info && typeof info[6] === "string";
    var comparisonUnit = option.dataset.unit ? " " + option.dataset.unit : "";
    var valuePair = comparisonValues ? html`<dl class="metric-context-comparison">
      <div><dt>${message("evidence_paragraph_scope")}</dt><dd>${info[3] + comparisonUnit}</dd></div>
      <div><dt>${message("comparison_chapter_typical")}</dt><dd>${info[6] + comparisonUnit}</dd></div>
    </dl>` : null;
    var zFmt = zFormatters[lang] || (zFormatters[lang] = new Intl.NumberFormat(lang, {
      minimumFractionDigits:2, maximumFractionDigits:2, signDisplay:"always"
    }));
    var z = comparison && zFmt.format(comparison[2]);
    var marker = comparison && Number.isFinite(comparison[5]) ? comparison[5] : null;
    var section = summary || share || comparison || comparisonGap || allParagraphValues ? html`<section class="analysis-evidence-paragraph">
      ${summary && !comparisonValues ? html`<strong class="analysis-evidence-scope">${message("evidence_paragraph_scope")}</strong>
        <p class="analysis-evidence-value">${summary}</p>` : null}
        ${share ? html`<p class="ctl-note">${share}</p>` : null}
        ${comparison ? html`<div class="analysis-evidence-comparison" style=${{"--evidence-comparison-color":comparison[0]}}>
          <strong class="analysis-evidence-scope">${message("legend_paragraph_comparison")}</strong>
          <div class="analysis-evidence-comparison-label">
            <b aria-hidden="true">${comparison[2] < 0 ? "↓" : comparison[2] > 0 ? "↑" : "="}</b>
            ${layerDirection(comparison[2])}
          </div>
          ${valuePair}
          ${marker !== null ? html`<div class="analysis-evidence-scale" role="img" aria-label=${layerChipDescription(record.panel, comparison, option)}
            style=${{"--evidence-comparison-position":marker + "%"}}><span></span></div>` : null}
        </div>` : valuePair}
        ${comparisonGap ? html`<p class="analysis-evidence-unavailable">${message("paragraph_comparison_" + comparisonGap)}</p>` : null}
        ${nearZeroMajority ? html`<p class="ctl-note">${message("paragraph_comparison_near_zero_majority")}</p>` : null}
        ${allParagraphValues ? html`<details class="analysis-evidence-all-values" onToggle=${function() {if (card) position(card.rect);}}><summary>${message("evidence_all_values")}</summary>
          <p class="analysis-evidence-value">${allParagraphValues}</p></details>` : null}
      </section>` : null;
    return {section, comparison, comparisonGap, z};
  }
  function highlightSelection(record, span, sticky, sameWordSpans) {
    clearSelectionHighlights();
    if (supported && span && (enabled() || card.guided)) {
      CSS.highlights.set("lixity-analysis-current", new Highlight(span.range));
      var relatedRanges = sameWordSpans.filter(function(item) { return item !== span && item.range; }).map(function(item) { return item.range; });
      if (relatedRanges.length) {
        var related = new Highlight();
        relatedRanges.forEach(function(range) {related.add(range);});
        CSS.highlights.set("lixity-analysis-related", related);
      }
      if (sticky && sticky.ranges.length) {
        var contributions = new Highlight();
        sticky.ranges.forEach(function(hit) {contributions.add(record.rangeAt(hit[0], hit[1]));});
        contributions.priority = 1;
        CSS.highlights.set("lixity-analysis-contribution", contributions);
      }
    }
  }
  function trialAction(entry, key, span) {
    if (!entry.pinned || !span || !window.LixityReader?.inspectPassage) return null;
    if (key !== "asl" && key !== "sensory") return null;
    var record = entry.record;
    if (key === "sensory") record.prepareLayer(record.evidence.layers, record.layers, "asl");
    var preview = verifiedSentences(record);
    if (!preview) return null;
    var index = preview.spans.findIndex(function(sentence) {
      return sentence.start <= span.start && span.end <= sentence.end;
    });
    if (index < 0) return null;
    return html`<div class="analysis-evidence-edit-row">
      <button type="button" class="ctl" id="analysis-evidence-trial" onClick=${function(event) {
        if (card !== entry) return;
        if (!preview.valid()) {
          event.currentTarget.textContent = message("evidence_mismatch");
          event.currentTarget.disabled = true;
          return;
        }
        close(false);
        window.LixityReader.inspectPassage(entry.record.panel, null, entry.trigger, {sentence:{preview, index}});
      }}>${message("reading_sentence_trial")}</button>
    </div>`;
  }
  function paint(keepScroll) {
    if (!card) return;
    var scrollTop = keepScroll ? host.scrollTop : 0;
    var record = card.record, key = card.key || select.value, layer = record.layers[key];
    var option = Array.from(select.options).find(function(item) { return item.value === key; });
    if (!option) return;
    var warning = evidenceIssue(record, layer, option);
    var stale = warning === "evidence_mismatch";
    var valueAllowed = !stale && warning !== "layer_language_unavailable";
    var spans = valueAllowed && layer ? layer.spans : [], span = spans[card.index];
    var navigation = card.guided || {count:spans.length, index:card.index, step:step};
    var metricGuide = document.body.dataset.metricGuide;
    var sticky = span && span.sticky;
    var quoteCtx = span && (span.quotation_context || "unknown");
    var echo = key === "echo" && span && Number.isSafeInteger(layer.value.count);
    var authorKinds = echo ? card.review?.item?.author_decisions : undefined;
    var authorLabels = Array.isArray(authorKinds) ? authorKinds
      .filter(kind => kind === "repetition" || kind === "dismissed")
      .map(kind => message("trace_approval_" + kind)) : [];
    var sameWordSpans = echo && span.echoGroup !== null
      ? spans.filter(function(item) { return item.echoGroup === span.echoGroup; }) : [];
    var canEditPassage = Boolean(!stale && window.LixityManuscriptEditor && typeof window.LixityManuscriptEditor.openPassage === "function" &&
      record.panel.dataset.start && Number(record.panel.dataset.start) > 0);
    host.setAttribute("role", "dialog"); host.setAttribute("aria-modal", "false");
    host.setAttribute("aria-labelledby", "analysis-evidence-title");
    var {sentenceWords, wideQuote, countKnown, share, counted, unit} = evidenceMeasure(record, layer, key, span, valueAllowed);
    var {section, comparison, comparisonGap, z} = paragraphComparison(record, key, option, valueAllowed, stale, share);
    var reason = sticky
      ? uiCountFormat("evidence_sticky_rule", sticky.minWords, {
          words:sticky.minWords, percent:percentFormat.format(sticky.minPct / 100)
        })
      : message("evidence_reason_" + key);
    var matchSummary = sticky
      ? uiCountFormat("evidence_sticky_count", sticky.count, {words:span.words, percent:percentFormat.format(sticky.share)})
      : !echo ? ""
      : !span.echoGroup ? uiFormat("evidence_echo_single", {word:span.quote, total:layer.value.count})
      : uiCountFormat("evidence_echo_summary", span.echoGroup[0], {word:span.quote, total:layer.value.count});
    LixityComponents.mount(host, html`<div class="overlay-panel-heading analysis-evidence-heading">
      <h2 id="analysis-evidence-title">${option.textContent}</h2>
      <button type="button" class="ctl-dismiss analysis-evidence-close" aria-label=${message("evidence_close")} aria-keyshortcuts="Escape" onClick=${function() {close(true);}}>✕</button>
      </div>
      <div class="analysis-evidence-body">
      ${span || counted !== null ? html`<div class=${"analysis-evidence-selection" + (span && !matchSummary ? " analysis-evidence-has-quote" : "") + (wideQuote ? " analysis-evidence-wide-quote" : "")}>
        ${span ? html`<blockquote aria-live=${card.pinned ? "polite" : "off"} aria-atomic="true">${markedQuote(span)}</blockquote>` : null}
        ${counted !== null && !matchSummary ? html`<div class="analysis-evidence-measure">
          <strong class="analysis-evidence-scope">${message(span ? sentenceWords ? "evidence_sentence_scope" : "evidence_selected_scope" : "evidence_paragraph_scope")}</strong>
          <div class=${"analysis-evidence-count" + (sentenceWords ? " analysis-evidence-sentence-words" : "")}><strong class="analysis-evidence-number">${counted}</strong>${" "}<span class="analysis-evidence-unit">${unit}</span></div>
        </div>` : null}
      </div>` : null}
      ${quoteCtx ? html`<span class="badge badge-neutral analysis-evidence-quote-context" data-quote-context=${quoteCtx}>${message("evidence_quote_" + quoteCtx)}</span>` : null}
      ${span || countKnown ? html`<section class="analysis-evidence-explanation">
        <strong class="analysis-evidence-scope">${message("evidence_reason_heading")}</strong>
        ${matchSummary ? html`<p class="analysis-evidence-value">${matchSummary}</p>` : null}
        ${span && span.quotation_marker ? html`<p>${uiFormat("evidence_quotation_marker", {marker:span.quotation_marker})}</p>` : null}
        <p>${reason}</p>
        ${sticky && sticky.ranges.length ? html`<p class="analysis-evidence-key-note">
          <mark class="analysis-evidence-contribution">${message("evidence_sticky_key")}</mark>
        </p>` : null}
        ${span && key === "sticky" && (!sticky || sticky.ranges.length < sticky.count) ? html`<p class="analysis-evidence-warning">${message("evidence_sticky_unmapped")}</p>` : null}
        ${authorKinds === null ? html`<p role="status">${message("trace_approval")} · ${message("triage_unavailable")}</p>` : null}
        ${authorLabels.length ? html`<p class="ctl-guidance analysis-evidence-review" role="status">
          <strong>${message("trace_approval")}</strong> ${authorLabels.join(" · ")}</p>` :
          span ? html`<p class="ctl-guidance analysis-evidence-review"><strong>${message("evidence_review_heading")}</strong>
          ${message("evidence_review_" + key)}</p>` : null}
      </section>` : null}
      ${section}
      ${warning ? html`<p class="analysis-evidence-warning" role="status">${message(warning)}</p>` : null}
      ${!supported ? html`<p class="analysis-evidence-warning">${message("evidence_unsupported")}</p>` : null}
      ${navigation.count > 1 ? html`<div class="analysis-evidence-actions">
        <button type="button" class="ctl" aria-label=${message("evidence_previous")} onClick=${function() {navigation.step(-1);}}><span aria-hidden="true">←</span><span class="analysis-evidence-navigation-label">${message("evidence_previous")}</span></button>
        <span class="analysis-evidence-progress">${navigation.index + 1} / ${navigation.count}</span>
        <button type="button" class="ctl primary" aria-label=${message("evidence_next")} onClick=${function() {navigation.step(1);}}><span class="analysis-evidence-navigation-label">${message("evidence_next")}</span><span aria-hidden="true">→</span></button>
      </div>` : null}
      ${span && card.pinned && ["echo", "passive"].includes(key) &&
        document.getElementById("flags")?.dataset.reviewCapable === "true" && !window.LixitySite.readOnly
        ? passageReview(card, key, layer) : null}
      ${trialAction(card, key, span)}
      ${canEditPassage ? html`<div class="analysis-evidence-edit-row">
        <button type="button" class="ctl" id="analysis-evidence-edit" onClick=${function() {
          close(true);
          window.LixityManuscriptEditor.openPassage(record.panel, key, span && {quote:span.quote, offset:span.start});
        }}>${message("evidence_edit_passage")}</button>
      </div>` : null}
      ${metricGuide ? html`<p class="ctl-note"><a class="ctl metric-guide-action" href=${metricGuide + "#measure-" + key} target="_blank" rel="noopener noreferrer">${message("metric_reference_link")}</a></p>` : null}
      <details class="analysis-evidence-guide" onToggle=${function() {if (card) position(card.rect);}}><summary>${message("analysis_coverage")}</summary>
        ${comparison ? html`<p class="analysis-evidence-comparison-score">${uiFormat("evidence_comparison_z", {value:z})}</p>` : null}
        ${valueAllowed && !comparison && !comparisonGap && option.dataset.inlineEvidence !== "1" ? html`<p class="analysis-evidence-unavailable">${message("evidence_comparison_missing")}</p>` : null}
        ${countKnown ? html`<p>${uiCountFormat("evidence_coverage", layer.value.count, {mapped:layer.value.mapped_count})}</p>` : null}
        ${key === "sticky" ? html`<p>${message("evidence_reason_function")}</p>` : null}
        <p>${option.dataset.hint || ""}</p><p>${message("evidence_limit")}</p></details>
      </div>`);
    host.hidden = false;
    highlightSelection(record, span, sticky, sameWordSpans);
    position(card.rect);
    host.scrollTop = scrollTop;
  }
  function step(direction) {
    if (!card) return;
    var spans = card.record.layers[card.key || select.value].spans;
    card.index = (card.index + direction + spans.length) % spans.length; card.pinned = true;
    delete card.pointerX;
    delete card.review;
    var range = spans[card.index].range, panel = card.record.panel;
    var containers = revealRange(panel, range);
    // Retain this explicit arrival across its queued scroll events only while
    // all actual positions still match. Any subsequent user scroll closes it.
    card.arrival = scrollPosition(containers, card.trigger);
    card.rect = range.getClientRects()[0] || panel.getBoundingClientRect(); paint();
  }
  function revealRange(panel, range) {
    var containers = passageScrollContainers(panel);
    setPassageScrollMargin(panel);
    var margin = parseFloat(getComputedStyle(panel).scrollMarginTop) || 12;
    containers.forEach(function(container, index) {
      var rect = range.getClientRects()[0], bounds = container.getBoundingClientRect();
      if (!rect) return;
      var top = bounds.top + container.clientTop + (index === 0 ? margin : 12);
      var bottom = bounds.top + container.clientTop + container.clientHeight - 12;
      if (rect.top < top || rect.bottom > bottom) container.scrollBy({top:rect.top - top, behavior:"instant"});
    });
    var rect = range.getClientRects()[0], top = margin;
    if (rect && (rect.top < top || rect.bottom > innerHeight - 12)) window.scrollBy({top:rect.top - top, behavior:"instant"});
    return containers;
  }
  function currentRecord(record) {
    var content = paragraphContent[record.panel.id];
    return available() && records.get(record.panel) === record && record.panel.isConnected &&
      paragraph(record.panel) === record.prose && record.prose.textContent === record.text &&
      content && content[0] === record.text && content[3] === record.evidence && !record.error;
  }
  // The optional context is a partition of the counts, independent of how
  // many matches can be mapped to the displayed prose. Never infer a missing
  // position from the quote text or recompute a mixture threshold here.
  function tenseContext(record) {
    var tense = record.evidence.tense, context = tense?.context;
    if (!context || context.schema_version !== "tense-context/1" ||
        context.status !== "available" || !["lexical", "custom", "grammar"].includes(context.basis) ||
        !["all", "narration"].includes(context.scope) ||
        (context.basis === "grammar" ? context.scope !== tense.grammar?.scope : context.scope !== "all") ||
        !["none", "mixed", "switch", "mixed_switch"].includes(tense.trigger) ||
        (record.panel.dataset.tenseTrigger && record.panel.dataset.tenseTrigger !== tense.trigger) ||
        !["first", "chapter", "scene", "quote_block", "other", "same_region", "unavailable"].includes(context.adjacency) ||
        !["all", "none", "undetermined", null].includes(context.outside_mix) ||
        (context.criterion !== "minimum-2-share-1-of-4" && !(context.criterion === null && context.outside_mix === null)) ||
        !["present", "past", "both", null].includes(context.sensitive)) return null;
    for (var key of ["present", "past"]) {
      var layer = record.tense[key]?.value, counts = context[key];
      if (!layer || !counts || layer.count !== Number(record.panel.dataset[key === "present" ? "pre" : "pas"]) ||
          ![counts.outside, counts.inside, counts.uncertain].every(n => Number.isSafeInteger(n) && n >= 0) ||
          counts.inside + counts.outside + counts.uncertain !== layer.count) return null;
      var remaining = {...counts}, last = -1;
      for (var span of layer.spans) {
        if (span.count !== 1 || !Number.isSafeInteger(span.ordinal) || span.ordinal <= last ||
            span.ordinal >= layer.count) return null;
        last = span.ordinal;
        var position = cuePosition(span);
        if (!position || --remaining[position] < 0) return null;
      }
    }
    return context;
  }
  function cuePosition(span) {
    if (span.context_reason === "unclear_boundary" && !span.quotation_context) return "uncertain";
    if (span.quotation_context === "overlaps_quotation" &&
        ["crossing", "mixed_components"].includes(span.context_reason)) return "uncertain";
    if (span.context_reason) return null;
    if (span.quotation_context === "in_quotation") return "inside";
    if (span.quotation_context === "outside_quotation") return "outside";
    return null;
  }
  async function verifiedMatches(panel, key) {
    var record = await prepare(panel, key), layer = record.layers[key];
    if (!currentRecord(record) || panel.dataset.paragraphSha256 !== record.evidence.paragraph_sha256 ||
        layer?.value.status !== "available" || layer.spans.length !== paragraphEvidenceCount(panel.id, key)) return null;
    return layer.spans.map(({quote, start}) => ({quote, start}));
  }
  async function sentencePreview(panel) {
    return verifiedSentences(await prepare(panel, "asl"));
  }
  function verifiedSentences(record) {
    var panel = record.panel;
    function valid() {
      return currentRecord(record) && panel.dataset.paragraphSha256 === record.evidence.paragraph_sha256;
    }
    var layer = record.layers.asl;
    if (!valid() || layer?.value.status !== "available" || layer.value.kind !== "sentence" ||
        layer.spans.length < 2 || layer.spans.some(function(span, index, spans) {
          return span.count !== 1 || (index > 0 && span.start < spans[index - 1].end);
        })) return null;
    return {text:record.text, spans:layer.spans, valid:valid};
  }
  async function tenseEvidence(panel) {
    var record = await prepare(panel, null);
    if (!currentRecord(record) || panel.dataset.paragraphSha256 !== record.evidence.paragraph_sha256) return null;
    var context = tenseContext(record);
    var result = {context:context, trigger:record.evidence.tense?.trigger, generation:record.evidence};
    if (!context && record.evidence.tense?.context?.schema_version === "tense-context/1" &&
        record.evidence.tense.context.status === "unavailable") result.unavailable = record.evidence.tense.context.reason;
    ["present", "past"].forEach(function(key) {
      var layer = record.tense[key];
      if (layer) result[key] = {status:layer.value.status, count:layer.value.count,
        mapped_count:layer.value.mapped_count, cues:layer.spans.map(function(span, index) {
          var cue = {quote:span.quote, index:index};
          if (context) {
            var raw = layer.value.spans[index];
            cue.ordinal = raw.ordinal;
            cue.position = cuePosition(raw);
            cue.reason = raw.context_reason;
            if (context.basis !== "custom" && ["present_perfect", "past_perfect", "perfect", "passive", "progressive"].includes(raw.construction)) {
              cue.construction = raw.construction;
            }
          }
          return cue;
        })};
    });
    if (record.evidence.tense && record.evidence.tense.grammar &&
        record.evidence.tense.grammar.schema_version === "grammatical-tense/1") {
      var grammar = record.evidence.tense.grammar;
      if (Array.isArray(grammar.groups)) result.grammar = grammar;
    }
    return result;
  }
  function showTenseRange(panel, range, restoring, beforeReveal) {
    if (!range.getClientRects().length) return false;
    close(false); clearTense();
    if (!restoring) {
      // Include a mobile return bar, if needed, in the measured sticky height.
      beforeReveal?.();
      revealRange(panel, range);
    }
    tensePanel = panel;
    if (supported) CSS.highlights.set("lixity-tense-current", new Highlight(range));
    else if (!restoring) {
      var selection = window.getSelection(); selection.removeAllRanges();
      tenseSelection = range.cloneRange(); selection.addRange(tenseSelection);
    }
    return true;
  }
  async function revealTense(panel, key, index, current, restoring, beforeReveal) {
    var record = await prepare(panel, null), layer = record.tense[key];
    if (!currentRecord(record) || !layer || !Number.isSafeInteger(index) || index < 0 || index >= layer.spans.length ||
        (current && !current())) return false;
    return showTenseRange(panel, layer.spans[index].range, restoring, beforeReveal);
  }
  // Verify the exact text at the location supplied by the originating paragraph.
  // Looking up a neighbour must not fetch another batch or re-scan quotation marks.
  async function revealTenseAnchor(panel, target, anchor, current, beforeReveal) {
    var record = records.get(panel), entry = paragraphContent[target.id];
    if (!current() || !record || !currentRecord(record) || typeof entry?.[0] !== "string" ||
        !window.crypto?.subtle || !/^[a-f0-9]{64}$/.test(anchor.paragraph_sha256)) return false;
    renderParagraph(target, true);
    var text = entry[0], hash = await paragraphHash(text);
    if (!current() || !currentRecord(record) || !target.isConnected || paragraphContent[target.id]?.[0] !== text ||
        anchor.paragraph_sha256 !== hash || target.dataset.paragraphSha256 !== hash ||
        Number(target.dataset.start) !== anchor.start_line || Number(target.dataset.end) !== anchor.end_line) return false;
    var prose = paragraph(target);
    if (!prose || prose.textContent !== text || !text.length) return false;
    var offsets = LixityComponents.cpOffsets(text);
    var context = record.evidence.tense.context;
    var previous = anchor === context.previous && context.adjacency === "same_region";
    if (!previous && anchor !== context.opener) return false;
    var left = previous ? 0 : anchor.start, right = previous ? offsets.length - 1 : anchor.end;
    if (!Number.isSafeInteger(left) || !Number.isSafeInteger(right) ||
        left < 0 || left >= right || right >= offsets.length) return false;
    if (!previous && (right !== left + 1 || !/^\p{Quotation_Mark}$/u.test(text.slice(offsets[left], offsets[right])))) return false;
    return showTenseRange(target, LixityComponents.textRangeMap(prose)(offsets[left], offsets[right]), false, beforeReveal);
  }
  async function inspect(panel, trigger, point, focusOrigin, passageKey) {
    opening = null;
    if (!available()) return;
    var settleLayout = trigger && trigger.closest("#reader-inspector") && trigger.dataset.readerEvidenceParagraph === panel.id;
    if (!active() && window.LixityReader) {
      window.LixityReader.enableEvidence();
      settleLayout = true;
    }
    if (settleLayout) {
      var intent = {key:select.value, pinned:true, trigger:trigger || panel.querySelector(".reader-paragraph-actions")};
      opening = intent;
      // Settle the reader's queued passage/dock arrival before anchoring the card.
      await new Promise(function(resolve) {requestAnimationFrame(function() {requestAnimationFrame(resolve);});});
      if (opening !== intent || select.value !== intent.key) return;
      opening = null;
    }
    if (!active()) return;
    var verification = {key:select.value, pinned:true, trigger:trigger || panel.querySelector(".reader-paragraph-actions"),
      arrival:scrollPosition(passageScrollContainers(panel), trigger)};
    opening = verification;
    var serial = ++request, key = passageKey || select.value, record = await prepare(panel, key);
    // A revision target can depend on the same pending evidence batch.
    // Resolve it inside this request so later navigation still cancels the card.
    if (point instanceof Promise) point = await point;
    var inspectorTrigger = trigger && trigger.isConnected && trigger.closest("#reader-inspector") && trigger.dataset.readerEvidenceParagraph === panel.id &&
      panel.classList.contains("reader-inspector-target") && shown(trigger) &&
      panel.isConnected && panel.getClientRects().length && !panel.closest("[hidden]");
    if (serial !== request || opening !== verification || !active() || verification.key !== select.value ||
        (!shown(panel) && !inspectorTrigger) || records.get(panel) !== record) {
      if (opening === verification) opening = null;
      return;
    }
    opening = null;
    var layer = record.layers[key], index = -1;
    if (point && !record.error && point.hash === record.evidence.paragraph_sha256 && Number.isSafeInteger(point.offset) && layer) {
      index = layer.spans.findIndex(function(span) {return span.start <= point.offset && point.offset < span.end;});
      if (index < 0) index = layer.spans.findIndex(function(span) {return point.offset === span.end;});
    }
    var span = index >= 0 && layer.spans[index];
    var sourceRect = span && span.range.getClientRects()[0];
    var rangeVisible = sourceRect && sourceRect.bottom > 0 && sourceRect.top < innerHeight && sourceRect.right > 0 && sourceRect.left < innerWidth;
    card = {record:record, key:key, index:index >= 0 ? index : 0, pinned:true, trigger:focusOrigin || trigger || panel.querySelector(".reader-paragraph-actions"),
      rect:rangeVisible ? sourceRect : (trigger || panel).getBoundingClientRect(),
      arrival:scrollPosition(passageScrollContainers(panel), trigger)};
    paint(); host.querySelector("button").focus({preventScroll:true});
  }
  function hit(event) {
    var panel = event.target.closest(".ptext"), record = panel && records.get(panel);
    var layer = record && record.layers[select.value];
    if (!layer || !shown(panel)) return null;
    // A thousand word spans otherwise require a thousand layout rectangle reads
    // per pointer frame. Reuse only while actual prose geometry is unchanged.
    var bounds = record.prose.getBoundingClientRect();
    if (record.boundsLeft !== bounds.left || record.boundsTop !== bounds.top ||
        record.boundsWidth !== bounds.width || record.boundsHeight !== bounds.height) {
      record.boundsLeft = bounds.left; record.boundsTop = bounds.top;
      record.boundsWidth = bounds.width; record.boundsHeight = bounds.height;
      record.rects = new Map();
    }
    for (var index = 0; index < layer.spans.length; index++) {
      var range = layer.spans[index].range, boxes = record.rects.get(range);
      if (!boxes) {boxes = Array.from(range.getClientRects()); record.rects.set(range, boxes);}
      for (var rect of boxes) {
        if (event.clientX >= rect.left && event.clientX <= rect.right && event.clientY >= rect.top && event.clientY <= rect.bottom) {
          return {record:record, index:index, rect:rect, pointerX:event.clientX};
        }
      }
    }
    return null;
  }
  function sameMatch(previous, match) {
    return previous && previous.record === match.record && previous.index === match.index;
  }
  function showMatch(match, pinned) {
    candidate = null;
    // A delayed hover must not cover an open paragraph menu.
    if (!pinned && document.querySelector("#manuscript-context-menu:not([hidden])")) return;
    if (!enabled() || records.get(match.record.panel) !== match.record || !shown(match.record.panel) ||
        !window.getSelection().isCollapsed || (!pinned && card && card.pinned)) return;
    request++; card = Object.assign(match, {pinned:Boolean(pinned), trigger:match.record.panel.querySelector(".reader-paragraph-actions")});
    paint();
  }
  function scheduleMatch(match, pinned) {
    if (pinned) {
      clearTimeout(hoverTimer);
      showMatch(match, true);
    } else if (!sameMatch(candidate, match)) {
      clearTimeout(hoverTimer);
      candidate = match;
      hoverTimer = setTimeout(function() {showMatch(match, false);}, hoverDelayMs);
    } else {
      // The dwell may finish on a later line of the same sentence.
      candidate.rect = match.rect; candidate.pointerX = match.pointerX;
    }
  }
  function hover(event, pinned) {
    if (!enabled() || (card && card.pinned && !pinned) || !window.getSelection().isCollapsed) return;
    var match = hit(event);
    if (!match) {
      clearTimeout(hoverTimer); candidate = null;
      scheduleDismiss();
      return;
    }
    cancelDismiss();
    if (!pinned && sameMatch(card, match)) {
      clearTimeout(hoverTimer); candidate = null;
      if (card.rect.top !== match.rect.top || card.rect.left !== match.rect.left) {
        card.rect = match.rect; card.pointerX = match.pointerX; position(card.rect);
      }
      return;
    }
    scheduleMatch(match, pinned);
  }
  chapters.addEventListener("pointermove", function(event) {
    if (event.pointerType !== "mouse" || event.buttons) return;
    pointer = event;
    if (!hoverFrame) hoverFrame = requestAnimationFrame(function() {hoverFrame = 0; hover(pointer, false);});
  }, {passive:true});
  chapters.addEventListener("click", function(event) {
    if (!event.defaultPrevented && event.pointerType === "mouse" && event.detail === 1 &&
        event.target.closest(".ptext-inner > p") && !event.target.closest("a, button, .manuscript-claim-hit")) hover(event, true);
  });
  chapters.addEventListener("pointerleave", function(event) {
    cancelHover();
    if (!host.contains(event.relatedTarget)) scheduleDismiss();
  });
  chapters.addEventListener("pointerdown", function(event) {
    if (event.pointerType !== "touch") return;
    down = {id:event.pointerId, x:event.clientX, y:event.clientY, time:Date.now(), scroll:window.scrollY};
  }, {passive:true});
  chapters.addEventListener("pointerup", function(event) {
    var start = down; down = null;
    if (start && start.id === event.pointerId && Date.now() - start.time < 500 && window.scrollY === start.scroll &&
        Math.hypot(event.clientX - start.x, event.clientY - start.y) < 8 && window.getSelection().isCollapsed) {
      var tap = touchTap = {event:event, x:event.clientX, y:event.clientY, scrollX:scrollX, scrollY:scrollY};
      // Some environments suppress the compatibility click. A bounded fallback
      // still opens the card unless a later interaction cancels the request.
      touchFallback = setTimeout(function() {finishTouchTap(tap, true);}, 500);
    }
  }, {passive:true});
  function finishTouchTap(tap, fallback) {
    if (tap !== touchTap) return;
    cancelTouchTap();
    if (scrollX !== tap.scrollX || scrollY !== tap.scrollY) return;
    if (fallback) lateTouchClick = {x:tap.x, y:tap.y, until:Date.now() + 1500};
    hover(tap.event, true);
  }
  // Open only after the matching click has acquired its original target. A
  // frame after pointerup alone can precede touchend and retarget that click.
  document.addEventListener("click", function(event) {
    if (lateTouchClick) {
      var late = lateTouchClick; lateTouchClick = null;
      if (Date.now() <= late.until && event.detail !== 0 &&
          Math.hypot(event.clientX - late.x, event.clientY - late.y) < 8) {
        event.preventDefault(); event.stopImmediatePropagation(); return;
      }
    }
    var tap = touchTap;
    if (!tap || event.detail === 0) return;
    if (!chapters.contains(event.target) || Math.hypot(event.clientX - tap.x, event.clientY - tap.y) >= 8) {
      cancelTouchTap(); return;
    }
    clearTimeout(touchFallback); touchFallback = 0;
    requestAnimationFrame(function() {finishTouchTap(tap, false);});
  }, true);
  chapters.addEventListener("pointercancel", function() {down = null; cancelTouchTap();}, {passive:true});
  host.addEventListener("pointerenter", cancelDismiss);
  host.addEventListener("pointerleave", scheduleDismiss);
  host.addEventListener("focusin", function() {
    cancelDismiss();
    if (card) card.pinned = true;
  });
  function insideReviewComparison(target) {
    return target instanceof Element && target.closest("#manuscript-comparison.comparison-history[open]");
  }
  host.addEventListener("focusout", function(event) {
    if (event.relatedTarget && !host.contains(event.relatedTarget) && !insideReviewComparison(event.relatedTarget)) close(false);
  });
  document.addEventListener("pointerdown", function(event) {
    lateTouchClick = null; cancelTouchTap();
    if (!event.target.closest("[data-tense-return], .reader-tense-filter")) clearTense();
    if (!host.contains(event.target) && !insideReviewComparison(event.target)) close(false);
  }, {passive:true});
  document.addEventListener("focusin", function(event) {
    var dialog = event.target.closest("dialog[open]");
    if (dialog && !insideReviewComparison(dialog)) close(false);
  });
  window.addEventListener("keydown", function(event) {
    cancelTouchTap();
    if (event.key === "Escape") clearTense();
    if (opening && !event.defaultPrevented && !event.isComposing &&
        ["PageDown", "PageUp", "ArrowDown", "ArrowUp", "Home", "End", " "].includes(event.key) &&
        !event.target.isContentEditable && !event.target.closest("input, textarea, select")) close(false);
    if (event.key === "Escape" && (card || opening) && !insideReviewComparison(event.target)) {event.preventDefault(); event.stopImmediatePropagation(); close(true);}
  }, true);
  document.addEventListener("wheel", function(event) {if ((opening || touchTap) && !host.contains(event.target)) close(false);}, {passive:true});
  document.addEventListener("scroll", function(event) {
    if (host.contains(event.target) || insideReviewComparison(event.target)) return;
    down = null;
    if (!card && !opening && !touchTap && !candidate) return;
    var arrival = card && card.arrival || opening && opening.arrival;
    // Reader restoration emits scroll while an explicit opening settles. Actual
    // pointer, wheel, keyboard and state changes cancel that opening separately.
    if (!arrival || arrival.x !== scrollX || arrival.y !== scrollY || arrival.containers.some(function(item) {
      return item.node.scrollLeft !== item.x || item.node.scrollTop !== item.y;
    })) close(false, true);
  }, {passive:true, capture:true});
  window.addEventListener("resize", function() {close(false);}, {passive:true});
  document.addEventListener("visibilitychange", function() {if (document.hidden) {close(false); clearTense(); clearHighlight();} else schedule();});
  function changed() {
    epoch++; close(false); clearTense(); clearHighlight();
    if (supported) CSS.highlights.delete("lixity-review-return");
    schedule();
  }
  document.addEventListener("lixity:analysis-layer-change", changed);
  document.addEventListener("lixity:workbench-change", changed);
  document.addEventListener("lixity:viewchange", changed);
  new MutationObserver(clearTense).observe(document.body, {attributes:true,
    attributeFilter:["data-paragraph-evidence-view", "data-manuscript-source-sha256", "data-manuscript-project-token"]});
  if (toggle) toggle.addEventListener("change", changed);
  // A search/claim mark replaces text nodes. Invalidate their ranges, never the prose itself.
  new MutationObserver(function(mutations) {
    var dirty = new Set();
    mutations.forEach(function(mutation) {
      var element = mutation.target.nodeType === Node.ELEMENT_NODE ? mutation.target : mutation.target.parentElement;
      var panel = element && element.closest(".ptext");
      if (panel && (element.matches(".ptext-inner") || element.closest(".ptext-inner > p"))) dirty.add(panel);
    });
    dirty.forEach(function(panel) {records.delete(panel); if (tensePanel === panel) clearTense(); if (card && card.record.panel === panel) close(false);});
    if (Array.from(dirty).some(function(panel) {return visible.has(panel);})) {epoch++; clearHighlight(); schedule();}
  }).observe(chapters, {childList:true, subtree:true, characterData:true});
  var observer = new IntersectionObserver(function(entries) {
    var update = false;
    entries.forEach(function(entry) {
      var panel = entry.target;
      // A shared viewport edge has no visible prose. Track the transition to
      // positive area so moving within one paragraph never rebuilds its marks.
      var rect = entry.intersectionRect;
      if (entry.isIntersecting && rect.width > 0 && rect.height > 0) {
        if (!visible.has(panel)) {visible.add(panel); update = true;}
      } else if (visible.delete(panel)) update = true;
    });
    if (update) {epoch++; schedule();}
  }, {threshold:Number.EPSILON});
  chapters.querySelectorAll(".ptext").forEach(function(panel) {observer.observe(panel);});
  async function inspectSpan(panel, layerKey, spanIndex, options) {
    if (!panel || !panel.isConnected || !Number.isSafeInteger(spanIndex) || spanIndex < 0) return false;
    if (spanIndex >= paragraphEvidenceCount(panel.id, layerKey)) return false;
    var guided = options?.guided;
    if (guided && passageBlocker(panel)) return false;
    var serial = ++spanRequest;
    if (window.LixityWorkbench) {
      var wbState = LixityWorkbench.state();
      if (wbState.surface !== "document") {
        LixityWorkbench.dispatch({type:"surface", value:"document", analysisVisible:true});
      } else if (!wbState.analysisVisible) {
        LixityWorkbench.dispatch({type:"analysis", value:true});
      }
    }
    if (!guided) revealPassageScope(panel);
    if (typeof revealChapter === "function") revealChapter(panel);
    var chip = paragraphChips[panel.id];
    if (chip && typeof toggleParagraph === "function") toggleParagraph(chip, true, true);
    if (layerKey && select.value !== layerKey) {
      select.value = layerKey;
      select.dispatchEvent(new Event("change", {bubbles:true}));
    }
    if (!guided && toggle && !toggle.checked) {
      toggle.checked = true;
      toggle.dispatchEvent(new Event("change", {bubbles:true}));
    }
    // Give deferred chapters a layout pass before measuring the exact range.
    // Otherwise WebKit can adjust the scroll position after the card opens.
    if (guided && panel.closest(".live-workspace #chapters > .chapter")) {
      var bounds = panel.getBoundingClientRect();
      if (bounds.bottom < 0 || bounds.top > innerHeight) {
        panel.scrollIntoView({block:"center", behavior:"instant"});
      }
    }
    await new Promise(function(resolve) {requestAnimationFrame(function() {requestAnimationFrame(resolve);});});
    var record = await prepare(panel, layerKey), layer = record.layers[layerKey];
    if (serial !== spanRequest || !currentRecord(record) || select.value !== layerKey || !layer ||
        spanIndex >= layer.spans.length || passageBlocker(panel)) return false;
    request++;
    var idx = spanIndex;
    var span = layer.spans[idx];
    var containers = revealRange(panel, span.range);
    var sourceRect = span.range.getClientRects()[0];
    var preserveFocus = options && options.preserveFocus;
    var trigger = guided?.origin || preserveFocus && document.activeElement || panel.querySelector(".reader-paragraph-actions") || panel;
    card = {record:record, index:idx, pinned:true, trigger:trigger, guided:guided,
      rect:sourceRect || trigger.getBoundingClientRect(),
      arrival:scrollPosition(containers, trigger)};
    paint();
    var closeBtn = host.querySelector("button");
    if (closeBtn && !preserveFocus) closeBtn.focus({preventScroll:true});
    return true;
  }
  function highlightReturnedText(panel, offset, quote) {
    var prose = paragraph(panel);
    if (!prose || prose.textContent.slice(offset, offset + quote.length) !== quote) return;
    var range = LixityComponents.textRangeMap(prose)(offset, offset + quote.length);
    if (!range) return;
    revealRange(panel, range);
    if (supported) CSS.highlights.set("lixity-review-return", new Highlight(range));
  }
  function available() {
    var state = LixityWorkbench.state();
    return !document.hidden && state.view === "analysis" && state.surface === "document";
  }
  window.LixityAnalysisEvidence = {verifiedMatches, paragraphHash, sentencePreview:sentencePreview, inspect:inspect, inspectSpan:inspectSpan, available:available, highlightReturnedText:highlightReturnedText, tense:tenseEvidence, revealTense:revealTense, revealTenseAnchor:revealTenseAnchor,
    clearFilteredTense:clearFilteredTense, closeGuided:function() {spanRequest++; if (card?.guided) close(false);}};
  schedule();
})();
