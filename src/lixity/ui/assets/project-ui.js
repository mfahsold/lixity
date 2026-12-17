// Project surfaces: import, recent projects, view switching and the
// workspace bridges (extracted from dashboard.js).

// --- Workspace & Project Modals -------------------------------------------
var importedFileContent = "";
var importedFileRead = 0;
var researchTemplateChoice = null;
var manuscriptFile = null;
var manuscriptInput = document.getElementById("ms-file");
var manuscriptButton = document.querySelector('[data-action="load"]');

function supportedManuscriptFile(file) {
  return file && /\.(md|markdown|txt)$/i.test(file.name);
}

function manuscriptFileError(key) {
  var status = document.getElementById("ctl-status");
  if (status) {
    status.className = "ctl-status err";
    status.textContent = uiLabel(key || "manuscript_file_invalid");
  }
}

function selectManuscriptFiles(files) {
  if (!manuscriptInput) return;
  var valid = files && files.length === 1 && supportedManuscriptFile(files[0]);
  if (valid) manuscriptFile = files[0];
  var transfer = new DataTransfer();
  if (manuscriptFile) transfer.items.add(manuscriptFile);
  manuscriptInput.files = transfer.files;
  if (!valid) { manuscriptFileError(); return; }
  document.getElementById("manuscript-file-name").textContent = manuscriptFile.name;
  if (manuscriptButton && manuscriptButton.hasAttribute("aria-busy")) return;
  if (manuscriptButton) manuscriptButton.disabled = false;
  window.LixityComponents.setStatus("ctl-status", "");
}

function switchModalTab(targetPaneId) {
  var targetPane = document.getElementById(targetPaneId);
  var dialog = targetPane && targetPane.closest("dialog");
  if (!dialog) return;
  dialog.querySelectorAll(".modal-tab-btn[data-tab-target]").forEach(function (btn) {
    var isTarget = btn.dataset.tabTarget === targetPaneId;
    btn.classList.toggle("active", isTarget);
    btn.setAttribute("aria-selected", String(isTarget));
  });
  dialog.querySelectorAll(".modal-tab-pane").forEach(function (pane) {
    var active = pane.id === targetPaneId;
    pane.classList.toggle("active", active);
    pane.hidden = !active;
  });
}

function showProjectCreate(startWriting) {
  var modal = document.getElementById("modal-project-create");
  if (!modal || modal.open || typeof modal.showModal !== "function") return;
  // Discard responses from import attempts made before this opening.
  importedFileRead++;
  var feedback = document.getElementById("import-project-status");
  if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
  switchModalTab(startWriting ? "tab-pane-scratch" : "tab-pane-import");
  modal.showModal();
  var first = document.getElementById(startWriting ? "new-proj-title" : "import-dropzone");
  if (first) first.focus();
  return modal;
}

function updateImportLanguagePreview() {
  var langEl = document.getElementById("import-fpc-lang");
  var langSelect = document.getElementById("import-proj-lang");
  if (langEl && langSelect && langSelect.selectedOptions.length) {
    langEl.textContent = langSelect.selectedOptions[0].textContent;
  }
}

function docxConversionNote(item) {
  var element = item && item.element;
  if (!["table", "drawing", "footnote"].includes(element)) return uiLabel("import_loss_other");
  var description = uiLabel("import_loss_" + element);
  if (!Number.isSafeInteger(item.position) || item.position < 1) return description;
  var position = uiFormat(element === "table" ? "import_loss_block" : "import_loss_paragraph", {
    number: item.position.toLocaleString(document.documentElement.lang || "en")
  });
  return position + " · " + description;
}

function resetImportPreview(submitBtn) {
  importedFileContent = "";
  if (submitBtn) submitBtn.disabled = true;
  var previewBox = document.getElementById("import-preview-box");
  if (previewBox) previewBox.style.display = "none";
  var lossEl = document.getElementById("import-fpc-loss");
  if (lossEl) { lossEl.replaceChildren(); lossEl.hidden = true; }
  return lossEl;
}

