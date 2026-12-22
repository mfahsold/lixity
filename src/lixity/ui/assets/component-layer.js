// Shared entry point for the vendored Preact + HTM component layer.
//
// Panels render through LixityComponents.mount() so the component layer owns
// its host subtree. Preact appends into a container that still carries
// server-rendered markup (the first render keeps unmatched placeholder
// elements), so the first mount clears the host instead of leaving the
// server-side loading placeholder beside the rendered tree.
//
// Load order: after the vendor files, before any panel that renders
// components (see _JS_FILES in lixity/ui/dashboard.py).
(function () {
  "use strict";
  var SHARED_CHROME_SELECTOR = [
    "#manuscript-reader-controls",
    ".manuscript-reading .toolbar",
    ".teleprompter-toolbar",
    ".pane-ribbon",
    ".research-pane-navigation"
  ].join(", ");
  var SHARED_TOOLBAR_SELECTOR = [
    ".manuscript-reader-controls",
    ".toolbar",
    ".selection-toolbar",
    ".pane-ribbon",
    ".research-pane-navigation",
    "[role=toolbar]"
  ].join(", ");

  var _cachedLabelsRaw = null;
  var _cachedLabelsMap = {};
  var scriptNonce = typeof document !== "undefined" && document.currentScript ? document.currentScript.nonce : "";
  var optionalScriptPromises = Object.create(null);
  var jumpBarParts = new WeakMap();
  var pendingButtonFocus = new WeakSet();
  function notifySavedExport(outcome) {
    if (outcome?.saved && outcome.path) {
      window.LixityDesktopBridge?.notifySavedExport?.(outcome);
    }
  }
  // Native cancellation resolves normally. Rejecting writes must stay visible
  // even when a caller has no inline status area. Never expose native errors.
  async function saveDownload(write) {
    try {
      var outcome = await write();
      if (typeof outcome?.saved !== "boolean") throw new Error("Missing save outcome");
      notifySavedExport(outcome);
      return outcome.saved;
    } catch {
      if (window.LixityDesktopBridge) window.LixityDesktopBridge.notifyFailure("desktop_save_failed");
      else window.alert(_uiLabel("desktop_save_failed"));
      return false;
    }
  }
  function readUiLabels() {
    var raw = (typeof document !== "undefined" && document.body && document.body.dataset)
      ? (document.body.dataset.uiLabels || "")
      : "";
    if (raw !== _cachedLabelsRaw) {
      _cachedLabelsRaw = raw;
      try { _cachedLabelsMap = raw ? JSON.parse(raw) : {}; } catch (_) { _cachedLabelsMap = {}; }
    }
    return _cachedLabelsMap;
  }
  function _uiLabel(key) {
    var map = readUiLabels();
    return Object.prototype.hasOwnProperty.call(map, key) && map[key] ? map[key] : key;
  }
  function _uiFormat(key, values) {
    var template = typeof window.uiLabel === "function" ? window.uiLabel(key) : _uiLabel(key);
    return String(template).replace(/\{([a-z_]+)\}/g, function (match, name) {
      return values && Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match;
    });
  }
  function _uiCountFormat(key, count, values) {
    var map = readUiLabels();
    var singular = key + "_one";
    var chosen = count === 1 && Object.prototype.hasOwnProperty.call(map, singular) ? singular : key;
    var payload = Object.assign({}, values || {});
    if (!Object.prototype.hasOwnProperty.call(payload, "count")) payload.count = count;
    return _uiFormat(chosen, payload);
  }
  window.LixityLabels = {
    get: _uiLabel,
    format: _uiFormat,
    countFormat: _uiCountFormat,
    all: readUiLabels
  };
  if (typeof window.uiLabel !== "function") window.uiLabel = _uiLabel;
  if (typeof window.uiFormat !== "function") window.uiFormat = _uiFormat;
  if (typeof window.uiCountFormat !== "function") window.uiCountFormat = _uiCountFormat;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }
  if (typeof window.escapeHtml !== "function") window.escapeHtml = escapeHtml;

  // The desktop dialog plugin replaces window.confirm with an async function.
  // Use the same explicit confirmation controls in the browser and the app.
  function confirmAction(question, action) {
    var previous = document.getElementById("action-confirmation");
    if (previous?.open) return Promise.resolve(false);
    previous?.remove();
    var dialog = document.createElement("dialog");
    dialog.id = "action-confirmation";
    dialog.className = "lixity-modal";
    dialog.setAttribute("aria-labelledby", "action-confirmation-heading");
    dialog.innerHTML = '<form method="dialog" class="modal-card">' +
      '<div class="modal-header"><h2 id="action-confirmation-heading"></h2></div>' +
      '<div class="modal-footer"><button type="submit" class="ctl" value="cancel" autofocus></button>' +
      '<button type="submit" class="ctl primary" value="confirm"></button></div></form>';
    dialog.querySelector("h2").textContent = question;
    dialog.querySelector('[value="cancel"]').textContent = _uiLabel("modal_cancel");
    dialog.querySelector('[value="confirm"]').textContent = action;
    return new Promise(function (resolve) {
      dialog.addEventListener("close", function () {
        dialog.remove();
        resolve(dialog.returnValue === "confirm");
      }, {once: true});
      document.body.append(dialog);
      dialog.showModal();
    });
  }

  function applyTheme(theme) {
    if (theme !== "dark" && theme !== "light") return;
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("lixity-theme", theme); } catch (_) { /* The theme still applies to this page. */ }
  }

  function toggleTheme() {
    var theme = document.documentElement.dataset.theme;
    var isDark = theme ? theme === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(isDark ? "light" : "dark");
  }

  try {
    if (!document.documentElement.dataset.theme) applyTheme(localStorage.getItem("lixity-theme"));
  } catch (_) { /* The system color scheme remains available. */ }

  var PROJECT_TOKEN_PATTERN = /^[a-f0-9]{64}$/;
  var MANUSCRIPT_TOKEN_HOST_SELECTOR = "#manuscript-pdf-form, #workspace-reader";

  function isProjectToken(value) {
    return typeof value === "string" && PROJECT_TOKEN_PATTERN.test(value);
  }

  // Callers keep their own stale-response checks before applying updated tokens.
  function syncProjectTokens(tokens, options) {
    var payload = tokens || {};
    var opts = options || {};
    var body = opts.body || (typeof document !== "undefined" ? document.body : null);
    var settingsForm = opts.settingsForm || (typeof document !== "undefined" ? document.getElementById("settings-form") : null);
    var synced = { projectToken: null, manuscriptProjectToken: null };
    if (isProjectToken(payload.project_token)) {
      if (settingsForm) settingsForm.dataset.projectToken = payload.project_token;
      synced.projectToken = payload.project_token;
    }
    if (body && isProjectToken(payload.manuscript_project_token)) {
      var previous = typeof opts.previousManuscriptToken === "string"
        ? opts.previousManuscriptToken
        : (body.dataset.manuscriptProjectToken || "");
      body.dataset.manuscriptProjectToken = payload.manuscript_project_token;
      document.querySelectorAll(MANUSCRIPT_TOKEN_HOST_SELECTOR).forEach(function (host) {
        if (!previous || host.dataset.projectToken === previous) {
          host.dataset.projectToken = payload.manuscript_project_token;
        }
      });
      synced.manuscriptProjectToken = payload.manuscript_project_token;
    }
    return synced;
  }

  window.LixityComponents = {
    CHROME_SELECTOR: SHARED_CHROME_SELECTOR,
    TOOLBAR_SELECTOR: SHARED_TOOLBAR_SELECTOR,
    isProjectToken: isProjectToken,
    syncProjectTokens: syncProjectTokens,
    escapeHtml: escapeHtml,
    escapeAttr: escapeHtml,
    applyTheme: applyTheme,
    toggleTheme: toggleTheme,
    uiLabel: _uiLabel,
    uiFormat: _uiFormat,
    uiCountFormat: _uiCountFormat,
    confirmAction: confirmAction,
    changeSelectOption: function (select, value) {
      if (!select || select.disabled || !Array.from(select.options).some(function(option) {
        return option.value === value && !option.disabled && !option.parentElement.disabled;
      })) return false;
      select.value = value;
      select.dispatchEvent(new Event("change", {bubbles:true}));
      return true;
    },
    scopedLabel: function (prefix, aliases) {
      return function (key) {
        var mapped = aliases && Object.prototype.hasOwnProperty.call(aliases, key) ? aliases[key] : null;
        var resolvedKey = mapped || (prefix ? prefix + key : key);
        return typeof window.uiLabel === "function" ? window.uiLabel(resolvedKey) : _uiLabel(resolvedKey);
      };
    },
    setControlLabel: function (control, name) {
      // Icon controls share one name with accessibility and keyboard/pointer help.
      // Leave the attributes in place when a playback or status update repeats them.
      if (control.getAttribute("aria-label") !== name) control.setAttribute("aria-label", name);
      if (control.dataset.help !== name) control.dataset.help = name;
      if (control.hasAttribute("title")) control.removeAttribute("title");
    },
    setStatus: function (elOrId, message, state, options) {
      var el = typeof elOrId === "string" ? document.getElementById(elOrId) : elOrId;
      if (!el) return null;
      var opts = options || {};
      var baseClass = opts.baseClass || "ctl-status";
      var text = message == null ? "" : String(message);
      var cls = !text && !state ? "" : state === true ? "ok" : state === false ? "err" : (state || "");
      var className = baseClass + (cls ? " " + cls : "");
      var prefix = opts.prefix && cls === "ok" ? "✓ " : (opts.prefix && cls === "err" ? "✗ " : "");
      var contents = text ? prefix + text : "";
      // Preserve the live region when a refresh repeats the same state.
      if (el.className !== className) el.className = className;
      if (el.firstElementChild || el.textContent !== contents) el.textContent = contents;
      return el;
    },
    setButtonPending: function (button, pending) {
      if (!button) return;
      if (pending) {
        if (document.activeElement === button) pendingButtonFocus.add(button);
        button.setAttribute("aria-busy", "true");
        button.disabled = true;
        return;
      }
      button.removeAttribute("aria-busy");
      button.disabled = false;
      // Disabling the focused button can send focus to the document. Leave
      // any newer target alone when the author continues elsewhere.
      if (pendingButtonFocus.delete(button) && document.activeElement === document.body && button.getClientRects().length) {
        button.focus({ preventScroll: true });
      }
    },
    isDesktop: function () {
      return Boolean(window.lixityDesktop && window.lixityDesktop.version >= 1);
    },
    saveExport: function (request, filename, isCurrent) {
      var desktop = window.lixityDesktop;
      if (typeof desktop?.saveExport !== "function") return null;
      return desktop.saveExport(request, filename).then(function (outcome) {
        if (!isCurrent || isCurrent()) notifySavedExport(outcome);
        return outcome;
      });
    },
    saveDownload: saveDownload,
    downloadBlob: function (blob, filename, revokeMs) {
      if (window.lixityDesktop && typeof window.lixityDesktop.saveBlob === "function") {
        return saveDownload(() => window.lixityDesktop.saveBlob(blob, filename || "download"));
      }
      var url = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = url;
      if (filename) link.download = filename;
      link.click();
      setTimeout(function () { URL.revokeObjectURL(url); }, typeof revokeMs === "number" ? revokeMs : 1500);
      return url;
    },
    openManuscriptPdf: function () {
      var disclosure = document.getElementById("manuscript-pdf");
      if (!disclosure) return;
      var projectActions = disclosure.closest("#project-actions");
      if (projectActions) projectActions.open = true;
      disclosure.open = true;
      var layout = document.getElementById("manuscript-pdf-layout");
      (layout && !layout.disabled ? layout : disclosure.querySelector("summary"))?.focus();
    },
    readPdfBlob: async function (response) {
      if (!response.ok) {
        var error = new Error("PDF unavailable");
        error.status = response.status;
        try {
          var data = await response.json();
          if (typeof data?.code === "string") error.serverCode = data.code;
          if (typeof data?.message === "string") error.serverMessage = data.message;
        } catch (_) { /* The caller supplies its localized default message. */ }
        throw error;
      }
      var mime = (response.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      if (mime !== "application/pdf") throw new Error("PDF unavailable");
      var blob = await response.blob();
      if ((await blob.slice(0, 5).text()) !== "%PDF-") throw new Error("PDF unavailable");
      return blob;
    },
    request: function (url, options) {
      var opts = options ? Object.assign({}, options) : {};
      var silentLog = Boolean(opts.silentLog);
      var timeoutMs = typeof opts.timeoutMs === "number" && opts.timeoutMs > 0 ? opts.timeoutMs : 0;
      delete opts.silentLog;
      delete opts.timeoutMs;
      var controller = null;
      var timer = null;
      if (timeoutMs && !opts.signal && typeof AbortController === "function") {
        controller = new AbortController();
        opts.signal = controller.signal;
        timer = setTimeout(function () { controller.abort(); }, timeoutMs);
      }
      var t0 = typeof performance !== "undefined" ? performance.now() : 0;
      return fetch(url, opts).then(function (response) {
        if (timer) clearTimeout(timer);
        if (!silentLog && window.LixityLog && typeof window.LixityLog.api === "function") {
          var elapsed = typeof performance !== "undefined" ? performance.now() - t0 : 0;
          window.LixityLog.api((opts && opts.method) || "GET", url, elapsed, response.status);
        }
        return response;
      }, function (error) {
        if (timer) clearTimeout(timer);
        throw error;
      });
    },
    jsonApi: async function (url, options, responseType) {
      try {
        // Callers may destructure this method; never depend on `this` here.
        var host = this && typeof this.request === "function" ? this : window.LixityComponents;
        var response = await host.request(url, options);
        var data;
        if (response.ok && responseType === "markdown") {
          if (!/^text\/(markdown|plain)\b/i.test(response.headers.get("Content-Type") || "")) {
            throw new Error(window.uiLabel("research_matrix_failed"));
          }
          data = { ok: true, text: await response.text() };
        } else {
          data = await response.json();
        }
        if (!data || typeof data !== "object" || Array.isArray(data)) data = { ok: false };
        if (!response.ok) data.ok = false;
        data.http_status = response.status;
        return data;
      } catch (error) {
        return { ok: false, message: String(error), http_status: 0 };
      }
    },
    postJson: function (url, payload, options) {
      var opts = Object.assign({ method: "POST" }, options || {});
      opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
      opts.body = JSON.stringify(payload == null ? {} : payload);
      var host = this && typeof this.jsonApi === "function" ? this : window.LixityComponents;
      return host.jsonApi(url, opts);
    },
    loadOptionalScript: function (elementId) {
      if (optionalScriptPromises[elementId]) return optionalScriptPromises[elementId];
      var promise = (async function () {
        var bundled = document.getElementById(elementId);
        if (!bundled) throw new Error("Optional script unavailable: " + elementId);
        var script = document.createElement("script");
        if (scriptNonce) script.nonce = scriptNonce;
        try {
          if (bundled.dataset.src) {
            script.src = bundled.dataset.src;
            await new Promise(function (resolve, reject) {
              script.onload = resolve;
              script.onerror = function () { reject(new Error("Optional script unavailable: " + elementId)); };
              document.head.appendChild(script);
            });
          } else {
            script.textContent = JSON.parse(bundled.textContent);
            document.head.appendChild(script);
          }
        } finally {
          script.remove();
        }
        bundled.remove();
      })().catch(function (error) {
        delete optionalScriptPromises[elementId];
        throw error;
      });
      optionalScriptPromises[elementId] = promise;
      return promise;
    },
    el: function (tag, props) {
      var node = document.createElement(tag);
      if (typeof props === "string") {
        if (props) node.className = props;
      } else if (props && typeof props === "object") {
        if (props.className) node.className = props.className;
        if (props.id) node.id = props.id;
        if (props.type) node.type = props.type;
        if (props.text != null) node.textContent = String(props.text);
        if (props.title != null) node.title = String(props.title);
        if (props.value != null) node.value = String(props.value);
        if (props.hidden !== undefined) node.hidden = Boolean(props.hidden);
        if (props.disabled !== undefined) node.disabled = Boolean(props.disabled);
        if (props.dataset) {
          Object.keys(props.dataset).forEach(function (k) {
            if (props.dataset[k] !== undefined && props.dataset[k] !== null) {
              node.dataset[k] = String(props.dataset[k]);
            }
          });
        }
        if (props.attrs) {
          Object.keys(props.attrs).forEach(function (k) {
            if (props.attrs[k] !== undefined && props.attrs[k] !== null) {
              node.setAttribute(k, String(props.attrs[k]));
            }
          });
        }
        if (props.on) {
          Object.keys(props.on).forEach(function (evt) {
            if (typeof props.on[evt] === "function") node.addEventListener(evt, props.on[evt]);
          });
        }
      }
      for (var i = 2; i < arguments.length; i++) {
        var child = arguments[i];
        if (child === null || child === undefined || child === false) continue;
        if (Array.isArray(child)) {
          child.forEach(function (item) {
            if (item !== null && item !== undefined && item !== false) {
              node.appendChild(typeof item === "string" ? document.createTextNode(item) : item);
            }
          });
        } else {
          node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
        }
      }
      return node;
    },
    cpOffsets: function (text) {
      var offsets = [0], offset = 0;
      for (var ch of String(text || "")) { offset += ch.length; offsets.push(offset); }
      return offsets;
    },
    textRangeMap: function (prose) {
      var nodes = [], offset = 0, walker = document.createTreeWalker(prose, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        var node = walker.currentNode;
        nodes.push({node:node, start:offset, end:offset + node.length});
        offset += node.length;
      }
      function point(at) {
        if (!nodes.length) return {node:prose, offset:0};
        var low = 0, high = nodes.length - 1;
        while (low < high) {
          var middle = Math.floor((low + high) / 2);
          if (nodes[middle].end < at) low = middle + 1; else high = middle;
        }
        return {node:nodes[low].node, offset:at - nodes[low].start};
      }
      return function(left, right) {
        var range = document.createRange(), start = point(left), end = point(right);
        range.setStart(start.node, start.offset); range.setEnd(end.node, end.offset);
        return range;
      };
    },
    utf16ToCp: function (text, utf16Pos) {
      var str = String(text || ""), cp = 0, i = 0;
      while (i < utf16Pos && i < str.length) {
        var code = str.codePointAt(i);
        i += code > 0xffff ? 2 : 1;
        cp += 1;
      }
      return cp;
    },
    literalWhitespaceRegex: function (text, flags) {
      var trimmed = String(text == null ? "" : text).trim();
      if (!trimmed) return null;
      var parts = trimmed.split(/\s+/).map(function (part) {
        return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      });
      return new RegExp(parts.join("\\s+"), flags || "i");
    },
    scrollIntoViewSafe: function (target, options) {
      if (!target || typeof target.scrollIntoView !== "function") return;
      var opts = Object.assign({ block: "start", inline: "nearest" }, options || {});
      var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (reduced) opts.behavior = "instant";
      target.scrollIntoView(opts);
    },
    ensureJumpBar: function (id, className, anchorEl) {
      var bar = document.getElementById(id);
      if (bar) return bar;
      bar = this.el("div", {
        id: id,
        className: "passage-jump-bar " + className,
        hidden: true,
        attrs: { role: "region" }
      });
      var toolbar = anchorEl && anchorEl.closest("#analysis-outline-document")?.querySelector(".toolbar");
      if (toolbar) toolbar.appendChild(bar);
      else if (anchorEl && anchorEl.before) anchorEl.before(bar);
      return bar;
    },
    renderJumpBar: function (bar, config) {
      if (!bar) return;
      if (!config || !config.visible) {
        bar.hidden = true;
        return;
      }
      var el = this.el.bind(this);
      var parts = jumpBarParts.get(bar);
      if (!parts) {
        var info = el("span", { attrs: { role: "status" } });
        var previous = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        var next = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        var close = el("button", { type: "button", className: "ctl ctl-sm ctl-icon" });
        previous.append(window.LixityIcons?.create("arrow-left") || "←");
        next.append(window.LixityIcons?.create("arrow-right") || "→");
        close.append(window.LixityIcons?.create("x") || "✕");
        parts = { info: info, previous: previous, next: next, close: close };
        jumpBarParts.set(bar, parts);
        bar.replaceChildren(info, el("div", "passage-jump-actions", previous, next, close));
      }
      parts.info.className = "passage-jump-label" + (config.labelClass ? " " + config.labelClass : "");
      if (parts.info.textContent !== config.label) parts.info.textContent = config.label || "";
      parts.previous.setAttribute("aria-label", config.prevLabel || _uiLabel("evidence_previous"));
      parts.next.setAttribute("aria-label", config.nextLabel || _uiLabel("evidence_next"));
      parts.close.setAttribute("aria-label", config.closeLabel || _uiLabel("evidence_close"));
      for (const control of [parts.previous, parts.next, parts.close]) {
        control.dataset.help = control.getAttribute("aria-label");
      }
      parts.previous.onclick = config.onPrev || null;
      parts.next.onclick = config.onNext || null;
      parts.previous.disabled = Boolean(config.previousDisabled);
      parts.next.disabled = Boolean(config.nextDisabled);
      parts.close.onclick = config.onClose || null;
      bar.setAttribute("aria-label", config.regionLabel || config.label || _uiLabel("evidence_inspect"));
      bar.hidden = false;
    },
    html: typeof htm === "function" && typeof preact !== "undefined" && preact && typeof preact.h === "function"
      ? htm.bind(preact.h) : null,
    icon: function (name, options) {
      var markup = window.LixityIcons && typeof window.LixityIcons.render === "function"
        ? window.LixityIcons.render(name, options)
        : "";
      return preact.h("span", {
        className: "lixity-icon-slot",
        "aria-hidden": "true",
        dangerouslySetInnerHTML: { __html: markup }
      });
    },
    // Dynamic editors share the same field markup as server-rendered forms.
    createField: function (parent, spec) {
      var type = spec.type || "text", checkbox = type === "checkbox";
      var wrapper = document.createElement("label"), label = document.createElement("span");
      wrapper.className = checkbox ? "form-checkbox" : "setting-field";
      if (!checkbox) label.className = "form-label";
      label.textContent = spec.label;
      var input = document.createElement(type === "select" || type === "textarea" ? type : "input");
      if (input.tagName === "INPUT") input.type = type;
      if (!checkbox) input.className = "ctl";
      if (spec.id) input.id = spec.id;
      if (spec.help) input.dataset.help = spec.help;
      if (checkbox) { input.checked = spec.value === true; wrapper.append(input, label); }
      else {
        input.value = spec.value == null ? "" : spec.value;
        var control = input;
        if (type === "select" && window.LixityIcons) {
          control = this.el("span", {className: "ctl-select"});
          control.append(input, window.LixityIcons.create("chevron-down"));
        }
        wrapper.append(label, control);
      }
      parent.appendChild(wrapper);
      return input;
    },
    recordLabel: function (record, fallback) {
      if (record) {
        for (var key of ["title", "name"]) {
          if (typeof record[key] === "string" && record[key].trim()) return record[key].trim();
        }
      }
      return fallback;
    },
    workspaceLeft: function () {
      var shell = document.querySelector(".workspace-shell");
      return shell && getComputedStyle(shell).position === "fixed" ? shell.getBoundingClientRect().right : 0;
    },
    overlaySpace: function (node) {
      var host = node.offsetParent;
      if (!host) return {left: 0, top: 0, bounds: null};
      var rect = host.getBoundingClientRect();
      var left = rect.left + host.clientLeft, top = rect.top + host.clientTop;
      return {left: left - host.scrollLeft, top: top - host.scrollTop,
        bounds: {left: left, top: top, right: left + host.clientWidth, bottom: top + host.clientHeight}};
    },
    placeOverlay: function (node, left, top, space) {
      space = space || this.overlaySpace(node);
      node.style.left = (left - space.left) + "px";
      node.style.top = (top - space.top) + "px";
    },
    placeClampedOverlay: function (node, left, top, options) {
      var opts = options || {};
      var gutter = typeof opts.gutter === "number" ? opts.gutter : 8;
      var bounds = opts.bounds || node.getBoundingClientRect();
      var space = opts.space || this.overlaySpace(node);
      var minLeft = this.workspaceLeft() + gutter;
      var maxLeft = Math.max(gutter, window.innerWidth - bounds.width - gutter);
      var maxTop = Math.max(gutter, window.innerHeight - bounds.height - gutter);
      this.placeOverlay(
        node,
        Math.min(maxLeft, Math.max(minLeft, left)),
        Math.max(gutter, Math.min(maxTop, top)),
        space
      );
    },
    // Keep floating overlays hidden with transitions suppressed while computing
    // viewport coordinates so the first painted frame never flashes at (0, 0).
    measureOverlay: function (node, fn) {
      var prevVisibility = node.style.visibility;
      var prevTransition = node.style.transition;
      node.style.transition = "none";
      node.style.visibility = "hidden";
      try {
        return fn();
      } finally {
        node.style.visibility = prevVisibility;
        void node.offsetWidth;
        node.style.transition = prevTransition;
      }
    },
    mount: function (host, vnode) {
      if (!host.__lixityMounted) {
        host.replaceChildren();
        host.__lixityMounted = true;
      }
      preact.render(vnode, host);
    },
    unmount: function (host) {
      host.replaceChildren();
      preact.render(null, host);
      host.__lixityMounted = false;
    },
    renderTagSuggestions: function (hostOrId, entries, headingLabel) {
      var host = typeof hostOrId === "string" ? document.getElementById(hostOrId) : hostOrId;
      if (!host) return;
      var inputId = host.getAttribute("data-tag-suggestions-for") || "";
      var normalized = (entries || []).map(function (entry) {
        if (typeof entry === "string") return { value: entry.trim(), label: entry.trim() };
        return {
          value: String((entry && entry.value) || "").trim(),
          label: String((entry && (entry.label || entry.value)) || "").trim()
        };
      }).filter(function (item) { return Boolean(item.value); });
      var seen = Object.create(null);
      var unique = [];
      normalized.forEach(function (item) {
        if (!seen[item.value]) { seen[item.value] = true; unique.push(item); }
      });
      if (!unique.length) {
        host.hidden = true;
        host.replaceChildren();
        return;
      }
      var frag = document.createDocumentFragment();
      if (headingLabel) {
        var note = document.createElement("span");
        note.className = "ctl-note";
        note.textContent = headingLabel;
        frag.appendChild(note);
      }
      unique.forEach(function (item) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "ctl ctl-sm";
        btn.setAttribute("data-tag-pick", item.value);
        if (inputId) btn.setAttribute("data-tag-target", inputId);
        btn.setAttribute("aria-pressed", "false");
        btn.textContent = item.label;
        frag.appendChild(btn);
      });
      host.replaceChildren(frag);
      host.hidden = false;
      var targetInput = inputId ? document.getElementById(inputId) : null;
      if (targetInput) this.syncTagChips(targetInput);
    },
    syncTagChips: function (inputEl) {
      if (!inputEl || !inputEl.id) return;
      var values = String(inputEl.value || "").split(",").map(function (s) { return s.trim(); }).filter(Boolean);
      document.querySelectorAll('[data-tag-suggestions-for="' + inputEl.id + '"] [data-tag-pick]').forEach(function (btn) {
        var active = values.indexOf(btn.getAttribute("data-tag-pick")) !== -1;
        btn.classList.toggle("active", active);
        btn.setAttribute("aria-pressed", String(active));
      });
    },
    appendMarkdownBlock: function (existing, block) {
      if (!existing || /\n\r?\n$/.test(existing)) return existing + block;
      return existing + (existing.endsWith("\n") ? "\n" : "\n\n") + block;
    },
    syncEmptySelect: function (selectOrId) {
      var select = typeof selectOrId === "string" ? document.getElementById(selectOrId) : selectOrId;
      if (!select) return;
      var hintId = select.getAttribute("data-empty-hint");
      var hint = hintId ? document.getElementById(hintId) : null;
      if (!hint) return;
      var empty = select.options.length === 0;
      hint.hidden = !empty;
      select.hidden = empty;
    },
  };

  (function initLixityFormHelpers() {
    document.addEventListener("click", function (event) {
      var tplBtn = event.target.closest("[data-template-target]");
      if (tplBtn) {
        var target = document.getElementById(tplBtn.getAttribute("data-template-target") || "");
        var body = tplBtn.getAttribute("data-template-body") || "";
        if (target && body) {
          target.value = window.LixityComponents.appendMarkdownBlock(target.value, body);
          target.dispatchEvent(new Event("input", {bubbles: true}));
          target.focus();
        }
        var tagTargetId = tplBtn.getAttribute("data-template-tag-target");
        var tagVal = tplBtn.getAttribute("data-template-tag");
        if (tagTargetId && tagVal) {
          var tagInput = document.getElementById(tagTargetId);
          if (tagInput) {
            var parts = tagInput.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
            if (parts.indexOf(tagVal) === -1) parts.push(tagVal);
            tagInput.value = parts.join(", ");
            window.LixityComponents.syncTagChips(tagInput);
          }
        }
        return;
      }

      var pickBtn = event.target.closest("[data-tag-pick]");
      if (pickBtn) {
        var picked = pickBtn.getAttribute("data-tag-pick");
        var input = document.getElementById(pickBtn.getAttribute("data-tag-target") || "");
        if (picked && input) {
          var current = input.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
          var idx = current.indexOf(picked);
          if (idx === -1) current.push(picked);
          else current.splice(idx, 1);
          input.value = current.join(", ");
          window.LixityComponents.syncTagChips(input);
          input.focus();
        }
      }
    });

    document.addEventListener("input", function (event) {
      var input = event.target.closest('[data-tag-input="true"]');
      if (input) window.LixityComponents.syncTagChips(input);
    });
  })();

  // Central distraction-free chrome controller (Headroom scroll-direction + idle timeout).
  // Anchors auto-hide behavior across reader, editor, saved-revision reader, and teleprompter
  // toolbars without shifting document layout or breaking keyboard focus (:focus-within).
  (function initLixityChrome() {
    var CHROME_SELECTOR = SHARED_CHROME_SELECTOR;
    var IDLE_MS = 3500;
    var DOWN_DELTA_THRESHOLD = 36;
    var UP_DELTA_THRESHOLD = -16;
    var TOP_PIN_THRESHOLD = 64;
    var TOP_HOVER_ZONE = 72;

    var hidden = false;
    var idleTimer = 0;
    var userScrollUntil = 0;
    var accumDelta = 0;
    var lastScrollTops = new WeakMap();

    function isPrimaryScrollTarget(target) {
      if (!target || target === document || target === document.documentElement || target === document.body) {
        return true;
      }
      return Boolean(
        target.nodeType === 1 &&
        target.matches(".teleprompter-scroll-pane")
      );
    }

    function getScrollTop(target) {
      if (!target || target === document || target === document.documentElement || target === document.body) {
        return window.scrollY || document.documentElement.scrollTop || 0;
      }
      return target.scrollTop || 0;
    }

    function getActiveScrollDepth() {
      var telePane = document.querySelector("#teleprompter-modal:not([hidden]) .teleprompter-scroll-pane");
      if (telePane) return telePane.scrollTop || 0;
      return window.scrollY || document.documentElement.scrollTop || 0;
    }

    function shouldHoldVisible() {
      if (!document.body) return true;
      // Save state and the way back to the reader must stay in view while writing.
      if (document.body.matches('.manuscript-writing[data-workspace-view="analysis"]:not(.teleprompter-open)')) return true;
      // Reviewing measurements requires the metric picker and the way back
      // to the text even after the pointer and keyboard leave the toolbar.
      if (document.body.matches(
        '.manuscript-reading.workbench-analysis[data-workspace-view="analysis"]' +
        ":not(.reader-focus, .manuscript-writing, .teleprompter-open)"
      )) return true;
      if (document.documentElement.style.fontSize === "200%" || window.innerHeight <= 500) return true;
      var active = document.activeElement;
      if (active && active !== document.body && active.closest && active.closest(CHROME_SELECTOR)) {
        return true;
      }
      if (document.querySelector(".reader-settings[open], #manuscript-versions[open]")) return true;
      if (Array.from(document.querySelectorAll(".passage-jump-bar:not([hidden])")).some(function (bar) {
        return bar.getClientRects().length > 0;
      })) return true;
      var ctxMenu = document.getElementById("manuscript-context-menu");
      if (ctxMenu && !ctxMenu.hidden) return true;
      var selTools = document.getElementById("manuscript-selection-tools");
      if (selTools && !selTools.hidden) return true;
      var search = document.getElementById("text-search");
      if (search && (document.activeElement === search || search.value.trim().length > 0)) return true;
      if (document.body.classList.contains("text-search-active")) return true;
      var saveStatus = document.querySelector("#manuscript-save-status");
      if (saveStatus && (saveStatus.dataset.state === "conflict" || saveStatus.dataset.state === "error")) {
        return true;
      }
      var recovery = document.querySelector("#manuscript-recovery");
      if (recovery && recovery.value) return true;
      return false;
    }

    function canAutoHideByIdle() {
      if (!document.body || shouldHoldVisible()) return false;
      if (document.body.classList.contains("reader-focus")) return true;
      if (document.querySelector("#teleprompter-modal:not([hidden])")) return true;
      if (
        document.body.classList.contains("manuscript-reading") &&
        !document.body.classList.contains("workbench-overview") &&
        getActiveScrollDepth() > TOP_PIN_THRESHOLD
      ) {
        return true;
      }
      return false;
    }

    function applyState(nextHidden) {
      if (hidden === nextHidden) return;
      hidden = nextHidden;
      if (document.body) {
        document.body.classList.toggle("chrome-autohidden", hidden);
      }
    }

    function scheduleIdle() {
      clearTimeout(idleTimer);
      idleTimer = setTimeout(function () {
        if (canAutoHideByIdle()) {
          applyState(true);
        }
      }, IDLE_MS);
    }

    function show() {
      accumDelta = 0;
      applyState(false);
      scheduleIdle();
    }

    function hide() {
      if (!hidden && !shouldHoldVisible()) {
        applyState(true);
      }
    }

    function markUserScrollGesture(event) {
      if (event && event.type === "wheel" && typeof event.deltaY === "number") {
        userScrollUntil = performance.now() + 450;
        if (event.deltaY < -6) {
          show();
        }
      } else {
        userScrollUntil = performance.now() + 450;
      }
    }

    function handleScroll(event) {
      var target = event ? event.target : document;
      if (!isPrimaryScrollTarget(target)) return;
      var key = target === document || target === document.documentElement || target === document.body
        ? document
        : target;
      var currentTop = getScrollTop(target);
      var prevTop = lastScrollTops.has(key) ? lastScrollTops.get(key) : (key === document ? 0 : currentTop);
      var delta = currentTop - prevTop;
      lastScrollTops.set(key, currentTop);

      if (Math.abs(delta) < 1) return;
      if (currentTop <= TOP_PIN_THRESHOLD) {
        show();
        return;
      }
      var isInteractiveScroll =
        performance.now() <= userScrollUntil ||
        (target && target.nodeType === 1 && target.matches(".teleprompter-scroll-pane"));
      if (!isInteractiveScroll) {
        scheduleIdle();
        return;
      }
      if ((delta > 0 && accumDelta < 0) || (delta < 0 && accumDelta > 0)) {
        accumDelta = 0;
      }
      accumDelta += delta;
      if (accumDelta >= DOWN_DELTA_THRESHOLD && currentTop > TOP_PIN_THRESHOLD) {
        hide();
      } else if (accumDelta <= UP_DELTA_THRESHOLD) {
        show();
      }
    }

    if (typeof document !== "undefined") {
      window.addEventListener("wheel", markUserScrollGesture, { passive: true });
      window.addEventListener("touchmove", markUserScrollGesture, { passive: true });
      document.addEventListener("scroll", handleScroll, { capture: true, passive: true });
      document.addEventListener("pointermove", function (event) {
        var nearTop = typeof event.clientY === "number" && event.clientY <= TOP_HOVER_ZONE;
        var inBar = event.target && event.target.closest && event.target.closest(CHROME_SELECTOR);
        if (hidden && nearTop && !inBar) {
          // Keep the compact Sections link under the pointer as it approaches
          // through the reveal zone. Scrolling up still restores the ribbon.
          var dossier = event.target?.closest?.(".research-tab-pane .research-dossier-layout");
          var sections = dossier?.querySelector("[data-section-location]")?.getBoundingClientRect();
          if (sections?.height && sections.top <= TOP_HOVER_ZONE) return;
        }
        if (nearTop || inBar) {
          show();
        }
      }, { passive: true });
      document.addEventListener("pointerdown", function (event) {
        if (event.target && event.target.closest && event.target.closest(CHROME_SELECTOR)) {
          show();
        } else if (
          hidden &&
          event.target && event.target.closest &&
          event.target.closest("#chapters")
        ) {
          show();
        } else {
          scheduleIdle();
        }
      }, { passive: true });
      document.addEventListener("focusin", function (event) {
        if (event.target && event.target.closest && event.target.closest(CHROME_SELECTOR)) {
          show();
        }
      });
      document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" || event.key === "Alt" || event.key === "F6" || (event.ctrlKey || event.metaKey)) {
          show();
        } else {
          scheduleIdle();
        }
      }, true);
      document.addEventListener("lixity:viewchange", show);
      document.addEventListener("lixity:workbench-change", show);
      scheduleIdle();
    }

    window.LixityChrome = {
      show: show,
      reveal: show,
      hide: hide,
      isHidden: function () { return hidden; },
      resetTimer: scheduleIdle,
      refresh: function () { if (hidden && shouldHoldVisible()) applyState(false); }
    };
  })();

  // Shared Project/Pane jump ribbon handler: keeps hidden targets synchronized,
  // collapses labels to icon-only cleanly when text overflows horizontally,
  // scales scroll-margin-top with ribbon geometry, opens collapsed <details>,
  // and moves keyboard focus cleanly without shifting prose.
  (function initPaneRibbons() {
    if (typeof document === "undefined") return;
    var observed = new WeakSet();

    function syncRibbonDensity(targetRibbon) {
      var list = targetRibbon ? [targetRibbon] : Array.from(document.querySelectorAll(".pane-ribbon, .research-pane-navigation"));
      var maxHeight = 0;
      list.forEach(function (ribbon) {
        if (!ribbon || !ribbon.isConnected) return;
        if (typeof ResizeObserver === "function" && !observed.has(ribbon)) {
          observed.add(ribbon);
          new ResizeObserver(function () { syncRibbonDensity(ribbon); }).observe(ribbon);
        }
        if (ribbon.offsetParent === null) return;
        delete ribbon.dataset.ribbonCompact;
        delete ribbon.dataset.ribbonWrap;
        if (ribbon.scrollWidth > ribbon.clientWidth + 1) {
          ribbon.dataset.ribbonCompact = "true";
          if (ribbon.scrollWidth > ribbon.clientWidth + 1) {
            ribbon.dataset.ribbonWrap = "true";
          }
        }
        maxHeight = Math.max(maxHeight, ribbon.getBoundingClientRect().height || 0);
      });
      if (maxHeight > 0 && document.documentElement) {
        document.documentElement.style.setProperty("--pane-ribbon-height", Math.ceil(maxHeight) + "px");
      }
    }

    function syncRibbons() {
      document.querySelectorAll(".pane-ribbon").forEach(function (ribbon) {
        ribbon.querySelectorAll("[data-ribbon-target]").forEach(function (btn) {
          var sel = btn.getAttribute("data-ribbon-target");
          if (!sel || sel === "#controls") {
            btn.hidden = false;
            return;
          }
          var target = document.querySelector(sel);
          if (target) target.setAttribute("data-ribbon-section", "");
          btn.hidden = !target || target.hidden;
        });
      });
      syncRibbonDensity();
    }

    window.LixityRibbonDensity = { sync: syncRibbonDensity };

    document.addEventListener("click", function (event) {
      var btn = event.target && event.target.closest ? event.target.closest(".pane-ribbon [data-ribbon-target]") : null;
      if (!btn) return;
      var ribbon = btn.closest(".pane-ribbon");
      var sel = btn.getAttribute("data-ribbon-target");
      var target = sel ? document.querySelector(sel) : null;
      if (!target) return;
      if (window.LixityChrome && typeof window.LixityChrome.show === "function") {
        window.LixityChrome.show();
      }
      if (target.tagName === "DETAILS") target.open = true;
      if (ribbon) {
        ribbon.querySelectorAll("[aria-current='location']").forEach(function (b) {
          b.removeAttribute("aria-current");
        });
        if (sel !== "#controls") btn.setAttribute("aria-current", "location");
        var ribbonHeight = ribbon.getBoundingClientRect().height || 0;
        if (ribbonHeight > 0 && document.documentElement) {
          document.documentElement.style.setProperty("--pane-ribbon-height", Math.ceil(ribbonHeight) + "px");
        }
      }
      window.LixityComponents.scrollIntoViewSafe(target, { behavior: "smooth", block: "start", inline: "nearest" });
      var focusTarget = sel === "#controls"
        ? target.querySelector(":scope > h2, :scope > summary") || target
        : target.querySelector(":scope > summary, :scope > legend, :scope > h2, :scope > h3, :scope > h4, [tabindex='-1']") || target;
      if (focusTarget) {
        if (!focusTarget.hasAttribute("tabindex") && !focusTarget.matches("a, button, input, select, textarea, summary")) {
          focusTarget.setAttribute("tabindex", "-1");
        }
        focusTarget.focus({ preventScroll: true });
      }
    });

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", syncRibbons);
    } else {
      syncRibbons();
    }
    window.addEventListener("resize", syncRibbons);
    document.addEventListener("lixity:viewchange", function () {
      window.requestAnimationFrame(syncRibbons);
    });
    document.addEventListener("lixity:workbench-change", function () {
      window.requestAnimationFrame(syncRibbons);
    });
  })();
})();
