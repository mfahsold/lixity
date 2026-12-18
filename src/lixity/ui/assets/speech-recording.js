/* Speech studio module: recording. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.recording = function(S) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
  function recordingFeedback(state, message, stateLabel) {
    if (!fields.recState) return;
    fields.recState.dataset.state = state;
    fields.recState.textContent = label(stateLabel || "record_state_" + state);
    fields.recState.hidden = state === "idle" && !S.speechReady;
    fields.recError.textContent = message || "";
    fields.recError.hidden = !message;
    // Keep recording errors beside their control instead of repeating the
    // same long explanation above the dialog's scrolling content.
    if (state === "failed" && message && fields.status.textContent === message) fields.status.hidden = true;
    var descriptions = (fields.recBtn.getAttribute("aria-describedby") || "").split(/\s+/).filter(function(id) {
      return id && id !== fields.recError.id;
    });
    if (message) descriptions.push(fields.recError.id);
    if (descriptions.length) fields.recBtn.setAttribute("aria-describedby", descriptions.join(" "));
    else fields.recBtn.removeAttribute("aria-describedby");
    if (state === "failed" || state === "busy") {
      var sequence = S.recordingSequence;
      requestAnimationFrame(function() {
        if (!S.dialog.open || S.mode !== "reference" || sequence !== S.recordingSequence || fields.recState.dataset.state !== state) return;
        // The fixed status above the scroller can grow after an error. Reveal
        // feedback inside the dialog without moving the underlying manuscript.
        var bounds = fields.panel.getBoundingClientRect(), button = fields.recBtn.getBoundingClientRect();
        var feedback = fields.recState.getBoundingClientRect(), top = Math.min(button.top, feedback.top);
        var bottom = Math.max(button.bottom, feedback.bottom), inset = 8;
        if (!fields.recError.hidden) {
          var errorBottom = fields.recError.getBoundingClientRect().bottom;
          if (errorBottom - top <= bounds.height - inset * 2) bottom = Math.max(bottom, errorBottom);
        }
        var offset = Math.max(0, bottom - (bounds.bottom - inset));
        // When all details do not fit, keep the button and concise state first.
        if (top - offset < bounds.top + inset) offset = top - bounds.top - inset;
        if (offset) fields.panel.scrollTop += offset;
      });
    }
  }
  function recordingDiagnostic(stage, errorName) {
    var event = {preflight: "recording_preflight_failed", capture_processor_runtime: "recording_capture_failed",
      capture_complete: "recording_finish_failed"}[stage] || "recording_start_failed";
    window.LixityLog?.audioClient?.(event);
    if (!window.LixityLog) return;
    var knownErrors = ["NotAllowedError", "PermissionDeniedError", "SecurityError", "NotFoundError", "NotReadableError",
      "OverconstrainedError", "ConstraintNotSatisfiedError", "AbortError", "InvalidStateError", "NotSupportedError",
      "InvalidAccessError", "OperationError", "TypeError", "RangeError", "ReferenceError", "SyntaxError", "Error"];
    var microphonePolicy = null;
    try {
      var policy = document.permissionsPolicy || document.featurePolicy;
      if (policy && typeof policy.allowsFeature === "function") {
        var allowed = policy.allowsFeature("microphone");
        if (typeof allowed === "boolean") microphonePolicy = allowed;
      }
    } catch (_) { /* An unavailable policy inspector is not a denied permission. */ }
    var audioState = S.audioCtx && S.audioCtx.state;
    // Never include Error objects/messages, URLs, device identities or captured data.
    window.LixityLog.error("Audio recording failed", {
      stage: stage,
      error_name: knownErrors.includes(errorName) ? errorName : "UnknownError",
      secure_context: window.isSecureContext === true,
      media_devices_available: !!navigator.mediaDevices,
      get_user_media_available: !!navigator.mediaDevices && typeof navigator.mediaDevices.getUserMedia === "function",
      audio_context_available: typeof (window.AudioContext || window.webkitAudioContext) === "function",
      audio_context_state: ["suspended", "running", "closed", "interrupted"].includes(audioState) ? audioState : null,
      microphone_policy: microphonePolicy,
      top_level: window.top === window
    });
  }
  function readReferenceFormat(value) {
    if (!value || !["sample_rate_hz", "channels", "sample_width_bits", "min_seconds", "max_seconds", "max_transcript_chars", "max_bytes"].every(function(key) {
      return Number.isSafeInteger(value[key]) && value[key] > 0;
    }) || value.min_seconds > value.max_seconds || value.channels !== 1 || value.sample_width_bits !== 16) return null;
    return value;
  }
  function referenceText(key) {
    return uiFormat("speech_" + key, {min:S.referenceFormat.min_seconds, max:S.referenceFormat.max_seconds,
      characters:new Intl.NumberFormat(document.documentElement.lang).format(S.referenceFormat.max_transcript_chars)});
  }
  function readReferenceRecording(value) {
    if (!S.referenceFormat || !value) return null;
    function secondsInRange(seconds) {
      return Number.isSafeInteger(seconds) && seconds >= S.referenceFormat.min_seconds && seconds <= S.referenceFormat.max_seconds;
    }
    if (!secondsInRange(value.default_seconds) ||
        (value.duration_seconds !== null && !secondsInRange(value.duration_seconds)) ||
        (value.reference_seconds !== null && !secondsInRange(value.reference_seconds)) ||
        typeof value.configuration_error !== "string") return null;
    return value;
  }
  function referenceTakeTarget() { return Math.min(60, S.referenceRecording?.duration_seconds || 0); }
  function canRecordVoice() {
    if (!S.speechReady || S.openedContext !== context()) return false;
    if (S.probeActive) return Boolean(S.probeState && S.probeState.script.status === "ready" && S.probeContextMatches());
    return Boolean(S.referenceRecording?.duration_seconds);
  }
  function recordingDurationChanged() {
    var input = fields.recording_duration;
    return S.referenceRecording && (input.validity.badInput || input.value !== String(S.referenceRecording.reference_seconds ?? ""));
  }
  var lastDesktopTakeDirty = false;
  function syncDesktopUnsavedTake() {
    var next = Boolean(S.importedTake || (typeof S.probeHasTakes === "function" && S.probeHasTakes()));
    if (window.LixityDesktopBridge && typeof window.LixityDesktopBridge.setUnsavedTakeDirty === "function") {
      window.LixityDesktopBridge.setUnsavedTakeDirty("speech", next);
      lastDesktopTakeDirty = next;
    } else if (next !== lastDesktopTakeDirty && window.lixityDesktop &&
        typeof window.lixityDesktop.setDirtyState === "function") {
      lastDesktopTakeDirty = next;
      window.lixityDesktop.setDirtyState({source: "unsaved_take", dirty: next}).catch(function() {
        lastDesktopTakeDirty = !next;
        window.LixityLog?.warn("Desktop unsaved take sync failed");
      });
    }
  }
  function recordingDurationHasTake() {
    return S.voiceSaving || S.isRecordingVoice || S.recordingPending || Boolean(S.importedTake) || S.probeHasTakes();
  }
  function updateRecordingDuration() {
    syncDesktopUnsavedTake();
    var hasTake = S.recordingDurationHasTake();
    var canEdit = !S.probeActive && S.referenceRecording && S.openedContext === context() && !S.profileSaving && !hasTake;
    fields.recording_duration.disabled = !canEdit;
    fields.recording_duration_save.disabled = !canEdit || (!S.recordingDurationChanged() && S.referenceRecording.duration_seconds !== null);
    fields.recording_duration_discard.disabled = S.profileSaving || hasTake || !S.recordingDurationChanged();
    fields.recording_duration_hint.textContent = S.referenceRecording ? uiFormat("speech_recording_duration_hint", {
      min:S.referenceFormat.min_seconds, max:S.referenceFormat.max_seconds, default:S.referenceRecording.default_seconds
    }) : label("recording_duration_unavailable");
    fields.recording_duration_error.textContent = S.recordingDurationHasTake() ? label("recording_duration_finish_take") :
      (S.referenceRecording?.configuration_error || "");
    fields.recording_duration_error.hidden = !fields.recording_duration_error.textContent;
  }
  function prepareRecordingDuration() {
    var input = fields.recording_duration;
    input.value = S.referenceRecording?.reference_seconds ?? "";
    input.min = S.referenceFormat?.min_seconds ?? "";
    input.max = S.referenceFormat?.max_seconds ?? "";
    input.placeholder = S.referenceRecording?.default_seconds ?? "";
    S.updateRecordingDuration();
    fields.recLimit.textContent = S.referenceRecording?.duration_seconds
      ? uiFormat("speech_record_limit", {max:S.referenceRecording.duration_seconds}) : label("recording_duration_unavailable");
    fields.recLimit.hidden = false;
    if (S.manuscriptTake && S.manuscriptTake.target_seconds !== S.referenceTakeTarget()) {
      S.manuscriptTake = null;
      fields.updatePromptText();
    }
  }
  function profileDraftMessage() {
    if (S.probeActive && S.probeHasTakes()) return "probe_unsaved";
    if (S.mode === "reference" && S.recordingDurationChanged()) return "recording_duration_unsaved";
    if (S.mode !== "profiles") return "";
    if (S.pronunciationPending()) return "pronunciation_pending";
    return S.profilesDirty ? "profiles_unsaved" : "";
  }
  function startRecordingTimer(limit, current, capture) {
    var started = performance.now(), checking = false, warned = false;
    function clock(seconds) {
      return String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0");
    }
    function tick() {
      var elapsed = Math.floor((performance.now() - started) / 1000);
      fields.recTimer.textContent = clock(Math.min(elapsed, limit)) + " / " + clock(limit);
      if (elapsed >= limit) { S.stopVoiceRecording(); return; }
      if (capture && typeof capture.recordingStatus === "function" && !checking) {
        checking = true;
        capture.recordingStatus().then(function(state) {
          if (current() && S.desktopAudioRecording && state && (state.auto_stopped || state.recording === false)) S.stopVoiceRecording();
        }).catch(function () {
          // Keep the independent duration limit active. Avoid logging every 250 ms.
          if (!warned && current()) {
            warned = true;
            window.LixityLog?.warn("Recording status unavailable; duration limit remains active");
          }
        }).finally(function() { checking = false; });
      }
    }
    fields.recBtn.disabled = false;
    actionLabel(fields.recBtn, "record_stop", "square"); fields.recBtn.classList.add("is-recording");
    fields.recBtn.dataset.help = label("record_stop_help");
    fields.recTimer.hidden = false;
    tick(); S.recTimerInterval = setInterval(tick, 250);
  }
  function cancelUnconfirmed() {
    window.LixityDesktopBridge.notifyFailure("speech_cancel_unconfirmed");
  }
  function releaseRecording() {
    if (S.desktopAudioRecording && window.lixityDesktop && window.lixityDesktop.audioCapture &&
        typeof window.lixityDesktop.audioCapture.cancelRecording === "function") {
      window.lixityDesktop.audioCapture.cancelRecording().catch(cancelUnconfirmed);
    }
    S.desktopAudioRecording = false;
    S.isRecordingVoice = false; S.recordingPending = false;
    clearInterval(S.recTimerInterval); S.recTimerInterval = null;
    if (S.audioProcessor) { S.audioProcessor.close(); S.audioProcessor = null; }
    if (S.audioSource) { S.audioSource.disconnect(); S.audioSource = null; }
    if (S.audioStream) { S.audioStream.getTracks().forEach(function(t) { t.stop(); }); S.audioStream = null; }
    if (fields.takeWidget) fields.takeWidget.clearLiveAnalyser();
    if (S.audioCtx) { void window.LixityAudioTake.closeCaptureContext(S.audioCtx); S.audioCtx = null; }
    fields.recBtn.disabled = !S.canRecordVoice();
    actionLabel(fields.recBtn, "record_start", "mic");
    fields.recBtn.classList.remove("is-recording");
    fields.recBtn.dataset.help = label("record_help");
    fields.recTimer.hidden = true;
    fields.promptControls.forEach(function(el) { el.disabled = false; });
    fields.saveVoiceBtn.disabled = S.probeActive ? !S.probePartReady(S.activeProbePart()) : !S.takeValid;
    actionLabel(fields.saveVoiceBtn, S.probeActive ? "probe_part_ready" : "record_save", S.probeActive ? "check" : "save");
    S.recordingFeedback("idle");
  }
  async function startVoiceRecording() {
    if (!S.canRecordVoice() || S.probeSaving || S.recordingPending || S.isRecordingVoice || S.voiceSaving) return;
    var seconds = S.probeActive ? S.probePartSeconds(S.activeProbePart()) : S.referenceRecording.duration_seconds;
    var spoken = S.probeActive ? S.activeProbePart().text :
      (S.sampleVariant === "custom" ? fields.customTextarea.value.trim() : fields.promptText.textContent.trim());
    if (!spoken) {
      S.recordingDiagnostic("preflight", "InvalidStateError");
      status(label("transcript_help")); S.recordingFeedback("failed", label("transcript_help")); return;
    }
    var desktopCapture = window.lixityDesktop && window.lixityDesktop.audioCapture &&
      typeof window.lixityDesktop.audioCapture.startRecording === "function" ? window.lixityDesktop.audioCapture : null;
    if (!desktopCapture && (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function")) {
      S.recordingDiagnostic("preflight", "NotSupportedError");
      status(label("mic_unavailable")); S.recordingFeedback("failed", label("mic_unavailable")); return;
    }
    var sequence = ++S.recordingSequence, captureContext = context(), refocus = document.activeElement === fields.recBtn;
    function current() {
      return sequence === S.recordingSequence && S.dialog.open && S.mode === "reference" && captureContext === context();
    }
    function restoreRecordFocus() {
      if (refocus && current() && document.activeElement === body) fields.recBtn.focus({preventScroll:true});
    }
    S.recordingPending = true; fields.recBtn.disabled = true; status(label("mic_pending"));
    S.recordingFeedback("busy");
    if (desktopCapture) {
      try {
        var preferredDevice = S.nativeMicrophoneInventory() ? S.preferredMicrophone || fields.microphone_device.value || null : null;
        var nativeStatus = await desktopCapture.startRecording(preferredDevice,
          S.probeActive ? "voice-probe-" + S.activeProbePart().index + ".wav" : "author-voice.wav", seconds);
        if (!current()) {
          desktopCapture.cancelRecording().catch(cancelUnconfirmed);
          return;
        }
        S.desktopAudioRecording = true; S.isRecordingVoice = true; S.recordingPending = false;
        S.clearVoiceTake(); S.takeTokens = tokens();
        S.takeTranscript = spoken;
        fields.promptControls.forEach(function(el) { el.disabled = true; });
        fields.audio.pause(); fields.takeCard.hidden = false;
        var nativeLimit = nativeStatus?.max_duration_seconds;
        S.startRecordingTimer(Number.isSafeInteger(nativeLimit) && nativeLimit > 0 ?
          Math.min(nativeLimit, seconds) : seconds, current, desktopCapture);
        restoreRecordFocus();
        status(label("record_running"));
        S.recordingFeedback("recording");
        return;
      } catch (err) {
        if (sequence !== S.recordingSequence) return;
        S.recordingDiagnostic("microphone_request", err && err.name);
        S.releaseRecording();
        restoreRecordFocus();
        status(label("mic_failed"));
        S.recordingFeedback("failed", label("mic_failed"));
        return;
      }
    }
    var stage = "audio_context_create";
    try {
      var AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      S.audioCtx = new AudioCtxClass({sampleRate: S.referenceFormat.sample_rate_hz});
      stage = "audio_context_resume";
      await S.audioCtx.resume();
      if (!current()) return;
      stage = "microphone_request";
      var stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false}});
      if (!current()) {
        stream.getTracks().forEach(function(t) { t.stop(); }); return;
      }
      S.audioStream = stream;
      stage = "audio_source_create";
      S.audioSource = S.audioCtx.createMediaStreamSource(stream);
      stage = "capture_processor_create";
      var capture = await window.LixityAudioTake.openPcmCapture(S.audioCtx, function(samples) {
        if (!S.isRecordingVoice || !current()) return;
        var limit = seconds * S.audioCtx.sampleRate;
        var remaining = limit - S.totalRecordedSamples;
        if (remaining <= 0) return;
        var chunk = samples.subarray(0, remaining);
        S.recordedChunks.push(chunk); S.totalRecordedSamples += chunk.length;
        if (S.totalRecordedSamples >= limit) S.stopVoiceRecording();
      }, function() {
        if (!current()) return;
        S.recordingDiagnostic("capture_processor_runtime", "OperationError");
        S.releaseRecording();
        status(label("mic_failed")); S.recordingFeedback("failed", label("mic_failed"));
      });
      if (!current()) {
        capture.close();
        if (sequence === S.recordingSequence) S.releaseRecording();
        return;
      }
      S.audioProcessor = capture;
      stage = "analyser_create";
      var analyser = S.audioCtx.createAnalyser(); analyser.fftSize = 256; S.audioSource.connect(analyser);
      S.recordedChunks = []; S.totalRecordedSamples = 0; S.isRecordingVoice = true; S.recordingPending = false;
      S.clearVoiceTake(); S.takeTokens = tokens();
      S.takeTranscript = spoken;
      fields.promptControls.forEach(function(el) { el.disabled = true; });
      fields.audio.pause(); fields.takeCard.hidden = false;
      fields.takeWidget.setLiveAnalyser(analyser);
      stage = "capture_connect";
      S.audioProcessor.connect(S.audioSource);
      S.startRecordingTimer(seconds, current);
      restoreRecordFocus();
      status(label("record_running"));
      S.recordingFeedback("recording");
    } catch (err) {
      if (sequence !== S.recordingSequence) return;
      S.recordingDiagnostic(stage, err && err.name);
      S.releaseRecording();
      restoreRecordFocus();
      var key = stage !== "microphone_request" ? "mic_failed" :
        ["NotAllowedError", "PermissionDeniedError", "SecurityError"].includes(err && err.name) ? "mic_permission" :
        err && err.name === "NotFoundError" ? "mic_missing" : err && err.name === "NotReadableError" ? "mic_busy" : "mic_failed";
      status(label(key));
      S.recordingFeedback("failed", label(key));
    }
  }
  function presentRecordedTake(take, bound) {
    S.voiceSaving = false;
    S.presentImportedTake(take, bound);
    S.recordingFeedback("recorded");
    var reason = window.LixityAudioTake.referenceEligibility(take, S.referenceFormat).reason;
    if (reason === "format" || reason === "duration") {
      S.recordingDiagnostic("capture_complete", reason === "format" ? "NotSupportedError" : "InvalidStateError");
    } else {
      window.LixityLog?.audioClient?.("author_recording_ready");
    }
  }
  async function stopVoiceRecording() {
    if (!S.isRecordingVoice) return;
    if (S.desktopAudioRecording) {
      S.desktopAudioRecording = false;
      var desktopSequence = S.openSequence, desktopSerial = S.recordingSequence, desktopBound = Object.assign({}, S.takeTokens);
      S.releaseRecording();
      S.voiceSaving = true; fields.recBtn.disabled = fields.saveVoiceBtn.disabled = true;
      try {
        var raw = await window.lixityDesktop.audioCapture.stopRecording();
        var blob = window.LixityDesktopBridge && typeof window.LixityDesktopBridge.decodeBase64Wav === "function"
          ? window.LixityDesktopBridge.decodeBase64Wav(raw)
          : new Blob([Uint8Array.from(atob(raw.wav_base64), function(c) { return c.charCodeAt(0); })], {type: "audio/wav"});
        var desktopTake = await window.LixityAudioTake.create(blob,
          {filename: (raw && raw.filename) || (S.probeActive ? "voice-probe-" + S.activeProbePart().index + ".wav" : "author-voice.wav"), transcript: S.takeTranscript, transcript_status: S.takeTranscript ? "draft" : "missing"});
        if (desktopSequence !== S.openSequence || desktopSerial !== S.recordingSequence || !S.dialog.open || !S.matchingTakeContext(desktopBound)) return;
        S.presentRecordedTake(desktopTake, desktopBound);
      } catch (error) {
        if (desktopSequence === S.openSequence && desktopSerial === S.recordingSequence && S.dialog.open) {
          S.recordingDiagnostic("capture_complete", error && error.name);
          status(label("take_invalid")); S.recordingFeedback("failed", label("take_invalid"), "record_state_recorded");
        }
      } finally {
        S.voiceSaving = false;
        if (desktopSequence === S.openSequence && S.dialog.open) { fields.recBtn.disabled = !S.canRecordVoice(); fields.saveVoiceBtn.disabled = S.probeActive ? !S.probePartReady(S.activeProbePart()) : !S.takeValid; }
      }
      return;
    }
    var sampleRate = S.audioCtx && S.audioCtx.sampleRate;
    var sequence = S.openSequence, serial = S.recordingSequence, bound = Object.assign({}, S.takeTokens);
    S.releaseRecording();
    if (!sampleRate || S.totalRecordedSamples < 1000) {
      S.recordingDiagnostic("capture_complete", "NotReadableError");
      status(label("record_empty"));
      S.recordingFeedback("failed", label("record_empty"), "record_state_recorded"); return;
    }
    S.voiceSaving = true; fields.recBtn.disabled = fields.saveVoiceBtn.disabled = true;
    try {
      var wavBytes = window.LixityAudioTake.encodeWav(S.recordedChunks, S.totalRecordedSamples, sampleRate);
      S.recordedChunks = []; S.totalRecordedSamples = 0;
      var take = await window.LixityAudioTake.create(new Blob([wavBytes], {type:"audio/wav"}),
        {filename:S.probeActive ? "voice-probe-" + S.activeProbePart().index + ".wav" : "author-voice.wav", transcript:S.takeTranscript, transcript_status:S.takeTranscript ? "draft" : "missing"});
      if (sequence !== S.openSequence || serial !== S.recordingSequence || !S.dialog.open || !S.matchingTakeContext(bound)) return;
      S.presentRecordedTake(take, bound);
    } catch (error) {
      if (sequence === S.openSequence && serial === S.recordingSequence && S.dialog.open) {
        S.recordingDiagnostic("capture_complete", error && error.name);
        status(label("take_invalid")); S.recordingFeedback("failed", label("take_invalid"), "record_state_recorded");
      }
    } finally {
      S.voiceSaving = false;
      if (sequence === S.openSequence && S.dialog.open) { fields.recBtn.disabled = !S.canRecordVoice(); fields.saveVoiceBtn.disabled = S.probeActive ? !S.probePartReady(S.activeProbePart()) : !S.takeValid; }
    }
  }
  function referenceSaved(res) {
    if (!res || !res.reference) return false;
    if (res.activation && res.activation.state === "activated") { location.reload(); return true; }
    // Saving a take and assigning it to a profile are distinct outcomes.
    if (res.reference.quality) S.referenceQuality.set(res.reference.id, res.reference.quality);
    S.allReferences = (res.references || []).concat(S.allReferences.filter(function(reference) { return reference.kind === "set"; }));
    S.renderReferenceList(S.allReferences); S.referenceOptions(fields.reference_id.value);
    S.renderActiveVoiceBadge(); S.updateVoiceCard();
    status(label("record_saved_not_active"));
    return true;
  }
  function refreshImportedTake(edited) {
    if (!S.importedTake) return;
    if (edited) fields.take_confirmed.checked = false;
    var text = fields.takeTranscriptInput.value;
    try {
      S.importedTake = window.LixityAudioTake.withTranscript(S.importedTake, text,
        fields.take_confirmed.checked ? "confirmed" : text.trim() ? "draft" : "missing");
      if (S.probeActive && S.probeState) {
        var part = S.activeProbePart();
        part.take = S.importedTake; part.tokens = Object.assign({}, S.takeTokens);
        S.renderProbe();
      }
      var eligibility = window.LixityAudioTake.referenceEligibility(S.importedTake, S.referenceFormat);
      S.takeValid = eligibility.eligible;
      fields.takeNotice.textContent = eligibility.reason === "duration" || eligibility.reason === "transcript" ?
        S.referenceText("take_" + eligibility.reason) : label(eligibility.reason ? "take_" + eligibility.reason : "take_ready");
    } catch (_) { S.takeValid = false; fields.takeNotice.textContent = label("take_invalid"); }
    fields.takeNotice.hidden = false;
    fields.saveVoiceBtn.disabled = !S.takeValid || S.voiceSaving || !S.matchingTakeContext(S.takeTokens) ||
      (S.probeActive && !S.probePartReady(S.activeProbePart()));
  }
  async function exportVoiceTake(kind) {
    if (!S.importedTake || S.isRecordingVoice || S.recordingPending || S.probeSaving) return;
    try {
      var text = fields.takeTranscriptInput.value;
      var take = window.LixityAudioTake.withTranscript(S.importedTake, text,
        fields.take_confirmed.checked ? "confirmed" : text.trim() ? "draft" : "missing");
      await window.LixityAudioTake.download(take, kind);
    } catch (_) { status(label("take_export_failed")); }
  }
  function clearVoiceTake(keepProbePart) {
    ++S.takeImportSequence;
    if (S.probeActive && S.probeState && !keepProbePart) {
      var part = S.activeProbePart();
      if (part) { part.take = null; part.tokens = null; }
    }
    S.importedTake = null; S.trimSource = null; S.takeTokens = null;
    S.lastRecordedWavBlob = null; S.takeValid = false; S.takeTranscript = "";
    fields.takePlayer.pause();
    fields.takePlayer.removeAttribute("src"); fields.takePlayer.load();
    if (S.takeUrl) { URL.revokeObjectURL(S.takeUrl); S.takeUrl = null; }
    fields.takeCard.hidden = fields.takeExports.hidden = fields.take_trim.hidden = fields.takeDiscard.hidden = true;
    fields.takeStats.textContent = fields.takeTranscriptInput.value = "";
    fields.takeTranscriptInput.closest("details").open = false;
    fields.take_confirmed.checked = false;
    fields.take_confirmed.closest("label").hidden = fields.takeNotice.hidden = true;
    fields.saveVoiceBtn.disabled = true;
    S.updateRecordingDuration();
    if (S.probeActive) S.renderProbe();
  }
  function discardVoiceTake() {
    if (!S.importedTake || S.isRecordingVoice || S.recordingPending || S.probeSaving) return;
    if (S.voiceSaving || S.probeSaving) { status(label("saving")); return; }
    S.clearVoiceTake();
    fields.upload_voice_file.value = fields.take_metadata_file.value = fields.upload_voice_transcript.value = "";
    S.recordingFeedback("idle");
    status(label("take_discarded"));
    (fields.recBtn.disabled ? fields.heading : fields.recBtn).focus();
  }
  function presentImportedTake(take, bound, original) {
    if (S.isRecordingVoice || S.recordingPending || S.probeSaving || S.voiceSaving) return;
    fields.audio.pause(); fields.takePlayer.pause();
    var nextUrl = URL.createObjectURL(take.blob);
    if (S.takeUrl) URL.revokeObjectURL(S.takeUrl);
    S.takeUrl = nextUrl; S.importedTake = take; S.takeTokens = Object.assign({}, bound);
    S.lastRecordedWavBlob = take.blob; fields.takePlayer.src = S.takeUrl;
    fields.takePlayer.hidden = false; fields.takeWidget.refresh();
    var audio = take.metadata.audio;
    fields.takeStats.textContent = label("audit_duration") + ": " + audio.duration_seconds.toFixed(1) + " s · " + audio.sample_rate_hz + " Hz · " + audio.channels + " ch · " + audio.sample_width_bits + "-bit PCM";
    fields.takeTranscriptInput.value = take.transcript;
    fields.takeTranscriptInput.closest("details").open = true;
    fields.take_confirmed.closest("label").hidden = false;
    fields.take_confirmed.checked = take.transcript_status === "confirmed";
    fields.takeCard.hidden = fields.takeExports.hidden = fields.takeDiscard.hidden = false;
    S.refreshImportedTake(false);
    S.trimSource = original || null;
    fields.take_trim.hidden = !S.trimSource && (!S.referenceFormat || !window.LixityAudioTake.matchesReferenceFormat(audio, S.referenceFormat) ||
      audio.duration_seconds <= S.referenceFormat.min_seconds || audio.duration_seconds > S.trimLimitSeconds);
    fields.take_trim.open = Boolean(S.trimSource);
    fields.trim_controls.hidden = Boolean(S.trimSource);
    fields.trim_restore.hidden = !S.trimSource;
    fields.take_trim_start.value = "0";
    fields.take_trim_end.value = S.referenceFormat ? String(Math.floor(Math.min(S.referenceFormat.max_seconds, audio.duration_seconds) * 1000) / 1000) : "";
    window.LixityComponents.setStatus(fields.trim_status, "");
    S.updateRecordingDuration();
    status(label("take_loaded"));
  }
  function audioBase64(blob) {
    return new Promise(function(resolve, reject) {
      var reader = new FileReader();
      reader.onload = function() { resolve(String(reader.result).split(",")[1]); };
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }
  async function trimVoiceTake() {
    if (!S.referenceFormat || !S.trimLimitSeconds || !S.importedTake || S.trimSource || S.probeSaving || S.voiceSaving || S.isRecordingVoice || S.recordingPending || !S.matchingTakeContext(S.takeTokens)) return;
    var prior = S.importedTake, bound = Object.assign({}, S.takeTokens), sequence = S.openSequence;
    var audio = prior.metadata.audio, rate = audio.sample_rate_hz, feedback = fields.trim_status;
    var start = Math.round(fields.take_trim_start.valueAsNumber * rate), end = Math.round(fields.take_trim_end.valueAsNumber * rate);
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end > audio.frames ||
        end - start < rate * S.referenceFormat.min_seconds || end - start > rate * S.referenceFormat.max_seconds ||
        (start === 0 && end === audio.frames)) {
      window.LixityComponents.setStatus(feedback, S.referenceText("take_trim_range"), "err");
      return;
    }
    function current() { return sequence === S.openSequence && S.dialog.open && S.matchingTakeContext(bound); }
    S.voiceSaving = true;
    [fields.recBtn, fields.saveVoiceBtn, fields.take_confirmed, fields.takeTranscriptInput,
      fields.take_trim_start, fields.take_trim_end].forEach(function(input) { input.disabled = true; });
    window.LixityComponents.setButtonPending(fields.trim_apply, true);
    window.LixityComponents.setStatus(feedback, label("take_trim_pending"), "loading");
    try {
      var encoded = await S.audioBase64(prior.blob);
      if (!current()) return;
      var res = await request("audio-take-trim", Object.assign({}, bound, {audio:encoded, start_frame:start, end_frame:end}));
      if (!current()) return;
      var bytes = Uint8Array.from(atob(res.audio), function(c) { return c.charCodeAt(0); });
      var name = audio.filename.slice(0, -4).slice(0, 168) + "-excerpt.wav";
      var take = await window.LixityAudioTake.create(new Blob([bytes], {type:"audio/wav"}), {filename:name});
      if (!current()) return;
      if (take.metadata.audio.frames !== end - start) throw new Error("Unexpected excerpt length");
      S.voiceSaving = false;
      S.presentImportedTake(take, bound, prior);
      window.LixityComponents.setStatus(feedback, label("take_trim_ready"), "ok");
      fields.takeTranscriptInput.disabled = false;
      fields.takeTranscriptInput.focus({preventScroll:true});
    } catch (_) {
      if (current()) window.LixityComponents.setStatus(feedback, label("take_trim_failed"), "err");
    } finally {
      S.voiceSaving = false;
      [fields.take_confirmed, fields.takeTranscriptInput, fields.take_trim_start,
        fields.take_trim_end].forEach(function(input) { input.disabled = false; });
      window.LixityComponents.setButtonPending(fields.trim_apply, false);
      if (current()) { fields.recBtn.disabled = !S.canRecordVoice(); fields.saveVoiceBtn.disabled = S.probeActive ? !S.probePartReady(S.activeProbePart()) : !S.takeValid; }
    }
  }
  function matchingTakeContext(bound) {
    var current = tokens();
    return bound && bound.project_token === current.project_token && bound.source_sha256 === current.source_sha256;
  }
  async function receiveTake(detail) {
    if (S.probeSaving || !S.matchingTakeContext(detail.context)) return;
    var serial = ++S.takeImportSequence, bound = Object.assign({}, detail.context);
    try {
      var take = await window.LixityAudioTake.validate(detail.take);
      if (serial !== S.takeImportSequence || !S.matchingTakeContext(bound)) return;
      if (S.dialog && S.dialog.open) {
        if (S.profileSaving || S.voiceSaving || S.isRecordingVoice || S.recordingPending || !S.switchMode("reference")) return;
      } else await S.open("reference");
      if (serial !== S.takeImportSequence || !S.matchingTakeContext(bound) || !S.dialog.open || !S.speechReady) return;
      S.presentImportedTake(take, bound);
    } catch (_) { if (S.dialog && S.dialog.open && S.matchingTakeContext(bound)) status(label("take_invalid")); }
  }
  async function saveVoiceTake() {
    if (S.probeActive) { S.confirmProbePart(); return; }
    if (!S.lastRecordedWavBlob || !S.takeValid || S.voiceSaving) return;
    if (!S.matchingTakeContext(S.takeTokens)) { status(label("take_context")); return; }
    if (S.importedTake) { S.refreshImportedTake(false); if (!S.takeValid) return; }
    var savedBlob = S.lastRecordedWavBlob, spoken = fields.takeTranscriptInput.value.trim(), sequence = S.openSequence, captureContext = context();
    var bound = Object.assign({}, S.takeTokens);
    var attempt = {};
    S.voiceSaving = true; fields.recBtn.disabled = true;
    if (fields.saveVoiceBtn) fields.saveVoiceBtn.disabled = true;
    status(label("saving"));
    try {
      var b64Wav = await S.audioBase64(savedBlob);
      if (sequence !== S.openSequence || !S.dialog.open || captureContext !== context()) return;
      if (!spoken) throw new Error(label("transcript_help"));
      var res = await request("audio-microphone", Object.assign({}, bound, {
        action: "save_reference",
        audio: b64Wav,
        transcript: spoken,
        profile_id: (S.settings && S.settings.selected) || "default"
      }), null, attempt);
      if (sequence !== S.openSequence || !S.dialog.open || captureContext !== context()) return;
      if (S.referenceSaved(res)) S.clearVoiceTake();
    } catch (err) {
      if (sequence === S.openSequence && S.dialog.open && captureContext === context()) {
        if (attempt.status !== 409) window.LixityLog?.audioClient?.("reference_save_failed", attempt.id);
        status(err.message);
      }
    }
    finally {
      S.voiceSaving = false;
      S.updateRecordingDuration();
      if (sequence === S.openSequence && S.dialog.open) { fields.recBtn.disabled = !S.canRecordVoice(); if (fields.saveVoiceBtn) fields.saveVoiceBtn.disabled = S.probeActive ? !S.probePartReady(S.activeProbePart()) : !S.takeValid; }
    }
  }
  S.recordingFeedback = recordingFeedback;
  S.recordingDiagnostic = recordingDiagnostic;
  S.readReferenceFormat = readReferenceFormat;
  S.referenceText = referenceText;
  S.readReferenceRecording = readReferenceRecording;
  S.referenceTakeTarget = referenceTakeTarget;
  S.canRecordVoice = canRecordVoice;
  S.recordingDurationChanged = recordingDurationChanged;
  S.recordingDurationHasTake = recordingDurationHasTake;
  S.updateRecordingDuration = updateRecordingDuration;
  S.prepareRecordingDuration = prepareRecordingDuration;
  S.profileDraftMessage = profileDraftMessage;
  S.startRecordingTimer = startRecordingTimer;
  S.releaseRecording = releaseRecording;
  S.startVoiceRecording = startVoiceRecording;
  S.presentRecordedTake = presentRecordedTake;
  S.stopVoiceRecording = stopVoiceRecording;
  S.referenceSaved = referenceSaved;
  S.refreshImportedTake = refreshImportedTake;
  S.exportVoiceTake = exportVoiceTake;
  S.clearVoiceTake = clearVoiceTake;
  S.discardVoiceTake = discardVoiceTake;
  S.presentImportedTake = presentImportedTake;
  S.audioBase64 = audioBase64;
  S.trimVoiceTake = trimVoiceTake;
  S.matchingTakeContext = matchingTakeContext;
  S.receiveTake = receiveTake;
  S.saveVoiceTake = saveVoiceTake;
};
