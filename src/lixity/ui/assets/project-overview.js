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
  var revision = 0, pending = null, readerSelection = null;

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
  function editionChanges(before, after, comparison) {
    if (before == null || before === after) return null;
    var changes = window.Diff?.diffWordsWithSpace(before, after, {maxEditLength: 512, timeout: 40});
    if (changes) return changes;
    // Keep the common prefix and suffix when the bounded word diff runs out of time.
    var first = 0, last = 0, limit = Math.min(before.length, after.length);
    while (first < limit && before[first] === after[first]) first++;
    while (last < limit - first && before[before.length - last - 1] === after[after.length - last - 1]) last++;
    if (!comparison.querySelector(".edition-coarse")) {
      comparison.append(node("p", "ctl-note edition-coarse", text("edition_review_coarse")));
    }
    return [{value: after.slice(0, first)}, {removed: true, value: before.slice(first, before.length - last)},
      {added: true, value: after.slice(first, after.length - last)}, {value: after.slice(after.length - last)}];
  }
  function renderComparison(comparison, result) {
    var columns = node("div", "edition-review-columns");
    function cell(key, label, side, changes) {
      var details = node("details", "panel-disclosure");
      details.dataset.editionText = key;
      details.open = true;
      var missing = result[key] == null;
      var prose = missing ? node("p", "ctl-note", text("edition_review_missing_translation")) :
        node("p", "edition-review-text", result[key]);
      if (changes) {
        prose.replaceChildren();
        changes.forEach(function (part) {
          if (side ? part.removed : part.added) return;
          prose.append(part.added || part.removed ? node(part.added ? "ins" : "del", "", part.value) : part.value);
        });
      }
      var first = side && result[side + "_paragraph"], last = side && result[side + "_end"];
      var scope = first ? " · § " + first + (last ? "–" + last : "") : "";
      details.append(node("summary", "", text("edition_review_" + label) + scope), prose);
      columns.append(details);
    }
    var source = editionChanges(result.previous, result.original, comparison);
    var target = editionChanges(result.previous_translation, result.translation, comparison);
    if (result.previous != null) cell("previous", "previous", null, source);
    cell("original", "current_source", "source", source);
    if (result.previous != null) cell("previous_translation", "previous_translation", null, target);
    cell("translation", "current_translation", "target", target);
    comparison.prepend(columns);
    if (result.decision === "independent") {
      comparison.prepend(node("p", "ctl-note", text("edition_review_previous_independent")));
    }
  }
  function readerPassageDetails(panel) {
    var form = document.getElementById("settings-form");
    var chapter = panel.closest(".chapter");
    if (!document.body.dataset.editionPosition || !form || !chapter?.id.startsWith("ch-")) return null;
    var details = node("details", "edition-reader-passage panel-disclosure");
    var body = node("div", "ctl-group");
    details.append(node("summary", "", text("edition_review_compare_passage")), body);
    var generation = 0;
    details.ontoggle = async function () {
      var current = ++generation;
      if (!details.open) return;
      var token = form.dataset.projectToken, digest = panel.dataset.paragraphSha256;
      var source = document.body.dataset.manuscriptSourceSha256;
      var status = node("p", "ctl-note", text("editor_loading"));
      status.setAttribute("role", "status"); body.replaceChildren(status);
      function currentPassage() {
        return generation === current && details.open && details.isConnected && panel.isConnected && form.isConnected &&
          token === form.dataset.projectToken && digest === panel.dataset.paragraphSha256 &&
          source === document.body.dataset.manuscriptSourceSha256;
      }
      try {
        var response = await window.LixityComponents.request(API + "/edition-review", {method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({action:"reader_passage", project_token:token, chapter:Number(chapter.id.slice(3)),
            start_line:Number(panel.dataset.start), end_line:Number(panel.dataset.end), paragraph_sha256:digest})});
        var data = await response.json();
        if (!currentPassage()) return;
        if (!response.ok || !data.ok) throw new Error(data.message || response.statusText);
        if (!data.comparisons.length) { status.textContent = text("edition_review_no_passage_link"); return; }
        body.replaceChildren();
        data.comparisons.forEach(function (pair) {
          var entry = node("section", "ctl-group");
          entry.append(node("p", "ctl-note", pair.edition + " · " + text("edition_review_" + pair.state)));
          var panes = node("div", "ctl-group"); renderComparison(panes, pair); entry.append(panes);
          var review = node("button", "ctl", text("edition_review_compare"));
          review.type = "button";
          review.onclick = function () {
            readerSelection = pair;
            document.getElementById("tab-view-project").click();
          };
          entry.append(review); body.append(entry);
        });
      } catch (error) {
        if (currentPassage()) status.textContent = error.message;
      }
    };
    return details;
  }
  function groupReaderHints(hints) {
    var gaps = new Map(), rows = [];
    hints.forEach(function (hint) {
      if (hint.state !== "unassigned") {
        rows.push({hint: hint});
        return;
      }
      var key = JSON.stringify([hint.chapter, hint.source, hint.target]);
      if (!gaps.has(key)) {
        var row = {hint: hint, count: 0};
        gaps.set(key, row);
        rows.push(row);
      }
      gaps.get(key).count++;
    });
    return rows;
  }
  function enableReaderReviews() {
    var chapters = document.getElementById("chapters"), form = document.getElementById("settings-form");
    if (!document.body.dataset.editionPosition || !chapters || !form) return;
    var revision = 0;
    async function read(args) {
      var response = await window.LixityComponents.request(API + "/edition-review", {method:"POST", headers:{"Content-Type":"application/json"},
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
        groupReaderHints(result.hints).forEach(function (row) {
          var hint = row.hint;
          var chapter = document.getElementById("ch-" + hint.chapter);
          if (!chapter) return;
          var reviewButton = node("button", "ctl", text("edition_review_compare"));
          reviewButton.type = "button";
          reviewButton.onclick = function () {
            readerSelection = hint;
            document.getElementById("tab-view-project").click();
          };
          if (hint.state === "unassigned") {
            var head = chapter.querySelector(".chapter-head");
            if (!head) return;
            var role = text(hint.side === "source" ? "edition_review_translation" : "edition_review_source");
            var note = node("div", "edition-reader-review edition-reader-gaps ctl-note");
            note.append(node("span", "", role + " · " + hint.edition + " · " + row.count + " " + text("edition_review_unassigned")), reviewButton);
            head.after(note);
            return;
          }
          var matches = chapter.querySelectorAll('.ptext[data-paragraph-sha256="' + hint.digest + '"]');
          var anchor = matches.length === 1 ? matches[0] : chapter.querySelector(".chapter-head");
          if (!anchor) return;
          var details = node("details", "edition-reader-review panel-disclosure");
          var summary = node("summary", "", hint.edition + " · " + text("edition_review_" + hint.state));
          var comparison = node("div", "ctl-group");
          details.append(summary, comparison, reviewButton);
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
  function reviewColumn(fields, choices, i, resetPreview) {
    var label = node("label", "setting-field", text(i ? "edition_review_translation" : "edition_review_source"));
    var select = node("select", "ctl");
    choices.forEach(function (c) { select.append(new Option(c.number + " · " + c.title, c.number)); });
    var passage = node("select", "ctl");
    var passageLabel = node("label", "setting-field", text("edition_review_paragraph"));
    var end = node("select", "ctl"), endLabel = node("label", "setting-field", text("edition_review_end"));
    end.setAttribute("aria-label", label.textContent + " · " + endLabel.textContent);
    endLabel.append(end);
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
    select.onchange = function () { resetPreview(); updateParagraphs(); };
    passage.onchange = function () { resetPreview(); updateEnd(); };
    end.onchange = resetPreview;
    passage.setAttribute("aria-label", label.textContent + " · " + passageLabel.textContent);
    updateParagraphs(); passageLabel.append(passage);
    label.append(select); var column = node("div", "ctl-group"); column.append(label, passageLabel, endLabel); fields.append(column);
    return {chapter: select, start: passage, end: end};
  }

  function takeReviewHandoff(key) {
    try {
      var raw = sessionStorage.getItem(key);
      if (!raw) return null;
      sessionStorage.removeItem(key);
      var data = JSON.parse(raw);
      return typeof data?.source === "string" ? data : null;
    } catch (_) {
      return null;
    }
  }

  function reviewActions(comparison, allowIndependent, save) {
    function action(label, advance, decision) {
      var button = node("button", advance ? "ctl primary" : "ctl", text("edition_review_" + label));
      button.type = "button";
      button.onclick = function () { save(advance, decision); };
      comparison.append(button);
    }
    action("confirm", false);
    action("next", true);
    if (allowIndependent) action("independent", false, "independent");
  }

  function editionLinkLabel(link) {
    function sectionNumber(side) {
      var n = link[side + "_paragraph"] || link[side + "_reviewed_paragraph"];
      var end = link[side + "_end"] || link[side + "_reviewed_end"];
      return n ? " § " + n + (end ? "–" + end : "") : "";
    }
    var title = link.source_title + sectionNumber("source") + " → " + link.target_title + sectionNumber("target");
    var suffix = link.state === "reviewed" && link.decision === "independent" ? " · " + text("edition_review_independent") : "";
    return title + " · " + text("edition_review_" + link.state) + suffix;
  }

  function chapterReview(editions, target, token, root) {
    var panel = node("details", "panel-disclosure project-edition-panel");
    panel.append(node("summary", "", text("edition_review_compare")));
    var layout = node("div", "ctl-group");
    var source = node("select", "ctl"), content = node("div", "ctl-group"), feedback = node("p", "ctl-note");
    source.setAttribute("aria-label", text("edition_review_source"));
    Object.entries(editions).forEach(function ([id, entry]) {
      if (id === target) return;
      var incoming = new Option(entry.title + " → " + editions[target].title, id);
      var outgoing = new Option(editions[target].title + " → " + entry.title, id);
      outgoing.dataset.reverse = "true"; source.append(incoming, outgoing);
    });
    layout.append(source, feedback, content);
    panel.append(layout);
    feedback.setAttribute("role", "status");
    var generation = 0;
    var storageKey = "lixity.review:" + document.body.dataset.editionPosition;
    function reverse() { return Boolean(source.selectedOptions[0]?.dataset.reverse); }
    function pairKey() { return storageKey + JSON.stringify([source.value, reverse()]); }
    function remember(key, value) { saveProjectPreference(key, JSON.stringify(value)); }
    var selectedHint = readerSelection;
    readerSelection = null;
    var handoffKey = "lixity.review-handoff:" + JSON.stringify([root, target]);
    var handoff = takeReviewHandoff(handoffKey);
    var direction = selectedHint
      ? [selectedHint.source === target ? selectedHint.target : selectedHint.source, selectedHint.source === target]
      : handoff ? [handoff.source, false] : readProjectJson(storageKey);
    if (direction) Array.from(source.options).forEach(function (option) {
      if (option.value === direction[0] && Boolean(option.dataset.reverse) === direction[1]) option.selected = true;
    });
    async function request(action, args, show) {
      var current = ++generation;
      feedback.textContent = "";
      try {
        var res = await window.LixityComponents.request(API + "/edition-review", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify(Object.assign({project_token: token, source: reverse() ? target : source.value, target: reverse() ? source.value : target, action: action}, args))
        });
        var result = await res.json();
        if (current !== generation || !panel.isConnected) return;
        if (!res.ok || !result.ok) throw new Error(result.message || res.statusText);
        show(result);
      } catch (error) {
        if (current === generation) feedback.textContent = error.message;
      }
    }
    function load(next) {
      content.replaceChildren();
      request("list", {}, function (data) {
        var pickers = [], paragraphs = [], ends = [], comparison = node("div", "ctl-group"), reassign = null;
        var fields = node("div", "settings-grid");
        content.append(fields);
        [data.sources, data.targets].forEach(function (choices, i) {
          var controls = reviewColumn(fields, choices, i, function () {
            generation++;
            comparison.replaceChildren();
          });
          pickers.push(controls.chapter);
          paragraphs.push(controls.start);
          ends.push(controls.end);
        });
        function position() {
          return pickers.map(function (p,i) { return [p.value, paragraphs[i].value, ends[i].value]; });
        }
        function restore(values) {
          if (!Array.isArray(values) || values.length !== 2) return;
          values.forEach(function (v,i) {
            if (!Array.isArray(v) || !Array.from(pickers[i].options).some(o => o.value === v[0])) return;
            pickers[i].value = v[0]; pickers[i].onchange();
            if (Array.from(paragraphs[i].options).some(o => o.value === v[1])) {
              paragraphs[i].value = v[1]; paragraphs[i].onchange();
              if (Array.from(ends[i].options).some(o => o.value === v[2])) ends[i].value = v[2];
            }
          });
        }
        var previousPosition = readProjectJson(pairKey());
        restore(handoff ? handoff.position : previousPosition);
        handoff = null;
        fields.addEventListener("change", function () { remember(pairKey(), position()); });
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
            if (reverse()) return;
            reviewActions(comparison, result.previous != null && reassign === null, function (advance, decision) {
              remember(pairKey(), position());
              request("confirm", Object.assign({token: result.token, decision: decision}, pair), function () { load(advance ? "next" : "focus"); });
            });
          });
        };
        content.append(compare);
        if (reverse()) {
          var openTarget = node("button","ctl",text("edition_review_open_target")); openTarget.type = "button";
          openTarget.onclick = function () {
            var key = "lixity.review-handoff:" + JSON.stringify([root, source.value]);
            var transfer = JSON.stringify({source:target, position:position()});
            try { sessionStorage.setItem(key, transfer); }
            catch (_) { window.LixityLog?.warn("Review position could not be transferred"); }
            openEdition({path:root,edition:source.value}, editions[source.value].path, openTarget, false);
          };
          content.append(openTarget);
        }
        var gaps = data.coverage || [];
        function chooseGap(gap) {
          var i = gap.side === "source" ? 0 : 1;
          pickers[i].value = gap.chapter; pickers[i].onchange();
          paragraphs[i].value = gap.paragraph; paragraphs[i].onchange();
          paragraphs[1-i].value = ""; paragraphs[1-i].onchange();
          remember(pairKey(), position()); paragraphs[1-i].focus();
        }
        ["source","target"].forEach(function (side) {
          var entries = gaps.filter(g => g.side === side);
          if (!entries.length) return;
          var group = node("details","panel-disclosure");
          group.append(node("summary","",text("edition_review_"+(side === "source" ? "source" : "translation"))+
            " · "+entries.filter(g=>g.state==="unassigned").length+" "+text("edition_review_unassigned")));
          var rows = node("div", "ctl-group"); group.append(rows);
          entries.forEach(function (g) {
            var row = node("div","row"), jump = node("button","ctl",g.title+" § "+g.paragraph+" · "+g.excerpt);
            jump.type="button"; jump.onclick=function () { chooseGap(g); }; row.append(jump);
            if (!reverse()) {
              var omit = node("button","ctl",text("edition_review_"+(g.state==="omitted" ? "restore" : "omit")));
              omit.type="button"; omit.onclick=function () { request(g.state==="omitted" ? "restore":"omit",
                {side:g.side,chapter:g.chapter,paragraph:g.paragraph,digest:g.digest},function () { load("focus"); }); };
              row.append(omit);
            }
            if (side === (reverse() ? "source" : "target")) {
              var read = node("button", "ctl", text("project_structure_open_manuscript"));
              read.type = "button";
              read.onclick = function () {
                document.getElementById("tab-view-analysis").click();
                var chapter = document.getElementById("ch-" + g.chapter);
                if (!chapter) return;
                var anchors = chapter.querySelectorAll('.ptext[data-paragraph-sha256="' + g.digest + '"]');
                var anchor = anchors.length === 1 ? anchors[0] : chapter;
                anchor.tabIndex = -1; anchor.focus(); anchor.scrollIntoView({block:"center"});
              };
              row.append(read);
            }
            rows.append(row);
          });
          content.append(group);
        });
        var sample = node("details","panel-disclosure"), sampleIds = new Set();
        sample.append(node("summary","",text("edition_review_sample")));
        var outstanding, hintButton;
        data.links.forEach(function (link) {
          var button = node("button", "ctl", editionLinkLabel(link));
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
            remember(pairKey(), position()); compare.click();
          };
          if (selectedHint && selectedHint.id === link.id) hintButton = button;
          if (!outstanding && link.state !== "reviewed") outstanding = button;
          if (link.state !== "unresolved") {
            var label = node("label","row"), box = node("input");
            box.type="checkbox"; box.onchange=function () { if(box.checked) sampleIds.add(link.id); else sampleIds.delete(link.id); download.disabled=!sampleIds.size; };
            label.append(box,button.textContent); sample.append(label);
          }
          content.append(button);
        });
        var download = node("button","ctl",text("edition_review_sample")); download.type="button"; download.disabled=true;
        download.onclick=function () { request("sample",{ids:Array.from(sampleIds)},function (data) {
          var doc = document.implementation.createHTMLDocument(text("edition_review_sample"));
          doc.documentElement.lang=document.documentElement.lang;
          var style=doc.createElement("style"); style.textContent="body{font:1rem/1.6 system-ui;max-width:76rem;margin:auto;padding:1rem}article{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:1rem}p{white-space:pre-wrap}section{break-inside:avoid}";
          var charset=doc.createElement("meta"); charset.charset="utf-8"; doc.head.prepend(charset);
          doc.head.append(style); doc.body.append(node("h1","",text("edition_review_sample")));
          var sourceId=reverse()?target:source.value,targetId=reverse()?source.value:target;
          data.sample.forEach(function (r) {
            var section=node("section"), columns=node("article");
            ["source","target"].forEach(function (side) {
              var ed=editions[side==="source"?sourceId:targetId], col=node("div"); col.lang=ed.language;
              var n=r.link[side+"_paragraph"],end=r.link[side+"_end"];
              col.append(node("h2","",ed.title+" · "+r.link[side+"_title"]+(n?" § "+n+(end?"–"+end:""):"")),node("p","",r.texts[side])); columns.append(col);
            });
            section.append(columns,node("small","",text("edition_review_"+r.link.state))); doc.body.append(section);
          });
          var file = new Blob(["<!doctype html>", doc.documentElement.outerHTML], {type:"text/html;charset=utf-8"});
          window.LixityComponents.downloadBlob(file, "edition-review.html");
        }); };
        if (data.links.some(l=>l.state!=="unresolved")) { sample.append(download); content.append(sample); }
        content.append(comparison);
        if (selectedHint) {
          var gap = gaps.find(g => g.side === selectedHint.side && g.digest === selectedHint.digest && g.chapter === selectedHint.chapter);
          if (hintButton) { hintButton.focus(); hintButton.click(); }
          else if (gap) chooseGap(gap);
          selectedHint = null;
        } else if (next === "next") {
          var first=gaps.find(g=>g.state==="unassigned");
          if (first) chooseGap(first);
          else if (outstanding) { outstanding.focus(); outstanding.click(); }
          else compare.focus();
        } else if (next === "focus") compare.focus();
      });
    }
    source.onchange = function () { remember(storageKey,[source.value,reverse()]); load(); };
    panel.ontoggle = function () { if (panel.open) load(); };
    if (selectedHint || handoff) panel.open = true;
    return panel;
  }
  // Only reuse views visited in this tab. The server rechecks the project and
  // source binding before navigation and refreshes the manuscript on page load.
  function editionKey(root, path) {
    return "lixity.edition-view:" + JSON.stringify([root, path]);
  }
  function rememberEditionView(root, path, token) {
    if (!path || !/^\/w\/[a-f0-9]{32}\/api$/.test(API)) return;
    try { sessionStorage.setItem(editionKey(root, path), JSON.stringify({api: API, token: token})); }
    catch (_) { /* Storage is optional. */ }
  }
  async function openEdition(selection, path, button, separate) {
    var saved;
    if (!separate && path && /^\/w\/[a-f0-9]{32}\/api$/.test(API)) {
      try { saved = JSON.parse(sessionStorage.getItem(editionKey(selection.path, path))); }
      catch (_) { /* Fall back to a fresh selection. */ }
    }
    if (saved && /^\/w\/[a-f0-9]{32}\/api$/.test(saved.api) && /^[a-f0-9]{64}$/.test(saved.token)) {
      var before = ++projectSelectionRevision;
      button.disabled = true;
      try {
        var response = await window.LixityComponents.request(saved.api + "/project-structure?project_token=" + saved.token,
          {method:"GET", cache:"no-store"});
        if (response.ok) {
          var report = await response.json();
          if (before !== projectSelectionRevision || !button.isConnected) return {ok:false};
          if (valid(report) && report.root === selection.path &&
              report.roles.some(role => role.role === "manuscript" && role.path === path)) {
            location.assign(saved.api.slice(0, -3));
            return {ok:true};
          }
        }
      } catch (_) { /* An expired view can be reopened through project-open. */ }
      finally { button.disabled = false; }
      if (before !== projectSelectionRevision || !button.isConnected) return {ok:false};
    }
    var result = await runAction("project-open", selection, button, function () { return !separate; });
    if (!result.ok && button.isConnected) {
      var error = document.getElementById("ctl-status");
      if (error) error.scrollIntoView({block:"center"});
    }
    return result;
  }
  function appendEditionChoices(layout, data, editions, roles) {
    var choices = node("div", "row");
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
        if (popup) {
          popup.opener = null;
          // about:blank inherits a copy of the opener's session storage.
          try {
            var storage = popup.sessionStorage;
            Object.keys(storage).filter(key => key.startsWith("lixity.edition-view:"))
              .forEach(key => storage.removeItem(key));
          } catch (_) { /* Storage is optional. */ }
        }
        var openSeparately = separate.checked && (nativeWindow || popup);
        var opened = await openEdition(selection, entry.path, button, openSeparately);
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
        var opened = await openEdition({path: data.root}, roles.manuscript.configured_path, original, false);
        if (opened.ok) rememberManuscriptEdition(data.root, null);
      });
      choices.append(original);
    }
    if (choices.childElementCount) layout.append(choices);
  }
  function editionForm(data, editions, token) {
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
    return editor;
  }
  function appendEditionSettings(workflow, data, roles, token) {
    var editions = data.manuscript_editions || {};
    rememberEditionView(data.root, roles.manuscript.path, token);
    var panel = node("details", "panel-disclosure project-edition-panel");
    panel.append(node("summary", "", text("project_edition_list")));
    var layout = node("div", "ctl-group");
    panel.append(layout);
    appendEditionChoices(layout, data, editions, roles);
    layout.append(editionForm(data, editions, token));
    workflow.append(panel);
    var target = Object.keys(editions).find(function (id) { return editions[id].path === roles.manuscript.path; });
    if (target) {
      var language = editions[target].language;
      var patterns = data.motif_regexes_by_language || {};
      var motifGroup = node("details", "panel-disclosure");
      motifGroup.append(node("summary", "", text("mot_custom_heading") + " · " + language));
      var motifControls = node("div", "ctl-group");
      var motifLabel = node("label", "setting-field", text("research_read_title"));
      var patternLabel = node("label", "setting-field", text("mot_custom_label"));
      var motifName = node("input", "ctl"), expression = node("input", "ctl");
      motifLabel.append(motifName); patternLabel.append(expression);
      Object.entries(patterns[language] || {}).forEach(function ([name, pattern]) {
        var existing = node("button", "ctl", name + " · " + pattern);
        existing.type = "button";
        existing.onclick = function () { motifName.value = name; expression.value = pattern; expression.focus(); };
        motifControls.append(existing);
      });
      var applyPattern = node("button", "ctl", text("edition_save_pattern"));
      applyPattern.type = "button";
      applyPattern.onclick = function () {
        var name = motifName.value.trim();
        if (!name) { motifName.focus(); return; }
        var entries = {...patterns[language], [name]:expression.value};
        if (!expression.value) delete entries[name];
        runAction("settings", {project_token:token, motif_regexes_by_language:{...patterns, [language]:entries}}, applyPattern);
      };
      motifControls.append(motifLabel, patternLabel, applyPattern); motifGroup.append(motifControls);
      layout.append(motifGroup);
      var noticeGroup = node("details", "panel-disclosure");
      noticeGroup.append(node("summary", "", text("edition_pdf_notice")));
      var noticeControls = node("div", "ctl-group"), noticeLabel = node("label", "setting-field", text("edition_pdf_notice"));
      var noticeInput = node("input", "ctl"), saveNotice = node("button", "ctl", text("edition_save_notice"));
      noticeInput.value = editions[target].draft_notice || "";
      noticeInput.maxLength = 500;
      noticeLabel.append(noticeInput);
      saveNotice.type = "button";
      saveNotice.onclick = function () {
        var updated = {...editions, [target]: {...editions[target], draft_notice: noticeInput.value}};
        runAction("settings", {project_token: token, manuscript_editions: updated}, saveNotice);
      };
      noticeControls.append(noticeLabel, saveNotice); noticeGroup.append(noticeControls); layout.append(noticeGroup);
    }
    if (target && Object.keys(editions).length > 1) workflow.append(chapterReview(editions, target, token, data.root));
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
    appendEditionSettings(workflow, data, roles, token);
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
      var response = await window.LixityComponents.request(api + "/project-structure?project_token=" + encodeURIComponent(token),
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
  window.LixityEditionReview = {readerPassageDetails: readerPassageDetails};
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
