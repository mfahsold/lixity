/* Project-local listening drafts share one token-bound native dialog. */
(function() {
  "use strict";
  var body = document.body, settingsForm = document.getElementById("settings-form");
  if (body.dataset.speechCapable !== "true" || body.dataset.readOnly === "true" || !settingsForm) return;
  var canRender = body.dataset.speechRenderCapable === "true";
  var fields = {};
  var surfaces = {
    reference: {tab: "reference", icon: "mic", label: "tab_voice", title: "record_author_title", playbackAfter: "active_voice_badge"},
    profiles: {tab: "profiles", icon: "sliders", label: "tab_profiles", title: "profiles_title", playbackAfter: "profile_voice_card"},
    microphone: {tab: "microphone", icon: "volume-2", label: "tab_microphone", title: "microphone_title"},
    reader: {tab: "direction", icon: "headphones", label: "tab_reader", title: "reader_title", playbackAfter: "render_section", manuscript: true},
    output: {tab: "output", icon: "file-text", label: "chapter_output", title: "chapter_output", playbackAfter: "render_section", manuscript: true}
  };
  var defaultAudioSchema = "lixity-audio-settings/6";
  var speechLayout = document.getElementById("workspace-reader-layout"), narrowSpeech = matchMedia("(max-width: 900px)");
  var S = {
    body: body, settingsForm: settingsForm, canRender: canRender, fields: fields, surfaces: surfaces,
    defaultAudioSchema: defaultAudioSchema, speechLayout: speechLayout, narrowSpeech: narrowSpeech,
    referenceFormat: null, referenceRecording: null,
    dialog: null, settings: null, capabilities: null, workers: null,
    generation: 0, openSequence: 0, job: null, timer: null, openedContext: null, paragraph: null,
    migrationRequired: false, profileSettingsAvailable: false, schemaReviewAvailable: false,
    editions: null, direction: null, savedDirectionView: null, lastPreset: "", mode: "reference", editingPronunciation: null,
    savedSettings: null, profilesDirty: false, profileSaving: false, auditAudioUrl: null, generatedAudio: null,
    speechReady: false, speechLoadMessage: "",
    specialPronunciations: Object.create(null), pronunciationScope: "profile", profileProsody: null,
    currentAudioSchema: defaultAudioSchema,
    allReferences: [], calibrationTexts: null, profileConstraints: null, referenceQuality: new Map(),
    microphoneState: null, microphoneBusy: false, microphoneRefreshing: false, preferredMicrophone: "",
    chapterAudio: null, chapterAudioBusy: false, chapterAudioSequence: 0,
    audioStream: null, audioCtx: null, audioSource: null, audioProcessor: null, recordedChunks: [], totalRecordedSamples: 0,
    recTimerInterval: null, isRecordingVoice: false, desktopAudioRecording: false, lastRecordedWavBlob: null, sampleVariant: "short",
    importedTake: null, takeTokens: null, takeImportSequence: 0,
    probeActive: false, probeLaunched: false, probeState: null, probeSaving: false, probeSequence: 0,
    trimLimitSeconds: 0, trimSource: null,
    speechDocked: false, placingSpeech: false, speechPassage: null, speechOpener: null,
    recordingPending: false, recordingSequence: 0, takeUrl: null, takeTranscript: "", voiceSaving: false, takeValid: false,
    manuscriptTake: null, manuscriptTakeRequest: 0, manuscriptTakeShort: false,
    chapterMicrophoneName: "", reviewedTakes: []
  };
  function audioSchemaNumber(schema) {
    var match = /^lixity-audio-settings\/(\d+)$/.exec(String(schema || ""));
    return match ? Number(match[1]) : 0;
  }
  function label(key) { return uiLabel("speech_" + key); }
  function languageName(code) {
    try { return new Intl.DisplayNames([document.documentElement.lang || "en"], {type: "language"}).of(code); }
    catch (_) { return code; }
  }
  function context() { return [settingsForm.dataset.projectToken, body.dataset.manuscriptSourceSha256].join(":"); }
  function tokens() { return {project_token: settingsForm.dataset.projectToken, source_sha256: body.dataset.manuscriptSourceSha256}; }
  function url(route, extra) { return API + "/" + route + "?" + new URLSearchParams(Object.assign(tokens(), extra || {})); }
  async function request(route, payload, extra, attempt) {
    var response = await window.LixityComponents.request(payload ? API + "/" + route : url(route, extra), payload ? {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)
    } : {});
    if (attempt) {
      var id = response.headers.get("X-Lixity-Diagnostic-Id");
      if (/^[a-f0-9]{16}$/.test(id || "")) attempt.id = id;
      attempt.status = response.status;
    }
    var data = await response.json();
    if (!response.ok || !data.ok) {
      var error = new Error(data.message || data.error || label("failed"));
      error.code = data.code;
      throw error;
    }
    return data;
  }
  function node(tag, parent, className, text) {
    var el = document.createElement(tag); if (className) el.className = className;
    if (text != null) el.textContent = text; if (parent) parent.appendChild(el); return el;
  }
  function actionLabel(control, key, icon) {
    if (!icon || !window.LixityIcons) { control.textContent = label(key); return; }
    var caption = node("span", null, "speech-icon-label");
    caption.append(window.LixityIcons.create(icon), node("span", null, "", label(key)));
    control.replaceChildren(caption);
  }
  function button(parent, key, action, icon) {
    var el = node("button", parent, "ctl"); el.type = "button";
    actionLabel(el, key, icon);
    addHelp(el, key);
    el.dataset.speechAction = key; el.addEventListener("click", action); return el;
  }
  function disclosure(parent, key, icon, className) {
    var section = node("details", parent, "settings-section panel-disclosure " + className);
    actionLabel(node("summary", section), key, icon);
    return section;
  }
  function field(parent, key, type) {
    var input = window.LixityComponents.createField(parent, {label: label(key), type: type, id: "speech-" + key});
    addHelp(input, key);
    fields[key] = input;
    if (type === "textarea") input.rows = 3;
    return input;
  }
  function options(select, values, selected, unavailableLabel) {
    select.replaceChildren(); values.forEach(function(pair) { select.add(new Option(pair[1], pair[0])); });
    // Retain saved values visibly even when capabilities no longer list them.
    if (selected && !values.some(function(pair) { return pair[0] === selected; })) select.add(new Option(unavailableLabel || selected, selected));
    select.value = selected || (values[0] && values[0][0]) || "";
  }
  function choiceField(parent, key) {
    var input = field(parent, key, "select");
    var readout = node("div", parent, "setting-field speech-choice-readout");
    readout.hidden = true;
    node("span", readout, "form-label", label(key));
    fields[key + "_readout"] = node("strong", readout);
    return input;
  }
  function showChoice(key, visible, fixed, empty) {
    var input = fields[key], value = fields[key + "_readout"];
    var only = fixed && input.options.length === 1 && input.value && input.selectedOptions[0];
    var text = only ? only.textContent : !input.options.length ? empty : "";
    input.closest("label").hidden = !visible || Boolean(text);
    value.parentElement.hidden = !visible || !text;
    value.textContent = text || "";
  }
  function engineOptions(selected) {
    var items = Object.entries(S.capabilities).filter(function([id, cap]) {
      return cap.creation_enabled !== false || id === selected;
    });
    options(fields.engine, items.map(function([id, cap]) { return [id, cap.short_name || cap.name]; }), selected);
    var groups = new Map();
    Array.from(fields.engine.options).forEach(function(option) {
      var cap = S.capabilities[option.value];
      var category = !cap || cap.creation_enabled === false ? "retained" :
        providerFields(cap) ? "provider" : cap.voice_design ? "design" :
        referenceSupported(cap) ? "reference" : "presets";
      if (!groups.has(category)) {
        var group = node("optgroup", fields.engine);
        group.label = label("engine_group_" + category);
        groups.set(category, group);
      }
      groups.get(category).append(option);
    });
    fields.engine.value = selected;
  }
  function profileCapability() { return S.capabilities && S.capabilities[fields.engine.value] || {}; }
  function usesProviderBinding(engine) { return Boolean(S.capabilities?.[engine]?.configurable_model); }
  function providerFields(cap) { return !!(cap && cap.configurable_model && cap.provider_fields !== false); }
  function referenceSupported(cap) { return !!(cap && (cap.reference_required || cap.reference_supported)); }
  function selectedReference() {
    var cap = profileCapability();
    var voice = providerFields(cap) && fields.provider_voice ? fields.provider_voice.value : fields.voice && fields.voice.value;
    return !!cap.reference_required || (referenceSupported(cap) && voice === "reference");
  }
  function profileSupport(profile) {
    var cap = profile ? S.capabilities?.[profile.engine] || {} : profileCapability();
    var support = Object.assign({}, cap.control_support || {});
    var engine = profile ? profile.engine : fields.engine.value;
    var instructionsSupported = profile ? profile.supports_instructions : fields.supports_instructions.checked;
    if (engine === "openai-compatible" && cap.configurable_instructions) {
      support.direction = instructionsSupported ? "model_interpreted" : "unsupported";
    }
    return support;
  }
  function applyPauseBounds(inputs, support) {
    var bounds = support.pause_seconds;
    inputs.forEach(function(input) {
      input.min = bounds ? String(bounds.minimum) : "";
      input.max = bounds ? String(bounds.maximum) : "";
      input.step = "any";
    });
  }
  function createProsody(parent, prefix, changed, inherited) {
    var section = node("fieldset", parent, "settings-section"), inputs = {}, support = {};
    node("legend", section, "", label("prosody"));
    node("p", section, "ctl-note", label(inherited ? "prosody_inherit" : "prosody_default"));
    var grid = node("div", section, "settings-grid");
    ["duration_scaling_factor", "pitch_variance_scale", "energy_variance_scale", "pause_duration_scaling_factor", "prosody_creativity"].forEach(function(key) {
      var input = window.LixityComponents.createField(grid, {label:label("prosody_" + key), type:"number",
        id:"speech-" + prefix + key, help:label("prosody_" + key + "_help")});
      input.step = "any";
      input.addEventListener("input", function() { update(support); changed(); });
      inputs[key] = input;
    });
    var preset = window.LixityComponents.createField(grid, {label:label("prosody_preset"), type:"select", id:"speech-" + prefix + "preset"});
    options(preset, [["", label("prosody_custom")], ["energetic", label("prosody_energetic")]], "");
    preset.addEventListener("change", function() {
      if (preset.value === "energetic") load({duration_scaling_factor:0.95, pitch_variance_scale:1.2, energy_variance_scale:1.2, pause_duration_scaling_factor:0.9, prosody_creativity:0.1});
      changed();
    });
    button(section, "prosody_reset", function() { load({}); changed(); });
    function update(next) {
      support = next || {};
      var present = Object.values(inputs).some(function(input) { return input.value !== ""; });
      section.hidden = !Object.keys(support).length && !present;
      Object.entries(inputs).forEach(function(pair) {
        var key = pair[0], input = pair[1], control = support[key];
        input.closest("label").hidden = !control && input.value === "";
        input.disabled = !control && input.value === "";
        input.setCustomValidity(!control && input.value !== "" ? label("controls_unsupported") : "");
        if (control) {
          input.min = String(control.minimum); input.max = String(control.maximum);
          input.placeholder = inherited ? label("prosody_inherited") : String(control.default);
        }
      });
    }
    function load(values) {
      preset.value = "";
      Object.entries(inputs).forEach(function(pair) { pair[1].value = values && values[pair[0]] != null ? values[pair[0]] : ""; });
      update(support);
    }
    return {section:section, update:update, load:load, read:function() {
      var values = {};
      Object.entries(inputs).forEach(function(pair) {
        if (!pair[1].reportValidity()) throw new Error(pair[1].validationMessage);
        if (pair[1].value !== "") values[pair[0]] = Number(pair[1].value);
      });
      return values;
    }};
  }
  function phonemeEntries() {
    var result = Object.create(null);
    fields.phonemes.value.split("\n").forEach(function(line) {
      if (!line.trim()) return;
      var split = line.lastIndexOf("="), term = line.slice(0, split).trim(), ipa = line.slice(split + 1).trim();
      if (split < 1 || !term || !ipa || Array.from(term).length > 100 || Array.from(ipa).length > 300 || Object.hasOwn(result, term)) throw new Error(label("phonemes_error"));
      result[term] = ipa;
    });
    if (Object.keys(result).length > 200) throw new Error(label("phonemes_error"));
    return result;
  }
  function status(message) { fields.status.textContent = message || ""; fields.status.hidden = !message; }
  function inReader() { return Boolean(surfaces[S.mode].manuscript); }
  function sourcePanel(anchor) {
    if (!anchor || !Number.isInteger(anchor.start_line) || !Number.isInteger(anchor.end_line)) return null;
    var selector = `#chapters .ptext[data-start="${anchor.start_line}"][data-end="${anchor.end_line}"]`;
    return Array.from(document.querySelectorAll(selector)).find(function(panel) {
      return panel.dataset.paragraphSha256 === anchor.paragraph_sha256;
    }) || null;
  }
  function passageIdentity(panel) {
    return {start_line:Number(panel.dataset.start), end_line:Number(panel.dataset.end), paragraph_sha256:panel.dataset.paragraphSha256};
  }
  function placeReaderSpeech(panel, align) {
    if (S.speechPassage !== panel) {
      S.speechPassage?.classList.remove("speech-direction-target");
      S.speechPassage = panel;
      S.speechPassage?.classList.add("speech-direction-target");
    }
    if (!S.speechDocked) return;
    var active = S.dialog.contains(document.activeElement) ? document.activeElement : null;
    if (narrowSpeech.matches && panel) {
      if (panel.nextElementSibling !== S.dialog) panel.after(S.dialog);
    } else if (S.dialog.parentElement !== speechLayout) speechLayout.append(S.dialog);
    if (active && document.activeElement !== active) active.focus({preventScroll:true});
    if (!align || !panel || !S.dialog.open || S.dialog.hidden) return;
    if (typeof revealPassageScope === "function") revealPassageScope(panel);
    revealChapter(panel);
    var top = readingViewportTop(), bounds = panel.getBoundingClientRect(), editor = S.dialog.getBoundingClientRect();
    if (narrowSpeech.matches && (editor.top > innerHeight - 168 || bounds.bottom <= top)) {
      var room = Math.min(156, Math.max(32, (innerHeight - top) / 3));
      window.scrollBy({top:Math.max(bounds.top, editor.top - room) - top, behavior:"instant"});
    } else if (bounds.bottom <= top || bounds.top >= innerHeight - 48) {
      setPassageScrollMargin(panel);
      panel.scrollIntoView({block:"start", behavior:"instant"});
    }
  }
  function visibleReaderSpeech(state) {
    S.dialog.hidden = state.view !== "analysis" || state.surface !== "document" || state.focus || state.contextTool !== "none";
    speechLayout.classList.toggle("speech-dock-open", !S.dialog.hidden);
    document.getElementById("reader-speech")?.setAttribute("aria-expanded", String(!S.dialog.hidden));
  }
  function showReaderDocument() {
    var workbench = window.LixityWorkbench;
    if (workbench.state().view !== "analysis") switchActiveView("analysis", true);
    if (workbench.state().surface !== "document" || workbench.state().contextTool !== "none" || workbench.state().focus) {
      workbench.dispatch({type:"surface", value:"document", contextTool:"none"});
    }
    visibleReaderSpeech(workbench.state());
  }
  function presentSpeechSurface(panel) {
    var dock = Boolean(speechLayout && window.LixityWorkbench && inReader());
    S.placingSpeech = true;
    try {
      if (S.dialog.open && S.speechDocked !== dock) S.dialog.close();
      if (S.speechDocked && !dock) placeReaderSpeech(null, false);
      S.speechDocked = dock;
      S.dialog.classList.toggle("speech-docked", dock);
      if (dock) {
        if (!S.speechOpener) S.speechOpener = document.getElementById("reader-speech");
        showReaderDocument();
        placeReaderSpeech(panel || S.speechPassage || sourcePanel(S.paragraph?.identity) || window.LixityReader?.capture()?.panel, false);
        var opening = !S.dialog.open;
        if (opening) S.dialog.show();
        placeReaderSpeech(S.speechPassage, true);
        if (opening || !S.dialog.contains(document.activeElement) || !document.activeElement.getClientRects().length) {
          fields.heading.focus({preventScroll:true});
        }
      } else {
        speechLayout?.classList.remove("speech-dock-open");
        document.getElementById("reader-speech")?.setAttribute("aria-expanded", "false");
        S.dialog.hidden = false;
        if (S.dialog.parentElement !== body) body.append(S.dialog);
        if (!S.dialog.open) S.dialog.showModal();
      }
    } finally { S.placingSpeech = false; }
  }
  function closeAudioSurface() {
    if (S.profileSaving || S.probeSaving || S.voiceSaving || S.direction.busy()) { status(label("saving")); return false; }
    if (S.direction.dirty()) { status(label(S.mode === "output" ? "direction_output_draft" : "direction_switch_first")); return false; }
    var draft = S.profileDraftMessage();
    if (draft) { status(label(draft)); return false; }
    if (S.importedTake) {
      if (S.mode !== "reference") S.switchMode("reference");
      status(label("take_unsaved"));
      return false;
    }
    S.reviewedTakes = [];
    var opener = S.speechOpener;
    var position = S.speechDocked && S.speechPassage?.getClientRects().length ?
      {panel:S.speechPassage, top:S.speechPassage.getBoundingClientRect().top} : null;
    S.dialog.close();
    S.speechReady = false;
    ++S.recordingSequence; S.releaseRecording();
    S.recordedChunks = []; S.totalRecordedSamples = 0;
    S.clearVoiceTake();
    S.resetVoiceProbe();
    S.invalidate();
    if (S.speechDocked) {
      speechLayout.classList.remove("speech-dock-open");
      S.speechPassage?.classList.remove("speech-direction-target");
      S.speechPassage = S.speechOpener = null;
      S.speechDocked = false;
      document.getElementById("reader-speech")?.setAttribute("aria-expanded", "false");
      if (position) window.LixityReader?.restore(position);
      if (opener?.getClientRects().length) opener.focus({preventScroll:true});
    } else if (opener?.isConnected && opener.getClientRects().length) {
      opener.focus({preventScroll:true});
    }
    return true;
  }
  narrowSpeech.addEventListener("change", function() {
    if (S.dialog?.open && S.speechDocked) placeReaderSpeech(S.speechPassage, false);
  });
  function addHelp(el, key) {
    var aliases = {engine:"service_help", voice:"voice_hint", voice_description:"design_hint", reference_id:"reference_hint",
      record_author_title:"record_help", profiles_title:"profile_help", go_to_chapter_audio:"render_help",
      voice_probe:"voice_probe_help", voice_probe_generate:"voice_probe_target_help", voice_probe_save:"voice_probe_save_help",
      pronunciations:"pronunciation_hint",
      direction_instructions:"direction_hint", instructions:"direction_hint", audit_audio:"audit_hint", audit_transcript:"audit_hint",
      export_scope:"export_hint", direction_plan:"export_hint", worker_refresh:"service_help", profile:"profile_help",
      name:"profile_help", language:"language_help", paragraph_pause:"pause_help", scene_pause:"pause_help",
      direction_before:"pause_help", direction_after:"pause_help", direction_profile:"profile_help",
      direction_selection:"selection_help", direction_text:"selection_help", direction_style:"direction_hint",
      direction_entries:"selection_help", direction_passage:"selection_help", chapter:"selection_help",
      preview:"preview_help", chapter_render:"render_help", save:"save_help", profiles_discard:"discard_help",
      record_start:"record_help", record_save:"record_save_help", upload_voice_file:"upload_help", upload_voice_transcript:"transcript_help"};
    var help = label(aliases[key] || key + "_help");
    if (!help.startsWith("speech_")) el.dataset.help = help;
  }
  function arrangeSections() {
    var reading = inReader(), output = S.mode === "output", profiles = S.mode === "profiles" && S.profileSettingsAvailable;
    var selected = profiles && Boolean(S.settings?.selected);
    fields.project_audio_tabs.hidden = reading;
    fields.reader_audio_tabs.hidden = !reading;
    fields.reader_shortcut.hidden = reading;
    fields.reader_context.hidden = !reading;
    fields.reference_section.hidden = S.mode !== "reference";
    S.direction.section.hidden = S.mode !== "reader";
    fields.run_options.hidden = !reading;
    fields.ignore_note.hidden = !fields.ignore_direction.checked;
    fields.target.closest("label").hidden = !reading || !canRender || fields.target.disabled;
    fields.worker_target.closest("label").hidden = fields.worker_target.disabled;
    fields.chapter_audio_section.hidden = fields.editions.hidden = !output;
    fields.audit_section.hidden = !output;
    fields.export_section.hidden = !reading;
    fields.render_section.hidden = !reading || !canRender;
    fields.profile_row.hidden = !profiles;
    fields.editor.hidden = fields.lexicon_section.hidden = fields.service_section.hidden = !selected;
    fields.profile_footer.hidden = !profiles || !S.canSaveProfiles();
    fields.phonemes_section.hidden = !selected || (!profileSupport().phonemes && !fields.phonemes.value.trim());
    fields.microphone_section.hidden = S.mode !== "microphone";
    fields.render_heading.textContent = label(output ? "render_title" : "preview_title");
    fields.preview.hidden = !reading || !canRender;
    fields.quick_preview_section.hidden = !reading || !canRender || !S.quickPreview;
    fields.quick_preview.disabled = !fields.chapter.options.length || Boolean(S.job);
    fields.chapter_render.hidden = !output || !canRender;
    fields.preview.classList.toggle("primary", !output);
    fields.chapter_render.classList.toggle("primary", output);
    fields.cancel.hidden = !reading || !canRender || !S.job;
    fields.reuseLabel.hidden = !output || !canRender;
    fields.playback_section.hidden = S.mode === "microphone" || !fields.audio.hasAttribute("src");
    var playbackAfter = fields[surfaces[S.mode].playbackAfter];
    if (playbackAfter && playbackAfter.nextElementSibling !== fields.playback_section) playbackAfter.after(fields.playback_section);
    fields.schema_section.hidden = S.mode !== "profiles" || !S.schemaReviewAvailable;
    fields.schema_preview.hidden = fields.schema_section.hidden;
    if (S.mode !== "profiles") fields.schema_review.hidden = fields.schema_apply.hidden = true;
  }
  function downloadText(text, filename, type) {
    var blob = new Blob([text], {type: type + ";charset=utf-8"});
    if (window.LixityComponents && typeof window.LixityComponents.downloadBlob === "function") {
      window.LixityComponents.downloadBlob(blob, filename, 2000);
      return;
    }
    var address = URL.createObjectURL(blob);
    var link = document.createElement("a"); link.href = address; link.download = filename;
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(function() { URL.revokeObjectURL(address); }, 2000);
  }
  Object.assign(S, {
    label: label, node: node, actionLabel: actionLabel, button: button, disclosure: disclosure,
    field: field, options: options, choiceField: choiceField, showChoice: showChoice, engineOptions: engineOptions,
    context: context, tokens: tokens, url: url, request: request, status: status, addHelp: addHelp,
    downloadText: downloadText, audioSchemaNumber: audioSchemaNumber, languageName: languageName,
    profileCapability: profileCapability, usesProviderBinding: usesProviderBinding, providerFields: providerFields,
    referenceSupported: referenceSupported, selectedReference: selectedReference, profileSupport: profileSupport,
    applyPauseBounds: applyPauseBounds, createProsody: createProsody, phonemeEntries: phonemeEntries,
    inReader: inReader, sourcePanel: sourcePanel, passageIdentity: passageIdentity,
    placeReaderSpeech: placeReaderSpeech, visibleReaderSpeech: visibleReaderSpeech,
    showReaderDocument: showReaderDocument, presentSpeechSurface: presentSpeechSurface,
    closeAudioSurface: closeAudioSurface, arrangeSections: arrangeSections
  });
  var parts = window.LixitySpeechParts || {};
  if (parts.recording) parts.recording(S);
  if (parts.jobs) parts.jobs(S);
  if (parts.profiles) parts.profiles(S);
  if (parts.references) parts.references(S);
  function build() {
    var content = parts.dialogVoice(S);
    parts.dialogStudio(S, content);
  }
  S.build = build;
  function switchMode(newMode, initializing) {
    if (newMode === S.mode && !initializing) return true;
    if (S.profileSaving || S.probeSaving || S.voiceSaving || (S.direction && S.direction.busy())) return false;
    var draft = S.profileDraftMessage();
    if (draft) { status(label(draft)); return false; }
    if (S.direction && S.direction.dirty() && newMode !== "reader" && newMode !== "output" && newMode !== S.mode) {
      status(label("direction_switch_first"));
      return;
    }
    if (newMode !== "reference" && (S.isRecordingVoice || S.recordingPending)) {
      ++S.recordingSequence;
      if (S.isRecordingVoice) S.stopVoiceRecording(); else S.releaseRecording();
    }
    fields.audio.pause(); fields.takePlayer.pause();
    if (newMode !== "output" && fields.editions) fields.editions.open = false;
    if (!initializing && inReader() !== Boolean(surfaces[newMode].manuscript)) S.clearAudio();
    S.mode = newMode;
    Object.entries(fields.tabs).forEach(function([key, tab]) {
      var active = key === S.mode;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    fields.panel.setAttribute("aria-labelledby", fields.tabs[S.mode].id);
    fields.heading.textContent = label(surfaces[S.mode].title);
    S.updateRecordingDuration();
    arrangeSections();
    if (!initializing) presentSpeechSurface();
    S.refreshChapterAudio();
    if (S.mode === "reference") S.renderActiveVoiceBadge();
    fields.panel.scrollTop = 0;
    status(S.mode === "output" && S.direction.dirty() ? label("direction_output_draft") : S.speechLoadMessage);
    if (!initializing && S.mode === "microphone") void S.refreshMicrophone();
    return true;
  }
  async function open(entry, requestedPanel, opener) {
    if (S.dialog?.open && S.speechDocked && entry === "reader") {
      if (!S.speechReady && requestedPanel && closeAudioSurface()) return S.open(entry, requestedPanel, opener);
      if (S.direction.busy() || S.direction.dirty()) {
        showReaderDocument(); status(label(S.direction.busy() ? "saving" : "direction_switch_first"));
        return;
      }
      if (opener) S.speechOpener = opener;
      if (S.mode !== "reader") S.switchMode("reader");
      showReaderDocument();
      if (requestedPanel && !S.direction.selectAnchor(passageIdentity(requestedPanel))) status(label("passage_unavailable"));
      fields.heading.focus({preventScroll:true});
      return;
    }
    if (S.dialog?.open && S.speechDocked && (S.direction.busy() || S.direction.dirty())) showReaderDocument();
    if (S.dialog?.open && !closeAudioSurface()) return;
    S.mode = Object.hasOwn(surfaces, entry) ? entry : "reference";
    S.speechOpener = opener
      || (S.mode === "reader" ? document.getElementById("reader-speech")
        : document.activeElement && document.activeElement !== document.body ? document.activeElement : null);
    S.speechReady = false; S.speechLoadMessage = label("loading"); S.trimLimitSeconds = 0; S.referenceFormat = null; S.referenceRecording = null; S.profileConstraints = null;
    S.profileSettingsAvailable = S.schemaReviewAvailable = S.migrationRequired = false;
    ++S.openSequence;
    var fromReader = inReader();
    var readerControl = document.getElementById("reader-chapter");
    var readerChapterIntent = fromReader && readerControl ? (readerControl.value || readerControl.dataset.currentChapter || "") : "";
    var micCapture = S.nativeMicrophoneInventory(), currentContext = context();
    if (!micCapture || S.openedContext !== currentContext) S.preferredMicrophone = "";
    if (S.openedContext !== currentContext) S.chapterMicrophoneName = "";
    if (!S.dialog) S.build(); S.invalidate(); S.direction.disable(); S.settings = null; S.savedSettings = null; S.workers = null; S.quickPreview = false; S.profilesDirty = false; S.profileSaving = false; S.openedContext = currentContext; S.paragraph = null;
    S.resetVoiceProbe(); fields.probe_target.value = "150";
    S.chapterAudio = null; ++S.chapterAudioSequence;
    fields.chapter_audio_file.value = ""; S.setChapterAudioBusy(false);
    fields.chapter_audio_status.textContent = label("loading");
    fields.audit_audio.value = fields.audit_transcript.value = "";
    fields.run_options.open = fields.chapter_audio_section.open = fields.export_section.open = fields.audit_section.open = false;
    S.microphoneBusy = false; S.microphoneRefreshing = !micCapture;
    S.microphoneInventoryStatus("microphone_looking");
    S.populateMicrophone(null);
    fields.worker_status.textContent = label("loading"); fields.worker_refresh.disabled = true;
    fields.service_section.open = fields.recording_defaults_section.open = false;
    fields.profile.disabled = false;
    fields.recBtn.disabled = true; fields.reference_section.inert = true;
    fields.recLimit.hidden = true;
    S.recordingFeedback("idle");
    fields.reference_section.setAttribute("aria-busy", "true");
    S.switchMode(S.mode, true);
    if (fromReader) {
      var selection = window.getSelection(), anchor = selection && selection.anchorNode;
      var element = anchor && (anchor.nodeType === 1 ? anchor : anchor.parentElement);
      var panel = requestedPanel || element && element.closest("#chapters .ptext[data-paragraph-sha256]");
      if (!panel) {
        panel = document.querySelector("#chapters .ptext.reader-selected, #chapters .ptext:focus-within");
      }
      var reader = document.getElementById("reader-chapter");
      if (!requestedPanel && panel && reader && /^ch-\d+$/.test(readerChapterIntent) && panel.closest(".chapter").id !== readerChapterIntent) panel = null;
      if (panel) S.paragraph = {chapter: Number((panel.closest(".chapter") || {}).id?.replace("ch-", "")), identity:passageIdentity(panel)};
    }
    fields.context.textContent = "";
    fields.project_profile_name.textContent = label("loading");
    fields.target.value = fields.worker_target.value = "";
    fields.export_scope.value = S.mode === "reader" ? "preview" : "chapter";
    fields.audit_scope.value = "chapter";
    fields.ignore_direction.checked = false;
    fields.ignore_note.hidden = true;
    fields.reuse.checked = true;
    fields.reuse.disabled = false;
    S.calibrationTexts = null; S.sampleVariant = "short"; fields.customTextarea.value = "";
    fields.resetManuscriptTake();
    fields.updatePromptText();
    fields.editor.querySelectorAll("input, textarea").forEach(function(input) { input.value = ""; });
    ["profile", "engine", "language", "voice", "reference_id", "chapter"].forEach(function(key) { fields[key].replaceChildren(); });
    presentSpeechSurface(fromReader ? panel : null);
    status(label("loading")); S.setEditorDisabled(true); fields.save.disabled = fields.create.disabled = fields.preview.disabled = fields.chapter_render.disabled = true;
    if (micCapture) void S.refreshMicrophone();
    var serial = S.generation, sequence = S.openSequence;
    try {
      var data = await request("speech"); if (!S.valid(serial)) return;
      S.referenceFormat = S.readReferenceFormat(data.reference_format);
      S.referenceRecording = S.readReferenceRecording(data.reference_recording);
      S.prepareRecordingDuration();
      S.trimLimitSeconds = data.can_trim_take === true && Number.isFinite(data.take_trim_limit_seconds) ? data.take_trim_limit_seconds : 0;
      S.profileConstraints = data.profile_constraints;
      S.currentAudioSchema = typeof data.current_audio_schema === "string" && audioSchemaNumber(data.current_audio_schema)
        ? data.current_audio_schema : defaultAudioSchema;
      S.migrationRequired = data.requires_migration === true;
      S.profileSettingsAvailable = Boolean(data.settings) && !S.migrationRequired;
      S.schemaReviewAvailable = !S.migrationRequired && (data.settings ?
        audioSchemaNumber(data.settings.schema_version) < audioSchemaNumber(S.currentAudioSchema) : data.audio_settings_present === false);
      S.settings = data.settings || {schema_version: "lixity-audio-settings/1", selected: "", profiles: {}}; S.capabilities = data.capabilities; S.workers = data.workers;
      S.quickPreview = data.quick_preview === true;
      S.pronunciationScope = audioSchemaNumber(S.settings.schema_version) >= 5 ? "project" : "profile";
      S.allReferences = (data.references || []).concat(data.reference_sets || []);
      S.renderReferenceList(S.allReferences);
      S.calibrationTexts = data.calibration_texts || null; fields.updatePromptText();
      S.renderActiveVoiceBadge();
      if (!micCapture) {
        var microphone = S.browserMicrophoneState(data.microphone);
        S.microphoneRefreshing = false;
        S.populateMicrophone(microphone);
        S.microphoneInventoryStatus(microphone.devices.length ? "" : "microphone_empty");
      }
      fields.schema_apply.hidden = true; fields.schema_apply.disabled = false;
      fields.worker_refresh.disabled = false;
      S.savedSettings = JSON.parse(JSON.stringify(S.settings));
      var savedProfile = S.savedSettings.profiles[S.savedSettings.selected];
      fields.project_profile_name.textContent = savedProfile ? uiFormat("speech_project_profile_summary", {
        profile:savedProfile.name, engine:S.capabilities[savedProfile.engine]?.short_name || S.capabilities[savedProfile.engine]?.name || savedProfile.engine
      }) : label("profile_required");
      var matchedChapter = S.paragraph && data.chapters.find(function(chapter) {
        return S.paragraph.identity.start_line >= chapter.start_line && S.paragraph.identity.end_line <= chapter.end_line;
      });
      var readerChapter = document.getElementById("reader-chapter");
      var selectedChapter = matchedChapter ? String(matchedChapter.number) : fromReader && readerChapter ? readerChapterIntent.replace("ch-", "") : "";
      if (!data.chapters.some(function(chapter) { return String(chapter.number) === selectedChapter; })) selectedChapter = "";
      options(fields.chapter, data.chapters.map(function(chapter) { return [String(chapter.number), chapter.number + ". " + chapter.title]; }), selectedChapter);
      if (S.paragraph && !data.chapters.some(function(chapter) { return Number(fields.chapter.value) === chapter.number && S.paragraph.identity.start_line >= chapter.start_line && S.paragraph.identity.end_line <= chapter.end_line; })) S.paragraph = null;
      S.profileOptions(); S.loadProfile();
      S.updateVoiceCard();
      S.savedDirectionView = data.direction || null;
      if (data.direction) {
        var initialPassage = S.paragraph ? {anchor:S.paragraph.identity} : data.direction.passages.find(function(p) { return p.chapter === Number(fields.chapter.value); });
        S.direction.open(data.direction, initialPassage && initialPassage.anchor, S.settings.profiles);
      }
      if (S.migrationRequired) S.direction.disable();
      arrangeSections();
      S.speechReady = true; fields.recBtn.disabled = !S.canRecordVoice(); fields.reference_section.inert = false;
      fields.probe_generate.disabled = false; fields.probe_target.disabled = false;
      fields.chapter_audio_import.disabled = fields.chapter_audio_file.disabled = false;
      S.refreshChapterAudio();
      S.recordingFeedback("idle");
      fields.reference_section.setAttribute("aria-busy", "false");
      S.speechLoadMessage = S.profileSettingsAvailable && !S.settings.selected ? "" : data.configuration_error || "";
      status(S.speechLoadMessage); fields.save.disabled = S.migrationRequired || !S.settings.selected;
      fields.context.textContent = label(S.paragraph ? "paragraph_preview" : "first_preview");
    } catch (error) {
      if (sequence === S.openSequence && S.dialog.open && S.openedContext === context()) {
        if (!micCapture) {
          S.microphoneRefreshing = false;
          S.microphoneInventoryStatus("microphone_failed");
          S.microphoneControls();
        }
        fields.project_profile_name.textContent = label("profile_required");
        fields.worker_status.textContent = uiFormat("speech_worker_unknown", {target: label("target_" + (fields.worker_target.value || "local"))});
        S.speechLoadMessage = error.message;
        fields.reference_section.setAttribute("aria-busy", "false");
        status(S.speechLoadMessage);
      }
    }
  }
  document.querySelectorAll("[data-speech-lazy]").forEach(function(el) {
    if (el.id !== "reader-speech") el.remove();
    else delete el.dataset.speechLazy;
  });
  var audioActions = document.getElementById("project-audio-settings-actions");
  audioActions.classList.add("speech-project-actions");
  button(audioActions, "record_author_title", function() { S.open("reference"); }, "mic").id = "btn-project-record-voice";
  button(audioActions, "voice_probe", function() {
    S.open("reference").then(function() {
      if (S.dialog.open && fields.probe_section) {
        S.probeLaunched = true; fields.probe_section.hidden = false;
        fields.probe_section.scrollIntoView({block:"nearest"}); fields.probe_generate.focus({preventScroll:true});
      }
    });
  }, "sparkles").id = "btn-project-voice-probe";
  fields.project_profiles_action = button(audioActions, "profiles_title", function() { S.open("profiles"); }, "sliders");
  fields.project_profiles_action.id = "settings-speech";
  button(audioActions, "microphone_title", function() { S.open("microphone"); }, "volume-2").id = "settings-speech-mic";
  var runtimeAction = document.getElementById("runtime-open");
  if (runtimeAction) audioActions.appendChild(runtimeAction);
  var outputShortcut = node("div", null, "row speech-project-actions");
  audioActions.after(outputShortcut);
  button(outputShortcut, "go_to_chapter_audio", function() { S.open("output"); }, "file-text").id = "settings-speech-output";
  var toolbar = document.getElementById("manuscript-reader-controls");
  if (toolbar) {
    var existingSpeech = toolbar.querySelector("#reader-speech");
    var readerSpeech = existingSpeech || button(toolbar, "reader_title", function() { S.open("reader"); });
    // A reused lazy placeholder keeps only the optional-bundles loader handler,
    // which returns once this bundle is loaded; give it the real click handler.
    if (existingSpeech) readerSpeech.addEventListener("click", function() { S.open("reader"); });
    readerSpeech.id = "reader-speech";
    readerSpeech.className = "ctl reader-compact-control";
    var audioSvg = window.LixityIcons ? window.LixityIcons.svg("headphones", { size: 16, strokeWidth: 1.85 }) : "";
    readerSpeech.innerHTML = '<span class="reader-control-icon" aria-hidden="true">' + audioSvg + '</span> <span class="reader-control-label">' + label("reader_title") + '</span>';
    readerSpeech.title = label("reader_title");
    readerSpeech.setAttribute("aria-controls", "modal-speech");
    readerSpeech.setAttribute("aria-expanded", "false");
    readerSpeech.dataset.help = label(canRender ? "reader_help" : "reader_help_plan");
    var anchor = toolbar.querySelector(".reader-analysis-toggle-controls") ||
                 toolbar.querySelector("#workbench-overview-open") ||
                 toolbar.querySelector("#reader-analysis-settings");
    if (anchor && readerSpeech.nextSibling !== anchor) {
      toolbar.insertBefore(readerSpeech, anchor);
    }
  }
  document.addEventListener("lixity:open-speech-studio", function(e) {
    if (e && e.detail && e.detail.take) { S.receiveTake(e.detail); return; }
    var targetMode = (e && e.detail && e.detail.mode) || "reference";
    S.open(targetMode, e.detail?.passage, e.detail?.opener);
  });
  document.addEventListener("lixity:workbench-change", function(event) {
    if (!S.dialog || !S.dialog.open || S.placingSpeech) return;
    if (S.speechDocked && event.detail) {
      visibleReaderSpeech(event.detail);
      if (!S.dialog.hidden) return;
    }
    if (S.profileSaving || S.probeSaving || S.voiceSaving) { status(label("saving")); return; }
    if (S.direction.busy() || S.direction.dirty()) {
      status(label(S.direction.busy() ? "saving" : "direction_switch_first")); return;
    }
    closeAudioSurface();
  });
  new MutationObserver(function() {
    if (!S.dialog || !S.dialog.open || context() === S.openedContext) return;
    if (S.mode === "reference" && (S.recordingDurationChanged() || S.profileSaving)) {
      S.updateRecordingDuration(); status(label(S.profileSaving ? "saving" : "recording_duration_unsaved"));
      return;
    }
    if (S.mode === "profiles" && (S.profileDraftMessage() || S.profileSaving)) {
      S.invalidate(); fields.save.disabled = fields.create.disabled = fields.remove_profile.disabled = fields.profile.disabled = true;
      S.updateRecordingDuration();
      status(label(S.pronunciationPending() && !S.profilesDirty ? "pronunciation_context_changed" : "profiles_context_changed")); return;
    }
    if (S.direction.dirty() || S.direction.busy()) {
      S.invalidate(); S.direction.stale(); status(label("direction_context_changed")); return;
    }
    if (S.probeActive && !S.probeContextMatches()) {
      fields.recBtn.disabled = fields.saveVoiceBtn.disabled = fields.probe_save.disabled = true;
      S.updateRecordingDuration(); status(label("probe_context")); return;
    }
    if (S.importedTake && !S.matchingTakeContext(S.takeTokens)) {
      fields.saveVoiceBtn.disabled = true;
      fields.recBtn.disabled = true;
      S.updateRecordingDuration();
      status(label("take_context"));
      return;
    }
    closeAudioSurface();
  }).observe(body, {
    subtree: true, attributes: true, attributeFilter: ["data-project-token", "data-manuscript-source-sha256", "data-manuscript-project-token"]});

  S.switchMode = switchMode;
  S.open = open;
})();
