/* Speech studio module: jobs. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.jobs = function(S) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
  function microphoneMixer() {
    var mic = S.microphoneState, info = mic && mic.gainInfo;
    var device = mic && mic.devices.find(function(item) { return item.id === fields.microphone_device.value; });
    if (!info || !device || info.card == null || !info.control ||
        ![device.card, device.cardId].some(function(card) { return card != null && String(card) === String(info.card); }) ||
        !Number.isInteger(mic.gain) || !Number.isInteger(info.min) || !Number.isInteger(info.max) ||
        info.max <= info.min ||
        mic.gain < info.min || mic.gain > info.max) return null;
    return info;
  }
  function nativeMicrophoneInventory() {
    var capture = window.lixityDesktop?.audioCapture;
    return typeof capture?.listDevices === "function" ? capture : null;
  }
  function microphoneControls() {
    var mixer = S.microphoneMixer(), unavailable = S.microphoneBusy || S.microphoneRefreshing;
    fields.microphone_refresh.disabled = unavailable;
    fields.microphone_device.disabled = unavailable || fields.microphone_device.options.length <= 1;
    fields.microphone_gain.disabled = fields.microphone_gain_range.disabled = fields.microphone_set_btn.disabled = unavailable || mixer?.writable !== true;
    fields.microphone_calib_btn.disabled = unavailable || !fields.microphone_device.value;
  }
  function showMicrophoneGain() {
    window.LixityComponents.setStatus(fields.microphone_gain_status, "");
    window.LixityComponents.setStatus(fields.microphone_check_status, "");
    fields.microphone_gain.removeAttribute("aria-invalid");
    var info = S.microphoneMixer(), hasDevice = Boolean(fields.microphone_device.value);
    fields.microphone_gain_field.hidden = !hasDevice || Boolean(S.nativeMicrophoneInventory());
    fields.microphone_gain.hidden = !info;
    fields.microphone_set_btn.hidden = info?.writable !== true;
    fields.microphone_gain.value = fields.microphone_gain_range.value = info ? String(S.microphoneState.gain) : "";
    fields.microphone_gain_range.hidden = !info;
    fields.microphone_gain_info.textContent = label("microphone_gain_unknown");
    if (info) {
      [fields.microphone_gain, fields.microphone_gain_range].forEach(function(input) {
        input.min = String(info.min); input.max = String(info.max);
        input.value = String(S.microphoneState.gain);
      });
      fields.microphone_gain_info.textContent = uiFormat("speech_microphone_gain_limits", {minimum:info.min, maximum:info.max}) +
        (Number.isFinite(info.db) ? " · " + (info.db >= 0 ? "+" : "") + info.db.toFixed(1) + " dB" : "") +
        (info.writable !== true ? " · " + label("microphone_gain_read_only") : "");
    }
    fields.microphone_calib_result.replaceChildren();
    S.microphoneControls();
  }
  function browserMicrophoneState(mic) {
    return {
      devices: (mic?.devices || []).map(function(device) {
        return {id:device.alsa_id, label:device.alsa_id === "default" ? label("microphone_default_input") : device.label,
          card:device.card, cardId:device.card_id};
      }),
      defaultDevice: mic?.default_device, gain: mic?.current_gain, gainInfo: mic?.gain_info
    };
  }
  function populateMicrophone(mic) {
    S.microphoneState = mic;
    var devices = mic?.devices || [], select = fields.microphone_device;
    if (mic && !devices.some(function(device) { return device.id === S.preferredMicrophone; })) {
      S.preferredMicrophone = "";
    }
    var selected = S.preferredMicrophone || mic?.defaultDevice;
    var choices = devices.map(function(device) {
      var name = device.is_default ? uiFormat("speech_microphone_system_default", {device:device.label}) : device.label;
      return new Option(name, device.id);
    });
    select.replaceChildren(...choices);
    if (devices.some(function(device) { return device.id === selected; })) select.value = selected;
    fields.microphone_choice.hidden = choices.length < 2;
    fields.microphone_current.hidden = choices.length !== 1;
    fields.microphone_current_name.textContent = choices.length === 1 ? choices[0].textContent : "";
    fields.microphone_scope.hidden = !choices.length;
    S.showMicrophoneGain();
  }
  function microphoneInventoryStatus(key) {
    fields.microphone_inventory_status.textContent = key ? label(key) : "";
  }
  async function refreshMicrophone() {
    if (S.microphoneRefreshing || S.microphoneBusy || !S.dialog.open) return;
    var sequence = S.openSequence, capture = S.nativeMicrophoneInventory();
    function current() { return sequence === S.openSequence && S.dialog.open && context() === S.openedContext; }
    S.microphoneRefreshing = true;
    S.microphoneInventoryStatus("microphone_looking");
    S.microphoneControls();
    try {
      var mic;
      if (capture) {
        var devices = await capture.listDevices();
        if (!Array.isArray(devices)) throw new Error("Invalid native microphone inventory");
        var systemDefault = devices.find(function(device) { return device.is_default; });
        mic = {devices:devices, defaultDevice:systemDefault?.id};
      } else {
        mic = S.browserMicrophoneState(await request("audio-microphone", {
          action:"status", ...(S.preferredMicrophone ? {device:S.preferredMicrophone} : {})
        }));
      }
      if (!current()) return;
      S.populateMicrophone(mic);
      S.microphoneInventoryStatus(mic.devices.length ? "" : "microphone_empty");
    } catch (_) {
      if (!current()) return;
      S.populateMicrophone(null);
      S.microphoneInventoryStatus("microphone_failed");
    } finally {
      if (current()) { S.microphoneRefreshing = false; S.microphoneControls(); }
    }
  }
  var clipEnd = null;
  function playAuditClip(take, start, end) {
    S.clearAudio();
    S.auditAudioUrl = URL.createObjectURL(take.file);
    var player = fields.audio, source = S.auditAudioUrl;
    player.onloadedmetadata = function() {
      if (source !== S.auditAudioUrl) return;
      player.onloadedmetadata = null;
      player.currentTime = Math.max(0, (start ?? end) - 1.5);
      clipEnd = Math.min(player.duration, (end ?? start) + 1.5);
      player.play().catch(function(error) { if (source === S.auditAudioUrl) status(error.message); });
    };
    player.ontimeupdate = function() {
      if (clipEnd !== null && player.currentTime >= clipEnd) {
        player.pause(); clipEnd = null;
      }
    };
    player.src = source;
    fields.playback_section.hidden = player.hidden = false;
    if (fields.player_controls) fields.player_controls.hidden = false;
  }
  function markClips(parent, anchor, from, to, revision) {
    parent.replaceChildren();
    if (!anchor) return;
    S.reviewedTakes.filter(function(take) { return take.project === context() && take.revision === revision; }).forEach(function(take) {
      take.gaps.forEach(function(gap) {
        if (!gap.anchor || gap.anchor.paragraph_sha256 !== anchor.paragraph_sha256 ||
            gap.anchor.start_line !== anchor.start_line || gap.anchor.end_line !== anchor.end_line ||
            gap.offset == null || gap.offset < from || (to != null && gap.offset > to)) return;
        var control = button(parent, "audit_listen", function() { S.playAuditClip(take, gap.start, gap.end); });
        control.append(" · " + take.file.name + " · " + (gap.word || gap.offset) + " · " + gap.start.toFixed(2) + " s");
      });
    });
  }
  async function inspectAudio() {
    var file = fields.audit_audio.files[0];
    if (!file) { status(label("audit_choose_audio")); return; }
    if (file.size > 96 * 1024 * 1024) { status(label("audit_size_limit")); return; }
    if (fields.audit_transcript.files[0] && S.direction.dirty() && !fields.ignore_direction.checked) { status(label("direction_save_first")); return; }
    S.invalidate(); var serial = S.generation; fields.audit_run.disabled = true; fields.audit_result.replaceChildren();
    status(label("audit_running"));
    try {
      var encoded = await new Promise(function(resolve, reject) {
        var reader = new FileReader(); reader.onload = function() { resolve(String(reader.result).split(",")[1]); };
        reader.onerror = function() { reject(new Error(label("failed"))); }; reader.readAsDataURL(file);
      });
      var transcriptFile = fields.audit_transcript.files[0], transcript = null;
      if (transcriptFile) {
        if (transcriptFile.size > 8 * 1024 * 1024) throw new Error(label("audit_size_limit"));
        transcript = JSON.parse(await transcriptFile.text());
      }
      if (!S.valid(serial)) return;
      var scope = fields.audit_scope.value;
      var result = await request("audio-audit", Object.assign(tokens(), {
        audio: encoded, filename: file.name, transcript: transcript, mode: scope,
        chapter: scope === "manuscript" ? null : Number(fields.chapter.value),
        ignore_direction: fields.ignore_direction.checked
      }));
      if (!S.valid(serial)) return;
      var audit = result.audit, take = {file:file, project:context(), gaps:audit.pauses.comparisons.concat((audit.alignment.missing_words || []).filter(function(word) {
          return word.anchor && (word.after_seconds != null || word.before_seconds != null);
        }).map(function(word) {
          return {anchor:word.anchor, offset:word.segment_offset, start:word.after_seconds ?? word.before_seconds,
            end:word.before_seconds ?? word.after_seconds, word:word.text};
        })),
        revision:audit.context?.direction_sha256, scope:JSON.stringify(audit.context), hash:audit.audio.sha256};
      S.reviewedTakes = S.reviewedTakes.filter(function(previous) {
        return previous.project === take.project && previous.scope === take.scope && previous.hash !== take.hash;
      }).slice(-1).concat(take);
      S.direction.refreshClips();
      node("p", fields.audit_result, "ctl-note", label(audit.alignment.status === "compared" ? "audit_compared" : "audit_unknown"));
      var table = node("table", fields.audit_result);
      [[label("audit_duration"), audit.audio.duration_seconds, "s"],
       [label("audit_peak"), audit.signal.peak_dbfs, "dBFS"],
       [label("audit_clipping"), audit.signal.clipped_samples, ""]].forEach(function(row) {
        var tr = node("tr", table); var th = node("th", tr, "", row[0]); th.scope = "row";
        node("td", tr, "", row[1] == null ? "–" : String(typeof row[1] === "number" ? Math.round(row[1] * 100) / 100 : row[1]) + " " + row[2]);
      });
      if (audit.signal.silences.length) {
        var quiet = node("details", fields.audit_result);
        node("summary", quiet, "", label("audit_quiet") + " (" + audit.signal.silence_method.threshold_dbfs +
          " dBFS) · " + audit.signal.silence_count);
        var intervals = node("ul", quiet);
        audit.signal.silences.slice(0, 100).forEach(function(interval) {
          var item = node("li", intervals, "", interval.start.toFixed(2) + "–" + interval.end.toFixed(2) + " s");
          button(item, "audit_listen", function() { S.playAuditClip(take, interval.start, interval.end); });
        });
        if (audit.signal.silence_count > 100) node("p", quiet, "ctl-note", label("audit_more_results"));
      }
      if (audit.alignment.status === "compared") {
        var details = node("details", fields.audit_result); node("summary", details, "", label("audit_details"));
        node("p", details, "", label("audit_word_match") + ": " + audit.alignment.matched_words + " / " + audit.alignment.expected_word_count);
        [["audit_missing", audit.alignment.missing_words], ["audit_extra", audit.alignment.extra_words]].forEach(function(group) {
          node("p", details, "", label(group[0]) + ": " + group[1].length);
          var list = node("ul", details);
          group[1].slice(0, 100).forEach(function(word) { var item = node("li", list, "", word.text);
            var from = word.start ?? word.after_seconds, to = word.end ?? word.before_seconds;
            if (from != null || to != null) button(item, "audit_listen", function() { S.playAuditClip(take, from, to); });
          });
        });
        node("p", details, "", label("audit_replacements") + ": " + audit.alignment.replacements.length);
        var changes = node("ul", details);
        audit.alignment.replacements.slice(0, 100).forEach(function(change) {
          node("li", changes, "", label("audit_expected") + ": " + change.expected_words.join(" ") + " · " + label("audit_observed") + ": " + change.transcript_words.join(" "));
        });
        node("p", details, "", label("audit_pauses") + ": " + audit.pauses.comparisons.length);
        var pauses = node("ul", details);
        audit.pauses.comparisons.slice(0, 100).forEach(function(pause) {
          var item = node("li", pauses, "", label("audit_expected") + ": " + pause.planned_seconds.toFixed(2) + " s · " + label("audit_observed") + ": " + pause.observed_seconds.toFixed(2) + " s" +
            " · " + label("audit_zero") + ": " + pause.digital_silence_seconds.toFixed(3) + " s" +
            " · " + label("audit_quiet") + " (" + audit.signal.silence_method.threshold_dbfs + " dBFS): " +
            (pause.detected_silence_seconds == null ? "–" : pause.detected_silence_seconds.toFixed(3) + " s"));
          button(item, "audit_listen", function() { S.playAuditClip(take, pause.start, pause.end); });
        });
        if ([audit.alignment.missing_words, audit.alignment.extra_words, audit.alignment.replacements, audit.pauses.comparisons].some(function(rows) { return rows.length > 100; })) node("p", details, "ctl-note", label("audit_more_results"));
      }
      S.auditAudioUrl = URL.createObjectURL(file); fields.audio.src = S.auditAudioUrl;
      fields.playback_section.hidden = fields.audio.hidden = false;
      if (fields.player_controls) fields.player_controls.hidden = false;
      button(fields.audit_result, "audit_download", function() { downloadText(JSON.stringify(audit, null, 2), "audio-audit.json", "application/json"); });
      status(label("audit_ready"));
    } catch (error) { if (S.valid(serial)) status(error.message); }
    finally { fields.audit_run.disabled = false; }
  }
  function clearAudio() {
    fields.render_excerpt.hidden = true;
    fields.render_excerpt.open = false;
    fields.render_excerpt_text.textContent = "";
    S.generatedAudio = null; clipEnd = null;
    fields.audio.onloadedmetadata = fields.audio.ontimeupdate = null;
    fields.audio.pause(); fields.audio.removeAttribute("src"); fields.audio.load(); fields.audio.hidden = true;
    fields.playback_section.hidden = true;
    if (fields.player_controls) fields.player_controls.hidden = true;
    if (S.auditAudioUrl) { URL.revokeObjectURL(S.auditAudioUrl); S.auditAudioUrl = null; }
    fields.download.hidden = true; fields.download.removeAttribute("href");
  }
  // A stale job cannot own the current studio status. Keep cancellation
  // failures observable without publishing old audio or logging job tokens.
  function cancelSuperseded(id, binding) {
    request("speech-cancel", Object.assign({}, binding, {id: id})).catch(function () {
      window.LixityLog?.warn("Superseded speech job cancellation unconfirmed");
    });
  }
  function invalidate() {
    ++S.generation; clearTimeout(S.timer); S.clearAudio(); status(""); fields.context.textContent = "";
    if (S.job) {
      var previous = S.job; S.job = null;
      cancelSuperseded(previous.id, previous.tokens);
    }
    fields.cancel.hidden = fields.cancel.disabled = true;
    fields.quick_preview.disabled = !S.quickPreview || !fields.chapter.options.length || S.openedContext !== context();
    fields.preview.disabled = fields.chapter_render.disabled = !canRender || !S.settings || !S.settings.selected || !fields.chapter.options.length || S.openedContext !== context();
    if (fields.direction_plan) fields.direction_plan.disabled = !S.settings || !S.settings.selected || !fields.chapter.options.length || S.openedContext !== context();
    fields.progress.hidden = true;
    if (fields.plan) { fields.plan.replaceChildren(); fields.plan.hidden = true; }
    if (fields.audit_result) fields.audit_result.replaceChildren();
  }
  function valid(serial) { return serial === S.generation && S.dialog.open && S.openedContext === context(); }
  function generatedAudioEvent(event) {
    var result = S.generatedAudio;
    if (!result || !S.valid(result.serial) || result.events.has(event)) return;
    result.events.add(event);
    window.LixityLog?.audioClient?.(event, result.diagnosticId);
  }
  async function poll(serial, active) {
    if (!S.valid(serial) || S.job !== active) return;
    try {
      var response = await window.LixityComponents.request(url("speech-job", {id: active.id})); var data = await response.json();
      if (!S.valid(serial) || S.job !== active) return;
      if (!response.ok || !data.ok) throw new Error(data.message || label("failed"));
      var result = data.job;
      fields.progress.max = result.total || 1; fields.progress.value = result.done || 0;
      var statusMsg = label(active.cancelling && ["pending", "running"].includes(result.state) ? "cancelling" : "state_" + ({ready: "completed", error: "failed", stale: "failed"}[result.state] || result.state));
      if (result.state === "running" && result.total && result.done !== undefined) {
        var pct = Math.round((result.done / result.total) * 100);
        statusMsg += " · " + result.done + "/" + result.total + " (" + pct + "%)";
      }
      if (result.message) statusMsg += ": " + result.message;
      status(statusMsg);
      if (result.state === "pending" && !active.cancelling && result.queue_position) status(uiFormat("runtime_queued", {position: result.queue_position}));
      if (result.state === "ready" && active.cancelling) {
        status(label("cancelling")); S.timer = setTimeout(function() { S.poll(serial, active); }, 500); return;
      }
      if (result.state === "ready") {
        S.generatedAudio = {serial: serial, diagnosticId: active.diagnosticId, events: new Set()};
        fields.audio.src = url("speech-audio", {id: active.id});
        fields.playback_section.hidden = fields.audio.hidden = false;
        if (fields.player_controls) fields.player_controls.hidden = false;
        fields.render_excerpt_text.textContent = (result.context?.preview_segments || []).join("\n");
        fields.render_excerpt.hidden = !fields.render_excerpt_text.textContent;
        if (result.context && result.context.truncated) fields.context.textContent += " · " + label("truncated");
        fields.download.href = fields.audio.src; fields.download.hidden = false; S.finish();
        if (result.context && result.context.mode === "chapter") S.refreshChapterAudio();
        if (active.batch && !active.cancelling) await S.editions.advance(active.batch);
      } else if (["error", "stale", "cancelled"].includes(result.state)) {
        if (result.state === "error" && !active.cancelling) window.LixityLog?.audioClient?.("render_error_shown", active.diagnosticId);
        S.finish();
      }
      else S.timer = setTimeout(function() { S.poll(serial, active); }, 500);
    } catch (error) {
      if (!S.valid(serial) || S.job !== active) return;
      if (!active.cancelling && response?.status !== 409) window.LixityLog?.audioClient?.("render_poll_failed", active.diagnosticId);
      status(error.message); S.finish();
    }
  }
  function finish() {
    S.job = null; fields.progress.hidden = fields.cancel.hidden = fields.cancel.disabled = true;
    fields.quick_preview.disabled = !S.quickPreview || !fields.chapter.options.length || S.openedContext !== context();
    fields.preview.disabled = fields.chapter_render.disabled = !canRender || !S.settings || !S.settings.selected || !fields.chapter.options.length || S.openedContext !== context();
  }
  function selectedChapterAudio() {
    return S.chapterAudio?.find(function(entry) { return entry.chapter === Number(fields.chapter.value); });
  }
  function updateChapterAudioActions() {
    var unavailable = S.chapterAudioBusy || !S.speechReady || S.openedContext !== context();
    fields.chapter_audio_delete.hidden = !S.selectedChapterAudio();
    fields.chapter_audio_delete.disabled = unavailable;
    fields.chapter_audio_discard.hidden = !fields.chapter_audio_file.files.length;
    fields.chapter_audio_discard.disabled = unavailable;
  }
  function setChapterAudioBusy(busy) {
    S.chapterAudioBusy = busy;
    fields.chapter.disabled = busy;
    fields.chapter_audio_import.disabled = fields.chapter_audio_file.disabled = busy || !S.speechReady || S.openedContext !== context();
    S.updateChapterAudioActions();
  }
  function showChapterAudio() {
    S.updateChapterAudioActions();
    if (!fields.chapter_audio_status || S.chapterAudio === null || S.chapterAudioBusy) return;
    var entry = S.selectedChapterAudio();
    fields.chapter_audio_status.textContent = entry ? label("chapter_audio_ready") + " · " + entry.duration_seconds.toFixed(1) + " s" : label("chapter_audio_missing");
  }
  async function refreshChapterAudio() {
    if (!S.speechReady || S.chapterAudioBusy || S.mode !== "output") return;
    if (fields.editions?.open) S.editions.refresh();
    if (!fields.chapter_audio_section.open) return;
    var sequence = ++S.chapterAudioSequence, opening = S.openSequence, bound = context();
    S.chapterAudio = null;
    S.updateChapterAudioActions();
    fields.chapter_audio_status.textContent = label("loading");
    try {
      var result = await request("speech-audio-artifacts");
      if (sequence !== S.chapterAudioSequence || opening !== S.openSequence || !S.dialog.open || bound !== context()) return;
      S.chapterAudio = result.artifacts || []; S.showChapterAudio();
    } catch (error) {
      if (sequence === S.chapterAudioSequence && opening === S.openSequence && S.dialog.open && bound === context()) fields.chapter_audio_status.textContent = error.message;
    }
  }
  async function importChapterAudio() {
    if (S.chapterAudioBusy || !S.speechReady || S.openedContext !== context()) return;
    var file = fields.chapter_audio_file.files[0];
    if (!file) { fields.chapter_audio_file.reportValidity(); return; }
    if (file.size > 48 * 1024 * 1024) { fields.chapter_audio_status.textContent = label("chapter_audio_too_large"); return; }
    var bound = tokens(), chapter = Number(fields.chapter.value), opening = S.openSequence, captureContext = context();
    ++S.chapterAudioSequence; S.setChapterAudioBusy(true);
    fields.chapter_audio_status.textContent = label("saving");
    try {
      var encoded = await new Promise(function(resolve, reject) {
        var reader = new FileReader();
        reader.onload = function() { resolve(String(reader.result).split(",")[1]); };
        reader.onerror = function() { reject(new Error(label("failed"))); };
        reader.readAsDataURL(file);
      });
      if (opening !== S.openSequence || !S.dialog.open || captureContext !== context()) throw new Error(label("direction_context_changed"));
      var result = await request("speech-audio-import", Object.assign({}, bound, {chapter:chapter, audio:encoded}));
      if (opening !== S.openSequence || !S.dialog.open || captureContext !== context()) return;
      if (S.chapterAudio !== null) {
        S.chapterAudio = S.chapterAudio.filter(function(entry) { return entry.chapter !== chapter; });
        S.chapterAudio.push(result.artifact);
      }
      fields.chapter_audio_file.value = "";
      if (fields.editions.open) S.editions.refresh();
      fields.chapter_audio_status.textContent = label("chapter_audio_ready") + " · " + result.artifact.duration_seconds.toFixed(1) + " s";
    } catch (error) {
      if (opening === S.openSequence && S.dialog.open) fields.chapter_audio_status.textContent = error.message;
    } finally {
      if (opening === S.openSequence) {
        S.setChapterAudioBusy(false);
        if (result && S.chapterAudio === null) await S.refreshChapterAudio();
      }
    }
  }
  async function removeChapterAudio() {
    var entry = S.selectedChapterAudio();
    if (!entry || fields.chapter_audio_delete.disabled || !confirm(label("chapter_audio_delete_confirm"))) return;
    var opening = S.openSequence, bound = context(), removed = false;
    ++S.chapterAudioSequence; S.setChapterAudioBusy(true);
    fields.chapter_audio_status.textContent = label("saving");
    function current() { return opening === S.openSequence && S.dialog.open && bound === context(); }
    try {
      var result = await request("speech-audio-delete", Object.assign(tokens(), {
        chapter:entry.chapter, audio_sha256:entry.audio_sha256
      }));
      if (!current()) return;
      S.chapterAudio = S.chapterAudio.filter(function(item) { return item !== entry; });
      S.clearAudio();
      fields.chapter_audio_status.textContent = label(result.cleanup_pending ? "chapter_audio_cleanup_pending" : "chapter_audio_deleted");
      removed = true;
    } catch (error) {
      if (!current()) return;
      if (error.code === "chapter-audio-changed") S.chapterAudio = null;
      fields.chapter_audio_status.textContent = error.message;
    } finally {
      if (opening === S.openSequence) {
        S.setChapterAudioBusy(false);
        if (removed && current() && S.mode === "output") fields.chapter_audio_file.focus();
      }
    }
  }
  function renderBlocked(planOnly, event, message) {
    if (!planOnly) window.LixityLog?.audioClient?.(event);
    status(label(message)); S.finish();
  }
  async function render(mode, planOnly, batch, quickVoice) {
    if ((!quickVoice && S.migrationRequired) || (!planOnly && !canRender)) return;
    if (quickVoice && (!S.quickPreview || !fields.chapter.options.length)) return;
    if (S.openedContext !== context()) {
      if (!planOnly) window.LixityLog?.audioClient?.("render_blocked_context");
      status(label("direction_context_changed")); return;
    }
    var attempt = {};
    try {
      var profileId = batch?.profile || S.savedSettings?.selected, profile = S.savedSettings?.profiles[profileId];
      if (!profile && !quickVoice) return S.renderBlocked(planOnly, "render_blocked_profile", "profile_required");
      S.invalidate(); var serial = S.generation;
      if (!quickVoice && !planOnly && profile.instructions && profileSupport(profile).direction !== "model_interpreted") {
        return S.renderBlocked(false, "render_blocked_direction", "instructions_export_only");
      }
      fields.quick_preview.disabled = fields.preview.disabled = fields.chapter_render.disabled = true;
      status(label("state_pending"));
      var payload = Object.assign(tokens(), {mode: mode, chapter: mode === "manuscript" ? null : Number(fields.chapter.value)});
      if (mode === "preview" && S.paragraph) payload.paragraph = S.paragraph.identity;
      var execution;
      if (quickVoice) {
        payload.quick_voice = quickVoice;
        execution = "tiny-voca-de · " + quickVoice;
      } else {
        Object.assign(payload, {profile_id: profileId, target: fields.target.value || "local",
          ignore_direction: fields.ignore_direction.checked});
        if (batch) payload.fill_edition = batch.edition;
        if (mode !== "preview") {
          if (S.direction.dirty() && !fields.ignore_direction.checked) {
            return S.renderBlocked(planOnly, "render_blocked_direction", "direction_save_first");
          }
          payload.fresh_audio = !fields.reuse.checked;
        } else if (!fields.ignore_direction.checked) {
          var draft = S.direction.draft(); if (draft) { payload.draft_direction = draft; var replacement=S.direction.replacement(); if (replacement) payload.draft_replace_id=replacement; }
        }
        var cap = S.capabilities[profile.engine];
        execution = providerFields(cap) ? cap.short_name || cap.name :
          label(payload.target === "local" ? "render_local" : "target_" + payload.target);
      }
      fields.context.textContent = (planOnly ? label("direction_plan") : execution) + " · " + (mode === "manuscript" ? label("scope_manuscript") : fields.chapter.selectedOptions[0].textContent) +
        (mode === "preview" ? " · " + label(S.paragraph ? "paragraph_preview" : "first_preview") : "") +
        (mode === "preview" && S.paragraph ? " · " + S.paragraph.identity.start_line + (S.paragraph.identity.end_line !== S.paragraph.identity.start_line ? "–" + S.paragraph.identity.end_line : "") : "");
      var data = await request(planOnly ? "speech-plan" : "speech-render", payload, null, planOnly ? null : attempt);
      if (planOnly) {
        if (!S.valid(serial)) return;
        fields.plan.replaceChildren();
        var summary = data.plan && data.plan.run_summary;
        if (summary) {
          node("p", fields.plan, "ctl-note", [
            label("direction_" + summary.saved_direction) + (summary.matching_saved_instructions == null ? "" : " (" + summary.matching_saved_instructions + ")"),
            label("plan_substitutions") + ": " + summary.pronunciation_substitutions,
            label("plan_silence") + ": " + Number(summary.pause_seconds.toFixed(3))
          ].join(" · "));
        }
        var ssmlHeader = node("div", fields.plan, "row");
        if (data.timeline) button(ssmlHeader, "export_json", function() { downloadText(JSON.stringify(data.timeline, null, 2), "speech-timeline.json", "application/json"); });
        if (data.ssml) {
          var ssmlBtn = button(ssmlHeader, "export_ssml", function() {
            downloadText(data.ssml, "speech-timeline.ssml", "application/ssml+xml");
          });
          ssmlBtn.type = "button";
        }
        if (data.export_warnings && data.export_warnings.length) {
          node("p", fields.plan, "ctl-note", label("export_limitations"));
          var limitations = node("ul", fields.plan, "ctl-note");
          var warningCounts = new Map();
          data.export_warnings.forEach(function(warning) {
            var translated = warning.code && label("export_" + warning.code);
            var message = translated && !translated.startsWith("speech_") ? translated : warning.message || String(warning);
            warningCounts.set(message, (warningCounts.get(message) || 0) + 1);
          });
          warningCounts.forEach(function(count, message) {
            node("li", limitations, "", message + (count > 1 ? " × " + count : ""));
          });
        }
        var segments = node("ol", fields.plan);
        (data.timeline || data.plan).segments.forEach(function(row) {
          var item = node("li",segments);
          if (row.text) window.LixitySpeechPresentation.appendText(item, row);
          else item.appendChild(document.createTextNode(label("direction_pause")));
          var voiceName = row.profile.voice_description || (row.profile.reference_id ? S.referenceLabel(row.profile.reference_id) : row.profile.voice);
          node("p",item,"ctl-note",[voiceName].concat(window.LixitySpeechPresentation.controls(row, uiLabel)).filter(Boolean).join(" · "));
        });
        fields.plan.hidden = false; status(label("export_ready")); S.finish(); return;
      }
      if (!S.valid(serial)) {
        cancelSuperseded(data.job.id, {project_token: payload.project_token, source_sha256: payload.source_sha256});
        return;
      }
      S.job = {id: data.job.id, tokens: tokens(), diagnosticId: attempt.id, batch:batch};
      fields.cancel.hidden = fields.cancel.disabled = fields.progress.hidden = false;
      S.poll(serial, S.job);
    } catch (error) {
      if (serial == null || S.valid(serial)) {
        if (!planOnly && attempt.status !== 409) window.LixityLog?.audioClient?.("render_submit_failed", attempt.id);
        status(error.message); S.finish();
      }
    }
  }
  async function cancel() {
    if (!S.job) return;
    var active = S.job; active.cancelling = true; fields.cancel.disabled = true; status(label("cancelling"));
    try { await request("speech-cancel", Object.assign({}, active.tokens, {id: active.id})); }
    catch (error) { if (S.job === active) { status(error.message); fields.cancel.disabled = false; active.cancelling = false; } }
  }
  S.microphoneMixer = microphoneMixer;
  S.nativeMicrophoneInventory = nativeMicrophoneInventory;
  S.microphoneControls = microphoneControls;
  S.showMicrophoneGain = showMicrophoneGain;
  S.browserMicrophoneState = browserMicrophoneState;
  S.populateMicrophone = populateMicrophone;
  S.microphoneInventoryStatus = microphoneInventoryStatus;
  S.refreshMicrophone = refreshMicrophone;
  S.playAuditClip = playAuditClip;
  S.markClips = markClips;
  S.inspectAudio = inspectAudio;
  S.clearAudio = clearAudio;
  S.invalidate = invalidate;
  S.valid = valid;
  S.generatedAudioEvent = generatedAudioEvent;
  S.poll = poll;
  S.finish = finish;
  S.selectedChapterAudio = selectedChapterAudio;
  S.updateChapterAudioActions = updateChapterAudioActions;
  S.setChapterAudioBusy = setChapterAudioBusy;
  S.showChapterAudio = showChapterAudio;
  S.refreshChapterAudio = refreshChapterAudio;
  S.importChapterAudio = importChapterAudio;
  S.removeChapterAudio = removeChapterAudio;
  S.renderBlocked = renderBlocked;
  S.render = render;
  S.cancel = cancel;
};
