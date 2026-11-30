// Presentation for real document links; activation remains with scrollAndFlash.
(function() {
  "use strict";
  var instances = new Set(), listening = false;
  var motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  function refreshAll() { instances.forEach(function(instance) { instance.refresh(); }); }
  function listen() {
    if (listening) return;
    listening = true;
    document.addEventListener("scroll", refreshAll, {capture: true, passive: true});
    window.addEventListener("resize", refreshAll);
    document.addEventListener("toggle", refreshAll, true);
    document.addEventListener("lixity:viewchange", refreshAll);
    motion.addEventListener("change", refreshAll);
  }
  function unlisten() {
    if (instances.size || !listening) return;
    listening = false;
    document.removeEventListener("scroll", refreshAll, true);
    window.removeEventListener("resize", refreshAll);
    document.removeEventListener("toggle", refreshAll, true);
    document.removeEventListener("lixity:viewchange", refreshAll);
    motion.removeEventListener("change", refreshAll);
  }
  function scrollRoot(host) {
    for (var node = host; node && node !== document.body; node = node.parentElement) {
      if (/(auto|scroll)/.test(getComputedStyle(node).overflowY) && node.scrollHeight > node.clientHeight) return node;
    }
    return document.scrollingElement;
  }
  function svgNode(name, attributes) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", name);
    Object.keys(attributes).forEach(function(key) { node.setAttribute(key, attributes[key]); });
    return node;
  }
  function mount(nav, options) {
    if (!nav) return null;
    if (nav._sectionNavigation) { nav._sectionNavigation.refresh(); return nav._sectionNavigation; }
    options = options || {};
    var host = options.host || nav.parentElement, horizontal = Boolean(options.horizontal);
    var entries = Array.from(nav.querySelectorAll("[data-section-link]")).map(function(link) {
      return {link: link, target: document.getElementById(link.dataset.sectionLink)};
    }).filter(function(entry) { return entry.target && host.contains(entry.target); });
    if (!entries.length) return null;
    var svg = null, track, progress, dot;
    if (!horizontal) {
      svg = svgNode("svg", {"aria-hidden": "true", focusable: "false", "data-section-track": ""});
      track = svgNode("path", {"class": "section-track"});
      progress = svgNode("path", {"class": "section-progress", pathLength: "1"});
      dot = svgNode("circle", {r: "3", "data-section-indicator": "", "class": "section-dot"});
      svg.append(track, progress, dot); nav.prepend(svg);
    }
    var frame = 0, disposed = false, current = null, geometry = "", observing = false, observedRoot = null;
    var resize = typeof ResizeObserver === "function" ? new ResizeObserver(schedule) : null;
    function schedule() { if (!disposed && !frame) frame = requestAnimationFrame(update); }
    function visible(node) { return node.isConnected && node.getClientRects().length > 0; }
    function fitOutline(root) {
      var contents = nav.closest("[data-section-contents]");
      if (!contents || getComputedStyle(contents).position !== "sticky") return false;
      var reading = contents.parentElement.getBoundingClientRect();
      var bounds = root === document.scrollingElement ? {top: 0, bottom: innerHeight} : root.getBoundingClientRect();
      var top = Math.max(0, reading.top, bounds.top + (parseFloat(getComputedStyle(contents).top) || 0));
      var height = Math.max(88, Math.floor(Math.min(innerHeight, bounds.bottom, reading.bottom) - top)) + "px";
      if (contents.style.getPropertyValue("--outline-available-height") === height) return false;
      contents.style.setProperty("--outline-available-height", height);
      return true;
    }
    function revealOutlineEntry(entry) {
      var contents = nav.closest("[data-section-contents]");
      if (!entry || !contents || getComputedStyle(contents).position !== "sticky") return;
      var bounds = nav.getBoundingClientRect(), link = entry.link.getBoundingClientRect();
      // Only reveal within the bounded outline. scrollIntoView would also move
      // the reading document and compete with its existing navigation owner.
      if (link.top < bounds.top) nav.scrollTop += Math.floor(link.top - bounds.top);
      else if (link.bottom > bounds.bottom) nav.scrollTop += Math.ceil(link.bottom - bounds.bottom);
    }
    function paint(entry, changedCurrent) {
      // Analysis is a wrapping list of section links, not a progress timeline.
      // Its current link remains owned by the same scroll observation below.
      if (horizontal) return;
      if (!visible(nav)) {
        dot.style.transition = progress.style.transition = "none";
        svg.style.display = "none"; geometry = ""; return;
      }
      svg.style.display = "";
      var box = nav.getBoundingClientRect();
      var points = entries.map(function(item) {
        var rect = item.link.getBoundingClientRect();
        return [rect.left - box.left + nav.scrollLeft - 9, rect.top - box.top + nav.scrollTop + rect.height / 2];
      });
      var path = points.map(function(point, index) { return (index ? "L" : "M") + point.join(","); }).join(" ");
      var changedGeometry = path !== geometry; geometry = path;
      if (changedCurrent || changedGeometry) revealOutlineEntry(entry);
      // Repeated scroll frames must not cancel an in-flight indicator transition.
      var animate = !changedGeometry && !motion.matches;
      dot.style.transition = animate ? "transform 200ms ease-out" : "none";
      progress.style.transition = animate ? "stroke-dasharray 200ms ease-out" : "none";
      if (!changedCurrent && !changedGeometry) return;
      // CSS owns the viewport size; copying scrollWidth here would let the
      // decoration's previous width prevent its parent from shrinking.
      if (changedGeometry) { track.setAttribute("d", path); progress.setAttribute("d", path); }
      var lengths = [0];
      for (var i = 1; i < points.length; i++) lengths.push(lengths[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
      var index = entries.indexOf(entry), point = points[index];
      dot.style.display = progress.style.display = point ? "" : "none";
      if (point) {
        dot.style.transform = "translate(" + point[0] + "px," + point[1] + "px)";
        progress.style.strokeDasharray = (lengths[index] / (lengths[lengths.length - 1] || 1)) + " 1";
      }
    }
    function update() {
      frame = 0;
      if (!nav.isConnected || !host.isConnected) { dispose(); return; }
      var shown = visible(host) && (visible(nav) || options.location && visible(options.location));
      var root = shown ? (horizontal ? document.scrollingElement : scrollRoot(host)) : null;
      var fittedOutline = shown && fitOutline(root);
      if (resize && (shown !== observing || shown && root !== observedRoot)) {
        resize.disconnect(); observing = shown; observedRoot = root;
        if (shown) {
          resize.observe(host); resize.observe(nav);
          if (root !== document.scrollingElement) resize.observe(root);
          entries.forEach(function(entry) { resize.observe(entry.target); });
        }
      }
      var available = shown ? entries.filter(function(entry) { return visible(entry.target); }) : [];
      var selected = null;
      if (available.length) {
        var windowRoot = root === document.scrollingElement;
        var bounds = windowRoot ? {top: 0, bottom: innerHeight, height: innerHeight} : root.getBoundingClientRect();
        var top = Math.max(0, bounds.top), bottom = Math.min(innerHeight, bounds.bottom);
        // A stacked companion can be partly above the viewport. Keep only its
        // compact orientation link inside the visible portion of that scrollport.
        if (options.location) {
          var inset = bounds.top < 0 ? -bounds.top + "px" : "";
          var style = options.location.style;
          if (style.getPropertyValue("--dossier-scrollport-inset") !== inset) {
            style.setProperty("--dossier-scrollport-inset", inset);
          }
        }
        var marker = top + (bottom - top) * .3;
        selected = available[0];
        available.forEach(function(entry) {
          // The shared jump helper clears sticky controls with scroll-margin.
          // On short screens that arrival can be below the usual 30% marker.
          var clearance = parseFloat(getComputedStyle(entry.target).scrollMarginTop) || 0;
          var arrival = Math.min(bottom - 1, Math.max(marker, top + clearance));
          if (entry.target.getBoundingClientRect().top <= arrival + 1) selected = entry;
        });
        var last = available[available.length - 1];
        if (Math.ceil(root.scrollTop + root.clientHeight) >= root.scrollHeight - 1 && last.target.getBoundingClientRect().top < bottom) selected = last;
      }
      var changedCurrent = current !== selected;
      if (changedCurrent) {
        if (current) current.link.removeAttribute("aria-current");
        if (selected) selected.link.setAttribute("aria-current", "true");
        current = selected;
        if (options.onCurrent) options.onCurrent(selected && selected.link);
      }
      paint(selected, changedCurrent || fittedOutline);
    }
    function keyboard(event) {
      if (!horizontal || !["ArrowRight", "ArrowLeft"].includes(event.key)) return;
      var index = entries.findIndex(function(entry) { return entry.link === document.activeElement; });
      var next = index + (event.key === "ArrowRight" ? 1 : -1);
      if (index < 0 || next < 0 || next >= entries.length) return;
      event.preventDefault(); entries[next].link.click(); entries[next].link.focus({preventScroll: true});
      var bounds = nav.getBoundingClientRect(), focused = entries[next].link.getBoundingClientRect();
      if (focused.left < bounds.left) nav.scrollLeft += focused.left - bounds.left;
      else if (focused.right > bounds.right) nav.scrollLeft += focused.right - bounds.right;
    }
    var visibility = new MutationObserver(schedule);
    var watched = new Set();
    entries.map(function(entry) { return entry.target; }).concat(nav).forEach(function(node) {
      for (; node && !watched.has(node); node = node.parentElement) {
        watched.add(node);
        visibility.observe(node, {attributes: true, attributeFilter: ["hidden", "open", "class"]});
      }
    });
    function dispose() {
      if (disposed) return;
      disposed = true; cancelAnimationFrame(frame); visibility.disconnect(); if (resize) resize.disconnect();
      nav.removeEventListener("keydown", keyboard); nav.removeEventListener("click", schedule);
      if (options.onCurrent) options.onCurrent(null);
      var contents = nav.closest("[data-section-contents]");
      if (contents) contents.style.removeProperty("--outline-available-height");
      if (svg) svg.remove();
      delete nav._sectionNavigation; instances.delete(instance); unlisten();
    }
    var instance = {refresh: schedule, dispose: dispose};
    nav._sectionNavigation = instance; nav.addEventListener("keydown", keyboard); nav.addEventListener("click", schedule);
    instances.add(instance); listen(); schedule(); return instance;
  }
  window.LixitySectionNavigation = {mount: mount};
})();
