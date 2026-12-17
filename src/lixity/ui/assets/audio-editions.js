/* Project-scoped listening editions share the studio's context, player controls and renderer. */
window.LixityAudioEditions = function(parent, host) {
  "use strict";
  var {dialog, fields, label, node, button, field, options, disclosure, tokens, url, request, context, render} = host;
  var editionState, editionSerial = 0, editionPlayer, editionStatus, editionTracks, editionSelect, recorder, latestTake;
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
      node("span", wrapper, "form-label", label(key));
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
    var timing = node("p", box, "ctl-note");
    function range() {
      var duration = Math.max(...eligible.filter(t=>t.id===main.value || t.id===overlay.value).map(t=>t.duration));
      var last = end.value === "" ? duration : end.valueAsNumber;
      timing.textContent = (overlay.value ? label("edition_overlay") + " · " : "") +
        (start.valueAsNumber >= 0 && last <= duration && last > start.valueAsNumber ?
          start.valueAsNumber.toFixed(2) + "–" + last.toFixed(2) + " s · " + (last-start.valueAsNumber).toFixed(2) + " s" : "—");
    }
    [start,end,main,overlay].forEach(el=>el.addEventListener("input",range)); range();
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
            button(editionStatus, "edition_listen_mix", ()=>playEdition([result.mixed])).focus();
          }
        }
      } catch (error) {
        if (bound===context() && sequence===editionSerial && dialog.open) editionStatus.textContent = error.message;
      } finally { submit.disabled = false; }
    });
  }
  function drawEdition() {
    var expanded = new Set(Array.from(editionTracks.querySelectorAll("details[open]"), row=>row.dataset.slot));
    if (recorder && editionTracks.contains(recorder)) { recorder.open = false; editionTracks.after(recorder); }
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
      var summary = node("summary", row, "edition-chapter-summary");
      node("span", summary, "section-heading", chapter.chapter + " · " + chapter.title);
      if (active) {
        node("strong", summary, "decision-status", label("edition_current") + " · Take " + (takes.indexOf(active) + 1));
        if (active.fingerprint !== chapter.fingerprint) node("strong", summary, "decision-status", label("edition_changed"));
        node("span", summary, "ctl-note", label("edition_" + active.origin) + " · " + active.duration.toFixed(1) + " s");
      } else {
        node("span", summary, "ctl-note", label("edition_empty"));
      }
      row.addEventListener("toggle", function populate() {
        if (!row.open) return;
        row.removeEventListener("toggle", populate);
        var chapterActions = node("div", row, "row");
        if (active) {
          var remaining = ordered.slice(index), missing = remaining.filter(id=>!id).length;
          var play = button(chapterActions, "edition_play", function() { playEdition(remaining.filter(Boolean)); });
          if (missing) play.append(" · " + label("edition_skip") + " (" + missing + ")");
        }
        function targetChapter() {
          if (fields.chapter.disabled) return false;
          fields.chapter.value = String(chapter.chapter);
          fields.chapter.dispatchEvent(new Event("change", {bubbles:true}));
          return true;
        }
        button(chapterActions, "edition_recorded", function() {
          if (targetChapter()) {
            row.append(recorder); recorder.open = true; recorder.querySelector("summary").focus();
          }
        });
        button(chapterActions, "chapter_audio_import", function() {
          if (targetChapter()) {
            fields.chapter_audio_section.open = true;
            fields.chapter_audio_file.focus();
            fields.chapter_audio_file.click();
          }
        });
        if (takes.length > 1) {
          var compare = node("details",row,"edition-section panel-disclosure");
          node("summary",compare,"",label("edition_compare"));
          var choices = takes.map((t,i)=>[t.id,"Take "+(i+1)+" · "+label("edition_"+t.origin)]);
          ["A","B"].forEach(function(side,i) {
            var line = node("div",compare,"row"), select = node("select",line,"ctl");
            select.setAttribute("aria-label",side);
            options(select,choices,choices[i][0]);
            var play = node("button",line,"ctl",side+" · "+label("audit_listen"));
            play.type = "button"; play.onclick = ()=>playEdition([select.value]);
          });
        }
        takes.concat(orphaned).forEach(function(take, n) {
          var line = node("div", row, "row");
          node(take.id === active?.id ? "strong" : "span", line, "", "Take " + (n+1) + " · " + label("edition_" + take.origin));
          button(line, "audit_listen", function() { playEdition([take.id]); });
          var select = button(line, currentSlots.has(take.slot) ? "edition_use" : "edition_reassign", function() {
            loadEdition({action:currentSlots.has(take.slot) ? "select" : "reassign", edition:editionSelect.value, slot:chapter.slot, take:take.id, expected:active?.id || null, expected_revision:revisions.get(chapter.slot) || 0});
          });
          if (take.origin === "mixed") select.dataset.mixResult = take.id;
          select.disabled = take.id === active?.id;
          select.setAttribute("aria-pressed", String(select.disabled));
          node("span", line, "ctl-note", take.duration.toFixed(1) + " s");
          var levels = take.recipes?.[0]?.levels;
          if (levels) {
            var values = [];
            if (Number.isFinite(levels.lufs)) values.push(levels.lufs.toFixed(1) + " LUFS");
            if (Number.isFinite(levels.true_peak_db)) values.push(levels.true_peak_db.toFixed(1) + " dBTP");
            if (values.length) node("span", line, "ctl-note", values.join(" · "));
          }
          if (take.id === latestTake) { latestTake = null; select.focus(); }
        });
        mixControls(row, chapter, takes, active);
      });
      row.addEventListener("toggle",()=>{ if (!row.open && row.contains(recorder)) recorder.open = false; });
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
      var returnToChapter = change?.slot && editionTracks.contains(document.activeElement);
      editionStatus.textContent = ""; drawEdition();
      if (returnToChapter) {
        var row = Array.from(editionTracks.querySelectorAll("details[data-slot]")).find(el => el.dataset.slot === change.slot);
        if (row) row.querySelector("summary").focus();
      }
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
    var inputLabel = node("label",box,"setting-field");
    node("span",inputLabel,"form-label",label("microphone_device"));
    var input = node("select",inputLabel,"ctl"), explicitInput = "", pinned = "", preferred = "", mediaUrl = "", revision = 0;
    var meter = node("meter",box); meter.min = -60; meter.max = 0; meter.low = -13; meter.high = -7; meter.optimum = -10;
    meter.value = -60; meter.hidden = true; meter.setAttribute("aria-label",label("microphone_calibrate"));
    var review = node("audio",box,"media-player"); review.controls = true; review.hidden = true;
    function clearReview() {
      ++revision; review.pause(); review.removeAttribute("src"); review.load(); review.hidden = true;
      if (mediaUrl) URL.revokeObjectURL(mediaUrl); mediaUrl = "";
    }
    function offer(blob) {
      clearReview(); mediaUrl = URL.createObjectURL(blob); review.src = mediaUrl; review.hidden = false;
    }
    async function devices() {
      var list = (await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==="audioinput" && d.deviceId && d.deviceId!=="default" && d.deviceId!=="communications");
      var named = host.microphoneName();
      if (preferred !== named) { preferred = named; pinned = explicitInput = ""; }
      var required = explicitInput || pinned;
      var matches = list.filter(d=>d.label===named && d.deviceId!=="default");
      if (!required && named && matches.length===1) required = matches[0].deviceId;
      input.replaceChildren(new Option(named || label("edition_system_input"),""));
      list.forEach(d=>input.add(new Option(d.label || label("microphone_device"),d.deviceId)));
      if (required && !list.some(d=>d.deviceId===required)) {
        input.add(new Option(label("edition_input_missing"),required)); input.value = required;
        throw Error(label("edition_input_missing"));
      }
      input.value = required;
      return required;
    }
    function controls() {
      record.disabled = probeButton.disabled = pending || Boolean(session);
      stopButton.disabled = !session || session.stopping;
      saveButton.disabled = discardButton.disabled = pending || Boolean(session) || listen.hidden;
      listen.disabled = pending || Boolean(session);
    }
    input.onchange = function() { explicitInput = input.value; pinned = ""; clearReview(); note.textContent = ""; };
    var recordingActions = node("div", box, "row");
    var listen = button(recordingActions,"edition_listen_draft",async function() {
      var bound = selection(), expected = ++revision;
      try {
        var state = await call(bound,"status");
        var response = await window.LixityComponents.request(url("chapter-recording"),{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify(Object.assign({},bound,{action:"preview",offset:state.bytes}))});
        if (!response.ok) throw Error((await response.json()).message);
        var blob = await response.blob();
        if (revision===expected && box.open && dialog.open && bound.slot===selection().slot) {
          offer(blob); await review.play();
        }
      } catch(error) { if (expected===revision) report(error); }
    });
    listen.hidden = true;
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
        if (!session && box.open && dialog.open && editionState && bound.slot === selection().slot) {
          note.textContent = fields.chapter.selectedOptions[0].textContent + " · " + result.duration.toFixed(1) + " s";
          listen.hidden = !result.bytes;
          record.textContent = label(result.bytes ? "edition_append" : "record_start"); controls();
        }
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
      s.stopping = true; clearTimeout(s.timer);
      if (s.capture) s.capture.close();
      if (s.stream) s.stream.getTracks().forEach(function(t) { t.stop(); });
      if (s.audio) void window.LixityAudioTake.closeCaptureContext(s.audio);
      if (!s.probe) send(s); await s.writes;
      session = null; fields.chapter.disabled = false;
      input.disabled = false; meter.hidden = true; controls();
      if (!s.probe && box.open && dialog.open) await info();
      if (s.probe && s.count && box.open && dialog.open && !s.error) {
        offer(new Blob([window.LixityAudioTake.encodeWav(s.chunks,s.count,24000)],{type:"audio/wav"}));
        var peak = 20*Math.log10(s.peak);
        note.textContent = label("edition_last_probe")+" · "+s.name+" · "+(s.peak ?
          peak.toFixed(1)+" dBFS · "+(peak < -13 ? (-13-peak).toFixed(1)+" dB "+label("edition_below_target") :
          label(peak > -7 ? "microphone_check_too_hot":"microphone_check_calibrated")) : label("microphone_check_silent"))+
          (s.clips ? " · "+label("edition_clip")+": "+s.clips : "");
      }
      if (s.error) report(s.error);
    }
    async function start(probe) {
      if (session || pending) return;
      pending = true; controls();
      try {
        var bound = selection(), state = await call(bound,"status");
        if (!box.open || !dialog.open || bound.project_token !== tokens().project_token || bound.source_sha256 !== tokens().source_sha256 || bound.slot !== selection().slot) return;
        var s = {bound:bound, probe:probe, peak:0, clips:0, offset:state.bytes, chunks:[], count:0, queued:0, writes:Promise.resolve()};
        session = s; fields.chapter.disabled = input.disabled = true; clearReview();
        s.audio = new AudioContext({sampleRate:24000});
        if (s.audio.sampleRate !== 24000) throw new Error(label("mic_unavailable"));
        await s.audio.resume();
        var device = await devices();
        if (session !== s || s.stopping) return;
        var stream = await navigator.mediaDevices.getUserMedia({audio:Object.assign({channelCount:1},device ? {deviceId:{exact:device}} : {})});
        if (session !== s || s.stopping) { stream.getTracks().forEach(function(t) { t.stop(); }); return; }
        s.stream = stream;
        var track = stream.getAudioTracks()[0], actual = track.getSettings().deviceId;
        if (!device && (preferred || !actual || actual === "default" || actual === "communications")) {
          // Permission may reveal device labels only after the first stream opens.
          var available = (await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==="audioinput" &&
            d.deviceId && !["default","communications"].includes(d.deviceId) && d.label===(preferred || track.label));
          if (available.length !== 1) throw Error(label("edition_input_missing"));
          device = available[0].deviceId;
          if (session !== s || s.stopping) return;
          if (device !== actual) {
            stream.getTracks().forEach(t=>t.stop());
            stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,deviceId:{exact:device}}});
            if (session !== s || s.stopping) { stream.getTracks().forEach(t=>t.stop()); return; }
            s.stream = stream; track = stream.getAudioTracks()[0]; actual = track.getSettings().deviceId;
          }
        }
        if (!actual || (device && device !== actual)) throw Error(label("edition_input_missing"));
        pinned = actual;
        if (session !== s || s.stopping) return;
        s.name = track.label || input.selectedOptions[0]?.textContent || label("microphone_device");
        meter.hidden = false; meter.value = -60;
        if (probe) s.timer = setTimeout(()=>stop(),4000);
        var capture = await window.LixityAudioTake.openPcmCapture(s.audio,function(samples) {
          if (s.stopping) return;
          var peak = 0;
          for (var sample of samples) { peak = Math.max(peak,Math.abs(sample)); if (Math.abs(sample)>=.995) s.clips++; }
          s.peak = Math.max(s.peak,peak); meter.value = peak ? 20*Math.log10(peak) : -60;
          s.chunks.push(samples); s.count += samples.length;
          if (probe) {
            note.textContent = s.name+" · "+Math.max(0,4-Math.floor(s.count/24000))+" s · −13…−7 dBFS";
            if (s.count >= 96000) stop();
            return;
          }
          if (s.count >= 48000) send(s);
          if (s.queued >= 4) stop();
        },function() { s.error = new Error(label("mic_unavailable")); stop(); });
        if (session !== s || s.stopping) { capture.close(); return; }
        s.capture = capture; capture.connect(s.audio.createMediaStreamSource(stream));
        track.addEventListener("ended",function() {
          s.error = new Error(label("edition_input_missing")); stop();
        },{once:true});
        note.textContent = s.name+" · "+label(probe ? "microphone_calib_native_prep" : "record_running");
      } catch (error) { await stop(); report(error); }
      finally { pending = false; controls(); }
    }
    var probeButton = button(recordingActions,"microphone_calibrate",()=>start(true)); probeButton.dataset.speechAction = "edition_probe";
    var record = button(recordingActions,"record_start",()=>start(false));
    var stopButton = button(recordingActions,"record_stop",stop);
    async function finish(action) {
      if (session || pending) return;
      pending = true; controls();
      try {
        var bound = selection(), state = await call(bound,"status");
        if (!state.bytes || (action === "discard" && !window.confirm(label("take_discard")))) return;
        var result = await call(bound,action,{offset:state.bytes}); clearReview(); listen.hidden = true;
        record.textContent = label("record_start"); latestTake = result.take || null;
        note.textContent = "0 s"; await loadEdition();
        if (result.take && dialog.open && bound.project_token===tokens().project_token) {
          editionStatus.textContent = label("edition_recorded")+" · "+label("state_completed");
          button(editionStatus,"audit_listen",()=>playEdition([result.take]));
        }
      } catch (error) { report(error); }
      finally { pending = false; controls(); }
    }
    var saveButton = button(recordingActions,"edition_save_take",function() { finish("save"); });
    var discardButton = button(recordingActions,"take_discard",function() { finish("discard"); });
    discardButton.dataset.speechAction = "edition_discard_take"; controls();
    navigator.mediaDevices?.addEventListener("devicechange",function() {
      if (box.open && !session && dialog.open) devices().catch(report);
    });
    box.addEventListener("toggle",function() { if (box.open) { info(); devices().catch(report); } else { clearReview(); stop(); } });
    fields.chapter.addEventListener("change",()=>{clearReview(); info();});
    dialog.addEventListener("close",()=>{clearReview(); stop();});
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
    name.maxLength = 120; language.maxLength = 48; language.value = document.getElementById("set-language")?.value || document.documentElement.lang || "en";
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
    var createActions = node("div", create, "row");
    button(createActions, "edition_create", function() { loadEdition({action:"create", name:name.value, language:language.value, import_current:include.checked}); });
    button(createActions, "edition_copy", function() {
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