function processImportedFiles(files) {
  if (!files || !files.length) return;
  var submitBtn = document.getElementById("btn-submit-import-project");
  if (submitBtn && submitBtn.hasAttribute("aria-busy")) return;
  var file = files[0];
  var valid = files.length === 1 && (supportedManuscriptFile(file) || /\.docx$/i.test(file.name));
  // Keep the File snapshot, but allow choosing the same file again after a
  // failed read or a rejected drop (native pickers otherwise emit no change).
  var fileInput = document.getElementById("import-file-input");
  if (fileInput) fileInput.value = "";
  var read = ++importedFileRead;
  var lossEl = resetImportPreview(submitBtn);
  var feedback = document.getElementById("import-project-status");
  if (!valid) {
    if (feedback) {
      feedback.className = "ctl-status project-form-status err";
      feedback.textContent = uiLabel("import_file_invalid");
      feedback.hidden = false;
      feedback.scrollIntoView({block: "nearest"});
    }
    return;
  }
  var isDocx = /\.docx$/i.test(file.name);
  if (feedback) {
    feedback.className = "ctl-status project-form-status loading";
    feedback.textContent = uiLabel(isDocx ? "import_docx_converting" : "research_ingesting_reading");
    feedback.hidden = false;
  }

  if (isDocx) {
    var docxReader = new FileReader();
    docxReader.onload = async function (e) {
      if (read !== importedFileRead) return;
      var dataUrl = String(e.target.result || "");
      var base64Content = dataUrl.indexOf(",") !== -1 ? dataUrl.split(",")[1] : dataUrl;
      try {
        var apiUrl = (typeof API !== "undefined" ? API : (document.body.dataset.api || "")) + "/manuscript-import-preview";
        var res = await window.LixityComponents.request(apiUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({filename: file.name, content_base64: base64Content})
        });
        var data = await res.json();
        if (read !== importedFileRead) return;
        if (!res.ok || !data.ok) {
          throw new Error(data.message || uiLabel("manuscript_read_failed"));
        }
        importedFileContent = data.markdown || "";
        var cleanStem = file.name.replace(/\.[^/.]+$/, "").replace(/[-_]+/g, " ");
        var detectedTitle = cleanStem;
        var chapters = 0;
        if (Array.isArray(data.headings)) {
          var h1 = data.headings.find(function (h) { return h.level === 1; });
          if (h1 && h1.text) detectedTitle = h1.text.trim();
          chapters = data.headings.filter(function (h) { return h.level <= 2; }).length;
        }
        var words = Number(data.word_count) || (importedFileContent.trim().match(/\S+/g) || []).length;

        var previewBox = document.getElementById("import-preview-box");
        if (previewBox) previewBox.style.display = "flex";

        var fNameEl = document.getElementById("import-fpc-filename");
        if (fNameEl) fNameEl.textContent = file.name;

        var statsEl = document.getElementById("import-fpc-stats");
        if (statsEl) {
          statsEl.textContent = uiFormat("wizard_preview_stats", {
            words: words.toLocaleString(document.documentElement.lang || "en"),
            chapters: chapters
          });
        }
        updateImportLanguagePreview();

        var titleInput = document.getElementById("import-proj-title");
        if (titleInput) titleInput.value = detectedTitle;

        if (Array.isArray(data.loss_report) && data.loss_report.length > 0 && lossEl) {
          var titleSpan = document.createElement("div");
          titleSpan.className = "fpc-loss-title";
          titleSpan.textContent = uiCountFormat("import_loss_warning", data.loss_report.length);
          var list = document.createElement("ul");
          data.loss_report.forEach(function (item) {
            var li = document.createElement("li");
            li.textContent = docxConversionNote(item);
            list.appendChild(li);
          });
          lossEl.append(titleSpan, list);
          lossEl.hidden = false;
        }

        if (submitBtn && !submitBtn.hasAttribute("aria-busy")) {
          submitBtn.disabled = false;
        }
        if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
      } catch (err) {
        if (read !== importedFileRead) return;
        if (feedback) {
          feedback.className = "ctl-status project-form-status err";
          feedback.textContent = err.message || uiLabel("manuscript_read_failed");
          feedback.hidden = false;
        }
      }
    };
    docxReader.onerror = function () {
      if (read !== importedFileRead) return;
      if (feedback) {
        feedback.className = "ctl-status project-form-status err";
        feedback.textContent = uiLabel("manuscript_read_failed");
        feedback.hidden = false;
      }
    };
    docxReader.readAsDataURL(file);
    return;
  }

  var reader = new FileReader();
  reader.onload = function (e) {
    if (read !== importedFileRead) return;
    var text = String(e.target.result || "");
    importedFileContent = text;

    // Detect title: first # Heading or file stem
    var titleMatch = text.match(/^#\s+([^\n\r]+)/m);
    var cleanStem = file.name.replace(/\.[^/.]+$/, "").replace(/[-_]+/g, " ");
    var detectedTitle = titleMatch ? titleMatch[1].trim() : cleanStem;

    // Detect chapters: count lines starting with ##
    var chapterMatches = text.match(/^##\s+[^\n\r]+/gm);
    var chapterCount = chapterMatches ? chapterMatches.length : 0;

    // Word count
    var words = (text.trim().match(/\S+/g) || []).length;

    // Update UI Preview
    var previewBox = document.getElementById("import-preview-box");
    if (previewBox) previewBox.style.display = "flex";

    var fNameEl = document.getElementById("import-fpc-filename");
    if (fNameEl) fNameEl.textContent = file.name;

    var statsEl = document.getElementById("import-fpc-stats");
    if (statsEl) {
      statsEl.textContent = uiFormat("wizard_preview_stats", {
        words: words.toLocaleString(document.documentElement.lang || "en"), chapters: chapterCount
      });
    }

    updateImportLanguagePreview();

    var titleInput = document.getElementById("import-proj-title");
    if (titleInput) {
      titleInput.value = detectedTitle;
    }

    if (submitBtn && !submitBtn.hasAttribute("aria-busy")) {
      submitBtn.disabled = false;
    }
    if (feedback) { feedback.textContent = ""; feedback.hidden = true; }
  };
  reader.onerror = function () {
    if (read !== importedFileRead) return;
    if (feedback) {
      feedback.className = "ctl-status project-form-status err";
      feedback.textContent = uiLabel("manuscript_read_failed");
      feedback.hidden = false;
    }
  };
  reader.readAsText(file);
}

var exampleOpening = false;
async function openExample(button, form, fragment) {
  if (exampleOpening) return;
  exampleOpening = true;
  try {
    await submitProjectForm(form, "project-create", {template: "warehouse-4"}, button, fragment);
  } finally {
    exampleOpening = false;
  }
}
document.querySelectorAll("[data-open-example]").forEach(function (exampleButton) {
  exampleButton.addEventListener("click", function () {
    void openExample(
      exampleButton,
      exampleButton.closest(".welcome-option") || exampleButton.closest(".empty-analysis-state") || exampleButton
    );
  });
});

// Use the checked paragraph identities so public excerpts need not embed sample prose.
const exampleTasks = {
  compare: [
    {paragraph: "3947427b301b000648966b8996e583af266f095034a61801f1055d941ba4d0a1",
      replacement: "Only then did she wonder why he had left the line blank."},
    {paragraph: "121d235657a4524c9c165f0c5eceb395fec90b33646b1c22dd312d47450319cd",
      replacement: "Schritte hinter dem Tor. Mara hob die Hand. Der Wächter erstarrte. Noch ein Schritt. Dann kam Ivo um die Ecke, den Mantel über dem Arm."},
  ],
  source: [
    {paragraph: "87fdbdbf2f70fd128d261618d69bf4d3d51733e9e88a3e385966b14f6a7bdf1b"},
    {paragraph: "b01a6e4cfecbeae4b46eaef5cc00de569e9595fdacfbbdc6bd80083de5e641bf"},
  ],
};
document.querySelectorAll("[data-example-task]").forEach(function(button) {
  button.addEventListener("click", function() {
    void openExample(button, button.closest("[data-welcome-tasks]"), "#example-task-" + button.dataset.exampleTask);
  });
});

window.addEventListener("load", function() {
  const match = /^#example-task-(compare|source)$/.exec(location.hash);
  if (!match || document.body.dataset.readOnly === "true") return;
  history.replaceState(history.state, "", location.pathname + location.search);
  const tasks = exampleTasks[match[1]];
  const links = window.LixityManuscriptLinks;
  const panels = Array.from(document.querySelectorAll("#chapters .ptext")).filter(function(panel) {
    return tasks.some(task => task.paragraph === panel.dataset.paragraphSha256);
  });
  if (panels.length !== 1) return;
  const panel = panels[0];
  const task = tasks.find(item => item.paragraph === panel.dataset.paragraphSha256);
  links.navigate(panel);
  if (task.replacement) {
    void window.LixityManuscriptEditor?.openExampleComparison(panel, links.text(panel), task.replacement);
  } else {
    void links.passage?.(panel);
  }
});

document.addEventListener("click", function (event) {
  var manuscriptDrop = event.target.closest("#manuscript-dropzone");
  if (manuscriptDrop && event.target !== manuscriptInput) {
    if (manuscriptInput) manuscriptInput.click();
    return;
  }
  var tabBtn = event.target.closest(".modal-tab-btn");
  if (tabBtn && tabBtn.dataset.tabTarget) {
    switchModalTab(tabBtn.dataset.tabTarget);
    return;
  }

  var newBtn = event.target.closest("#btn-modal-new-project, #hero-btn-new-project, #hero-btn-write, #analysis-empty-import");
  if (newBtn) {
    showProjectCreate(newBtn.id === "hero-btn-write");
    return;
  }

  var recentBtn = event.target.closest("[data-recent-project-path]");
  if (recentBtn) {
    openExistingProject(recentBtn.dataset.recentProjectPath, false);
    return;
  }
  var clearRecent = event.target.closest("[data-clear-recent-projects]");
  if (clearRecent) {
    void clearRecentProjects();
    return;
  }
  var openBtn = event.target.closest("#btn-modal-open-project, #hero-btn-open-project");
  if (openBtn) {
    openExistingProject(null, openBtn.id === "hero-btn-open-project");
    return;
  }

  var importDrop = event.target.closest("#import-dropzone");
  if (importDrop) {
    var fileInput = document.getElementById("import-file-input");
    if (fileInput && event.target !== fileInput) fileInput.click();
    return;
  }

  var switchToImportBtn = event.target.closest("#link-switch-to-import");
  if (switchToImportBtn) {
    var modalOpen = document.getElementById("modal-project-open");
    if (modalOpen && typeof modalOpen.close === "function") modalOpen.close();
    showProjectCreate(false);
    return;
  }

  var closeBtn = event.target.closest("[data-close-modal]");
  if (closeBtn) {
    var dialog = closeBtn.closest("dialog");
    if (dialog && typeof dialog.close === "function") dialog.close();
    return;
  }

  if (event.target.tagName === "DIALOG" && event.target.classList.contains("lixity-modal")) {
    var rect = event.target.getBoundingClientRect();
    var isInDialog = (rect.top <= event.clientY && event.clientY <= rect.top + rect.height
      && rect.left <= event.clientX && event.clientX <= rect.left + rect.width);
    if (!isInDialog) {
      if (typeof event.target.requestClose === "function") {
        event.target.requestClose();
      } else {
        var cancelEvent = new Event("cancel", { cancelable: true });
        if (event.target.dispatchEvent(cancelEvent) && typeof event.target.close === "function") {
          event.target.close();
        }
      }
    }
  }
});

// Dropzone Drag & Drop events
["dragenter", "dragover"].forEach(function (eventName) {
  document.addEventListener(eventName, function (e) {
    var dropzone = e.target.closest(".file-dropzone");
    if (dropzone) {
      e.preventDefault();
      dropzone.classList.add("dragover");
    }
  });
});

["dragleave", "drop"].forEach(function (eventName) {
  document.addEventListener(eventName, function (e) {
    var dropzone = e.target.closest(".file-dropzone");
    if (dropzone) {
      dropzone.classList.remove("dragover");
    }
  });
});

document.addEventListener("drop", function (e) {
  if (e.target.closest("#manuscript-dropzone")) {
    e.preventDefault();
    selectManuscriptFiles(e.dataTransfer && e.dataTransfer.files);
    return;
  }
  var importDrop = e.target.closest("#import-dropzone");
  if (importDrop && e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
    e.preventDefault();
    processImportedFiles(e.dataTransfer.files);
    return;
  }
});

document.addEventListener("change", function (event) {
  if (event.target === manuscriptInput) {
    selectManuscriptFiles(event.target.files);
    return;
  }
  if (event.target.id === "import-proj-lang") {
    updateImportLanguagePreview();
  }
  if (event.target.id === "import-file-input" && event.target.files && event.target.files.length) {
    processImportedFiles(event.target.files);
    return;
  }

  if (event.target.name === "proj_template") {
    document.querySelectorAll(".template-card").forEach(function (card) {
      card.classList.toggle("active", card.contains(event.target));
    });
    var rBox = document.getElementById("new-proj-research");
    if (rBox) {
      if (event.target.value === "research") {
        if (researchTemplateChoice === null) researchTemplateChoice = rBox.checked;
        rBox.checked = true;
        rBox.disabled = true;
      } else {
        rBox.disabled = false;
        if (researchTemplateChoice !== null) rBox.checked = researchTemplateChoice;
        researchTemplateChoice = null;
      }
      document.getElementById("new-proj-research-required").hidden = !rBox.disabled;
    }
  }
});

var RECENT_PROJECTS_KEY = "lixity:recent-projects";
var RECENT_PROJECTS_LIMIT = 8;
var desktopHistory = typeof window.lixityDesktop?.recentProjects === "function" ? window.lixityDesktop : null;
var desktopRecentProjects = [];
var desktopRecentRevision = 0;
var desktopLegacyChecked = false;
var desktopCleanupPending = false;

function browserRecentPaths() {
  try {
    var raw = localStorage.getItem(RECENT_PROJECTS_KEY);
    if (raw === null) return [];
    var parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      var paths = [];
      for (var item of parsed) {
        if (typeof item !== "string" || !item.trim() || item.length > 8192) continue;
        var path = item.trim();
        if (!paths.includes(path)) paths.push(path);
        if (paths.length === RECENT_PROJECTS_LIMIT) break;
      }
      return paths;
    }
  } catch (_) {
    return null;
  }
  return null;
}

