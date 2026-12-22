/* Speech studio module: dialogStudio. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.dialogStudio = function(S, content) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
    fields.schema_section = node("section", content, "settings-section speech-profile-schema");
    node("h4", fields.schema_section, "section-heading", label("schema_title"));
    node("p", fields.schema_section, "ctl-note", label("schema_hint"));
    fields.schema_review = node("p", fields.schema_section, "ctl-note"); fields.schema_review.id = "speech-schema-review"; fields.schema_review.hidden = true;
    var schemaActions = node("div", fields.schema_section, "row");
    fields.schema_preview = button(schemaActions, "schema_preview", async function() {
      if (S.profileSaving) return;
      var sequence = S.openSequence; fields.schema_preview.disabled = true;
      try {
        var result = await request("audio-schema", Object.assign(tokens(), {apply: false, schema_version: S.currentAudioSchema}));
        if (sequence !== S.openSequence || !S.dialog.open || S.openedContext !== context()) return;
        fields.schema_review.textContent = uiCountFormat("speech_schema_review", result.migration.retained_profile_count, {schema: result.migration.target_schema}) +
          (result.migration.creates_default_profile ? " " + label("schema_default_profile") : "") +
          (result.migration.configuration_required ? " " + label("schema_configuration_required") : "");
        fields.schema_review.hidden = false;
        fields.schema_apply.dataset.snapshot = result.migration.snapshot; fields.schema_apply.hidden = false;
        status(label("schema_ready"));
        fields.schema_apply.focus({preventScroll:true});
      } catch (error) { if (sequence === S.openSequence && S.dialog.open) status(error.message); }
      finally { if (sequence === S.openSequence) fields.schema_preview.disabled = false; }
    });
    fields.schema_apply = button(schemaActions, "schema_apply", async function() {
      if (S.profileSaving) return;
      if (S.direction.dirty()) { status(label("direction_switch_first")); return; }
      var draft = S.profileDraftMessage(), serial = S.generation, applied = false;
      S.setProfileSaving(true);
      fields.schema_preview.disabled = fields.schema_apply.disabled = true;
      status(label("saving"));
      try {
        var result = await request("audio-schema", Object.assign(tokens(), {apply: true, snapshot: fields.schema_apply.dataset.snapshot, schema_version: S.currentAudioSchema}));
        if (!S.valid(serial)) return;
        if (!draft) { location.reload(); return; }
        // The review covers the saved settings. Keep the draft in the form
        // and use the committed settings as the new discard baseline.
        S.savedSettings = result.settings;
        S.settings.schema_version = S.savedSettings.schema_version;
        window.LixityComponents.syncProjectTokens(result, {body: body, settingsForm: settingsForm});
        S.openedContext = context();
        S.schemaReviewAvailable = false;
        fields.schema_review.hidden = fields.schema_apply.hidden = true;
        arrangeSections();
        S.renderPronunciations();
        status(label("schema_applied_draft"));
        applied = true;
      } catch (error) {
        if (S.valid(serial)) status(error.message);
      } finally {
        fields.schema_preview.disabled = fields.schema_apply.disabled = false;
        S.setProfileSaving(false);
        if (applied) (S.pronunciationPending() ? fields.pronunciation_term : fields.save).focus();
      }
    });
    fields.schema_apply.hidden = true;
    fields.schema_apply.classList.add("primary");
    fields.profile_row = node("div", content, "speech-profile-picker");
    choiceField(fields.profile_row, "profile");
    var profileActions = node("div", fields.profile_row, "speech-profile-actions");
    fields.create = button(profileActions, "create", S.create);
    fields.remove_profile = button(profileActions, "remove_profile", S.removeProfile);
    field(content, "target", "select"); fields.target.closest("label").hidden = true;
    var targetHint = node("span", fields.target.closest("label"), "ctl-note", label("target_scope"));
    targetHint.id = "speech-target-hint"; fields.target.setAttribute("aria-describedby", targetHint.id);
    fields.target.addEventListener("change", function() {
      S.invalidate(); S.updateRuntimeHint();
    });
    field(content, "worker_target", "select").addEventListener("change", S.updateWorkerStatus);
    fields.worker_status = node("p", content, "ctl-note"); fields.worker_status.id = "speech-worker-status";
    fields.worker_status.setAttribute("aria-live", "polite");
    fields.worker_guide = node("a", content, "ctl-link", label("worker_guide"));
    fields.worker_guide.id = "speech-worker-guide"; fields.worker_guide.target = "_blank";
    fields.worker_guide.rel = "noopener noreferrer"; fields.worker_guide.hidden = true;
    fields.worker_refresh = button(content, "worker_refresh", async function() {
      var sequence = S.openSequence, selectedEngine = fields.engine && fields.engine.value;
      fields.worker_refresh.disabled = true;
      function currentOpen() { return sequence === S.openSequence && S.dialog.open && S.openedContext === context(); }
      try {
        var data = await request("speech", null, selectedEngine ? {engine: selectedEngine} : undefined);
        if (currentOpen()) S.applyWorkerInventory(data.workers);
      }
      catch (_) { if (currentOpen()) { S.workers = null; S.updateWorkerStatus(); S.updateRuntimeHint(); } }
      finally { if (currentOpen()) fields.worker_refresh.disabled = false; }
    });
    fields.editor = node("fieldset", content, "settings-section speech-profile-editor");
    fields.editor.setAttribute("aria-label", label("profiles_title"));
    var voiceSettings = node("fieldset", fields.editor, "speech-profile-voice");
    node("legend", voiceSettings, "", label("voice_settings"));
    var grid = node("div", voiceSettings, "settings-grid speech-profile-voice-grid");
    field(grid, "name").maxLength = 100; fields.name.required = true;
    field(grid, "engine", "select");
    ["language", "voice"].forEach(function(key) { choiceField(grid, key); });
    ["base_url", "provider_model", "api_key_env", "provider_voice", "provider_language"].forEach(function(key) {
      var input = field(grid, key, key === "base_url" ? "url" : "text"); input.maxLength = key === "base_url" ? 2048 : 200;
      input.required = key !== "api_key_env";
    });
    field(grid, "supports_instructions", "checkbox").addEventListener("change", S.voiceControls);
    fields.model_conflict = node("p", voiceSettings, "ctl-note"); fields.model_conflict.setAttribute("aria-live", "polite"); fields.model_conflict.hidden = true;
    field(voiceSettings, "voice_description", "textarea").maxLength = 2000;
    fields.design_hint = node("p", voiceSettings, "ctl-note", label("design_hint"));
    fields.design_hint.id = "speech-design-hint"; fields.voice_description.setAttribute("aria-describedby", fields.design_hint.id);
    var reference = field(voiceSettings, "reference_id", "select");
    fields.reference_hint = node("p", voiceSettings, "ctl-note", label("reference_hint"));
    fields.reference_hint.id = "speech-reference-hint"; reference.setAttribute("aria-describedby", fields.reference_hint.id);
    fields.profile_voice_card = node("div", voiceSettings, "voice-active-card");
    fields.profile_voice_card.hidden = true;
    var delivery = node("fieldset", fields.editor, "speech-profile-delivery");
    node("legend", delivery, "", label("delivery"));
    var deliveryGrid = node("div", delivery, "settings-grid speech-profile-delivery-grid");
    var speed = field(deliveryGrid, "speed", "number"); speed.step = "any"; speed.required = true;
    var speedField = speed.closest("label");
    fields.speed_label = speedField.querySelector(".form-label");
    fields.speed_label.id = "speech-speed-label";
    fields.speed_hint = node("span", speedField, "ctl-note");
    fields.speed_hint.id = "speech-speed-hint";
    speed.setAttribute("aria-labelledby", fields.speed_label.id);
    speed.setAttribute("aria-describedby", fields.speed_hint.id);
    ["paragraph_pause", "scene_pause"].forEach(function(key) { field(deliveryGrid, key, "number").required = true; });
    field(delivery, "instructions", "textarea").maxLength = 2000;
    fields.instructions_note = node("p", delivery, "ctl-note", label("instructions_export_only"));
    fields.instructions_note.id = "speech-instructions-note";
    fields.instructions.setAttribute("aria-describedby", fields.instructions_note.id);
    S.profileProsody = createProsody(delivery, "prosody-", function() { S.profilesDirty = true; S.invalidate(); }, false);
    [fields.voice_description, fields.reference_id, fields.instructions].forEach(function(input) {
      input.addEventListener("input", function() { S.updateModelFields(); S.updateVoiceCard(); });
    });
    var lexicon = node("details", content, "settings-section panel-disclosure speech-profile-utilities"); lexicon.id = "speech-lexicon";
    fields.lexicon_section = lexicon;
    node("summary", lexicon, "", label("pronunciations"));
    var scope = field(lexicon, "pronunciation_scope", "select");
    options(scope, [["project", label("pronunciation_scope_project")], ["profile", label("pronunciation_scope_profile")]], S.pronunciationScope);
    scope.addEventListener("change", function() {
      if (S.pronunciationPending()) {
        scope.value = S.pronunciationScope;
        status(label("pronunciation_pending")); return;
      }
      S.pronunciationScope = scope.value;
      fields.pronunciation_search.value = "";
      S.renderPronunciations();
    });
    fields.pronunciation_upgrade = node("div", lexicon, "row");
    fields.pronunciation_upgrade.hidden = true;
    node("p", fields.pronunciation_upgrade, "ctl-note", label("pronunciation_schema_required"));
    button(fields.pronunciation_upgrade, "pronunciation_schema_review", function() {
      fields.schema_preview.focus();
      fields.schema_preview.click();
    });
    var pronunciationControls = node("div", lexicon);
    fields.pronunciation_controls = pronunciationControls;
    fields.pronunciation_project_hint = node("p", pronunciationControls, "ctl-note", label("pronunciation_project_hint"));
    fields.pronunciation_project_hint.id = "speech-pronunciation-project-hint";
    var searchRow = node("div", pronunciationControls, "row"), search = field(searchRow, "pronunciation_search", "search");
    search.addEventListener("input", S.renderPronunciations);
    fields.pronunciation_list = node("ul", pronunciationControls, "pronunciation-list");
    fields.pronunciation_list.setAttribute("aria-label", label("pronunciations"));
    fields.pronunciation_empty = node("p", pronunciationControls, "ctl-note pronunciation-empty");
    fields.pronunciation_empty.hidden = true; fields.pronunciation_empty.setAttribute("aria-live", "polite");
    var pronunciationEditor = node("div", pronunciationControls, "settings-grid");
    var termInput = field(pronunciationEditor, "pronunciation_term");
    termInput.maxLength = 100;
    var spokenInput = field(pronunciationEditor, "pronunciation_spoken");
    spokenInput.maxLength = 300;
    var ipaInput = field(pronunciationEditor, "pronunciation_ipa");
    ipaInput.maxLength = 300;
    ipaInput.setAttribute("aria-describedby", fields.pronunciation_project_hint.id);
    [termInput, spokenInput, ipaInput].forEach(function(input) {
      input.spellcheck = false;
      input.setAttribute("autocapitalize", "off");
    });
    var pronunciationActions = node("div", pronunciationControls, "row");
    button(pronunciationActions, "pronunciation_apply", S.applyPronunciation);
    button(pronunciationActions, "pronunciation_discard", function() {
      S.clearPronunciationDraft();
      fields.pronunciation_term.focus();
      status(S.profilesDirty ? label("profiles_unsaved") : "");
    });
    var rawList = node("details", pronunciationControls, "settings-advanced");
    fields.pronunciation_bulk = rawList;
    node("summary", rawList, "", label("pronunciation_bulk"));
    field(rawList, "pronunciations", "textarea").addEventListener("input", S.renderPronunciations);
    node("p", rawList, "ctl-note", label("pronunciation_hint"));
    node("p", rawList, "ctl-note", label("pronunciation_bulk_special"));
    fields.phonemes_section = node("details", content, "settings-section panel-disclosure speech-profile-utilities"); fields.phonemes_section.id = "speech-phonemes-section";
    node("summary", fields.phonemes_section, "", label("phonemes"));
    field(fields.phonemes_section, "phonemes", "textarea").rows = 5;
    fields.phonemes.placeholder = "Vogel=ˈfoːɡəl";
    var phonemeHelp = node("p", fields.phonemes_section, "ctl-note", label("phonemes_help"));
    phonemeHelp.id = "speech-phonemes-help"; fields.phonemes.setAttribute("aria-describedby", phonemeHelp.id);
    fields.phonemes.addEventListener("input", S.updateModelFields);
    field(fields.reader_context, "chapter", "select");
    S.direction = window.LixitySpeechDirection(content, {
      node:node, field:field, button:button, options:options, label:label, request:request,
      status:status, invalidate:S.invalidate, tokens:tokens, createProsody:createProsody, applyPauseBounds:applyPauseBounds,
      profileSupport:profileSupport, markClips:S.markClips,
      current:function() { return S.dialog.open && S.openedContext === context(); },
      selected:function(p) {
        S.paragraph={identity:p.anchor,chapter:p.chapter}; fields.chapter.value=String(p.chapter);
        if (S.speechDocked) placeReaderSpeech(sourcePanel(p.anchor), true);
      }
    });
    fields.runtime_hint = node("p", content, "ctl-note", label("runtime_hint")); fields.runtime_hint.id = "speech-runtime-hint";
    fields.runtime_guide = node("a", content, "ctl-link", label("worker_guide"));
    fields.runtime_guide.target = "_blank"; fields.runtime_guide.rel = "noopener noreferrer"; fields.runtime_guide.hidden = true;
    var ignore = node("label", content, "form-checkbox");
    fields.ignore_direction = node("input", ignore); fields.ignore_direction.type = "checkbox"; fields.ignore_direction.id = "speech-ignore-direction";
    node("span", ignore, "", label("ignore_direction_label"));
    fields.ignore_direction.dataset.help = label("ignore_direction");
    fields.run_options = disclosure(content, "run_options", "sliders", "speech-run-options");
    fields.run_options.append(fields.target.closest("label"), ignore);
    fields.ignore_note = node("p", fields.run_options, "ctl-note", label("ignore_direction"));
    fields.ignore_note.id = "speech-ignore-direction-note";
    fields.ignore_direction.setAttribute("aria-describedby", fields.ignore_note.id);
    fields.ignore_direction.addEventListener("change", function() {
      fields.ignore_note.hidden = !fields.ignore_direction.checked;
      S.invalidate();
    });
    var reuse = node("label", content, "form-checkbox"); reuse.hidden = true;
    fields.reuse = node("input", reuse); fields.reuse.type = "checkbox"; fields.reuse.id = "speech-reuse"; fields.reuse.checked = true;
    node("span", reuse, "", label("reuse"));
    fields.reuse.addEventListener("change", S.invalidate);
    field(content, "export_scope", "select");
    options(fields.export_scope, [["preview", label("scope_passage")], ["chapter", label("scope_chapter")], ["manuscript", label("scope_manuscript")]], "chapter");
    fields.export_scope.addEventListener("change", S.invalidate);
    var actions = node("div", content, "row speech-render-actions");
    fields.preview = button(actions, "preview", function() { S.render("preview"); }, "play");
    fields.quick_preview_section = node("div", content, "row speech-render-actions");
    fields.quick_preview_section.hidden = true;
    fields.quick_voice = node("select", fields.quick_preview_section, "ctl");
    fields.quick_voice.setAttribute("aria-label", label("quick_voice"));
    options(fields.quick_voice, [["DE-F", "DE-F"], ["DE-M", "DE-M"]], "DE-F");
    fields.quick_preview = button(fields.quick_preview_section, "quick_preview",
      function() { S.render("preview", false, null, fields.quick_voice.value); }, "play");
    node("p", fields.quick_preview_section, "ctl-note", label("quick_preview_note"));
    fields.direction_plan = button(actions, "direction_plan", function() { S.render(fields.export_scope.value, true); }, "file-text");
    fields.plan = node("div", content, "speech-plan"); fields.plan.hidden = true;
    fields.audit_section = disclosure(content, "audit_title", "search", "speech-audit-section");
    node("p", fields.audit_section, "ctl-note", label("audit_hint"));
    field(fields.audit_section, "audit_audio", "file").accept = ".wav,.flac,.mp3";
    field(fields.audit_section, "audit_transcript", "file").accept = ".json";
    field(fields.audit_section, "audit_scope", "select");
    options(fields.audit_scope, [["chapter", label("scope_chapter")], ["manuscript", label("scope_manuscript")]], "chapter");
    [fields.audit_audio, fields.audit_transcript, fields.audit_scope].forEach(function(input) { input.addEventListener("change", S.invalidate); });
    fields.audit_run = button(fields.audit_section, "audit_run", S.inspectAudio);
    fields.audit_result = node("div", fields.audit_section, "audio-audit-result"); fields.audit_result.setAttribute("aria-live", "polite");
    fields.microphone_section = node("section", content, "settings-section");
    fields.microphone_section.id = "speech-microphone-section";
    var micInputRow = node("div", fields.microphone_section, "row speech-microphone-input");
    fields.microphone_choice = field(micInputRow, "microphone_device", "select").closest("label");
    fields.microphone_current = node("div", micInputRow, "setting-field");
    node("span", fields.microphone_current, "form-label", label("microphone_device"));
    fields.microphone_current_name = node("strong", fields.microphone_current);
    fields.microphone_current_name.id = "speech-microphone-current";
    fields.microphone_refresh = button(micInputRow, "microphone_refresh", S.refreshMicrophone, "rotate-cw");
    fields.microphone_inventory_status = node("div", fields.microphone_section, "ctl-status");
    fields.microphone_inventory_status.id = "speech-microphone-inventory-status";
    fields.microphone_inventory_status.setAttribute("role", "status");
    var micCapture = S.nativeMicrophoneInventory();
    var micHelp = micCapture && window.lixityDesktop.platform === "macos" ? "microphone_macos_help" :
      micCapture ? "microphone_native_help" : "microphone_help";
    fields.microphone_scope = node("p", fields.microphone_section, "ctl-note", label(micHelp));
    var micGainField = fields.microphone_gain_field = node("div", fields.microphone_section, "setting-field");
    var micGainLabel = node("span", micGainField, "form-label", label("microphone_gain"));
    micGainLabel.id = "speech-microphone-gain-label";
    var micGainRow = node("div", micGainField, "row");
    fields.microphone_gain_range = node("input", micGainRow, "ctl");
    fields.microphone_gain_range.type = "range"; fields.microphone_gain_range.hidden = true;
    fields.microphone_gain = node("input", micGainRow, "ctl");
    fields.microphone_gain.type = "number"; fields.microphone_gain.step = "1"; fields.microphone_gain.required = true;
    [fields.microphone_gain_range, fields.microphone_gain].forEach(function(input) { input.setAttribute("aria-labelledby", micGainLabel.id); });
    fields.microphone_gain.style.width = "5rem";
    fields.microphone_gain_info = node("p", micGainField, "ctl-note");
    fields.microphone_gain_info.id = "speech-microphone-gain-info";
    fields.microphone_gain_status = node("p", fields.microphone_section, "ctl-status");
    fields.microphone_gain_status.id = "speech-microphone-gain-status";
    fields.microphone_gain_status.setAttribute("role", "status");
    [fields.microphone_gain_range, fields.microphone_gain].forEach(function(input) {
      input.setAttribute("aria-describedby", fields.microphone_gain_info.id + " " + fields.microphone_gain_status.id);
    });
    fields.microphone_device.addEventListener("change", function() {
      S.preferredMicrophone = fields.microphone_device.value;
      S.chapterMicrophoneName = S.microphoneState?.devices.find(d=>d.id===S.preferredMicrophone)?.label || "";
      S.showMicrophoneGain();
      if (!S.nativeMicrophoneInventory()) void S.refreshMicrophone();
    });
    function editGain(source, target) {
      target.value = source.value;
      fields.microphone_gain.removeAttribute("aria-invalid");
      window.LixityComponents.setStatus(fields.microphone_gain_status, "");
    }
    fields.microphone_gain_range.addEventListener("input", function() { editGain(fields.microphone_gain_range, fields.microphone_gain); });
    fields.microphone_gain.addEventListener("input", function() { editGain(fields.microphone_gain, fields.microphone_gain_range); });
    fields.microphone_set_btn = button(micGainRow, "microphone_set_gain", async function() {
      var mixer = S.microphoneMixer(), input = fields.microphone_gain, feedback = fields.microphone_gain_status;
      if (S.microphoneBusy || S.microphoneRefreshing || mixer?.writable !== true) return;
      if (!input.validity.valid) {
        input.setAttribute("aria-invalid", "true");
        window.LixityComponents.setStatus(feedback, uiFormat("speech_microphone_gain_invalid", {minimum:mixer.min, maximum:mixer.max}), "err");
        input.focus({preventScroll:true});
        return;
      }
      var g = input.valueAsNumber, sequence = S.openSequence, device = fields.microphone_device.value;
      if (g === S.microphoneState.gain) {
        window.LixityComponents.setStatus(feedback, uiFormat("speech_microphone_gain_same", {gain:g}), "ok");
        return;
      }
      S.microphoneBusy = true; S.microphoneControls();
      window.LixityComponents.setStatus(feedback, label("microphone_gain_applying"), "loading");
      function current() { return sequence === S.openSequence && S.dialog.open && context() === S.openedContext; }
      try {
        var res = await request("audio-microphone", {action: "set_gain", gain: g, card:mixer.card, control:mixer.control});
        if (!current()) return;
        S.populateMicrophone(S.browserMicrophoneState(res));
        var reported = S.microphoneMixer();
        if (!reported || fields.microphone_device.value !== device || String(reported.card) !== String(mixer.card) || reported.control !== mixer.control) {
          window.LixityComponents.setStatus(feedback, label("microphone_gain_unverified"), "err");
        } else if (S.microphoneState.gain !== g) {
          window.LixityComponents.setStatus(feedback, uiFormat("speech_microphone_gain_different", {requested:g, actual:S.microphoneState.gain}), "warn");
        } else {
          window.LixityComponents.setStatus(feedback, uiFormat("speech_microphone_gain_set", {gain:g}), "ok");
        }
      } catch (_) {
        if (current()) window.LixityComponents.setStatus(feedback, label("microphone_gain_failed"), "err");
      } finally {
        if (sequence === S.openSequence) { S.microphoneBusy = false; S.microphoneControls(); }
      }
    });
    var micCalibActions = node("div", fields.microphone_section, "row");
    fields.microphone_calib_btn = button(micCalibActions, "microphone_calibrate", async function() {
      if (S.microphoneBusy || S.microphoneRefreshing || !fields.microphone_device.value) return;
      var sequence = S.openSequence, mixer = S.microphoneMixer(), dev = fields.microphone_device.value;
      var capture = S.nativeMicrophoneInventory();
      S.microphoneBusy = true; S.microphoneControls(); fields.microphone_calib_result.replaceChildren();
      var feedback = fields.microphone_check_status;
      window.LixityComponents.setStatus(feedback, label(capture ? "microphone_calib_native_prep" : "microphone_calib_prep"), "loading");
      try {
        var res;
        if (capture) {
          res = {calibration:await capture.calibrate(dev, 4.0)};
        } else {
          // Measure the selected device at its current level. The calibration API's
          // optional gain targets its default mixer, which may be another card.
          res = await request("audio-microphone", {action: "calibrate", device: dev});
        }
        if (sequence !== S.openSequence || !S.dialog.open || context() !== S.openedContext) return;
        var cal = res?.calibration;
        if (!cal || !Number.isFinite(cal.peak_dbfs) || !Number.isInteger(cal.clipping_samples) || typeof cal.signal_present !== "boolean" ||
            !["calibrated", "too_hot", "too_quiet"].includes(cal.verdict)) throw new Error("Invalid microphone check");
        window.LixityComponents.setStatus(feedback, "");
        var verdict = cal.signal_present ? cal.verdict : "silent";
        var card = node("div", fields.microphone_calib_result, "audit-summary");
        var tone = verdict === "calibrated" ? "pass" : verdict === "too_hot" ? "fail" : "warn";
        node("div", card, "badge badge-" + tone, label("microphone_check_" + verdict));
        node("p", card, "", label("edition_last_probe") + " · " + fields.microphone_device.selectedOptions[0].textContent);
        if (verdict === "too_quiet") node("p", card, "", (-13-cal.peak_dbfs).toFixed(1) + " dB " + label("edition_below_target"));
        else node("p", card, "", label("microphone_check_" + verdict + "_help"));
        var numbers = new Intl.NumberFormat(document.documentElement.lang);
        node("p", card, "ctl-note", uiFormat("speech_microphone_check_readings",
          {peak:numbers.format(cal.peak_dbfs), clipping:numbers.format(cal.clipping_samples)}));
        if (cal.signal_present && mixer?.writable === true && cal.mixer &&
            String(mixer.card) === String(cal.mixer.card) && mixer.control === cal.mixer.control && Number.isInteger(cal.recommended_gain) &&
            cal.recommended_gain >= mixer.min && cal.recommended_gain <= mixer.max && cal.recommended_gain !== S.microphoneState.gain) {
          var applyGainText = uiFormat("speech_microphone_calib_apply_gain", {gain: cal.recommended_gain});
          var recBtn = node("button", card, "ctl", applyGainText);
          recBtn.type = "button";
          recBtn.addEventListener("click", function() {
            fields.microphone_gain.value = fields.microphone_gain_range.value = String(cal.recommended_gain);
            fields.microphone_set_btn.click();
          });
        }
      } catch (_) {
        if (sequence === S.openSequence && S.dialog.open && context() === S.openedContext) {
          window.LixityComponents.setStatus(feedback, label("microphone_check_failed"), "err");
        }
      } finally {
        if (sequence === S.openSequence) { S.microphoneBusy = false; S.microphoneControls(); }
      }
    });
    fields.microphone_calib_btn.classList.add("primary");
    actionLabel(fields.microphone_calib_btn, "microphone_calibrate", "volume-2");
    fields.microphone_check_status = node("p", fields.microphone_section, "ctl-status");
    fields.microphone_check_status.id = "speech-microphone-check-status";
    fields.microphone_check_status.setAttribute("role", "status");
    fields.microphone_calib_result = node("div", fields.microphone_section, "audio-calib-result");
    fields.microphone_calib_result.setAttribute("aria-live", "polite");
    fields.chapter_render = button(actions, "chapter_render", function() { S.render("chapter"); }, "headphones");
    fields.cancel = button(actions, "cancel", S.cancel, "square"); fields.cancel.disabled = true;
    fields.context = node("p", content, "ctl-note"); fields.progress = node("progress", content); fields.progress.hidden = true; fields.progress.setAttribute("aria-label", label("progress"));
    fields.render_excerpt = node("details", content, "speech-render-excerpt");
    fields.render_excerpt.hidden = true;
    node("summary", fields.render_excerpt, "", label("preview_input"));
    fields.render_excerpt_text = node("div", fields.render_excerpt, "ctl-note");
    fields.render_excerpt_text.style.whiteSpace = "pre-line";
    fields.playback_section = node("div", content, "speech-playback");
    fields.audio = node("audio", fields.playback_section, "media-player"); fields.audio.id = "speech-audio-player"; fields.audio.controls = true; fields.audio.hidden = true;
    var audition = node("div", fields.render_excerpt, "row");
    ["preview_start", "preview_ending"].forEach(function(key) {
      var control = button(audition, key, function() {
        var player = fields.audio;
        if (!Number.isFinite(player.duration)) return;
        player.currentTime = key === "preview_start" ? 0 : Math.max(0, player.duration - 5);
        player.play().catch(function(error) { status(error.message); });
      });
      control.disabled = true;
      ["emptied", "durationchange"].forEach(function(event) {
        fields.audio.addEventListener(event, function() { control.disabled = !Number.isFinite(fields.audio.duration); });
      });
    });
    fields.audioWidget = window.createSpeechPlayer(fields.audio, {label: label, onError: function(message) {
      S.generatedAudioEvent("generated_audio_failed"); status(message);
    }});
    fields.audio.addEventListener("playing", function() { S.generatedAudioEvent("generated_audio_playing"); });
    fields.player_controls = node("div", content, "speech-player-controls"); fields.player_controls.hidden = true;
    var skipBack = button(fields.player_controls, "skip_back", function() { fields.audio.currentTime = Math.max(0, fields.audio.currentTime - 5); });
    skipBack.classList.add("ctl-compact");
    skipBack.textContent = "−5 s";
    window.LixityComponents.setControlLabel(skipBack, label("playback_back"));
    var skipForward = button(fields.player_controls, "skip_forward", function() { fields.audio.currentTime = Math.min(fields.audio.duration || 0, fields.audio.currentTime + 5); });
    skipForward.classList.add("ctl-compact");
    skipForward.textContent = "+5 s";
    window.LixityComponents.setControlLabel(skipForward, label("playback_forward"));
    var rateFormat = new Intl.NumberFormat(document.documentElement.lang || undefined);
    [0.8, 1.0, 1.25, 1.5].forEach(function(rate) {
      var rateBtn = button(fields.player_controls, "rate_" + rate, function() {
        fields.audio.playbackRate = rate;
        fields.player_controls.querySelectorAll(".speech-rate-btn").forEach(function(b) {
          b.setAttribute("aria-pressed", "false");
        });
        rateBtn.setAttribute("aria-pressed", "true");
      });
      var rateText = rateFormat.format(rate) + "×";
      rateBtn.textContent = rateText;
      window.LixityComponents.setControlLabel(rateBtn, uiFormat("speech_playback_rate", {rate:rateText}));
      rateBtn.classList.add("ctl-compact", "speech-rate-btn");
      var isDefaultRate = rate === 1.0;
      rateBtn.setAttribute("aria-pressed", String(isDefaultRate));
    });
    fields.download = node("a", content, "ctl", label("download")); fields.download.download = "speech.wav"; fields.download.hidden = true;
    fields.profile_footer = node("div", content.parentElement, "modal-footer speech-profile-footer");
    fields.profile_discard = button(fields.profile_footer, "profiles_discard", function() {
      if (S.profileSaving || !S.savedSettings) return;
      S.settings = JSON.parse(JSON.stringify(S.savedSettings)); S.profilesDirty = false;
      S.profileOptions(); S.loadProfile();
      if (S.openedContext !== context()) fields.save.disabled = fields.create.disabled = fields.remove_profile.disabled = fields.profile.disabled = true;
      status(""); S.invalidate();
    });
    fields.save = button(fields.profile_footer, "save", S.save, "save");
    fields.save.classList.add("primary");
    fields.export_section = disclosure(content, "export_title", "download", "speech-export-section");
    node("p", fields.export_section, "ctl-note", label("export_hint"));
    fields.export_section.append(fields.export_scope.closest("label"), fields.direction_plan, fields.plan);
    fields.render_section = node("fieldset", content, "settings-section speech-render-section");
    fields.render_heading = node("legend", fields.render_section);
    fields.chapter_audio_section = disclosure(content, "chapter_audio_title", "file-up", "speech-chapter-recording");
    fields.chapter_audio_section.addEventListener("toggle", function() { if (fields.chapter_audio_section.open) S.refreshChapterAudio(); });
    S.editions = window.LixityAudioEditions(content, {dialog: S.dialog, fields, label, node, button, field, options, disclosure,
      tokens, url, request, context, render: S.render, opening:()=>S.openSequence,
      microphoneName:()=>S.chapterMicrophoneName,
      idle:()=>!S.job && S.mode === "output", available:()=>canRender && !S.job});
    fields.editions = S.editions.panel;
    field(fields.chapter_audio_section, "chapter_audio_file", "file").accept = ".wav,audio/wav";
    fields.chapter_audio_file.required = true;
    fields.chapter_audio_file.dataset.help = label("chapter_audio_hint");
    var chapterActions = node("div", fields.chapter_audio_section, "row");
    fields.chapter_audio_import = button(chapterActions, "chapter_audio_import", S.importChapterAudio, "file-up");
    fields.chapter_audio_import.dataset.help = label("chapter_audio_hint");
    fields.chapter_audio_discard = button(chapterActions, "chapter_audio_discard", function() {
      fields.chapter_audio_file.value = "";
      S.showChapterAudio();
      fields.chapter_audio_file.focus();
    });
    fields.chapter_audio_delete = button(chapterActions, "chapter_audio_delete", S.removeChapterAudio);
    fields.chapter_audio_discard.hidden = fields.chapter_audio_delete.hidden = true;
    fields.chapter_audio_file.addEventListener("change", S.updateChapterAudioActions);
    fields.chapter_audio_status = node("p", fields.chapter_audio_section, "ctl-note");
    fields.chapter_audio_status.id = "speech-chapter-audio-status";
    fields.chapter_audio_status.setAttribute("role", "status");
    fields.service_section = disclosure(content, "service_title", "settings", "speech-service-section speech-profile-utilities");
    fields.service_section.id = "speech-service";
    var serviceActions = node("div", null, "row");
    serviceActions.append(fields.worker_guide, fields.worker_refresh);
    fields.service_section.append(fields.worker_target.closest("label"), fields.worker_status, serviceActions);
    actions.prepend(fields.chapter_render);
    fields.render_section.append(actions, fields.quick_preview_section, fields.context, fields.render_excerpt, fields.progress, fields.runtime_hint, fields.runtime_guide);
    fields.run_options.append(reuse);
    fields.playback_section.append(fields.player_controls, fields.download);
    fields.profile_row.before(fields.schema_section);
    fields.profile_row.after(fields.editor, fields.lexicon_section, fields.phonemes_section, fields.service_section);
    fields.reuseLabel = reuse;
    content.append(fields.reader_context, fields.render_section, fields.playback_section, S.direction.section, fields.run_options,
      fields.chapter_audio_section, fields.editions, fields.export_section, fields.audit_section, fields.reader_shortcut);
    arrangeSections();
    function markProfileDirty(event) {
      if (S.mode === "profiles" && ![fields.pronunciation_search, fields.pronunciation_term, fields.pronunciation_spoken,
        fields.pronunciation_ipa, fields.pronunciation_scope].includes(event.target)) S.profilesDirty = true;
      S.invalidate();
    }
    [fields.editor, fields.lexicon_section, fields.phonemes_section].forEach(function(section) {
      section.addEventListener("input", markProfileDirty);
    });
    fields.engine.addEventListener("change", function() {
      if (profileCapability().voices[fields.voice.value]) S.lastPreset = fields.voice.value;
      var cap = S.capabilities[fields.engine.value];
      if (cap.languages.length && !cap.languages.includes(fields.language.value)) options(fields.language, [[cap.languages[0], languageName(cap.languages[0])]], cap.languages[0]);
      var matchingVoices = Object.entries(cap.voices).filter(function(pair) {
        return pair[1].languages.includes(fields.language.value);
      });
      var defaultVoice = cap.default_voice || "";
      var hasReference = Boolean(fields.reference_id && fields.reference_id.value.trim());
      var voice = cap.voice_design ? "design" :
        (cap.reference_required || (cap.reference_supported && hasReference)) ? "reference" :
        cap.voices[S.lastPreset] && cap.voices[S.lastPreset].languages.includes(fields.language.value) ? S.lastPreset :
        cap.voices[defaultVoice] && cap.voices[defaultVoice].languages.includes(fields.language.value) ? defaultVoice :
        (matchingVoices[0] && matchingVoices[0][0]) || "";
      options(fields.voice, [], voice);
      if (!fields.speed.value || (fields.engine.value === "mlx-audio" && Number(fields.speed.value) === 1)) {
        fields.speed.value = String(cap.speed.default);
      }
      if (fields.engine.value === "mlx-audio") {
        fields.base_url.value = cap.default_base_url || fields.base_url.value;
        fields.provider_model.value = cap.model || fields.provider_model.value;
        fields.provider_voice.value = voice || fields.provider_voice.value;
      }
      S.referenceOptions(fields.reference_id.value);
      S.voiceControls(); S.invalidate();
      var chosenEngine = fields.engine.value;
      if (chosenEngine && chosenEngine !== "openai-compatible" && cap.runtime_status !== "unavailable" &&
          Array.isArray(S.workers) && !S.workers.some(function(item) { return !item.engines || item.engines.includes(chosenEngine); })) {
        var sequence = S.openSequence;
        request("speech", null, {engine: chosenEngine}).then(function(data) {
          if (sequence === S.openSequence && S.dialog.open && S.openedContext === context()) {
            S.applyWorkerInventory(data.workers);
          }
        }).catch(function () {
          window.LixityLog?.warn("Speech worker inventory refresh failed; retaining previous list");
        });
      }
    });
    fields.language.addEventListener("change", function() { fields.voice.value = ""; S.voiceControls(); status(label("voice_changed")); });
    fields.voice.addEventListener("change", function() {
      var cap = profileCapability();
      if (cap.reference_supported && fields.voice.value !== "reference") S.referenceOptions("");
      S.voiceControls(); S.updateVoiceCard(); S.updateModelFields(); status(label("voice_changed"));
    });
    fields.reference_id.addEventListener("change", function() { S.updateModelFields(); S.updateVoiceCard(); });
    fields.profile.addEventListener("change", function() {
      try { S.stash(); if (S.settings.selected !== fields.profile.value) S.profilesDirty = true; S.settings.selected = fields.profile.value; S.loadProfile(); }
      catch (error) { fields.profile.value = S.settings.selected; status(error.message); }
    });
    fields.chapter.addEventListener("change", function() { S.paragraph = null; S.invalidate(); var select=fields.direction_passage; var choice=Array.from(select.options).find(function(o) { return o.textContent.startsWith(fields.chapter.value + " · "); }); if (choice) { select.value=choice.value; select.dispatchEvent(new Event("change")); } fields.context.textContent = label("first_preview"); });
    fields.chapter.addEventListener("change", S.showChapterAudio);
    S.dialog.addEventListener("cancel", function(event) {
      event.preventDefault();
      closeAudioSurface();
    });
    S.dialog.addEventListener("keydown", function(event) {
      if (S.speechDocked && event.key === "Escape" && !event.defaultPrevented && !event.isComposing) {
        event.preventDefault(); event.stopPropagation(); closeAudioSurface();
      }
    });
    fields.microphone_device.setAttribute("aria-label", label("microphone_device"));
    fields.microphone_gain.setAttribute("aria-label", label("microphone_gain"));
    fields.microphone_gain_range.setAttribute("aria-label", label("microphone_gain"));
    fields.reuse.dataset.help = label("reuse_help");
};
