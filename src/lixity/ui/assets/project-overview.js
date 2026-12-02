// Project inspection is explicit and read-only; settled responses are never cached.
(function () {
  "use strict";
  var overview = document.getElementById("project-overview");
  if (!overview || window.LixitySite.readOnly) return;
  var pane = document.getElementById("view-pane-project");
  var body = document.getElementById("project-overview-body");
  var status = document.getElementById("project-overview-status");
  var refresh = document.getElementById("project-overview-refresh");
  var keys = JSON.parse(document.getElementById("project-overview-label-keys").textContent);
  var revision = 0, pending = null;

  function text(key) { return uiLabel(key); }
  function node(tag, className, value) {
    var element = document.createElement(tag);
    if (className) element.className = className;
    if (value !== undefined) element.textContent = value;
    return element;
  }
  function mapped(mapping, value, fallback) {
    return Object.prototype.hasOwnProperty.call(mapping, value) ? mapping[value] : fallback;
  }
  function active() { return pane.classList.contains("active"); }
  function sameContext(form, token) {
    return active() && form.isConnected && document.getElementById("settings-form") === form &&
      form.dataset.projectToken === token;
  }
  function message(key, state) {
    window.LixityComponents.setStatus(status, key ? text(key) : "", state);
    status.hidden = !key;
  }
  function clear() { body.replaceChildren(); body.hidden = true; }
  function idle() {
    overview.removeAttribute("aria-busy");
    refresh.disabled = false;
  }
  function invalidate() {
    revision++;
    if (pending) pending.abort();
    pending = null;
    clear(); idle(); message("project_structure_not_checked");
  }
  function validPath(value) { return value === null || typeof value === "string"; }
  function valid(data) {
    if (!data || data.ok !== true || data.schema_version !== "lixity-project-structure/1" ||
        typeof data.root !== "string" || typeof data.has_errors !== "boolean" || typeof data.truncated !== "boolean" ||
        !Array.isArray(data.roles) || !Array.isArray(data.artifacts) || !Array.isArray(data.issues)) return false;
    var roles = new Set();
    if (!data.roles.every(function (role) {
      if (!role || !Object.prototype.hasOwnProperty.call(keys.roles, role.role) || roles.has(role.role) ||
          typeof role.state !== "string" || !validPath(role.path)) return false;
      roles.add(role.role); return true;
    }) || roles.size !== Object.keys(keys.roles).length) return false;
    return data.artifacts.every(function (artifact) {
      return artifact && typeof artifact.name === "string" && typeof artifact.path === "string" &&
        typeof artifact.downloadable === "boolean" && artifact.provenance === "unknown" &&
        (artifact.size_bytes === null || Number.isSafeInteger(artifact.size_bytes) && artifact.size_bytes >= 0);
    }) && data.issues.every(function (issue) {
      return issue && typeof issue.code === "string" && ["error", "warning", "info"].includes(issue.severity) && validPath(issue.path);
    });
  }
  function roleRow(role) {
    var row = node("li", "project-overview-row");
    var heading = node("div", "project-overview-row-heading");
    heading.append(node("strong", "", text(keys.roles[role.role])),
      node("span", "project-overview-state", text(mapped(keys.states, role.state, "project_structure_state_unknown"))));
    row.append(heading);
    if (role.path !== null) row.append(node("code", "", role.path));
    return row;
  }
  function roleAction(role) {
    var row = node("div", "project-overview-action");
    row.dataset.projectRole = role.role;
    var button = node("button", "ctl", text("project_structure_open_" + role.role));
    button.type = "button";
    if (role.state === "available") {
      if (role.role === "research" && overview.dataset.researchNavigation !== "true") {
        button.disabled = true;
        row.append(node("p", "ctl-note", text("project_structure_research_context")));
      } else {
        button.dataset.switchView = role.role === "manuscript" ? "analysis" : "research";
        if (role.role === "research") button.dataset.projectResearch = "true";
      }
    } else {
      button.disabled = true;
      row.append(node("p", "ctl-note", text(mapped(keys.states, role.state, "project_structure_state_unknown"))));
    }
    row.prepend(button);
    return row;
  }
  function outputRow(artifact, token) {
    var row = node("li", "project-overview-row"), heading = node("div", "project-overview-row-heading");
    heading.append(node("strong", "", artifact.name));
    if (artifact.size_bytes !== null) heading.append(node("span", "project-overview-state", outputSize(artifact.size_bytes)));
    row.append(heading, node("code", "", artifact.path));
    var name = artifact.name;
    if (artifact.downloadable && name && name !== "." && name !== ".." && !/[\\/\u0000-\u001f\u007f]/.test(name) && artifact.path === "exports/" + name) {
      var link = node("a", "ctl", text("project_structure_open_output"));
      link.href = API.replace(/\/api$/, "") + "/artifact/" + encodeURIComponent(name) + "?project_token=" + encodeURIComponent(token);
      link.target = "_blank"; link.rel = "noopener";
      row.append(link);
    }
    return row;
  }
  function outputSize(bytes) {
    var units = ["B", "KiB", "MiB", "GiB", "TiB"], unit = 0, size = bytes;
    while (size >= 1024 && unit < units.length - 1) { size /= 1024; unit++; }
    return new Intl.NumberFormat(document.documentElement.lang || "en", {
      maximumFractionDigits: unit ? 1 : 0
    }).format(size) + " " + units[unit];
  }
  function outputGroup(name) {
    var lower = name.toLowerCase();
    if (/\.pdf$/.test(lower)) return "pdf";
    if (/\.(?:tar|tgz|tar\.gz|tar\.xz|tar\.bz2|zip|7z|gz|bz2|xz)$/.test(lower)) return "archive";
    if (/\.html?$/.test(lower)) return "web";
    if (/\.(?:json|csv|tsv|xml)$/.test(lower)) return "data";
    return "other";
  }
  function outputBrowser(artifacts, token) {
    var browser = node("details", "project-overview-browser");
    browser.append(node("summary", "", text("project_structure_output_files") + " (" + artifacts.length + ")"));
    browser.append(node("p", "ctl-note", text("project_structure_provenance_unknown")));
    var label = node("label", "project-overview-search", text("project_structure_output_search"));
    var search = node("input", "");
    search.type = "search"; search.autocomplete = "off";
    label.append(search); browser.append(label);
    var groups = Object.create(null);
    ["pdf", "archive", "web", "data", "other"].forEach(function (key) { groups[key] = []; });
    artifacts.forEach(function (artifact) { groups[outputGroup(artifact.name)].push(artifact); });
    var sections = [];
    Object.keys(groups).forEach(function (key) {
      if (!groups[key].length) return;
      var section = node("details", "project-overview-output-group");
      var summary = node("summary", "", text("project_structure_output_" + key) + " (" + groups[key].length + ")");
      var list = node("ul", "project-overview-list project-overview-artifacts");
      var rows = groups[key].sort(function (a, b) {
        return a.name.localeCompare(b.name, document.documentElement.lang || "en", {numeric: true, sensitivity: "base"});
      }).map(function (artifact) {
        var row = outputRow(artifact, token); list.append(row);
        return {element: row, name: artifact.name.toLocaleLowerCase()};
      });
      section.append(summary, list); browser.append(section);
      sections.push({element: section, rows: rows});
    });
    var empty = node("p", "ctl-note", text("project_structure_output_no_matches"));
    empty.hidden = true; empty.setAttribute("role", "status"); browser.append(empty);
    search.addEventListener("input", function () {
      var query = search.value.trim().toLocaleLowerCase(), count = 0;
      sections.forEach(function (section) {
        var visible = 0;
        section.rows.forEach(function (row) {
          var match = !query || row.name.includes(query);
          row.element.hidden = !match;
          if (match) visible++;
        });
        section.element.hidden = visible === 0;
        if (query && visible) section.element.open = true;
        count += visible;
      });
      empty.hidden = count !== 0;
    });
    return browser;
  }
  function renderComparison(comparison, result) {
    var columns = node("div", "edition-review-columns");
    var changes = result.previous !== null && result.previous !== result.original && window.Diff
      ? window.Diff.diffWordsWithSpace(result.previous, result.original, {maxEditLength: 512, timeout: 40}) : null;
    if (!changes && result.previous !== null && result.previous !== result.original) {
      // Keep the common prefix and suffix when the bounded word diff runs out of time.
      var before = result.previous, after = result.original, first = 0, last = 0;
      var limit = Math.min(before.length, after.length);
      while (first < limit && before[first] === after[first]) first++;
      while (last < limit - first && before[before.length - last - 1] === after[after.length - last - 1]) last++;
      changes = [{value: after.slice(0, first)}, {removed: true, value: before.slice(first, before.length - last)},
        {added: true, value: after.slice(first, after.length - last)}, {value: after.slice(after.length - last)}];
      comparison.append(node("p", "ctl-note", text("edition_review_coarse")));
    }
    [["source", "original"], ["translation", "translation"], ["previous", "previous"]].forEach(function ([label, key]) {
      if (result[key] === null) return;
      var details = node("details", "panel-disclosure");
      details.open = key !== "previous" || result.previous !== result.original;
      var prose = node("p", "edition-review-text", result[key]);
      if (changes && key !== "translation") {
        prose.replaceChildren();
        changes.forEach(function (part) {
          if ((key === "previous" && part.added) || (key === "original" && part.removed)) return;
          prose.append(part.added || part.removed ? node(part.added ? "ins" : "del", "", part.value) : part.value);
        });
      }
      details.append(node("summary", "", text("edition_review_" + label)), prose);
      (key === "previous" ? comparison : columns).append(details);
    });
    comparison.prepend(columns);
  }
  function enableReaderReviews() {
    var chapters = document.getElementById("chapters"), form = document.getElementById("settings-form");
    if (!document.body.dataset.editionPosition || !chapters || !form) return;
    var revision = 0;
    async function read(args) {
      var response = await fetch(API + "/edition-review", {method:"POST", headers:{"Content-Type":"application/json"},
        body: JSON.stringify(Object.assign({project_token:form.dataset.projectToken}, args))});
      var data = await response.json();
      if (!response.ok || !data.ok) throw new Error(data.message || response.statusText);
      return data;
    }
    function clearHints() {
      chapters.querySelectorAll(".edition-reader-review").forEach(function (item) { item.remove(); });
    }
    async function refreshHints() {
      var current = ++revision;
      if (!document.getElementById("view-pane-analysis").classList.contains("active")) return;
      try {
        var result = await read({action:"reader"});
        if (current !== revision) return;
        clearHints();
        result.hints.forEach(function (hint) {
          var chapter = document.getElementById("ch-" + hint.chapter);
          if (!chapter) return;
          var matches = chapter.querySelectorAll('.ptext[data-paragraph-sha256="' + hint.digest + '"]');
          var anchor = matches.length === 1 ? matches[0] : chapter.querySelector(".chapter-head");
          if (!anchor) return;
          var details = node("details", "edition-reader-review panel-disclosure");
          var summary = node("summary", "", hint.edition + " · " + text("edition_review_" + hint.state));
          var comparison = node("div", "ctl-group");
          details.append(summary, comparison);
          anchor.after(details);
          details.ontoggle = async function () {
            if (!details.open) return;
            comparison.replaceChildren();
            try {
              var pair = await read({action:"reader_compare", id:hint.id, source:hint.source, target:hint.target});
              if (details.open && details.isConnected) renderComparison(comparison, pair);
            } catch (error) { comparison.textContent = error.message; }
          };
        });
      } catch (error) {
        if (current !== revision) return;
        clearHints();
        var status = node("p", "edition-reader-review ctl-note", error.message);
        status.setAttribute("role", "status"); chapters.prepend(status);
      }
    }
    document.addEventListener("lixity:viewchange", refreshHints);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) refreshHints(); });
    refreshHints();
  }
  function chapterReview(editions, target, token) {
    var panel = node("details", "panel-disclosure project-edition-panel");
    panel.append(node("summary", "", text("edition_review_compare")));
    var layout = node("div", "ctl-group");
    var source = node("select", "ctl"), content = node("div", "ctl-group"), feedback = node("p", "ctl-note");
    source.setAttribute("aria-label", text("edition_review_source"));
    Object.entries(editions).forEach(function ([id, entry]) {
      if (id !== target) source.append(new Option(entry.title + " · " + entry.language, id));
    });
    layout.append(source, feedback, content);
    panel.append(layout);
    feedback.setAttribute("role", "status");
    var generation = 0;
    async function request(action, args, show) {
      var current = ++generation;
      feedback.textContent = "";
      try {
        var res = await fetch(API + "/edition-review", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify(Object.assign({project_token: token, source: source.value, target: target, action: action}, args))
        });
        var result = await res.json();
        if (current !== generation || !panel.isConnected) return;
        if (!res.ok || !result.ok) throw new Error(result.message || res.statusText);
        show(result);
      } catch (error) {
        if (current === generation) feedback.textContent = error.message;
      }
    }
    function load() {
      content.replaceChildren();
      request("list", {}, function (data) {
        var pickers = [], paragraphs = [], ends = [], comparison = node("div", "ctl-group"), reassign = null;
        var fields = node("div", "settings-grid");
        content.append(fields);
        [data.sources, data.targets].forEach(function (choices, i) {
          var label = node("label", "setting-field", text(i ? "edition_review_translation" : "edition_review_source"));
          var select = node("select", "ctl");
          choices.forEach(function (c) { select.append(new Option(c.number + " · " + c.title, c.number)); });
          var passage = node("select", "ctl");
          var passageLabel = node("label", "setting-field", text("edition_review_paragraph"));
          var end = node("select", "ctl"), endLabel = node("label", "setting-field", text("edition_review_end"));
          end.setAttribute("aria-label", label.textContent + " · " + endLabel.textContent);
          endLabel.append(end); ends.push(end);
          function updateEnd() {
            end.replaceChildren();
            endLabel.hidden = !passage.value;
            if (passage.value) Array.from(passage.options).slice(Number(passage.value)).forEach(function (option) {
              end.append(new Option(option.textContent, option.value));
            });
          }
          function updateParagraphs() {
            passage.replaceChildren(new Option(text("edition_review_whole"), ""));
            var chapter = choices.find(function (c) { return c.number === Number(select.value); });
            ((chapter && chapter.paragraphs) || []).forEach(function (excerpt, n) {
              passage.append(new Option("§ " + (n + 1) + " · " + excerpt, n + 1));
            });
            updateEnd();
          }
          function resetPreview() { generation++; comparison.replaceChildren(); }
          select.onchange = function () { resetPreview(); updateParagraphs(); };
          passage.onchange = function () { resetPreview(); updateEnd(); };
          end.onchange = resetPreview;
          passage.setAttribute("aria-label", label.textContent + " · " + passageLabel.textContent);
          updateParagraphs(); paragraphs.push(passage); passageLabel.append(passage);
          label.append(select); var column = node("div", "ctl-group"); column.append(label, passageLabel, endLabel); fields.append(column); pickers.push(select);
        });
        var compare = node("button", "ctl", text("edition_review_compare"));
        compare.type = "button";
        compare.disabled = !data.sources.length || !data.targets.length;
        compare.onclick = function () {
          var pair = {source_chapter: Number(pickers[0].value), target_chapter: Number(pickers[1].value)};
          if (Boolean(paragraphs[0].value) !== Boolean(paragraphs[1].value)) {
            feedback.textContent = text("edition_review_select_both");
            paragraphs[paragraphs[0].value ? 1 : 0].focus();
            return;
          }
          if (paragraphs[0].value) {
            pair.source_paragraph = Number(paragraphs[0].value);
            pair.target_paragraph = Number(paragraphs[1].value);
            pair.source_end = Number(ends[0].value); pair.target_end = Number(ends[1].value);
          }
          if (reassign !== null) pair.reassign = reassign;
          comparison.replaceChildren();
          request("compare", pair, function (result) {
            renderComparison(comparison, result);
            var confirm = node("button", "ctl", text("edition_review_confirm"));
            confirm.type = "button";
            confirm.onclick = function () { request("confirm", Object.assign({token: result.token}, pair), load); };
            comparison.append(confirm);
          });
        };
        content.append(compare);
        data.links.forEach(function (link) {
          function sectionNumber(side) {
            var n = link[side + "_paragraph"] || link[side + "_reviewed_paragraph"];
            var end = link[side + "_end"] || link[side + "_reviewed_end"];
            return n ? " § " + n + (end ? "–" + end : "") : "";
          }
          var button = node("button", "ctl", link.source_title + sectionNumber("source") + " → " + link.target_title + sectionNumber("target") + " · " + text("edition_review_" + link.state));
          button.type = "button";
          button.onclick = function () {
            generation++;
            comparison.replaceChildren();
            if (link.state === "unresolved") {
              reassign = link.id;
              feedback.textContent = text("edition_review_unresolved") + " · " + link.source_title + " → " + link.target_title;
              pickers[0].focus();
              return;
            }
            reassign = null;
            ["source", "target"].forEach(function (side, i) {
              pickers[i].value = link[side]; pickers[i].onchange();
              paragraphs[i].value = link[side + "_paragraph"] || ""; paragraphs[i].onchange();
              if (link[side + "_end"]) ends[i].value = link[side + "_end"];
            });
            compare.click();
          };
          content.append(button);
        });
        content.append(comparison);
      });
    }
    source.onchange = load;
    panel.ontoggle = function () { if (panel.open) load(); };
    return panel;
  }
  function render(data, token) {
    var folder = node("p", "project-overview-root");
    folder.append(node("span", "", text("project_structure_folder")), node("code", "", data.root));
    var columns = node("div", "project-overview-columns"), roles = Object.create(null);
    data.roles.forEach(function (role) { roles[role.role] = role; });
    var workflow = node("section", "project-overview-workflow");
    workflow.append(node("h4", "", text("project_structure_workflow")));
    var actions = node("div", "project-overview-actions");
    ["manuscript", "research"].forEach(function (key) { actions.append(roleAction(roles[key])); });
    workflow.append(actions);
    var editions = data.manuscript_editions || {};
    var panel = node("details", "panel-disclosure project-edition-panel");
    panel.append(node("summary", "", text("project_edition_list")));
    var layout = node("div", "ctl-group");
    var choices = node("div", "row");
    panel.append(layout);
    var separate = node("input");
    separate.type = "checkbox";
    if (Object.keys(editions).length && /^\/w\/[a-f0-9]{32}\/api$/.test(API)) {
      var windowLabel = node("label", "row");
      windowLabel.append(separate, document.createTextNode(text("project_edition_window")));
      layout.append(windowLabel);
    }
    Object.entries(editions).forEach(function ([id, entry]) {
      var button = node("button", "ctl", entry.title + " · " + entry.language);
      button.type = "button";
      var issue = data.issues.find(function (item) {
        return item.path === entry.path && ["manuscript-missing", "manuscript-unsafe", "manuscript-invalid", "manuscript-unreadable"].includes(item.code);
      });
      button.disabled = Boolean(issue) || roles.manuscript.path === entry.path;
      if (issue) button.append(" · " + text(keys.issues[issue.code]) + " · " + entry.path);
      button.addEventListener("click", async function () {
        var selection = {path: data.root, edition: id};
        var nativeWindow = window.lixityDesktop && window.lixityDesktop.openProjectWindow;
        var popup = separate.checked && !nativeWindow ? window.open("about:blank", "_blank") : null;
        if (popup) popup.opener = null;
        var openSeparately = separate.checked && (nativeWindow || popup);
        var opened = await runAction("project-open", selection, button, function () { return !openSeparately; });
        if (!opened.ok) { if (popup) popup.close(); return; }
        rememberManuscriptEdition(data.root, id);
        if (!openSeparately) return;
        if (popup) popup.location.replace(opened.workspace_url);
        else {
          try { await window.lixityDesktop.openProjectWindow(opened.workspace_url, opened.title); }
          catch (_) { location.assign(opened.workspace_url); }
        }
      });
      choices.append(button);
    });
    if (roles.manuscript.configured_path && roles.manuscript.path !== roles.manuscript.configured_path &&
        !Object.values(editions).some(function (entry) { return entry.path === roles.manuscript.configured_path; })) {
      var original = node("button", "ctl", roles.manuscript.configured_path);
      original.type = "button";
      original.addEventListener("click", async function () {
        var opened = await runAction("project-open", {path: data.root}, original);
        if (opened.ok) rememberManuscriptEdition(data.root, null);
      });
      choices.append(original);
    }
    if (choices.childElementCount) layout.append(choices);
    var editor = node("form", "ctl-group");
    var inputs = node("div", "settings-grid");
    editor.append(inputs);
    var fields = {};
    ["path", "title", "language"].forEach(function (key) {
      var label = node("label", "setting-field", text(key === "title" ? "research_read_title" : "project_edition_" + key));
      var input = node(key === "language" ? "select" : "input", "ctl");
      if (key === "language") {
        ["de", "en", "es", "fr", "it", "nl", "pt", "generic"].forEach(function (code) {
          input.append(new Option(code, code));
        });
        input.value = document.documentElement.lang.split("-")[0] || "en";
      }
      input.required = true;
      label.append(input);
      var field = node("div", "form-group");
      field.append(label);
      inputs.append(field);
      if (key === "path" && window.lixityDesktop?.pickImportFile) {
        var browse = node("button", "ctl", text("dropzone_browse"));
        browse.type = "button";
        browse.onclick = async function () {
          try {
            var picked = await window.lixityDesktop.pickImportFile("manuscript");
            if (!picked) return;
            var base = data.root.replace(/\\/g, "/").replace(/\/$/, "") + "/";
            var path = picked.path.replace(/\\/g, "/");
            input.value = path.startsWith(base) ? path.slice(base.length) : path;
            input.focus();
          } catch (error) {
            window.LixityComponents.setStatus(status, error.message, "err");
            status.hidden = false;
          }
        };
        field.append(browse);
      }
      fields[key] = input;
    });
    var add = node("button", "ctl", text("project_edition_add"));
    add.type = "submit";
    editor.append(add);
    editor.addEventListener("submit", function (event) {
      event.preventDefault();
      var entry = {path: fields.path.value.trim(), title: fields.title.value.trim(), language: fields.language.value};
      var updated = Object.assign({}, editions, {[crypto.randomUUID()]: entry});
      runAction("settings", {project_token: token, manuscript_editions: updated}, add);
    });
    layout.append(editor);
    workflow.append(panel);
    var target = Object.keys(editions).find(function (id) { return editions[id].path === roles.manuscript.path; });
    if (target && Object.keys(editions).length > 1) workflow.append(chapterReview(editions, target, token));
    var outputs = node("section", "project-overview-outputs");
    outputs.append(node("h4", "", text("project_structure_outputs")));
    if (data.artifacts.length) outputs.append(outputBrowser(data.artifacts, token));
    else outputs.append(node("p", "ctl-note", text("project_structure_no_outputs")));
    ["sources", "outputs"].forEach(function (group) {
      var section = node("section", "project-overview-group"), list = node("ul", "project-overview-list");
      section.append(node("h4", "", text("project_structure_" + group)));
      (group === "sources" ? ["manuscript", "research"] : ["outputs", "output_archive"]).forEach(function (role) {
        list.append(roleRow(roles[role]));
      });
      section.append(list);
      columns.append(section);
    });
    var submissions = node("ul", "project-overview-list");
    submissions.append(roleRow(roles.submissions));
    var findings = node("section", "project-overview-findings");
    findings.append(node("h4", "", text("project_structure_issues")));
    if (data.issues.length) {
      var issues = node("ul", "project-overview-issues");
      data.issues.forEach(function (issue) {
        var item = node("li", "");
        item.append(node("strong", "", text("project_structure_issue_" + issue.severity)),
          node("span", "", text(mapped(keys.issues, issue.code, "project_structure_issue_unknown"))));
        if (issue.path !== null) item.append(node("code", "", issue.path));
        issues.append(item);
      });
      findings.append(issues);
    } else findings.append(node("p", "ctl-note", text("project_structure_no_issues")));
    if (data.truncated && !data.issues.some(function (issue) { return keys.issues[issue.code] === "project_structure_issue_limited"; })) {
      findings.append(node("p", "ctl-note", text("project_structure_issue_limited")));
    }
    var technical = node("details", "project-overview-technical");
    technical.append(node("summary", "", text("project_structure_technical")), folder, columns, submissions);
    if (!data.issues.length && !data.truncated) technical.append(findings);
    body.replaceChildren(workflow, outputs);
    if (data.issues.length || data.truncated) body.append(findings);
    body.append(technical);
    body.hidden = false;
  }
  async function load() {
    if (!active()) return;
    var form = document.getElementById("settings-form"), token = form && form.dataset.projectToken;
    if (!form || !/^[a-f0-9]{64}$/.test(token || "")) {
      invalidate(); message("project_structure_context_unavailable"); return;
    }
    var request = ++revision;
    if (pending) pending.abort();
    var controller = new AbortController(); pending = controller;
    clear(); overview.setAttribute("aria-busy", "true"); refresh.disabled = true;
    message("project_structure_loading", "loading");
    try {
      var api = (document.body.dataset.api || "/api").replace(/\/$/, "");
      var response = await fetch(api + "/project-structure?project_token=" + encodeURIComponent(token),
        {method: "GET", credentials: "same-origin", cache: "no-store", signal: controller.signal});
      var data = await response.json();
      if (request !== revision || !sameContext(form, token)) return;
      if (!response.ok || !valid(data)) throw new Error("Project inspection unavailable");
      render(data, token); message("");
    } catch (_) {
      if (request === revision && sameContext(form, token)) { clear(); message("project_structure_failed", "err"); }
    } finally {
      if (request === revision) {
        pending = null; idle();
        if (!sameContext(form, token)) { clear(); message("project_structure_not_checked"); }
      }
    }
  }
  enableReaderReviews();
  refresh.addEventListener("click", load);
  document.addEventListener("lixity:viewchange", function () { if (active()) load(); else invalidate(); });
  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-project-research]")) {
      var tab = document.querySelector('#research-tabs [data-rtab="dossiers"]');
      if (tab) tab.click();
    }
  });
})();