function showRecentProjectsFailure(key) {
  document.querySelectorAll("[data-recent-projects]").forEach(function(wrap) {
    var status = wrap.querySelector("[data-recent-project-status]");
    if (status) {
      status.textContent = uiLabel(key);
      status.hidden = false;
      wrap.hidden = false;
    }
  });
}

async function refreshRecentProjects() {
  if (!desktopHistory) {
    renderRecentProjects();
    return;
  }
  var revision = ++desktopRecentRevision;
  var legacyPaths = desktopLegacyChecked ? [] : browserRecentPaths();
  try {
    var entries = await desktopHistory.recentProjects(legacyPaths?.length ? legacyPaths : null);
    if (!Array.isArray(entries)) throw new Error("Invalid desktop project history");
    if (legacyPaths) desktopLegacyChecked = true;
    if (legacyPaths?.length || desktopCleanupPending) {
      try {
        localStorage.removeItem(RECENT_PROJECTS_KEY);
        desktopCleanupPending = false;
      } catch (_) {
        // Retry cleanup on refresh without sending the paths to native storage again.
        desktopCleanupPending = true;
      }
    }
    if (revision === desktopRecentRevision) {
      desktopRecentProjects = entries;
      renderRecentProjects();
      if (desktopCleanupPending) showRecentProjectsFailure("recent_projects_clear_failed");
    }
  } catch (_) {
    if (revision === desktopRecentRevision) showRecentProjectsFailure("recent_projects_update_failed");
  }
}

async function changeDesktopRecentProjects(change, failureKey) {
  var revision = ++desktopRecentRevision;
  try {
    var entries = await change();
    if (revision !== desktopRecentRevision) {
      // A refresh or another action may have read the old store while this write ran.
      await refreshRecentProjects();
      return;
    }
    if (!Array.isArray(entries)) throw new Error("Invalid desktop project history");
    desktopRecentProjects = entries;
    renderRecentProjects();
  } catch (_) {
    if (revision === desktopRecentRevision) showRecentProjectsFailure(failureKey);
  }
}

