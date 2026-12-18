// Open only on demand. No draft or historical prose is sent by the reader.
(function () {
  "use strict";
  const flags = document.getElementById("flags");
  const token = document.body.dataset.manuscriptProjectToken;
  const menu = document.getElementById("reader-trend");
  if (!token || flags?.dataset.reviewCapable !== "true" || window.LixitySite.readOnly) return;
  const locale = document.documentElement.lang || "en";
  const label = key => uiLabel("trace_" + key);
  const number = (value, digits = 1) => Number.isFinite(value) ?
    value.toLocaleString(locale, {maximumFractionDigits: digits}) : "—";
  const readings = new Map();
  let tab = "rhythm", data, serial = 0, opener;
  function add(host, tag, text, cls) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    host.append(node);
    return node;
  }
  function button(host, text, action, cls) {
    const node = add(host, "button", text, cls);
    node.type = "button";
    node.onclick = action;
    return node;
  }
  function select(host, title, entries, change) {
    const node = add(host, "select");
    node.setAttribute("aria-label", title);
    for (const [value, name] of entries) node.add(new Option(name, value));
    node.onchange = () => change(node.value);
    return node;
  }
  const dialog = add(document.body, "dialog");
  dialog.id = "literary-traces";
  dialog.setAttribute("aria-label", label("title"));
  const head = add(dialog, "div", null, "lt-row");
  add(head, "strong", label("title"));
  button(head, uiLabel("quote_close"), () => dialog.close());
  const nav = add(dialog, "div", null, "lt-nav");
  const status = add(dialog, "p");
  status.setAttribute("role", "status");
  const body = add(dialog, "div", null, "lt-body");
  const tabs = ["revisions", "rhythm", "patterns", "markers", "motifs", "ending"];
  const buttons = tabs.map(key => button(nav, label(key), () => {tab = key; render();}));
  dialog.onclose = () => {
    serial++;
    data = null;
    body.replaceChildren();
    opener?.focus({preventScroll:true});
  };
  async function load(base) {
    const request = ++serial;
    status.textContent = uiLabel("editor_compare_metrics_loading");
    try {
      const result = await window.LixityComponents.postJson((document.body.dataset.api || "") + "/analysis-review",
        {project_token:token, literary_traces:"read", ...(base ? {base} : {})});
      if (request !== serial || !dialog.open) return;
      if (!result.ok || document.body.dataset.manuscriptProjectToken !== token ||
          (base && (result.source_sha256 !== data.source_sha256 || result.base !== base))) throw new Error();
      if (base) {
        status.textContent = label("revisions_hint");
        comparison(result.previous);
      } else {
        data = result;
        render();
      }
    } catch {
      if (request === serial) status.textContent = label("error");
    }
  }
  function open(event) {
    opener = event.currentTarget;
    if (menu?.open) {
      menu.open = false;
      opener = menu.querySelector("summary");
    }
    nav.hidden = true;
    dialog.showModal();
    load();
  }
  const launch = button(flags, label("title"), open, "lt-open");
  flags.querySelector("h2")?.after(launch);
  const controls = menu?.querySelector(".reader-settings-body");
  if (controls) controls.prepend(button(controls, label("title"), open, "lt-open"));

  const overview = document.querySelector(".workbench-overview-actions");
  if (overview) button(overview, label("title"), open, "ctl lt-open");

  function render() {
    serial++;
    nav.hidden = false;
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(tabs[i] === tab)));
    status.textContent = label(tab + "_hint");
    body.replaceChildren();
    if (tab === "revisions") revisions();
    else if (tab === "rhythm") rhythm();
    else catalogue();
    add(body, "small", label("help"), "lt-note");
    dialog.scrollTop = 0;
  }
  function revisions() {
    const revisions = data.revisions.map(r => [r.revision,
      new Date(r.created_at * 1000).toLocaleString(locale) + " · " + r.revision.slice(0, 8)]);
    if (!revisions.length) add(body, "p", label("nosave"));
    else select(body, label("revisions"), revisions, value => {
      body.querySelector(".lt-table").replaceChildren();
      load(value);
    });
    add(body, "div", null, "lt-table");
    if (revisions.length) load(revisions[0][0]);
    else comparison(null);
  }
  function comparison(previous) {
    const host = body.querySelector(".lt-table");
    if (!previous && data.revisions.length) add(host, "p", label("missing"));
    const heading = add(host, "div", null, "lt-row");
    add(heading, "strong", uiLabel("editor_compare_current") + " · " + data.source_sha256.slice(0, 8));
    for (const [key, value] of Object.entries(data.metrics)) {
      const old = previous?.[key], digits = key === "mattr" ? 4 : 2;
      const row = add(host, "div", null, "lt-metric");
      add(row, "span", label(key));
      add(row, "strong", number(old, digits) + " → " + number(value, digits));
      const delta = Number.isFinite(old) && Number.isFinite(value) ? value - old : null;
      add(row, "span", delta === null ? "—" : (delta > 0 ? "+" : "") + number(delta, digits));
      const track = add(row, "div", null, "lt-track");
      const limit = Math.max(old || 0, value || 0) || 1;
      for (const v of [old, value]) {
        const bar = add(track, "i");
        if (Number.isFinite(v)) bar.style.width = 100 * v / limit + "%";
      }
    }
  }
  function rhythm() {
    const options = add(body, "div", null, "lt-row");
    const scope = select(options, label("rhythm"), ["chapters","scenes"].map(k => [k,label(k)]), draw);
    const metric = select(options, label("asl"), [["asl",label("asl")],["short",label("staccato_pct")]], draw);
    const host = add(body, "div");
    function draw() {
      host.replaceChildren();
      const scenes = scope.value === "scenes";
      const items = data[scope.value];
      if (!items.length) return add(host, "p", label("empty"));
      const key = metric.value;
      const chart = add(host, "div", null, "lt-chart");
      const detail = add(host, "div", null, "lt-detail");
      const limit = key === "short" ? 100 : items.reduce((m,x) => Math.max(m,x.asl || 0), 1);
      const bars = items.map((item, index) => {
        const id = scenes ? item.id : item.n;
        const name = id + " · " + (scenes ? item.name : item.title);
        const desc = name + " · " + number(item[key]) + " " + metric.selectedOptions[0].text;
        const bar = button(chart, null, () => {
          for (const el of bars) el.setAttribute("aria-pressed", String(el === bar));
          detail.replaceChildren();
          add(detail,"strong",name);
          add(detail,"p",number(item.words) + " " + label("tokens") + " · " + number(item.asl) +
            " " + label("asl") + " · " + label("staccato_pct") + " · " + number(item.short));
          const units = scenes ? [item] : data.scenes.filter(s => s.id.split(":")[0] === String(item.n));
          if (units.length) {
            const pair = add(detail, "div", null, "lt-pair");
            add(pair, "blockquote", units[0].opening);
            add(pair, "blockquote", units[units.length - 1].closing);
          }
          const jump = scenes && document.querySelector('[data-scene-row="' + item.id + '"] a');
          const start = data.positions.indexOf(scenes ? Number(item.id.split(":")[0]) : item.n);
          if (jump) button(detail,uiLabel("scene_intent_open_scene"),() => {dialog.close(); jump.click();});
          else if (start >= 0) read(detail,start);
        });
        bar.title = desc;
        bar.setAttribute("aria-label",desc);
        add(bar,"small",number(item[key]));
        const fill = add(bar, "i");
        fill.style.height = (item[key] || 0) / limit * 70 + "%";
        add(bar,"small",scenes ? item.id : index + 1);
        return bar;
      });
      bars[0].click();
    }
    draw();
  }
  function read(host, index) {
    const panel = document.getElementById("p-" + index);
    if (!panel) return;
    button(host, uiLabel("triage_read"), () => {
      opener = panel;
      dialog.close();
      scrollAndFlash(panel, {analysisVisible:true, behavior:"instant", block:"center"});
      window.LixityReader?.selectTrendPassage(panel);
    });
  }
  // Encode the chapter path of each sampled occurrence in reading order.
  function arcs(host, group, cards) {
    const rail = add(host,"div",null,"lt-rail");
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 1000 100");
    svg.setAttribute("preserveAspectRatio","none");
    svg.setAttribute("aria-hidden","true");
    rail.append(svg);
    const total = data.chapters.length;
    const indexes = new Map(data.chapters.map((ch,i) => [ch.n,i]));
    const points = [...new Set(group.hits.map(hit => data.positions[hit[0]]))];
    function x(n) {return 1000 * (indexes.get(n) + .5) / total;}
    for (let i=1; i<points.length; i++) {
      const a = x(points[i-1]), b = x(points[i]);
      const path = document.createElementNS(svg.namespaceURI, "path");
      path.setAttribute("d","M "+a+" 99 Q "+(a+b)/2+" "+(55-Math.sqrt(b-a)*4.7)+" "+b+" 99");
      svg.append(path);
    }
    const peak = Object.values(group.chapters).reduce((a,b)=>Math.max(a,b),1);
    for (const ch of data.chapters) {
      const n = group.chapters[ch.n];
      const mark = add(rail,"i");
      mark.title = ch.n + " · " + ch.title + " × " + (n || 0);
      if (n) mark.style.height = 8 + 34*n/peak + "%";
    }
    const links = add(host,"div",null,"lt-links");
    for (const n of points) {
      const link = button(links,n + " × " + group.chapters[n],() => {
        const card = cards.querySelector('[data-chapter="'+n+'"]');
        card?.focus({preventScroll:true});
        card?.scrollIntoView({block:"nearest"});
      });
      link.title = data.chapters[indexes.get(n)].title;
      link.setAttribute("aria-label",label("chapters")+" "+n+" · "+link.title+" × "+group.chapters[n]);
    }
  }

  function literal(query) {
    const forms = query.split("|").map(s => s.trim()).filter(Boolean);
    if (!forms.length) return null;
    const pattern = new RegExp(forms.sort((a,b)=>b.length-a.length)
      .map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|"),"giu");
    const chapters = {}, samples = [];
    let count = 0;
    data.positions.forEach((chapter,i) => {
      const text = paragraphContent["p-"+i]?.[0] || "";
      // Retain one example per paragraph before sampling across the book.
      let first = true;
      for (const m of text.matchAll(pattern)) {
        if (first) {
          const a = Array.from(text.slice(0,m.index)).length;
          samples.push([i,a,a+Array.from(m[0]).length]);
          first = false;
        }
        chapters[chapter] = (chapters[chapter] || 0) + 1;
        count++;
      }
    });
    if (!count || (tab === "ending" &&
        (Object.keys(chapters).length < 2 || !chapters[data.chapters.at(-1)?.n]))) return null;
    const hits = samples.length <= 12 ? samples :
      Array.from({length:12},(_,i)=>samples[Math.round(i*(samples.length-1)/11)]);
    return {name:query,count,chapters,hits};
  }
  function catalogue() {
    const source = data[tab];
    const variants = tab === "motifs" || tab === "ending";
    if (variants) add(body,"small",label("forms"));
    const tools = add(body, "div", null, "lt-row");
    const input = add(tools, "input");
    input.type = "search";
    input.maxLength = 180;
    input.placeholder = label("search");
    input.setAttribute("aria-label",input.placeholder);
    const host = add(body, "div");
    function describe(g) {
      const category = g.kind ? label(g.kind) + " · " + label(g.context) + " · " : "";
      return category + g.name + " × " + g.count;
    }
    function filter() {
      host.replaceChildren();
      const rows = source.filter(g => describe(g).toLocaleLowerCase(locale).includes(input.value.toLocaleLowerCase(locale)));
      if (variants && input.value.trim()) {
        const extra = literal(input.value.trim());
        if (extra) rows.unshift(extra);
      }
      if (!rows.length) return add(host,"p",label("empty"));
      const picker = select(host, label("select"), rows.map((g,i) => [i,describe(g)]), show);
      const detail = add(host, "div");
      function show() {
        const group = rows[picker.selectedIndex];
        detail.replaceChildren();
        const header = add(detail,"div",null,"lt-row");
        add(header,"strong",describe(group));
        if (group.dossier && document.getElementById("workspace-reader-toggle")) {
          const pin = button(header,uiLabel("research_dossier"),() => dialog.close());
          pin.dataset.workspaceDossier = group.dossier;
        }
        const grid = document.createElement("div");
        grid.className = "lt-pair";
        arcs(detail,group,grid);
        add(detail, "p", label("examples") + " · " + group.hits.length + " / " + group.count);
        detail.append(grid);
        const hits = group.hits.slice();
        if (hits.length > 2) hits.splice(1,0,hits.pop());
        for (const hit of hits) example(grid,group,hit);
      }
      show();
    }
    let timer;
    input.oninput = () => {
      clearTimeout(timer);
      if (!variants) return filter();
      host.replaceChildren();
      timer = setTimeout(() => {if (host.isConnected && data) filter();}, 180);
    };
    filter();
  }
  function example(host, group, [index,a,b]) {
    const text = paragraphContent["p-" + index]?.[0];
    if (!text) return add(host,"p",label("missing"));
    const chars = Array.from(text);
    const card = add(host,"article");
    card.tabIndex = -1;
    card.dataset.chapter = data.positions[index];
    add(card,"small",label("chapters") + " · " + data.positions[index] + "  /  ¶ " + (index + 1));
    const excerpt = add(card,"blockquote",(a > 105 ? "…" : "") + chars.slice(Math.max(0,a-105),a).join(""));
    add(excerpt,"mark",chars.slice(a,b).join(""));
    excerpt.append(chars.slice(b,b+105).join("") + (chars.length > b+105 ? "…" : ""));
    if (group.kind) {
      const id = [data.source_sha256,group.kind,index,a,b].join("/");
      add(card,"small",label("role"));
      const role = select(card,label("role"),["review","voice","perception","distance"].map(k => [k,label(k)]),
        value => readings.set(id,value));
      role.value = readings.get(id) || "review";
    }
    read(card,index);
  }
})();
