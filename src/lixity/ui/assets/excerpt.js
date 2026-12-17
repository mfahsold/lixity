// Exact manuscript excerpts from the reader and the editor.
// One dialog, one request shape: the preview is the server's lixity-excerpt/1
// rendering for the chosen options, and marks never enter the text.
(function () {
  "use strict";
  var API = document.body.dataset.api || "";
  function excerptSettings(raw) {
    try {
      var data = JSON.parse(raw || "{}");
      return data && typeof data === "object" && !Array.isArray(data) ? data : {};
    } catch (_) { return {}; }
  }
  var defaults = excerptSettings(document.body.dataset.excerptDefaults);
  var contract = {marks: ["markers", "analysis", "research"], formats: ["text", "markdown", "json", "html"],
                  marker_states: ["open", "done"], max_context: 20};
  Object.assign(contract, excerptSettings(document.body.dataset.excerptContract));
  var MARK_LABELS = {
    markers: ["excerpt_mark_markers", "Work markers"],
    analysis: ["excerpt_mark_analysis", "Style analysis"],
    research: ["excerpt_mark_research", "Research links"]
  };
  var dialog = null, selectionNote = null, statusLine = null, previewPre = null, previewHtml = null;
  var dirtyBanner = null, dirtySave = null, dirtyContinue = null;
  var pendingSave = null, selectionToken = "", selectionSource = "";
  var current = null, serial = 0, preview = "", lastFormat = "text", requestTimer = null;

  function L(key, fallback) {
    var value = window.uiLabel ? window.uiLabel(key) : "";
    return value && value !== key ? value : (fallback || key);
  }
  function F(key, values, fallback) {
    if (window.uiFormat) {
      var formatted = window.uiFormat(key, values);
      if (formatted && formatted !== key) return formatted;
    }
    return String(fallback || key).replace(/\{(\w+)\}/g, function (match, name) {
      return Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match;
    });
  }
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }
  function optionChecked(name) {
    return Array.isArray(defaults[name]) ? defaults[name] : [];
  }

  function exportActions() {
    var foot = el("div", "excerpt-foot");
    var copy = el("button", "ctl", L("excerpt_copy", "Copy"));
    copy.type = "button";
    copy.dataset.excerptCopy = "1";
    copy.addEventListener("click", copyPreview);
    var download = el("button", "ctl", L("excerpt_download", "Save as file"));
    download.type = "button";
    download.dataset.excerptDownload = "1";
    download.addEventListener("click", downloadPreview);
    var close = el("button", "ctl", L("modal_close", "Close"));
    close.type = "button";
    close.addEventListener("click", function () { dialog.close(); });
    foot.append(copy, download, close);
    return foot;
  }

  function ensureDialog() {
    if (dialog) return dialog;
    dialog = document.createElement("dialog");
    dialog.id = "excerpt-dialog";
    dialog.className = "excerpt-dialog";
    dialog.setAttribute("aria-labelledby", "excerpt-heading");
    var form = document.createElement("div");
    form.className = "excerpt-form";

    var head = el("div", "excerpt-head");
    var title = el("h2", "", L("excerpt_title", "Excerpt"));
    title.id = "excerpt-heading";
    var closeTop = el("button", "ctl ctl-icon", "×");
    closeTop.type = "button";
    closeTop.setAttribute("aria-label", L("modal_close", "Close"));
    closeTop.addEventListener("click", function () { dialog.close(); });
    head.append(title, closeTop);

    selectionNote = el("p", "ctl-note excerpt-selection");

    dirtyBanner = el("div", "excerpt-dirty");
    dirtyBanner.hidden = true;
    var dirtyText = el("p", "ctl-note", L("excerpt_unsaved", "There are unsaved changes."));
    dirtySave = el("button", "ctl", L("excerpt_save_continue", "Save and continue"));
    dirtySave.type = "button";
    dirtyContinue = el("button", "ctl", L("excerpt_use_saved", "Use saved state"));
    dirtyContinue.type = "button";
    dirtyBanner.append(dirtyText, dirtySave, dirtyContinue);

    var layout = el("div", "excerpt-layout");
    var options = el("div", "excerpt-options");
    var contextField = el("label", "excerpt-field");
    contextField.append(el("span", "", L("excerpt_context", "Context")));
    var contextInput = document.createElement("input");
    contextInput.type = "number";
    contextInput.min = "0";
    contextInput.max = String(Number(contract.max_context) || 20);
    contextInput.step = "1";
    contextInput.value = String(Number(defaults.context || 0));
    contextInput.dataset.excerptContext = "1";
    contextInput.className = "ctl";
    contextField.append(contextInput);

    var marksField = document.createElement("fieldset");
    marksField.className = "excerpt-marks-options";
    marksField.append(el("legend", "", L("excerpt_marks", "Marks")));
    (contract.marks || []).forEach(function (name) {
      var entry = MARK_LABELS[name] || [name, name];
      var wrap = el("label", "form-checkbox");
      var box = document.createElement("input");
      box.type = "checkbox";
      box.value = name;
      box.dataset.excerptMark = name;
      box.checked = optionChecked("marks").indexOf(name) >= 0;
      if (name === "research" && document.body.dataset.manuscriptLinks === "0") {
        box.disabled = true;
        box.title = L("excerpt_research_unavailable", "Research marks are unavailable in this project.");
      }
      wrap.append(box, document.createTextNode(" " + L(entry[0], entry[1])));
      marksField.append(wrap);
    });

    var formatField = el("label", "excerpt-field");
    formatField.append(el("span", "", L("excerpt_format", "Format")));
    var formatSelect = document.createElement("select");
    formatSelect.className = "ctl";
    formatSelect.dataset.excerptFormat = "1";
    (contract.formats || []).forEach(function (name) {
      var option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      formatSelect.append(option);
    });
    formatSelect.value = defaults.format || "text";
    if (!formatSelect.value) formatSelect.selectedIndex = 0;
    formatField.append(formatSelect);

    var evidenceField = el("label", "form-checkbox");
    var evidence = document.createElement("input");
    evidence.type = "checkbox";
    evidence.dataset.excerptEvidence = "1";
    evidence.checked = Boolean(defaults.evidence);
    evidenceField.append(evidence, document.createTextNode(" " + L("excerpt_evidence", "Evidence")));

    var doneField = el("label", "form-checkbox");
    var done = document.createElement("input");
    done.type = "checkbox";
    done.dataset.excerptDone = "1";
    done.checked = optionChecked("marker_states").indexOf("done") >= 0;
    doneField.append(done, document.createTextNode(" " + L("excerpt_marker_done", "Completed markers")));

    options.append(contextField, marksField, formatField, evidenceField);
    if ((contract.marker_states || []).indexOf("done") >= 0) options.append(doneField);

    var previewWrap = el("div", "excerpt-preview-wrap");
    previewWrap.append(el("h3", "", L("excerpt_preview", "Preview")));
    var previewBox = el("div", "excerpt-preview");
    previewPre = document.createElement("pre");
    previewPre.dataset.excerptText = "1";
    previewHtml = el("div", "excerpt-html");
    previewHtml.dataset.excerptHtml = "1";
    previewHtml.hidden = true;
    previewBox.append(previewPre, previewHtml);
    statusLine = el("p", "ctl-note excerpt-status");
    statusLine.setAttribute("role", "status");
    statusLine.setAttribute("aria-live", "polite");
    previewWrap.append(previewBox, statusLine);

    layout.append(options, previewWrap);

    form.append(head, selectionNote, dirtyBanner, layout, exportActions());
    dialog.append(form);
    document.body.append(dialog);
    dialog.addEventListener("close", function () {
      if (!dialog.open) resetSelection();
    });
    // A number field can emit a second change on blur during the Copy click.
    dialog.addEventListener("input", scheduleRequest);
    return dialog;
  }

  function setStatus(message, kind) {
    if (!statusLine) return;
    statusLine.textContent = message || "";
    statusLine.className = "ctl-note excerpt-status" + (kind ? " " + kind : "");
  }

  function invalidatePreview() {
    clearTimeout(requestTimer);
    serial++;
    setPreview("", "text");
  }

  function resetSelection() {
    current = null;
    selectionToken = selectionSource = "";
    if (pendingSave) document.removeEventListener("lixity:editor-saved", pendingSave);
    pendingSave = null;
    invalidatePreview();
  }

  function setPreview(text, format) {
    dialog.querySelector("[data-excerpt-copy]").disabled = !text;
    dialog.querySelector("[data-excerpt-download]").disabled = !text;
    preview = text;
    lastFormat = format;
    previewPre.hidden = format === "html";
    previewHtml.hidden = format !== "html";
    previewHtml.innerHTML = format === "html" ? text : "";
    previewPre.textContent = format === "html" ? "" : text;
  }

  function options() {
    var marks = Array.from(dialog.querySelectorAll("[data-excerpt-mark]:checked"), function (box) { return box.value; });
    var states = ["open"];
    var done = dialog.querySelector("[data-excerpt-done]");
    if (done && done.checked) states.push("done");
    var language = String(document.documentElement.lang || "en").split("-")[0] || "en";
    return {
      context: Number(dialog.querySelector("[data-excerpt-context]").valueAsNumber || 0),
      marks: marks,
      marker_states: states,
      format: dialog.querySelector("[data-excerpt-format]").value,
      evidence: dialog.querySelector("[data-excerpt-evidence]").checked,
      language: language
    };
  }

  function projectToken() {
    var host = document.getElementById("workspace-reader");
    return (host && host.dataset.projectToken) || document.body.dataset.manuscriptProjectToken || "";
  }

  function selectionIsCurrent() {
    if (selectionToken && selectionToken === projectToken() &&
        selectionSource === (document.body.dataset.manuscriptSourceSha256 || "")) return true;
    resetSelection();
    setStatus(L("excerpt_unavailable", "Excerpts are unavailable in this view."), "err");
    return false;
  }

  function scheduleRequest() {
    if (!current) return;
    invalidatePreview();
    setStatus(L("excerpt_loading", "Creating excerpt…"));
    requestTimer = setTimeout(requestPreview, 250);
  }

  async function requestPreview() {
    if (!current) return;
    if (!selectionIsCurrent()) return;
    var mine = ++serial;
    var chosen = options();
    setStatus(L("excerpt_loading", "Creating excerpt…"));
    var payload = {project_token: selectionToken, selection: current, options: chosen};
    if (selectionSource) payload.expected_source_sha256 = selectionSource;
    try {
      var response = await window.LixityComponents.request(API + "/excerpt", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      var body = await response.text();
      if (mine !== serial || !dialog.open || !selectionIsCurrent()) return;
      if (!response.ok) {
        var message = body;
        try { message = JSON.parse(body).message || body; } catch (error) { /* keep raw */ }
        setStatus(F("excerpt_error", {reason: message}, "Excerpt failed: " + message), "err");
        return;
      }
      setPreview(body, chosen.format);
      setStatus("");
    } catch (error) {
      if (mine === serial) {
        setStatus(F("excerpt_error", {reason: String(error && error.message || error)},
          "Excerpt failed: " + error), "err");
      }
    }
  }

  function paragraphText(panel) {
    var paragraph = panel.querySelector(".ptext-inner > p");
    return paragraph ? paragraph.textContent : "";
  }

  function paragraphOrdinal(panel) {
    if (!panel || !panel.id) return null;
    var ordinal = Number(String(panel.id).replace("p-", "")) + 1;
    return Number.isFinite(ordinal) ? ordinal : null;
  }

  function selectionDetail(anchor) {
    var ordinal = paragraphOrdinal(anchor.panel);
    return F("excerpt_selection_paragraph", {
      ordinal: ordinal || 1,
      start: anchor.anchor.start_line,
      end: anchor.anchor.end_line
    }, "Paragraph " + (ordinal || 1) + " · lines " + anchor.anchor.start_line + "–" + anchor.anchor.end_line);
  }

  function wholeParagraph(panel) {
    var text = paragraphText(panel);
    if (!text) return null;
    return {
      panel: panel,
      anchor: {
        start_line: Number(panel.dataset.start),
        end_line: Number(panel.dataset.end),
        paragraph_sha256: panel.dataset.paragraphSha256,
        start: 0,
        end: Array.from(text).length,
        quote: text
      }
    };
  }

  function panelAnchor(panel) {
    var text = paragraphText(panel);
    var helper = window.LixityManuscriptSelection;
    var exact = helper && text ? helper.anchor(function () { return text; }) : null;
    if (exact && exact.panel === panel) return exact;
    return wholeParagraph(panel);
  }

  function proceed(selection, detail) {
    if (!selection) { setStatus(L("excerpt_unavailable", "Excerpts are unavailable in this view."), "err"); return; }
    current = selection;
    selectionToken = projectToken();
    selectionSource = document.body.dataset.manuscriptSourceSha256 || "";
    selectionNote.textContent = detail || "";
    requestPreview();
  }

  function openWith(prepare) {
    ensureDialog();
    dirtyBanner.hidden = true;
    resetSelection();
    setStatus("");
    if (window.LixityManuscriptEditor && window.LixityManuscriptEditor.isDirty()) {
      dirtyBanner.hidden = false;
      dirtySave.onclick = function () {
        dirtyBanner.hidden = true;
        setStatus(L("excerpt_loading", "Creating excerpt…"));
        pendingSave = function (event) {
          pendingSave = null;
          if (!dialog.open) return;
          if (event.detail && event.detail.dirty) {
            dirtyBanner.hidden = false;
            setStatus(L("excerpt_unsaved_still", "The manuscript still has unsaved changes."), "err");
            return;
          }
          prepare();
        };
        document.addEventListener("lixity:editor-saved", pendingSave, {once: true});
        window.LixityManuscriptEditor.saveNow();
      };
      dirtyContinue.onclick = function () { dirtyBanner.hidden = true; prepare(); };
    } else {
      prepare();
    }
    if (!dialog.open) dialog.showModal();
  }

  function openForPanel(panel) {
    if (!panel) return;
    openWith(function () {
      var anchor = panelAnchor(panel);
      if (!anchor) { setStatus(L("excerpt_unavailable", "Excerpts are unavailable in this view."), "err"); return; }
      proceed({kind: "user_selection", ...anchor.anchor}, selectionDetail(anchor));
    });
  }

  function currentChapter() {
    var control = document.getElementById("reader-chapter");
    var option = control && control.selectedOptions && control.selectedOptions[0];
    var number = option && option.dataset.chapterNumber;
    if (number != null && number !== "") return Number(number);
    var chapter = document.querySelector("#chapters .chapter");
    var match = chapter && /(\d+)$/.exec(chapter.id || "");
    return match ? Number(match[1]) : null;
  }

  function openForChapter() {
    var chapter = currentChapter();
    if (chapter == null) { openForPanel(targetPanel()); return; }
    openWith(function () {
      proceed({kind: "chapter", chapter: chapter},
        F("excerpt_selection_chapter", {chapter: chapter}, "Chapter " + chapter));
    });
  }

  function targetPanel() {
    var focused = document.querySelector("#chapters .ptext:focus-within");
    if (focused) return focused;
    var selected = window.getSelection();
    if (selected && selected.rangeCount) {
      var node = selected.getRangeAt(0).startContainer;
      var element = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
      var panel = element && element.closest("#chapters .ptext");
      if (panel) return panel;
    }
    return Array.from(document.querySelectorAll("#chapters .ptext")).find(function (candidate) {
      return candidate.getBoundingClientRect().bottom > 0;
    }) || null;
  }

  async function copyPreview() {
    if (!preview || !selectionIsCurrent()) return;
    var mine = serial;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(preview);
      } else {
        var area = document.createElement("textarea");
        area.value = preview;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.append(area);
        area.select();
        document.execCommand("copy");
        area.remove();
      }
      if (mine === serial) setStatus(L("excerpt_copied", "Copied."));
    } catch (error) {
      if (mine === serial) setStatus(L("excerpt_copy_failed", "Copy failed."), "err");
    }
  }

  function downloadPreview() {
    if (!preview || !selectionIsCurrent()) return;
    var extension = {json: "json", text: "txt", markdown: "md", html: "html"}[lastFormat] || "txt";
    var type = lastFormat === "html" ? "text/html;charset=utf-8" : "text/plain;charset=utf-8";
    if (window.LixityComponents && typeof window.LixityComponents.downloadBlob === "function") {
      window.LixityComponents.downloadBlob(new Blob([preview], {type: type}), "excerpt." + extension, 1000);
      return;
    }
    var url = URL.createObjectURL(new Blob([preview], {type: type}));
    var link = document.createElement("a");
    link.href = url;
    link.download = "excerpt." + extension;
    link.click();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function editorParagraph() {
    var api = window.LixityManuscriptEditor;
    var line = api && typeof api.currentLine === "function" ? api.currentLine() : null;
    if (!Number.isInteger(line)) return null;
    var panels = Array.from(document.querySelectorAll("#chapters .ptext[data-start][data-end]"));
    var panel = panels.find(function (candidate) {
      return Number(candidate.dataset.start) <= line && line <= Number(candidate.dataset.end);
    });
    if (!panel) return null;
    var ordinal = paragraphOrdinal(panel);
    if (ordinal == null) return null;
    return {selection: {kind: "paragraph", paragraph: ordinal},
      detail: F("excerpt_selection_paragraph_short", {ordinal: ordinal, line: line}, "Paragraph " + ordinal + " · line " + line)};
  }

  function openEditorParagraph() {
    openWith(function () {
      var target = editorParagraph();
      if (target) { proceed(target.selection, target.detail); return; }
      var chapter = currentChapter();
      if (chapter != null) {
        proceed({kind: "chapter", chapter: chapter},
          F("excerpt_selection_chapter", {chapter: chapter}, "Chapter " + chapter));
        return;
      }
      setStatus(L("excerpt_unavailable", "Excerpts are unavailable in this view."), "err");
    });
  }

  function editorVisible() {
    var section = document.getElementById("manuscript-editor");
    return Boolean(section && !section.hidden);
  }

  function mountEditorButton() {
    var toolbar = document.querySelector(".manuscript-editor-toolbar");
    if (!toolbar) return false;
    if (!toolbar.querySelector("[data-excerpt-editor]")) {
      var editorButton = el("button", "ctl ctl-sm", L("excerpt_action", "Excerpt"));
      editorButton.type = "button";
      editorButton.dataset.excerptEditor = "1";
      editorButton.title = L("excerpt_action_hint", "Create an exact excerpt of this paragraph or the selected text.");
      editorButton.addEventListener("click", openEditorParagraph);
      toolbar.append(editorButton);
    }
    return true;
  }

  if (!mountEditorButton()) {
    // The editor script loads after the workspace scripts and builds its
    // toolbar on demand; mount the entry once it exists, then stop observing.
    var editorMount = new MutationObserver(function () {
      if (mountEditorButton()) editorMount.disconnect();
    });
    editorMount.observe(document.body, {childList: true, subtree: true});
  }

  window.LixityExcerpt = {
    openForPanel: openForPanel,
    openParagraph: function () { if (editorVisible()) openEditorParagraph(); else openForPanel(targetPanel()); },
    openChapter: openForChapter
  };
})();
