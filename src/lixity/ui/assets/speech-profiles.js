/* Speech studio module: profiles. Split from speech.js; shares studio context S. */
window.LixitySpeechParts = window.LixitySpeechParts || {};
window.LixitySpeechParts.profiles = function(S) {
  "use strict";
  var {body, settingsForm, canRender, fields, surfaces, defaultAudioSchema, speechLayout, narrowSpeech, label, node, actionLabel, button, disclosure, field, options, choiceField, showChoice, engineOptions, context, tokens, url, request, status, addHelp, downloadText, audioSchemaNumber, languageName, profileCapability, usesProviderBinding, providerFields, referenceSupported, selectedReference, profileSupport, applyPauseBounds, createProsody, phonemeEntries, inReader, sourcePanel, passageIdentity, placeReaderSpeech, visibleReaderSpeech, showReaderDocument, presentSpeechSurface, closeAudioSurface, arrangeSections} = S;
  function applyWorkerInventory(inventory) {
    if (!Array.isArray(inventory)) return;
    var previous = Array.isArray(S.workers) ? S.workers : [];
    S.workers = previous.filter(function(item) {
      return !inventory.some(function(observed) {
        return observed.target === item.target &&
          (!item.engines || !observed.engines || item.engines.some(function(engine) {
            return observed.engines.includes(engine);
          }));
      });
    }).concat(inventory);
    S.updateWorkerStatus(); S.updateRuntimeHint();
  }
  function workerFor(engine, target) {
    return Array.isArray(S.workers) ? S.workers.find(function(item) {
      return item.target === target && (!item.engines || item.engines.includes(engine));
    }) : null;
  }
  function workerGuide(engine, cap) {
    return cap.guide_url || (engine?.startsWith("coqui") ? settingsForm.dataset.speechCoquiGuide : settingsForm.dataset.speechQwenGuide);
  }
  function unavailableWorkerMessage(cap, target) {
    return cap.local_worker ? label("local_worker_setup_required") :
      uiFormat("speech_worker_unavailable", {target: label("target_" + target)});
  }
  function updateWorkerStatus() {
    if (!fields.worker_status || !fields.engine || !S.capabilities) return;
    var selectedCap = profileCapability();
    var engine = fields.engine.value;
    var external = providerFields(selectedCap);
    fields.worker_guide.hidden = external || selectedCap.runtime_status === "unavailable";
    fields.worker_guide.href = S.workerGuide(engine, selectedCap);
    if (external) { fields.worker_status.textContent = label("provider_status"); return; }
    if (selectedCap.runtime_status === "unavailable") { fields.worker_status.textContent = label("engine_unavailable"); return; }
    var target = fields.worker_target.value || "local", worker = S.workerFor(engine, target);
    if (worker?.state === "unavailable") {
      fields.worker_status.textContent = unavailableWorkerMessage(selectedCap, target);
      return;
    }
    var args = {target: label("target_" + target)};
    var knownModel = worker && worker.model && Object.values(S.capabilities).find(function(item) { return item.model === worker.model; });
    var key = "unknown";
    if (worker && worker.state === "starting") key = "starting";
    else if (worker && worker.state === "ready" && knownModel && selectedCap.model) {
      args.model = knownModel.name;
      key = worker.model === selectedCap.model ? "match" : "mismatch";
      if (key === "match" && ["unloaded", "loading", "loaded", "failed"].includes(worker.model_state)) {
        key = "model_" + (worker.model_state === "loaded" && worker.active ? "active" : worker.model_state);
      }
    }
    var message = uiFormat("speech_worker_" + key, args);
    if (key.startsWith("model_") && Number.isFinite(worker.idle_timeout_seconds) && worker.idle_timeout_seconds >= 0) {
      var seconds = new Intl.NumberFormat(document.documentElement.lang || "en", {maximumFractionDigits: 20}).format(worker.idle_timeout_seconds);
      message += " " + uiFormat("speech_worker_idle_policy", {seconds: seconds});
    }
    fields.worker_status.textContent = message;
  }
  function updateRuntimeHint() {
    var engine = S.savedSettings?.profiles[S.savedSettings.selected]?.engine;
    var cap = S.capabilities?.[engine] || {};
    var target = fields.target.value || "local";
    var worker = engine && S.workerFor(engine, target);
    var unavailable = worker?.state === "unavailable";
    var supported = cap.runtime_status !== "unavailable";
    var key = supported ? cap.runtime_hint || (cap.configurable_model ? "provider_hint" : "runtime_hint") :
      "engine_unavailable";
    fields.runtime_hint.textContent = supported && unavailable && !providerFields(cap)
      ? unavailableWorkerMessage(cap, target) : label(key);
    fields.runtime_guide.hidden = !unavailable || cap.runtime_status === "unavailable" || providerFields(cap);
    if (!fields.runtime_guide.hidden) fields.runtime_guide.href = S.workerGuide(engine, cap);
  }
  function updateModelFields() {
    var cap = profileCapability(), support = profileSupport();
    var designed = !!cap.voice_design, referenced = selectedReference();
    var noInstructions = support.direction !== "model_interpreted";
    var exportOnly = !!support.prosody;
    var descriptionPresent = Boolean(fields.voice_description.value.trim());
    var referencePresent = Boolean(fields.reference_id.value.trim());
    var instructionPresent = Boolean(fields.instructions.value.trim());
    fields.voice_description.closest("label").hidden = !designed && !descriptionPresent;
    fields.voice_description.disabled = !designed && !descriptionPresent;
    fields.voice_description.required = designed;
    fields.voice_description.setCustomValidity(!designed && descriptionPresent ? label("model_clear_description") : "");
    fields.reference_id.closest("label").hidden = !referenced && !referencePresent;
    fields.reference_id.disabled = !referenced && !referencePresent;
    fields.reference_id.required = referenced;
    var boundReference = S.allReferences.find(function(reference) { return reference.id === fields.reference_id.value; });
    var referenceConflict = !referenced && referencePresent ? "model_clear_reference" :
      !S.referenceAllowed(boundReference, cap) ? "probe_engine_unsupported" : "";
    fields.reference_id.setCustomValidity(referenceConflict ? label(referenceConflict) : "");
    fields.instructions.closest("label").hidden = noInstructions && !instructionPresent && !exportOnly;
    fields.instructions.disabled = noInstructions && !instructionPresent && !exportOnly;
    fields.instructions.setCustomValidity(noInstructions && instructionPresent && !exportOnly ? label("model_clear_instructions") : "");
    fields.instructions_note.hidden = !exportOnly;
    fields.phonemes_section.hidden = S.mode !== "profiles" || (!support.phonemes && !fields.phonemes.value.trim());
    fields.phonemes.disabled = !support.phonemes && !fields.phonemes.value.trim();
    fields.phonemes.setCustomValidity(!support.phonemes && fields.phonemes.value.trim() ? label("controls_unsupported") : "");
    S.profileProsody.update(support.prosody);
    fields.model_conflict.textContent = [fields.voice_description, fields.reference_id, fields.instructions]
      .filter(function(input) { return input.validity.customError; }).map(function(input) { return input.validationMessage; }).join(" ");
    fields.model_conflict.hidden = !fields.model_conflict.textContent;
  }
  function voiceControls() {
    var cap = S.capabilities[fields.engine.value];
    if (!cap) return;
    fields.engine.dataset.help = cap.name + ". " + label("service_help");
    var designed = !!cap.voice_design;
    var external = !!cap.configurable_model;
    var provider = providerFields(cap);
    var language = fields.language.value, voice = fields.voice.value || (cap.reference_supported && fields.reference_id.value.trim() ? "reference" : "");
    options(fields.language, cap.languages.map(function(value) { return [value, languageName(value)]; }), language);
    var voices = Object.entries(cap.voices).filter(function(pair) { return pair[1].languages.includes(fields.language.value); });
    options(fields.voice, designed ? [["design", "VoiceDesign"]] : voices.map(function(pair) { return [pair[0], pair[1].name]; }), designed ? "design" : voice);
    var referenced = selectedReference();
    var showVoice = !designed && !cap.reference_required && !provider;
    showChoice("voice", showVoice, voices.some(function([value]) { return value === fields.voice.value; }));
    fields.voice.disabled = !showVoice;
    showChoice("language", !provider, cap.languages.includes(fields.language.value));
    fields.language.disabled = provider;
    ["base_url", "provider_model", "api_key_env", "provider_voice", "provider_language", "supports_instructions"].forEach(function(key) {
      fields[key].closest("label").hidden = !provider; fields[key].disabled = !provider;
      fields[key].required = provider && !["api_key_env", "supports_instructions"].includes(key);
    });
    fields.supports_instructions.closest("label").hidden = !external || fields.engine.value === "mlx-audio";
    fields.supports_instructions.disabled = !external || fields.engine.value === "mlx-audio";
    S.updateModelFields();
    fields.reference_hint.hidden = !referenced;
    fields.design_hint.hidden = !designed;
    fields.speed.min = String(cap.speed.minimum);
    fields.speed.max = String(cap.speed.maximum);
    var speechBase = fields.base_url.value.trim().replace(/\/+$/, "")
      .replace(/^[a-z]+:/i, function(scheme) { return scheme.toLowerCase(); });
    var modelTempo = cap.speed.implementation === "model-condition" &&
      fields.provider_model.value.trim() === cap.model && cap.speed.model_base_urls?.includes(speechBase);
    var tempoHelp = uiFormat(modelTempo ? "speech_speed_hint_model" : "speech_speed_hint", {
      default: new Intl.NumberFormat(document.documentElement.lang || undefined).format(cap.speed.default)
    });
    fields.speed_label.textContent = label(modelTempo ? "speed_model" : "speed");
    fields.speed_hint.textContent = tempoHelp;
    fields.speed.dataset.help = tempoHelp;
    var support = profileSupport();
    applyPauseBounds([fields.paragraph_pause, fields.scene_pause], support);
    S.direction.updateCapabilities();
    var targets = cap.targets.map(function(value) { return [value, label("target_" + value)]; });
    [fields.target, fields.worker_target].forEach(function(select) {
      options(select, targets, cap.targets.includes(select.value) ? select.value : cap.targets[0]);
      select.disabled = cap.targets.length < 2;
    });
    fields.target.closest("label").hidden = !inReader() || !canRender || fields.target.disabled;
    fields.worker_target.closest("label").hidden = fields.worker_target.disabled;
    S.updateRuntimeHint();
    fields.reuse.closest("label").hidden = S.mode !== "output" || !canRender;
    S.updateWorkerStatus(); S.updateVoiceCard();
  }
  function loadProfile() {
    S.invalidate();
    if (!S.settings.selected) {
      S.setEditorDisabled(true); fields.save.disabled = !S.canSaveProfiles(); arrangeSections();
      return;
    }
    var profile = S.settings.profiles[S.settings.selected];
    S.lastPreset = profile.engine === "qwen3" ? profile.voice : S.capabilities.qwen3?.default_voice || "";
    ["name", "instructions", "speed", "paragraph_pause", "scene_pause"].forEach(function(key) { fields[key].value = profile[key]; });
    engineOptions(profile.engine);
    fields.base_url.value = profile.base_url || ""; fields.provider_model.value = profile.model || "";
    fields.api_key_env.value = profile.api_key_env || ""; fields.supports_instructions.checked = !!profile.supports_instructions;
    fields.provider_voice.value = usesProviderBinding(profile.engine) ? profile.voice : "";
    fields.provider_language.value = profile.language;
    fields.voice_description.value = profile.voice_description || "";
    fields.phonemes.value = Object.entries(profile.phonemes || {}).map(function(pair) { return pair.join("="); }).join("\n");
    S.profileProsody.load(profile.prosody || {});
    S.referenceOptions(profile.reference_id || "");
    options(fields.language, [], profile.language); options(fields.voice, [], profile.voice); S.voiceControls();
    S.setPronunciations(profile.pronunciations);
    S.clearPronunciationDraft();
    fields.pronunciation_search.value = ""; S.renderPronunciations();
    S.setEditorDisabled(false); fields.save.disabled = false;
    arrangeSections();
  }
  function setEditorDisabled(disabled) {
    fields.editor.disabled = disabled;
    if (fields.lexicon_section) {
      fields.lexicon_section.querySelectorAll("input, textarea, select, button").forEach(function(el) {
        el.disabled = disabled;
      });
    }
    if (fields.phonemes_section) {
      if (disabled) {
        fields.phonemes_section.querySelectorAll("input, textarea, select, button").forEach(function(el) {
          el.disabled = true;
        });
      } else {
        S.updateModelFields();
      }
    }
  }
  function setProfileSaving(saving) {
    S.profileSaving = saving;
    if (!S.dialog.open) return;
    var current = S.openedContext === context();
    S.setEditorDisabled(saving || !current || !S.settings.selected);
    fields.profile_discard.disabled = saving;
    fields.profile.disabled = saving || !current;
    fields.save.disabled = saving || !current || S.migrationRequired || !S.canSaveProfiles();
    if (saving || !current) fields.create.disabled = fields.remove_profile.disabled = true;
    else S.profileOptions();
    S.updateRecordingDuration();
  }
  function pronunciationEntries() {
    var replacements = Object.create(null);
    fields.pronunciations.value.split("\n").forEach(function(line) {
      if (!line.trim()) return;
      var split = line.indexOf("="), term = line.slice(0, split).trim(), value = line.slice(split + 1).trim();
      if (split < 1 || !term || !value || Object.hasOwn(replacements, term)) throw new Error(label("pronunciation_error"));
      replacements[term] = value;
    });
    Object.entries(S.specialPronunciations).forEach(function(pair) {
      if (Object.hasOwn(replacements, pair[0])) throw new Error(label("pronunciation_error"));
      replacements[pair[0]] = pair[1];
    });
    return replacements;
  }
  function setPronunciations(entries) {
    S.specialPronunciations = Object.create(null);
    var lines = [];
    Object.entries(entries).forEach(function(pair) {
      if (pair[0].includes("=")) S.specialPronunciations[pair[0]] = pair[1];
      else lines.push(pair.join("="));
    });
    fields.pronunciations.value = lines.join("\n");
  }
  function readProfile() {
    if (!S.settings || !S.settings.selected) throw new Error(label("profile_required"));
    if (S.pronunciationPending()) throw new Error(label("pronunciation_pending"));
    var conflict = [fields.voice_description, fields.reference_id, fields.instructions].find(function(input) { return input.validity.customError; });
    if (conflict) throw new Error(conflict.validationMessage);
    if (selectedReference() && !fields.reference_id.checkValidity()) throw new Error(label("model_need_reference"));
    if (profileCapability().voice_design && !fields.voice_description.value.trim()) throw new Error(label("model_need_description"));
    var replacements = S.pronunciationEntries();
    var profile = {name: fields.name.value.trim(), engine: fields.engine.value, language: fields.language.value,
      voice: fields.voice.value,
      speed: Number(fields.speed.value), instructions: fields.instructions.value.trim(),
      paragraph_pause: Number(fields.paragraph_pause.value), scene_pause: Number(fields.scene_pause.value), pronunciations: replacements};
    if (profileCapability().voice_design) profile.voice_description = fields.voice_description.value.trim();
    if (selectedReference()) profile.reference_id = fields.reference_id.value.trim();
    var phonemes = phonemeEntries(), prosody = S.profileProsody.read();
    if (Object.keys(phonemes).length) profile.phonemes = phonemes;
    if (Object.keys(prosody).length) profile.prosody = prosody;
    if (usesProviderBinding(profile.engine)) {
      profile.base_url = fields.base_url.value.trim() || profileCapability().default_base_url || "";
      profile.model = fields.provider_model.value.trim() || profileCapability().model || "";
      profile.api_key_env = fields.api_key_env.value.trim() || null;
      profile.supports_instructions = fields.supports_instructions.checked;
      if (providerFields(profileCapability())) {
        profile.voice = fields.provider_voice.value.trim(); profile.language = fields.provider_language.value.trim();
      }
    }
    return profile;
  }
  function pronunciationPending() {
    return Boolean(S.editingPronunciation !== null || fields.pronunciation_term.value.trim() ||
      fields.pronunciation_spoken.value.trim() || fields.pronunciation_ipa.value.trim());
  }
  function clearPronunciationDraft() {
    S.editingPronunciation = null;
    fields.pronunciation_term.value = fields.pronunciation_spoken.value = fields.pronunciation_ipa.value = "";
  }
  function editablePronunciations() {
    if (S.pronunciationScope === "profile") return S.pronunciationEntries();
    return Object.assign(Object.create(null), S.settings?.pronunciation_lexicon?.entries);
  }
  function storePronunciations(entries) {
    if (S.pronunciationScope === "profile") S.setPronunciations(entries);
    else if (Object.keys(entries).length) S.settings.pronunciation_lexicon = {
      schema_version: "lixity-pronunciation-lexicon/1", entries: entries,
    };
    else delete S.settings.pronunciation_lexicon;
    S.profilesDirty = true;
    S.invalidate();
    S.renderPronunciations();
    status(label("profiles_unsaved"));
  }
  function renderPronunciations() {
    var shared = S.pronunciationScope === "project";
    var needsUpgrade = shared && audioSchemaNumber(S.settings?.schema_version) < 5;
    fields.pronunciation_scope.value = S.pronunciationScope;
    fields.pronunciation_upgrade.hidden = !needsUpgrade;
    fields.pronunciation_controls.hidden = needsUpgrade;
    fields.pronunciation_project_hint.hidden = !shared;
    fields.pronunciation_bulk.hidden = shared;
    fields.pronunciation_ipa.closest("label").hidden = !shared;
    fields.pronunciation_list.setAttribute("aria-label", label(shared ? "pronunciation_scope_project" : "pronunciation_scope_profile"));
    fields.pronunciation_list.replaceChildren();
    if (needsUpgrade) return;
    var replacements;
    try { replacements = S.editablePronunciations(); }
    catch (_) { return; }
    var query = fields.pronunciation_search.value.trim().toLocaleLowerCase();
    var matches = 0;
    Object.entries(replacements).forEach(function([term, value]) {
      var ipa = shared ? value.ipa || "" : "";
      var spoken = shared ? value.respelling || "" : value;
      if (query && ![term, spoken, ipa].join(" ").toLocaleLowerCase().includes(query)) return;
      matches++;
      var row = node("li", fields.pronunciation_list, "row"); row.dataset.pronunciationRow = "true";
      node("span", row, "", term + " → " + [ipa && "/" + ipa + "/", spoken].filter(Boolean).join(" · "));
      var edit = button(row, "pronunciation_edit", function() {
        if (S.pronunciationPending()) { status(label("pronunciation_pending")); return; }
        S.editingPronunciation = term;
        fields.pronunciation_term.value = term;
        fields.pronunciation_spoken.value = spoken;
        fields.pronunciation_ipa.value = ipa;
        (shared && ipa ? fields.pronunciation_ipa : fields.pronunciation_spoken).focus();
      });
      edit.setAttribute("aria-label", label("pronunciation_edit") + ": " + term);
      var remove = button(row, "pronunciation_remove", function() {
        if (S.pronunciationPending()) { status(label("pronunciation_pending")); return; }
        try {
          var current = S.editablePronunciations();
          delete current[term];
          S.storePronunciations(current);
          fields.pronunciation_search.focus();
        } catch (error) { status(error.message); }
      });
      remove.setAttribute("aria-label", label("pronunciation_remove") + ": " + term);
    });
    fields.pronunciation_empty.hidden = matches > 0;
    fields.pronunciation_empty.textContent = label(query ? "pronunciation_not_found" : "pronunciation_empty");
  }
  function applyPronunciation() {
    try {
      var shared = S.pronunciationScope === "project";
      var entries = S.editablePronunciations(), term = fields.pronunciation_term.value.trim();
      var spoken = fields.pronunciation_spoken.value.trim(), ipa = fields.pronunciation_ipa.value.trim();
      if (shared && audioSchemaNumber(S.settings.schema_version) < 5) {
        S.guideToSchemaReview("pronunciation_schema_required"); return;
      }
      if (!term || (!spoken && !(shared && ipa)) ||
          [term, spoken, ipa].some(function(value) { return /[\u0000-\u001f\u007f]/.test(value); }) ||
          (Object.hasOwn(entries, term) && term !== S.editingPronunciation)) {
        throw new Error(label(shared ? "pronunciation_project_error" : "pronunciation_error"));
      }
      if (S.editingPronunciation !== null && S.editingPronunciation !== term) delete entries[S.editingPronunciation];
      entries[term] = shared ? Object.assign({}, ipa ? {ipa: ipa} : null, spoken ? {respelling: spoken} : null) : spoken;
      S.clearPronunciationDraft();
      S.storePronunciations(entries);
      fields.pronunciation_term.focus();
    } catch (error) { status(error.message); }
  }
  function stash() { if (S.settings && S.settings.selected) S.settings.profiles[S.settings.selected] = S.readProfile(); }
  function supportsEmptyProfiles() {
    return audioSchemaNumber(S.settings?.schema_version) >= 4;
  }
  function canSaveProfiles() {
    return Boolean(S.settings?.selected || (S.profilesDirty && S.supportsEmptyProfiles()));
  }
  function profileOptions() {
    options(fields.profile, Object.entries(S.settings.profiles).map(function(pair) { return [pair[0], pair[1].name]; }), S.settings.selected);
    showChoice("profile", true, true, label("profile_empty"));
    fields.create.disabled = S.migrationRequired || !S.profileConstraints || Object.keys(S.settings.profiles).length >= S.profileConstraints.maximum;
    fields.remove_profile.hidden = !S.settings.selected;
    fields.remove_profile.disabled = S.migrationRequired || fields.remove_profile.hidden;
  }
  function guideToSchemaReview(reason) {
    status(label(reason));
    if (!fields.schema_section.hidden) fields.schema_preview.focus();
  }
  function removeProfile() {
    if (S.migrationRequired || !S.settings?.selected) return;
    if (S.pronunciationPending()) { status(label("pronunciation_pending")); return; }
    var id = S.settings.selected;
    if (S.savedDirectionView && S.savedDirectionView.directions.some(function(item) { return item.profile_id === id; })) {
      status(label("profile_referenced")); return;
    }
    if (Object.keys(S.settings.profiles).length === 1 && !S.supportsEmptyProfiles()) {
      S.guideToSchemaReview("profile_remove_last_schema");
      return;
    }
    delete S.settings.profiles[id];
    S.profilesDirty = true;
    S.settings.selected = Object.keys(S.settings.profiles)[0] || "";
    S.profileOptions(); S.loadProfile(); status(label("profile_removed_draft"));
  }
  function create() {
    if (fields.create.disabled) return;
    try { S.stash(); } catch (error) { status(error.message); return; }
    var id = "narrator", index = 1;
    while (Object.hasOwn(S.settings.profiles, id)) id = "narrator_" + (++index);
    // Preserve languages that require an explicitly configured external provider.
    var projectLanguage = document.getElementById("set-language");
    var language = fields.language.value || (projectLanguage && projectLanguage.value) || document.documentElement.lang;
    var mlx = S.capabilities["mlx-audio"];
    var mlxPreset = Object.entries(mlx?.voices || {}).find(function(pair) {
      return pair[0] !== "reference" && pair[1].languages.includes(language);
    })?.[0];
    var mlxReady = Array.isArray(S.workers) &&
      S.workers.some(function(item) { return item.engines?.includes("mlx-audio") && item.state === "ready"; });
    var mlxReference = referenceSupported(mlx) && mlx.languages.includes(language);
    var authorEngine = mlxReady && (mlxReference || mlxPreset) ? "mlx-audio" : "ims-toucan", cap = S.capabilities[authorEngine];
    var engine = cap && cap.creation_enabled !== false && cap.languages.includes(language) ? authorEngine : "openai-compatible";
    cap = S.capabilities[engine];
    var external = !!cap.configurable_model, schema = audioSchemaNumber(S.settings.schema_version);
    if (external && schema < 4) { S.guideToSchemaReview("provider_schema_required"); return; }
    if (engine === "ims-toucan" && schema < 5) { S.guideToSchemaReview("phonemes_schema_required"); return; }
    if (schema < (cap.minimum_audio_schema || 0)) { S.guideToSchemaReview("profile_schema_required"); return; }
    var voice = engine === "mlx-audio" ? (S.allReferences.length || !mlxPreset ? "reference" : mlxPreset) : cap.reference_required ? "reference" :
      external ? "" : cap.default_voice || Object.keys(cap.voices)[0];
    var created = {name: label("new_profile"), engine: engine, language: language, voice: voice, speed: cap.speed.default,
      instructions: "", paragraph_pause: S.profileConstraints.default_paragraph_pause,
      scene_pause: S.profileConstraints.default_scene_pause, pronunciations: {}};
    S.settings.profiles[id] = created;
    S.profilesDirty = true;
    S.settings.selected = id; S.profileOptions(); S.loadProfile(); fields.name.focus();
  }
  async function save() {
    if (S.migrationRequired || S.profileSaving || !S.canSaveProfiles()) return false;
    if (S.recordingDurationChanged()) { status(label("recording_duration_unsaved")); return false; }
    if (S.openedContext !== context()) { status(label("pronunciation_context_changed")); return false; }
    try {
      if (!Array.from(fields.editor.querySelectorAll("input, select, textarea")).every(function(input) { return input.reportValidity(); })) return false;
      S.stash();
      var schema = audioSchemaNumber(S.settings.schema_version);
      if (schema < 3 && Object.values(S.settings.profiles).some(function(profile) { return profile.engine.startsWith("coqui"); })) {
        S.guideToSchemaReview("coqui_schema_required"); return false;
      }
      if (schema < 4 && Object.values(S.settings.profiles).some(function(profile) { return usesProviderBinding(profile.engine); })) {
        S.guideToSchemaReview("provider_schema_required"); return false;
      }
      if (schema < 5 && Object.values(S.settings.profiles).some(function(profile) {
        return profile.engine === "ims-toucan" || Object.keys(profile.phonemes || {}).length || Object.keys(profile.prosody || {}).length;
      })) { S.guideToSchemaReview("phonemes_schema_required"); return false; }
      if (Object.values(S.settings.profiles).some(function(profile) {
        return schema < (S.capabilities[profile.engine]?.minimum_audio_schema || 0);
      })) { S.guideToSchemaReview("profile_schema_required"); return false; }
      S.invalidate(); var serial = S.generation; S.setProfileSaving(true);
      status(label("saving"));
      await request("settings", {project_token: tokens().project_token, audio: S.settings});
      if (!S.valid(serial)) return false;
      location.reload();
      return true;
    } catch (error) {
      if (serial == null || S.valid(serial)) status(error.code === "voice-profile-in-use" ? label("profile_referenced") : error.message);
      return false;
    }
    finally {
      if (S.profileSaving) S.setProfileSaving(false);
      else if (serial == null || S.valid(serial)) fields.save.disabled = false;
    }
  }
  async function saveRecordingDuration() {
    if (fields.recording_duration_save.disabled || S.recordingDurationHasTake() || S.direction.dirty() || S.openedContext !== context()) return;
    if (S.pronunciationPending() || S.profilesDirty) {
      status(label(S.pronunciationPending() ? "pronunciation_pending" : "profiles_unsaved"));
      return;
    }
    var input = fields.recording_duration;
    if (!input.reportValidity()) return;
    var configuration = input.value === "" ? {} : {reference_seconds:input.valueAsNumber};
    var serial = S.generation;
    S.setProfileSaving(true); status(label("saving"));
    try {
      await request("settings", {project_token:tokens().project_token, audio_recording:configuration});
      if (S.valid(serial)) location.reload();
    } catch (error) {
      if (S.valid(serial)) status(error.message);
    } finally {
      S.setProfileSaving(false);
    }
  }
  S.applyWorkerInventory = applyWorkerInventory;
  S.workerFor = workerFor;
  S.workerGuide = workerGuide;
  S.updateWorkerStatus = updateWorkerStatus;
  S.updateRuntimeHint = updateRuntimeHint;
  S.updateModelFields = updateModelFields;
  S.voiceControls = voiceControls;
  S.loadProfile = loadProfile;
  S.setEditorDisabled = setEditorDisabled;
  S.setProfileSaving = setProfileSaving;
  S.pronunciationEntries = pronunciationEntries;
  S.setPronunciations = setPronunciations;
  S.readProfile = readProfile;
  S.pronunciationPending = pronunciationPending;
  S.clearPronunciationDraft = clearPronunciationDraft;
  S.editablePronunciations = editablePronunciations;
  S.storePronunciations = storePronunciations;
  S.renderPronunciations = renderPronunciations;
  S.applyPronunciation = applyPronunciation;
  S.stash = stash;
  S.supportsEmptyProfiles = supportsEmptyProfiles;
  S.canSaveProfiles = canSaveProfiles;
  S.profileOptions = profileOptions;
  S.guideToSchemaReview = guideToSchemaReview;
  S.removeProfile = removeProfile;
  S.create = create;
  S.save = save;
  S.saveRecordingDuration = saveRecordingDuration;
};
