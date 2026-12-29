// Research workspace: markdown, mermaid and dossier rendering.
// Split of the former research.js; _JS_FILES concatenates the parts in
// the original order, so load-time behaviour is unchanged.
function renderMermaidSvg(escapedCode) {
  return '<figure class="research-diagram-wrap" data-research-diagram>' +
    '<p class="ctl-status loading research-diagram-loading" role="status">' + escapeHtml(uiLabel("research_details_loading")) + '</p>' +
    '<div class="research-diagram-canvas" aria-busy="true" tabindex="0" role="region" aria-label="' + escapeHtml(uiLabel("diagram_viewport")) + '"></div>' +
    '<p class="ctl-note research-diagram-note" hidden>' + escapeHtml(uiLabel("diagram_viewport")) + '</p>' +
    '<button type="button" class="ctl" data-diagram-enlarge hidden>' + escapeHtml(uiLabel("diagram_enlarge")) + '</button>' +
    '<details class="research-diagram-source"><summary>' + escapeHtml(uiLabel("research_diagram_source")) +
    '</summary><pre class="language-mermaid"><code>' + escapedCode.trim() + '</code></pre></details></figure>';
}

// Mermaid owns syntax and layout. Render only visible diagrams, retaining their
// inert source on failure; never execute diagram click bindings or load images.
(function () {
  var sequence = 0;
  var nonce = document.currentScript && document.currentScript.nonce;
  var libraryPromise = null;
  async function loadRenderer() {
    if (window.mermaid) return window.mermaid;
    var bundled = document.getElementById("research-diagram-library");
    if (!bundled) throw new Error("Diagram library unavailable");
    var script = document.createElement("script");
    if (nonce) script.nonce = nonce;
    try {
      if (bundled.dataset.src) {
        script.src = bundled.dataset.src;
        await new Promise(function(resolve, reject) {
          script.onload = resolve;
          script.onerror = function() { reject(new Error("Diagram library unavailable")); };
          document.head.appendChild(script);
        });
      } else {
        script.textContent = JSON.parse(bundled.textContent);
        document.head.appendChild(script);
      }
    } finally { script.remove(); }
    var library = window.mermaid;
    if (!library) throw new Error("Diagram library unavailable");
    library.initialize({
      startOnLoad: false, securityLevel: "strict", suppressErrorRendering: true,
      theme: "base", themeVariables: {primaryColor: "#eef4f8", primaryBorderColor: "#35516b",
        primaryTextColor: "#1f2d3a", lineColor: "#53697b", secondaryColor: "#f8fafc",
        tertiaryColor: "#f1f5f9", clusterBkg: "#f4f7fa", clusterBorder: "#bac9d6"},
      maxTextSize: 50000, maxEdges: 500, htmlLabels: false,
      flowchart: {useMaxWidth: true},
      secure: ["secure", "securityLevel", "startOnLoad", "maxTextSize", "maxEdges", "suppressErrorRendering", "htmlLabels", "flowchart", "theme", "themeVariables"],
    });
    bundled.remove();
    return library;
  }
  function renderer() {
    if (!libraryPromise) libraryPromise = loadRenderer().catch(function(error) {
      libraryPromise = null;
      throw error;
    });
    return libraryPromise;
  }
  async function render(host) {
    if (host.dataset.diagramState || !host.isConnected) return;
    host.dataset.diagramState = "pending";
    host.querySelector(".research-diagram-loading").hidden = false;
    var canvas = host.querySelector(".research-diagram-canvas");
    var code = host.querySelector("code").textContent;
    var header = code.split("\n").find(function(line) { return line.trim() && !/^\s*%%/.test(line); }) || "";
    var restricted = false;
    try {
      // Rendering itself creates temporary DOM. Reject resource-bearing and
      // configurable syntax before calling Mermaid, not only after its output.
      restricted = !/^(?:graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|gantt|journey|pie|timeline|gitGraph|quadrantChart|requirementDiagram|xychart(?:-beta)?)\b/i.test(header.trim()) ||
        /%%\s*\{|@\s*\{|!\[|<(?:img|image|svg|iframe|foreignObject|script|style)\b/i.test(code) ||
        /(?:^|[;\r\n])\s*(?:classDef|style|linkStyle|click|links?)\b/i.test(code);
      if (restricted) throw new Error("Disabled diagram features");
      if (code.length > 50000) throw new Error("Diagram size limit");
      var library = await renderer();
      var result = await library.render("lixity-diagram-" + (++sequence), code);
      if (!host.isConnected) { delete host.dataset.diagramState; return; }
      var parsed = new DOMParser().parseFromString(result.svg, "image/svg+xml");
      var svg = parsed.documentElement;
      if (svg.localName !== "svg") throw new Error("Invalid diagram output");
      svg.querySelectorAll("script, foreignObject, image").forEach(function(node) { node.remove(); });
      svg.querySelectorAll("*").forEach(function(node) {
        Array.from(node.attributes).forEach(function(attribute) {
          if (/^on/i.test(attribute.name) || (/href$/i.test(attribute.name) && !attribute.value.startsWith("#")))
            node.removeAttribute(attribute.name);
        });
      });
      svg.classList.add("research-diagram");
      // Preserve Mermaid's layout and label size; the canvas scrolls when the
      // intrinsic diagram is wider than the dossier, instead of shrinking it.
      var box = svg.viewBox.baseVal;
      if (box.width > 0 && box.height > 0) {
        svg.setAttribute("width", box.width);
        svg.setAttribute("height", box.height);
      }
      svg.setAttribute("role", "img");
      if (!svg.hasAttribute("aria-label") && !svg.hasAttribute("aria-labelledby")) svg.setAttribute("aria-label", uiLabel("research_diagram_source"));
      svg.querySelectorAll(".node").forEach(function(node) { node.classList.add("rd-node"); });
      canvas.replaceChildren(document.importNode(svg, true));
      host.querySelector(".research-diagram-note").hidden = false;
      host.querySelector("[data-diagram-enlarge]").hidden = false;
      host.dataset.diagramState = "ready";
    } catch (_) {
      canvas.textContent = uiLabel(restricted ? "diagram_restricted" : "diagram_failed");
      host.querySelector("details").open = true;
      host.dataset.diagramState = "failed";
    } finally {
      canvas.setAttribute("aria-busy", "false");
      host.querySelector(".research-diagram-loading").hidden = true;
    }
  }
  var visible = "IntersectionObserver" in window ? new IntersectionObserver(function(entries) {
    entries.forEach(function(entry) { if (entry.isIntersecting) { visible.unobserve(entry.target); render(entry.target); } });
  }, {rootMargin: "150px"}) : null;
  function observe(root, removed) {
    if (!(root instanceof Element)) return;
    var hosts = root.matches("[data-research-diagram]") ? [root] : root.querySelectorAll("[data-research-diagram]");
    hosts.forEach(function(host) {
      if (removed) { if (visible) visible.unobserve(host); }
      else if (!host.dataset.diagramState) { if (visible) visible.observe(host); else render(host); }
    });
  }
  new MutationObserver(function(records) { records.forEach(function(record) {
    record.removedNodes.forEach(function(node) { observe(node, true); });
    record.addedNodes.forEach(function(node) { observe(node, false); });
  }); })
    .observe(document.body, {childList: true, subtree: true});
  observe(document.body);
  document.addEventListener("click", function(event) {
    var button = event.target.closest("[data-diagram-enlarge]");
    if (!button || !window.LixityResearchMedia) return;
    var host = button.closest("[data-research-diagram]"), svg = host.querySelector("svg");
    if (!svg) return;
    var clone = svg.cloneNode(true), box = svg.viewBox.baseVal;
    clone.setAttribute("width", Math.max(1, box.width));
    clone.setAttribute("height", Math.max(1, box.height));
    var url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], {type: "image/svg+xml"}));
    var opened = window.LixityResearchMedia.open([{src: url, width: Math.max(1, box.width), height: Math.max(1, box.height),
      alt: svg.getAttribute("aria-label") || uiLabel("diagram_enlarge"), caption: uiLabel("research_diagram_source")}], 0, button,
      function() { URL.revokeObjectURL(url); });
    if (!opened) URL.revokeObjectURL(url);
  });
})();