async function recordRecentWorkspace(browserPath, desktopPath, title, language) {
  if (desktopHistory) {
    if (typeof desktopPath === "string" && desktopPath) {
      await changeDesktopRecentProjects(function() {
        return desktopHistory.recordRecentProject(desktopPath, title, language);
      }, "recent_projects_update_failed");
    }
    return;
  }
  if (typeof browserPath !== "string" || !browserPath.trim()) return;
  var path = browserPath.trim();
  updateBrowserHistory(path, true);
}

function updateBrowserHistory(path, add) {
  // Never replace an unreadable history with an empty list.
  var current = browserRecentPaths();
  if (current === null) {
    if (!add || document.querySelector("[data-recent-projects]:not([hidden])")) {
      showRecentProjectsFailure("recent_projects_update_failed");
    }
    return;
  }
  var paths = current.filter(function(item) { return item !== path; });
  if (add) paths.unshift(path);
  try {
    localStorage.setItem(RECENT_PROJECTS_KEY, JSON.stringify(paths.slice(0, RECENT_PROJECTS_LIMIT)));
  } catch (_) {
    showRecentProjectsFailure("recent_projects_update_failed");
    return;
  }
  renderRecentProjects();
}

async function removeRecentProject(path) {
  if (desktopHistory) {
    await changeDesktopRecentProjects(function() {
      return desktopHistory.removeRecentProject(path);
    }, "recent_projects_update_failed");
    return;
  }
  updateBrowserHistory(path, false);
}

async function clearRecentProjects() {
  if (desktopHistory) {
    await changeDesktopRecentProjects(function() {
      return desktopHistory.clearRecentProjects();
    }, "recent_projects_clear_failed");
    return;
  }
  try {
    localStorage.removeItem(RECENT_PROJECTS_KEY);
    renderRecentProjects();
  } catch (_) {
    showRecentProjectsFailure("recent_projects_clear_failed");
  }
}

function renderRecentProjects() {
  var recents = desktopHistory
    ? desktopRecentProjects.slice(0, RECENT_PROJECTS_LIMIT)
    : browserRecentPaths()?.map(function(path) { return {path: path}; });
  if (!recents) return;
  document.querySelectorAll("[data-recent-projects]").forEach(function(wrap) {
    var list = wrap.querySelector("[data-recent-project-list]");
    var status = wrap.querySelector("[data-recent-project-status]");
    var losesFocus = !recents.length && wrap.contains(document.activeElement);
    wrap.hidden = !recents.length;
    if (losesFocus) {
      var openControl = document.getElementById(wrap.id === "open-project-recent" ? "open-proj-choose" : "hero-btn-open-project");
      if (openControl) openControl.focus({preventScroll: true});
    }
    if (!list) return;
    list.replaceChildren();
    if (status) status.hidden = true;
    recents.forEach(function(recent) {
      var path = recent.path;
      var item = document.createElement("li");
      item.className = "recent-project-item";

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "recent-project-btn";
      btn.dataset.recentProjectPath = path;
      btn.title = path;
      btn.disabled = recent.exists === false;

      var isFile = /\.(md|markdown|txt|docx|pdf|html|epub)$/i.test(path);
      var icon = document.createElement("span");
      icon.className = "recent-project-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = isFile ? "📄" : "📁";

      var textWrap = document.createElement("div");
      textWrap.className = "recent-project-text";

      var parts = path.replace(/[\\/]+$/, "").split(/[\\/]/);
      var name = recent.title || parts[parts.length - 1] || path;
      var dir = parts.length > 1 ? parts.slice(0, -1).join("/") : "";

      var nameEl = document.createElement("span");
      nameEl.className = "recent-project-name";
      nameEl.textContent = name;

      var dirEl = document.createElement("span");
      dirEl.className = "recent-project-dir";
      dirEl.textContent = btn.disabled ? uiLabel("project_structure_state_missing") : dir;

      textWrap.append(nameEl, dirEl);
      btn.append(icon, textWrap);

      var del = document.createElement("button");
      del.type = "button";
      del.className = "ctl ctl-compact ctl-icon ctl-remove recent-project-del";
      del.innerHTML = '<span aria-hidden="true">✕</span>';
      del.setAttribute("aria-label", uiLabel("remove_recent_project") + " " + path);
      del.title = uiLabel("remove_recent_project");
      del.addEventListener("click", function(e) {
        e.stopPropagation();
        void removeRecentProject(path);
      });

      item.append(btn, del);
      list.appendChild(item);
    });
  });
}

function openExistingProject(path, browse) {
  void refreshRecentProjects();
  var modal = document.getElementById("modal-project-open");
  var input = document.getElementById("open-proj-path");
  if (!modal || typeof modal.showModal !== "function") return;
  if (typeof path === "string" && input) input.value = path;
  if (!modal.open) modal.showModal();
  if (browse) document.getElementById("open-proj-choose").click();
  else if (typeof path === "string" && input) input.focus();
  else document.getElementById("open-proj-choose").focus();
}

void refreshRecentProjects();
if (desktopHistory) window.addEventListener("focus", refreshRecentProjects);

function projectPathMessage(data) {
  switch (data && data.code) {
    case "restore-backup": return uiLabel("backup_restore_hint");
    case "path-missing": return uiLabel("wizard_path_missing");
    case "path-unreadable": return uiLabel("wizard_path_unreadable");
    case "invalid-project-path": return uiLabel("wizard_path_invalid");
    case "unsupported-manuscript-type": return uiLabel("wizard_path_unsupported_type");
    case "ambiguous-manuscript": return uiLabel("wizard_path_ambiguous_manuscript");
    case "configured-manuscript-missing": return uiLabel("wizard_path_configured_manuscript_missing");
    case "manuscript-missing": return uiLabel("wizard_path_manuscript_missing");
    case "example-folder-exists": return uiLabel("welcome_sample_exists");
    case "example-unavailable": return uiLabel("welcome_sample_error");
    case "project-folder-exists": return uiLabel("wizard_project_folder_exists");
    case "project-folder-unavailable": return uiLabel("wizard_project_folder_unavailable");
    default: return "";
  }
}

async function submitProjectForm(form, action, payload, button, workspaceFragment) {
  if (button && button.disabled) return;
  var feedback = form.querySelector(".project-form-status");
  if (feedback) {
    feedback.hidden = true;
    feedback.textContent = "";
  }
  var result = await runAction(action, payload, button, undefined, undefined, workspaceFragment);
  if (result && result.code === "unknown-manuscript-edition") rememberManuscriptEdition(payload.path, null);
  if (result && result.ok) {
    var projectFolder = result.workspace_root || result.path;
    if (payload.edition && projectFolder) rememberManuscriptEdition(projectFolder, payload.edition);
    var openedPath = payload.edition ? projectFolder : result.manuscript || projectFolder || payload.path;
    await recordRecentWorkspace(
      openedPath, projectFolder || openedPath,
      result.title || payload.title || null, result.language || payload.language || null
    );
    var modal = form.closest("dialog");
    if (modal && typeof modal.close === "function") modal.close();
  } else if (feedback) {
    feedback.className = "ctl-status project-form-status err";
    feedback.textContent = projectPathMessage(result) || uiFormat("wizard_action_failed", {
      reason: (result && result.message) || uiLabel("wizard_unknown_error")
    });
    feedback.hidden = false;
    feedback.scrollIntoView({block: "nearest"});
  }
}

