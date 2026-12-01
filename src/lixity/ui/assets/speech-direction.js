/* Author-owned passage direction; prose is read-only and never sent by the browser. */
window.LixitySpeechDirection = function(parent, h) {
  "use strict";
  var view, profiles, selected, selectedPassage, dirty = false, pending = false, revision = 0, spans = [];
  var section = h.node("fieldset", parent, "settings-section speech-direction-section");
  h.node("legend", section, "", h.label("direction_title"));
  function updateControls() {
    var support = h.profileSupport(profiles && profiles[voice.value]);
    hint.textContent = h.label(support.direction === "model_interpreted" ? "direction_hint" : "direction_export_hint");
    style.closest("label").hidden = support.direction !== "model_interpreted";
    style.disabled = support.direction !== "model_interpreted";
    h.applyPauseBounds([before, after], support);
    prosody.update(support.prosody);
    spanKind.querySelector('option[value="breath"]').disabled = support.breaths === "unsupported";
    spanKind.querySelector('option[value="emphasis"]').disabled = support.emphasis === "unsupported";
    steering.hidden = !support.hidden_steering;
    updateSpanFields();
  }
  var source = h.node("div", section, "settings-grid");
  var passage = h.field(source, "direction_passage", "select");
  var entries = h.field(source, "direction_entries", "select");
  var text = h.field(section, "direction_text", "textarea"); text.readOnly = true; text.rows = 4;
  var selection = h.node("div", section, "row speech-direction-selection");
  var start = 0, end = null;
  var select = h.button(selection, "direction_selection", function() {
    start = Array.from(text.value.slice(0, text.selectionStart)).length;
    end = Array.from(text.value.slice(0, text.selectionEnd)).length;
    if (start === end) { start = 0; end = null; }
    changed(); showRange();
  });
  var range = h.node("p", selection, "ctl-note");
  range.id = "speech-direction-range";
  range.setAttribute("role", "status");
  select.setAttribute("aria-describedby", range.id);
  var clips = h.node("div", selection, "");
  function refreshClips() { h.markClips(clips, current()?.anchor, start, end, view?.direction_sha256); }
  var delivery = h.node("div", section, "settings-grid");
  var voice = h.field(delivery, "direction_profile", "select");
  var style = h.field(delivery, "direction_style", "select");
  h.options(style, [["", h.label("direction_custom")], ["energetic", h.label("direction_energetic")], ["emphasis", h.label("direction_emphasis")], ["calm", h.label("direction_calm")], ["tense", h.label("direction_tense")], ["whisper", h.label("direction_whisper")]], "");
  var readerNote = h.field(section, "reader_note", "textarea"); readerNote.maxLength = 2000;
  var instructions = h.field(section, "direction_instructions", "textarea"); instructions.maxLength = 2000;
  var hint = h.node("p", section, "ctl-note", h.label("direction_hint"));
  hint.id = "speech-direction-hint";
  instructions.setAttribute("aria-describedby", hint.id);
  delete instructions.dataset.help;
  var grid = h.node("div", section, "settings-grid");
  var before = h.field(grid, "direction_before", "number"), after = h.field(grid, "direction_after", "number");
  var prosody = h.createProsody(section, "direction-prosody-", changed, true);
  var spanDetails = h.node("details", section, "settings-section speech-direction-spans");
  h.node("summary", spanDetails, "", h.label("direction_spans_title"));
  var spanGrid = h.node("div", spanDetails, "settings-grid");
  var spanKind = h.field(spanGrid, "direction_span_kind", "select");
  h.options(spanKind, [["pause", h.label("direction_span_pause")], ["emphasis", h.label("direction_span_emphasis")], ["breath", h.label("direction_span_breath")]], "pause");
  var spanStart = h.field(spanGrid, "direction_span_start", "number");
  var spanEnd = h.field(spanGrid, "direction_span_end", "number");
  spanStart.min = spanEnd.min = "0"; spanStart.step = spanEnd.step = "1";
  var spanSeconds = h.field(spanGrid, "direction_span_seconds", "number");
  spanSeconds.min = "0.05"; spanSeconds.max = "10"; spanSeconds.step = "0.05"; spanSeconds.value = "0.4";
  var spanLevel = h.field(spanGrid, "direction_span_level", "select");
  h.options(spanLevel, [["moderate", h.label("direction_span_moderate")], ["strong", h.label("direction_span_strong")]], "moderate");
  var spanActions = h.node("div", spanDetails, "row");
  h.button(spanActions, "direction_span_selection", useSpanSelection);
  h.button(spanActions, "direction_span_add", addSpan);
  var spanRange = h.node("p", spanDetails, "ctl-note", h.label("direction_whole"));
  spanRange.id = "speech-direction-span-range"; spanRange.setAttribute("role", "status");
  var spanList = h.node("ul", spanDetails, "speech-direction-span-list");
  var spanHint = h.node("p", spanDetails, "ctl-note", h.label("direction_spans_hint"));
  spanHint.id = "speech-direction-spans-hint";
  spanStart.setAttribute("aria-describedby", spanHint.id); spanEnd.setAttribute("aria-describedby", spanHint.id);
  var steering = h.node("details", section, "settings-section speech-direction-steering");
  h.node("summary", steering, "", h.label("direction_steering_title"));
  var steeringGrid = h.node("div", steering, "settings-grid");
  var loud = h.field(steeringGrid, "direction_control_loud", "number");
  var arousal = h.field(steeringGrid, "direction_control_arousal", "number");
  var expressive = h.field(steeringGrid, "direction_control_expressive", "number");
  [loud, arousal, expressive].forEach(function(input) { input.step = "0.25"; });
  loud.min = arousal.min = "-2"; loud.max = arousal.max = "2";
  expressive.min = "0"; expressive.max = "2";
  var actions = h.node("div", section, "row");
  var save = h.button(actions, "direction_save", function() { mutate(false); });
  save.classList.add("primary");
  var remove = h.button(actions, "direction_remove", function() { mutate(true); });
  h.button(actions, "direction_discard", function() { loadEntry(); h.invalidate(); });
  var warning = h.node("details", section, "speech-stale-directions"); warning.hidden = true;
  function updateSpanFields() {
    var kind = spanKind.value, point = kind !== "emphasis";
    spanSeconds.closest("label").hidden = kind !== "pause";
    spanSeconds.disabled = kind !== "pause";
    spanLevel.closest("label").hidden = kind !== "emphasis";
    spanLevel.disabled = kind !== "emphasis";
    spanEnd.readOnly = point;
    if (point) spanEnd.value = spanStart.value;
  }
  function showSpanRange() {
    if (!spanStart.value || !spanEnd.value) { spanRange.textContent = h.label("direction_whole"); return; }
    var points = Array.from(text.value), start = Number(spanStart.value), end = Number(spanEnd.value);
    var snippet = points.slice(start, Math.min(end, start + 64)).join("").trim();
    spanRange.textContent = snippet ? snippet + (end > start + 64 ? "…" : "") : start + "–" + end;
  }
  function useSpanSelection() {
    if (!text.value) return;
    var start = Array.from(text.value.slice(0, text.selectionStart)).length;
    var end = Array.from(text.value.slice(0, text.selectionEnd)).length;
    if (spanKind.value !== "emphasis") end = start;
    spanStart.value = String(start); spanEnd.value = String(end);
    showSpanRange(); changed();
  }
  function renderSpans() {
    spanList.replaceChildren();
    spans.forEach(function(span, index) {
      var row = h.node("li", spanList, "speech-direction-span-row");
      var name = h.label("direction_span_" + span.kind);
      var detail = span.kind === "emphasis" ? span.start + "–" + span.end + " · " + h.label("direction_span_" + span.level)
        : String(span.at) + (span.kind === "pause" ? " · " + span.seconds + " s" : "");
      h.node("span", row, "", name + " · " + detail);
      h.button(row, "direction_span_remove", function() { spans.splice(index, 1); renderSpans(); changed(); });
    });
  }
  function addSpan() {
    var p = current(); if (!p) return;
    var support = h.profileSupport(profiles && voice.value), kind = spanKind.value;
    if ((kind === "breath" && support.breaths === "unsupported") || (kind === "emphasis" && support.emphasis === "unsupported")) {
      h.status(h.label("direction_span_unsupported")); return;
    }
    var start = Number(spanStart.value), end = Number(spanEnd.value), length = Array.from(p.text).length;
    if (!spanStart.value || !spanEnd.value || !Number.isInteger(start) || !Number.isInteger(end) || start < 0 || end > length) {
      h.status(h.label("direction_span_invalid")); return;
    }
    if (kind === "emphasis") {
      if (start >= end) { h.status(h.label("direction_span_invalid")); return; }
      if (spans.some(function(span) { return span.kind === "emphasis" && span.start === start && span.end === end; })) return;
      spans.push({kind:kind, start:start, end:end, level:spanLevel.value});
    } else {
      if (start !== end || start <= 0 || start >= length) { h.status(h.label("direction_span_invalid")); return;
      }
      if (spans.some(function(span) { return span.kind !== "emphasis" && span.at === start; })) return;
      if (kind === "pause") {
        var seconds = Number(spanSeconds.value);
        if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 10 || !spanSeconds.reportValidity()) {
          h.status(h.label("direction_span_invalid")); return;
        }
        spans.push({kind:kind, at:start, seconds:seconds});
      } else spans.push({kind:kind, at:start});
    }
    renderSpans(); changed();
  }
  function readControls() {
    if (!h.profileSupport(profiles && voice.value).hidden_steering) return {};
    var result = {};
    [[loud, "delivery.loud"], [arousal, "mood.arousal"], [expressive, "expressive.expressive"]].forEach(function(entry) {
      if (entry[0].value !== "") result[entry[1]] = Number(entry[0].value);
    });
    return result;
  }
  function changed() { dirty = true; h.invalidate(); h.status(h.label("direction_unsaved")); }
  function showRange() {
    refreshClips();
    if (!start && end == null) { range.textContent = h.label("direction_whole"); return; }
    var points = Array.from(text.value), limit = end == null ? points.length : end;
    var snippet = points.slice(start, Math.min(limit, start + 64)).join("").trim();
    range.textContent = snippet ? snippet + (limit > start + 64 ? "…" : "") : start + "–" + limit;
  }
  function current() { return view && view.passages.find(function(p) { return JSON.stringify(p.anchor) === passage.value; }); }
  function read() {
    var p = current(); if (!p) return null;
    if (![before, after, instructions, loud, arousal, expressive].every(function(el) { return el.reportValidity(); })) throw new Error(h.label("failed"));
    var result = {anchor:p.anchor, start:start, end:end, profile_id:voice.value || null,
      instructions:instructions.value.trim(), pause_before:before.value === "" ? 0 : Number(before.value),
      pause_after:after.value === "" ? null : Number(after.value)};
    if (readerNote.value.trim()) result.reader_note = readerNote.value.trim();
    var controls = prosody.read(); if (Object.keys(controls).length) result.prosody = controls;
    if (spans.length) result.spans = spans.map(function(span) { return Object.assign({}, span); });
    var steeringControls = readControls(); if (Object.keys(steeringControls).length) result.controls = steeringControls;
    return result;
  }
  function loadEntry() {
    var entry = view.directions.find(function(d) { return d.id === entries.value; });
    selected = entry || null; start = entry ? entry.start : 0; end = entry ? entry.end : null;
    h.options(voice, [["",h.label("direction_default")]].concat(Object.entries(profiles).map(function(p) { return [p[0],p[1].name]; })), entry && entry.profile_id || "", h.label("profile_unavailable"));
    readerNote.value = entry && entry.reader_note || "";
    instructions.value = entry && entry.instructions || "";
    prosody.load(entry && entry.prosody || {});
    before.value = entry ? entry.pause_before : 0; after.value = entry && entry.pause_after != null ? entry.pause_after : "";
    spans = (entry && entry.spans || []).map(function(span) { return Object.assign({}, span); });
    renderSpans();
    loud.value = entry && entry.controls && entry.controls["delivery.loud"] != null ? String(entry.controls["delivery.loud"]) : "";
    arousal.value = entry && entry.controls && entry.controls["mood.arousal"] != null ? String(entry.controls["mood.arousal"]) : "";
    expressive.value = entry && entry.controls && entry.controls["expressive.expressive"] != null ? String(entry.controls["expressive.expressive"]) : "";
    style.value = ""; dirty = false; remove.disabled = !entry || !h.current(); showRange(); updateControls();
  }
  function loadPassage() {
    selectedPassage = passage.value;
    var p = current(); text.value = p ? p.text : "";
    var values = view.directions.filter(function(d) { return p && JSON.stringify(d.anchor) === JSON.stringify(p.anchor); });
    h.options(entries, [["", h.label("direction_new")]].concat(values.map(function(d) { var summary = (d.reader_note || d.instructions).slice(0,50) || (d.spans && d.spans.length ? h.label("direction_spans_title") + " (" + d.spans.length + ")" : ""); return [d.id, d.start + "–" + (d.end == null ? Array.from(text.value).length : d.end) + " · " + summary]; })), "");
    loadEntry(); select.disabled = !p; save.disabled = !p || !h.current();
    if (p) h.selected(p);
  }
  passage.addEventListener("change", function() {
    if (dirty) { passage.value = selectedPassage; h.status(h.label("direction_switch_first")); return; }
    h.invalidate(); loadPassage();
  });
  entries.addEventListener("change", function() {
    if (dirty) { entries.value = selected ? selected.id : ""; h.status(h.label("direction_switch_first")); return; }
    h.invalidate(); loadEntry();
  });
  var chapter = document.getElementById("speech-chapter");
  if (chapter) chapter.addEventListener("change", function(event) {
    if (!dirty) return;
    var p = current();
    if (p) chapter.value = String(p.chapter);
    event.stopImmediatePropagation();
    h.status(h.label("direction_switch_first"));
  }, true);
  [voice,instructions,readerNote,before,after,spanStart,spanEnd,spanSeconds,spanLevel,loud,arousal,expressive].forEach(function(el) { el.addEventListener("input", function() { if (el === spanStart && spanKind.value !== "emphasis") spanEnd.value = spanStart.value; showSpanRange(); changed(); }); });
  [spanKind,loud,arousal,expressive].forEach(function(el) { el.addEventListener("change", changed); });
  spanKind.addEventListener("change", updateSpanFields);
  voice.addEventListener("change", updateControls);
  style.addEventListener("change", function() {
    var styles = {energetic:"Maintain the same voice and wording; read with engaged, forward-moving energy and clear articulation, without shouting.", emphasis:"Maintain the same voice and wording; emphasize the key words in this selected passage with restrained, intelligible stress.", calm:"Maintain the same voice; read calmly and clearly, with restrained expression.", tense:"Maintain the same voice; read with restrained tension and controlled urgency, without shouting.", whisper:"Maintain the same voice; whisper quietly while keeping every word intelligible."};
    if (styles[style.value]) { instructions.value = styles[style.value]; changed(); }
  });
  async function mutate(deleting) {
    if (pending) return;
    if (!h.current()) { h.status(h.label("direction_context_changed")); return; }
    var serial = revision;
    var chapterWasDisabled = chapter && chapter.disabled;
    try {
      var payload = Object.assign(h.tokens(), {expected_settings_sha256:view.settings_sha256, expected_direction_sha256:view.direction_sha256});
      if (deleting) { if (!selected) return; payload.remove_id = selected.id; }
      else { payload.direction = read(); if (selected) payload.replace_id = selected.id; }
      pending = true; section.disabled = true;
      if (chapter) chapter.disabled = true;
      var data = await h.request("speech-direction", payload);
      if (serial !== revision || !h.current()) return;
      pending = false; section.disabled = false;
      if (chapter) chapter.disabled = chapterWasDisabled;
      var anchor = passage.value; view = data.direction;
      open(view, anchor, profiles); h.invalidate(); h.status(h.label("direction_saved"));
    } catch (error) { if (serial === revision && h.current()) { h.status(error.message); save.disabled = !current(); remove.disabled = !selected; } }
    finally {
      if (serial === revision && h.current()) {
        pending = false; section.disabled = false;
        if (chapter) chapter.disabled = chapterWasDisabled;
      }
    }
  }
  function open(data, anchor, available) {
    ++revision; view = data; profiles = available; dirty = false; pending = false;
    section.disabled = false;
    h.options(voice, [["",h.label("direction_default")]].concat(Object.entries(profiles).map(function(p) { return [p[0],p[1].name]; })), "");
    h.options(passage, [["",h.label("direction_passage")]].concat(view.passages.map(function(p) { return [JSON.stringify(p.anchor), p.chapter + " · " + p.anchor.start_line + "–" + p.anchor.end_line + " · " + p.text.slice(0,65)]; })), typeof anchor === "string" ? anchor : anchor ? JSON.stringify(anchor) : "", h.label("passage_unavailable"));
    var stale = view.directions.filter(function(d) { return d.stale; });
    warning.replaceChildren();
    warning.hidden = !stale.length;
    if (stale.length) {
      h.node("summary", warning, "", h.label("direction_stale") + " (" + stale.length + ")");
      var list = h.node("ul", warning, "speech-stale-list");
      stale.forEach(function(d) {
        var row = h.node("li", list);
        h.node("span", row, "", d.anchor.start_line + "–" + d.anchor.end_line + " · " + d.instructions.slice(0,120));
        h.button(row, "direction_remove", function() { selected=d; mutate(true); });
      });
    }
    loadPassage();
  }
  function selectAnchor(anchor) {
    if (!view || dirty || pending) return false;
    var encoded = JSON.stringify(anchor);
    if (!view.passages.some(function(p) { return JSON.stringify(p.anchor) === encoded; })) return false;
    passage.value = encoded;
    loadPassage(); h.invalidate();
    return true;
  }
  return {section:section, refreshClips:refreshClips, open:open, selectAnchor:selectAnchor, updateCapabilities:updateControls, draft:function() { return dirty ? read() : null; },
    dirty:function() { return dirty; }, busy:function() { return pending; }, replacement:function() { return dirty && selected ? selected.id : null; },
    stale:function() { ++revision; pending = false; section.disabled = false; save.disabled = remove.disabled = true; if (chapter) chapter.disabled = true; },
    disable:function() { pending = false; section.disabled = true; if (chapter) chapter.disabled = false; }};
};