function formatMathFormula(latex, isDisplay, isInner) {
  if (!latex) return "";
  var raw = latex.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'");
  // Only formatter-generated tags may become HTML.
  var math = raw.replace(/</g, "&lt;").replace(/>/g, "&gt;");

  var tagTokens = [], tagPrefix = "@@@LIXITYMATHTOKEN";
  function stash(html) {
    var tok = tagPrefix + tagTokens.length + "END@@@";
    tagTokens.push(html);
    return tok;
  }

  // Helper: extract balanced braces { ... } starting at index
  function extractBalanced(str, startIdx, openCh, closeCh) {
    if (str[startIdx] !== openCh) return null;
    var depth = 1;
    for (var i = startIdx + 1; i < str.length; i++) {
      if (str[i] === openCh) depth++;
      else if (str[i] === closeCh) {
        depth--;
        if (depth === 0) return { content: str.slice(startIdx + 1, i), endIndex: i };
      }
    }
    return null;
  }

  // Environments: matrix, pmatrix, bmatrix, vmatrix, cases, aligned
  math = math.replace(/\\begin\{(matrix|pmatrix|bmatrix|vmatrix|aligned|cases)\}([\s\S]*?)\\end\{\1\}/g, function(_, env, body) {
    var rows = body.trim().split(/\\\\|\n/).map(function(r) { return r.trim(); }).filter(Boolean);
    var openBrack = env === "pmatrix" ? "(" : env === "bmatrix" ? "[" : env === "vmatrix" ? "|" : env === "cases" ? "{" : "";
    var closeBrack = env === "pmatrix" ? ")" : env === "bmatrix" ? "]" : env === "vmatrix" ? "|" : env === "cases" ? "" : "";
    var tableRows = rows.map(function(row) {
      var cells = row.split(/&(?!lt;|gt;)/).map(function(c) {
        return '<td class="math-cell">' + formatMathFormula(c.trim(), false, true) + '</td>';
      }).join("");
      return '<tr>' + cells + '</tr>';
    }).join("");
    var matrixHtml = '<span class="math-matrix-wrap' + (openBrack ? ' math-delimited' : '') + '">' +
      (openBrack ? '<span class="math-delim">' + openBrack + '</span>' : '') +
      '<table class="math-matrix"><tbody>' + tableRows + '</tbody></table>' +
      (closeBrack ? '<span class="math-delim">' + closeBrack + '</span>' : '') +
      '</span>';
    return stash(matrixHtml);
  });

  // Balanced fractions: \frac{...}{...} and \dfrac{...}{...}
  for (var fIter = 0; fIter < 8; fIter++) {
    var fMatch = /\\(?:d)?frac(?=\{)/.exec(math);
    if (!fMatch) break;
    var nStart = fMatch.index + fMatch[0].length;
    var num = extractBalanced(math, nStart, "{", "}");
    if (!num) break;
    var dStart = num.endIndex + 1;
    while (dStart < math.length && /\s/.test(math[dStart])) dStart++;
    var den = extractBalanced(math, dStart, "{", "}");
    if (!den) break;
    var numHtml = formatMathFormula(num.content, false, true);
    var denHtml = formatMathFormula(den.content, false, true);
    var fracHtml = '<span class="math-frac"><span class="math-num">' + numHtml + '</span><span class="math-denom">' + denHtml + '</span></span>';
    math = math.slice(0, fMatch.index) + stash(fracHtml) + math.slice(den.endIndex + 1);
  }

  // Roots: \sqrt[n]{x} or \sqrt{x}
  for (var rIter = 0; rIter < 6; rIter++) {
    var rMatch = /\\sqrt(?:\[([^\]]+)\])?(?=\{)/.exec(math);
    if (!rMatch) break;
    var rStart = rMatch.index + rMatch[0].length;
    var rad = extractBalanced(math, rStart, "{", "}");
    if (!rad) break;
    var radHtml = formatMathFormula(rad.content, false, true);
    var rootHtml = rMatch[1] ? '<sup class="math-root">' + formatMathFormula(rMatch[1], false, true) + '</sup>' : '';
    var sqrtHtml = '<span class="math-sqrt">' + rootHtml + '<span class="math-surd">√</span><span class="math-radicand">' + radHtml + '</span></span>';
    math = math.slice(0, rMatch.index) + stash(sqrtHtml) + math.slice(rad.endIndex + 1);
  }

  // Styles & fonts
  math = math.replace(/\\(?:text|mathrm|operatorname)\{([^{}]+)\}/g, function(_, text) {
    return stash('<span class="math-text">' + text + '</span>');
  });
  math = math.replace(/\\mathbf\{([^{}]+)\}/g, function(_, text) {
    return stash('<strong>' + text + '</strong>');
  });
  math = math.replace(/\\mathit\{([^{}]+)\}/g, function(_, text) {
    return stash('<em>' + text + '</em>');
  });
  math = math.replace(/\\mathbb\{([^{}]+)\}/g, function(_, char) {
    var bbMap = {R:"ℝ", N:"ℕ", Z:"ℤ", Q:"ℚ", C:"ℂ", P:"ℙ", E:"𝔼", H:"ℍ"};
    return bbMap[char] || char;
  });
  math = math.replace(/\\mathcal\{([^{}]+)\}/g, function(_, char) {
    return stash('<span class="math-cal" style="font-family:serif;font-style:italic;">' + char + '</span>');
  });
  math = math.replace(/\\underline\{([^{}]+)\}/g, function(_, text) {
    return stash('<u>' + text + '</u>');
  });

  // Greek alphabet
  var greekMap = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "varpi": "ϖ",
    "rho": "ρ", "varrho": "ϱ", "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ",
    "phi": "φ", "varphi": "ϕ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
    "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω"
  };
  math = math.replace(/\\(alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|varpi|rho|varrho|sigma|varsigma|tau|upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Upsilon|Phi|Psi|Omega)\b/g, function(_, g) {
    return greekMap[g] || g;
  });

  // Operators & symbols
  var opMap = {
    "sum": "∑", "prod": "∏", "coprod": "∐", "int": "∫", "oint": "∮", "iint": "∬", "iiint": "∭",
    "times": "×", "cdot": "·", "pm": "±", "mp": "∓", "div": "÷", "ast": "∗", "star": "★",
    "approx": "≈", "sim": "∼", "simeq": "≃", "cong": "≅", "equiv": "≡", "ne": "≠", "neq": "≠",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ll": "≪", "gg": "≫",
    "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "supset": "⊃", "subseteq": "⊆", "supseteq": "⊇",
    "cap": "∩", "cup": "∪", "setminus": "∖", "emptyset": "∅",
    "to": "→", "rightarrow": "→", "leftarrow": "←", "leftrightarrow": "↔",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "mapsto": "↦",
    "partial": "∂", "nabla": "∇", "infty": "∞", "forall": "∀", "exists": "∃", "nexists": "∄", "neg": "¬",
    "dots": "…", "ldots": "…", "cdots": "⋯", "vdots": "⋮", "ddots": "⋱"
  };
  math = math.replace(/\\(sum|prod|coprod|int|oint|iint|iiint|times|cdot|pm|mp|div|ast|star|approx|sim|simeq|cong|equiv|ne|neq|le|leq|ge|geq|ll|gg|in|notin|ni|subset|supset|subseteq|supseteq|cap|cup|setminus|emptyset|to|rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|Leftrightarrow|mapsto|partial|nabla|infty|forall|exists|nexists|neg|dots|ldots|cdots|vdots|ddots)\b/g, function(_, op) {
    return opMap[op] || op;
  });

  // Standard math functions
  math = math.replace(/\\(sin|cos|tan|arcsin|arccos|arctan|sinh|cosh|tanh|ln|log|exp|min|max|lim|sup|inf|det|gcd|deg|dim|ker|hom|arg|Pr)\b/g, function(_, fn) {
    return stash('<span class="math-func">' + fn + '</span>');
  });

  // Spacing & delimiters
  math = math.replace(/\\quad/g, " &emsp; ");
  math = math.replace(/\\qquad/g, " &emsp;&emsp; ");
  math = math.replace(/\\[,;:!]/g, " ");
  math = math.replace(/\\([#$%&_{}])/g, "$1");
  math = math.replace(/\\left\(/g, "(").replace(/\\right\)/g, ")");
  math = math.replace(/\\left\[/g, "[").replace(/\\right\]/g, "]");
  math = math.replace(/\\left\\\{/g, "{").replace(/\\right\\\}/g, "}");
  math = math.replace(/\\left\|/g, "|").replace(/\\right\|/g, "|");
  math = math.replace(/\\langle/g, "⟨").replace(/\\rangle/g, "⟩");
  math = math.replace(/\\lceil/g, "⌈").replace(/\\rceil/g, "⌉");
  math = math.replace(/\\lfloor/g, "⌊").replace(/\\rfloor/g, "⌋");

  // Balanced exponents and subscripts: ^{...} and _{...}
  for (var sIter = 0; sIter < 10; sIter++) {
    var subMatch = /_\{/.exec(math);
    var supMatch = /\^\{/.exec(math);
    if (!subMatch && !supMatch) break;
    if (subMatch && (!supMatch || subMatch.index < supMatch.index)) {
      var sObj = extractBalanced(math, subMatch.index + 1, "{", "}");
      if (sObj) {
        math = math.slice(0, subMatch.index) + stash('<sub>' + formatMathFormula(sObj.content, false, true) + '</sub>') + math.slice(sObj.endIndex + 1);
        continue;
      }
    }
    if (supMatch) {
      var pObj = extractBalanced(math, supMatch.index + 1, "{", "}");
      if (pObj) {
        math = math.slice(0, supMatch.index) + stash('<sup>' + formatMathFormula(pObj.content, false, true) + '</sup>') + math.slice(pObj.endIndex + 1);
        continue;
      }
    }
    break;
  }
  // Single char exponents and subscripts
  math = math.replace(/\^([0-9a-zA-Zα-ωΑ-Ω+-])/g, "<sup>$1</sup>");
  math = math.replace(/_([0-9a-zA-Zα-ωΑ-Ω+-])/g, "<sub>$1</sub>");

  // Single variable italicization
  math = math.replace(/<[^>]+>/g, stash);
  math = math.replace(/</g, "&lt;").replace(/>/g, "&gt;");
  math = math.replace(/\b([a-zA-Z])\b/g, "<i>$1</i>");

  // Restore stashed tokens in reverse (and loop if tokens were nested)
  for (var pass = 0; pass < 3; pass++) {
    for (var t = tagTokens.length - 1; t >= 0; t--) {
      var tok = tagPrefix + t + "END@@@";
      if (math.includes(tok)) {
        math = math.split(tok).join(tagTokens[t]);
      }
    }
  }

  if (isInner) return math;

  var cls = isDisplay ? "math-display" : "math-inline";
  var tag = isDisplay ? "div" : "span";
  return '<' + tag + ' class="' + cls + '" role="math" aria-label="' + escapeHtml(latex).replace(/"/g, '&quot;') + '">' + math + '</' + tag + '>';
}

function renderAlertBox(type, content, inlineParser, folded, titleOverride) {
  var alertType = type.toUpperCase();
  var typeLower = alertType.toLowerCase();
  var lang = (window.LixitySite && window.LixitySite.language) || (document.documentElement.lang || "en").split("-")[0] || "en";
  var titleKey = "alert_title_" + typeLower;
  var localizedTitle = typeof uiLabel === "function" ? uiLabel(titleKey) : titleKey;
  var defaultTitle = localizedTitle && localizedTitle !== titleKey ? localizedTitle : alertType;
  void lang;

  var iconKey = {
    NOTE: "info", INFO: "info", TIP: "lightbulb", IMPORTANT: "alert-circle",
    WARNING: "triangle-alert", CAUTION: "shield-alert", SUCCESS: "check-circle",
    QUESTION: "help-circle", FAQ: "help-circle", QUOTE: "quote", BUG: "bug", EXAMPLE: "list"
  }[alertType] || "info";

  var icon = "";
  if (window.LixityIcons && window.LixityIcons.has(iconKey)) {
    icon = window.LixityIcons.svg(iconKey, { className: "markdown-alert-icon", size: 16 });
  } else {
    var defaultIcons = {
      NOTE: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8Zm8-6.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM6.5 7.75A.75.75 0 0 1 7.25 7h1a.75.75 0 0 1 .75.75v2.75h.25a.75.75 0 0 1 0 1.5h-2a.75.75 0 0 1 0-1.5h.25v-2h-.25a.75.75 0 0 1-.75-.75ZM8 6a1 1 0 1 1 0-2 1 1 0 0 1 0 2Z"/></svg>',
      TIP: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M8 1.5c-2.36 0-4.25 1.9-4.25 4.25 0 1.45.71 2.73 1.8 3.52.4.29.65.74.65 1.23v.5a.75.75 0 0 0 .75.75h2.1a.75.75 0 0 0 .75-.75v-.5c0-.49.25-.94.65-1.23 1.09-.79 1.8-2.07 1.8-3.52 0-2.35-1.89-4.25-4.25-4.25Zm-1.25 12a.75.75 0 0 1 .75-.75h1a.75.75 0 0 1 0 1.5h-1a.75.75 0 0 1-.75-.75Zm.25 1.75a.5.5 0 0 1 .5-.5h.98a.5.5 0 0 1 0 1H7.5a.5.5 0 0 1-.5-.5Z"/></svg>',
      IMPORTANT: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8Zm8-6.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM8 3.75a.75.75 0 0 0-.75.75v4a.75.75 0 0 0 1.5 0v-4A.75.75 0 0 0 8 3.75Zm0 7.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/></svg>',
      WARNING: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M6.457 1.047c.659-1.234 2.427-1.234 3.086 0l6.082 11.378A1.75 1.75 0 0 1 14.082 15H1.918a1.75 1.75 0 0 1-1.543-2.575Zm1.763.707a.25.25 0 0 0-.44 0L1.698 13.132a.25.25 0 0 0 .22.368h12.164a.25.25 0 0 0 .22-.368Zm.53 3.996v2.5a.75.75 0 0 1-1.5 0v-2.5a.75.75 0 0 1 1.5 0ZM8 10.75a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z"/></svg>',
      CAUTION: '<svg class="markdown-alert-icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M4.47.04c.37-.04.74.08 1.03.32L15.64 10.5a1.5 1.5 0 0 1 .42 1.48 1.5 1.5 0 0 1-1.04 1.04l-10.14 2.9a1.5 1.5 0 0 1-1.48-.42L.36 5.36A1.5 1.5 0 0 1 .28 3.9L3.44.42A1.5 1.5 0 0 1 4.47.04ZM8 4a.75.75 0 0 0-.75.75v3.5a.75.75 0 0 0 1.5 0v-3.5A.75.75 0 0 0 8 4Zm0 6.5a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/></svg>'
    };
    icon = defaultIcons[alertType] || defaultIcons.NOTE;
  }

  var bodyLines = content.trim().split("\n");
  if (!titleOverride && bodyLines.length && /^\*\*([^*]+)\*\*:?$/.test(bodyLines[0].trim())) {
    titleOverride = bodyLines[0].trim().replace(/^\*\*|\*\*:?$/g, "").trim();
    bodyLines.shift();
  }
  var alertTitle = titleOverride || defaultTitle;
  var parse = inlineParser || function(s) { return s; };
  var bodyHtml = parse(bodyLines.join("\n").trim()).replace(/\n/g, '<br>');

  var isFoldable = folded === true || folded === false;
  var tag = isFoldable ? "details" : "div";
  var titleTag = isFoldable ? "summary" : "p";
  var openAttr = folded === false ? " open" : "";

  return '<' + tag + ' class="markdown-alert markdown-alert-' + typeLower + '"' + openAttr + ' role="region" aria-label="' + alertTitle.replace(/"/g, "&quot;") + '">' +
    '<' + titleTag + ' class="markdown-alert-title">' + icon + '<span>' + alertTitle + '</span></' + titleTag + '>' +
    '<div class="markdown-alert-content">' + (bodyHtml ? '<p>' + bodyHtml + '</p>' : '') + '</div>' +
    '</' + tag + '>';
}

function renderSafeMarkdown(rawText, dossierContext) {
  if (!rawText) return "";
  var imageRender = window.LixityDossierImages && dossierContext ? window.LixityDossierImages.prepareMarkdown(rawText, dossierContext) : null;
  var text = escapeHtml(imageRender ? imageRender.text : rawText);

  var codeBlocks = [], codeToken = "LIXITYCODEBLOCKTOKEN";
  while (text.includes(codeToken)) codeToken += "X";
  function protectCode(code, lang) {
    var placeholder = codeToken + codeBlocks.length + "END";
    var language = /^[a-zA-Z0-9_-]+$/.test(lang || "") ? lang : "";
    codeBlocks.push(language.toLowerCase() === "mermaid" ? renderMermaidSvg(code) :
      '<pre><code' + (language ? ' class="language-' + language + '"' : '') + '>' + code + '</code></pre>');
    return "\n\n" + placeholder + "\n\n";
  }
  var codeLines = text.replace(/\r\n?/g, "\n").split("\n"), protectedLines = [];
  // Match the backend's literal-block boundaries before looking for headings:
  // tilde/backtick fences of any supported length and indented code are data.
  for (var lineIndex = 0; lineIndex < codeLines.length; lineIndex++) {
    var line = codeLines[lineIndex], fence = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if (fence && (fence[1][0] !== "`" || !fence[2].includes("`"))) {
      var literal = [], language = fence[2].trim().split(/\s+/)[0];
      for (lineIndex++; lineIndex < codeLines.length; lineIndex++) {
        var close = codeLines[lineIndex].match(/^ {0,3}(`{3,}|~{3,})\s*$/);
        if (close && close[1][0] === fence[1][0] && close[1].length >= fence[1].length) break;
        literal.push(codeLines[lineIndex]);
      }
      protectedLines.push(protectCode(literal.join("\n"), language));
    } else if (/^(    |\t)/.test(line)) {
      var indented = [];
      while (lineIndex < codeLines.length && (/^(    |\t)/.test(codeLines[lineIndex]) || !codeLines[lineIndex].trim())) {
        indented.push(codeLines[lineIndex].replace(/^(    |\t)/, "")); lineIndex++;
      }
      lineIndex--;
      var firstNonEmpty = indented.find(function(l) { return l.trim(); }) || "";
      if (/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]/i.test(firstNonEmpty.trim())) {
        protectedLines.push.apply(protectedLines, indented);
      } else {
        protectedLines.push(protectCode(indented.join("\n").replace(/\n+$/, ""), ""));
      }
    } else if (!/^&lt;!-- (?:lixity:character-analysis [a-f0-9]{64}|\/lixity:character-analysis) --&gt;$/.test(line)) {
      protectedLines.push(line);
    }
  }
  text = protectedLines.join("\n");

  // Headings are block boundaries even without surrounding blank lines. Fenced
  // code was replaced above, so literal headings there remain untouched.
  var blocks = [], pendingLines = [];
  function flushLines() { if (pendingLines.length) blocks.push(pendingLines.join("\n")); pendingLines = []; }
  text.replace(/\r\n?/g, "\n").split("\n").forEach(function(line) {
    if (/^ {0,3}#{1,6}[ \t]+\S/.test(line)) { flushLines(); blocks.push(line.trimStart()); }
    else if (!line.trim()) flushLines();
    else pendingLines.push(line);
  });
  flushLines();
  var htmlBlocks = [];

  function parseInline(str, noLinks) {
    // Keep generated tags, attributes and literal code/math out of emphasis
    // substitutions. Tokens contain no markup delimiters and cannot match data.
    var protectedHtml = [], usedPrefixes = new Set(str.match(/@@@LIXITYINLINE[0-9]+END/g) || []);
    var serial = 0;
    while (usedPrefixes.has("@@@LIXITYINLINE" + serial + "END")) serial++;
    var prefix = "@@@LIXITYINLINE" + serial + "END";
    function protect(html) {
      var token = prefix + protectedHtml.length + "@@@";
      protectedHtml.push(html);
      return token;
    }
    str = str.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, function(m, target, label) {
      if (noLinks) return m;
      var cleanTarget = target.trim();
      var displayLabel = (label || cleanTarget).trim();
      var slug = cleanTarget.replace(/\s+/g, "_");
      var title = (typeof uiLabel === "function" ? uiLabel("research_internal_reference_label") : "") || "Reference";
      return protect('<a class="lixity-ref lixity-wikilink" href="#dossier-' + slug.replace(/"/g, "&quot;") + '" data-dossier-link="' + cleanTarget.replace(/"/g, "&quot;") + '" title="' + title.replace(/"/g, "&quot;") + '">' + parseInline(displayLabel, true) + '</a>');
    });

    str = str.replace(/`([^`]+)`|\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|\[([^\]]+)\]\(([^)]+)\)/g, function(m, code, displayMath, math, label, url) {
      if (code !== undefined) return protect('<code>' + code + '</code>');
      if (displayMath !== undefined) return protect(formatMathFormula(displayMath, true));
      if (math !== undefined) return protect(formatMathFormula(math, false));
      if (noLinks) return m;
      var cleanUrl = url.trim();
      if (/^lixity:/i.test(cleanUrl)) {
        var referenceTitle = uiLabel("research_internal_reference_label");
        return protect('<span class="lixity-ref" title="' + referenceTitle.replace(/"/g, "&quot;") + '">' + parseInline(label, true) + '</span>');
      }
      var visibleLabel = parseInline(label, true);
      if (window.LixitySite.readOnly && !/^(https?:\/\/|#)/i.test(cleanUrl)) {
        var resource = window.LixitySite.resourceUrl(cleanUrl);
        return protect(resource ? '<a href="' + resource.replace(/"/g, "&quot;") + '" target="_blank" rel="noopener">' + visibleLabel + '</a>' : visibleLabel + ' (' + cleanUrl + ')');
      }
      if (/^(javascript|data|vbscript):/i.test(cleanUrl)) {
        return protect(visibleLabel + ' (' + cleanUrl + ')');
      }
      if (/^(https?:\/\/|\/(?!\/)|#)/i.test(cleanUrl)) {
        return protect('<a href="' + cleanUrl.replace(/"/g, "&quot;") + '" target="_blank" rel="noopener noreferrer nofollow">' + visibleLabel + '</a>');
      }
      return protect(visibleLabel + ' (' + cleanUrl + ')');
    });

    str = str.replace(/\\textbf\{([^{}]+)\}/g, '<strong>$1</strong>');
    str = str.replace(/\\textit\{([^{}]+)\}/g, '<em>$1</em>');
    str = str.replace(/\\emph\{([^{}]+)\}/g, '<em>$1</em>');
    str = str.replace(/\\underline\{([^{}]+)\}/g, '<u>$1</u>');
    str = str.replace(/\\texttt\{([^{}]+)\}/g, '<code>$1</code>');
    str = str.replace(/\\sout\{([^{}]+)\}/g, '<del>$1</del>');
    str = str.replace(/\\textsc\{([^{}]+)\}/g, '<span style="font-variant: small-caps;">$1</span>');

    str = str.replace(/==([^=\n]+)==/g, '<mark class="markdown-highlight">$1</mark>');
    str = str.replace(/~~(.+?)~~/g, '<del>$1</del>');
    str = str.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>');
    str = str.replace(/___(.+?)___/g, '<strong><em>$1</em></strong>');
    str = str.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    str = str.replace(/__(.+?)__/g, '<strong>$1</strong>');
    str = str.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    str = str.replace(/_([^_]+)_/g, '<em>$1</em>');
    str = str.replace(/\^([0-9a-zA-Z+-]+)\^/g, '<sup>$1</sup>');
    str = str.replace(/~([0-9a-zA-Z+-]+)~/g, '<sub>$1</sub>');

    str = str.replace(new RegExp(prefix + "([0-9]+)@@@", "g"), function(_, i) {
      return protectedHtml[Number(i)];
    });

    return str;
  }

  for (var b = 0; b < blocks.length; b++) {
    var block = blocks[b].trim();
    if (!block) continue;

    if (/^@@@CODE_BLOCK_\d+@@@$/.test(block)) {
      htmlBlocks.push(block);
      continue;
    }

    var headingMatch = block.match(/^(#{1,6})\s+(.*)$/);
    if (headingMatch && !headingMatch[2].includes("\n")) {
      var level = headingMatch[1].length;
      var headingTitle = headingMatch[2].replace(/[ \t]+#+[ \t]*$/, "").trim();
      htmlBlocks.push('<h' + level + ' data-dossier-heading="' + headingTitle.replace(/"/g, "&quot;") + '">' + parseInline(headingTitle) + '</h' + level + '>');
      continue;
    }

    if (/^(\*{3,}|-{3,}|_{3,})$/.test(block)) {
      htmlBlocks.push('<hr>');
      continue;
    }

    var lines = block.split("\n");
    var isBlockquote = lines.every(function(l) { return /^\s*&gt;/.test(l); });
    if (isBlockquote) {
      var bqContent = lines.map(function(l) { return l.replace(/^\s*&gt;\s?/, ""); }).join("\n");
      var alertMatch = bqContent.match(/^\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|INFO|SUCCESS|QUESTION|FAQ|QUOTE|BUG|EXAMPLE)\]([+-])?(?:[ \t]+([^\n]*))?\s*\n?([\s\S]*)$/i);
      if (alertMatch) {
        var folded = alertMatch[2] === "-" ? true : alertMatch[2] === "+" ? false : null;
        var customTitle = alertMatch[3] ? alertMatch[3].trim() : null;
        htmlBlocks.push(renderAlertBox(alertMatch[1], alertMatch[4], parseInline, folded, customTitle));
        continue;
      }
      htmlBlocks.push('<blockquote><p>' + parseInline(bqContent).replace(/\n/g, '<br>') + '</p></blockquote>');
      continue;
    }

    var bareAlertMatch = block.match(/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|INFO|SUCCESS|QUESTION|FAQ|QUOTE|BUG|EXAMPLE)\]([+-])?(?:[ \t]+([^\n]*))?\s*\n?([\s\S]*)$/i);
    if (bareAlertMatch) {
      var bFolded = bareAlertMatch[2] === "-" ? true : bareAlertMatch[2] === "+" ? false : null;
      var bTitle = bareAlertMatch[3] ? bareAlertMatch[3].trim() : null;
      htmlBlocks.push(renderAlertBox(bareAlertMatch[1], bareAlertMatch[4], parseInline, bFolded, bTitle));
      continue;
    }

    var cleanLines = lines.filter(function(l) { return l.trim(); });
    var isTsv = cleanLines.length >= 2 && cleanLines.every(function(l) { return l.includes("\t"); });
    if (isTsv) {
      var headCells = cleanLines[0].split("\t").map(function(c) { return '<th>' + parseInline(c.trim()) + '</th>'; }).join("");
      var rowHtml = cleanLines.slice(1).map(function(line) {
        var cells = line.split("\t").map(function(c) { return '<td>' + parseInline(c.trim()) + '</td>'; }).join("");
        return '<tr>' + cells + '</tr>';
      }).join("");
      htmlBlocks.push('<div class="table-wrap"><table class="research-table"><thead><tr>' + headCells + '</tr></thead><tbody>' + rowHtml + '</tbody></table></div>');
      continue;
    }

    if (lines.length >= 2 && lines[0].includes("|")) {
      var hasDelimiter = cleanLines.length >= 2 && cleanLines[1].includes("-") && cleanLines[1].includes("|");
      var isPipeTable = hasDelimiter || (cleanLines.length >= 2 && cleanLines.every(function(l) { return (l.match(/\|/g) || []).length >= 2; }));
      if (isPipeTable) {
        var dataStart = hasDelimiter ? 2 : 1;
        var alignments = [];
        if (hasDelimiter) {
          var sepCells = cleanLines[1].trim().replace(/^\||\|$/g, "").split("|");
          alignments = sepCells.map(function(c) {
            var trimmed = c.trim(), left = trimmed.startsWith(":"), right = trimmed.endsWith(":");
            return left && right ? "center" : right ? "right" : left ? "left" : "";
          });
        }

        var headerCells = cleanLines[0].trim().replace(/^\||\|$/g, "").split("|");
        var thHtml = headerCells.map(function(cell, idx) {
          var align = alignments[idx] ? ' style="text-align:' + alignments[idx] + '"' : '';
          return '<th' + align + '>' + parseInline(cell.trim()) + '</th>';
        }).join("");

        var tbRowsHtml = [];
        for (var r = dataStart; r < cleanLines.length; r++) {
          if (!cleanLines[r].trim()) continue;
          var rowCells = cleanLines[r].trim().replace(/^\||\|$/g, "").split("|");
          var tdHtml = rowCells.map(function(cell, idx) {
            var align = alignments[idx] ? ' style="text-align:' + alignments[idx] + '"' : '';
            return '<td' + align + '>' + parseInline(cell.trim()) + '</td>';
          }).join("");
          tbRowsHtml.push('<tr>' + tdHtml + '</tr>');
        }

        htmlBlocks.push('<div class="table-wrap"><table class="research-table"><thead><tr>' + thHtml + '</tr></thead><tbody>' + tbRowsHtml.join("") + '</tbody></table></div>');
        continue;
      }
    }

    var startsUnordered = /^\s*[-*+]\s+/.test(lines[0]);
    var startsOrdered = /^\s*\d+\.\s+/.test(lines[0]);
    if (startsUnordered || startsOrdered) {
      var isOrd = startsOrdered;
      var items = [], currentItem = null;
      var itemRegex = isOrd ? /^\s*\d+\.\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
      for (var li = 0; li < lines.length; li++) {
        var lMatch = lines[li].match(itemRegex);
        if (lMatch) {
          if (currentItem !== null) items.push(currentItem);
          currentItem = lMatch[1];
        } else if (currentItem !== null) {
          currentItem += "\n" + lines[li].replace(/^\s{2,4}/, "");
        }
      }
      if (currentItem !== null) items.push(currentItem);
      if (items.length) {
        var liItemsHtml = items.map(function(itemText) {
          var isTask = false;
          var content = itemText;
          if (/^\[\s\]\s+/.test(content)) {
            content = '<input type="checkbox" disabled class="task-list-item-checkbox"> ' + parseInline(content.replace(/^\[\s\]\s+/, ""));
            isTask = true;
          } else if (/^\[[xX]\]\s+/.test(content)) {
            content = '<input type="checkbox" checked disabled class="task-list-item-checkbox"> ' + parseInline(content.replace(/^\[[xX]\]\s+/, ""));
            isTask = true;
          } else {
            content = parseInline(content).replace(/\n/g, '<br>');
          }
          return '<li' + (isTask ? ' class="task-list-item"' : '') + '>' + content + '</li>';
        }).join("");
        htmlBlocks.push(isOrd ? ('<ol>' + liItemsHtml + '</ol>') : ('<ul>' + liItemsHtml + '</ul>'));
        continue;
      }
    }

    htmlBlocks.push('<p>' + parseInline(lines.join("\n")).replace(/\n/g, '<br>') + '</p>');
  }

  var resultHtml = htmlBlocks.join("\n");
  codeBlocks.forEach(function(cbHtml, i) {
    var token = codeToken + i + "END";
    resultHtml = resultHtml.replace("<p>" + token + "</p>", function() {return cbHtml;})
      .replace(token, function() {return cbHtml;});
  });

  return imageRender ? window.LixityDossierImages.restoreMarkdown(resultHtml, imageRender) : resultHtml;
}

function researchDossierBodyHtml(bodyText, dossierContext, actions) {
  var escapedRaw = escapeHtml(bodyText || "");
  var rendered = renderSafeMarkdown(dossierContext?.display_body ?? bodyText ?? "", dossierContext);
  if (dossierContext && dossierContext.image_editable && (dossierContext.editable_sections || []).length) {
    var template = document.createElement("template"); template.innerHTML = rendered;
    template.content.querySelectorAll("[data-dossier-heading]").forEach(function(heading) {
      var action = researchDossierSectionAction(dossierContext, heading.dataset.dossierHeading);
      if (action) heading.insertAdjacentHTML("afterend", action);
    });
    rendered = template.innerHTML;
  }
  return '<div class="research-dossier-body-wrap">' +
    '<div class="research-prose-bar">' +
      (actions || "") +
      '<button type="button" class="ctl ctl-sm research-source-toggle" data-source-toggle>' + escapeHtml(uiLabel("research_show_source")) + '</button>' +
    '</div>' +
    '<div class="research-prose markdown-body research-dossier-body-rendered">' + rendered + '</div>' +
    '<pre class="research-dossier-body-source" hidden>' + escapedRaw + '</pre>' +
  '</div>';
}

function researchDossierPdfContent(detail) {
  var token = researchContextToken();
  if (window.LixitySite.readOnly || document.body.dataset.dossierPdfCapable !== "true" ||
      !token || detail.availability || !detail.id || !detail.project_id ||
      !Number.isInteger(detail.revision) || detail.revision < 1) return null;
  var version = uiFormat("research_revision_number", {revision: detail.revision});
  return {
    action: '<div class="research-record-actions">' +
      '<button type="button" class="ctl ctl-sm" data-dossier-pdf-export data-record-id="' + escapeHtml(detail.id) +
      '" data-record-revision="' + detail.revision + '" data-project-id="' + escapeHtml(detail.project_id) +
      '" data-research-token="' + escapeHtml(token) + '">' + escapeHtml(uiLabel("manuscript_pdf_download")) + '</button>' +
      '<div data-dossier-pdf-status role="status"><p class="ctl-status"></p></div></div>',
    scope: '<p class="ctl-note" data-dossier-pdf-scope>' + escapeHtml(uiFormat("research_dossier_pdf_scope", {version: version})) + '</p>'
  };
}

document.addEventListener("click", async function(event) {
  var button = event.target.closest("[data-dossier-pdf-export]");
  if (!button || button.getAttribute("aria-disabled") === "true") return;
  var token = button.dataset.researchToken;
  var projectId = button.dataset.projectId;
  function isCurrent() {
    return token && token === researchContextToken() && button.isConnected &&
      !button.closest("details:not([open])") && button.getClientRects().length > 0 &&
      (!researchSelectionProjectId || researchSelectionProjectId === projectId);
  }
  if (!isCurrent()) return;
  var status = button.parentElement.querySelector("[data-dossier-pdf-status] .ctl-status");
  var components = window.LixityComponents;
  var revision = button.dataset.recordRevision;
  button.setAttribute("aria-disabled", "true");
  button.setAttribute("aria-busy", "true");
  components.setStatus(status, uiLabel("manuscript_pdf_busy"), "loading");
  try {
    var params = new URLSearchParams({id: button.dataset.recordId, revision: revision, research_token: token});
    var path = API + "/research/dossier-pdf?" + params;
    var filename = "dossier-v" + revision + ".pdf";
    var nativeSave = components.saveExport({path: path, method: "GET"}, filename, isCurrent);
    if (nativeSave) {
      await nativeSave;
      if (isCurrent()) components.setStatus(status, "", "");
      return;
    }
    var response = await window.LixityComponents.request(path);
    var blob = await components.readPdfBlob(response);
    if (!isCurrent()) return;
    var disposition = response.headers.get("Content-Disposition") || "";
    filename = disposition.match(/\bfilename="([A-Za-z0-9._-]+\.pdf)"/i)?.[1] || filename;
    components.downloadBlob(blob, filename);
    components.setStatus(status, uiLabel("manuscript_pdf_success"), "ok");
  } catch (error) {
    var key = error?.serverCode === "stale-context" || error?.status === 410 ? "research_dossier_pdf_stale"
      : error?.status === 404 ? "research_dossier_pdf_unavailable" : "manuscript_pdf_error";
    if (isCurrent()) components.setStatus(status, uiLabel(key), "err");
  } finally {
    button.removeAttribute("aria-disabled");
    button.removeAttribute("aria-busy");
    if (!isCurrent()) components.setStatus(status, "", "");
  }
});

function researchDossierOriginLabel(origin) {
  if (origin === "lixity-manuscript") return uiLabel("research_dossier_origin_lixity");
  if (origin === "manual") return uiLabel("research_dossier_origin_manual");
  return uiLabel("research_dossier_origin_unrecorded");
}

async function compareDossierFile(file, saved) {
  if (file.size > 4 * 1024 * 1024) throw new RangeError();
  var local = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}).decode(await file.arrayBuffer());
  return local === saved ? uiLabel("research_compare_identical") :
    window.Diff.createTwoFilesPatch(uiLabel("research_show_source"), file.name, saved, local,
      undefined, undefined, {context: 2, timeout: 150}) || uiLabel("research_compare_diff_limit");
}

document.addEventListener("change", async function(event) {
  var input = event.target.closest("[data-compare-dossier]");
  if (!input || !input.files.length) return;
  var file = input.files[0];
  var result = input.closest("details").querySelector("pre");
  result.textContent = "";
  try {
    var report = await compareDossierFile(file, JSON.parse(input.dataset.compareDossier));
    if (input.files[0] === file) result.textContent = report;
  } catch (error) {
    if (input.files[0] === file) result.textContent = uiLabel("research_compare_unavailable");
  }
});

function researchDossierDetailHtml(detail, readOnly, options) {
  options = options || {};
  readOnly = readOnly || window.LixitySite.readOnly;
  var imageContext = Object.assign({}, detail, {image_editable: !readOnly && !detail.availability});
  var reviewAlert = "";
  if (detail.review_needed && detail.decision_reviews && detail.decision_reviews.length) {
    var needed = detail.decision_reviews.filter(function(r) { return r.status === "review_needed"; });
    if (needed.length) {
      reviewAlert = '<div class="research-warning-box">' +
        '<strong>⚠️ ' + escapeHtml(uiLabel("research_review_needed")) + ':</strong> ' +
        needed.map(function(n) {
          var flags = Array.isArray(n.flags) ? n.flags : [];
          return '<div><strong>' + escapeHtml(n.title || uiLabel("research_revision_kind_decision")) + '</strong>' +
            (flags.length ? researchEditorialFlags(flags) :
              '<p>' + escapeHtml(n.reason || uiLabel("research_review_needed_hint")) + '</p>') + '</div>';
        }).join("") +
        (document.getElementById("research-manager") ? '<button type="button" class="ctl" data-research-review-dossier="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_tools_review")) + '</button>' : '') + '</div>';
    }
  }
  // A server-supplied reading projection preserves the saved source for editing.
  var attachmentActions = imageContext.image_editable && window.LixityDossierImages ?
    window.LixityDossierImages.actionsHtml(imageContext) : "";
  var bodyHtml = researchDossierBodyHtml(detail.body, imageContext, attachmentActions);
  if (!readOnly && !detail.availability && typeof detail.body === "string" && Number.isInteger(detail.revision)) {
    var compareLabel = uiLabel("research_compare_markdown");
    bodyHtml += '<details><summary>' + escapeHtml(compareLabel) + ' · ' +
      escapeHtml(uiFormat("research_revision_number", {revision: detail.revision})) + '</summary>' +
      '<input type="file" accept=".md,.markdown,text/markdown,text/plain" aria-label="' + escapeHtml(compareLabel) +
      '" data-compare-dossier="' + escapeHtml(JSON.stringify(detail.body)) + '"><pre role="status"></pre></details>';
  }
  var pdf = researchDossierPdfContent(detail);
  var canWithdraw = imageContext.image_editable && researchContextToken() &&
    detail.id && Number.isInteger(detail.revision) && /^[a-f0-9]{64}$/.test(detail.snapshot);
  var withdraw = canWithdraw ? '<button type="button" class="ctl" data-dossier-withdraw' +
    (options.allowWithdraw === false ? ' hidden' : '') + '>' +
    escapeHtml(uiLabel("research_dossier_withdraw")) + '</button>' : "";
  var dossierActions = (pdf?.action || "") +
    (!readOnly && window.LixityDossierCharacter ? window.LixityDossierCharacter.updateHtml(detail) : "") + withdraw;
  var currentManuscript = !options.recordView && !window.LixitySite.readOnly && !detail.availability && researchContextToken();
  var termEvidence = "";
  if (currentManuscript) {
    if (detail.linked_terms_available === true) termEvidence = window.LixityDossierTerms?.html() || "";
    else if (detail.linked_terms_state === "unavailable") {
      termEvidence = '<p class="ctl-note err" role="status">' +
        escapeHtml(uiLabel("research_dossier_linked_terms_unavailable")) + '</p>';
    }
  }
  var quoteReview = currentManuscript && !readOnly && window.LixityManuscriptLinks?.mountDossierQuotes ?
    '<details class="research-details"><summary>' + escapeHtml(uiLabel("research_dossier_quote_review")) + '</summary>' +
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_quote_scope")) + '</p>' +
    '<button type="button" class="ctl" data-scan-dossier-quotes>' + escapeHtml(uiLabel("research_dossier_quote_scan")) +
    '</button><div class="ctl-group" data-dossier-quote-results aria-live="polite"></div></details>' : "";
  var markup = '<div class="research-dossier-folder"><p class="ctl-note">' +
    escapeHtml(researchDossierOriginLabel(detail.origin)) + '</p>' + reviewAlert +
    (dossierActions ? '<div class="ctl-group research-dossier-toolbar"><div class="row">' +
      dossierActions + '</div>' + (pdf?.scope || "") +
      (canWithdraw ? '<p class="ctl-status" role="status" data-dossier-withdraw-status hidden></p>' : "") + '</div>' : "") +
    (currentManuscript && detail.character_analysis_available === true ? window.LixityDossierCharacter?.html() || "" : "") +
    termEvidence +
    '<section class="research-folder-notes"><h4>' + escapeHtml(uiLabel("research_dossier_saved_body")) + '</h4>' +
    bodyHtml + quoteReview +
    (window.LixityDossierGeography ? window.LixityDossierGeography.html(detail.geography, detail.geography_summary) : "") + '</section>' +
    (!options.recordView && researchContextToken() ? '<section class="research-dossier-claims"><h4>' +
      escapeHtml(uiLabel("research_dossier_claims")) + '</h4><p class="ctl-note">' +
      escapeHtml(uiLabel("research_loading")) + '</p></section>' : '') +
    '<section class="research-folder-citations"><h4>' + escapeHtml(uiLabel("research_citations")) + '</h4>' +
    (document.getElementById("research-manager") ? '<button type="button" class="ctl" data-research-global="sources">' + escapeHtml(uiLabel("research_tab_sources")) + '</button>' : '') +
    ((detail.citations || []).length ? detail.citations.map(function(citation) {
      return researchCitationHtml(citation, !readOnly);
    }).join("") : '<p class="ctl-note">' + escapeHtml(uiLabel("research_revision_no_citations")) + '</p>') +
    '</section>' +
    (options.recordView ? "" : '<details class="research-dossier-actions"><summary>' + escapeHtml(uiLabel("research_dossier_actions")) + '</summary>' +
      (readOnly ? "" : '<div class="row"><button type="button" class="ctl" data-dossier-claim="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_claim_heading")) + '</button>' +
      '<button type="button" class="ctl" data-dossier-decision="' + escapeHtml(detail.id) + '">' + escapeHtml(uiLabel("research_decision_heading")) + '</button></div>') +
      '<nav class="row" aria-label="' + escapeHtml(uiLabel("research_folder_global")) + '">' +
      '<span class="ctl-note">' + escapeHtml(uiLabel("research_folder_global")) + '</span>' +
      '<button type="button" class="ctl" data-research-global="claims">' + escapeHtml(uiLabel("research_tab_claims")) + '</button>' +
      '<button type="button" class="ctl" data-research-global="decisions">' + escapeHtml(uiLabel("research_tab_decisions")) + '</button></nav></details>') +
    '</div>';
  return researchDossierContentsHtml(markup);
}

// Local render identity is independent of record identity and authored headings.
var researchDossierContentsSerial = 0;
function researchDossierContentsHtml(markup) {
  var template = document.createElement("template"); template.innerHTML = markup;
  var folder = template.content.firstElementChild, prefix = "dossier-section-" + (++researchDossierContentsSerial) + "-";
  var pdfScope = folder.querySelector("[data-dossier-pdf-scope]");
  if (pdfScope) {
    pdfScope.id = prefix + "pdf";
    folder.querySelector("[data-dossier-pdf-export]").setAttribute("aria-describedby", pdfScope.id);
  }
  if (window.LixityDossierImages) window.LixityDossierImages.addOverview(folder);
  var contents = document.createElement("details"); contents.className = "research-dossier-contents";
  contents.dataset.sectionContents = ""; contents.open = !window.matchMedia("(max-width: 900px)").matches;
  var summary = document.createElement("summary"); summary.textContent = uiLabel("research_sections");
  summary.id = prefix + "contents";
  var nav = document.createElement("nav"); nav.className = "section-navigation";
  nav.dataset.sectionNav = "dossier"; nav.setAttribute("aria-label", uiLabel("research_sections"));
  var list = document.createElement("ul"); nav.appendChild(list); contents.append(summary, nav);
  var levels = [], parents = [list], previous = null, ordinal = 0;
  var targets = folder.querySelectorAll("[data-dossier-evidence], .research-folder-notes, " +
    ".research-dossier-body-rendered h1, .research-dossier-body-rendered h2, .research-dossier-body-rendered h3, " +
    ".research-dossier-body-rendered h4, .research-dossier-body-rendered h5, .research-dossier-body-rendered h6, " +
    ".dossier-geography, .research-dossier-claims, .research-folder-citations");
  targets.forEach(function(target) {
    var depth = 0, text;
    if (target.matches("section, [data-dossier-evidence]")) { levels = []; text = target.querySelector("h4").textContent; }
    else {
      var level = Number(target.tagName.slice(1));
      while (levels.length && levels[levels.length - 1] >= level) levels.pop();
      levels.push(level); depth = levels.length; text = target.textContent;
    }
    target.id = prefix + (++ordinal); target.dataset.sectionTarget = "";
    while (parents.length > depth + 1) parents.pop();
    if (parents.length < depth + 1 && previous) {
      var nested = document.createElement("ul"); previous.appendChild(nested); parents.push(nested);
    }
    var item = document.createElement("li"), link = document.createElement("a");
    link.href = "#" + target.id; link.dataset.jump = "#" + target.id;
    link.dataset.sectionLink = target.id; link.textContent = text;
    item.appendChild(link); parents[parents.length - 1].appendChild(item); previous = item;
  });
  var location = document.createElement("a"); location.className = "research-dossier-location";
  location.dataset.sectionLocation = ""; location.href = "#" + summary.id; location.dataset.jump = "#" + summary.id;
  var label = document.createElement("span"); label.textContent = uiLabel("research_sections");
  var current = document.createElement("span"); current.dataset.sectionCurrent = "";
  location.append(label, current);
  location.title = location.textContent;
  // Establish reading/outline regions before this rendering is accepted. CSS
  // changes their placement without reparenting live source or disclosure DOM.
  var layout = document.createElement("div"); layout.className = "research-dossier-layout";
  var documentBody = document.createElement("div"); documentBody.className = "research-dossier-document";
  documentBody.append.apply(documentBody, Array.from(folder.childNodes));
  layout.append(contents, location, documentBody); folder.appendChild(layout);
  return template.innerHTML;
}

function mountResearchDossierNavigation(host) {
  var nav = host.querySelector('[data-section-nav="dossier"]');
  if (nav && !nav._dossierContents) {
    nav._dossierContents = true;
    nav.addEventListener("click", function(event) {
      var link = event.target.closest("[data-section-link]");
      var target = link && document.getElementById(link.dataset.sectionLink);
      var rendered = target && host.contains(target) && target.closest(".research-dossier-body-rendered");
      if (target && host.contains(target) && target.matches("[data-dossier-evidence]")) target.open = true;
      // Reuse the existing preview toggle before the delegated jump reveals
      // disclosures and scrolls. The decoration owns neither activation nor source state.
      if (rendered && rendered.hidden) {
        var toggle = rendered.parentElement.querySelector("[data-source-toggle]");
        if (toggle) toggle.click();
      }
    });
  }
  if (window.LixitySectionNavigation) window.LixitySectionNavigation.mount(nav, {host: host, location: host.querySelector("[data-section-location]"), onCurrent: function(link) {
    var location = host.querySelector("[data-section-location]");
    var current = location && location.querySelector("[data-section-current]");
    var text = link ? " · " + link.textContent : "";
    if (current && current.textContent !== text) current.textContent = text;
    if (location && location.title !== location.textContent) location.title = location.textContent;
  }});
}

function renderDossierClaimItem(claim, linked, detail, linksAvailable, canOpenLinks) {
  var confidence = ["evidenced", "disputed"].includes(claim.confidence) ? claim.confidence : "hypothetical";
  var badge = confidence === "evidenced" ? "badge-success" : confidence === "disputed" ? "badge-warning" : "badge-neutral";
  var usageText = escapeHtml(linked.length ? uiCountFormat("research_manuscript_quote_count", linked.length) : uiLabel("research_manuscript_quote_none"));
  var usage = linksAvailable ? '<p class="ctl-note" data-dossier-text-association>' +
    (canOpenLinks && linked.length ? '<button type="button" class="ctl ctl-sm" data-manuscript-link-count="' + linked.length +
      '" data-manuscript-links-claim="' + escapeHtml(claim.id) + '" data-manuscript-links-dossier="' + escapeHtml(detail.id) + '">' + usageText + '</button>' :
      '<span data-manuscript-link-count="' + linked.length + '">' + usageText + '</span>') + '</p>' :
    '<p class="ctl-note">' + escapeHtml(uiLabel("research_manuscript_quote_unavailable")) + '</p>';
  if (Number.isSafeInteger(claim.source_support_links) && claim.source_support_links >= 0)
    usage += '<p class="ctl-note">' + escapeHtml(uiLabel("research_claim_source_support") + " · " +
      claim.source_support_links) + '</p>';
  if (linked.some(function(link) { return link.claim_changed || link.claim_withdrawn; }))
    usage += '<p class="ctl-note" data-dossier-text-association>' + escapeHtml(uiLabel("research_manuscript_quote_review")) + '</p>';
  if (linked.some(function(link) { return link.dossier_revision !== detail.revision; }))
    usage += '<p class="ctl-note" data-dossier-text-association data-dossier-version-review>' + escapeHtml(uiLabel("research_manuscript_quote_dossier_version")) + '</p>';
  return '<li><strong>' + escapeHtml(claim.title || uiLabel("research_revision_kind_claim")) + '</strong>' +
    '<div class="row"><span class="research-badge ' + badge + '">' +
    escapeHtml(uiLabel("research_confidence_" + confidence)) + '</span>' +
    '<span class="ctl-note" data-claim-revision="' + Number(claim.revision) + '">' +
    escapeHtml(uiFormat("research_revision_number", {revision: claim.revision})) + '</span>' +
    '<button type="button" class="ctl ctl-sm" data-research-history="claim" data-record-id="' +
    escapeHtml(claim.id) + '">' + escapeHtml(uiLabel("research_claim_open")) + '</button></div>' + usage + '</li>';
}

// This reverse list projects current Claim.dossier_ref associations and
// counts explicitly retained links against their pinned dossier association.
// It never infers unwritten prose use or reconstructs historical dossier claims.
async function enhanceResearchDossierClaims(host, detail, stillCurrent, onTextAssociations) {
  mountResearchDossierNavigation(host);
  // A return reuses this accepted rendering, never a newer dossier selected
  // by title or an element left behind by a failed or superseded read.
  var context = researchReadContext();
  var reading = {id: detail.id, revision: detail.revision, title: detail.title,
    projectId: detail.project_id, snapshot: detail.snapshot, root: host};
  host._dossierReading = reading;
  host.dataset.dossierReading = detail.id;
  reading.current = function() {
    return host.isConnected && host._dossierReading === reading &&
      context.projectId === researchSelectionProjectId && context.token === researchContextToken() &&
      detail.project_id === researchSelectionProjectId && (!stillCurrent || stillCurrent());
  };
  window.LixityManuscriptLinks?.mountDossierQuotes?.(host, detail, reading.current);
  if (window.LixityDossierCharacter) window.LixityDossierCharacter.mount(host, detail, reading);
  if (window.LixityDossierTerms) window.LixityDossierTerms.mount(host, detail, reading);
  var slot = host.querySelector(".research-dossier-claims");
  if (!slot || !researchContextToken() || !detail.id || !detail.project_id) return;
  var serial = slot._claimsRead = (slot._claimsRead || 0) + 1;
  function current() {
    return slot.isConnected && host.contains(slot) && serial === slot._claimsRead &&
      context.token === researchContextToken() &&
      (!researchSelectionProjectId || researchSelectionProjectId === detail.project_id) &&
      (!stillCurrent || stillCurrent());
  }
  slot.setAttribute("aria-busy", "true");
  var results = await Promise.all([
    researchApiGet("research/claims?dossier_id=" + encodeURIComponent(detail.id)),
    researchApiGet("research/manuscript-links")
  ]);
  var data = results[0], manuscriptLinks = results[1];
  if (!current()) return;
  slot.setAttribute("aria-busy", "false");
  var heading = '<h4>' + escapeHtml(uiLabel("research_dossier_claims")) + '</h4>';
  if (!data.ok || data.project_id !== detail.project_id || !Array.isArray(data.claims)) {
    slot.innerHTML = heading + '<p class="ctl-note" role="status">' +
      escapeHtml(data.message || uiLabel("research_load_claims_failed")) + '</p>' +
      '<button type="button" class="ctl ctl-sm">' + escapeHtml(uiLabel("research_dossier_claims_retry")) + '</button>';
    slot.querySelector("button").addEventListener("click", function() {
      enhanceResearchDossierClaims(host, detail, stillCurrent, onTextAssociations);
    });
    return;
  }
  // The API filters the stored reference; reject unrelated rows defensively.
  var claims = data.claims.filter(function(claim) { return claim.dossier_id === detail.id; });
  var linksAvailable = manuscriptLinks.ok && manuscriptLinks.project_id === detail.project_id &&
    manuscriptLinks.snapshot === data.snapshot && Array.isArray(manuscriptLinks.links);
  var canOpenLinks = window.LixityManuscriptLinks && typeof window.LixityManuscriptLinks.review === "function";
  var dossierLinks = linksAvailable ? manuscriptLinks.links.filter(function(link) {
    return link.state === "active" && link.dossier_id === detail.id;
  }) : [];
  var dossierRoute = canOpenLinks && dossierLinks.length ? '<p data-dossier-text-association><button type="button" class="ctl" data-manuscript-links-dossier="' +
    escapeHtml(detail.id) + '">' + escapeHtml(uiCountFormat("research_manuscript_quote_count", dossierLinks.length)) + '</button></p>' : '';
  var linksByClaim = new Map();
  dossierLinks.forEach(function(link) {
    if (!linksByClaim.has(link.claim_id)) linksByClaim.set(link.claim_id, []);
    linksByClaim.get(link.claim_id).push(link);
  });
  var claimEntries = claims.map(function(claim) {
    var linked = linksByClaim.get(claim.id) || [];
    var needsReview = linked.some(function(link) {
      return link.claim_changed || link.claim_withdrawn || link.dossier_revision !== detail.revision;
    });
    return {claim: claim, linked: linked, needsReview: needsReview};
  });
  var visibleEntries = claimEntries;
  var foldedEntries = [];
  if (claimEntries.length > 4) {
    var prioritized = claimEntries.filter(function(entry) { return entry.needsReview; })
      .concat(claimEntries.filter(function(entry) { return !entry.needsReview; }));
    var visibleCount = Math.max(3, claimEntries.filter(function(entry) { return entry.needsReview; }).length);
    visibleEntries = prioritized.slice(0, visibleCount);
    foldedEntries = prioritized.slice(visibleCount);
  }
  var claimsHtml = '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_claims_empty")) + '</p>';
  if (claims.length) {
    claimsHtml = '<ul class="research-dossier-claims-list">' +
      visibleEntries.map(function(entry) { return renderDossierClaimItem(entry.claim, entry.linked, detail, linksAvailable, canOpenLinks); }).join("") +
      '</ul>';
    if (foldedEntries.length) {
      var moreWord = uiLabel("research_sections_more") || "more";
      claimsHtml += '<details class="research-details" data-dossier-claims-more><summary>+' +
        foldedEntries.length + ' ' + escapeHtml(moreWord) + '</summary>' +
        '<ul class="research-dossier-claims-list">' +
        foldedEntries.map(function(entry) { return renderDossierClaimItem(entry.claim, entry.linked, detail, linksAvailable, canOpenLinks); }).join("") +
        '</ul></details>';
    }
  }
  slot.innerHTML = heading + '<p class="ctl-note">' + escapeHtml(uiLabel("research_dossier_claims_hint")) + '</p>' +
    dossierRoute + claimsHtml;
  if (onTextAssociations) onTextAssociations(dossierLinks.length > 0);
}

function researchDossierSectionAction(detail, section) {
  if (window.LixitySite.readOnly) return "";
  if (!(detail.editable_sections || []).includes(section)) return "";
  return '<div class="row research-section-actions"><button type="button" class="ctl ctl-sm" aria-label="' +
    escapeHtml(uiLabel("research_section_edit") + ': ' + section).replace(/"/g, "&quot;") + '" data-research-revise="dossier" data-record-id="' +
    escapeHtml(detail.id) + '" data-dossier-section="' + escapeHtml(section).replace(/"/g, "&quot;") +
    '" data-base-revision="' + Number(detail.revision) + '">' + escapeHtml(uiLabel("research_section_edit")) + '</button></div>';
}

document.addEventListener("lixity:dossier-image-saved", async function(event) {
  var accepted = event.detail;
  if (!accepted || !accepted.record) return;
  var previousFocus = document.activeElement;
  var restoreFocus = previousFocus === document.body ||
    previousFocus && previousFocus.dataset.dossierAddImage === accepted.record.id;
  function movedFocus(event) {
    if (event.target !== previousFocus && event.target !== document.body) restoreFocus = false;
  }
  function movedPointer(event) {
    if (previousFocus === document.body || !previousFocus.contains(event.target)) restoreFocus = false;
  }
  document.addEventListener("focusin", movedFocus);
  document.addEventListener("pointerdown", movedPointer);
  try {
  // These list refreshes preserve form values, filter input and selected IDs.
  // The shared revision editor keeps its independent unsaved drafts.
  await Promise.all([refreshResearchSources(null, accepted.capture && accepted.capture.source_id, true),
    refreshResearchDossiers(null, accepted.record.id, true), refreshResearchProjectInfo()]);
  var detail = await researchApiGet("research/dossiers?id=" + encodeURIComponent(accepted.record.id));
  if (!detail.ok || detail.project_id !== accepted.project_id) return;
  var summary = Array.from(document.querySelectorAll('#research-dossiers-list [data-research-detail="dossier"]')).find(function(button) {
    return button.dataset.recordId === accepted.record.id;
  });
  if (!summary) return;
  summary.parentElement.open = true;
  var host = summary.parentElement.querySelector(".research-details-body");
  host.innerHTML = researchDossierDetailHtml(detail);
  enhanceResearchDossierClaims(host, detail, function() { return summary.parentElement.open; });
  var add = host.querySelector("[data-dossier-add-image]");
  if (add && restoreFocus && (document.activeElement === previousFocus || document.activeElement === document.body)) add.focus();
  researchStatus(uiLabel(accepted.capture && ["application/pdf", "video/mp4", "video/webm"].includes(accepted.capture.media_type) ? "media_saved" : "image_saved"), true);
  } finally {
    document.removeEventListener("focusin", movedFocus);
    document.removeEventListener("pointerdown", movedPointer);
  }
});