// Form: Import existing manuscript
var formImport = document.getElementById("form-project-import");
if (formImport) {
  formImport.addEventListener("submit", async function (e) {
    e.preventDefault();
    var titleEl = document.getElementById("import-proj-title");
    var title = titleEl ? titleEl.value.trim() : "";
    if (!title) return;

    var langEl = document.getElementById("import-proj-lang");
    var lang = langEl ? langEl.value : "";
    if (!lang) return;
    var pathEl = document.getElementById("import-proj-path");
    var folder = pathEl ? pathEl.value.trim() : "";
    var researchEl = document.getElementById("import-proj-research");
    var initResearch = Boolean(researchEl && researchEl.checked);
    var authorEl = document.getElementById("import-proj-author");
    var author = authorEl ? authorEl.value.trim() : "";

    var submitBtn = document.getElementById("btn-submit-import-project");
    await submitProjectForm(formImport, "project-create", {
      title: title,
      language: lang,
      author_name: author,
      path: folder,
      content: importedFileContent,
      init_research: initResearch
    }, submitBtn);
  });
}

// Form: Start new project from scratch
var formCreate = document.getElementById("form-project-create");
if (formCreate) {
  formCreate.addEventListener("submit", async function (e) {
    e.preventDefault();
    var titleEl = document.getElementById("new-proj-title");
    var title = titleEl ? titleEl.value.trim() : "";
    if (!title) return;
    var langEl = document.getElementById("new-proj-lang");
    var lang = langEl ? langEl.value : "";
    if (!lang) return;
    var pathEl = document.getElementById("new-proj-path");
    var folder = pathEl ? pathEl.value.trim() : "";
    var templateEl = document.querySelector('input[name="proj_template"]:checked');
    var template = templateEl ? templateEl.value : "minimal";
    var researchEl = document.getElementById("new-proj-research");
    var initResearch = Boolean(researchEl && researchEl.checked);
    var authorEl = document.getElementById("new-proj-author");
    var author = authorEl ? authorEl.value.trim() : "";

    var submitBtn = document.getElementById("btn-submit-create-project");
    await submitProjectForm(formCreate, "project-create", {
      title: title,
      language: lang,
      author_name: author,
      path: folder,
      template: template,
      init_research: initResearch
    }, submitBtn);
  });
}

// Browse local paths without changing the project until the form is submitted.
var openChooser = document.getElementById("open-project-chooser");
if (openChooser) {
  var chooseButton = document.getElementById("open-proj-choose");
  var chooseClose = document.getElementById("open-project-chooser-close");
  var chooseHome = document.getElementById("open-project-chooser-home");
  var chooseParent = document.getElementById("open-project-chooser-parent");
  var chooseFolder = document.getElementById("open-project-chooser-select-folder");
  var choosePath = document.getElementById("open-project-chooser-path");
  var chooseList = document.getElementById("open-project-chooser-list");
  var chooseStatus = document.getElementById("open-project-chooser-status");
  var chooseProject = document.getElementById("open-project-chooser-project");
  var openPathInput = document.getElementById("open-proj-path");
  var currentChoosePath = "";
  var parentChoosePath = null;
  var chooseRequest = 0;

  function closeOpenChooser(focusTarget) {
    chooseRequest++;
    openChooser.hidden = true;
    chooseButton.setAttribute("aria-expanded", "false");
    if (focusTarget) focusTarget.focus();
  }

  function chooseMessage(message, error) {
    chooseStatus.textContent = message;
    chooseStatus.setAttribute("role", error ? "alert" : "status");
    chooseStatus.classList.toggle("err", Boolean(error));
  }

  function selectOpenPath(path) {
    openPathInput.value = path;
    var formStatus = document.getElementById("open-project-status");
    if (formStatus) {
      formStatus.textContent = "";
      formStatus.hidden = true;
    }
    closeOpenChooser(openPathInput);
  }

  async function loadOpenChooser(path, focusEntry) {
    var request = ++chooseRequest;
    chooseParent.disabled = true;
    chooseList.setAttribute("aria-busy", "true");
    chooseFolder.disabled = true;
    chooseMessage(uiLabel("wizard_choose_loading"), false);
    var url = API + "/project-paths" + (path ? "?path=" + encodeURIComponent(path) : "");
    try {
      var response = await window.LixityComponents.request(url);
      var data = await response.json();
      if (request !== chooseRequest || openChooser.hidden) return;
      if (!response.ok || !data.ok || typeof data.path !== "string" || !Array.isArray(data.entries)) {
        chooseMessage(projectPathMessage(data) || uiLabel("wizard_choose_unavailable"), true);
        return;
      }
      currentChoosePath = data.path;
      parentChoosePath = typeof data.parent === "string" ? data.parent : null;
      choosePath.textContent = currentChoosePath;
      chooseList.replaceChildren();
      if (chooseProject) {
        var probe = data.project && typeof data.project === "object" ? data.project : null;
        if (probe && probe.detected === true) {
          var details = [];
          details.push(typeof probe.title === "string" && probe.title ? probe.title : uiLabel("chooser_project_badge"));
          if (typeof probe.language === "string" && probe.language) details.push(probe.language.toUpperCase());
          if (typeof probe.manuscript === "string" && probe.manuscript) details.push(probe.manuscript);
          chooseProject.textContent = uiFormat("chooser_project_found", {details: details.join(" · ")});
          chooseProject.classList.add("detected");
        } else {
          chooseProject.textContent = chooseProject.dataset.empty || "";
          chooseProject.classList.remove("detected");
        }
      }
      chooseParent.disabled = !parentChoosePath;
      chooseFolder.disabled = false;
      data.entries.forEach(function(entry) {
        if (!entry || typeof entry.name !== "string" || typeof entry.path !== "string" ||
            !["directory", "manuscript"].includes(entry.kind)) return;
        var item = document.createElement("li");
        var button = document.createElement("button");
        button.type = "button";
        button.className = "ctl project-chooser-entry";
        button.dataset.openPathKind = entry.kind;
        button.dataset.openPath = entry.path;
        button.setAttribute("aria-label", uiFormat(
          entry.kind === "directory" ? "wizard_choose_directory_entry" : "wizard_choose_manuscript_entry",
          { name: entry.name }
        ));
        var icon = document.createElement("span");
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = entry.kind === "directory" ? "📁" : "📄";
        var name = document.createElement("span");
        name.textContent = entry.name;
        button.append(icon, name);
        if (entry.kind === "directory" && entry.project === true) {
          // The badge sits beside the entry button: inside it, it would change
          // the button's text and break exact-text filters (tests, tooling).
          var badge = document.createElement("span");
          badge.className = "project-chooser-badge";
          badge.textContent = uiLabel("chooser_project_badge");
          item.appendChild(badge);
        }
        item.appendChild(button);
        chooseList.appendChild(item);
      });
      chooseMessage(chooseList.children.length === 0 ? uiLabel("wizard_choose_empty") :
        (data.truncated ? uiLabel("wizard_choose_truncated") : ""), false);
      if (focusEntry) (chooseList.querySelector("button") || chooseFolder).focus();
    } catch (error) {
      LixityLog.error("loadOpenChooser error:", error);
      if (request === chooseRequest && !openChooser.hidden) {
        chooseMessage(uiLabel("wizard_choose_unavailable"), true);
      }
    } finally {
      if (request === chooseRequest) {
        chooseList.removeAttribute("aria-busy");
        chooseParent.disabled = !parentChoosePath;
        chooseFolder.disabled = !currentChoosePath;
      }
    }
  }

  chooseButton.addEventListener("click", async function() {
    if (window.lixityDesktop && typeof window.lixityDesktop.pickProjectDirectory === "function") {
      try {
        var picked = await window.lixityDesktop.pickProjectDirectory();
        if (picked && typeof picked.path === "string" && picked.path.trim()) {
          selectOpenPath(picked.path.trim());
        }
        return;
      } catch (error) {
        LixityLog.error("desktop pickProjectDirectory error:", error);
      }
    }
    if (!openChooser.hidden) {
      closeOpenChooser(chooseButton);
      return;
    }
    var path = openPathInput.value.trim() || currentChoosePath || null;
    currentChoosePath = "";
    parentChoosePath = null;
    choosePath.textContent = "";
    chooseList.replaceChildren();
    if (chooseProject) {
      chooseProject.textContent = "";
      chooseProject.classList.remove("detected");
    }
    openChooser.hidden = false;
    chooseButton.setAttribute("aria-expanded", "true");
    loadOpenChooser(path, false);
  });
  chooseClose.addEventListener("click", function() { closeOpenChooser(chooseButton); });
  chooseHome.addEventListener("click", function() { loadOpenChooser(null, true); });
  chooseParent.addEventListener("click", function() {
    if (parentChoosePath) loadOpenChooser(parentChoosePath, true);
  });
  chooseFolder.addEventListener("click", function() {
    if (currentChoosePath) selectOpenPath(currentChoosePath);
  });
  chooseList.addEventListener("click", function(event) {
    var button = event.target.closest("[data-open-path-kind]");
    if (!button || !chooseList.contains(button)) return;
    if (button.dataset.openPathKind === "directory") loadOpenChooser(button.dataset.openPath, true);
    else selectOpenPath(button.dataset.openPath);
  });
  document.getElementById("modal-project-open").addEventListener("close", function() {
    closeOpenChooser(null);
  });
}

