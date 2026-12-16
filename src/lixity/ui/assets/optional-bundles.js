// Lightweight lazy-load triggers for optional workspace bundles (teleprompter & speech studio).
// Keeps heavy optional scripts out of initial manuscript parse/execution until explicitly opened.
(function () {
  "use strict";
  var body = document.body;
  if (!body) return;
  var components = window.LixityComponents;
  if (!components || typeof components.loadOptionalScript !== "function") return;

  // --- Teleprompter lazy trigger ---
  if (document.getElementById("lixity-teleprompter-library") && !window.LixityTeleprompter) {
    var teleprompterLoaded = false;
    var loadTeleprompter = function () {
      if (teleprompterLoaded) return Promise.resolve();
      return components.loadOptionalScript("lixity-teleprompter-library").then(function () {
        teleprompterLoaded = true;
      });
    };
    window.LixityTeleprompter = {
      open: function (sha) {
        return loadTeleprompter().then(function () {
          if (window.LixityTeleprompter && typeof window.LixityTeleprompter.open === "function") {
            return window.LixityTeleprompter.open(sha);
          }
        });
      },
      close: function () {}
    };
    document.addEventListener("click", function (event) {
      if (teleprompterLoaded) return;
      var target = event.target && event.target.closest ? event.target.closest("#reader-teleprompter") : null;
      if (!target) return;
      event.preventDefault();
      var selected = document.querySelector("#chapters .ptext.reader-selected, #chapters .ptext:focus-within");
      var sha = selected ? selected.dataset.paragraphSha256 : "";
      window.LixityTeleprompter.open(sha);
    });
    document.addEventListener("keydown", function (event) {
      if (teleprompterLoaded) return;
      if (!["p", "P"].includes(event.key) || event.ctrlKey || event.altKey || event.metaKey ||
          event.defaultPrevented || event.isComposing || event.repeat) return;
      if (event.target && event.target.closest && event.target.closest("input, textarea, select, [contenteditable], [role=dialog]") ||
          document.querySelector("dialog[open], #reader-settings[open], #reader-analysis-guide[open], #manuscript-context-menu:not([hidden])")) return;
      var state = window.LixityWorkbench && window.LixityWorkbench.state();
      if (!state || state.view !== "analysis" || state.surface !== "document") return;
      var control = document.getElementById("reader-teleprompter");
      if (!control || control.disabled || !control.getClientRects().length || getComputedStyle(control).visibility !== "visible") return;
      event.preventDefault();
      control.click();
    });
  }

  // --- Speech studio lazy trigger ---
  var settingsForm = document.getElementById("settings-form");
  var audioActions = document.getElementById("project-audio-settings-actions");
  if (body.dataset.speechCapable === "true" && body.dataset.readOnly !== "true" &&
      settingsForm && audioActions && document.getElementById("lixity-speech-library")) {
    var speechLoaded = false;
    var label = function (key) { return window.uiLabel("speech_" + key); };
    var canRender = body.dataset.speechRenderCapable === "true";
    function studioFailure() {
      window.LixityDesktopBridge.notifyFailure("speech_studio_open_failed");
    }
    var loadSpeech = function () {
      if (speechLoaded) return Promise.resolve();
      return components.loadOptionalScript("lixity-speech-library").then(function () {
        speechLoaded = true;
      });
    };
    var makeTrigger = function (parent, id, labelKey, icon, onActivate) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ctl";
      btn.id = id;
      btn.dataset.speechLazy = "true";
      if (icon && window.LixityIcons) {
        var caption = document.createElement("span");
        caption.className = "speech-icon-label";
        var text = document.createElement("span");
        text.textContent = label(labelKey);
        caption.append(window.LixityIcons.create(icon), text);
        btn.replaceChildren(caption);
      } else {
        btn.textContent = label(labelKey);
      }
      var helpKey = "speech_" + labelKey + "_help";
      var help = window.uiLabel(helpKey);
      if (help && help !== helpKey) btn.dataset.help = help;
      btn.addEventListener("click", function () {
        loadSpeech().then(function () { onActivate(btn); }).catch(studioFailure);
      });
      parent.appendChild(btn);
      return btn;
    };
    var triggerOpen = function (mode, probe, openerBtn) {
      if (probe) {
        var realProbe = document.querySelector("#btn-project-voice-probe:not([data-speech-lazy])");
        if (realProbe) { realProbe.click(); return; }
      }
      // The lazy placeholder is replaced by the real trigger while the bundle
      // loads; resolve the opener by id so focus can return to its replacement.
      var opener = openerBtn && openerBtn.id ? document.getElementById(openerBtn.id) : openerBtn;
      document.dispatchEvent(new CustomEvent("lixity:open-speech-studio", { detail: { mode: mode, opener: opener } }));
    };

    audioActions.classList.add("speech-project-actions");
    makeTrigger(audioActions, "btn-project-record-voice", "record_author_title", "mic", function (opener) { triggerOpen("reference", false, opener); });
    makeTrigger(audioActions, "btn-project-voice-probe", "voice_probe", "sparkles", function (opener) { triggerOpen("reference", true, opener); });
    makeTrigger(audioActions, "settings-speech", "profiles_title", "sliders", function (opener) { triggerOpen("profiles", false, opener); });
    makeTrigger(audioActions, "settings-speech-mic", "microphone_title", "volume-2", function (opener) { triggerOpen("microphone", false, opener); });
    var runtimeAction = document.getElementById("runtime-open");
    if (runtimeAction) audioActions.appendChild(runtimeAction);
    var outputShortcut = document.createElement("div");
    outputShortcut.className = "row speech-project-actions";
    outputShortcut.dataset.speechLazy = "true";
    audioActions.after(outputShortcut);
    makeTrigger(outputShortcut, "settings-speech-output", "go_to_chapter_audio", "file-text", function (opener) { triggerOpen("output", false, opener); });

    var toolbar = document.getElementById("manuscript-reader-controls");
    if (toolbar) {
      var existingSpeech = toolbar.querySelector("#reader-speech");
      var readerSpeech = existingSpeech || document.createElement("button");
      if (!existingSpeech) {
        readerSpeech.type = "button";
        toolbar.appendChild(readerSpeech);
      }
      readerSpeech.id = "reader-speech";
      readerSpeech.className = "ctl reader-compact-control";
      readerSpeech.dataset.speechLazy = "true";
      var audioSvg = window.LixityIcons ? window.LixityIcons.svg("headphones", { size: 16, strokeWidth: 1.85 }) : "";
      readerSpeech.innerHTML = '<span class="reader-control-icon" aria-hidden="true">' + audioSvg + '</span> <span class="reader-control-label">' + window.escapeHtml(label("reader_title")) + "</span>";
      readerSpeech.title = label("reader_title");
      readerSpeech.setAttribute("aria-controls", "modal-speech");
      readerSpeech.setAttribute("aria-expanded", "false");
      readerSpeech.dataset.help = label(canRender ? "reader_help" : "reader_help_plan");
      readerSpeech.addEventListener("click", function onLazyReaderSpeech() {
        if (speechLoaded) return;
        loadSpeech().then(function () { triggerOpen("reader", false, readerSpeech); }).catch(studioFailure);
      });
      var anchor = toolbar.querySelector(".reader-analysis-toggle-controls") ||
                   toolbar.querySelector("#workbench-overview-open") ||
                   toolbar.querySelector("#reader-analysis-settings");
      if (anchor && readerSpeech.nextSibling !== anchor) toolbar.insertBefore(readerSpeech, anchor);
    }

    document.addEventListener("lixity:open-speech-studio", function onLazyEvent(event) {
      if (speechLoaded) return;
      var detail = event && event.detail ? event.detail : {};
      loadSpeech().then(function () {
        document.dispatchEvent(new CustomEvent("lixity:open-speech-studio", { detail: detail }));
      }).catch(studioFailure);
    });
  }
})();
