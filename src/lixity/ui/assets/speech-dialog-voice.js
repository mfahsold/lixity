/* Speech studio module: dialogVoice. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.dialogVoice = function(S) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
    S.dialog = node("dialog", body, "lixity-modal"); S.dialog.id = "modal-speech"; S.dialog.setAttribute("aria-labelledby", "speech-title");
    var card = node("div", S.dialog, "modal-card"), header = node("div", card, "modal-header");
    fields.heading = node("h3", header, "", label("title")); fields.heading.id = "speech-title";
    fields.heading.tabIndex = -1;
    var close = button(header, "close", closeAudioSurface);
    close.className = "modal-close";
    close.textContent = "✕";
    var closeLabel = uiLabel("modal_close");
    if (!closeLabel || closeLabel === "modal_close") closeLabel = label("close");
    close.setAttribute("aria-label", closeLabel);
    close.setAttribute("title", closeLabel);
    close.setAttribute("aria-keyshortcuts", "Escape");
    fields.project_audio_tabs = node("div", card, "modal-tabs speech-project-tabs");
    fields.reader_audio_tabs = node("div", card, "modal-tabs speech-reader-tabs");
    fields.tabs = {};
    fields.status = node("p", card, "ctl-status modal-intro"); fields.status.id = "speech-status"; fields.status.setAttribute("role", "status"); fields.status.setAttribute("aria-live", "polite");
    var content = node("div", card, "modal-body"); fields.panel = content;
    content.id = "speech-panel"; content.setAttribute("role", "tabpanel");
    function setupTabs(container, manuscript) {
      container.setAttribute("role", "tablist");
      container.setAttribute("aria-label", label("action_title"));
      Object.entries(surfaces).forEach(function([key, surface]) {
        if (Boolean(surface.manuscript) !== manuscript) return;
        var tab = node("button", container, "modal-tab-btn");
        actionLabel(tab, surface.label, surface.icon);
        tab.type = "button"; tab.id = "speech-tab-" + surface.tab;
        tab.setAttribute("role", "tab"); tab.setAttribute("aria-controls", content.id);
        tab.addEventListener("click", function() { S.switchMode(key); });
        fields.tabs[key] = tab;
      });
      initKeyboardTabs(container, '[role="tab"]', false);
    }
    setupTabs(fields.project_audio_tabs, false);
    setupTabs(fields.reader_audio_tabs, true);
    fields.tabs.output.dataset.speechAction = "output_title";
    fields.reader_shortcut = node("div", content, "row speech-project-shortcut");
    button(fields.reader_shortcut, "go_to_manuscript_audio", function() {
      if (S.switchMode("reader")) fields.export_scope.value = "preview";
    }, "headphones").id = "speech-tab-reader";
    fields.reader_context = node("div", content, "ctl-group speech-reader-context");
    fields.project_profile_summary = node("div", fields.reader_context, "row speech-profile-summary");
    fields.project_profile_name = node("p", fields.project_profile_summary, "ctl-note");
    fields.project_profile_name.id = "speech-project-profile";
    button(fields.project_profile_summary, "profiles_title", function() {
      if (!closeAudioSurface()) return;
      switchActiveView("project", true);
      fields.project_profiles_action.focus({preventScroll:true});
      S.open("profiles");
    }, "sliders").id = "speech-edit-project-voice";

    fields.reference_section = node("div", content, "author-voice-studio");
    fields.reference_section.hidden = true;
    var introCard = node("div", fields.reference_section, "voice-studio-intro");
    node("p", introCard, "ctl-note", label("record_author_intro"));
    fields.active_voice_badge = node("div", fields.reference_section, "voice-active-card");
    fields.probe_section = node("section", fields.reference_section, "settings-section voice-probe-section");
    fields.probe_section.id = "voice-calibration-probe"; fields.probe_section.hidden = true;
    node("h4", fields.probe_section, "section-heading", label("voice_probe_title"));
    node("p", fields.probe_section, "ctl-note", label("voice_probe_intro"));
    var probeControls = node("div", fields.probe_section, "row voice-probe-controls");
    fields.probe_target = field(probeControls, "probe_target", "number");
    fields.probe_target.min = "120"; fields.probe_target.max = "180"; fields.probe_target.step = "1"; fields.probe_target.value = "150";
    fields.probe_target.disabled = true;
    fields.probe_generate = button(probeControls, "voice_probe_generate", S.generateVoiceProbe, "sparkles");
    fields.probe_generate.id = "speech-probe-generate"; fields.probe_generate.disabled = true;
    fields.probe_exit = button(probeControls, "voice_probe_exit", S.exitVoiceProbe, "x");
    fields.probe_exit.id = "speech-probe-exit";
    fields.probe_summary = node("p", fields.probe_section, "ctl-note"); fields.probe_summary.id = "speech-probe-summary";
    fields.probe_warning = node("p", fields.probe_section, "ctl-note voice-probe-warning");
    fields.probe_warning.id = "speech-probe-status"; fields.probe_warning.setAttribute("role", "status"); fields.probe_warning.hidden = true;
    fields.probe_part_nav = node("div", fields.probe_section, "segmented-buttons voice-probe-parts");
    fields.probe_part_nav.id = "speech-probe-parts"; fields.probe_part_nav.setAttribute("role", "group");
    fields.probe_part_nav.setAttribute("aria-label", label("voice_probe_parts"));
    var activeProbeCard = node("div", fields.probe_section, "voice-reading-card voice-probe-card");
    fields.probe_active_label = node("h5", activeProbeCard, "voice-reading-label");
    fields.probe_active_label.id = "speech-probe-active-label";
    fields.probe_script = node("p", activeProbeCard, "voice-prompt-text"); fields.probe_script.id = "speech-probe-script";
    fields.probe_script.setAttribute("aria-labelledby", fields.probe_active_label.id);
    fields.probe_terms = node("p", activeProbeCard, "ctl-note voice-probe-terms"); fields.probe_terms.hidden = true;
    fields.probe_pronunciations = node("p", activeProbeCard, "ctl-note voice-probe-pronunciations");
    fields.probe_pronunciations.hidden = true;
    var probeOptions = node("div", fields.probe_section, "settings-grid voice-probe-options");
    fields.probe_fallback = field(probeOptions, "probe_fallback", "select");
    fields.probe_fallback.id = "speech-probe-fallback";
    fields.probe_fallback.addEventListener("change", function() {
      if (!S.probeState) return;
      S.probeState.fallback = Number(fields.probe_fallback.value); S.renderProbe();
    });
    node("p", probeOptions, "ctl-note", label("probe_fallback_help"));
    fields.probe_retention = window.LixityComponents.createField(fields.probe_section,
      {label:label("probe_retention"), type:"checkbox", id:"speech-probe-retention"});
    fields.probe_retention.addEventListener("change", S.renderProbe);
    fields.probe_save = button(fields.probe_section, "voice_probe_save", S.saveVoiceProbe, "save");
    fields.probe_save.id = "speech-probe-save"; fields.probe_save.classList.add("primary"); fields.probe_save.disabled = true;
    var textCard = node("div", fields.reference_section, "voice-reading-card");
    fields.reference_text_card = textCard;
    var textHeader = node("div", textCard, "voice-reading-header");
    fields.promptLabel = node("span", textHeader, "voice-reading-label");
    var sampleSwitcher = node("div", textHeader, "segmented-buttons");
    var btnFull = node("button", sampleSwitcher, "seg-btn active", label("sample_full"));
    var btnShort = node("button", sampleSwitcher, "seg-btn", label("sample_short"));
    var btnCustom = node("button", sampleSwitcher, "seg-btn", label("sample_custom"));
    btnFull.type = btnShort.type = btnCustom.type = "button";
    var btnManuscript = node("button", sampleSwitcher, "seg-btn", label("sample_manuscript"));
    btnManuscript.type = "button";
    btnManuscript.id = "speech-sample-manuscript";
    var manuscriptControls = node("div", textCard, "row voice-probe-controls");
    var rate = field(manuscriptControls, "reference_take_rate", "number");
    rate.min = "60"; rate.max = "250"; rate.step = "any"; rate.required = true; rate.value = "130";
    rate.addEventListener("input", function() {
      S.manuscriptTake = null; ++S.manuscriptTakeRequest; updatePromptText();
    });
    var suggest = button(manuscriptControls, "reference_take_generate", generateManuscriptTake, "sparkles");
    suggest.id = "speech-reference-take-generate";
    var shorter = button(textCard, "reference_take_shorter", function() {
      S.manuscriptTakeShort = !S.manuscriptTakeShort;
      updatePromptText();
    });
    shorter.id = "speech-reference-take-shorter";
    var estimate = node("p", textCard, "ctl-note");
    estimate.id = "speech-reference-take-estimate";
    estimate.setAttribute("aria-live", "polite");
    estimate.after(shorter);
    async function generateManuscriptTake() {
      var target = S.referenceTakeTarget();
      if (!S.speechReady || !target || !S.valid(S.generation) || S.probeActive ||
          S.isRecordingVoice || S.recordingPending || S.voiceSaving || !rate.reportValidity()) return;
      var serial = S.generation, sequence = ++S.manuscriptTakeRequest, wordsPerMinute = rate.valueAsNumber;
      S.manuscriptTake = null;
      updatePromptText();
      estimate.hidden = false;
      estimate.textContent = label("loading");
      try {
        var response = await request("voice-reference-take", Object.assign({}, tokens(), {
          target_seconds:target, words_per_minute:wordsPerMinute
        }));
        if (!S.valid(serial) || sequence !== S.manuscriptTakeRequest || target !== S.referenceTakeTarget()) return;
        S.manuscriptTake = response.take;
        S.manuscriptTakeShort = false;
        updatePromptText();
      } catch (error) {
        if (S.valid(serial) && sequence === S.manuscriptTakeRequest && S.sampleVariant === "manuscript") {
          estimate.hidden = false;
          estimate.textContent = error.message;
        }
      }
    }
    var promptBox = node("div", textCard, "voice-prompt-box");
    fields.promptText = node("p", promptBox, "voice-prompt-text");
    fields.promptText.id = "speech-reference-prompt";
    fields.customTextarea = node("textarea", promptBox, "ctl voice-custom-text");
    fields.customTextarea.rows = 4;
    fields.customTextarea.hidden = true;
    function updatePromptText() {
      fields.promptLabel.textContent = label("sample_" + (S.sampleVariant === "phonetic" ? "full" : S.sampleVariant));
      [btnFull, btnShort, btnCustom, btnManuscript].forEach(function(el, index) {
        var selected = ["phonetic", "short", "custom", "manuscript"][index] === S.sampleVariant;
        el.setAttribute("aria-pressed", String(selected)); el.classList.toggle("active", selected);
      });
      var custom = S.sampleVariant === "custom";
      fields.promptText.hidden = custom;
      fields.customTextarea.hidden = !custom;
      var manuscript = S.sampleVariant === "manuscript";
      var selection = manuscript && S.manuscriptTake?.selection;
      manuscriptControls.hidden = !manuscript;
      promptBox.hidden = manuscript && !selection;
      estimate.textContent = selection ? (S.manuscriptTakeShort ? "" : uiFormat("speech_reference_take_estimate", {
        seconds:new Intl.NumberFormat(document.documentElement.lang).format(selection.estimated_seconds), chapter:selection.chapter
      })) : manuscript && S.manuscriptTake ? label("reference_take_insufficient") : "";
      estimate.hidden = !estimate.textContent;
      shorter.hidden = !selection?.shorter_text;
      shorter.textContent = label(S.manuscriptTakeShort ? "reference_take_full" : "reference_take_shorter");
      fields.promptText.textContent = manuscript
        ? (S.manuscriptTakeShort ? selection?.shorter_text : selection?.text) || ""
        : S.calibrationTexts?.[S.sampleVariant] || "";
      if (custom && !fields.customTextarea.value) fields.customTextarea.value = S.calibrationTexts?.short || "";
    }
    [[btnFull, "phonetic"], [btnShort, "short"], [btnCustom, "custom"], [btnManuscript, "manuscript"]].forEach(function([button, variant]) {
      button.addEventListener("click", function() { S.sampleVariant = variant; updatePromptText(); });
    });
    fields.updatePromptText = updatePromptText;
    fields.resetManuscriptTake = function() {
      S.manuscriptTake = null; S.manuscriptTakeShort = false; ++S.manuscriptTakeRequest; rate.value = "130";
    };
    fields.promptControls = [btnFull, btnShort, btnCustom, btnManuscript, fields.customTextarea, rate, suggest, shorter];
    fields.customTextarea.setAttribute("aria-label", label("sample_custom"));
    fields.promptControls.forEach(function(el) { el.dataset.help = label("transcript_help"); });
    updatePromptText();
    var recControls = node("div", fields.reference_section, "voice-record-controls");
    fields.recLimit = node("p", fields.reference_section, "ctl-note");
    fields.recLimit.id = "speech-record-limit"; fields.recLimit.hidden = true;
    recControls.before(fields.recLimit);
    fields.recBtn = node("button", recControls, "ctl ctl-danger voice-rec-btn");
    actionLabel(fields.recBtn, "record_start", "mic");
    fields.recBtn.type = "button"; addHelp(fields.recBtn, "record_start");
    fields.recBtn.setAttribute("aria-describedby", fields.recLimit.id);
    fields.recTimer = node("span", recControls, "voice-rec-timer");
    fields.recTimer.setAttribute("role", "timer");
    fields.recTimer.setAttribute("aria-label", label("record_elapsed"));
    fields.recTimer.hidden = true;
    fields.recState = node("span", recControls, "voice-record-state");
    fields.recState.setAttribute("role", "status"); fields.recState.setAttribute("aria-live", "polite"); fields.recState.hidden = true;
    button(recControls, "recording_duration_edit", function() {
      if (S.recordingDurationHasTake()) { status(label("recording_duration_finish_take")); return; }
      fields.recording_defaults_section.open = true;
      fields.recording_duration.focus();
    }, "settings");
    fields.recError = node("p", fields.reference_section, "voice-record-error");
    fields.recError.id = "speech-record-error"; fields.recError.hidden = true;
    fields.takeCard = node("div", fields.reference_section, "voice-take-card");
    fields.takeCard.hidden = true;
    fields.takePlayer = node("audio", fields.takeCard, "media-player");
    fields.takePlayer.controls = true; fields.takeWidget = window.createSpeechPlayer(fields.takePlayer, {label: label, onError: status});
    fields.takeStats = node("div", fields.takeCard, "voice-take-stats");
    fields.take_trim = node("details", fields.takeCard, "settings-section");
    fields.take_trim.id = "speech-take-trim";
    fields.take_trim.hidden = true;
    node("summary", fields.take_trim, "", label("take_trim_title"));
    fields.trim_controls = node("div", fields.take_trim, "ctl-group");
    node("p", fields.trim_controls, "ctl-note", label("take_trim_help"));
    var trimInputs = node("div", fields.trim_controls, "settings-grid");
    [field(trimInputs, "take_trim_start", "number"), field(trimInputs, "take_trim_end", "number")].forEach(function(input) {
      input.min = "0"; input.step = "any";
    });
    fields.trim_apply = button(node("div", fields.trim_controls, "row"), "take_trim_apply", S.trimVoiceTake);
    fields.trim_restore = button(node("div", fields.take_trim, "row"), "take_trim_restore", function() {
      if (!S.trimSource || S.voiceSaving || S.isRecordingVoice || S.recordingPending || !S.matchingTakeContext(S.takeTokens)) return;
      S.presentImportedTake(S.trimSource, S.takeTokens);
      fields.take_trim.querySelector("summary").focus({preventScroll:true});
    });
    fields.trim_status = node("p", fields.take_trim, "ctl-status");
    fields.trim_status.id = "speech-take-trim-status";
    fields.trim_status.setAttribute("role", "status");
    var takeTranscriptSection = node("details", fields.takeCard, "settings-section");
    node("summary", takeTranscriptSection, "", label("upload_voice_transcript"));
    node("p", takeTranscriptSection, "ctl-note", label("transcript_help"));
    fields.takeTranscriptInput = node("textarea", takeTranscriptSection, "ctl");
    fields.takeTranscriptInput.rows = 3; fields.takeTranscriptInput.setAttribute("aria-label", label("upload_voice_transcript"));
    fields.takeTranscriptInput.dataset.help = label("transcript_help");
    fields.take_confirmed = window.LixityComponents.createField(takeTranscriptSection,
      {label:label("take_confirmed"), type:"checkbox", id:"speech-take_confirmed"});
    fields.take_confirmed.closest("label").hidden = true;
    fields.take_confirmed.addEventListener("change", function() { S.refreshImportedTake(false); });
    fields.takeTranscriptInput.addEventListener("input", function() { S.refreshImportedTake(true); });
    fields.takeNotice = node("p", fields.takeCard, "ctl-note"); fields.takeNotice.id = "speech-take-notice"; fields.takeNotice.hidden = true;
    fields.take_confirmed.setAttribute("aria-describedby", fields.takeNotice.id);
    fields.takeExports = node("div", fields.takeCard, "row"); fields.takeExports.hidden = true;
    button(fields.takeExports, "take_download_wav", function() { S.exportVoiceTake("wav"); });
    button(fields.takeExports, "take_download_json", function() { S.exportVoiceTake("json"); });
    var takeActions = node("div", fields.takeCard, "row");
    fields.saveVoiceBtn = node("button", takeActions, "ctl primary voice-save-btn");
    actionLabel(fields.saveVoiceBtn, "record_save", "save");
    fields.saveVoiceBtn.type = "button"; addHelp(fields.saveVoiceBtn, "record_save");
    fields.takeDiscard = button(takeActions, "take_discard", S.discardVoiceTake);
    fields.takeDiscard.hidden = true;
    fields.recBtn.addEventListener("click", function() {
      if (!S.isRecordingVoice) S.startVoiceRecording();
      else S.stopVoiceRecording();
    });
    fields.saveVoiceBtn.addEventListener("click", S.saveVoiceTake);
    var librarySec = node("details", fields.reference_section, "settings-section voice-library-section");
    node("summary", librarySec, "", label("choose_from_library"));
    fields.reference_list = node("div", librarySec, "voice-reference-list");
    var uploadSec = node("details", fields.reference_section, "settings-section voice-upload-section");
    node("summary", uploadSec, "", label("upload_wav"));
    var uploadFile = field(uploadSec, "upload_voice_file", "file");
    uploadFile.accept = ".wav";
    var uploadTranscript = field(uploadSec, "upload_voice_transcript", "textarea");
    uploadTranscript.placeholder = label("transcript_help");
    var uploadMetadata = field(uploadSec, "take_metadata_file", "file"); uploadMetadata.accept = ".json,application/json";
    node("p", uploadSec, "ctl-note", label("take_import_help"));
    var uploadBtn = button(uploadSec, "take_import", async function() {
      var file = uploadFile.files && uploadFile.files[0];
      var text = uploadTranscript.value, metadata = uploadMetadata.files && uploadMetadata.files[0];
      if (!file) { status(label("take_invalid")); return; }
      if (S.voiceSaving || S.probeSaving || S.isRecordingVoice || S.recordingPending) return;
      var sequence = S.openSequence, captureContext = context(), bound = tokens();
      S.voiceSaving = true; fields.recBtn.disabled = true;
      uploadBtn.disabled = true; status(label("saving"));
      try {
        var take = metadata ? await window.LixityAudioTake.importFiles(file, metadata) :
          await window.LixityAudioTake.create(file, {filename:file.name, transcript:text, transcript_status:text.trim() ? "draft" : "missing"});
        if (sequence !== S.openSequence || !S.dialog.open || captureContext !== context()) return;
        S.voiceSaving = false; S.presentImportedTake(take, bound);
      } catch (_) { if (sequence === S.openSequence && S.dialog.open && captureContext === context()) status(label("take_invalid")); }
      finally {
        S.voiceSaving = false;
        if (sequence === S.openSequence && S.dialog.open) { uploadBtn.disabled = false; fields.recBtn.disabled = !S.canRecordVoice(); }
      }
    });

    fields.recording_defaults_section = node("details", fields.reference_section, "settings-section panel-disclosure speech-recording-defaults");
    var recordingHeading = node("summary", fields.recording_defaults_section, "", label("recording_duration_title"));
    recordingHeading.id = "speech-recording-defaults-heading";
    fields.recording_defaults = node("fieldset", fields.recording_defaults_section, "ctl-group");
    fields.recording_defaults.setAttribute("aria-labelledby", recordingHeading.id);
    var recordingDuration = field(fields.recording_defaults, "recording_duration", "number");
    recordingDuration.step = "1";
    fields.recording_duration_hint = node("p", fields.recording_defaults, "ctl-note");
    fields.recording_duration_hint.id = "speech-recording-duration-hint";
    fields.recording_duration_error = node("p", fields.recording_defaults, "ctl-note");
    fields.recording_duration_error.id = "speech-recording-duration-error";
    fields.recording_duration_error.setAttribute("aria-live", "polite");
    recordingDuration.setAttribute("aria-describedby", fields.recording_duration_hint.id + " " + fields.recording_duration_error.id);
    var recordingActions = node("div", fields.recording_defaults, "row");
    fields.recording_duration_save = button(recordingActions, "recording_duration_save", S.saveRecordingDuration);
    fields.recording_duration_save.classList.add("primary");
    fields.recording_duration_discard = button(recordingActions, "recording_duration_discard", function() {
      S.prepareRecordingDuration(); status("");
    });
    recordingDuration.addEventListener("input", function() {
      S.updateRecordingDuration();
      status(S.recordingDurationChanged() ? label("recording_duration_unsaved") : "");
    });
  return content;
};