// A failed removal must still invalidate a stale edition for the next open.
var pendingProjectPreferences = new Map();

function saveProjectPreference(key, value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
    pendingProjectPreferences.delete(key);
  } catch (_) {
    pendingProjectPreferences.set(key, value);
  }
}

function projectPreference(key) {
  if (pendingProjectPreferences.has(key)) return pendingProjectPreferences.get(key);
  try {
    return localStorage.getItem(key);
  } catch (_) {
    return null;
  }
}

function readProjectJson(key) {
  try { return JSON.parse(projectPreference(key)); }
  catch (_) { return null; }
}

function rememberManuscriptEdition(root, id) {
  saveProjectPreference("lixity.manuscript-edition:" + root, id);
}

function projectOpenPayload(path) {
  var id = projectPreference("lixity.manuscript-edition:" + path);
  return id ? {path: path, edition: id} : {path: path};
}

// Form: Open existing path
var formOpen = document.getElementById("form-project-open");
document.querySelectorAll(".project-form-status").forEach(function(status) {
  var form = status.closest("form");
  if (form) form.addEventListener("input", function() {
    status.textContent = "";
    status.hidden = true;
  });
});
if (formOpen) {
  formOpen.addEventListener("submit", async function (e) {
    e.preventDefault();
    var pathEl = document.getElementById("open-proj-path");
    var path = pathEl ? pathEl.value.trim() : "";
    if (!path) return;

    var submitBtn = document.getElementById("btn-submit-open-project");
    var selection = projectOpenPayload(path);
    if (pathEl.dataset.restoredRoot === path && pathEl.dataset.restoredEdition) {
      selection.edition = pathEl.dataset.restoredEdition;
    }
    await submitProjectForm(formOpen, "project-open", selection, submitBtn);
  });
}

// Workspace Navigation (3 Main Views)
var workspaceScrollPositions = Object.create(null);
var workspaceNavigationRevision = 0;
document.addEventListener("lixity:workbench-change", function() { ++workspaceNavigationRevision; });
function switchActiveView(viewName, restorePosition, preserveHash) {
  if (!viewName) return;
  if (window.LixitySite.readOnly && (viewName === "project" || (viewName === "research" && !researchContextToken()))) return;
  var tabs = document.querySelectorAll(".view-nav-tab");
  var panes = document.querySelectorAll(".view-pane");
  if (!panes.length || !Array.from(panes).some(function(pane) { return pane.dataset.viewPane === viewName; })) return;
  var previous = document.querySelector(".view-pane.active");
  if (!preserveHash && (restorePosition || (previous && previous.dataset.viewPane !== viewName))) {
    // Explicit workspace intent supersedes fragment events already queued by
    // an earlier passage jump, without adding a browser-history entry.
    try { history.replaceState(null, "", location.pathname + location.search + "#view-" + viewName); }
    catch (_) { /* The workspace remains usable without URL persistence. */ }
  }
  if (window.LixityWorkbench) window.LixityWorkbench.dispatch({type: "view", value: viewName});
  if (previous && previous.dataset.viewPane !== viewName) {
    workspaceScrollPositions[previous.dataset.viewPane] = window.scrollY;
  }
  tabs.forEach(function(tab) {
    var isActive = tab.dataset.view === viewName;
    tab.classList.toggle("active", isActive);
    tab.setAttribute("aria-selected", isActive ? "true" : "false");
  });
  panes.forEach(function(pane) {
    var isPaneActive = pane.dataset.viewPane === viewName;
    pane.classList.toggle("active", isPaneActive);
  });
  saveProjectPreference("lixity_active_view", viewName);
  if (viewName === "analysis") {
    window.dispatchEvent(new Event("resize"));
  }
  document.dispatchEvent(new Event("lixity:viewchange"));
  // Explicit workspace navigation resumes its own reading position. Hash and
  // evidence jumps keep control of their more specific destination.
  if (restorePosition && previous && previous.dataset.viewPane !== viewName) {
    window.scrollTo({top: workspaceScrollPositions[viewName] || 0, behavior: "instant"});
  }
  if (previous && previous.dataset.viewPane !== viewName && window.LixityMotion) {
    window.LixityMotion.view(document.querySelector('.view-pane.active'));
  }
}

