// Exact selection inside one displayed paragraph, in Unicode codepoints.
// One implementation shared by research links and excerpts; callers supply
// the paragraph text for their panel so identity checks stay local.
(function () {
  "use strict";
  function anchor(textOf) {
    var selected = window.getSelection();
    if (!selected || selected.rangeCount !== 1 || selected.isCollapsed) return null;
    var range = selected.getRangeAt(0);
    var startNode = range.startContainer.nodeType === Node.ELEMENT_NODE
      ? range.startContainer : range.startContainer.parentElement;
    var endNode = range.endContainer.nodeType === Node.ELEMENT_NODE
      ? range.endContainer : range.endContainer.parentElement;
    var paragraph = startNode && startNode.closest("#chapters .ptext-inner > p");
    if (!paragraph || !paragraph.contains(endNode)) return null;
    var panel = paragraph.closest(".ptext");
    var text = panel && textOf(panel);
    if (!text || paragraph.textContent !== text) return null;
    var prefix = document.createRange();
    prefix.selectNodeContents(paragraph);
    prefix.setEnd(range.startContainer, range.startOffset);
    var from = Array.from(prefix.toString()).length;
    prefix.setEnd(range.endContainer, range.endOffset);
    var to = Array.from(prefix.toString()).length;
    var quote = Array.from(text).slice(from, to).join("");
    if (!quote.trim() || to - from > 10000 || quote !== selected.toString()) return null;
    return {
      panel: panel,
      anchor: {
        start_line: Number(panel.dataset.start),
        end_line: Number(panel.dataset.end),
        paragraph_sha256: panel.dataset.paragraphSha256,
        start: from,
        end: to,
        quote: quote
      }
    };
  }
  window.LixityManuscriptSelection = {anchor: anchor};
})();
