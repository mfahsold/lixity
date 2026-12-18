// Absolute measurements follow the profiled paragraphs, including those without a local z-score.
(function () {
  "use strict";
  var menu = document.getElementById("reader-trend");
  var payload = document.getElementById("reader-trend-data");
  var layer = document.getElementById("style-layer");
  if (!menu || !payload || !layer) return;
  var data = JSON.parse(payload.textContent);
  payload.remove();
  var picker = menu.querySelector("select"), custom = menu.querySelector("input[type=text]");
  var visible = menu.querySelector("input[type=checkbox]"), total = menu.querySelector(".trend-total");
  var names = total.dataset, list = menu.querySelector(".trend-list");
  var fmt = new Intl.NumberFormat(document.documentElement.lang || "en", {maximumFractionDigits: 1});
  var entries = [], chapters = new Map(), active = null, selected = "", pending = 0;
  var original = menu.querySelector("summary").textContent;
  var index = Object.fromEntries(data.keys.map((key, i) => [key, i]));
  var shares = new Set(["dialogue", "function", "short", "long", "starts", "sticky"]);
  var sentences = new Set(["short", "long", "starts", "sticky"]);
  var rates = new Set(["filter", "modal", "passive", "nominal", "sensory"]);
  function node(tag, name, text) {
    var el = document.createElement(tag);
    el.className = name;
    if (text) el.textContent = text;
    return el;
  }
  for (var group of layer.querySelectorAll("optgroup")) {
    var copy = node("optgroup", "");
    copy.label = group.label;
    for (var option of group.children) {
      if (option.dataset.available !== "0") copy.appendChild(new Option(option.textContent, option.value));
    }
    if (copy.childElementCount) picker.appendChild(copy);
  }
  data.rows.forEach(function (row, i) {
    var panel = document.getElementById("p-" + i);
    var root = panel?.closest(".chapter");
    if (!root) return;
    if (!chapters.has(root)) {
      var head = root.querySelector(".chapter-head"), title = head?.querySelector("h2")?.textContent.trim();
      var label = title || names.chapter + " " + (chapters.size + 1);
      var section = node("div", "trend-section");
      if (head) head.appendChild(section);
      else root.prepend(section);
      var link = node("button", "trend-link");
      link.type = "button";
      list.appendChild(link);
      var chapter = {section, label, link, items: []};
      chapters.set(root, chapter);
      link.addEventListener("click", function () {jump(chapter.items[0]);});
    }
    var group = chapters.get(root);
    var item = {panel, row, group};
    entries.push(item);
    group.items.push(item);
  });
  if (!entries.length) {menu.hidden = true; return;}
  function jump(item) {
    menu.open = false;
    scrollAndFlash(item.panel, {analysisVisible: true, behavior: "instant", block: "center"});
    if (!item.panel.hasAttribute("tabindex")) item.panel.tabIndex = -1;
    item.panel.focus({preventScroll: true});
    window.LixityReader?.selectTrendPassage(item.panel);
    mark(item);
  }
  function mark(item) {
    if (!item || active === item) return;
    active?.group.link.removeAttribute("aria-current");
    active?.point?.removeAttribute("aria-current");
    active = item;
    item.group.link.setAttribute("aria-current", "location");
    item.point?.setAttribute("aria-current", "location");
  }
  var inView = new Set();
  var observer = new IntersectionObserver(function (changes) {
    changes.forEach(function (change) {
      if (change.isIntersecting) inView.add(change.target);
      else inView.delete(change.target);
    });
    var first = null;
    inView.forEach(function (el) {
      if (!first || el.getBoundingClientRect().top < first.getBoundingClientRect().top) first = el;
    });
    if (first) mark(first._trendItem);
  }, {rootMargin: "-30% 0px -35% 0px"});
  entries.forEach(function (item) {item.panel._trendItem = item; observer.observe(item.panel);});
  function literalWords(text) {
    return text.normalize("NFC").toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || [];
  }
  function measure(items, key) {
    var n = 0, d = 0;
    if (key === "adjacent" && items.every(item => item === item.group.items[0])) {
      return {text: names.missing, value: null};
    }
    for (var item of items) {
      n += key === "custom" ? item.matches :
        key.startsWith("q_") ? (item.classified?.[key] || 0) : item.row[index[key === "asl" ? "sentenceWords" : key]];
      d += item.row[index[sentences.has(key) || key === "asl" ? "asl" : "words"]];
    }
    if (!d || (key === "custom" && items[0].matches === null)) return {text: names.missing, value: null};
    var ratio = fmt.format(n) + " / " + fmt.format(d);
    if (shares.has(key)) {
      var pct = 100 * n / d;
      return {text: fmt.format(pct) + " % · " + ratio + " " + (sentences.has(key) ? names.sentences : names.words), value: pct};
    }
    if (key === "asl") return {text: fmt.format(n / d) + " · " + fmt.format(n) + " " + names.words +
      " / " + fmt.format(d) + " " + names.sentences, value: n / d};
    if (rates.has(key)) return {text: ratio + " " + names.words + " · " + fmt.format(n * 1000 / d) + " ‰", value: n * 1000 / d};
    return {text: fmt.format(n), value: n};
  }
  function bar(el, result, max) {
    el.style.setProperty("--trend-fill", (result.value || 0) * 100 / (max || 1) + "%");
  }
  function draw() {
    var key = selected;
    var words = new Set(literalWords(custom.value));
    menu.querySelector("summary").textContent = key && key !== layer.value ?
      original + " · " + picker.selectedOptions[0].textContent : original;
    custom.hidden = key !== "custom";
    var title = picker.selectedOptions[0].textContent;
    list.hidden = !key;
    visible.parentElement.hidden = !key;
    var limit = shares.has(key) ? 100 : 0, chapterLimit = limit;
    entries.forEach(function (item) {
      if (key === "custom") {
        var text = paragraphContent[item.panel.id]?.[0] || "";
        item.matches = words.size ? literalWords(text).filter(w => words.has(w)).length : null;
      }
      item.result = key ? measure([item], key) : null;
      limit = Math.max(limit, item.result?.value || 0);
    });
    var enabled = !!key && visible.checked;
    entries.forEach(function (item) {
      item.point = null;
      if (!enabled) {item.badge?.remove(); item.badge = null; return;}
      if (!item.badge) {
        item.badge = node("span", "trend-badge");
        item.panel.prepend(item.badge);
      }
      item.badge.textContent = item.result.text;
      item.badge.title = title;
      bar(item.badge, item.result, limit);
    });
    total.textContent = key ? (key === "dialogue" || key.startsWith("q_") ? uiLabel("quote_chapters") : names.book) + " · " + measure(entries, key).text : "";
    chapters.forEach(function (chapter) {
      chapter.section.replaceChildren();
      if (!key) return;
      var result = measure(chapter.items, key);
      chapter.result = result;
      chapterLimit = Math.max(chapterLimit, result.value || 0);
      chapter.link.textContent = chapter.label + " · " + result.text;
      chapter.section.appendChild(node("strong", "", title + " · " + result.text));
      var track = node("div", "trend-track");
      chapter.items.forEach(function (item, i) {
        var button = node("button", "trend-point");
        button.type = "button";
        button.title = names.paragraph + " " + (i + 1) + " · " + item.result.text;
        button.setAttribute("aria-label", button.title);
        item.point = button;
        if (active === item) button.setAttribute("aria-current", "location");
        button.tabIndex = i ? -1 : 0;
        button.addEventListener("click", function () {jump(item);});
        bar(button, item.result, limit);
        track.appendChild(button);
      });
      chapter.section.appendChild(track);
    });
    if (key) chapters.forEach(chapter => bar(chapter.link, chapter.result, chapterLimit));
  }
  document.getElementById("chapters").addEventListener("keydown", function (event) {
    if (!event.target.classList.contains("trend-point")) return;
    var next = event.key === "ArrowRight" ? event.target.nextElementSibling :
      event.key === "ArrowLeft" ? event.target.previousElementSibling : null;
    if (!next) return;
    event.preventDefault();
    event.target.tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  });
  document.addEventListener("lixity:quotation-review", function (event) {
    var report = event.detail;
    if (!shares.has("q_speech")) {
      var group = node("optgroup", "");
      group.label = uiLabel("quote_review");
      for (var kind of [...report.categories, "pending"]) {
        shares.add("q_" + kind);
        group.appendChild(new Option(uiLabel("quote_" + kind), "q_" + kind));
      }
      picker.appendChild(group);
    }
    entries.forEach(item => {item.classified = {};});
    for (var passage of report.passages) {
      var counts = document.getElementById("p-" + passage.paragraph)?._trendItem?.classified;
      var key = "q_" + (passage.category || "pending");
      if (counts) counts[key] = (counts[key] || 0) + passage.words;
    }
    if (selected.startsWith("q_")) draw();
  });
  var lastLayer;
  function followLayer() {
    if (lastLayer === layer.value) return;
    lastLayer = layer.value;
    selected = layer.selectedOptions[0]?.dataset.available === "0" ? "" : lastLayer;
    picker.value = selected;
    draw();
  }
  document.addEventListener("lixity:analysis-layer-change", followLayer);
  menu.addEventListener("toggle", function () {
    if (menu.open) {
      var body = menu.querySelector(".reader-settings-body");
      body.scrollTop = 0;
      if (active && list.scrollHeight > list.clientHeight) {
        list.scrollTop = active.group.link.offsetTop - list.offsetTop;
      }
    }
  });
  picker.addEventListener("change", function () {
    selected = picker.value;
    if (selected && Array.from(layer.options).some(option => option.value === selected) && layer.value !== selected) {
      layer.value = selected;
      layer.dispatchEvent(new Event("change", {bubbles: true}));
    } else draw();
  });
  custom.addEventListener("input", function () {clearTimeout(pending); pending = setTimeout(draw, 200);});
  visible.addEventListener("change", draw);
  followLayer();
})();
