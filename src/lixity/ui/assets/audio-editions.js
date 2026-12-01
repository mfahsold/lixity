/* Project-scoped listening editions share the studio's context, player controls and renderer. */
window.LixityAudioEditions = function(parent, host) {
  "use strict";
  var {dialog, fields, label, node, button, field, options, disclosure, tokens, url, request, context, render} = host;
  var editionState, editionSerial = 0, editionPlayer, editionStatus, editionTracks, editionSelect, recorder;
  function playEdition(ids) {
    var position = 0, bound = context();
    function next() {
      if (bound !== context() || !dialog.open || position >= ids.length) {
        editionPlayer.onended = null; return;
      }
      editionPlayer.src = url("audio-edition-take", {id:ids[position++]});
      editionPlayer.play().catch(function(error) { editionStatus.textContent = error.message; });
    }
    editionPlayer.onended = next;
    next();
  }
  async function nextEditionChapter(batch) {
    if (fields.chapter.disabled || !host.idle() || batch.opening !== host.opening() || batch.bound !== context() || !dialog.open) return;
    var state = await request("audio-editions");
    if (fields.chapter.disabled || !host.idle() || batch.opening !== host.opening() || batch.bound !== context() || !dialog.open || batch.edition !== editionSelect.value) return;
    var chosen = new Set(state.choices.filter(function(c) { return c.edition === batch.edition; }).map(function(c) { return c.slot; }));
    var chapter = state.chapters.find(function(c) { return !chosen.has(c.slot) && !batch.attempted.has(c.slot); });
    if (!chapter) { loadEdition(); return; }
    batch.attempted.add(chapter.slot);
    fields.chapter.value = String(chapter.chapter);
    await render("chapter", false, batch);
  }
  function mixControls(row, chapter, takes, active) {
    var eligible = takes.filter(t => t.fingerprint === chapter.fingerprint);
    if (!eligible.length) return;
    var box = node("details", row, "edition-section panel-disclosure");
    node("summary", box, "", label("edition_mix"));
    if (!editionState.can_mix) {
      node("p", box, "ctl-note", label("edition_mix_setup"));
      return;
    }
    function input(key, type, value) {
      var wrapper = node("label", box, "setting-field");
      node("span", wrapper, "", label(key));
      var control = node(type === "select" ? "select" : "input", wrapper, "ctl");
      if (type !== "select") { control.type = "number"; control.step = "any"; control.value = value; }
      return control;
    }
    var choices = eligible.map(t=>[t.id, "Take " + (takes.indexOf(t)+1) + " · " + label("edition_"+t.origin)]);
    var main = input("edition_mix_main","select"), gain = input("edition_mix_gain","number","0");
    options(main, choices, eligible.some(t=>t.id===active?.id) ? active.id : "");
    var overlay = input("edition_mix_layer","select"), layerGain = input("edition_mix_gain","number","-6");
    function layers() {
      options(overlay, [["","—"]].concat(choices.filter(c=>c[0]!==main.value)), "");
      layerGain.disabled = true;
    }
    layers(); main.addEventListener("change",layers);
    overlay.addEventListener("change",()=>{ layerGain.disabled = !overlay.value; });
    [gain,layerGain].forEach(el=>{ el.min = "-144"; el.max = "12"; el.required = true; });
    var start = input("edition_mix_start","number","0"), end = input("edition_mix_end","number","");
    start.min = end.min = "0"; start.required = true;
    var submit = button(box,"edition_mix_save",async function() {
      if (![gain,layerGain,start,end].every(el=>el.reportValidity())) return;
      var bound = context(), sequence = editionSerial;
      var tracks = [{take:main.value,gain_db:gain.valueAsNumber}];
      if (overlay.value) tracks.push({take:overlay.value,gain_db:layerGain.valueAsNumber});
      submit.disabled = true;
      try {
        var result = await request("audio-editions",Object.assign(tokens(),{action:"mix",slot:chapter.slot,tracks:tracks,
          start:start.valueAsNumber,end:end.value === "" ? null : end.valueAsNumber}));
        if (bound===context() && sequence===editionSerial && dialog.open) {
          await loadEdition();
          if (bound===context() && dialog.open) {
            editionStatus.textContent = label("state_completed") + " · " + label("edition_mixed");
            editionTracks.querySelector('[data-mix-result="' + result.mixed + '"]')?.focus();
          }
        }
      } catch (error) {
        if (bound===context() && sequence===editionSerial && dialog.open) editionStatus.textContent = error.message;
      } finally { submit.disabled = false; }
    });
  }
  function drawEdition() {
    var expanded = new Set(Array.from(editionTracks.querySelectorAll("details[open]"), row=>row.dataset.slot));
    editionTracks.replaceChildren();
    if (!editionState || !editionSelect.value) return;
    var choices = editionState.choices.filter(c=>c.edition === editionSelect.value);
    var revisions = new Map(choices.map(c=>[c.slot,c.revision]));
    var selected = new Map(choices.map(c=>[c.slot,c.take]));
    var ordered = editionState.chapters.map(function(chapter) { return selected.get(chapter.slot); });
    var actions = node("div", editionTracks, "row");
    var fill = button(actions, "edition_fill", function() {
      nextEditionChapter({edition:editionSelect.value, opening:host.opening(), profile:editionState.editions.find(function(e) { return e.id === editionSelect.value; }).profile, bound:context(), attempted:new Set()}).catch(function(error) { editionStatus.textContent = error.message; });
    });
    fill.disabled = !host.available() || ordered.every(Boolean);
    if (ordered.some(Boolean)) {
      var download = node("a", actions, "ctl", label("edition_download"));
      download.href = url("audio-edition-export", {id:editionSelect.value}); download.download = "edition.zip";
    }
    var currentSlots = new Set(editionState.chapters.map(function(c) { return c.slot; }));
    var bySlot = new Map(), orphaned = [];
    editionState.takes.forEach(function(take) {
      if (!currentSlots.has(take.slot)) orphaned.push(take);
      else {
        if (!bySlot.has(take.slot)) bySlot.set(take.slot, []);
        bySlot.get(take.slot).push(take);
      }
    });
    editionState.chapters.forEach(function(chapter, index) {
      var row = node("details", editionTracks, "edition-section panel-disclosure");
      row.dataset.slot = chapter.slot;
      var takes = bySlot.get(chapter.slot) || [];
      var active = takes.find(function(t) { return t.id === ordered[index]; });
      node("summary", row, "", chapter.chapter + " · " + chapter.title + " · " +
        (active ? active.duration.toFixed(1) + " s" + (active.fingerprint !== chapter.fingerprint ? " · " + label("edition_changed") : "") : label("edition_empty")));
      row.addEventListener("toggle", function populate() {
        if (!row.open) return;
        row.removeEventListener("toggle", populate);
        if (active) {
          var remaining = ordered.slice(index), missing = remaining.filter(id=>!id).length;
          var play = button(row, "edition_play", function() { playEdition(remaining.filter(Boolean)); });
          if (missing) play.append(" · " + label("edition_skip") + " (" + missing + ")");
        }
        function targetChapter() {
          if (fields.chapter.disabled) return false;
          fields.chapter.value = String(chapter.chapter);
          fields.chapter.dispatchEvent(new Event("change", {bubbles:true}));
          return true;
        }
        button(row, "edition_recorded", function() {
          if (targetChapter()) { recorder.open = true; recorder.querySelector("summary").focus(); }
        });
        button(row, "chapter_audio_import", function() {
          if (targetChapter()) {
            fields.chapter_audio_section.open = true;
            fields.chapter_audio_file.focus();
            fields.chapter_audio_file.click();
          }
        });
        mixControls(row, chapter, takes, active);
        takes.concat(orphaned).forEach(function(take, n) {
          var line = node("div", row, "row");
          node("span", line, "", "Take " + (n+1) + " · " + label("edition_" + take.origin) + " · " + take.duration.toFixed(1) + " s");
          var levels = take.recipes?.[0]?.levels;
          if (levels) {
            var values = [];
            if (Number.isFinite(levels.lufs)) values.push(levels.lufs.toFixed(1) + " LUFS");
            if (Number.isFinite(levels.true_peak_db)) values.push(levels.true_peak_db.toFixed(1) + " dBTP");
            if (values.length) node("span", line, "ctl-note", values.join(" · "));
          }
          button(line, "audit_listen", function() { playEdition([take.id]); });
          var select = button(line, currentSlots.has(take.slot) ? "edition_use" : "edition_reassign", function() {
            loadEdition({action:currentSlots.has(take.slot) ? "select" : "reassign", edition:editionSelect.value, slot:chapter.slot, take:take.id, expected:active?.id || null, expected_revision:revisions.get(chapter.slot) || 0});
          });
          if (take.origin === "mixed") select.dataset.mixResult = take.id;
          select.disabled = take.id === active?.id;
          select.setAttribute("aria-pressed", String(select.disabled));
        });
      });
      row.open = expanded.has(chapter.slot);
    });
  }
  async function loadEdition(change) {
    var sequence = ++editionSerial, bound = context(), selected = editionSelect.value;
    try {
      var state = await request("audio-editions", change ? Object.assign(tokens(), change) : null);
      if (sequence !== editionSerial || bound !== context() || !dialog.open) return;
      editionState = state;
      options(editionSelect, state.editions.map(function(e) { return [e.id,e.name + " · " + e.language]; }),
        state.created || (state.editions.some(function(e) { return e.id === selected; }) ? selected : state.editions[0]?.id));
      editionStatus.textContent = ""; drawEdition();
    } catch (error) {
      if (sequence !== editionSerial || !dialog.open || bound !== context()) return;
      if (change) await loadEdition();
      else { editionState = null; editionTracks.replaceChildren(); }
      editionStatus.textContent = error.message;
    }
  }
  function chapterRecorder(panel) {
    var box = node("details", panel, "edition-section panel-disclosure");
    node("summary", box, "", label("edition_recorded"));
    var note = node("p", box, "ctl-note"), session = null, pending = false;
    note.setAttribute("role","status");
    function selection() {
      var chapter = editionState?.chapters.find(function(c) { return c.chapter === Number(fields.chapter.value); });
      if (!chapter || !editionSelect.value) throw new Error(label("edition_select"));
      return Object.assign(tokens(), {slot:chapter.slot});
    }
    function call(bound, action, extra) {
      return request("chapter-recording", Object.assign({}, bound, {action:action}, extra));
    }
    function report(error) { note.textContent = error.message; }
    async function info() {
      if (!box.open || session || pending) return;
      try {
        var bound = selection(), result = await call(bound,"status");
        if (!session && box.open && bound.slot === selection().slot) note.textContent = result.duration.toFixed(1) + " s";
      } catch (error) { report(error); }
    }
    function send(s) {
      if (!s.count || s.error) return;
      var data = window.LixityAudioTake.encodeWav(s.chunks,s.count,24000).subarray(44);
      s.chunks = []; s.count = 0; s.queued++;
      s.writes = s.writes.then(async function() {
        if (s.error) return;
        var pieces = [];
        for (var i=0;i<data.length;i+=8192) pieces.push(String.fromCharCode.apply(null,data.subarray(i,i+8192)));
        var result = await call(s.bound,"append",{offset:s.offset,chunk:btoa(pieces.join(""))});
        s.offset = result.bytes;
        note.textContent = result.duration.toFixed(1) + " s";
      }).catch(function(error) { s.error = error; stop(); }).finally(function() { s.queued--; });
    }
    async function stop() {
      var s = session;
      if (!s || s.stopping) return;
      s.stopping = true;
      if (s.capture) s.capture.close();
      if (s.stream) s.stream.getTracks().forEach(function(t) { t.stop(); });
      if (s.audio) s.audio.close().catch(function() {});
      send(s); await s.writes;
      session = null; fields.chapter.disabled = false;
      if (s.error) report(s.error);
    }
    async function start() {
      if (session || pending) return;
      pending = true;
      try {
        var bound = selection(), state = await call(bound,"status");
        if (!box.open || !dialog.open || bound.slot !== selection().slot) return;
        var s = {bound:bound, offset:state.bytes, chunks:[], count:0, queued:0, writes:Promise.resolve()};
        session = s; fields.chapter.disabled = true;
        s.audio = new AudioContext({sampleRate:24000});
        if (s.audio.sampleRate !== 24000) throw new Error(label("mic_unavailable"));
        await s.audio.resume();
        var stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}});
        if (session !== s || s.stopping) { stream.getTracks().forEach(function(t) { t.stop(); }); return; }
        s.stream = stream;
        var capture = await window.LixityAudioTake.openPcmCapture(s.audio,function(samples) {
          if (s.stopping) return;
          s.chunks.push(samples); s.count += samples.length;
          if (s.count >= 48000) send(s);
          if (s.queued >= 4) stop();
        },function() { stop(); });
        if (session !== s || s.stopping) { capture.close(); return; }
        s.capture = capture; capture.connect(s.audio.createMediaStreamSource(stream));
        stream.getAudioTracks()[0].addEventListener("ended",stop);
        note.textContent = label("record_running");
      } catch (error) { await stop(); report(error); }
      finally { pending = false; }
    }
    button(box,"record_start",start);
    button(box,"record_stop",stop);
    async function finish(action) {
      if (session || pending) return;
      pending = true;
      try {
        var bound = selection(), state = await call(bound,"status");
        if (!state.bytes || (action === "discard" && !window.confirm(label("take_discard")))) return;
        await call(bound,action,{offset:state.bytes});
        note.textContent = "0 s"; await loadEdition();
      } catch (error) { report(error); }
      finally { pending = false; }
    }
    button(box,"edition_save_take",function() { finish("save"); });
    button(box,"take_discard",function() { finish("discard"); }).dataset.speechAction = "edition_discard_take";
    box.addEventListener("toggle",function() { if (box.open) info(); else stop(); });
    fields.chapter.addEventListener("change",info);
    dialog.addEventListener("close",stop);
    panel.addEventListener("toggle",function() { if (!panel.open) stop(); });
    document.addEventListener("visibilitychange",function() { if (document.hidden && session) stop(); });
    return box;
  }
  function buildEditions(parent) {
    var panel = disclosure(parent, "editions", "headphones", "speech-editions");
    editionSelect = field(panel, "edition_select", "select");
    editionSelect.addEventListener("change", drawEdition);
    var create = node("details", panel, "edition-section panel-disclosure"); node("summary", create, "", label("edition_create"));
    var name = field(create, "edition_name", "text"), language = field(create, "edition_language", "text");
    name.maxLength = 120; language.maxLength = 48; language.value = document.documentElement.lang || "en";
    var preview = node("p",create,"ctl-note");
    button(create,"edition_preview",async function() {
      var bound = context();
      try {
        var result = await request("audio-editions",Object.assign(tokens(),{action:"preview"}));
        if (bound === context()) preview.textContent = result.entries.map(function(entry) {
          return entry.chapter + " · " + label("edition_" + entry.status) + (entry.reason ? " · " + entry.reason : "");
        }).join(" / ") || label("chapter_audio_missing");
      } catch (error) { preview.textContent = error.message; }
    });
    var include = field(create, "edition_include", "checkbox"); include.checked = true;
    button(create, "edition_create", function() { loadEdition({action:"create", name:name.value, language:language.value, import_current:include.checked}); });
    button(create, "edition_copy", function() {
      if (editionSelect.value) loadEdition({action:"create", name:name.value, language:language.value, duplicate:editionSelect.value});
    });
    editionStatus = node("p", panel, "ctl-note"); editionStatus.setAttribute("role","status");
    editionPlayer = node("audio", panel, "media-player"); editionPlayer.controls = true;
    editionTracks = node("div", panel);
    recorder = chapterRecorder(panel);
    panel.addEventListener("toggle", function() {
      if (panel.open) loadEdition(); else { editionPlayer.pause(); editionPlayer.onended = null; }
    });
    dialog.addEventListener("close", function() {
      ++editionSerial; editionPlayer.pause(); editionPlayer.removeAttribute("src"); editionPlayer.load();
      editionPlayer.onended = null; editionState = null; panel.open = false; editionTracks.replaceChildren(); editionSelect.replaceChildren();
    });
    return panel;
  }
  return {panel:buildEditions(parent), refresh:loadEdition, advance:nextEditionChapter};
};