function checkUrlHashView(event) {
  if (event && event.newURL !== window.location.href) return;
  var hash = window.location.hash;
  if (!hash) return;
  if (hash.startsWith("#view-")) {
    var v = hash.replace("#view-", "");
    if (["research", "analysis", "project"].includes(v)) {
      switchActiveView(v, false, true);
      return;
    }
  }
  var id;
  try { id = decodeURIComponent(hash.slice(1)); } catch (_) { return; }
  var target = document.getElementById(id);
  if (!target) return;
  revealStyleTarget(target);
  if (target.classList.contains("ptext")) {
    var chip = document.querySelector('.chip[data-target="' + target.id + '"]');
    if (chip) toggleParagraph(chip, true, true);
  }
  var parentPane = target.closest(".view-pane");
  if (parentPane && parentPane.dataset.viewPane) {
    switchActiveView(parentPane.dataset.viewPane, false, true);
    var revision = workspaceNavigationRevision;
    requestAnimationFrame(function () {
      if (window.location.hash === hash && workspaceNavigationRevision === revision) scrollAndFlash(target);
    });
  }
}

document.addEventListener("click", function(event) {
  var viewTab = event.target.closest(".view-nav-tab[data-view]");
  if (viewTab) {
    switchActiveView(viewTab.dataset.view, true);
    return;
  }
  var switchBtn = event.target.closest("[data-switch-view]");
  if (switchBtn) {
    var hadFocus = switchBtn.contains(document.activeElement);
    switchActiveView(switchBtn.dataset.switchView);
    // A control inside the previous view can disappear during navigation.
    // Preserve any destination focus established by a view-change handler.
    var hidden = !switchBtn.isConnected || !switchBtn.getClientRects().length ||
      getComputedStyle(switchBtn).visibility === "hidden";
    var focused = document.activeElement;
    if (hadFocus && hidden && (!focused || focused === document.body || focused === switchBtn ||
        !focused.isConnected || !focused.getClientRects().length)) {
      var activeTab = document.querySelector('.view-nav-tab.active[aria-selected="true"]');
      if (activeTab && activeTab.getClientRects().length) activeTab.focus({preventScroll: true});
    }
    return;
  }
});

window.addEventListener("hashchange", checkUrlHashView);

if (window.location.hash) {
  checkUrlHashView();
} else if (!document.body.hasAttribute("data-demo-entry")) {
  switchActiveView(projectPreference("lixity_active_view"));
}
function researchErrorMessage(result, fallback) {
  var text = (result && result.message) || fallback;
  if (text === "Research project not initialized") return uiLabel("research_not_initialized");
  return text;
}
window.LixityWorkspaceReader = {
  label: uiLabel, read: researchApiGet, switchView: switchActiveView,
  errorText: researchErrorMessage,
  contextToken: researchContextToken, enhanceDossier: enhanceResearchDossierClaims,
  renderDossier: function(detail) { return researchDossierDetailHtml(detail, true); }
};
(function () {
  var navigation = document.querySelector(".view-navigation");
  if (!navigation) return;
  var desktop = window.matchMedia("(min-width: 1100px)");
  function orientation() { navigation.setAttribute("aria-orientation", desktop.matches ? "vertical" : "horizontal"); }
  orientation();
  desktop.addEventListener("change", orientation);
  initKeyboardTabs(navigation, window.LixitySite.readOnly ? "[data-view]:not([data-requires-write]):not([data-requires-live])" : "[data-view]", false);
})();
initKeyboardTabs(document.getElementById("research-tabs"), window.LixitySite.readOnly ? "[data-rtab]:not([data-requires-live])" : "[data-rtab]", true);
document.querySelectorAll(".modal-tabs").forEach(function(container) {
  initKeyboardTabs(container, window.LixitySite.readOnly ? '[role="tab"]:not([data-requires-write])' : '[role="tab"]', false);
});

window.LixityManuscriptLinks = {
  label: uiLabel, countFormat: uiCountFormat, read: researchApiGet, post: researchApiPost,
  contextToken: researchContextToken,
  errorText: researchErrorMessage,
  text: function(panel) { return paragraphContent[panel.id] && paragraphContent[panel.id][0]; },
  findParagraph: function(anchor) {
    if (!anchor || !Number.isSafeInteger(anchor.start_line) || anchor.start_line < 1 ||
        !Number.isSafeInteger(anchor.end_line) || anchor.end_line < anchor.start_line ||
        typeof anchor.paragraph_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(anchor.paragraph_sha256)) return null;
    var matches = document.querySelectorAll('#chapters .ptext[data-start="' + anchor.start_line +
      '"][data-end="' + anchor.end_line + '"][data-paragraph-sha256="' + anchor.paragraph_sha256 + '"]');
    return matches.length === 1 ? matches[0] : null;
  },
  navigate: function(panel) {
    switchActiveView("analysis");
    setPassageScrollMargin(panel);
    var action = document.createElement("button");
    action.dataset.reviewPassage = "";
    action.dataset.line = panel.dataset.start;
    action.dataset.target = panel.id;
    activate(action);
  },
  marks: function(panel, spans) {
    var previous = manuscriptParagraphMarks[panel.id] || [];
    var unchanged = previous.length === spans.length && previous.every(function(span, index) {
      return span.start === spans[index].start && span.end === spans[index].end;
    });
    manuscriptParagraphMarks[panel.id] = spans;
    if (unchanged) return;
    var paragraph = panel.querySelector(".ptext-inner > p");
    if (paragraph) renderParagraphText(paragraph, paragraph.dataset.searchQuery || "");
  }
};


// Analysis uses the same active-section presentation as accepted dossier renders.
(function initAnalysisSections() {
  if (!window.LixitySectionNavigation) return;
  var host = document.getElementById("view-pane-analysis") || document.body;
  var topNav = document.getElementById("analysis-sections");
  if (topNav) window.LixitySectionNavigation.mount(topNav, {host: host, horizontal: true});
  var outlineNav = document.getElementById("analysis-outline-nav");
  if (outlineNav) window.LixitySectionNavigation.mount(outlineNav, {host: host, horizontal: false});
})();

