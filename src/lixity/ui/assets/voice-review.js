// A rating sheet is local to this dialog. No project data or model output is needed.
(function () {
  "use strict";
  const label = key => uiLabel("trace_blind_" + key);
  const fields = new Set(["id", "language", "cue", "text", "rating", "reviewer", "note", "start", "end"]);
  const ratings = [true, false, "ambiguous", "insufficient"];
  const validCode = value => typeof value === "string" && /^[A-Za-z0-9_.-]{1,48}$/.test(value);

  async function probeId({cue, language, text}) {
    // Match the evaluator's sorted, ASCII-escaped Python JSON, including surrogate pairs.
    const wire = Object.entries({cue,language,text}).map(([key,value]) => '"' + key + '": ' + JSON.stringify(value));
    const ascii = ("{" + wire.join(", ") + "}").replace(/[\x7f-\uffff]/g,
      char => "\\u" + char.charCodeAt(0).toString(16).padStart(4, "0"));
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(ascii));
    return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
  }

  async function readSheet(file, reviewer) {
    if (file.size > 32 * 1024 * 1024) return null;
    const raw = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer());
    const rows = JSON.parse(raw);
    if (!Array.isArray(rows) || !rows.length || rows.length > 4000) return null;
    const seen = new Set();
    let keys = 0;
    const comparing = reviewer === undefined;
    if (comparing) reviewer = rows[0]?.reviewer;
    if (!validCode(reviewer)) return null;
    const blank = rows.every(row => row?.reviewer === undefined);
    for (const row of rows) {
      if (!row || typeof row !== "object" || Object.keys(row).some(key => !fields.has(key)) ||
          !["de","en"].includes(row.language) || !["fragment","correction","explanation"].includes(row.cue) ||
          typeof row.text !== "string" || !row.text.trim() || row.text.length > 16384 || /[\ud800-\udfff]/u.test(row.text) ||
          typeof row.id !== "string" || seen.has(row.id) || ![...ratings, "", null].includes(row.rating) ||
          (comparing && row.rating === "") ||
          (row.note !== undefined && (typeof row.note !== "string" || Array.from(row.note).length > 1000 ||
            /[\ud800-\udfff]/u.test(row.note))) ||
          (blank ? row.rating !== "" || row.note || row.start !== undefined : row.reviewer !== reviewer)) return null;
      if ((row.start !== undefined || row.end !== undefined) &&
          (!Number.isSafeInteger(row.start) || !Number.isSafeInteger(row.end) ||
           row.start < 0 || row.end <= row.start || row.end > Array.from(row.text).length)) return null;
      keys += Object.keys(row).length;
      seen.add(row.id);
    }
    // Count member names outside string values. JSON.parse alone collapses duplicate fields.
    for (const token of raw.matchAll(/"(?:[^"\\]|\\.)*"(\s*:)?/g)) if (token[1]) keys--;
    if (keys !== 0) return null;
    for (const row of rows) {
      if (row.id !== await probeId(row)) return null;
      row.reviewer = reviewer;
    }
    return rows;
  }

  async function compare(files) {
    if (files.length < 2 || files.length > 6) return {error:"incomplete"};
    const sheets = [];
    for (const file of files) {
      const rows = await readSheet(file);
      if (!rows) return {error:"incomplete"};
      // The local comparison needs the immutable prompts, a sheet code and votes only.
      sheets.push(JSON.stringify(rows.map(({id, language, cue, text, reviewer, rating}) =>
        ({id, language, cue, text, reviewer, rating}))));
      if (new Blob([JSON.stringify({sheets})]).size > 5 * 1024 * 1024) return {error:"limit"};
    }
    const result = await window.LixityComponents.postJson((document.body.dataset.api || "") + "/voice-review",
      {sheets}, {timeoutMs:15000, silentLog:true, mode:"same-origin", redirect:"error", cache:"no-store"});
    if (result.http_status === 413) return {error:"limit"};
    if (result.code === "invalid-review-sheets") return {error:"incomplete"};
    const review = result.agreement;
    if (!result.ok || review?.schema_version !== "voice-review/1" || !review.consensus ||
        review.responses?.length !== sheets.length || review.pairs?.length !== sheets.length * (sheets.length - 1) / 2)
      return {error:"unavailable"};
    return {review};
  }

  function summary(add, review) {
    const host = document.createDocumentFragment();
    const locale = document.documentElement.lang || "en";
    const percent = new Intl.NumberFormat(locale, {style:"percent",maximumFractionDigits:1});
    const decimal = new Intl.NumberFormat(locale, {maximumFractionDigits:3});
    const describe = row => {
      if (!Number.isSafeInteger(row.comparable) || !Number.isSafeInteger(row.cases) ||
          row.comparable < 0 || row.comparable > row.cases) throw new Error("Missing sample size");
      return uiFormat("trace_blind_rate", {
        comparable:row.comparable, total:row.cases,
        agreement:Number.isFinite(row.observed) ? percent.format(row.observed) : "—",
        kappa:Number.isFinite(row.kappa) ? decimal.format(row.kappa) : "—"
      });
    };
    const {consensus} = review;
    const cards = add(host, "div", null, "voice-counts");
    for (const key of ["yes","no","disputed","uncertain"]) {
      if (!Number.isSafeInteger(consensus[key]) || consensus[key] < 0) throw new Error("Missing total");
      const card = add(cards,"div",label(key));
      add(card,"strong",consensus[key]);
    }
    add(host,"p",label("interpret"),"ctl-note");
    for (const {sheets, total, languages} of review.pairs) {
      const group = add(host,"details",null,"panel-disclosure");
      const heading = add(add(group,"summary"),"span",uiFormat("trace_blind_pair",{a:sheets[0], b:sheets[1]}));
      add(heading,"span",describe(total),"ctl-note");
      for (const language of ["de","en"]) {
        for (const key of ["fragment","correction","explanation"]) {
          const stats = languages[language][key];
          if (!stats.cases) continue;
          const item = add(group,"p",language.toUpperCase()+" · "+uiLabel("trace_"+key));
          add(item,"span",describe(stats),"ctl-note");
        }
      }
    }
    return host;
  }

  function selectedSpan(text) {
    const selection = window.getSelection();
    if (!selection || selection.rangeCount !== 1 || selection.isCollapsed) return null;
    const range = selection.getRangeAt(0);
    if (!text.contains(range.commonAncestorContainer)) return null;
    const prefix = document.createRange();
    prefix.selectNodeContents(text);
    prefix.setEnd(range.startContainer, range.startOffset);
    const start = Array.from(prefix.toString()).length;
    const end = start + Array.from(range.toString()).length;
    return Array.from(text.textContent).slice(start,end).join("") === range.toString() ? {start,end} : null;
  }

  window.LixityVoiceReview = function (opener, add, button) {
    const ui = window.LixityComponents;
    const dialog = add(document.body, "dialog", null, "lixity-modal");
    dialog.id = "voice-review";
    dialog.setAttribute("aria-labelledby","voice-review-heading");
    const card = add(dialog, "div", null, "modal-card");
    const header = add(card, "div", null, "modal-header");
    const title = add(header, "h2", uiLabel("trace_blind"));
    title.id = "voice-review-heading";
    const body = add(card, "div", null, "modal-body");
    const footer = add(card, "div", null, "modal-footer");
    const feedback = add(footer, "span", null, "ctl-note");
    feedback.setAttribute("role", "status");
    let rows, busy = false, dirty = false;
    function protect(event) {
      event.preventDefault();
      event.returnValue = "";
    }
    function setDirty(value) {
      if (dirty === value) return;
      dirty = value;
      if (dirty) window.addEventListener("beforeunload", protect);
      else window.removeEventListener("beforeunload", protect);
      window.LixityDesktopBridge?.setDirtySource?.("voice_review", dirty);
    }
    async function close() {
      if (busy) return;
      if (dirty && !await ui.confirmAction(label("discard"), uiLabel("modal_close"))) return;
      dialog.close();
    }
    const cancel = button(footer, uiLabel("modal_close"), close, "ctl");
    dialog.oncancel = event => {
      event.preventDefault();
      void close();
    };
    dialog.onclose = () => {
      setDirty(false);
      dialog.remove();
      opener.focus({preventScroll:true});
    };
    const save = button(footer, label("export"), async () => {
      if (busy) return;
      setBusy(true);
      try {
        const json = new Blob([JSON.stringify(rows)], {type:"application/json"});
        const result = await ui.downloadBlob(json, "lixity-voice-" + rows[0].reviewer + ".json");
        if (result === true) setDirty(false);
        feedback.textContent = result === true ? uiLabel("trace_saved") :
          typeof result === "string" ? label("download") : label("retry");
      } catch {
        feedback.textContent = label("retry");
      } finally {
        setBusy(false);
        save.focus();
      }
    }, "ctl primary");
    save.hidden = true;
    function setBusy(state) {
      busy = body.inert = save.disabled = cancel.disabled = state;
      dialog.setAttribute("aria-busy", String(state));
    }
    add(body, "p", label("intro"));
    const code = add(add(body, "label", label("code"), "form-group"), "input", null, "ctl");
    code.autocomplete = "off";
    code.spellcheck = false;
    code.maxLength = 48;
    code.autofocus = true;
    const load = button(body, label("open"), () => file.click(), "ctl primary");
    load.disabled = true;
    code.oninput = () => { load.disabled = !validCode(code.value); };
    const file = add(body, "input");
    file.type = "file";
    file.accept = ".json,application/json";
    file.hidden = true;
    file.onchange = async () => {
      if (busy || !file.files.length || load.disabled) return;
      setBusy(true);
      const selected = file.files[0];
      file.value = "";
      try {
        rows = await readSheet(selected, code.value);
      } catch {
        rows = null;
      } finally {
        setBusy(false);
      }
      if (!rows) {
        feedback.textContent = label("invalid");
        load.focus();
        return;
      }
      feedback.textContent = "";
      save.hidden = false;
      rate();
    };
    const compareBox = add(body,"details",null,"panel-disclosure");
    add(compareBox,"summary",label("compare"));
    add(compareBox,"p",label("local"),"ctl-note");
    const launch = button(compareBox,label("choose"),() => picker.click());
    const picker = add(compareBox,"input");
    picker.type = "file";
    picker.accept = file.accept;
    picker.multiple = picker.hidden = true;
    picker.onchange = async () => {
      if (busy || !picker.files.length) return;
      setBusy(true);
      const files = Array.from(picker.files);
      picker.value = "";
      feedback.textContent = uiLabel("triage_loading");
      try {
        const {review, error} = await compare(files);
        if (error) feedback.textContent = label(error);
        else {
          body.replaceChildren(summary(add,review));
          title.textContent = label("compare");
          feedback.textContent = "";
          body.scrollTop = 0;
        }
      } catch {
        feedback.textContent = label("unavailable");
      } finally {
        setBusy(false);
        (launch.isConnected ? launch : cancel).focus();
      }
    };
    dialog.showModal();

    function rate() {
      body.replaceChildren();
      // Older sheets use null for an unknown vote. No explicit choice can be inferred.
      const unanswered = row => row.rating === "" || row.rating === null;
      const navigation = add(body,"div",null,"voice-row");
      const prev = button(navigation,"←", () => show(index - 1));
      prev.setAttribute("aria-label",label("previous"));
      const position = add(navigation,"strong");
      const next = button(navigation,"→", () => show(index + 1));
      next.setAttribute("aria-label",uiLabel("triage_next"));
      const jump = button(navigation,label("pending"), () => show(rows.findIndex(unanswered)));
      const progress = add(navigation,"span",null,"ctl-note");
      progress.setAttribute("role","status");
      const question = add(body, "strong");
      question.tabIndex = -1;
      question.id = "voice-question";
      const text = add(body,"blockquote");
      const controls = add(body, "div", null, "voice-ratings");
      controls.setAttribute("role","group");
      controls.setAttribute("aria-labelledby",question.id);
      const answers = [uiLabel("research_value_yes"),uiLabel("research_value_no"),label("ambiguous"),label("insufficient")];
      const choices = answers.map((title,i) => button(controls,title, () => {
        const row = rows[index];
        row.rating = row.rating === ratings[i] ? "" : ratings[i];
        changed();
        update();
      }, "ctl"));
      const evidence = add(body, "div", null, "voice-row");
      const mark = button(evidence, label("mark"), () => {
        const span = selectedSpan(text);
        if (!span) {
          feedback.textContent = label("select");
          return;
        }
        Object.assign(rows[index],span);
        changed();
        drawText();
      });
      mark.onmousedown = event => event.preventDefault();
      const clear = button(evidence,uiLabel("geography_clear"), () => {
        delete rows[index].start;
        delete rows[index].end;
        changed();
        drawText();
      });
      const note = add(add(body,"label",uiLabel("manuscript_terms_variant_note"),"form-group"),"textarea",null,"ctl");
      note.rows = 2;
      note.maxLength = 1000;
      note.spellcheck = false;
      note.oninput = () => {
        if (note.value) rows[index].note = note.value;
        else delete rows[index].note;
        changed();
      };
      let index;
      function changed() {
        feedback.textContent = "";
        setDirty(true);
      }
      function drawText() {
        const row = rows[index];
        text.lang = row.language;
        clear.hidden = row.start === undefined;
        if (clear.hidden) text.textContent = row.text;
        else {
          const chars = Array.from(row.text);
          text.textContent = chars.slice(0,row.start).join("");
          add(text,"mark",chars.slice(row.start,row.end).join(""));
          text.append(chars.slice(row.end).join(""));
        }
      }
      function update() {
        const count = rows.length - rows.filter(unanswered).length;
        progress.textContent = uiCountFormat("trace_blind_progress", count, {total:rows.length});
        jump.disabled = count === rows.length;
        choices.forEach((choice,i) => choice.setAttribute("aria-pressed", String(ratings[i] === rows[index].rating)));
      }
      function show(i) {
        index = i;
        prev.disabled = i === 0;
        next.disabled = i === rows.length - 1;
        position.textContent = (i+1) + " / " + rows.length;
        question.textContent = label(rows[i].cue);
        drawText();
        note.value = rows[i].note || "";
        update();
        body.scrollTop = 0;
        question.focus({preventScroll:true});
      }
      show(Math.max(0,rows.findIndex(unanswered)));
    }
  };
})();
