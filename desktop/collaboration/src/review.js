"use strict";

const byId = id => document.getElementById(id);
const invite = byId("invite"), suggest = byId("suggest"), chapters = byId("chapters");
const status = byId("status"), workspace = byId("workspace");
const saveDraft = byId("save-draft");
const refreshShare = byId("refresh-share"), confirmRevision = byId("confirm-revision");
const occurrence = byId("occurrence");
const submit = suggest.querySelector("button");
let token = "", revision = "";
let reviewRevision = null, stale = false, busy = false;
let draftMatches = [];
let staleSelection = null;

async function request(path, payload) {
  const headers = {Authorization: "Bearer " + token};
  if (payload) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    headers, method: payload ? "POST" : "GET",
    body: payload ? JSON.stringify(payload) : undefined,
    cache: "no-store",
  });
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.error), {status: response.status});
  return result;
}

async function openChapter() {
  const wanted = chapters.value;
  byId("chapter-title").textContent = "";
  byId("chapter-text").textContent = "";
  const chapter = await request("/api/chapters/" + wanted);
  if (wanted !== chapters.value) return;
  byId("chapter-title").textContent = chapter.title;
  byId("chapter-text").textContent = chapter.text;
  updateOccurrences();
}

async function refreshInbox() {
  const proposals = await request("/api/proposals");
  byId("proposals").replaceChildren(...proposals.map(proposal => {
    const item = document.createElement("li");
    item.textContent = proposal.member + " · Chapter " + proposal.chapter
      + (proposal.revision === revision ? "" : " · Earlier shared revision")
      + (proposal.anchor ? " · UTF-8 bytes " + proposal.anchor.start_byte + "–" + proposal.anchor.end_byte : " · Unanchored")
      + " — “" + proposal.passage + "” → “" + proposal.suggestion + "”";
    return item;
  }));
}

invite.addEventListener("submit", async event => {
  event.preventDefault();
  token = invite.elements.token.value.trim();
  workspace.hidden = true;
  try {
    const share = await request("/api/share");
    revision = share.revision;
    chapters.replaceChildren(...share.chapters.map(chapter =>
      new Option(chapter.number + ". " + chapter.title, chapter.number)));
    await openChapter();
    suggest.hidden = !share.can_propose;
    byId("inbox").hidden = !share.can_review;
    if (share.can_review) await refreshInbox();
    workspace.hidden = false;
    invite.hidden = true;
    invite.reset();
    status.textContent = "Shared chapters opened.";
  } catch (error) {
    token = "";
    status.textContent = error.message;
  }
});

chapters.addEventListener("change", () => {
  openChapter().catch(error => { status.textContent = error.message; });
});
function syncDraft() {
  const hasDraft = Boolean(suggest.elements.passage.value || suggest.elements.suggestion.value);
  chapters.disabled = hasDraft || stale || busy;
  saveDraft.disabled = !hasDraft;
  submit.disabled = stale || busy || selectedOccurrence() === null;
  suggest.elements.passage.disabled = busy;
  suggest.elements.suggestion.disabled = busy;
  occurrence.disabled = busy;
  refreshShare.hidden = !stale || reviewRevision !== null;
  refreshShare.disabled = busy;
  confirmRevision.hidden = reviewRevision === null;
}
function selectedOccurrence() {
  if (draftMatches.length === 1) return draftMatches[0];
  return occurrence.value ? draftMatches[Number(occurrence.value)] ?? null : null;
}
function updateOccurrences() {
  const passage = suggest.elements.passage.value;
  const text = byId("chapter-text").textContent;
  draftMatches = [];
  occurrence.replaceChildren(new Option("Choose a matching occurrence", ""));
  if (passage.trim()) {
    let start = text.indexOf(passage);
    while (start !== -1 && draftMatches.length < 101) {
      draftMatches.push({start, end: start + passage.length});
      start = text.indexOf(passage, start + 1);
    }
  }
  const tooMany = draftMatches.length > 100;
  if (tooMany) draftMatches = [];
  const help = byId("occurrence-help");
  help.hidden = !tooMany;
  help.textContent = tooMany ? "This passage matches more than 100 places. Copy a longer passage." : "";
  byId("occurrence-field").hidden = draftMatches.length < 2;
  if (draftMatches.length > 1) {
    draftMatches.forEach(({start,end}, index) => {
      const before = text.slice(Math.max(0, start - 24), start);
      const after = text.slice(end, end + 24);
      occurrence.add(new Option((index + 1) + ". " + before + "⟦" + passage.slice(0, 60) + "⟧" + after, index));
    });
  }
  syncDraft();
}
function selectedAnchor() {
  const match = selectedOccurrence();
  if (!match) return null;
  const text = byId("chapter-text").textContent;
  const encoder = new TextEncoder();
  return {
    start_byte: encoder.encode(text.slice(0, match.start)).length,
    end_byte: encoder.encode(text.slice(0, match.end)).length,
  };
}
suggest.elements.passage.addEventListener("input", updateOccurrences);
suggest.addEventListener("input", syncDraft);
occurrence.addEventListener("change", syncDraft);
refreshShare.addEventListener("click", async () => {
  const wanted = chapters.value;
  busy = true;
  syncDraft();
  try {
    const share = await request("/api/share");
    if (!share.can_propose || !share.chapters.some(chapter => String(chapter.number) === wanted)) {
      status.textContent = "This chapter is no longer available for review. Save a draft copy to keep your proposal.";
      return;
    }
    await openChapter();
    const current = await request("/api/share");
    if (current.revision !== share.revision || !current.can_propose) {
      status.textContent = "The share changed while loading. Try loading it again.";
      return;
    }
    reviewRevision = share.revision;
    status.textContent = "Compare your passage with the current chapter above, then confirm. Your proposal has not been sent.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    busy = false;
    syncDraft();
  }
});
confirmRevision.addEventListener("click", () => {
  if (!selectedOccurrence()) {
    status.textContent = "Copy the exact passage from the current chapter and choose an occurrence if it repeats.";
    return;
  }
  revision = reviewRevision;
  reviewRevision = null;
  stale = false;
  staleSelection = null;
  syncDraft();
  status.textContent = "Passage confirmed against the current review copy. Send the proposal when ready.";
});
saveDraft.addEventListener("click", () => {
  const passage = suggest.elements.passage.value;
  const anchor = stale ? (staleSelection?.passage === passage ? staleSelection.anchor : null) : selectedAnchor();
  const draft = {
    schema_version: "lixity-review-draft/1",
    revision,
    chapter: Number(chapters.value),
    passage,
    suggestion: suggest.elements.suggestion.value,
    ...(anchor ? {anchor} : {}),
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(draft, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "lixity-review-draft.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
byId("refresh").addEventListener("click", () => {
  refreshInbox().catch(error => { status.textContent = error.message; });
});

suggest.addEventListener("submit", async event => {
  event.preventDefault();
  const anchor = selectedAnchor();
  if (stale || busy || !anchor) return;
  const passage = suggest.elements.passage.value;
  busy = true;
  syncDraft();
  try {
    await request("/api/chapters/" + chapters.value + "/proposals", {
      revision, passage, suggestion: suggest.elements.suggestion.value, anchor,
    });
    suggest.reset();
    updateOccurrences();
    status.textContent = "Proposal saved for the owner.";
  } catch (error) {
    if (error.status === 409) {
      stale = true;
      staleSelection = {passage, anchor};
    }
    status.textContent = stale
      ? "The share changed. Load the current shared chapter to compare, or save a draft copy."
      : error.message;
  } finally {
    busy = false;
    syncDraft();
  }
});