// Navigation width belongs to the reader, never to a context panel.
(function () {
  var toggle = document.getElementById("workspace-navigation-toggle");
  var content = document.getElementById("workspace-navigation-content");
  if (!toggle || !content) return;
  var destinations = content.parentElement.querySelector(".view-navigation");
  var desktop = window.matchMedia("(min-width: 1100px)");
  var projectHeader = content.querySelector(".project-header");
  var metadata = projectHeader && projectHeader.querySelector(".project-meta");
  var actions = content.querySelector("#project-actions > .workspace-bar");
  function placeMetadata() {
    if (!metadata || !actions || document.body.dataset.readOnly === "true") return;
    if (desktop.matches) projectHeader.appendChild(metadata);
    else actions.prepend(metadata);
  }
  desktop.addEventListener("change", placeMetadata);
  placeMetadata();
  var manualCollapsed = false;
  var toggleFocused = false;
  document.addEventListener("focusin", function(event) { toggleFocused = event.target === toggle; });
  document.body.classList.add("has-workspace-navigation");
  toggle.setAttribute("aria-controls", content.id);
  function update() {
    var collapsed = desktop.matches && manualCollapsed;
    var changed = document.body.classList.contains("navigation-collapsed") !== collapsed;
    if (collapsed && content.contains(document.activeElement)) toggle.focus({preventScroll: true});
    content.hidden = collapsed;
    document.body.classList.toggle("navigation-collapsed", collapsed);
    toggle.setAttribute("aria-expanded", String(!collapsed));
    var text = uiLabel(collapsed ? "navigation_expand" : "navigation_collapse");
    toggle.setAttribute("aria-label", text); toggle.title = text;
    // A CSS breakpoint may blur the disappearing control before matchMedia's
    // change callback runs. Retain its last explicit focus until another target.
    if (!desktop.matches && toggleFocused) {
      var selected = destinations && destinations.querySelector('[data-view][aria-selected="true"]');
      if (selected) selected.focus({preventScroll: true});
    }
    if (changed) window.dispatchEvent(new Event("resize"));
  }
  toggle.addEventListener("click", function() {
    var reader = window.LixityReader;
    var anchor = reader && reader.captureForRestore();
    manualCollapsed = !manualCollapsed;
    update();
    if (anchor) reader.restore(anchor);
  });
  desktop.addEventListener("change", update);
  update();
})();

// One native operational view; project content stays in its own scoped routes.
(function() {
  var open = document.getElementById("runtime-open"), modal = document.getElementById("modal-runtime");
  if (!open || !modal || !API) return;
  var content = document.getElementById("runtime-content"), status = document.getElementById("runtime-status"), revision = 0;
  function section(key) {
    var group = document.createElement("section"), title = document.createElement("h4");
    group.className = "runtime-section"; title.textContent = uiLabel(key);
    group.appendChild(title); content.appendChild(group); return group;
  }
  async function refresh() {
    var serial = ++revision; status.dataset.state = "loading"; status.textContent = "…";
    try {
      var response = await window.LixityComponents.request(API + "/runtime"), data = await response.json();
      if (!response.ok || !data.ok) throw new Error(data.message || uiLabel("runtime_unavailable"));
      if (serial !== revision || !modal.open) return;
      content.replaceChildren(); status.dataset.state = "ready"; status.textContent = uiLabel("runtime_status_updated");
      var workers = section("runtime_workers"), targets = document.createElement("dl");
      targets.className = "runtime-targets";
      var serviceScope = document.createElement("p");
      serviceScope.className = "ctl-note"; serviceScope.id = "runtime-services-scope";
      serviceScope.textContent = uiLabel("runtime_services_scope"); workers.appendChild(serviceScope);
      data.audio.targets.forEach(function(target) {
        var row = document.createElement("div"), title = document.createElement("dt"), value = document.createElement("dd");
        var statePill = document.createElement("span");
        row.className = "runtime-target";
        title.textContent = (target.service_name ? target.service_name + " · " : "") + uiLabel("speech_target_" + target.target);
        statePill.className = "runtime-state-pill"; statePill.dataset.state = String(target.state || "");
        statePill.textContent = uiLabel("runtime_" + target.state);
        value.appendChild(statePill);
        var model = document.createElement("div");
        model.textContent = uiLabel("runtime_model") + ": " +
          (typeof target.model === "string" && target.model.trim() ? target.model : uiLabel("runtime_model_unknown"));
        value.appendChild(model); row.append(title, value); targets.appendChild(row);
      }); workers.appendChild(targets);
      var queue = section("runtime_jobs");
      var jobs = document.createElement("ul");
      jobs.className = "runtime-list";
      data.audio.jobs.forEach(function(job) {
        var item = document.createElement("li");
        var jobState = document.createElement("span"), location = document.createElement("span");
        jobState.textContent = (job.state === "pending" ? uiFormat("runtime_queued", {position: job.queue_position}) :
          uiLabel("speech_state_" + ({ready:"completed", error:"failed", stale:"failed"}[job.state] || job.state))) + " · ";
        location.className = "runtime-job-location";
        location.textContent = uiLabel("runtime_job_location_unknown");
        item.append(jobState, location);
        if (typeof job.diagnostic_id === "string" && /^[0-9a-f]{16}$/.test(job.diagnostic_id)) {
          var diagnostic = document.createElement("code");
          diagnostic.className = "runtime-job-diagnostic";
          diagnostic.textContent = uiLabel("runtime_diagnostic_id") + ": " + job.diagnostic_id;
          item.appendChild(diagnostic);
        }
        jobs.appendChild(item);
      });
      if (!jobs.children.length) {var empty = document.createElement("li"); empty.className = "runtime-empty"; empty.textContent = uiLabel("runtime_empty"); jobs.appendChild(empty);}
      queue.appendChild(jobs);
      var diagnosticsHint = document.createElement("p");
      diagnosticsHint.className = "ctl-note";
      diagnosticsHint.textContent = uiLabel("runtime_audio_diagnostics_hint");
      queue.appendChild(diagnosticsHint);
      var workspaces = section("runtime_workspaces");
      var projects = document.createElement("ul");
      projects.className = "runtime-list";
      data.workspaces.forEach(function(project) {
        if (!/^\/w\/[a-f0-9]{32}\/$/.test(project.url)) return;
        var item = document.createElement("li"), link = document.createElement("a");
        link.href = project.url; link.textContent = project.title;
        if (location.pathname === project.url) link.setAttribute("aria-current", "page");
        var controls = document.createElement("div"); controls.className = "row runtime-workspace-row"; controls.appendChild(link); item.appendChild(controls);
        if (project.closable) {
          var close = document.createElement("button"); close.type = "button"; close.className = "ctl";
          close.textContent = uiLabel("modal_close"); close.setAttribute("aria-label", close.textContent + " · " + project.title);
          close.addEventListener("click", async function() {
            close.disabled = true;
            try {
              var result = await window.LixityComponents.request(API + "/workspace-close", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({id:project.id})});
              var value = await result.json(); if (!result.ok || !value.ok) throw new Error(value.message);
              if (location.pathname === project.url) location.assign("/"); else refresh();
            } catch (error) {status.dataset.state = "error"; status.textContent = error.message; close.disabled = false;}
          }); controls.appendChild(close);
        }
        projects.appendChild(item);
      });
      if (!projects.children.length) {var emptyProjects = document.createElement("li"); emptyProjects.className = "runtime-empty"; emptyProjects.textContent = uiLabel("runtime_empty"); projects.appendChild(emptyProjects);}
      workspaces.appendChild(projects);
    } catch (error) {
      if (serial === revision && modal.open) { content.replaceChildren(); status.dataset.state = "error"; status.textContent = error.message; }
    }
  }
  open.addEventListener("click", function() {modal.showModal(); refresh();});
  document.getElementById("runtime-refresh").addEventListener("click", refresh);
  modal.addEventListener("close", function() {revision++;});
})();
