/* Speech studio module: references. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.references = function(S) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
  function referenceName(reference, index, limit) {
    var name = reference.kind === "set" ? uiFormat("speech_probe_library_name", {count:reference.part_count}) :
      ((reference.title || reference.transcript || "").trim() || label("reference_untitled") + " " + (index + 1));
    return limit && name.length > limit ? name.slice(0, limit).trimEnd() + "…" : name;
  }
  function referenceDuration(reference) {
    var seconds = reference && reference.duration_seconds;
    return typeof seconds === "number" && Number.isFinite(seconds) && seconds >= 0
      ? seconds.toLocaleString(document.documentElement.lang || undefined, {maximumFractionDigits: 1}) + " s" : "";
  }
  function renderReferenceQuality(reference, target) {
    if (!target) return;
    target.replaceChildren();
    var quality = S.referenceQuality.get(reference.id);
    if (!quality) return;
    if (reference.kind === "set") {
      node("p", target, "ctl-note", label("probe_quality"));
      (quality.parts || []).forEach(function(part) {
        node("p", target, "ctl-note", uiFormat("speech_probe_part", {index:part.index}));
        var notes = Array.isArray(part.quality.notes) ? part.quality.notes : [];
        if (!notes.length) node("p", target, "ctl-note", label("reference_quality_none"));
        notes.forEach(function(note) {
          var key = "speech_reference_quality_" + String(note.code || "").replace(/[^a-z0-9_]/g, "");
          var text = label(key.replace(/^speech_/, ""));
          node("p", target, "ctl-note", text && text !== key && text !== "speech_" + key ? text : note.message || key);
        });
      });
      return;
    }
    var notes = Array.isArray(quality.notes) ? quality.notes : [];
    if (!notes.length) {
      node("p", target, "ctl-note", label("reference_quality_none"));
      return;
    }
    notes.forEach(function(note) {
      var key = "speech_reference_quality_" + String(note.code || "").replace(/[^a-z0-9_]/g, "");
      var text = label(key.replace(/^speech_/, ""));
      node("p", target, "ctl-note", text && text !== key && text !== "speech_" + key ? text : note.message || key);
    });
  }
  async function inspectReferenceQuality(reference, trigger, target) {
    if (!reference || trigger.disabled || S.openedContext !== context()) return;
    trigger.disabled = true;
    try {
      var response = reference.kind === "set" ? await request("audio-reference-set", Object.assign(tokens(), {
        action:"inspect", reference_id:reference.id
      })) : await request("audio-microphone", Object.assign(tokens(), {
        action:"inspect_reference", reference_id:reference.id
      }));
      if (reference.kind === "set") {
        if (!response.reference_set || response.reference_set.id !== reference.id) throw new Error(label("failed"));
        S.referenceQuality.set(reference.id, {parts:response.reference_set.parts});
      } else {
        if (response.reference_id !== reference.id || !response.quality) throw new Error(label("failed"));
        S.referenceQuality.set(reference.id, response.quality);
      }
      S.renderReferenceQuality(reference, target);
      target.hidden = false;
    } catch (error) { status(error.message); }
    finally { trigger.disabled = false; }
  }
  function referenceLabel(referenceId) {
    var index = S.allReferences.findIndex(function(reference) { return reference.id === referenceId; });
    if (index < 0) return label("reference_unavailable");
    var reference = S.allReferences[index], duration = S.referenceDuration(reference);
    return S.referenceName(reference, index, 72) + (duration ? " · " + duration : "");
  }
  function referenceOptions(selected) {
    var cap = profileCapability(), supportsSets = !cap || !Array.isArray(cap.reference_modes) || cap.reference_modes.includes("set");
    options(fields.reference_id, [["", label("reference_none")]].concat(S.allReferences.filter(function(reference) {
      return reference.kind !== "set" || supportsSets;
    }).map(function(reference) {
      return [reference.id, S.referenceLabel(reference.id)];
    })), selected, label("reference_unavailable"));
  }
  function playReference(referenceId, partIndex) {
    S.clearAudio();
    var reference = S.allReferences.find(function(item) { return item.id === referenceId; });
    var extra = {reference_id:referenceId};
    if (reference && reference.kind === "set") extra.part_index = String(partIndex || reference.fallback_part_index || 1);
    var source = url("speech-audio", extra);
    fields.audio.src = source;
    fields.playback_section.hidden = fields.audio.hidden = false;
    fields.audio.play().catch(function(error) {
      if (fields.audio.getAttribute("src") === source && error.name !== "AbortError") status(error.message);
    });
  }
  function updateVoiceCard() {
    if (!fields.profile_voice_card) return;
    var cap = S.capabilities && S.capabilities[fields.engine.value];
    var referenced = cap && selectedReference();
    fields.profile_voice_card.hidden = !referenced;
    if (!referenced) return;
    fields.profile_voice_card.replaceChildren();
    var curId = fields.reference_id ? fields.reference_id.value.trim() : "";
    var match = curId && S.allReferences.find(function(r) { return r.id === curId; });
    if (match) {
      var playBtn = node("button", fields.profile_voice_card, "ctl", "▶ " + label("listen_reference"));
      playBtn.type = "button";
      playBtn.addEventListener("click", function() { S.playReference(curId); });
    } else {
      node("span", fields.profile_voice_card, "voice-card-info", label(curId ? "reference_unavailable_help" : "no_voice_yet"));
    }
    var recordBtn = node("button", fields.profile_voice_card, "ctl", label("record_author_title"));
    recordBtn.type = "button";
    recordBtn.addEventListener("click", function() { S.switchMode("reference"); });
  }
  function renderActiveVoiceBadge() {
    if (!fields.active_voice_badge) return;
    fields.active_voice_badge.replaceChildren();
    var persisted = S.savedSettings || S.settings;
    var curProf = persisted && persisted.selected && persisted.profiles[persisted.selected];
    var activeId = curProf && curProf.reference_id;
    var match = activeId && S.allReferences.find(function(r) { return r.id === activeId; });
    var span = node("span", fields.active_voice_badge, "voice-badge-text");
    if (activeId) {
      span.textContent = label("active_voice") + ": " + S.referenceLabel(activeId);
      if (!match) return;
      var prevBtn = node("button", fields.active_voice_badge, "ctl", "▶ " + label("listen_reference"));
      prevBtn.type = "button";
      prevBtn.addEventListener("click", function() { S.playReference(activeId); });
    } else {
      node("em", span, "", label("no_voice_yet"));
    }
  }
  var referenceDeleting = false;
  async function deleteLibraryRecording(referenceId, name, trigger) {
    if (!S.profileSettingsAvailable || referenceDeleting || S.probeSaving || S.voiceSaving || S.isRecordingVoice || S.recordingPending ||
        !S.speechReady || S.openedContext !== context()) return;
    if (!window.confirm(uiFormat("speech_reference_delete_confirm", {name:name}))) return;
    var sequence = S.openSequence, captureContext = context(), restoreFocus = document.activeElement === trigger;
    function current() { return sequence === S.openSequence && S.dialog.open && captureContext === context(); }
    referenceDeleting = true; trigger.disabled = true;
    try {
      var response = referenceId && S.allReferences.some(function(item) { return item.id === referenceId && item.kind === "set"; }) ?
        await request("audio-reference-set", Object.assign(tokens(), {action:"delete", reference_id:referenceId})) :
        await request("audio-microphone", Object.assign(tokens(), {action:"delete_reference", reference_id:referenceId}));
      if (!current()) return;
      if (response.reference_id !== referenceId) throw new Error(label("failed"));
      S.clearAudio();
      S.allReferences = Array.isArray(response.references) ?
        (response.references).concat(response.reference_sets || []) :
        S.allReferences.filter(function(item) { return item.id !== referenceId; });
      S.referenceQuality.delete(referenceId);
      S.referenceOptions(fields.reference_id.value);
      S.renderReferenceList(S.allReferences); S.renderActiveVoiceBadge(); S.updateVoiceCard();
      status(label("reference_delete_done"));
      if (restoreFocus && document.activeElement === body) {
        fields.reference_list.closest("details").querySelector("summary").focus({preventScroll:true});
      }
    } catch (error) { if (current()) status(error.message); }
    finally {
      referenceDeleting = false;
      if (trigger.isConnected) trigger.disabled = false;
    }
  }
  function renderReferenceList(refs) {
    if (!fields.reference_list) return;
    fields.reference_list.replaceChildren();
    if (!refs || !refs.length) {
      node("p", fields.reference_list, "ctl-note", label("reference_empty"));
      return;
    }
    var persisted = S.savedSettings || S.settings;
    var activeProfile = persisted && persisted.selected && persisted.profiles[persisted.selected];
    var usedReferences = new Set(Object.values(persisted?.profiles || {}).map(function(profile) { return profile.reference_id; }));
    S.allReferences.forEach(function(reference) {
      if (reference.kind === "set") (reference.part_ids || []).forEach(function(id) { usedReferences.add(id); });
    });
    refs.forEach(function(ref, index) {
      var item = node("div", fields.reference_list, "voice-ref-item");
      var info = node("div", item, "voice-ref-info");
      var name = S.referenceName(ref, index);
      node("div", info, "voice-ref-text", name);
      var duration = S.referenceDuration(ref);
      if (duration) node("div", info, "voice-ref-meta", label("audit_duration") + ": " + duration);
      var qualityBox = node("div", info, "voice-ref-quality ctl-note");
      qualityBox.hidden = true;
      if (S.referenceQuality.has(ref.id)) {
        S.renderReferenceQuality(ref, qualityBox);
        qualityBox.hidden = false;
      }
      var qualityBtn = node("button", info, "ctl", label("reference_quality_run"));
      qualityBtn.type = "button";
      qualityBtn.addEventListener("click", function() { S.inspectReferenceQuality(ref, qualityBtn, qualityBox); });
      var actions = node("div", item, "row");
      if (ref.kind === "set") {
        for (var partIndex = 1; partIndex <= ref.part_count; partIndex++) {
          (function(index) {
            var partPlay = node("button", actions, "ctl", "▶ " + index);
            partPlay.type = "button";
            window.LixityComponents.setControlLabel(partPlay, uiFormat("speech_probe_play_part", {index:index}));
            partPlay.addEventListener("click", function() { S.playReference(ref.id, index); });
          })(partIndex);
        }
        node("span", actions, "ctl-note", uiFormat("speech_probe_fallback_short", {index:ref.fallback_part_index}));
      } else {
        var play = node("button", actions, "ctl", "▶");
        play.type = "button";
        window.LixityComponents.setControlLabel(play, label("listen_reference"));
        play.addEventListener("click", function() { S.playReference(ref.id); });
      }
      var isCurrent = activeProfile && activeProfile.reference_id === ref.id;
      if (isCurrent) {
        node("span", actions, "badge", "✓ " + label("active_voice"));
      } else {
        var useBtn = node("button", actions, "ctl", label("use_as_active"));
        useBtn.type = "button";
        var draftProfile = S.settings && S.settings.selected && S.settings.profiles[S.settings.selected];
        var draftCap = draftProfile && S.capabilities && S.capabilities[draftProfile.engine];
        var setUnsupported = ref.kind === "set" && draftCap && Array.isArray(draftCap.reference_modes) &&
          !draftCap.reference_modes.includes("set");
        if (setUnsupported) { useBtn.disabled = true; useBtn.title = label("probe_engine_unsupported"); }
        useBtn.addEventListener("click", async function() {
          var curProf = S.settings && S.settings.selected && S.settings.profiles[S.settings.selected];
          if (curProf && S.switchMode("profiles")) {
            var currentCap = S.capabilities && S.capabilities[curProf.engine];
            if (ref.kind === "set" && currentCap && Array.isArray(currentCap.reference_modes) && !currentCap.reference_modes.includes("set")) {
              status(label("probe_engine_unsupported")); return;
            }
            // Populate a visible draft first. A rejected write must not change
            // the persisted active badge or hide fields that need correction.
            fields.reference_id.value = ref.id;
            S.profilesDirty = true;
            fields.engine.value = curProf.engine;
            var cap = profileCapability();
            if (cap.reference_supported && !cap.reference_required) {
              options(fields.voice, [], "reference");
              fields.provider_voice.value = "reference";
            } else options(fields.voice, [], curProf.voice);
            S.voiceControls();
            if (!await S.save()) S.updateVoiceCard();
          }
        });
      }
      if (!S.profileSettingsAvailable) return;
      if (usedReferences.has(ref.id)) node("span", actions, "ctl-note", label("reference_delete_in_use"));
      else {
        var shortName = S.referenceName(ref, index, 72);
        var remove = button(actions, "reference_delete", function() { S.deleteLibraryRecording(ref.id, shortName, remove); });
        remove.setAttribute("aria-label", label("reference_delete") + " · " + shortName);
      }
    });
  }
  function probeContextMatches() {
    var current = tokens();
    return Boolean(S.probeState && S.probeState.context.project_token === current.project_token &&
      S.probeState.context.source_sha256 === current.source_sha256);
  }
  function activeProbePart() { return S.probeState && S.probeState.parts[S.probeState.active]; }
  function probeHasTakes() { return Boolean(S.probeState && S.probeState.parts.some(function(part) { return part.take; })); }
  function probePartSeconds(part) {
    if (!part) return 30;
    if (Number.isFinite(part.estimated_seconds)) return Math.max(10, Math.min(60, Math.ceil(part.estimated_seconds + 4)));
    return Math.max(10, Math.min(60, Math.ceil(part.words * 60 / 130 + 4)));
  }
  function probePartReady(part) {
    return Boolean(part && part.take && window.LixityAudioTake.referenceEligibility(part.take, S.referenceFormat).eligible);
  }
  function probeAllReady() {
    return Boolean(S.probeState && S.probeState.script.status === "ready" && S.probeContextMatches() &&
      S.probeState.parts.length >= 3 && S.probeState.parts.length <= 6 && S.probeState.parts.every(S.probePartReady));
  }
  function renderProbe() {
    if (!fields.probe_section) return;
    fields.probe_section.hidden = !S.probeLaunched;
    if (fields.reference_text_card) fields.reference_text_card.hidden = S.probeActive;
    fields.probe_generate.disabled = S.probeSaving || !S.speechReady || S.openedContext !== context();
    fields.probe_target.disabled = fields.probe_generate.disabled;
    if (!S.probeActive || !S.probeState) return;
    var script = S.probeState.script, active = S.activeProbePart();
    fields.probe_summary.textContent = uiFormat("speech_probe_summary", {
      seconds:script.estimated_seconds, parts:script.parts.length, covered:script.covered_terms.length,
      selected:(script.selected_terms || []).length
    });
    var warnings = Array.isArray(script.warnings) ? script.warnings : [];
    fields.probe_warning.textContent = warnings.map(function(warning) { return warning.message || warning.code || ""; }).join(" ");
    fields.probe_warning.hidden = !fields.probe_warning.textContent;
    fields.probe_part_nav.replaceChildren();
    S.probeState.parts.forEach(function(part, index) {
      var item = node("button", fields.probe_part_nav, "seg-btn" + (index === S.probeState.active ? " active" : ""));
      item.type = "button"; item.dataset.probePart = String(part.index); item.dataset.probePartIndex = String(index);
      item.setAttribute("aria-pressed", String(index === S.probeState.active));
      item.textContent = uiFormat("speech_probe_part", {index:part.index}) + (S.probePartReady(part) ? " ✓" : "");
      item.addEventListener("click", function() { S.selectProbePart(index); });
    });
    if (!active) {
      fields.probe_active_label.textContent = ""; fields.probe_script.replaceChildren();
      fields.probe_terms.textContent = ""; fields.probe_terms.hidden = true;
      fields.probe_pronunciations.textContent = ""; fields.probe_pronunciations.hidden = true;
      fields.recBtn.disabled = fields.saveVoiceBtn.disabled = fields.probe_save.disabled = true;
      fields.recLimit.hidden = true; return;
    }
    fields.probe_active_label.textContent = uiFormat("speech_probe_part", {index:active.index});
    fields.probe_script.replaceChildren();
    if (window.LixitySpeechPresentation) {
      try {
        window.LixitySpeechPresentation.appendText(fields.probe_script, {
          text:active.text, phonemes:active.phonemes || []
        });
      } catch (_) { fields.probe_script.textContent = active.text; }
    } else fields.probe_script.textContent = active.text;
    fields.probe_terms.textContent = (active.terms || []).join(" · ");
    fields.probe_terms.hidden = !fields.probe_terms.textContent;
    var pronunciationHints = (active.substitutions || []).map(function(span) {
      return span.source + " → " + span.replacement;
    }).concat((active.phonemes || []).map(function(span) {
      return span.source + " [" + span.replacement + "]";
    }));
    fields.probe_pronunciations.textContent = pronunciationHints.length ? label("probe_pronunciations") + ": " + pronunciationHints.join(" · ") : "";
    fields.probe_pronunciations.hidden = !fields.probe_pronunciations.textContent;
    var fallbackValue = String(S.probeState.fallback);
    options(fields.probe_fallback, S.probeState.parts.map(function(part) {
      return [String(part.index), uiFormat("speech_probe_part", {index:part.index})];
    }), fallbackValue);
    fields.probe_generate.disabled = S.probeSaving || !S.speechReady || S.openedContext !== context();
    fields.probe_target.disabled = fields.probe_generate.disabled;
    fields.probe_fallback.disabled = S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    fields.probe_retention.disabled = fields.probe_fallback.disabled;
    fields.probe_save.disabled = !S.probeAllReady() || !fields.probe_retention.checked || S.probeSaving ||
      S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    fields.probe_exit.disabled = S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    fields.take_confirmed.disabled = fields.takeTranscriptInput.disabled = S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    fields.recBtn.disabled = !S.canRecordVoice() || S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    actionLabel(fields.saveVoiceBtn, "probe_part_ready", "check");
    fields.saveVoiceBtn.disabled = !S.probePartReady(active) || S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving;
    fields.recLimit.textContent = uiFormat("speech_probe_record_limit", {seconds:S.probePartSeconds(active)});
    fields.recLimit.hidden = false;
  }
  function selectProbePart(index) {
    if (!S.probeActive || !S.probeState || !Number.isInteger(index) || index < 0 || index >= S.probeState.parts.length ||
        S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving) return;
    S.probeState.active = index;
    S.clearVoiceTake(true);
    var part = S.activeProbePart();
    if (part.take) S.presentImportedTake(part.take, part.tokens);
    S.renderProbe();
  }
  async function generateVoiceProbe() {
    if (!S.speechReady || S.probeSaving || S.voiceSaving || S.isRecordingVoice || S.recordingPending || S.openedContext !== context()) return;
    if (!S.probeActive && S.importedTake) { status(label("take_unsaved")); return; }
    if (S.probeHasTakes() && !window.confirm(label("probe_discard_confirm"))) return;
    if (!fields.probe_target.reportValidity()) return;
    var sequence = ++S.probeSequence, captureContext = context(), attempt = {};
    S.probeSaving = true; fields.probe_generate.disabled = true; fields.probe_target.disabled = true;
    status(label("saving"));
    try {
      var response = await request("voice-probe", Object.assign({}, tokens(), {
        target_seconds:fields.probe_target.valueAsNumber
      }), null, attempt);
      if (sequence !== S.probeSequence || !S.dialog.open || captureContext !== context() || !response.probe) return;
      S.probeActive = true; S.probeLaunched = true;
      S.probeState = {script:response.probe, context:tokens(), active:0, fallback:1,
        parts:response.probe.parts.map(function(part) { return Object.assign({}, part, {take:null, tokens:null}); })};
      S.clearVoiceTake(true);
      S.renderProbe(); S.selectProbePart(0);
      status(label(response.probe.status === "ready" ? "probe_ready" : "probe_insufficient"));
      fields.probe_section.scrollIntoView({block:"nearest"});
    } catch (error) {
      if (sequence === S.probeSequence && S.dialog.open && captureContext === context()) status(error.message);
    } finally {
      S.probeSaving = false; fields.probe_generate.disabled = S.openedContext !== context(); fields.probe_target.disabled = fields.probe_generate.disabled;
      if (S.probeActive) S.renderProbe();
    }
  }
  function resetVoiceProbe() {
    S.probeActive = false; S.probeLaunched = false; S.probeState = null; ++S.probeSequence;
    if (fields.probe_section) fields.probe_section.hidden = true;
    if (fields.reference_text_card) fields.reference_text_card.hidden = false;
    if (fields.probe_script) fields.probe_script.replaceChildren();
  }
  function exitVoiceProbe() {
    if (!S.probeActive || S.probeSaving || S.isRecordingVoice || S.recordingPending || S.voiceSaving) return;
    if (S.probeHasTakes() && !window.confirm(label("probe_discard_confirm"))) return;
    S.clearVoiceTake(true); S.resetVoiceProbe(); S.prepareRecordingDuration(); S.recordingFeedback("idle");
    fields.recBtn.disabled = !S.canRecordVoice(); status("");
  }
  function confirmProbePart() {
    var part = S.activeProbePart();
    if (!S.probeActive || !part || !S.probePartReady(part) || !S.probeContextMatches()) return;
    var next = S.probeState.parts.findIndex(function(candidate) { return !S.probePartReady(candidate); });
    if (next >= 0) { S.selectProbePart(next); status(label("probe_part_ready")); return; }
    S.renderProbe(); status(label("probe_all_ready")); fields.probe_save.focus({preventScroll:true});
  }
  async function saveVoiceProbe() {
    if (!S.probeActive || !S.probeAllReady() || !fields.probe_retention.checked || S.probeSaving || S.voiceSaving ||
        S.isRecordingVoice || S.recordingPending || S.openedContext !== context()) return;
    var sequence = ++S.probeSequence, captureContext = context(), attempt = {};
    var fallbackPart = Number(fields.probe_fallback.value);
    if (!Number.isInteger(fallbackPart) || fallbackPart < 1 || fallbackPart > S.probeState.parts.length) {
      fallbackPart = S.probeState.fallback || 1;
    }
    S.probeSaving = true; S.renderProbe(); status(label("saving"));
    try {
      var encoded = await Promise.all(S.probeState.parts.map(function(part) { return S.audioBase64(part.take.blob); }));
      if (sequence !== S.probeSequence || !S.dialog.open || captureContext !== context() || !S.probeContextMatches()) return;
      var response = await request("audio-reference-set", {
        action:"save", project_token:tokens().project_token, source_sha256:tokens().source_sha256,
        target_seconds:S.probeState.script.target_seconds, probe_sha256:S.probeState.script.probe_sha256,
        allow_retention:true, fallback_part_index:fallbackPart,
        profile_id:(S.settings && S.settings.selected) || "default",
        parts:S.probeState.parts.map(function(part, index) {
          return {index:index + 1, audio:encoded[index], transcript:part.take.transcript, confirmed:true};
        })
      }, null, attempt);
      if (sequence !== S.probeSequence || !S.dialog.open || captureContext !== context()) return;
      if (response.activation && response.activation.state === "activated") { location.reload(); return; }
      S.allReferences = (response.references || []).concat(response.reference_sets || []);
      S.renderReferenceList(S.allReferences); S.referenceOptions(fields.reference_id.value); S.renderActiveVoiceBadge(); S.updateVoiceCard();
      S.clearVoiceTake(true); S.resetVoiceProbe(); S.prepareRecordingDuration();
      fields.recBtn.disabled = !S.canRecordVoice(); status(response.activation && response.activation.state === "failed" ?
        label("record_saved_not_active") : label("probe_saved"));
    } catch (error) {
      if (sequence === S.probeSequence && S.dialog.open && captureContext === context()) {
        if (attempt.status !== 409) window.LixityLog?.audioClient?.("reference_save_failed", attempt.id);
        status(error.message);
      }
    } finally {
      S.probeSaving = false;
      if (S.probeActive) S.renderProbe();
    }
  }
  S.referenceName = referenceName;
  S.referenceDuration = referenceDuration;
  S.renderReferenceQuality = renderReferenceQuality;
  S.inspectReferenceQuality = inspectReferenceQuality;
  S.referenceLabel = referenceLabel;
  S.referenceOptions = referenceOptions;
  S.playReference = playReference;
  S.updateVoiceCard = updateVoiceCard;
  S.renderActiveVoiceBadge = renderActiveVoiceBadge;
  S.deleteLibraryRecording = deleteLibraryRecording;
  S.renderReferenceList = renderReferenceList;
  S.probeContextMatches = probeContextMatches;
  S.activeProbePart = activeProbePart;
  S.probeHasTakes = probeHasTakes;
  S.probePartSeconds = probePartSeconds;
  S.probePartReady = probePartReady;
  S.probeAllReady = probeAllReady;
  S.renderProbe = renderProbe;
  S.selectProbePart = selectProbePart;
  S.generateVoiceProbe = generateVoiceProbe;
  S.resetVoiceProbe = resetVoiceProbe;
  S.exitVoiceProbe = exitVoiceProbe;
  S.confirmProbePart = confirmProbePart;
  S.saveVoiceProbe = saveVoiceProbe;
};
